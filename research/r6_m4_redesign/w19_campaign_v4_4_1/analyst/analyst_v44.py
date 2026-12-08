"""analyst_v44.py -- blind ANALYST entry point of campaign v4.4 (decode + KF-G + guards in ONE pinned file).

Derived from w10_tools/analyst/analyst.py (rev 1, preserved untouched) and w13 analyst_v41.py.  Runs in the analyst's EMPTY
directory that holds only the v4.4 allow-list files (python -I -B, standard library + numpy):
  analyst_v44.py  rule_s_v4.py  prereg_rule_s_v4.json  kfg_v44.py  rule_v44_guards.py  analyst_view.json
  <registration>.json  shots_<job>.json                                              (per campaign)
No scipy, no qiskit, no referee / secret import, no absolute path.  Per job it writes decode_<job>.json (format
r6-campaign-v4.4-decode/1) and kfg_<job>.json (format r6-campaign-v4.4-kfg/1), each with its own sha256 commitment; publish
both BEFORE the referee opens a sealed map.  Nothing here sees a key, a circuit or a law.

Decision path of one analysed table (roles target / kat / kf):
  rule S v4 (rule_s_v4.py: theta grid K = 16, alpha2 = 9e-7, 4-fold contiguous cross-fit E_I)  -> rule_s_certified_before_guard
  guards (rule_v44_guards.py): order guard (frac = 0.0), R3-SW block homogeneity, R3-MG marginal collapse  -> any flag blocks
  certified = rule_s_certified_before_guard and no guard flag.   KF tables additionally get KF-G (kfg_v44.py, split-free).
A KF table that was not analysed gets alarm = true (fail closed).
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import math
import os

import numpy as np

ANALYST_VERSION = "v4.4-analyst/1"
SHOT_FORMAT = "r6-campaign-v4-shots/1"
DECODE_FORMAT = "r6-campaign-v4.4-decode/1"
KFG_FILE_FORMAT = "r6-campaign-v4.4-kfg/1"
ROLES = ("target", "kat", "kf", "cal")
GUARDED_ROLES = ("target", "kat", "kf")


# ============================================================================================ hashing / io
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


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


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=_jdefault).encode()


def _read_json(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), sha256_bytes(raw)


def cells_from_b64(s, sha=None):
    raw = base64.b64decode(s.encode("ascii"))
    if sha is not None and sha256_bytes(raw) != sha:
        raise ValueError("per-shot data sha256 mismatch")
    return np.frombuffer(raw, dtype=np.uint8).astype(np.int64)


def _load_pinned(path, name, sha):
    """execute a module from exactly the bytes whose sha256 is registered."""
    with open(path, "rb") as fh:
        raw = fh.read()
    got = sha256_bytes(raw)
    if got != sha:
        raise RuntimeError(f"{os.path.basename(path)} sha256 {got} != pinned {sha}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


# ============================================================================================ campaign / view
def view_roles(view):
    out = {}
    for key, role in (("target_ids", "target"), ("targets", "target"), ("kat_ids", "kat"), ("kats", "kat"),
                      ("cal_ids", "cal"), ("kf_ids", "kf")):
        for cid in view.get(key, []) or []:
            out[str(cid)] = role
    if view.get("kf_id"):
        out[str(view["kf_id"])] = "kf"
    return out


def campaign_jobs(campaign):
    jobs = {}
    for j in campaign["jobs"]:
        for p in j["pubs"]:
            if p["role"] not in ROLES:
                raise ValueError(f"unknown role {p['role']!r} in job {j['name']}")
        jobs[j["name"]] = j
    return jobs


def cal_patterns(campaign):
    out = {}
    for name, s in campaign["calibration"]["patterns"].items():
        bits = [int(ch) for ch in s]
        if len(bits) != 8 or set(bits) - {0, 1}:
            raise ValueError("calibration pattern must be 8 bits (ca[0..3], cb[0..3])")
        out[name] = bits
    return out


def pattern_cell(bits):
    u = sum(bits[i] << i for i in range(4))
    v = sum(bits[4 + i] << i for i in range(4))
    return 16 * u + v


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def cal_check(cells, bits):
    """Bit-order canary + MCM readout estimates of one calibration table (unchanged from rev 1; the order guard is added
    by analyze_job)."""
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


# ============================================================================================ one table
def analyze_table(mods, cells, order_cfg, guards_cfg, role=None):
    """Rule S v4 + order guard + R3-SW + R3-MG on one table of per-shot cells (row order).  Never sees a key."""
    rs, GD = mods["rs"], mods["guards"]
    cells = np.asarray(cells, dtype=np.int64)
    _, folds = rs.counts_from_cells(cells)
    r = rs.decide_batch(folds[None], return_pairs=False)
    og = GD.order_guard(cells, float(order_cfg["z"]), float(order_cfg["frac"]))
    sw = GD.block_homogeneity_guard(cells, guards_cfg["R3_SW"])
    mg = GD.marginal_collapse_guard(cells, guards_cfg["R3_MG"], role=role)
    any_guard = bool(og["flag"] or sw["flag"] or mg["flag"])
    cert_s = bool(r["certified"][0])
    cert = bool(cert_s and not any_guard)
    d_hat = int(r["d_hat"][0])
    return dict(N=int(len(cells)), d_hat=d_hat, rule_s_certified_before_guard=cert_s, certified=cert,
                cert_key=d_hat if cert else 0, n_pass=int(r["n_pass"][0]),
                passes=[int(k + 1) for k in np.where(r["passes"][0])[0]], log_EI=float(r["log_EI"][0]),
                fold_log_EI=[float(x) for x in r["fold_log_EI"][0]], indep_reject=bool(r["indep_reject"][0]),
                pair_margin=float(r["pair_margin"][0]), indep_margin=float(r["indep_margin"][0]),
                d0_key=[[int(k) for k in row] for row in r["d0_key"][0]],
                d0_eta=[[float(e) for e in row] for row in r["d0_eta"][0]],
                d0_tie_size=[[int(t) for t in row] for row in r["d0_tie_size"][0]],
                fold_n=[int(x) for x in r["fold_n"][0]],
                order_guard=og, block_homogeneity_guard=sw, marginal_collapse_guard=mg,
                guard_flags=dict(order=bool(og["flag"]), sw=bool(sw["flag"]), mg=bool(mg["flag"])),
                any_guard_flag=any_guard)


# ============================================================================================ inputs
def verify_inputs(analyst_view_path, campaign_path, prereg_path, expected_campaign_sha256, here=None):
    """Hash checks of everything the decision path reads.  Raises on any mismatch.  Returns the loaded objects."""
    here = here or os.path.dirname(os.path.abspath(__file__))
    campaign, csha = _read_json(campaign_path)
    if expected_campaign_sha256 is None or csha != expected_campaign_sha256:
        raise RuntimeError(f"campaign sha256 {csha} != expected {expected_campaign_sha256}")
    view, vsha = _read_json(analyst_view_path)
    pins = campaign.get("analyst", {})
    if pins.get("analyst_view_sha256") != vsha:
        raise RuntimeError("analyst_view.json sha256 is not the one pinned in the campaign file")
    own = sha256_file(os.path.abspath(__file__))
    if pins.get("module_sha256") != own or (campaign.get("kf_g") or {}).get("wrapper_sha256") != own:
        raise RuntimeError(f"analyst_v44.py sha256 {own} is not the one pinned in the campaign file")
    rule, kg, gd = campaign["rule"], campaign["kf_g"], campaign["guards_v44"]
    psha = sha256_file(prereg_path)
    if psha != rule["prereg_sha256"]:
        raise RuntimeError(f"prereg sha256 {psha} != pinned {rule['prereg_sha256']}")
    RS = _load_pinned(os.path.join(here, "rule_s_v4.py"), "rule_s_v4_pinned", rule["module_sha256"])
    KG = _load_pinned(os.path.join(here, "kfg_v44.py"), "kfg_v44_pinned", kg["module_sha256"])
    GD = _load_pinned(os.path.join(here, "rule_v44_guards.py"), "guards_v44_pinned", gd["module_sha256"])
    rs = RS.RuleS(prereg_path, design=campaign["design"]["rule_design"], expected_sha256=rule["prereg_sha256"])
    if not rs.pinned or rs.prereg_sha256 != rule["prereg_sha256"]:
        raise RuntimeError("prereg is not the pinned v4 file")
    d = campaign["design"]
    if (int(d["ma"]), int(d["mb"]), int(d.get("r", 11))) != (rs.ma, rs.mb, 11):
        raise RuntimeError("design geometry does not match the pre-registration")
    if float(campaign["order_guard"]["frac"]) != 0.0:
        raise RuntimeError("v4.4 registers order_guard.frac = 0.0 (no deadzone)")
    if float(kg["alpha_KF"]) != KG.ALPHA_KF or kg.get("method") != KG.METHOD:
        raise RuntimeError("kf_g block differs from the pinned kfg_v44.py")
    roles = view_roles(view)
    jobs = campaign_jobs(campaign)
    for j in jobs.values():
        for p in j["pubs"]:
            if roles.get(p["id"]) != p["role"]:
                raise RuntimeError(f"role of a PUB in job {j['name']} disagrees with the analyst view")
    return dict(campaign=campaign, campaign_sha256=csha, view=view, view_sha256=vsha, roles=roles, jobs=jobs, rs=rs,
                mods=dict(rs=rs, guards=GD, kfg=KG, rule_mod=RS), rule_module_sha256=rule["module_sha256"],
                prereg_sha256=psha, analyst_sha256=own, order_cfg=campaign["order_guard"], guards_cfg=gd)


def analyze_job(ctx, shot_path):
    """Analyse one export file (one job).  Returns (decode dict, kfg dict) (not written)."""
    shots, ssha = _read_json(shot_path)
    if shots.get("format") != SHOT_FORMAT:
        raise RuntimeError(f"unknown shot-file format {shots.get('format')!r}")
    campaign, jobs, roles, rs, mods = ctx["campaign"], ctx["jobs"], ctx["roles"], ctx["rs"], ctx["mods"]
    GD, KG = mods["guards"], mods["kfg"]
    jname = shots.get("job")
    if jname not in jobs:
        raise RuntimeError(f"shot file names job {jname!r}, which is not registered")
    if shots.get("campaign_sha256") not in (None, ctx["campaign_sha256"]):
        raise RuntimeError("shot file was exported for a different campaign file")
    if (shots.get("ma"), shots.get("mb")) != (rs.ma, rs.mb):
        raise RuntimeError("shot file geometry differs from the pre-registration")
    job = jobs[jname]
    reg = {p["id"]: p for p in job["pubs"]}
    order_cfg, guards_cfg = ctx["order_cfg"], ctx["guards_cfg"]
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
    tables, cal, missing, short, cells_of = {}, {}, [], [], {}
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
            c["order_guard"] = GD.order_guard(cells, float(order_cfg["z"]), float(order_cfg["frac"]))
            cal[cid] = c
            tables[cid] = dict(role=role, status="ANALYZED", N=int(len(cells)), N_registered=want, certified=False,
                               cert_key=0, canary_ok=c["canary_ok"], order_guard=c["order_guard"],
                               guard_flags=dict(order=bool(c["order_guard"]["flag"]), sw=False, mg=False))
            continue
        t = analyze_table(mods, cells, order_cfg, guards_cfg, role=role)
        t.update(role=role, status="ANALYZED", N_registered=want)
        tables[cid] = t
        cells_of[cid] = cells
    complete = not (missing or short or unknown or dup)
    if not complete:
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
        if t["block_homogeneity_guard"]["flag"]:
            kf_reasons.append("KF_BLOCK_HOMOGENEITY")
        if t["marginal_collapse_guard"]["flag"]:
            kf_reasons.append("KF_MARGINAL_COLLAPSE")
    guard_flags = sorted(c for c, t in tables.items() if t.get("order_guard", {}).get("flag"))
    sw_flags = sorted(c for c, t in tables.items() if (t.get("guard_flags") or {}).get("sw"))
    mg_flags = sorted(c for c, t in tables.items() if (t.get("guard_flags") or {}).get("mg"))
    canary_present = [c for c, t in tables.items() if t["role"] == "cal"]
    canary_ok = bool(canary_present) and all(cal.get(c, {}).get("canary_ok", False) for c in canary_present)
    flags = dict(complete=complete, missing_ids=sorted(missing), short_ids=sorted(short), unknown_ids=sorted(unknown),
                 duplicate_ids=sorted(set(dup)), pub_order_as_registered=bool(order_ok),
                 canary_present=bool(canary_present), canary_ok=canary_ok,
                 kf_present=bool(kf_ids), kf_alarm=bool(kf_reasons), kf_reasons=sorted(set(kf_reasons)),
                 order_guard_flagged_roles=sorted({tables[c]["role"] for c in guard_flags}),
                 n_order_guard_flags=len(guard_flags),
                 sw_flagged_roles=sorted({tables[c]["role"] for c in sw_flags}), n_sw_flags=len(sw_flags),
                 mg_flagged_roles=sorted({tables[c]["role"] for c in mg_flags}), n_mg_flags=len(mg_flags))
    core = {c: {k: t.get(k) for k in CORE_FIELDS} for c, t in tables.items()}
    commit = sha256_bytes(canonical(dict(job=jname, campaign_sha256=ctx["campaign_sha256"], tables=core,
                                         canary={c: v["canary_ok"] for c, v in cal.items()}, flags=flags)))
    decode = dict(format=DECODE_FORMAT, analyst_version=ANALYST_VERSION, job=jname, kind=job.get("kind"),
                  attempt=job.get("attempt", 1),
                  inputs=dict(campaign_sha256=ctx["campaign_sha256"], analyst_view_sha256=ctx["view_sha256"],
                              prereg_sha256=ctx["prereg_sha256"], rule_module_sha256=ctx["rule_module_sha256"],
                              analyst_module_sha256=ctx["analyst_sha256"],
                              kfg_module_sha256=campaign["kf_g"]["module_sha256"],
                              guards_module_sha256=campaign["guards_v44"]["module_sha256"],
                              shot_file=dict(name=os.path.basename(shot_path), sha256=ssha)),
                  rule=dict(version=4, alpha1=rs.alpha1, alpha2=rs.alpha2, thr_pair=rs.thr1, thr_indep=rs.thr2,
                            folds=rs.folds, theta_K=rs.K, design=campaign["design"]["rule_design"]),
                  tables=tables, calibration=cal, job_flags=flags, commitment_sha256=commit)
    # ---------------------------------------------------------------- KF-G (split-free; a function of the count table)
    alpha = float(campaign["kf_g"]["alpha_KF"])
    rows, reasons = {}, []
    for cid in sorted(kf_ids):
        t = tables[cid]
        if t.get("status") != "ANALYZED" or not complete or cid not in cells_of:
            rows[cid] = dict(status=t.get("status"), alarm=True, reason="KF_NOT_ANALYZED")
            reasons.append("KF_G_NOT_ANALYZED")
            continue
        r = KG.kfg_table(cells_of[cid], alpha)
        r["status"] = "ANALYZED"
        rows[cid] = r
        if r["alarm"]:
            reasons.append("KF_G_ALARM")
    if not kf_ids:
        reasons.append("KF_G_NO_KF_PUB")
    kcore = dict(format=KFG_FILE_FORMAT, job=jname, campaign_sha256=ctx["campaign_sha256"], shot_file_sha256=ssha,
                 decode_commitment_sha256=commit, kfg_module_sha256=campaign["kf_g"]["module_sha256"],
                 wrapper_sha256=ctx["analyst_sha256"], alpha_KF=alpha, kf=rows, alarm=bool(reasons),
                 reasons=sorted(set(reasons)))
    kfg = dict(kcore, commitment_sha256=sha256_bytes(canonical(kcore)))
    return decode, kfg


CORE_FIELDS = ("role", "status", "N", "certified", "cert_key", "d_hat", "log_EI", "pair_margin", "indep_margin",
               "guard_flags")


def analyze(shot_files, analyst_view_path, campaign_path, prereg_path, out_dir, expected_campaign_sha256=None):
    """Blind analysis of one or more jobs.  Writes out_dir/decode_<job>.json and kfg_<job>.json and returns
    {job: dict(decode=..., kfg=...)}.  Publish every commitment_sha256 BEFORE the referee opens a sealed map."""
    if isinstance(shot_files, (str, os.PathLike)):
        shot_files = [shot_files]
    ctx = verify_inputs(analyst_view_path, campaign_path, prereg_path, expected_campaign_sha256)
    os.makedirs(out_dir, exist_ok=True)
    out = {}
    for sp in shot_files:
        dec, kfg = analyze_job(ctx, sp)
        if dec["job"] in out:
            raise RuntimeError(f"two shot files for job {dec['job']}")
        with open(os.path.join(out_dir, f"decode_{dec['job']}.json"), "w") as fh:
            json.dump(dec, fh, indent=1, sort_keys=True, default=_jdefault)
        with open(os.path.join(out_dir, f"kfg_{dec['job']}.json"), "w") as fh:
            json.dump(kfg, fh, indent=1, sort_keys=True, default=_jdefault)
        out[dec["job"]] = dict(decode=dec, kfg=kfg)
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="blind analyst (campaign v4.4): decode + guards + KF-G")
    ap.add_argument("--shots", nargs="+", required=True)
    ap.add_argument("--view", required=True)
    ap.add_argument("--campaign", required=True)
    ap.add_argument("--campaign-sha256", required=True)
    ap.add_argument("--prereg", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    res = analyze(a.shots, a.view, a.campaign, a.prereg, a.out, a.campaign_sha256)
    for j, d in sorted(res.items()):
        print(j, "decode commitment", d["decode"]["commitment_sha256"], "kfg commitment",
              d["kfg"]["commitment_sha256"], "kfg alarm", d["kfg"]["alarm"])


if __name__ == "__main__":
    main()
