"""t4b_recheck.py -- independent re-estimates (fresh seeds, T = 3,000 tables per PUB) of P(SUCCESS) around the selected N
of the selected designs, to show how sharp the 1,024-grid choice is (Monte-Carlo noise near the 0.90 threshold).
Output: out/t4b_recheck.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I t4b_recheck.py
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fs_lib as FS  # noqa: E402

FS.limit_threads(1)
import numpy as np  # noqa: E402

import rule_sg_v3 as RG  # noqa: E402
import t4_power as T4  # noqa: E402


def main():
    sp = {s["name"]: s for s in T4.specs()}
    out = {}
    for name in ("r13_m44_K-median_B80.5", "r13_m44_K-good_B80.5", "r11_m44_K-median_B66"):
        part = FS.loadj(os.path.join(T4.PARTS, name + ".json"))
        s = sp[name]
        rule = RG.RuleSgV3(s["r"], s["ma"], s["mb"], s["Va"], s["Vb"])
        laws = {sc: dict(np.load(p)) for sc, p in s["laws"].items()}
        order = [("target", d) for d in range(1, s["r"])] + [("kf", "KF")]
        N0 = part["N_sel"]
        res = {}
        for N in sorted({max(1024, N0 - 1024), N0, N0 + 1024}):
            a = T4.campaign(rule, laws["x1.5"], N, 3000, f"{name}|recheck|x1.5", order)
            b = T4.campaign(rule, laws["x1"], N, 3000, f"{name}|recheck|x1", order)
            res[str(N)] = dict(p15=a["p"], p10=b["p"], false=a["false"] + b["false"],
                               min_key_p15=min(T4.p_good(a["per"][f"d{d}"], "target") for d in range(1, s["r"])))
            print(name, N, res[str(N)], flush=True)
        out[name] = dict(N_sel=N0, recheck=res)
    FS.dumpj(out, os.path.join(FS.OUT, "t4b_recheck.json"))


if __name__ == "__main__":
    main()
