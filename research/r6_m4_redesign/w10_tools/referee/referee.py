"""referee.py -- REFEREE tools of R6 campaign v4 (track X3, w10_tools/referee).

The referee is the only role that opens a sealed map (path argument; never a default).  Every output of these
functions that pairs IDs with keys is REFEREE-SIDE material: store it only in a referee_sealed/ directory.

Functions (pure; inputs are the analyst's decode dicts, the campaign JSON and the sealed map):
  load_sealed(path)                       -> {id: {"role", "key"}}
  kat_verdict(cert_key, k)                -> PASS / SWAP_ALARM (k^-1) / PIPELINE_ERROR / NOT_CERTIFIED
  referee_kat(decode, sealed, campaign)   -> KAT rows of one job
  referee_canary(shot_file, campaign)     -> canary recomputed from the per-shot file (independent of the analyst)
  referee_calibration(decode)             -> MCM calibration summary and canary
  gate_decision(decode, kat, campaign)    -> RUN_B / RUN_SECOND_ATTEMPT / STOP (+ reasons), fixed-N v4 gate
  job_b_validity(decode, kat, campaign)   -> VALID / VALID_WITH_WARNING / INVALID (+ reasons)
  referee_targets(decode, sealed, campaign, validity) -> per-target CERTIFIED_CORRECT / FALSE_CERTIFICATION /
                                             NOT_CERTIFIED, n_false, campaign outcome
  campaign_referee(decodes, sealed, campaign) -> walks the registered job graph and returns the campaign outcome:
                                             success / failure-false-certification / partial / no-conclusion
Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import base64
import hashlib
import json

import numpy as np

R = 11
OUTCOMES = ("success", "failure-false-certification", "partial", "no-conclusion")


def inverse_mod(k, r=R):
    return pow(int(k), -1, r)


def _load(obj_or_path):
    if isinstance(obj_or_path, dict):
        return obj_or_path
    with open(obj_or_path) as fh:
        return json.load(fh)


def load_sealed(sealed):
    """Sealed map -> {id: {"role": str|None, "key": int|None}}.  Accepts {"circuits": {id: {...}}} (W6b/W8 form)
    or a flat {id: key}."""
    s = _load(sealed)
    circ = s.get("circuits", s)
    out = {}
    for cid, v in circ.items():
        if isinstance(v, dict):
            k = v.get("key")
            out[str(cid)] = dict(role=v.get("role"), key=None if k in (None, 0, "") else int(k))
        else:
            out[str(cid)] = dict(role=None, key=int(v))
    return out


def kat_verdict(cert_key, k):
    cert_key = int(cert_key or 0)
    if cert_key == int(k):
        return "PASS"
    if cert_key and cert_key == inverse_mod(k):
        return "SWAP_ALARM"
    if cert_key:
        return "PIPELINE_ERROR"
    return "NOT_CERTIFIED"


def _job(campaign, name):
    for j in campaign["jobs"]:
        if j["name"] == name:
            return j
    raise KeyError(name)


def referee_kat(decode, sealed, campaign):
    """KAT verdicts of one job (gate or replica).  KAT tables that were not analysed count as NOT_ANALYZED."""
    keys = load_sealed(sealed)
    campaign = _load(campaign)
    job = _job(campaign, decode["job"])
    rows = {}
    for p in job["pubs"]:
        if p["role"] != "kat":
            continue
        cid = p["id"]
        k = keys[cid]["key"]
        if k is None:
            raise ValueError("sealed map has no key for a KAT")
        t = decode["tables"].get(cid)
        if t is None or t.get("status") != "ANALYZED":
            rows[cid] = dict(k=k, verdict="NOT_ANALYZED", status=None if t is None else t.get("status"))
            continue
        rows[cid] = dict(k=k, verdict=kat_verdict(t["cert_key"], k), cert_key=int(t["cert_key"]),
                         d_hat=int(t["d_hat"]), order_guard_flag=bool(t["order_guard"]["flag"]),
                         rule_s_certified_before_guard=bool(t["rule_s_certified_before_guard"]))
    return rows


def _pattern_cell(s):
    b = [int(c) for c in s]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def referee_canary(shot_file, campaign):
    """Independent canary check from the per-shot export file: modal cell of every calibration PUB == pattern cell."""
    sf = _load(shot_file)
    campaign = _load(campaign)
    pats = campaign["calibration"]["patterns"]
    out = {}
    for rec in sf["pubs"]:
        if rec["id"] in pats:
            raw = base64.b64decode(rec["cells_b64"])
            if hashlib.sha256(raw).hexdigest() != rec["cells_sha256"]:
                out[rec["id"]] = dict(ok=False, reason="sha256 mismatch")
                continue
            x = np.frombuffer(raw, np.uint8).astype(np.int64)
            cnt = np.bincount(x, minlength=256)
            exp = _pattern_cell(pats[rec["id"]])
            out[rec["id"]] = dict(ok=bool(len(x) and int(cnt.argmax()) == exp), modal=int(cnt.argmax()), expected=exp,
                                  frac_expected=float(cnt[exp] / max(1, len(x))))
    return out


def referee_calibration(decode, warn_e=0.05):
    out = {}
    for c, v in decode.get("calibration", {}).items():
        fc = v["first_cycle"]
        out[c] = dict(canary_ok=v["canary_ok"], modal_cell=v["modal_cell"], expected_cell=v["expected_cell"],
                      frac_expected=v["frac_expected"], quantity=fc["quantity"], e_hat=fc["e_hat"],
                      wilson95=fc["wilson95"], warning=bool(fc["wilson95"][1] > warn_e),
                      composite={k: w["e_hat"] for k, w in v["pooled_cycles_1_7"].items()})
    return out


def _flags(decode):
    return decode["job_flags"]


def gate_decision(decode, kat_rows, campaign, canary_recheck=None):
    """Fixed-N v4 gate (SPEC_v4 section 3).  STOP on: incomplete/malformed job, canary failure (analyst or referee
    recheck), SWAP_ALARM, PIPELINE_ERROR, any KF alarm (KF certified, KF independence e-value >= 1/alpha2, KF order
    guard), any order-guard flag in the gate job.  RUN_B iff every KAT is PASS.  Otherwise (some KAT NOT_CERTIFIED,
    no alarm): RUN_SECOND_ATTEMPT if the campaign registers one for this attempt, else STOP."""
    campaign = _load(campaign)
    f = _flags(decode)
    reasons, alarm = [], False
    if not f["complete"]:
        reasons.append("INCOMPLETE_OR_MALFORMED_JOB")
    if not f["canary_present"] or not f["canary_ok"]:
        reasons.append("CANARY_FAILURE")
        alarm = True
    if canary_recheck is not None and not all(v["ok"] for v in canary_recheck.values()):
        reasons.append("CANARY_FAILURE_REFEREE_RECHECK")
        alarm = True
    verdicts = {c: r["verdict"] for c, r in kat_rows.items()}
    if any(v == "SWAP_ALARM" for v in verdicts.values()):
        reasons.append("SWAP_ALARM")
        alarm = True
    if any(v == "PIPELINE_ERROR" for v in verdicts.values()):
        reasons.append("PIPELINE_ERROR")
        alarm = True
    if campaign.get("gate", {}).get("require_kf", True) and not f["kf_present"]:
        reasons.append("KF_MISSING")
        alarm = True
    if f["kf_alarm"]:
        reasons += f["kf_reasons"]
        alarm = True
    if f["n_order_guard_flags"]:
        reasons.append("ORDER_GUARD")
        alarm = True
    n_kat_expected = sum(p["role"] == "kat" for p in _job(campaign, decode["job"])["pubs"])
    all_pass = len(verdicts) == n_kat_expected and n_kat_expected > 0 and all(v == "PASS" for v in verdicts.values())
    if reasons:
        return dict(action="STOP", alarm=alarm, reasons=sorted(set(reasons)), kat=verdicts)
    if all_pass:
        return dict(action="RUN_B", alarm=False, reasons=[], kat=verdicts)
    nxt = next_job(campaign, decode["job"], "RUN_SECOND_ATTEMPT")
    if nxt is not None:
        return dict(action="RUN_SECOND_ATTEMPT", alarm=False, reasons=["KAT_NOT_CERTIFIED"], kat=verdicts, next_job=nxt)
    return dict(action="STOP", alarm=False, reasons=["KAT_NOT_CERTIFIED"], kat=verdicts)


def job_b_validity(decode, kat_rows, campaign, canary_recheck=None):
    """Job B invalidation (blocks only): incomplete/malformed job, canary failure, replica KAT wrong key (SWAP_ALARM /
    PIPELINE_ERROR), KF replica alarm (if a KF PUB is registered in the job), order guard on a non-target PUB."""
    campaign = _load(campaign)
    f = _flags(decode)
    reasons, warn = [], []
    if not f["complete"]:
        reasons.append("INCOMPLETE_OR_MALFORMED_JOB")
    if not f["canary_present"] or not f["canary_ok"]:
        reasons.append("CANARY_FAILURE")
    if canary_recheck is not None and not all(v["ok"] for v in canary_recheck.values()):
        reasons.append("CANARY_FAILURE_REFEREE_RECHECK")
    v = [r["verdict"] for r in kat_rows.values()]
    if any(x in ("SWAP_ALARM", "PIPELINE_ERROR") for x in v):
        reasons.append("REPLICA_KAT_WRONG_KEY")
    if any(x in ("NOT_CERTIFIED", "NOT_ANALYZED") for x in v):
        warn.append("REPLICA_KAT_NOT_CERTIFIED")
    if f["kf_present"] and f["kf_alarm"]:
        reasons += ["KF_REPLICA_" + r for r in f["kf_reasons"]]
    if set(f["order_guard_flagged_roles"]) - {"target"}:
        reasons.append("ORDER_GUARD_NON_TARGET")
    if reasons:
        return dict(validity="INVALID", reasons=sorted(set(reasons)), warnings=warn)
    return dict(validity="VALID_WITH_WARNING" if warn else "VALID", reasons=[], warnings=warn)


def referee_targets(decode, sealed, campaign, validity):
    """Per-target outcomes and the campaign outcome of one target job."""
    keys = load_sealed(sealed)
    campaign = _load(campaign)
    job = _job(campaign, decode["job"])
    rows = {}
    for p in job["pubs"]:
        if p["role"] != "target":
            continue
        cid = p["id"]
        d = keys[cid]["key"]
        t = decode["tables"].get(cid, {})
        if t.get("status") != "ANALYZED":
            out = "NOT_ANALYZED"
        elif t["certified"] and int(t["cert_key"]) == d:
            out = "CERTIFIED_CORRECT"
        elif t["certified"]:
            out = "FALSE_CERTIFICATION"
        else:
            out = "NOT_CERTIFIED"
        rows[cid] = dict(d=d, outcome=out, cert_key=int(t.get("cert_key", 0) or 0), d_hat=t.get("d_hat"),
                         order_guard_flag=bool(t.get("order_guard", {}).get("flag", False)))
    n_t = len(rows)
    n_ok = sum(r["outcome"] == "CERTIFIED_CORRECT" for r in rows.values())
    n_false = sum(r["outcome"] == "FALSE_CERTIFICATION" for r in rows.values())
    val = validity["validity"]
    if val == "INVALID":
        outcome, why = "no-conclusion", "job B invalidated: " + ",".join(validity["reasons"])
    elif n_false:
        outcome, why = "failure-false-certification", f"{n_false} false certification(s) in a valid job"
    elif n_ok == n_t and n_t > 0:
        outcome, why = "success", "all targets CERTIFIED_CORRECT, no false certification, no invalidation"
    elif n_ok:
        outcome, why = "partial", f"{n_ok}/{n_t} targets certified correctly, no false certification"
    else:
        outcome, why = "no-conclusion", "valid job, no target certified"
    return dict(job=decode["job"], rows=rows, n_targets=n_t, n_certified_correct=n_ok,
                n_false_reported=0 if val == "INVALID" else n_false, n_false_raw=n_false,
                validity=validity, outcome=outcome, reason=why)


def next_job(campaign, job_name, decision):
    for j in campaign["jobs"]:
        a = j.get("after")
        if a and a.get("job") == job_name and a.get("decision") == decision:
            return j["name"]
    return None


def first_job(campaign):
    roots = [j["name"] for j in campaign["jobs"] if not j.get("after")]
    if len(roots) != 1:
        raise ValueError("the campaign must have exactly one first job")
    return roots[0]


def campaign_referee(decodes, sealed, campaign, shot_files=None):
    """Walk the registered job graph.  decodes: {job: decode dict} (jobs that were run); shot_files: optional
    {job: export dict or path} for the independent canary recheck.  Returns the campaign verdict."""
    campaign = _load(campaign)
    trail = []
    name = first_job(campaign)
    while True:
        job = _job(campaign, name)
        dec = decodes.get(name)
        if dec is None:
            return dict(outcome="no-conclusion", reason=f"job {name} has no analysed data (not run, cut or lost)",
                        trail=trail, n_false_reported=0, n_false_raw=0, n_certified_correct=0)
        rc = referee_canary(shot_files[name], campaign) if shot_files and name in shot_files else None
        kat = referee_kat(dec, sealed, campaign)
        if job.get("kind") == "gate":
            g = gate_decision(dec, kat, campaign, rc)
            trail.append(dict(job=name, kind="gate", action=g["action"], reasons=g["reasons"], kat=g["kat"]))
            if g["action"] == "STOP":
                return dict(outcome="no-conclusion", reason="gate STOP: " + ",".join(g["reasons"]), alarm=g["alarm"],
                            trail=trail, n_false_reported=0, n_false_raw=0, n_certified_correct=0)
            nxt = next_job(campaign, name, g["action"])
            if nxt is None:
                return dict(outcome="no-conclusion", reason=f"no registered job after {name}:{g['action']}",
                            trail=trail, n_false_reported=0, n_false_raw=0, n_certified_correct=0)
            name = nxt
            continue
        if job.get("kind") == "targets":
            v = job_b_validity(dec, kat, campaign, rc)
            t = referee_targets(dec, sealed, campaign, v)
            trail.append(dict(job=name, kind="targets", validity=v["validity"], reasons=v["reasons"],
                              warnings=v["warnings"], kat={c: r["verdict"] for c, r in kat.items()}))
            return dict(outcome=t["outcome"], reason=t["reason"], trail=trail, targets=t["rows"],
                        n_false_reported=t["n_false_reported"], n_false_raw=t["n_false_raw"],
                        n_certified_correct=t["n_certified_correct"], n_targets=t["n_targets"],
                        alarm=False)
        raise ValueError(f"job {name}: unknown kind {job.get('kind')!r}")


def recheck_decisions(decode, shot_file, rule_obj):
    """Optional referee recheck: re-run the (pinned) rule on the per-shot file and compare with the analyst's decode.
    rule_obj: a RuleS instance loaded by the referee.  Returns the list of IDs whose decision differs."""
    sf = _load(shot_file)
    diff = []
    for rec in sf["pubs"]:
        t = decode["tables"].get(rec["id"])
        if t is None or t.get("status") != "ANALYZED" or t["role"] == "cal":
            continue
        x = np.frombuffer(base64.b64decode(rec["cells_b64"]), np.uint8).astype(np.int64)
        r = rule_obj.decide_cells(x)
        if int(r["d_hat"]) != int(t["d_hat"]) or bool(r["certified"]) != bool(t["rule_s_certified_before_guard"]):
            diff.append(rec["id"])
    return diff


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="referee verdict of a campaign (REFEREE ONLY; output pairs IDs with keys: "
                                             "redirect it into a referee_sealed/ directory)")
    ap.add_argument("--campaign", required=True)
    ap.add_argument("--sealed", required=True)
    ap.add_argument("--decode", nargs="+", required=True, help="decode_<job>.json files of the analyst")
    ap.add_argument("--shots", nargs="*", default=[], help="export files (independent canary recheck)")
    a = ap.parse_args(argv)
    decs = {}
    for p in a.decode:
        d = _load(p)
        decs[d["job"]] = d
    shots = {}
    for p in a.shots:
        s = _load(p)
        shots[s["job"]] = s
    print(json.dumps(campaign_referee(decs, a.sealed, a.campaign, shot_files=shots or None), indent=1))


if __name__ == "__main__":
    main()
