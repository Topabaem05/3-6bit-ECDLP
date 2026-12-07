"""c4_checks.py -- independent checker: side checks of the counts-level OC path (own code vs frozen functions).

  K1  own KF-G (c2_oc.kfg_log_e) == frozen w13 kfg_v41.kfg_log_e on random tables (honest and dependent laws).
  K2  per-shot path == counts path: per-shot cells in row order -> frozen w11sim.analyse_pub (index split from the
      cells, rule S v3, order guard) vs own path (split counts -> rule S decide_batch) on the SAME cells.
  K3  order guard under i.i.d. shots: frozen w11sim.order_guard_rows on per-shot draws of every law type used in the OC
      (targets, KF, CAL) at the five main settings, plus an analytic z margin: threshold excess / (sd(A) + sd(E)) with
      sd(A)^2 = (N-1)(s2 - s2^2) + 2 (N-2)(s3 - s2^2) for the adjacent-equal count A, sd(E)^2 ~ 4 N (s3 - s2^2) + 4 s2
      (s2 = sum p^2, s3 = sum p^3; E[A - E] = 0 under i.i.d. shots).
  K4  canaries: modal-cell margin of every CAL law (pattern-cell probability minus the largest other cell).
Output: out/c4_checks.json
"""
import importlib.util
import json
import math
import os
import sys
import time

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
_OPENED = []


def _audit(event, args):
    if event == "open":
        p = str(args[0])
        _OPENED.append(p)
        if "referee_sealed" in p:
            raise RuntimeError("refused: sealed path " + p)


sys.addaudithook(_audit)
sys.path.insert(0, HERE)
import c2_oc as C  # noqa: E402

sys.path.insert(0, os.path.join(R6, "w11_campaign_v4"))
import w11sim as WS  # noqa: E402


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


KG = load_mod("kfg_v41", os.path.join(R6, "w13_campaign_v4_1", "protocol", "kfg_v41.py"))
MAIN = ["K-median", "K-layered", "K-median-x1.5", "K-median-x2", "K-good"]


def main():
    t0 = time.time()
    rng = np.random.default_rng(20261207)
    res = {}
    z = np.load(os.path.join(OUT, "c1_laws.npz"))
    laws = {k: np.asarray(z[k], float).ravel() / np.asarray(z[k], float).sum() for k in z.files}
    # ---- K1
    md = 0.0
    lams = (0.1, 0.3, 0.5, 0.8)
    for name in ("KFL|KF|K-median", "KFH|KF|K-layered", "L|4|K-median", "H|7|K-median-x2"):
        for N in (8192, 36864):
            full, d0, d1 = C.draw(laws[name], N, 300, rng)
            a = C.kfg_log_e(d0, d1, lams)
            b = KG.kfg_log_e(d0, d1)
            md = max(md, float(np.abs(a - b).max()))
    res["K1_kfg_own_vs_frozen_max_abs_diff"] = md
    print("K1", md, flush=True)
    # ---- K2
    c = C.load_camp()
    guard = (float(c["order_guard"]["z"]), float(c["order_guard"]["frac"]))
    mism, ntab = 0, 0
    for design in ("L", "H"):
        X = C.ctx(design)
        rs = X["rs"]
        for name in (f"{design}|2|K-layered", f"{design}|4|K-median-x1.5", f"{design}|9|K-median",
                     ("KFL" if design == "L" else "KFH") + "|KF|K-median"):
            cells = WS.draw_cells(laws[name], 8192, 200, rng)
            r = WS.analyse_pub(rs, cells, "target", None, guard)
            m0 = (np.arange(8192) % 8) < 2
            d0 = WS.counts_rows(cells[:, m0])
            full = WS.counts_rows(cells)
            rr = rs.decide_batch(full, d0, full - d0, return_pairs=False)
            own = np.where(rr["certified"], rr["d_hat"], 0)
            mism += int((own != r["cert_key"]).sum()) + int((rr["indep_reject"] != r["indep"]).sum())
            ntab += 200
    res["K2_per_shot_vs_counts"] = dict(tables=ntab, mismatches=mism)
    print("K2", ntab, mism, flush=True)
    # ---- K3
    fl, n_og, zmin = 0, 0, math.inf
    zrows = {}
    for s in MAIN:
        names = [f"L|{d}|{s}" for d in range(1, 11)] + [f"H|{d}|{s}" for d in range(1, 11)] + \
                [f"KFL|KF|{s}", f"KFH|KF|{s}"] + [f"CAL|{x}|{s}" for x in ("CALA", "CALB", "CALC", "CALD")]
        for name in names:
            P = laws[name]
            for N in ((8192, 2048) if name.startswith("CAL") else (8192,)):
                cells = WS.draw_cells(P, N, 40, rng)
                fl += int(WS.order_guard_rows(cells, guard[0], guard[1]).sum())
                n_og += 40
                Pm = P.reshape(16, 16)
                for arr in (P, Pm.sum(1), Pm.sum(0)):
                    s2, s3 = float((arr ** 2).sum()), float((arr ** 3).sum())
                    E = (N - 1) * s2
                    var = (N - 1) * (s2 - s2 * s2) + 2 * (N - 2) * (s3 - s2 * s2)
                    thr_excess = guard[0] * math.sqrt(E + 1) + guard[1] * N
                    varE = 4 * N * max(s3 - s2 * s2, 0.0) + 4 * s2              # delta-method size of sd(E)^2
                    zz = thr_excess / (math.sqrt(max(var, 1e-12)) + math.sqrt(varE))   # sd(A - E) <= sd(A) + sd(E)
                    zmin = min(zmin, zz)
                    zrows[name.split("|")[0][:3]] = min(zrows.get(name.split("|")[0][:3], math.inf), zz)
    res["K3_order_guard"] = dict(tables=n_og, flags=fl, min_z_margin=zmin, min_z_by_family=zrows)
    print("K3", n_og, fl, zmin, flush=True)
    # ---- K4
    pats = {k: C.pattern_cell(v) for k, v in c["calibration"]["patterns"].items()}
    marg = {}
    for x in ("CALA", "CALB", "CALC", "CALD"):
        for s in MAIN + ["K-slow", "K-mcm3", "K-mcm5", "K-median-x2.5"]:
            P = laws[f"CAL|{x}|{s}"]
            pc = pats[x]
            other = np.delete(P, pc).max()
            marg[f"{x}|{s}"] = dict(p_pattern=float(P[pc]), max_other=float(other), modal_is_pattern=bool(P[pc] > other))
    res["K4_canary_margins_min"] = min(v["p_pattern"] - v["max_other"] for v in marg.values())
    res["K4_all_modal_is_pattern"] = all(v["modal_is_pattern"] for v in marg.values())
    res["opened_sealed"] = sum("referee_sealed" in p for p in _OPENED)
    res["sec"] = round(time.time() - t0, 1)
    with open(os.path.join(OUT, "c4_checks.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps({k: v for k, v in res.items()}, default=str))


if __name__ == "__main__":
    main()
