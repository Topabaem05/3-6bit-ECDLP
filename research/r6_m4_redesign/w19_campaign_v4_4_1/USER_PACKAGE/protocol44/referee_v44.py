"""referee_v44.py -- REFEREE wrapper of campaign v4.4 (decisions H-D7 items 1 and 3, H-D8, H-D8a, H-D8b; V-eval4 C1; v4.4 C6/C7/C8).

DECISION-PATH CODE (pinned by the v4.4 registration; listed in RUN_FILES.sha256).  Simulation-tested only;
submits nothing.  Outputs that pair IDs with keys are REFEREE-SIDE material (store them only in referee_sealed/).

It wraps the PINNED v4.1 referee (w13_campaign_v4_1/protocol/referee_v41.py, sha256 = registration pin; it in turn
loads the pinned w11 referee_v4.py, w10 referee.py, the v4.4 kfg_v44.py and pub_order_v41.py) and adds ONLY blocking checks
and the two H-D7 (3) rules.  v4.4 (defects C6 / C7 / C8): the analyst entry point is the pinned analyst_v44.py (rule S v4,
split-free kfg_v44.py, rule_v44_guards.py: order guard WITHOUT the deadzone, R3-SW, R3-MG); C1 recomputes the decode
commitment with analyst_v44's canonical form (guard flags included), checks the kfg_v44 / guards module sha256 inputs and
REPRODUCES decode AND KF-G with that analyst; referee_v41.kfg_check is REPLACED (this file, `kfg_check_v44`) by a check of the
split-free KF-G file (method exchangeable_dm).  Blocking rules:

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
  H-D7 (3a) duplicate-key block on the targets of a VALID Job B (rule_v44_extras.dup_key_block): computed from the
      public decode_B by `final` BEFORE unsealing (preseal), written to publish/dupblock_B.json before opening SIGMA
      and published with outcome.json; applied after unsealing (target_statuses_v42).
  H-D7 (3b) randomisation p-value (rule_v44_extras.perm_pvalue) for every valid Job B: report only.
Blocking only: every addition turns a verdict into no-conclusion or removes a certification, never the reverse.

w14 PART integrate fixes (orchestrator items 2, 3, 5; THEOREM_v4_2 sections B0, B3, B4):
  F9  TWO SEALS.  gate() and the validity phase of unseal() receive the PSI seal only (KAT keys, KF; S0) as a dict;
      unseal() computes Rep (gate RUN_B and Job B VALID) from the PSI seal FIRST, records it, and only then calls
      open_sigma() (the SIGMA seal; s4g_referee.py final, after the decode commitments are public and dupblock_B.json
      is written from the public decode_B before opening SIGMA, then published with outcome.json).  The pinned v4.1
      walk is then repeated on the merged map and must give the same gate action and Job B
      validity (else RuntimeError: fail closed).  The audits' label-invariant target binding must equal SIGMA
      (else no conclusion, reason AUDIT_BINDING_NOT_SIGMA; the p-value is not computed).
  F10 the per-target statuses, the duplicate block and the outcome never depend on the p computation: a failure of
      the exact computation is recorded as p = "NOT COMPUTED" (rule_v44_extras v2).
  F11 outcome label "partial (DUPLICATE_KEY)" when rule (a) blocked >= 1 target of a partial result.
  v4.3 (decision H-D8 item 5; V-eval5 H3H5 finding 3): unseal() calls target_statuses_v42 inside a try; if it raises,
      the statuses, the duplicate block and the outcome are computed again WITHOUT the p computation
      (compute_p=False) and p = "NOT COMPUTED" with the exception type -- a p failure never aborts the per-target
      verdict.  A failure of the statuses themselves still stops the verdict (fail closed, unchanged).
      rule_v44_extras v3 already returns "NOT COMPUTED" for every exception of the p computation.
  F13 EXPORT FIDELITY (INT-E): preseal() takes the referee's re-fetch records (s4g_referee.py refetch: the IBM job of
      the recorded ibm_job_id re-fetched and re-exported with the pinned exporter); a job with data whose record is
      missing or whose re-exported sha256 differs from the published shot file has no verdict: Job A -> gate STOP /
      no conclusion; Job B -> INVALID (no conclusion).
  v4.3.1 (H-D8a; V-eval6 AUDIT L1-N4): unseal() calls open_sigma() ONLY when Job A said RUN_B, Job B passed C1/F13,
      AND psi_phase marked Job B VALID.  If Job A stopped, Job B has no data, Job B failed C1/F13, or psi_phase marked
      Job B INVALID (so outcome == "no-conclusion" and no target can be certified), open_sigma() is NOT called and
      psi_phase["sigma_opened_after"] is False (SIGMA seal stays closed).
  v4.3.2 (H-D8b; V-eval7 AUDIT V7-L2-M1, V7-L2-N2): export_check() fails closed unless refetch["match"] is True, and
      enforces Job B public_submission_sha256 equality and sub_ibm_job_id == refetch["ibm_job_id"] whenever a public
      submission record is supplied or recorded in refetch; unreachable dead code after the L1-N4 early return in
      unseal() is removed.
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


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def kfg_check_v44(ctx, decode, kfg_file, shot_path, published=None):
    """Referee check of one job's v4.4 KF-G file (replaces referee_v41.kfg_check).  `ctx` is the referee_v41.Ctx (pinned
    registration + pinned kfg_v44 as ctx.KG).  published = the PUBLIC record {"decode": sha, "kfg": sha} or None.  The KF-G
    of every KF table is RECOMPUTED from the shot file (full-N counts; row order irrelevant); log E must agree with the file
    to 1e-9 (bit-identical in practice).  Returns dict(alarm, reasons, log_E)."""
    import base64
    import numpy as np
    cfg = ctx.c["kf_g"]
    if kfg_file is None:
        return dict(alarm=True, reasons=["KF_G_FILE_MISSING"], log_E={})
    k = kfg_file if isinstance(kfg_file, dict) else json.load(open(kfg_file))
    reasons = []
    if published is None:
        reasons.append("KF_G_PUBLISHED_RECORD_MISSING")
    elif published.get("kfg") != k.get("commitment_sha256") or published.get("decode") != decode["commitment_sha256"]:
        reasons.append("KF_G_NOT_THE_PUBLISHED_COMMITMENT")
    core = {kk: vv for kk, vv in k.items() if kk != "commitment_sha256"}
    if hashlib.sha256(_canonical(core)).hexdigest() != k.get("commitment_sha256"):
        reasons.append("KF_G_COMMITMENT_MISMATCH")
    if k.get("format") != "r6-campaign-v4.4-kfg/1" or k.get("job") != decode["job"] or \
            k.get("campaign_sha256") != ctx.sha or k.get("decode_commitment_sha256") != decode["commitment_sha256"] or \
            k.get("kfg_module_sha256") != cfg["module_sha256"] or k.get("wrapper_sha256") != cfg["wrapper_sha256"]:
        reasons.append("KF_G_FILE_INCONSISTENT")
    with open(shot_path, "rb") as fh:
        sraw = fh.read()
    if k.get("shot_file_sha256") != hashlib.sha256(sraw).hexdigest():
        reasons.append("KF_G_SHOT_FILE_MISMATCH")
    shots = json.loads(sraw.decode("utf-8"))
    recs = {str(r["id"]): r for r in shots.get("pubs", [])}
    les = {}
    kf_ids = [c for c, t in decode["tables"].items() if t["role"] == "kf"]
    if not kf_ids:
        reasons.append("KF_G_NO_KF_PUB")
    for cid in kf_ids:
        t = decode["tables"][cid]
        if t.get("status") != "ANALYZED" or not decode["job_flags"]["complete"] or cid not in recs:
            reasons.append("KF_G_NOT_ANALYZED")
            continue
        raw = base64.b64decode(recs[cid]["cells_b64"])
        if hashlib.sha256(raw).hexdigest() != recs[cid]["cells_sha256"]:
            reasons.append("KF_G_SHOT_FILE_MISMATCH")
            continue
        x = np.frombuffer(raw, np.uint8).astype(np.int64)
        r = ctx.KG.kfg_table(x, float(cfg["alpha_KF"]))
        les[cid] = r["log_E"]
        row = k.get("kf", {}).get(cid)
        if row is None or abs(float(row.get("log_E", np.inf)) - r["log_E"]) > 1e-9 or bool(row.get("alarm")) != r["alarm"]:
            reasons.append("KF_G_RECHECK_MISMATCH")
        if r["alarm"]:
            reasons.append("KF_G_ALARM")
    if k.get("alarm"):
        reasons += [x for x in k.get("reasons", [])] or ["KF_G_ALARM"]
    return dict(alarm=bool(reasons), reasons=sorted(set(reasons)), log_E=les)


class Ctx44:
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
        self.RV41 = load_verified(os.path.join(r6_dir, rel), pin, "referee_v41_pinned_by_v44")
        self.ctx41 = self.RV41.Ctx(campaign_path, campaign_sha256, r6_dir)      # loads the pinned kfg_v44 as ctx41.KG
        self.RV41.kfg_check = kfg_check_v44            # v4.4: the split-free KF-G check replaces referee_v41.kfg_check
        an_rel = self.c["analyst"]["module_file_rel"]
        if self.c["pins"][an_rel] != self.c["analyst"]["module_sha256"]:
            raise RuntimeError("registration: analyst_v44.py pin differs from analyst.module_sha256")
        self.AN = load_verified(os.path.join(r6_dir, an_rel), self.c["analyst"]["module_sha256"], "analyst_pinned_by_v44")
        self.analyst_dir = os.path.dirname(os.path.join(r6_dir, an_rel))
        prereg_rel = self.c["rule"]["prereg_file_rel"]
        self.prereg_path = os.path.join(r6_dir, prereg_rel)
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
                                    "rule_v44_extras_pinned_by_v42")
        self.dup_enabled = bool(dk.get("enabled"))
        self.rand_enabled = bool(rs.get("enabled"))
        ef = ((self.c.get("operator_chain") or {}).get("export_fidelity") or {})
        self.export_required = bool(ef.get("required"))                   # F13 (registration block)


# ============================================================================================ C1 decode integrity
def recompute_decode_commitment(ctx, decode):
    """the analyst's own commitment function (analyst_v44.CORE_FIELDS, canonical form), recomputed from the decode content
    with the REGISTRATION sha256 (not the decode's own field)."""
    core = {c: {k: t.get(k) for k in ctx.AN.CORE_FIELDS} for c, t in decode["tables"].items()}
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
                prereg_sha256=ctx.c["rule"]["prereg_sha256"], rule_module_sha256=ctx.c["rule"]["module_sha256"],
                kfg_module_sha256=ctx.c["kf_g"]["module_sha256"], guards_module_sha256=ctx.c["guards_v44"]["module_sha256"])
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
            actx = ctx.AN.verify_inputs(ctx.view_path, ctx.path, ctx.prereg_path, ctx.sha, ctx.analyst_dir)
            again, kfg_again = ctx.AN.analyze_job(actx, shot_path)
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


