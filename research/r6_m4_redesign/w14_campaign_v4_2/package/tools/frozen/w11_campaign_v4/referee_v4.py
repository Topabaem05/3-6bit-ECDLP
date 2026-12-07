"""referee_v4.py -- REFEREE wrapper of campaign v4, revision 1 (track X4).  Simulation-tested only; submits nothing.

Wraps X3's pinned referee (w10_tools/referee/referee.py, sha256 checked against the registration before it is
executed) and adds the one rule that revision 1 of campaign_v4.json registers:

  STRICT REPLICA RULE: Job B is INVALID if any replica KAT is not certified (verdict NOT_CERTIFIED or NOT_ANALYZED).
  (X3's job_b_validity only warns in that case.)

Why (out/rev0/s5_pipeline_errors_rev0.json, revision-0 run): a G<->Q compile swap that appears only in Job B gave 9 false-
certification campaigns out of 400 in K-layered noise: both replica KATs failed to certify (warning only) while
swapped targets were certified as d^-1.  With the strict rule such a Job B is invalid.  In every honest scenario of the
H3 set no replica KAT was ever uncertified (out/s2_oc.json), so the rule costs nothing there.  The rule only blocks,
so the THEOREM_v4 bound is unchanged (proposition 2).

Functions: job_b_validity(decode, kat_rows, campaign, canary_recheck) and campaign_referee(decodes, sealed, campaign,
shot_files) with the same signatures and outputs as X3's, plus load_x3(campaign, r6_dir).
Outputs that pair IDs with keys are REFEREE-SIDE material (store them only in a referee_sealed/ directory).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os

STRICT_REASON = "REPLICA_KAT_NOT_CERTIFIED_STRICT"
_X3 = {}


def _load(obj_or_path):
    if isinstance(obj_or_path, dict):
        return obj_or_path
    with open(obj_or_path) as fh:
        return json.load(fh)


def load_x3(campaign, r6_dir=None):
    """Load X3's referee.py from research/r6_m4_redesign/w10_tools/referee/ after checking its sha256 against the
    campaign pin.  r6_dir defaults to the parent of this file's directory."""
    campaign = _load(campaign)
    r6_dir = r6_dir or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    rel = "w10_tools/referee/referee.py"
    path = os.path.join(r6_dir, rel)
    with open(path, "rb") as fh:
        raw = fh.read()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != campaign["pins"][rel]:
        raise RuntimeError(f"{rel} sha256 {sha} != pinned {campaign['pins'][rel]}")
    if sha not in _X3:
        spec = importlib.util.spec_from_file_location("referee_x3_pinned", path)
        mod = importlib.util.module_from_spec(spec)
        exec(compile(raw, path, "exec"), mod.__dict__)
        _X3[sha] = mod
    return _X3[sha]


def strict(campaign):
    return bool(_load(campaign).get("job_b_validity", {}).get("strict_replica", False))


def job_b_validity(decode, kat_rows, campaign, canary_recheck=None):
    RF = load_x3(campaign)
    v = RF.job_b_validity(decode, kat_rows, campaign, canary_recheck)
    if strict(campaign) and "REPLICA_KAT_NOT_CERTIFIED" in v["warnings"]:
        return dict(validity="INVALID", reasons=sorted(set(v["reasons"] + [STRICT_REASON])), warnings=v["warnings"])
    return v


def campaign_referee(decodes, sealed, campaign, shot_files=None):
    """X3's graph walk; a valid Job B whose replica KAT was not certified is turned into an invalid one."""
    campaign = _load(campaign)
    RF = load_x3(campaign)
    res = RF.campaign_referee(decodes, sealed, campaign, shot_files=shot_files)
    if not strict(campaign) or not res.get("trail"):
        return res
    last = res["trail"][-1]
    if last.get("kind") == "targets" and last.get("validity") != "INVALID" and \
            "REPLICA_KAT_NOT_CERTIFIED" in last.get("warnings", []):
        last["validity"] = "INVALID"
        last["reasons"] = sorted(set(last.get("reasons", []) + [STRICT_REASON]))
        res.update(outcome="no-conclusion", reason="job B invalidated: " + ",".join(last["reasons"]),
                   n_false_reported=0)
    return res


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="referee verdict of campaign v4 rev 1 (REFEREE ONLY; output pairs IDs with "
                                             "keys: redirect it into a referee_sealed/ directory)")
    ap.add_argument("--campaign", required=True)
    ap.add_argument("--sealed", required=True)
    ap.add_argument("--decode", nargs="+", required=True)
    ap.add_argument("--shots", nargs="*", default=[])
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
