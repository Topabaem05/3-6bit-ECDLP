"""xc4_worst.py -- per-table rule S v3 (pinned) on the class-(ii)-broken laws with the largest wrong-key advantage
(checker's own laws).  For each chosen law and every key d: n_tab tables of 8,192 shots (i.i.d., row order) ->
rule S certified key with the order guard; counts wrong certifications (certified key != d).
Usage: python -I -B xc4_worst.py [n_tab_per_key]   Writes out/xc4_worst.json."""
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = "/Users/topamini/code/양자연구/research/r9_robustness/crosstalk_check"
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import xccamp as CP  # noqa: E402
import xccirc as XC  # noqa: E402


def main():
    n_tab = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    ex = json.load(open(os.path.join(HERE, "out", "xc2_exact.json")))["scenarios"]
    broken = sorted([(v["max_wrong_adv"], n) for n, v in ex.items() if v["max_wrong_adv"] is not None], reverse=True)
    pick = [n for _, n in broken[:3]]
    c, _ = XC.campaign()
    rs, KG = CP.load_rules(c)
    z, frac = float(c["order_guard"]["z"]), float(c["order_guard"]["frac"])
    out = dict(n_tables_per_key=n_tab, broken_laws=[dict(name=n, max_wrong_adv=a) for a, n in broken], runs={})
    rng = np.random.default_rng(20261208)
    for name in pick:
        zz = np.load(os.path.join(HERE, "out", "laws", name + ".npz"))
        res = dict(wrong_cert=0, wrong_cert_before_og=0, true_cert=0, tables=0, per_key_wrong=[])
        for d in range(1, 11):
            P = zz[f"T{d}"] / zz[f"T{d}"].sum()
            w = 0
            for s in range(0, n_tab, 500):
                n = min(500, n_tab - s)
                cells = CP.draw(P, 8192, n, rng)
                a = CP.analyse(rs, KG, cells, "target", None, z, frac)
                ck = a["cert_key"]
                w += int(((ck != 0) & (ck != d)).sum())
                res["true_cert"] += int((ck == d).sum())
                # before the order guard: certified by rule S alone (d_hat is the certified key when cert_s)
                res["wrong_cert_before_og"] += int((a["cert_s"] & (ck != d) & (ck != 0)).sum() + 0)
                res["tables"] += n
            res["per_key_wrong"].append(w)
            res["wrong_cert"] += w
        res["ub95_per_table"] = CP.ub95_zero(res["tables"]) if res["wrong_cert"] == 0 else None
        out["runs"][name] = res
        print(name, res, flush=True)
    with open(os.path.join(HERE, "out", "xc4_worst.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)


if __name__ == "__main__":
    main()