def export_check(job, refetch, published_shots_sha256, public_submission_sha256=None, sub_ibm_job_id=None):
    """F13 (INT-E) + H-D8b (V7-L2-M1).  refetch = the referee's re-fetch record of this job (s4g_referee.py refetch)
    or None.  Enforces refetch['match'] is True and (for Job B / when supplied or present in refetch) binds both
    public_submission_sha256 and sub_ibm_job_id to the re-fetch record."""
    if not isinstance(refetch, dict):
        return dict(ok=False, reasons=["EXPORT_FIDELITY_NOT_CHECKED"])
    reasons = []
    if refetch.get("job") != job:
        reasons.append("EXPORT_FIDELITY_RECORD_OF_ANOTHER_JOB")
    if refetch.get("state") != "DONE":
        reasons.append("EXPORT_FIDELITY_REFETCH_FAILED")
    if not published_shots_sha256 or refetch.get("reexport_sha256") != published_shots_sha256:
        reasons.append("EXPORT_FIDELITY_MISMATCH")
    if refetch.get("ibm_job_id") is None or refetch.get("ibm_job_id") != refetch.get("recorded_ibm_job_id"):
        reasons.append("EXPORT_FIDELITY_JOB_ID")
    if refetch.get("match") is not True:
        reasons.append("EXPORT_FIDELITY_MATCH_FALSE")
    if (public_submission_sha256 is not None or sub_ibm_job_id is not None or
            refetch.get("public_submission_sha256") is not None):
        if not public_submission_sha256 or refetch.get("public_submission_sha256") != public_submission_sha256:
            reasons.append("EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH")
        if not sub_ibm_job_id or sub_ibm_job_id != refetch.get("ibm_job_id"):
            reasons.append("EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH")
    return dict(ok=not reasons, reasons=sorted(set(reasons)), ibm_job_id=refetch.get("ibm_job_id"),
                reexport_sha256=refetch.get("reexport_sha256"), published_sha256=published_shots_sha256,
                public_submission_sha256=refetch.get("public_submission_sha256"), match=refetch.get("match"))


