"""referee_v42.py -- REFEREE wrapper of campaign v4.2 (decision H-D7 items 1 and 3; V-eval4 condition C1).

DECISION-PATH CODE (to be pinned by the v4.2 registration; listed in RUN_FILES.sha256).  Simulation-tested only;
submits nothing.  Outputs that pair IDs with keys are REFEREE-SIDE material (store them only in referee_sealed/).

It wraps the PINNED v4.1 referee (w13_campaign_v4_1/protocol/referee_v41.py, sha256 = registration pin; it in turn
loads the pinned w11 referee_v4.py, w10 referee.py, kfg_v41.py and pub_order_v41.py) and adds ONLY blocking checks and
the two H-D7 (3) rules:

  C1  decode integrity, BEFORE any verdict and before the sealed map is opened, for every job with data:
      (a) the decode commitment is RECOMPUTED from the decode content with the pinned analyst's canonical form and the
          REGISTRATION sha256 (not the decode's own field); it must equal the decode's commitment_sha256 and the value
          read from the PUBLIC record;
      (b) decode.format, job, inputs.campaign_sha256 / analyst_module_sha256 / analyst_view_sha256 / prereg_sha256 /
          rule_module_sha256 must equal the registration; inputs.shot_file.sha256 must equal the shot file on disk and
          the shot-file sha256 read from the PUBLIC record;
      (c) reproduction: the pinned analyst (analyst.analyze_job, registration-verified inputs) re-run on that shot file
          must give the same commitment (blocks a decode that was produced by anything but the pinned analyst);
      any failure -> that job has no verdict -> campaign "no-conclusion" (reason DECODE_INTEGRITY_*).
      KF-G files: commitment recompute, binding to the decode and the public record are checked by referee_v41.kfg_check.
  H-D7 (3a) duplicate-key block on the targets of a VALID Job B (rule_v42_extras.dup_key_block): computed from the
      public decode BEFORE unsealing (preseal) and published; applied after unsealing (target_statuses_v42).
  H-D7 (3b) randomisation p-value (rule_v42_extras.perm_pvalue) for every valid Job B: report only.
Blocking only: every addition turns a verdict into no-conclusion or removes a certification, never the reverse.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys

FORMAT = "r6-campaign-v4.2-referee/1"


def _sha_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_verified(path, sha, name):
    """Execute a module from exactly the bytes whose sha256 is `sha` (hash check AT LOAD; C2 style)."""
    with open(path, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != sha:
        raise RuntimeError(f"{os.path.basename(path)} sha256 {got} != pinned {sha}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def _pin_by_suffix(campaign, suffix):
    hits = [k for k in campaign["pins"] if k.endswith(suffix)]
    if len(hits) != 1:
        raise RuntimeError(f"registration pins {len(hits)} files ending with {suffix} (need exactly one)")
    return hits[0], campaign["pins"][hits[0]]


def _code_path(s):
    return str(s).split(":")[0].strip()


class Ctx42:
    """Pinned modules of one v4.x registration.  r6_dir = research/r6_m4_redesign; view_path = the analyst view of this
    registration (the re-blinded instance's view for a derived registration)."""

    def __init__(self, campaign_path, campaign_sha256, r6_dir, view_path):
        with open(campaign_path, "rb") as fh:
            raw = fh.read()
        if hashlib.sha256(raw).hexdigest() != campaign_sha256:
            raise RuntimeError("registration sha256 mismatch")
        self.c = json.loads(raw.decode("utf-8"))
        self.sha, self.path, self.r6, self.view_path = campaign_sha256, campaign_path, r6_dir, view_path
        rel, pin = _pin_by_suffix(self.c, "/referee_v41.py")
        self.RV41 = load_verified(os.path.join(r6_dir, rel), pin, "referee_v41_pinned_by_v42")
        self.ctx41 = self.RV41.Ctx(campaign_path, campaign_sha256, r6_dir)
        an_rel = "w10_tools/analyst/analyst.py"
        self.AN = load_verified(os.path.join(r6_dir, an_rel), self.c["pins"][an_rel], "analyst_pinned_by_v42")
        self.prereg_path = os.path.join(r6_dir, "w10_tools/analyst/prereg_rule_s_v3.json")
        if _sha_file(self.prereg_path) != self.c["rule"]["prereg_sha256"]:
            raise RuntimeError("prereg file differs from the registration")
        if _sha_file(view_path) != self.c["analyst"]["analyst_view_sha256"]:
            raise RuntimeError("analyst view differs from the registration")
        self.EX = None
        dk = self.c.get("duplicate_key_block") or {}
        rs = self.c.get("randomisation_statistic") or {}
        self.RX = None
        if dk.get("enabled") or rs.get("enabled"):
            blk = dk if dk.get("enabled") else rs
            self.RX = load_verified(os.path.join(r6_dir, _code_path(blk["code"])), blk["module_sha256"],
                                    "rule_v42_extras_pinned_by_v42")
        self.dup_enabled = bool(dk.get("enabled"))
        self.rand_enabled = bool(rs.get("enabled"))


# ============================================================================================ C1 decode integrity
CORE_FIELDS = ("role", "status", "N", "certified", "cert_key", "d_hat", "log_EI", "pair_margin", "indep_margin")


def recompute_decode_commitment(ctx, decode):
    core = {c: {k: t.get(k) for k in CORE_FIELDS} for c, t in decode["tables"].items()}
    return ctx.AN.sha256_bytes(ctx.AN.canonical(dict(
        job=decode.get("job"), campaign_sha256=ctx.sha, tables=core,
        canary={c: v["canary_ok"] for c, v in decode.get("calibration", {}).items()}, flags=decode["job_flags"])))


def check_decode(ctx, job, decode, shot_path, published, published_shots_sha256, reproduce=True):
    """C1.  published = {"decode": hex, "kfg": hex} read from the PUBLIC record.  Returns dict(ok, reasons, ...)."""
    reasons = []
    if not isinstance(decode, dict) or not isinstance(decode.get("tables"), dict):
        return dict(ok=False, reasons=["DECODE_INTEGRITY_MALFORMED"])
    if not published or not published.get("decode"):
        reasons.append("DECODE_INTEGRITY_NO_PUBLIC_COMMITMENT")
    try:
        rec = recompute_decode_commitment(ctx, decode)
    except Exception as exc:                      # malformed content -> fail closed
        return dict(ok=False, reasons=["DECODE_INTEGRITY_MALFORMED"], error=f"{type(exc).__name__}: {exc}"[:200])
    if rec != decode.get("commitment_sha256"):
        reasons.append("DECODE_INTEGRITY_COMMITMENT_RECOMPUTE")
    if published and published.get("decode") and rec != published.get("decode"):
        reasons.append("DECODE_INTEGRITY_NOT_THE_PUBLIC_COMMITMENT")
    inp = decode.get("inputs") or {}
    want = dict(campaign_sha256=ctx.sha, analyst_module_sha256=ctx.c["analyst"]["module_sha256"],
                analyst_view_sha256=ctx.c["analyst"]["analyst_view_sha256"],
                prereg_sha256=ctx.c["rule"]["prereg_sha256"], rule_module_sha256=ctx.c["rule"]["module_sha256"])
    bad = sorted(k for k, v in want.items() if inp.get(k) != v)
    if bad:
        reasons.append("DECODE_INTEGRITY_INPUTS:" + ",".join(bad))
    if decode.get("job") != job or decode.get("format") != getattr(ctx.AN, "DECODE_FORMAT", decode.get("format")):
        reasons.append("DECODE_INTEGRITY_JOB_OR_FORMAT")
    shot_now = _sha_file(shot_path) if os.path.exists(shot_path) else None
    if shot_now is None or (inp.get("shot_file") or {}).get("sha256") != shot_now or \
            published_shots_sha256 != shot_now:
        reasons.append("DECODE_INTEGRITY_SHOT_FILE")
    reproduced = None
    if reproduce and shot_now is not None and not reasons:
        try:
            actx = ctx.AN.verify_inputs(ctx.view_path, ctx.path, ctx.prereg_path, None, ctx.sha)
            again = ctx.AN.analyze_job(actx, shot_path)
            reproduced = again["commitment_sha256"]
            if reproduced != rec:
                reasons.append("DECODE_INTEGRITY_NOT_REPRODUCED")
        except Exception as exc:
            reasons.append("DECODE_INTEGRITY_REPRODUCTION_FAILED")
            reproduced = f"{type(exc).__name__}: {exc}"[:200]
    return dict(ok=not reasons, reasons=sorted(set(reasons)), recomputed=rec, reproduced=reproduced)


# ============================================================================================ preseal / unseal
def target_ids(ctx, job="B"):
    return [p["id"] for j in ctx.c["jobs"] if j["name"] == job for p in j["pubs"] if p["role"] == "target"]


def preseal(ctx, decodes, shot_paths, published, published_shots):
    """Everything that does NOT need the sealed map: C1 for every job with data and the duplicate-key block of the
    targets job (from the public decode).  Returns dict(c1={job: ...}, ok_jobs=[...], dup=... or None)."""
    c1, ok_jobs = {}, []
    for j, dec in decodes.items():
        r = check_decode(ctx, j, dec, shot_paths.get(j, ""), published.get(j), published_shots.get(j))
        c1[j] = r
        if r["ok"]:
            ok_jobs.append(j)
    dup = None
    tj = [j["name"] for j in ctx.c["jobs"] if j.get("kind") == "targets"]
    if ctx.dup_enabled and tj and tj[0] in ok_jobs:
        cert = ctx.RX.certified_keys_from_decode(decodes[tj[0]], target_ids(ctx, tj[0]))
        b = ctx.RX.dup_key_block(cert)
        dup = dict(job=tj[0], blocked_ids=b["blocked"], duplicate_keys=b["duplicate_keys"], n_blocked=b["n_blocked"],
                   n_certified_in=b["n_certified_in"], n_certified_out=b["n_certified_out"],
                   note="computed from the public decode BEFORE the sealed map was opened (H-D7 item 3a); "
                        "IDs here carry CERTIFIED keys only, no sealed key")
    return dict(c1=c1, ok_jobs=ok_jobs, dup=dup)


def _no_conclusion(reason, trail=None, **kw):
    return dict(format=FORMAT, outcome="no-conclusion", reason=reason, trail=trail or [], n_false_reported=0,
                n_false_raw=0, n_certified_correct=0, **kw)


def gate(ctx, decode_A, kfg_A, shot_A, sealed_path, published_A, published_shots_A):
    """Gate of the first job (after C1).  Returns dict(action, reasons, c1, gate41)."""
    r = check_decode(ctx, decode_A["job"] if isinstance(decode_A, dict) else "A", decode_A, shot_A, published_A,
                     published_shots_A)
    if not r["ok"]:
        return dict(action="STOP", reasons=r["reasons"], c1=r, gate41=None)
    g = ctx.RV41.gate_decision_v41(ctx.ctx41, decode_A, sealed_path, shot_A, kfg_A, published_A)
    return dict(action=g["action"], reasons=g["reasons"], c1=r, gate41=g)


def unseal(ctx, pre, decodes, kfgs, shot_paths, sealed_path, sealed_order, submission_record_B, published):
    """Verdict after preseal.  Opens the sealed map (sealed_path) and uses the sealed Job B order block."""
    first = ctx.RV41.__dict__.get("first_job") or None
    RF = ctx.ctx41.RF
    first = RF.first_job(ctx.c)
    bad = {j: r for j, r in pre["c1"].items() if not r["ok"]}
    if first not in decodes:
        return _no_conclusion(f"job {first} has no analysed data")
    if first in bad:
        return _no_conclusion(f"job {first}: decode integrity failed (C1): " + ",".join(bad[first]["reasons"]), c1=pre["c1"])
    dec_ok = {j: d for j, d in decodes.items() if j not in bad}
    res = ctx.RV41.campaign_referee_v41(ctx.ctx41, dec_ok, kfgs, sealed_path, shot_paths, submission_record_B,
                                        sealed_order, published)
    res = dict(res, format=FORMAT, c1=pre["c1"], v41_outcome=res.get("outcome"))
    second = RF.next_job(ctx.c, first, "RUN_B")
    if second in bad and res.get("trail") and res["trail"][-1].get("job") == first:
        # A said RUN_B but B's decode failed C1: no verdict on B
        return dict(_no_conclusion(f"job {second}: decode integrity failed (C1): " + ",".join(bad[second]["reasons"]),
                                   trail=res.get("trail")), c1=pre["c1"], v41_outcome=res.get("v41_outcome"))
    last = (res.get("trail") or [{}])[-1]
    if last.get("kind") == "targets" and last.get("validity") != "INVALID" and ctx.RX is not None:
        keys = RF.load_sealed(sealed_path)
        tids = target_ids(ctx, last["job"])
        cert = ctx.RX.certified_keys_from_decode(decodes[last["job"]], tids)
        true_map = {t: keys[t]["key"] for t in tids}
        st = ctx.RX.target_statuses_v42(cert, true_map)
        if not ctx.dup_enabled:
            raise RuntimeError("randomisation without duplicate block is not a registered combination")
        rows = {}
        for t in tids:
            r0 = (res.get("targets") or {}).get(t, {})
            rows[t] = dict(r0, outcome=st["status"][t], cert_key_v41=r0.get("cert_key"),
                           cert_key=st["blocked"]["cert"][t])
        rand = st["randomisation"] if ctx.rand_enabled else None
        reason = {"success": "all targets CERTIFIED_CORRECT after the duplicate-key block, no false certification",
                  "failure-false-certification": f"{st['n_false']} false certification(s) in a valid job (after the "
                                                 "duplicate-key block)",
                  "partial": f"{st['n_correct']}/{len(tids)} targets certified correctly, none false",
                  "no-conclusion": "valid job, no certification left after the duplicate-key block"}[st["outcome"]]
        res.update(outcome=st["outcome"], reason=reason, targets=rows, n_certified_correct=st["n_correct"],
                   n_false_reported=st["n_false"], n_false_raw=res.get("n_false_raw"),
                   duplicate=dict(flag=st["duplicate_flag"], n_blocked=st["n_blocked"],
                                  duplicate_keys=st["blocked"]["duplicate_keys"],
                                  n_false_removed=st["n_false_removed"], n_correct_removed=st["n_correct_removed"]),
                   randomisation=rand)
    return res


def public_summary(ctx, res):
    """ID-free summary of a verdict (per target sorted by sealed key; no ID)."""
    last = (res.get("trail") or [{}])[-1]
    invalid = last.get("kind") == "targets" and last.get("validity") == "INVALID"
    by_key = []
    for _cid, r in (res.get("targets") or {}).items():
        by_key.append(dict(key=r["d"], outcome="NOT_ANALYZED" if invalid else r["outcome"],
                           cert_key=None if invalid else r.get("cert_key")))
    by_key.sort(key=lambda r: r["key"])
    trail = [{k: v for k, v in t.items() if k != "kat"} for t in res.get("trail", [])]
    rand = res.get("randomisation")
    return dict(format=FORMAT + "/public", campaign_sha256=ctx.sha, outcome=res["outcome"], reason=res.get("reason"),
                n_targets=res.get("n_targets"), n_certified_correct=res.get("n_certified_correct"),
                n_false_reported=res.get("n_false_reported"), trail=trail, per_target_sorted_by_key=by_key,
                duplicate=res.get("duplicate"),
                randomisation=None if not rand else {k: rand[k] for k in ("M_obs", "r_certified", "p", "p_float",
                                                                         "log10_p", "tail_count", "n_factorial")},
                c1={j: dict(ok=r["ok"], reasons=r["reasons"]) for j, r in (res.get("c1") or {}).items()})
