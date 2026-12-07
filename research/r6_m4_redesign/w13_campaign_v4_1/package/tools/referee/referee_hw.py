"""referee_hw.py -- HARDENED referee of campaign v4 (w12).  REFEREE ONLY: outputs pair IDs with keys.

Decision code is NOT re-implemented: the pinned rev-1 referee (w11_campaign_v4/referee_v4.py, which itself loads the
pinned w10_tools/referee/referee.py) is executed byte-identically from tools/frozen/ after its sha256 has been checked
against the PINNED campaign.  This wrapper only adds checks that refuse or block:

  (1) mandatory campaign sha256 (PinnedCampaign only; CLI --campaign-sha256 / --campaign-sha256-file);
  (2) BEFORE the sealed map is opened, the decode inputs are compared with the registration and the operator
      manifest: decode.inputs.{campaign, prereg, rule module, analyst module, analyst view} sha256 = registration;
      decode.inputs.shot_file.sha256 = sha256 of the shot file the referee reads = operator manifest; the shot file
      belongs to this campaign and job, every PUB has a verified circuit metadata id, per-PUB cells sha256 recompute,
      PUB IDs = registered order = manifest; the exporter is the pinned one; the decode commitment recomputes and
      equals the PUBLISHED commitment -- the referee passes the commitments file(s) AS DOWNLOADED FROM THE PUBLIC
      RECORD (w13 fix: never the analyst's or operator's local copy; --public-commitment JOB=HEX additionally pins
      each value read off the public record); decoded jobs = exported jobs (no selective reporting); optional preflight
      record (allow-list sha256, staged analyst package hashes) agrees.  Any difference -> RefereeInputError
      (no verdict; the campaign result is "no conclusion").
  * registered outcome table: target rows of an INVALID job are reported as NOT_ANALYZED (the raw frozen value is kept
    in raw_outcome, referee-side); campaign outcome and reported false-certification count are unchanged.
  (6) amendment hook: if the campaign carries an active "amendment.frames" block, the F-C frame rule of
      kf_gap/mitigation/THEOREM_FRAME.md is applied on top of the frozen per-PUB verdicts (blocks only).  Without the
      block nothing changes.
Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import importlib.util
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_TOOLS = os.path.dirname(_HERE)


def _common(name):
    key = f"w12_common_{name}"
    mod = sys.modules.get(key)
    if mod is None:
        spec = importlib.util.spec_from_file_location(key, os.path.join(_TOOLS, "common", f"{name}.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[key] = mod
        spec.loader.exec_module(mod)
    return mod


P = _common("pinning")
AM = _common("amendment")
PinError = P.PinError
RV4_PIN = "w11_campaign_v4/referee_v4.py"
RF_PIN = "w10_tools/referee/referee.py"
EXPORT_PIN = "w10_tools/operator/export_shots.py"
PIN_ANALYST = "w10_tools/analyst/analyst.py"
PIN_RULE = "w10_tools/analyst/rule_s_v3.py"
PIN_PREREG = "w10_tools/analyst/prereg_rule_s_v3.json"
DECODE_FORMAT = "r6-campaign-v4-decode/1"
SHOT_FORMAT = "r6-campaign-v4-shots/1"
MANIFEST_FORMAT = "r6-campaign-v4-operator-manifest/1"
COMMITMENTS_FORMAT = "r6-campaign-v4-commitments/1"
PREFLIGHT_FORMAT = "r6-campaign-v4-preflight/1"
R = 11


class RefereeInputError(RuntimeError):
    def __init__(self, problems):
        self.problems = sorted(set(problems))
        super().__init__("referee inputs refused: " + ", ".join(self.problems))


def _obj(x):
    """dict -> dict; bytes -> parsed; path -> parsed (bytes kept)."""
    if isinstance(x, dict):
        return x, None
    raw = x if isinstance(x, (bytes, bytearray)) else P.read_bytes(x)
    return json.loads(bytes(raw).decode("utf-8")), bytes(raw)


# ============================================================================================ commitments
CM = _common("commitment")
recompute_commitment = CM.recompute_commitment


# ============================================================================================ (2) input check
def _pin_or_none(campaign, rel):
    return (campaign.get("pins") or {}).get(rel)


def verify_inputs(campaign, decodes, shot_files, manifest, published_commitments, preflight_records=None):
    """Compare every input of the decodes with the registration and the operator manifest.  Raises
    RefereeInputError(problems) on any difference.  Returns a report (hashes only, no IDs) and the parsed shot
    files (from the verified bytes) under the private key '_shots'."""
    P.require_pinned(campaign)
    exp = campaign.sha256
    prob = []
    jobs = {j["name"]: j for j in campaign["jobs"]}
    rule, an = campaign.get("rule", {}), campaign.get("analyst", {})
    reg = dict(prereg=rule.get("prereg_sha256"), rule=rule.get("module_sha256"), analyst=an.get("module_sha256"),
               view=an.get("analyst_view_sha256"), export=_pin_or_none(campaign, EXPORT_PIN))
    for name, pin_key in (("analyst", PIN_ANALYST), ("rule", PIN_RULE), ("prereg", PIN_PREREG)):
        pv = _pin_or_none(campaign, pin_key)
        if pv is not None and pv != reg[name]:
            prob.append(f"REGISTRATION_INCONSISTENT_{name.upper()}_PIN")
    if not all(reg[k] for k in ("prereg", "rule", "analyst", "view")):
        prob.append("REGISTRATION_MISSING_ANALYST_PACKAGE_PINS")
    if manifest.get("format") != MANIFEST_FORMAT:
        prob.append("MANIFEST_FORMAT")
    if manifest.get("campaign_sha256") != exp:
        prob.append("MANIFEST_CAMPAIGN_SHA256")
    mjobs = manifest.get("jobs", {}) or {}
    pc = published_commitments or {}
    if pc.get("format") != COMMITMENTS_FORMAT or pc.get("campaign_sha256") != exp:
        prob.append("PUBLISHED_COMMITMENTS_FORMAT_OR_CAMPAIGN")
    pcm = pc.get("commitments", {}) or {}
    if set(decodes) != set(mjobs):
        prob.append("DECODED_JOBS_DIFFER_FROM_EXPORTED_JOBS")
    if set(shot_files) != set(decodes):
        prob.append("SHOT_FILES_DIFFER_FROM_DECODED_JOBS")
    if set(pcm) != set(decodes):
        prob.append("PUBLISHED_COMMITMENT_JOBS_DIFFER")
    shots_parsed, rep_jobs = {}, {}
    for job, dec in sorted(decodes.items()):
        tag = f":{job}"
        if dec.get("format") != DECODE_FORMAT or dec.get("job") != job or job not in jobs:
            prob.append("DECODE_FORMAT_OR_JOB" + tag)
            continue
        inp = dec.get("inputs", {}) or {}
        for field, want, code in (("campaign_sha256", exp, "DECODE_CAMPAIGN_SHA256"),
                                  ("prereg_sha256", reg["prereg"], "DECODE_PREREG_SHA256"),
                                  ("rule_module_sha256", reg["rule"], "DECODE_RULE_MODULE_SHA256"),
                                  ("analyst_module_sha256", reg["analyst"], "DECODE_ANALYST_MODULE_SHA256"),
                                  ("analyst_view_sha256", reg["view"], "DECODE_ANALYST_VIEW_SHA256")):
            if inp.get(field) != want:
                prob.append(code + tag)
        try:
            recomputed = recompute_commitment(dec)
        except (KeyError, TypeError, AttributeError):
            recomputed = None
        if recomputed != dec.get("commitment_sha256"):
            prob.append("DECODE_COMMITMENT_RECOMPUTE" + tag)
        if pcm.get(job) != dec.get("commitment_sha256"):
            prob.append("PUBLISHED_COMMITMENT_MISMATCH" + tag)
        if job not in shot_files or job not in mjobs:
            continue
        try:
            raw = shot_files[job] if isinstance(shot_files[job], (bytes, bytearray)) else P.read_bytes(shot_files[job])
            ssha = P.sha256_bytes(bytes(raw))
            sf = json.loads(bytes(raw).decode("utf-8"))
        except (OSError, ValueError):
            prob.append("SHOT_FILE_UNREADABLE" + tag)
            continue
        if ssha != (inp.get("shot_file") or {}).get("sha256"):
            prob.append("DECODE_SHOT_FILE_SHA256" + tag)
        if ssha != mjobs[job].get("shot_file_sha256"):
            prob.append("MANIFEST_SHOT_FILE_SHA256" + tag)
        if sf.get("format") != SHOT_FORMAT or sf.get("job") != job:
            prob.append("SHOT_FILE_FORMAT_OR_JOB" + tag)
        if sf.get("campaign_sha256") != exp:
            prob.append("SHOT_FILE_CAMPAIGN_SHA256" + tag)
        if reg["export"] is not None and sf.get("exporter_sha256") != reg["export"]:
            prob.append("SHOT_FILE_EXPORTER_NOT_PINNED" + tag)
        pubs = sf.get("pubs", []) or []
        if not pubs or not all(p.get("metadata_id_checked") is True for p in pubs):
            prob.append("SHOT_FILE_METADATA_ID_NOT_VERIFIED" + tag)
        for p in pubs:
            try:
                if hashlib.sha256(base64.b64decode(p["cells_b64"])).hexdigest() != p["cells_sha256"]:
                    prob.append("SHOT_CELLS_SHA256" + tag)
                    break
            except (KeyError, ValueError, TypeError):
                prob.append("SHOT_CELLS_SHA256" + tag)
                break
        ids = [str(p.get("id")) for p in pubs]
        if ids != [str(p["id"]) for p in jobs[job]["pubs"]]:
            prob.append("SHOT_FILE_PUB_ORDER_NOT_REGISTERED" + tag)
        if ids != [str(p.get("id")) for p in mjobs[job].get("pubs", [])]:
            prob.append("SHOT_FILE_PUB_ORDER_DIFFERS_FROM_MANIFEST" + tag)
        shots_parsed[job] = sf
        rep_jobs[job] = dict(shot_file_sha256=ssha, commitment_sha256=dec.get("commitment_sha256"),
                             decode_inputs={k: inp.get(k) for k in ("campaign_sha256", "prereg_sha256",
                                                                    "rule_module_sha256", "analyst_module_sha256",
                                                                    "analyst_view_sha256")})
    for k, rec in enumerate(preflight_records or []):
        if rec.get("format") != PREFLIGHT_FORMAT or rec.get("campaign_sha256") != exp:
            prob.append(f"PREFLIGHT_RECORD_FORMAT_OR_CAMPAIGN:{k}")
            continue
        if rec.get("allowlist_sha256") != an.get("allowlist_sha256"):
            prob.append(f"PREFLIGHT_ALLOWLIST_SHA256:{k}")
        st = rec.get("package_sha256", {}) or {}
        for role, want in (("analyst", reg["analyst"]), ("rule", reg["rule"]), ("prereg", reg["prereg"]),
                           ("view", reg["view"])):
            if st.get(role) != want:
                prob.append(f"PREFLIGHT_PACKAGE_{role.upper()}:{k}")
        for job, c in (rec.get("commitments") or {}).items():
            if job in decodes and decodes[job].get("commitment_sha256") != c:
                prob.append(f"PREFLIGHT_COMMITMENT:{job}")
        for job, s in (rec.get("shot_file_sha256") or {}).items():
            if job in rep_jobs and rep_jobs[job]["shot_file_sha256"] != s:
                prob.append(f"PREFLIGHT_SHOT_FILE:{job}")
    if prob:
        raise RefereeInputError(prob)
    return dict(campaign_sha256=exp, registration=reg, jobs=rep_jobs, n_preflight_records=len(preflight_records or []),
                manifest_jobs=sorted(mjobs), _shots=shots_parsed)


# ============================================================================================ frozen referee
def load_frozen_referee(campaign, frozen_dir=None):
    base = frozen_dir or P.frozen_dir_default()
    rv4 = P.load_frozen(campaign, RV4_PIN, "frozen_referee_v4", base)
    rf = rv4.load_x3(campaign, r6_dir=base)            # pinned check of referee.py inside the frozen wrapper
    return rv4, rf


# ============================================================================================ (6) frames
def _frame_sets(campaign, sealed_raw, cfg):
    """Validate the sealed frame links; returns {job: {target id: [(pub id, c)]}} (c = 1 first)."""
    circ = sealed_raw.get("circuits", sealed_raw)
    jobs = {j["name"]: j for j in campaign["jobs"]}
    out, prob = {}, []
    for jn in cfg["jobs"]:
        tp = [str(p["id"]) for p in jobs[jn]["pubs"] if p["role"] == "target"]
        orig = [c for c in tp if isinstance(circ.get(c), dict) and circ[c].get("role") == "target"]
        frames = {c: circ[c] for c in tp if isinstance(circ.get(c), dict) and circ[c].get("role") == "frame"}
        if len(orig) + len(frames) != len(tp):
            prob.append(f"SEALED_FRAME_MAP_UNKNOWN_TARGET_PUB:{jn}")
        sets = {t: [(t, 1)] for t in orig}
        for fid, fv in frames.items():
            t, cval = fv.get("target"), fv.get("c")
            if t not in sets or not isinstance(cval, int) or not 2 <= cval <= R - 1:
                prob.append(f"SEALED_FRAME_LINK_INVALID:{jn}")
                continue
            d = circ[t].get("key")
            if d is None or fv.get("key") != (cval * int(d)) % R:
                prob.append(f"SEALED_FRAME_KEY_INCONSISTENT:{jn}")
            sets[t].append((fid, cval))
        for t, lst in sets.items():
            cs = [c for _, c in lst]
            if len(lst) != cfg["F"] or len(set(cs)) != len(cs):
                prob.append(f"SEALED_FRAME_COUNT_OR_MULTIPLIERS:{jn}")
        out[jn] = {t: [lst[0]] + sorted(lst[1:], key=lambda x: x[1]) for t, lst in sets.items()}
    if prob:
        raise RefereeInputError(prob)
    return out


def _apply_frames(v, decodes, campaign, keys, frame_sets, cfg):
    last = v["trail"][-1]
    job = last["job"]
    if last.get("kind") != "targets" or job not in frame_sets:
        return v
    dec = decodes[job]
    sets = frame_sets[job]
    validity, reasons = last["validity"], list(last.get("reasons", []))
    rows, n_alarm = {}, 0
    for t, lst in sets.items():
        tabs = [dec["tables"].get(fid, {}) for fid, _ in lst]
        labels = [int(tb.get("cert_key", 0) or 0) if tb.get("status") == "ANALYZED" and tb.get("certified") else 0
                  for tb in tabs]
        fr = AM.frame_report(labels, [c for _, c in lst])
        n_alarm += int(fr["alarm"])
        d = keys[t]["key"]
        if not all(tb.get("status") == "ANALYZED" for tb in tabs):
            raw = "NOT_ANALYZED"
        elif fr["reported"] and fr["reported"] == d:
            raw = "CERTIFIED_CORRECT"
        elif fr["reported"]:
            raw = "FALSE_CERTIFICATION"
        else:
            raw = "NOT_CERTIFIED"
        rows[t] = dict(d=d, outcome=raw, cert_key=fr["reported"], frame_labels=labels,
                       frame_multipliers=[c for _, c in lst], frame_consistent=fr["consistent"],
                       frame_alarm=fr["alarm"])
    if cfg["frame_alarm"] and n_alarm and validity != "INVALID":
        validity = "INVALID"
        reasons = sorted(set(reasons + ["FRAME_ALARM"]))
    n_t = len(rows)
    n_ok = sum(r["outcome"] == "CERTIFIED_CORRECT" for r in rows.values())
    n_false = sum(r["outcome"] == "FALSE_CERTIFICATION" for r in rows.values())
    if validity == "INVALID":
        outcome, why = "no-conclusion", "job B invalidated: " + ",".join(reasons)
    elif n_false:
        outcome, why = "failure-false-certification", f"{n_false} false certification(s) in a valid job (frame rule)"
    elif n_ok == n_t and n_t > 0:
        outcome, why = "success", "all targets CERTIFIED_CORRECT under the frame rule, no false certification"
    elif n_ok:
        outcome, why = "partial", f"{n_ok}/{n_t} targets certified correctly under the frame rule, none false"
    else:
        outcome, why = "no-conclusion", "valid job, no target certified under the frame rule"
    v["per_pub_rows_frozen"] = v.get("targets")
    v["targets"] = rows
    last.update(validity=validity, reasons=reasons)
    v.update(outcome=outcome, reason=why, n_targets=n_t, n_certified_correct=n_ok, n_false_raw=n_false,
             n_false_reported=0 if validity == "INVALID" else n_false,
             frames=dict(rule="F-C", F=cfg["F"], frame_alarm_enabled=cfg["frame_alarm"],
                         n_targets_with_frame_alarm=n_alarm,
                         n_targets_consistent=sum(r["frame_consistent"] for r in rows.values())))
    return v


# ============================================================================================ verdict
def merge_commitments(published):
    """One published-commitments file (path/dict) or a list of them (one per analyst run).  The same job with two
    different commitments is refused."""
    items = published if isinstance(published, (list, tuple)) else [published]
    out = None
    for it in items:
        c = _obj(it)[0]
        if out is None:
            out = dict(c, commitments=dict(c.get("commitments") or {}))
            continue
        if c.get("format") != out.get("format") or c.get("campaign_sha256") != out.get("campaign_sha256"):
            raise RefereeInputError(["PUBLISHED_COMMITMENTS_FORMAT_OR_CAMPAIGN"])
        for j, v in (c.get("commitments") or {}).items():
            if out["commitments"].get(j, v) != v:
                raise RefereeInputError(["PUBLISHED_COMMITMENTS_CONFLICT"])
            out["commitments"][j] = v
    return out or {}


def campaign_referee(decodes, sealed, campaign, shot_files, manifest, published_commitments,
                     preflight_records=None, frozen_dir=None):
    """Hardened campaign verdict.  decodes/shot_files: {job: path|dict|bytes}; manifest, published_commitments:
    path or dict; preflight_records: optional list of paths/dicts.  Raises RefereeInputError / PinError (no verdict)
    when an input does not match the registration or the operator manifest."""
    P.require_pinned(campaign)
    decs = {j: _obj(d)[0] for j, d in decodes.items()}
    man = _obj(manifest)[0]
    com = merge_commitments(published_commitments)
    pre = [_obj(r)[0] for r in (preflight_records or [])]
    rep = verify_inputs(campaign, decs, shot_files, man, com, pre)       # BEFORE the sealed map is opened
    shots = rep.pop("_shots")
    rv4, rf = load_frozen_referee(campaign, frozen_dir)
    sealed_raw = _obj(sealed)[0]                                         # opened only now
    cfg = AM.frames_config(campaign)
    fsets = _frame_sets(campaign, sealed_raw, cfg) if cfg else None
    v = copy.deepcopy(rv4.campaign_referee(decs, sealed_raw, campaign, shot_files=shots))
    trail = v.get("trail") or []
    if fsets and trail:
        v = _apply_frames(v, decs, campaign, rf.load_sealed(sealed_raw), fsets, cfg)
    if trail and trail[-1].get("kind") == "targets" and trail[-1].get("validity") == "INVALID":
        for row in (v.get("targets") or {}).values():
            row["raw_outcome"] = row["outcome"]
            row["outcome"] = "NOT_ANALYZED"
    v["inputs_verified"] = rep
    v["referee_tools"] = dict(referee_v4_sha256=rv4.__pinned_sha256__, referee_sha256=P.campaign_pin(campaign, RF_PIN),
                              referee_hw_sha256=P.sha256_file(os.path.abspath(__file__)),
                              pinning_sha256=P.sha256_file(P.__file__), amendment_sha256=P.sha256_file(AM.__file__),
                              amendment_active=bool(AM.amendment_config(campaign)))
    v["hardened"] = True
    return v


def referee_or_refuse(*args, **kw):
    """campaign_referee, but a refused input becomes an explicit no-conclusion record (no IDs in it)."""
    try:
        return campaign_referee(*args, **kw)
    except (RefereeInputError, PinError) as e:
        probs = e.problems if isinstance(e, RefereeInputError) else [f"PIN_ERROR: {e}"]
        return dict(outcome="no-conclusion", refused=True, reason="referee inputs refused", problems=probs,
                    n_false_reported=0, n_false_raw=0, n_certified_correct=0, hardened=True)


def decision_signature(v):
    """Comparable decision content of a verdict (frozen or hardened): outcome, trail decisions, counts, per-target
    outcome (raw value where the hardened referee relabelled an invalid job)."""
    rows = v.get("targets") or {}
    return dict(outcome=v.get("outcome"), n_false_reported=v.get("n_false_reported"), n_false_raw=v.get("n_false_raw"),
                n_certified_correct=v.get("n_certified_correct"),
                trail=[dict(job=t.get("job"), kind=t.get("kind"), action=t.get("action"), validity=t.get("validity"),
                            reasons=sorted(t.get("reasons", [])), warnings=sorted(t.get("warnings", [])),
                            kat=t.get("kat")) for t in (v.get("trail") or [])],
                targets={c: dict(outcome=r.get("raw_outcome", r.get("outcome")), cert_key=r.get("cert_key"))
                         for c, r in rows.items()})


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="HARDENED referee verdict (REFEREE ONLY; the output pairs IDs with keys "
                                             "and is written only under a referee_sealed/ directory)")
    ap.add_argument("--campaign", required=True)
    P.add_cli_args(ap)
    ap.add_argument("--sealed", required=True)
    ap.add_argument("--decode", nargs="+", required=True)
    ap.add_argument("--shots", nargs="+", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--commitments", nargs="+", required=True,
                    help="published commitments file(s) (written by run_analyst.py, one per analyst run) AS "
                         "DOWNLOADED FROM THE PUBLIC RECORD (w13 fix), not the local copy")
    ap.add_argument("--public-commitment", action="append", default=[],
                    help="JOB=HEX read off the public record; each must equal the commitments file (w13 fix)")
    ap.add_argument("--preflight-record", nargs="*", default=[])
    ap.add_argument("--out", required=True, help="verdict JSON path; must lie under a referee_sealed/ directory")
    ap.add_argument("--frozen-dir", default=None)
    a = ap.parse_args(argv)
    if "referee_sealed" not in os.path.abspath(a.out).split(os.sep):
        print("REFUSED: --out must lie under a referee_sealed/ directory (the verdict pairs IDs with keys)")
        return 3
    try:
        campaign = P.load_campaign(a.campaign, P.cli_expected(a))
    except PinError as e:
        print(f"REFUSED: {e}")
        return 2
    # w13 fix: values read off the public record must equal the commitments file(s) the referee was given
    try:
        com_now = merge_commitments(a.commitments)
    except Exception as e:  # noqa: BLE001
        print(f"REFUSED: commitments file(s) unreadable: {e}")
        return 2
    for item in a.public_commitment:
        j, _, hx = item.partition("=")
        if (com_now.get("commitments") or {}).get(j.strip()) != hx.strip().lower():
            print(f"REFUSED: the public commitment of job {j.strip()} differs from the commitments file")
            return 2
    decs, shots = {}, {}
    for p in a.decode:
        d = _obj(p)[0]
        decs[d["job"]] = p
    for p in a.shots:
        s = _obj(p)[0]
        shots[s.get("job")] = p
    v = referee_or_refuse(decs, a.sealed, campaign, shots, a.manifest, a.commitments, a.preflight_record or None,
                          a.frozen_dir)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(v, fh, indent=1, sort_keys=True)
    print(json.dumps(dict(outcome=v["outcome"], refused=bool(v.get("refused")), problems=v.get("problems", []),
                          n_certified_correct=v.get("n_certified_correct"), n_false_reported=v.get("n_false_reported")),
                     sort_keys=True))
    return 2 if v.get("refused") else 0


if __name__ == "__main__":
    sys.exit(main())