def preseal(ctx, decodes, shot_paths, published, published_shots, refetch=None, public_submissions=None):
    """Everything that does NOT need any seal: export fidelity (F13 + V7-L2-M1) and C1 for every job with data, and
    the duplicate-key block of the targets job (from the public decode).  Returns dict(c1={job: ...}, export={job: ...},
    ok_jobs=[...], dup=... or None).  refetch=None (no export-fidelity block requested) skips F13."""
    c1, ok_jobs, exp = {}, [], {}
    for j, dec in decodes.items():
        r = check_decode(ctx, j, dec, shot_paths.get(j, ""), published.get(j), published_shots.get(j))
        if refetch is not None:
            ps_info = (public_submissions or {}).get(j) or {}
            e = export_check(j, refetch.get(j), published_shots.get(j),
                             public_submission_sha256=ps_info.get("sha256"),
                             sub_ibm_job_id=ps_info.get("ibm_job_id"))
            exp[j] = e
            if not e["ok"]:
                r = dict(r, ok=False, reasons=sorted(set(r["reasons"] + e["reasons"])))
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
    return dict(c1=c1, export=exp, ok_jobs=ok_jobs, dup=dup)


def _no_conclusion(reason, trail=None, **kw):
    return dict(format=FORMAT, outcome="no-conclusion", reason=reason, trail=trail or [], n_false_reported=0,
                n_false_raw=0, n_certified_correct=0, **kw)


