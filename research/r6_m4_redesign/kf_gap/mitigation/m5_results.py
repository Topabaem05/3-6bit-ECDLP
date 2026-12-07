"""m5_results.py -- assemble results.json of kf_gap/mitigation from the stage outputs (key-ordered or aggregated only;
no file-ID -> key mapping is read from sealed files or written).

Usage: python -I -B m5_results.py results.json
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mlib as M  # noqa: E402


def load(name):
    p = os.path.join(M.OUT, name)
    return json.load(open(p)) if os.path.exists(p) else None


def main(out):
    import glob
    from m3_combine import load_all
    m0, m1, m3 = load("m0_selftest.json"), load("m1_exact.json"), load("m3_combine.json")
    m4 = {"results": [r for p in sorted(glob.glob(os.path.join(M.OUT, "m4_direct_*.json")))
                      for r in json.load(open(p))["results"]]}
    _, kf, _ = load_all()
    kf_honest = {}
    for (fam, eps, setting, N), v in sorted(kf.items()):
        if fam != "none":
            continue
        T = v["T"]
        kf_honest[f"{setting}|N{N}"] = dict(
            T=T, frozen_alarm=v["counts"]["frozen_alarm"] / T,
            ruleEI_ge={a: c / T for a, c in v["counts"]["ruleEI_ge"].items()},
            kfg_ge={a: c / T for a, c in v["counts"]["kfg_ge"].items()},
            upper95_if_zero=M.upper95_zero(T))
    res = dict(
        track="r6_m4_redesign/kf_gap/mitigation",
        date="2026-12-07",
        scope="simulation only; E(F_7), r = 11, H-direct/T5/(4,4), rule S v3 (vendored, sha256-checked), exact dmsim laws",
        stress_families=dict(N1="v <- u with prob eps (copy)", N2="v <- -u mod 16 with prob eps (mirror)",
                             N1bit="cb[i] <- ca[i] independently with prob eps",
                             maps="v <- (a u + b) mod 16 with prob eps (scan; top families by KAT exposure)"),
        selftest=m0,
        exact_summary=m1["summary"] if m1 else None,
        kf_honest_false_stop=kf_honest,
        worst_by_config=m3["worst"] if m3 else None,
        honest_success_by_config=m3["honest"] if m3 else None,
        budget_by_config=m3["budget"] if m3 else None,
        configs=m3["configs"] if m3 else None,
        direct_check=m4["results"] if m4 else None,
        theorem="THEOREM_FRAME.md (Lemma A, Theorem F, Corollaries F1-F3, Proposition J, Theorem 7F)",
    )
    M.dumpj(res, out)
    print("written", out)


if __name__ == "__main__":
    main(sys.argv[1])
