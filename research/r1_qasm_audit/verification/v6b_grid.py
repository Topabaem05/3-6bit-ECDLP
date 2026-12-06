"""V6b: run the independent simulator (v6_noise_indep.run) over the FULL R1 grid
(64 additive + 32 budgeted settings) and compare every distribution with r1's saved
../data_noise_P256.npz. Budgeted variant re-derived here: e1' = max(0, e1 - r(t1q)),
e2' = max(0, e2 - 2 r(t2q)), r(t) = average infidelity of the relaxation channel
= 2/3 * (1 - (2 - g + 2c)/4), g = 1-exp(-t/T1), c = exp(-t/T2).  (ASSUMED model.)"""
import itertools, json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import vlib as V
import v6_noise_indep as S

def r_relax(t, T1, T2):
    g = 1 - math.exp(-t / T1); c = math.exp(-t / T2)
    return 2.0 / 3.0 * (1 - (2 - g + 2 * c) / 4)

r1 = np.load(os.path.join(os.path.dirname(V.HERE), "data_noise_P256.npz"))
TIM = {"fast": S.FAST, "slow": S.SLOW}
rows = []
dists = {}
t00 = time.time()
for variant in ("additive", "budgeted"):
    for tn, tm in TIM.items():
        if variant == "budgeted" and tn != "fast":
            continue
        for e2n, ro, T1, T2 in itertools.product([1e-3, 2e-3, 3e-3, 5e-3], [1e-2, 2e-2], [150e-6, 300e-6], [100e-6, 200e-6]):
            e1, e2 = 2e-4, e2n
            if variant == "budgeted":
                e1 = max(0.0, e1 - r_relax(tm["t1q"], T1, T2))
                e2 = max(0.0, e2n - 2 * r_relax(tm["t2q"], T1, T2))
            pr = S.run(e1=e1, e2=e2, e_ro=ro, T1=T1, T2=T2, **tm)
            rkey = f"{variant}__{tn}__e2={e2n}__ro={ro}__T1={T1*1e6:.0f}__T2={T2*1e6:.0f}"
            ref = r1[rkey]
            dists[rkey] = pr
            rows.append(dict(key=rkey, e1_used=e1, e2_used=e2, max_abs_diff_vs_r1=float(np.abs(pr - ref).max()), tvd_vs_r1=V.tvd(pr, ref)))
            print(rows[-1], round(time.time() - t00), flush=True)
np.savez_compressed(os.path.join(V.HERE, "v6b_grid_P256.npz"), **dists)
out = dict(n=len(rows), max_abs_diff_overall=max(r["max_abs_diff_vs_r1"] for r in rows),
           max_tvd_overall=max(r["tvd_vs_r1"] for r in rows), rows=rows, seconds=round(time.time() - t00))
json.dump(out, open(os.path.join(V.HERE, "out_v6b_grid.json"), "w"), indent=1)
print("DONE", out["n"], out["max_abs_diff_overall"], out["max_tvd_overall"])