def gate(ctx, decode_A, kfg_A, shot_A, psi_map, published_A, published_shots_A, refetch_A=None):
    """Gate of the first job (after F13 and C1).  psi_map: the PSI seal (dict; F9: the gate never sees sigma).
    refetch_A: the referee's re-fetch record of job A (F13; None = not requested).  Returns dict(action, reasons, c1,
    export, gate41)."""
    job = decode_A["job"] if isinstance(decode_A, dict) else "A"
    r = check_decode(ctx, job, decode_A, shot_A, published_A, published_shots_A)
    e = export_check(job, refetch_A, published_shots_A) if refetch_A is not None or getattr(ctx, "export_required",
                                                                                            False) else None
    if e is not None and not e["ok"]:
        r = dict(r, ok=False, reasons=sorted(set(r["reasons"] + e["reasons"])))
    if not r["ok"]:
        return dict(action="STOP", reasons=r["reasons"], c1=r, export=e, gate41=None)
    _psi_only(psi_map, ctx)
    g = ctx.RV41.gate_decision_v41(ctx.ctx41, decode_A, psi_map, shot_A, kfg_A, published_A)
    return dict(action=g["action"], reasons=g["reasons"], c1=r, export=e, gate41=g)


def _psi_only(psi_map, ctx):
    """F9: the map handed to gate / validity code holds no target entry."""
    tids = set(target_ids(ctx, [j["name"] for j in ctx.c["jobs"] if j.get("kind") == "targets"][0]))
    circ = psi_map.get("circuits", psi_map) if isinstance(psi_map, dict) else None
    if not isinstance(circ, dict) or set(circ) & tids:
        raise RuntimeError("the gate / validity phase received a map with target entries (PSI seal expected)")


