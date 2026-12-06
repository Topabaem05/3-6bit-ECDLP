"""s2d_amend.py -- amendment of the frozen rule BEFORE any target data exist (simulation-only evidence).

Reason (out/s5c_stress.json): the round-2 tie-break picked the independence variant I7 (no split, uniform-background
mixture).  Its numerator has uniform marginals, so under unmodelled readout bias (asymmetric flips p01 = 0.01 /
p10 = 0.06 on all record bits) the worst-key P(certified) of L-direct K-median at N = 16,384 drops to 0.52, and to 0 at
p01 = 0.02 / p10 = 0.10.  Validity is unaffected (only power).
Amendment rule (declared here): add admissibility (A3) "worst-key P(independence rejects) >= 0.9 at N = 16,384 under
(p01, p10) = (0.02, 0.10)" and re-apply the ORIGINAL round-2 tie-break to the tied candidates that satisfy A3.
Variants checked (s5c): I5 0.000, I7 0.000, I9 0.999, I11 0.940 -> admissible {I9, I11}; original tie-break (smallest
independence-only worst N90 under the mild stress) -> I9 (3,957 vs 4,095).
The pair part (statistic, theta grid, alpha) is unchanged.  v1 is kept as prereg_rule_s_v1.json.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s2d_amend.py
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_s as S  # noqa: E402

OUT = os.path.join(HERE, "out")


def main():
    cur = os.path.join(HERE, "prereg_rule_s.json")
    v1 = os.path.join(HERE, "prereg_rule_s_v1.json")
    pre = json.load(open(cur))
    if pre.get("version", 1) != 1:
        raise SystemExit("already amended")
    shutil.copyfile(cur, v1)
    with open(os.path.join(HERE, "prereg_rule_s_v1.sha256"), "w") as fh:
        fh.write(f"{S.file_sha256(v1)}  prereg_rule_s_v1.json\n")
    st = json.load(open(os.path.join(OUT, "s5c_stress.json")))
    strong = [s for s in st["summary"] if (s["p01"], s["p10"], s["N"]) == (0.02, 0.1, 16384)][0]
    A3 = {k: strong[f"{k}_p_indep_min"] for k in ("I5", "I7", "I9", "I11")}
    adm = [k for k, v in A3.items() if v >= 0.9]
    r2 = json.load(open(os.path.join(OUT, "s2b_prereg_round2.json")))
    names = {"I5": "I5 split2/8 single vis unif", "I7": "I7 nosplit mix vis unif",
             "I9": "I9 split2/8 vis {unif,prodD0}", "I11": "I11 split1/8 vis {unif,prodD0}"}
    pick = min(adm, key=lambda k: r2["indep_diag"][names[k]]["K-median-stress"])
    ind = json.loads(json.dumps(r2["indep"][names[pick]]))
    for c in ind["components"]:
        if c.get("model") == "vis":
            c["Va"] = c["Vb"] = "design"
    rule = dict(pre["rule"])
    rule["independence"] = ind
    new = dict(pre)
    new.update(version=2, name="rule S (R6/W6a), frozen 2026-12-07, amendment 1 (independence numerator)",
               rule=rule, rule_canonical_sha256=S.canonical_sha256(rule),
               amendment=dict(date="2026-12-07", before_any_data=True, reason=__doc__.split("Run:")[0].strip(),
                              A3_worst_key_P_indep_N16384_p01_002_p10_010=A3, admissible=adm, chosen=names[pick],
                              v1_file_sha256=S.file_sha256(v1), s5c_stress_sha256=S.file_sha256(os.path.join(OUT, "s5c_stress.json"))))
    new["provenance"] = dict(pre["provenance"], rule_s_py_sha256=S.file_sha256(os.path.join(HERE, "rule_s.py")))
    with open(cur, "w") as fh:
        json.dump(new, fh, indent=1, sort_keys=True)
    h = S.file_sha256(cur)
    with open(os.path.join(HERE, "prereg_rule_s.sha256"), "w") as fh:
        fh.write(f"{h}  prereg_rule_s.json\n")
    for dsg in rule["designs"]:
        rs = S.RuleS(cur, design=dsg)
        assert rs.split_num == ind["split"]["num"]
    print("amended -> v2:", names[pick], "file sha256", h, "rule sha256", new["rule_canonical_sha256"], "A3", A3)


if __name__ == "__main__":
    main()
