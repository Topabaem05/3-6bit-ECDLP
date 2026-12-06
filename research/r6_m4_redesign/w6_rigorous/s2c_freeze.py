"""s2c_freeze.py -- freeze the round-2 winner (out/s2b_prereg_round2.json -> best) into prereg_rule_s.json and write
its sha256 to prereg_rule_s.sha256.  Design-specific visibility vectors (simulation fits, out/s1_visfit.json) are
stored under rule.designs; the statistic and numerator refer to them with "Va": "design".
Refuses to overwrite an existing frozen file unless --force is given (a frozen rule must not change silently).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s2c_freeze.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_s as S  # noqa: E402

OUT = os.path.join(HERE, "out")


def designify(spec):
    spec = dict(spec)
    if spec.get("model") == "vis":
        spec["Va"] = "design"
        spec["Vb"] = "design"
    return spec


def main():
    path = os.path.join(HERE, "prereg_rule_s.json")
    if os.path.exists(path) and "--force" not in sys.argv:
        raise SystemExit("prereg_rule_s.json exists; refusing to overwrite (use --force only to re-freeze knowingly)")
    r2 = json.load(open(os.path.join(OUT, "s2b_prereg_round2.json")))
    vis = json.load(open(os.path.join(OUT, "s1_visfit.json")))["designs"]
    b = r2["best"]
    stat = designify(r2["pair_families"][b["pair_family"]])
    grid = r2["grids"][b["theta_grid"]]
    ind = json.loads(json.dumps(r2["indep"][b["independence"]]))
    ind["components"] = [designify(c) for c in ind["components"]]
    rule = dict(alpha1=1e-7, alpha2=1e-7, statistic=stat, theta_grid=grid, independence=ind,
                designs={k: dict(Va=v["Va"], Vb=v["Vb"]) for k, v in vis.items()})
    pre = dict(
        name="rule S (R6/W6a), frozen 2026-12-07",
        frozen_date="2026-12-07",
        note=("Fixed from SIMULATION ONLY (exact dmsim laws of W4/W5); no target data existed. Selection: round 1 "
              "(s2_prereg.py) and round 2 (s2b_prereg_round2.py, admissibility A1/A2 + objective J + declared tie-break). "
              "Any change of any field is a different rule and needs a new registration."),
        selection=dict(round1_best=json.load(open(os.path.join(OUT, "s2_prereg.json")))["best"],
                       round2_best=dict(pair_family=b["pair_family"], theta_grid=b["theta_grid"],
                                        independence=b["independence"], J=b["J"],
                                        N90_worst_Kmedian=b["K-median"]["N90_worst"],
                                        N90_worst_Klayered=b["K-layered"]["N90_worst"])),
        provenance=dict(rule_s_py_sha256=S.file_sha256(os.path.join(HERE, "rule_s.py")),
                        s1_visfit_sha256=S.file_sha256(os.path.join(OUT, "s1_visfit.json")),
                        s2_prereg_sha256=S.file_sha256(os.path.join(OUT, "s2_prereg.json")),
                        s2b_round2_sha256=S.file_sha256(os.path.join(OUT, "s2b_prereg_round2.json"))),
        rule=rule,
        rule_canonical_sha256=S.canonical_sha256(rule),
    )
    with open(path, "w") as fh:
        json.dump(pre, fh, indent=1, sort_keys=True)
    h = S.file_sha256(path)
    with open(os.path.join(HERE, "prereg_rule_s.sha256"), "w") as fh:
        fh.write(f"{h}  prereg_rule_s.json\n")
    # self-check: the frozen rule loads for both designs
    for dsg in rule["designs"]:
        rs = S.RuleS(path, design=dsg)
        assert rs.Y.min() >= -1 - 1e-12 and rs.b.min() > 0
    print("frozen:", b["pair_family"], b["theta_grid"], b["independence"], "file sha256", h,
          "rule sha256", pre["rule_canonical_sha256"])


if __name__ == "__main__":
    main()