def unseal(ctx, pre, decodes, kfgs, shot_paths, psi_map, open_sigma, sealed_order, submission_record_B, published,
           binding=None):
    """Verdict after preseal.  F9: (1) PSI phase -- gate and Job B validity from the PSI seal only (Rep is fixed here);
    (2) open_sigma() -> SIGMA seal; (3) the pinned v4.1 walk on the merged map (must agree with (1)); (4) v4.2 statuses
    (duplicate block, outcome, then the p-value).  binding: the audits' label-invariant target binding {ID: key}
    (computed before the SIGMA seal is opened) or None."""
    RF = ctx.ctx41.RF
    first = RF.first_job(ctx.c)
    bad = {j: r for j, r in pre["c1"].items() if not r["ok"]}
    if first not in decodes:
        return _no_conclusion(f"job {first} has no analysed data")
    if first in bad:
        return _no_conclusion(f"job {first}: decode integrity / export fidelity failed (C1 / F13): " +
                              ",".join(bad[first]["reasons"]), c1=pre["c1"], export=pre.get("export"))
    _psi_only(psi_map, ctx)
    # ---------------------------------------------------------------- (1) PSI phase: Rep before sigma
    gA = ctx.RV41.gate_decision_v41(ctx.ctx41, decodes[first], psi_map, shot_paths[first], kfgs.get(first),
                                    published.get(first))
    second = RF.next_job(ctx.c, first, "RUN_B")
    psi_phase = dict(gate_action=gA["action"], gate_reasons=gA["reasons"], validity=None, validity_reasons=None)
    vB, katB = None, None
    if gA["action"] == "RUN_B" and second in decodes and second not in bad:
        vB, katB = ctx.RV41.job_b_validity_v41(ctx.ctx41, decodes[second], psi_map, shot_paths[second],
                                               kfgs.get(second), submission_record_B, sealed_order,
                                               published.get(second))
        psi_phase.update(validity=vB["validity"], validity_reasons=vB["reasons"])
    # v4.3.1 (H-D8a, L1-N4): do NOT call open_sigma() unless Job A said RUN_B, Job B passed C1/F13, AND psi_phase
    # marked Job B VALID (otherwise no target can be certified and outcome == "no-conclusion"; leave SIGMA closed).
    trail_A = [dict(job=first, kind="gate", action=gA["action"], frozen_action=gA["frozen_action"],
                    reasons=gA["reasons"], kat=gA["kat"])]
    if gA["action"] != "RUN_B":
        psi_phase["sigma_opened_after"] = False
        return dict(_no_conclusion("gate STOP: " + ",".join(gA["reasons"]), trail=trail_A),
                    c1=pre["c1"], export=pre.get("export"), v41_outcome="no-conclusion", psi_phase=psi_phase)
    if second is None or second not in decodes:
        psi_phase["sigma_opened_after"] = False
        return dict(_no_conclusion(f"job {second} has no analysed data", trail=trail_A),
                    c1=pre["c1"], export=pre.get("export"), v41_outcome="no-conclusion", psi_phase=psi_phase)
    if second in bad:
        psi_phase["sigma_opened_after"] = False
        why = ",".join(bad[second]["reasons"])
        kinds = [k for k, pfx in (("decode integrity (C1)", "DECODE_INTEGRITY"), ("export fidelity (F13)",
                                                                                   "EXPORT_FIDELITY"))
                 if any(x.startswith(pfx) for x in bad[second]["reasons"])]
        kind = " and ".join(kinds) or "decode integrity (C1)"
        return dict(_no_conclusion(f"job {second} INVALID: {kind} failed: {why}", trail=trail_A + [dict(
            job=second, kind="targets", validity="INVALID", reasons=bad[second]["reasons"])]), c1=pre["c1"],
            export=pre.get("export"), v41_outcome="no-conclusion", psi_phase=psi_phase)
    if psi_phase.get("validity") != "VALID":
        psi_phase["sigma_opened_after"] = False
        trail_B = trail_A + [dict(job=second, kind="targets", validity=vB["validity"],
                                  frozen_validity=vB["frozen_validity"], reasons=vB["reasons"],
                                  warnings=vB["warnings"], kat={c: r["verdict"] for c, r in katB.items()})]
        return dict(_no_conclusion(f"job {second} invalidated: " + ",".join(vB["reasons"]), trail=trail_B,
                                   n_targets=len(target_ids(ctx, second))),
                    c1=pre["c1"], export=pre.get("export"), v41_outcome="no-conclusion", psi_phase=psi_phase)
    psi_phase["sigma_opened_after"] = True
    # ---------------------------------------------------------------- (2) SIGMA seal (only for VALID Job B)
    sigma = open_sigma()
    merged = {"circuits": dict(psi_map.get("circuits", psi_map))}
    for k, v in sigma.get("circuits", sigma).items():
        if k in merged["circuits"]:
            raise RuntimeError("an ID is in both seals")
        merged["circuits"][k] = v
    dec_ok = {j: d for j, d in decodes.items() if j not in bad}
    res = ctx.RV41.campaign_referee_v41(ctx.ctx41, dec_ok, kfgs, merged, shot_paths, submission_record_B,
                                        sealed_order, published)
    res = dict(res, format=FORMAT, c1=pre["c1"], export=pre.get("export"), v41_outcome=res.get("outcome"),
               psi_phase=psi_phase)
    tr = res.get("trail") or []
    if tr and tr[0].get("action") != psi_phase["gate_action"]:
        raise RuntimeError("gate action differs between the PSI phase and the merged map (fail closed)")
    if len(tr) > 1 and tr[1].get("validity") != psi_phase["validity"]:
        raise RuntimeError("Job B validity differs between the PSI phase and the merged map (fail closed)")
    last = tr[-1] if tr else {}
    if last.get("kind") == "targets" and last.get("validity") != "INVALID" and ctx.RX is not None:
        tids = target_ids(ctx, last["job"])
        true_map = {t: merged["circuits"][t]["key"] for t in tids}
        if binding is not None and any(binding.get(t) != true_map[t] for t in tids):
            return dict(_no_conclusion("audit target binding differs from the SIGMA seal (AUDIT_BINDING_NOT_SIGMA): "
                                       "the instance's circuits do not carry the sealed keys; randomisation NOT "
                                       "COMPUTED", trail=tr), c1=pre["c1"], export=pre.get("export"),
                        v41_outcome=res.get("v41_outcome"), psi_phase=psi_phase,
                        randomisation=dict(computed=False, p="NOT COMPUTED", reason="AUDIT_BINDING_NOT_SIGMA"))
        cert = ctx.RX.certified_keys_from_decode(decodes[last["job"]], tids)
        try:
            st = ctx.RX.target_statuses_v42(cert, true_map)
        except Exception as exc:                  # v4.3 (H-D8 item 5): a p failure never aborts the per-target verdict
            st = ctx.RX.target_statuses_v42(cert, true_map, compute_p=False)   # statuses only; raises if THEY fail
            why = "P_COMPUTATION_RAISED_IN_target_statuses_v42"
            try:
                st["randomisation"] = ctx.RX.not_computed_record(st["blocked"]["cert"], true_map, None, exc=exc,
                                                                 reason=why)
            except Exception:
                st["randomisation"] = dict(computed=False, p="NOT COMPUTED", p_float=None, log10_p=None, M_obs=None,
                                           r_certified=None, error_type=type(exc).__name__,
                                           error=type(exc).__name__, reason=why)
        if not ctx.dup_enabled:
            raise RuntimeError("randomisation without duplicate block is not a registered combination")
        rows = {}
        for t in tids:
            r0 = (res.get("targets") or {}).get(t, {})
            rows[t] = dict(r0, outcome=st["status"][t], cert_key_v41=r0.get("cert_key"),
                           cert_key=st["blocked"]["cert"][t])
        rand = st["randomisation"] if ctx.rand_enabled else None
        partial_dup = getattr(ctx.RX, "PARTIAL_DUP", "partial (DUPLICATE_KEY)")
        reason = {"success": "all targets CERTIFIED_CORRECT after the duplicate-key block, no false certification",
                  "failure-false-certification": f"{st['n_false']} false certification(s) in a valid job (after the "
                                                 "duplicate-key block)",
                  "partial": f"{st['n_correct']}/{len(tids)} targets certified correctly, none false",
                  partial_dup: f"{st['n_correct']}/{len(tids)} targets certified correctly, none false after the "
                               f"duplicate-key block; DUPLICATE_KEY: {st['n_blocked']} target(s) blocked "
                               f"({st['n_false_removed']} false / {st['n_correct_removed']} correct certification(s) "
                               "removed): evidence that the v4.1 path or (C_tau) failed for >= 1 target; no "
                               "conditional per-key guarantee for the remaining certifications",
                  "no-conclusion": "valid job, no certification left after the duplicate-key block"}[st["outcome"]]
        res.update(outcome=st["outcome"], outcome_base=st.get("outcome_base", st["outcome"]),
                   flags=st.get("flags", []), reason=reason, targets=rows, n_certified_correct=st["n_correct"],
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
    keys_r = ("M_obs", "r_certified", "p", "p_float", "log10_p", "tail_count", "n_factorial", "computed", "error",
              "error_type", "reason")
    return dict(format=FORMAT + "/public", campaign_sha256=ctx.sha, outcome=res["outcome"], reason=res.get("reason"),
                outcome_base=res.get("outcome_base", res["outcome"]), flags=res.get("flags", []),
                psi_phase=res.get("psi_phase"),
                export={j: dict(ok=r["ok"], reasons=r["reasons"]) for j, r in (res.get("export") or {}).items()},
                n_targets=res.get("n_targets"), n_certified_correct=res.get("n_certified_correct"),
                n_false_reported=res.get("n_false_reported"), trail=trail, per_target_sorted_by_key=by_key,
                duplicate=res.get("duplicate"),
                randomisation=None if not rand else {k: rand.get(k) for k in keys_r if k in rand},
                c1={j: dict(ok=r["ok"], reasons=r["reasons"]) for j, r in (res.get("c1") or {}).items()})
