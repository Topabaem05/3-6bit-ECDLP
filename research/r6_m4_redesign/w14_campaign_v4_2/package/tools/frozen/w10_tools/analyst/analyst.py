"""analyst.py -- blind ANALYST module of R6 campaign v4 (track X3, w10_tools/analyst).

Purpose: turn per-shot export files into rule-S-v3 decisions, the bit-order canary and the key-free control (KF) flags,
and publish a sha256 commitment BEFORE the referee opens any sealed map.

Isolation contract (MILESTONE_H criterion H6):
  * imports: the Python standard library and numpy only (no scipy, no qiskit, no dmsim, no W2 decoder);
  * no absolute path anywhere; every input path is a function argument; the rule module is loaded from a path
    (default: rule_s_v3.py next to this file) and its sha256 is checked BEFORE it is executed;
  * no function here derives a key from a circuit, a noise model or a sealed map; the analyst never sees Q, d, k;
  * it opens only: the campaign JSON, the analyst view, the prereg file, the rule module, the shot files, and writes
    one decode file per job into out_dir.
Fixed-N v4 needs no eta_hat for N_T, so the W2 decoder is not used at all.

Inputs (formats in ../API.md):
  shot_files        list of export files (operator/export_shots.py), one per job
  analyst_view_path analyst_view.json (IDs and roles only)
  campaign_path     campaign_v4.json (job list, shots, constants, sha256 pins)
  prereg_path       prereg_rule_s_v3.json (sha256 f579e5e8...297d)
  out_dir           where decode_<job>.json is written

Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import math
import os

import numpy as np

ANALYST_VERSION = "v4-analyst/1"
RULE_S_V3_SHA256 = "b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9"
PREREG_V3_SHA256 = "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d"
SHOT_FORMAT = "r6-campaign-v4-shots/1"
DECODE_FORMAT = "r6-campaign-v4-decode/1"
ROLES = ("target", "kat", "kf", "cal")


# ============================================================================================ hashing / io
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=_jdefault).encode()


def _jdefault(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o).__name__)


def _read_json(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), sha256_bytes(raw)


def cells_from_b64(s, sha=None):
    raw = base64.b64decode(s.encode("ascii"))
    if sha is not None and sha256_bytes(raw) != sha:
        raise ValueError("per-shot data sha256 mismatch")
    return np.frombuffer(raw, dtype=np.uint8).astype(np.int64)


# ============================================================================================ pinned rule
def load_rule_module(rule_module_path=None, expected_sha256=RULE_S_V3_SHA256):
    """Load rule_s_v3.py from a path after checking its sha256 (default: next to this file)."""
    if rule_module_path is None:
        rule_module_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rule_s_v3.py")
    with open(rule_module_path, "rb") as fh:
        raw = fh.read()
    sha = sha256_bytes(raw)
    if sha != RULE_S_V3_SHA256 or (expected_sha256 and sha != expected_sha256):
        raise RuntimeError(f"rule module sha256 {sha} is not the pinned rule_s_v3.py {RULE_S_V3_SHA256}")
    spec = importlib.util.spec_from_file_location("rule_s_v3_pinned", rule_module_path)
    mod = importlib.util.module_from_spec(spec)
    code = compile(raw, rule_module_path, "exec")       # execute exactly the bytes that were hashed
    exec(code, mod.__dict__)
    return mod, sha


def load_rule(prereg_path, design, rule_module_path=None):
    mod, msha = load_rule_module(rule_module_path)
    rs = mod.RuleS(prereg_path, design=design, expected_sha256=PREREG_V3_SHA256)
    if not rs.pinned or rs.prereg_sha256 != PREREG_V3_SHA256:
        raise RuntimeError("prereg is not the pinned v3 file")
    return rs, msha


# ============================================================================================ campaign / view
def view_roles(view):
    """analyst_view.json -> {id: role}.  Accepts the W8 form (target_ids, kat_ids, kf_id, cal_ids) and the W6b form
    (targets, kats)."""
    out = {}
    for key, role in (("target_ids", "target"), ("targets", "target"), ("kat_ids", "kat"), ("kats", "kat"),
                      ("cal_ids", "cal"), ("kf_ids", "kf")):
        for cid in view.get(key, []) or []:
            out[str(cid)] = role
    if view.get("kf_id"):
        out[str(view["kf_id"])] = "kf"
    return out


def campaign_jobs(campaign):
    """{job name: job dict}; every PUB must carry id, role, shots."""
    jobs = {}
    for j in campaign["jobs"]:
        for p in j["pubs"]:
            if p["role"] not in ROLES:
                raise ValueError(f"unknown role {p['role']!r} in job {j['name']}")
        jobs[j["name"]] = j
    return jobs


def cal_patterns(campaign):
    pats = campaign["calibration"]["patterns"]
    out = {}
    for name, s in pats.items():
        bits = [int(ch) for ch in s]
        if len(bits) != 8 or set(bits) - {0, 1}:
            raise ValueError("calibration pattern must be 8 bits (ca[0..3], cb[0..3])")
        out[name] = bits
    return out


def pattern_cell(bits):
    u = sum(bits[i] << i for i in range(4))
    v = sum(bits[4 + i] << i for i in range(4))
    return 16 * u + v


# ============================================================================================ per-table checks
def order_guard(cells, z_thr, frac):
    """Pre-registered row-order guard (as campaign v3).  For x, u and v: A = number of adjacent equal rows,
    E = sum_c c (c - 1) / N (exact expectation under an outcome-independent order of the observed multiset).
    Flag iff A > E + z_thr sqrt(E + 1) + frac N.  A flag only BLOCKS certification."""
    x = np.asarray(cells, dtype=np.int64)
    N = len(x)
    out = dict(N=int(N))
    flag = False
    for name, arr in (("x", x), ("u", x >> 4), ("v", x & 15)):
        A = int(np.count_nonzero(arr[1:] == arr[:-1])) if N > 1 else 0
        c = np.bincount(arr).astype(float) if N else np.zeros(1)
        E = float((c * (c - 1)).sum() / N) if N else 0.0
        thr = E + z_thr * math.sqrt(E + 1.0) + frac * N
        out[name] = dict(A=A, E=E, threshold=thr, flag=bool(A > thr))
        flag = flag or A > thr
    out["flag"] = bool(flag)
    return out


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def cal_check(cells, bits):
    """Bit-order canary + MCM readout estimates of one calibration table.  Canary: the modal record must equal the
    public pattern cell.  first_cycle: clean error estimate of the first prepared bit."""
    x = np.asarray(cells, dtype=np.int64)
    n = len(x)
    p = np.array(bits)
    u, v = x >> 4, x & 15
    rec = np.stack([(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)], axis=1) if n else np.zeros((0, 8))
    err = rec != p[None, :]
    cnt = np.bincount(x, minlength=256)
    exp_cell = pattern_cell(bits)
    modal = int(np.argmax(cnt)) if n else -1
    k0 = int(err[:, 0].sum()) if n else 0
    pooled = {}
    for b in (0, 1):
        cols = [i for i in range(1, 8) if p[i] == b]
        kp = int(err[:, cols].sum()) if n else 0
        m = n * len(cols)
        pooled[f"prepared_{b}"] = dict(errors=kp, samples=m, e_hat=kp / max(1, m), wilson95=wilson(kp, m))
    srt = np.sort(cnt)
    return dict(shots=int(n), pattern="".join(map(str, bits)), expected_cell=exp_cell, modal_cell=modal,
                canary_ok=bool(n > 0 and modal == exp_cell), frac_expected=float(cnt[exp_cell] / max(1, n)),
                frac_runner_up=float(srt[-2] / max(1, n)),
                first_cycle=dict(prepared=int(p[0]), quantity="e01" if p[0] == 0 else "e10", errors=k0,
                                 e_hat=k0 / max(1, n), wilson95=wilson(k0, n)),
                pooled_cycles_1_7=pooled)


def analyze_table(rs, cells, guard_cfg):
    """Rule S v3 + order guard on one table of per-shot cells (row order).  Never sees a key."""
    cells = np.asarray(cells, dtype=np.int64)
    full, d0, d1 = rs.counts_from_cells(cells)
    r = rs.decide_batch(full[None, :], d0[None, :], d1[None, :], return_pairs=False)
    og = order_guard(cells, float(guard_cfg["z"]), float(guard_cfg["frac"]))
    cert_s = bool(r["certified"][0])
    cert = bool(cert_s and not og["flag"])
    d_hat = int(r["d_hat"][0])
    return dict(N=int(len(cells)), d_hat=d_hat, rule_s_certified_before_guard=cert_s, certified=cert,
                cert_key=d_hat if cert else 0, n_pass=int(r["n_pass"][0]),
                passes=[int(k + 1) for k in np.where(r["passes"][0])[0]], log_EI=float(r["log_EI"][0]),
                indep_reject=bool(r["indep_reject"][0]), pair_margin=float(r["pair_margin"][0]),
                indep_margin=float(r["indep_margin"][0]), d0_key=[int(k) for k in r["d0_key"][0]],
                d0_eta=[float(e) for e in r["d0_eta"][0]], d0_tie_size=[int(t) for t in r["d0_tie_size"][0]],
                n0=int(r["n0"][0]), n1=int(r["n1"][0]), order_guard=og)


# ============================================================================================ main entry
def verify_inputs(analyst_view_path, campaign_path, prereg_path, rule_module_path=None, expected_campaign_sha256=None):
    """Hash checks of everything the decision path reads.  Raises on any mismatch.  Returns the loaded objects."""
    campaign, csha = _read_json(campaign_path)
    if expected_campaign_sha256 is not None and csha != expected_campaign_sha256:
        raise RuntimeError(f"campaign sha256 {csha} != expected {expected_campaign_sha256}")
    view, vsha = _read_json(analyst_view_path)
    pins = campaign.get("analyst", {})
    if pins.get("analyst_view_sha256") != vsha:
        raise RuntimeError("analyst_view.json sha256 is not the one pinned in the campaign file")
    own = sha256_file(os.path.abspath(__file__))
    if pins.get("module_sha256") != own:
        raise RuntimeError(f"analyst.py sha256 {own} is not the one pinned in the campaign file")
    rule = campaign["rule"]
    if rule.get("module_sha256") != RULE_S_V3_SHA256 or rule.get("prereg_sha256") != PREREG_V3_SHA256:
        raise RuntimeError("campaign file does not pin rule_s_v3.py / prereg v3")
    psha = sha256_file(prereg_path)
    if psha != PREREG_V3_SHA256:
        raise RuntimeError(f"prereg sha256 {psha} != pinned {PREREG_V3_SHA256}")
    rs, msha = load_rule(prereg_path, campaign["design"]["rule_design"], rule_module_path)
    d = campaign["design"]
    if (int(d["ma"]), int(d["mb"]), int(d.get("r", 11))) != (rs.ma, rs.mb, 11):
        raise RuntimeError("design geometry does not match the pre-registration")
    roles = view_roles(view)
    jobs = campaign_jobs(campaign)
    for j in jobs.values():
        for p in j["pubs"]:
            if roles.get(p["id"]) != p["role"]:
                raise RuntimeError(f"role of a PUB in job {j['name']} disagrees with the analyst view")
    return dict(campaign=campaign, campaign_sha256=csha, view=view, view_sha256=vsha, roles=roles, jobs=jobs,
                rs=rs, rule_module_sha256=msha, prereg_sha256=psha, analyst_sha256=own)


def analyze_job(ctx, shot_path):
    """Analyse one export file (one job).  Returns the decode dict (not written)."""
    shots, ssha = _read_json(shot_path)
    if shots.get("format") != SHOT_FORMAT:
        raise RuntimeError(f"unknown shot-file format {shots.get('format')!r}")
    campaign, jobs, roles, rs = ctx["campaign"], ctx["jobs"], ctx["roles"], ctx["rs"]
    jname = shots.get("job")
    if jname not in jobs:
        raise RuntimeError(f"shot file names job {jname!r}, which is not registered")
    if shots.get("campaign_sha256") not in (None, ctx["campaign_sha256"]):
        raise RuntimeError("shot file was exported for a different campaign file")
    if (shots.get("ma"), shots.get("mb")) != (rs.ma, rs.mb):
        raise RuntimeError("shot file geometry differs from the pre-registration")
    job = jobs[jname]
    reg = {p["id"]: p for p in job["pubs"]}
    guard_cfg = campaign["order_guard"]
    pats = cal_patterns(campaign)
    recs, seen, unknown, dup = {}, [], [], []
    for rec in shots["pubs"]:
        cid = str(rec["id"])
        if cid not in reg:
            unknown.append(cid)
            continue
        if cid in recs:
            dup.append(cid)
            continue
        recs[cid] = rec
        seen.append(cid)
    registered_order = [p["id"] for p in job["pubs"]]
    order_ok = [c for c in seen] == [c for c in registered_order if c in recs]
    tables, cal, missing, short = {}, {}, [], []
    for cid in sorted(reg):
        role = reg[cid]["role"]
        want = int(reg[cid]["shots"])
        if cid not in recs:
            missing.append(cid)
            tables[cid] = dict(role=role, status="MISSING", N=0, N_registered=want, certified=False, cert_key=0)
            continue
        cells = cells_from_b64(recs[cid]["cells_b64"], recs[cid]["cells_sha256"])
        if len(cells) != want or int(recs[cid].get("n", len(cells))) != len(cells):
            short.append(cid)
            tables[cid] = dict(role=role, status="INCOMPLETE", N=int(len(cells)), N_registered=want,
                               certified=False, cert_key=0)
            continue
        if cells.size and (cells.min() < 0 or cells.max() > 255):
            raise RuntimeError("cell outside 0..255")
        if role == "cal":
            if cid not in pats:
                raise RuntimeError(f"calibration circuit {cid} has no registered pattern")
            c = cal_check(cells, pats[cid])
            c["order_guard"] = order_guard(cells, float(guard_cfg["z"]), float(guard_cfg["frac"]))
            cal[cid] = c
            tables[cid] = dict(role=role, status="ANALYZED", N=int(len(cells)), N_registered=want,
                               certified=False, cert_key=0, canary_ok=c["canary_ok"], order_guard=c["order_guard"])
            continue
        t = analyze_table(rs, cells, guard_cfg)
        t.update(role=role, status="ANALYZED", N_registered=want)
        tables[cid] = t
    complete = not (missing or short or unknown or dup)
    if not complete:                       # a truncated / malformed job is never analysed for claims
        for t in tables.values():
            if t["status"] == "ANALYZED" and t["role"] in ("target", "kat", "kf"):
                t["certified"], t["cert_key"] = False, 0
                t["blocked_reason"] = "job incomplete or malformed: no claim from this job"
    kf_ids = [c for c, t in tables.items() if t["role"] == "kf"]
    kf_reasons = []
    for c in kf_ids:
        t = tables[c]
        if t["status"] != "ANALYZED":
            kf_reasons.append("KF_NOT_ANALYZED")
            continue
        if t["rule_s_certified_before_guard"]:
            kf_reasons.append("KF_CERTIFIED")
        if t["indep_reject"]:
            kf_reasons.append("KF_INDEPENDENCE_REJECT")
        if t["order_guard"]["flag"]:
            kf_reasons.append("KF_ORDER_GUARD")
    guard_flags = sorted(c for c, t in tables.items() if t.get("order_guard", {}).get("flag"))
    canary_present = [c for c, t in tables.items() if t["role"] == "cal"]
    canary_ok = bool(canary_present) and all(cal.get(c, {}).get("canary_ok", False) for c in canary_present)
    flags = dict(complete=complete, missing_ids=sorted(missing), short_ids=sorted(short), unknown_ids=sorted(unknown),
                 duplicate_ids=sorted(set(dup)), pub_order_as_registered=bool(order_ok),
                 canary_present=bool(canary_present), canary_ok=canary_ok,
                 kf_present=bool(kf_ids), kf_alarm=bool(kf_reasons), kf_reasons=sorted(set(kf_reasons)),
                 order_guard_flagged_roles=sorted({tables[c]["role"] for c in guard_flags}),
                 n_order_guard_flags=len(guard_flags))
    core = {c: {k: t.get(k) for k in ("role", "status", "N", "certified", "cert_key", "d_hat", "log_EI",
                                      "pair_margin", "indep_margin")} for c, t in tables.items()}
    commit = sha256_bytes(canonical(dict(job=jname, campaign_sha256=ctx["campaign_sha256"], tables=core,
                                         canary={c: v["canary_ok"] for c, v in cal.items()}, flags=flags)))
    return dict(format=DECODE_FORMAT, analyst_version=ANALYST_VERSION, job=jname, kind=job.get("kind"),
                attempt=job.get("attempt", 1),
                inputs=dict(campaign_sha256=ctx["campaign_sha256"], analyst_view_sha256=ctx["view_sha256"],
                            prereg_sha256=ctx["prereg_sha256"], rule_module_sha256=ctx["rule_module_sha256"],
                            analyst_module_sha256=ctx["analyst_sha256"],
                            shot_file=dict(name=os.path.basename(shot_path), sha256=ssha)),
                rule=dict(version=3, alpha1=rs.alpha1, alpha2=rs.alpha2, thr_pair=rs.thr1, thr_indep=rs.thr2,
                          split=[rs.split_num, rs.split_den], design=campaign["design"]["rule_design"]),
                tables=tables, calibration=cal, job_flags=flags, commitment_sha256=commit)


def analyze(shot_files, analyst_view_path, campaign_path, prereg_path, out_dir, rule_module_path=None,
            expected_campaign_sha256=None):
    """Blind analysis of one or more jobs.  Writes out_dir/decode_<job>.json for every shot file and returns
    {job: decode}.  Publish every commitment_sha256 BEFORE the referee opens a sealed map."""
    if isinstance(shot_files, (str, os.PathLike)):
        shot_files = [shot_files]
    ctx = verify_inputs(analyst_view_path, campaign_path, prereg_path, rule_module_path, expected_campaign_sha256)
    os.makedirs(out_dir, exist_ok=True)
    out = {}
    for sp in shot_files:
        dec = analyze_job(ctx, sp)
        if dec["job"] in out:
            raise RuntimeError(f"two shot files for job {dec['job']}")
        path = os.path.join(out_dir, f"decode_{dec['job']}.json")
        with open(path, "w") as fh:
            json.dump(dec, fh, indent=1, sort_keys=True, default=_jdefault)
        out[dec["job"]] = dec
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="blind analyst (campaign v4)")
    ap.add_argument("--shots", nargs="+", required=True)
    ap.add_argument("--view", required=True)
    ap.add_argument("--campaign", required=True)
    ap.add_argument("--prereg", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rule-module", default=None)
    ap.add_argument("--campaign-sha256", default=None)
    a = ap.parse_args(argv)
    res = analyze(a.shots, a.view, a.campaign, a.prereg, a.out, a.rule_module, a.campaign_sha256)
    for j, d in sorted(res.items()):
        print(j, "commitment", d["commitment_sha256"], "complete", d["job_flags"]["complete"])


if __name__ == "__main__":
    main()
