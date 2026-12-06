"""s5_breakeven.py -- break-even CZ count for the best design (task 4).

(a) Padding curve (exact circuits): every stage gets k adjacent identical CZ pairs on existing layout edges (cycled over
    the edges; logical identity, adds gate noise and 68 ns per CZ).  Total CZ = base + 2 k (m_a + m_b).  All 10 keys are
    simulated with dmsim.BranchDM and decoded with W2 rule R (N90 by Monte Carlo, 2,000 trials per point).
    Settings K-median and K-good.  The package circuit's CZ count (2,412) is placed on this curve with the k that brings
    the d*=7 circuit to ~2,412 CZ.
(b) Below the base CZ count (e.g. the package's claimed 145 CZ) no exact circuit of this family exists, so the curve is
    EXTENDED by emulation: e2 and t2q scaled by s = CZ_target / CZ_base (same circuits, same 1Q/readout/T1/T2 noise).
    These points are labelled 'emulated' (estimate).
Output: out/s5_breakeven.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s5_breakeven.py POLICY LAYOUT MA MB [workers]
"""
import hashlib
import math
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w4lib as W  # noqa: E402

OUT = os.path.join(W.HERE, "out")
TRIALS = 2000
KS = [0, 1, 2, 3, 4, 6, 8, 10, 12, 16, 20, 24, 32, 48, 64, 96, 130]
SCALES_CZ = [145, 200, 250]


def seed_of(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def job(args):
    pol, lay, ma, mb, d, st, k, scale = args
    c = W.build(pol, lay, d, ma, mb, pad=k)
    over = {}
    if scale is not None:
        s = W.SETTINGS[st]
        over = dict(e2=s["e2"] * scale, t2q=s["t2q"] * scale)
    Q, P256, T = W.noisy(c["ops"], ma, mb, st, **over)
    P = W.D.ideal_joint(d, ma, mb)
    tag = f"{pol}|{lay}|{ma},{mb}|{d}|{st}|k{k}|s{scale}"
    rng = np.random.default_rng(seed_of(tag))
    pr = W.D.projection(Q, ma, mb)
    r = dict(policy=pol, layout=lay, ma=ma, mb=mb, d=d, setting=st, k=k, scale=scale, cz=c["cz"],
             cz_effective=(c["cz"] * scale if scale is not None else c["cz"]), duration_us=T * 1e6,
             eta_uniform=W.fit_eta_uniform(Q, P), eta_star=float(pr["eta_star"][d]), limit_ok=pr["limit_decision"] == d,
             margin_per_shot=float(pr["margin_per_shot"]))
    if r["limit_ok"] and r["margin_per_shot"] > W.D.G_MIN:
        r["n90"] = W.D.n90(Q, d, ma, mb, trials=TRIALS, rng=rng, n_max=5e7)["n90"]
    else:
        r["n90"] = float("inf")
    r["n90_clt"] = float(W.D.n90_clt(Q, d, ma, mb)["n90_clt"])
    return r


def crossing(xs, ys, target):
    """Log-linear interpolation of the CZ value where y (N90) crosses target (y increasing in x)."""
    pts = [(x, y) for x, y in zip(xs, ys)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if y0 <= target < y1 or (y0 <= target and not math.isfinite(y1)):
            if not math.isfinite(y1):
                return dict(cz=float(x0), bracket=[x0, x1], note="next point infinite; lower edge reported")
            t = (math.log(target) - math.log(y0)) / (math.log(y1) - math.log(y0))
            return dict(cz=float(x0 + t * (x1 - x0)), bracket=[x0, x1])
    return dict(cz=None)


if __name__ == "__main__":
    pol, lay, ma, mb = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    nw = int(sys.argv[5]) if len(sys.argv) > 5 else 12
    t0 = time.time()
    base7 = W.build(pol, lay, 7, ma, mb)["cz"]
    kpk = int(round((2412 - base7) / (2 * (ma + mb))))
    ks = sorted(set(KS + [kpk]))
    tasks = []
    for st in ("K-median", "K-good"):
        for k in ks:
            for d in range(1, 11):
                tasks.append((pol, lay, ma, mb, d, st, k, None))
        for cz_t in SCALES_CZ:
            for d in range(1, 11):
                tasks.append((pol, lay, ma, mb, d, st, 0, cz_t / base7))
    rows = []
    with Pool(nw) as pool:
        for r in pool.imap_unordered(job, tasks, chunksize=2):
            rows.append(r)
    curves = {}
    for st in ("K-median", "K-good"):
        pts = []
        for k in ks:
            rr = [r for r in rows if r["setting"] == st and r["k"] == k and r["scale"] is None]
            n90s = [r["n90"] for r in rr]
            pts.append(dict(k=k, cz_d7=[r["cz"] for r in rr if r["d"] == 7][0], cz_min=min(r["cz"] for r in rr),
                            cz_max=max(r["cz"] for r in rr), n90_worst=max(n90s), n90_median=float(np.median(n90s)),
                            n90_d7=[r["n90"] for r in rr if r["d"] == 7][0], eta_min=min(r["eta_uniform"] for r in rr),
                            eta_d7=[r["eta_uniform"] for r in rr if r["d"] == 7][0],
                            duration_us_max=max(r["duration_us"] for r in rr), emulated=False))
        emu = []
        for cz_t in SCALES_CZ:
            rr = [r for r in rows if r["setting"] == st and r["scale"] is not None and abs(r["scale"] - cz_t / base7) < 1e-12]
            n90s = [r["n90"] for r in rr]
            emu.append(dict(cz_effective_d7=cz_t, scale=cz_t / base7, n90_worst=max(n90s), n90_median=float(np.median(n90s)),
                            n90_d7=[r["n90"] for r in rr if r["d"] == 7][0], eta_min=min(r["eta_uniform"] for r in rr),
                            eta_d7=[r["eta_uniform"] for r in rr if r["d"] == 7][0], emulated=True))
        xs = [p["cz_d7"] for p in pts]
        cw = {f"N90_worst={t}": crossing(xs, [p["n90_worst"] for p in pts], t) for t in (2048, 8192)}
        cd = {f"N90_d7={t}": crossing(xs, [p["n90_d7"] for p in pts], t) for t in (2048, 8192)}
        pk = [p for p in pts if p["k"] == kpk][0]
        curves[st] = dict(points=pts, emulated_below_base=emu, crossings_worst_key=cw, crossings_d7=cd,
                          package_2412_on_curve=pk)
    W.dumpj(dict(design=dict(policy=pol, layout=lay, ma=ma, mb=mb, base_cz_d7=base7), ks=ks, k_package=kpk, curves=curves,
                 rows=rows, trials=TRIALS, sec=time.time() - t0), os.path.join(OUT, "s5_breakeven.json"))
    for st, c in curves.items():
        print(st)
        for p in c["points"]:
            print(f"  k={p['k']:4d} CZ(d7)={p['cz_d7']:5d} N90 worst={p['n90_worst']} d7={p['n90_d7']} eta_min={p['eta_min']:.4f}")
        for p in c["emulated_below_base"]:
            print(f"  EMU CZ={p['cz_effective_d7']} N90 worst={p['n90_worst']} d7={p['n90_d7']} eta_min={p['eta_min']:.4f}")
        print("  crossings worst", c["crossings_worst_key"], "d7", c["crossings_d7"])
    print("sec", time.time() - t0)
