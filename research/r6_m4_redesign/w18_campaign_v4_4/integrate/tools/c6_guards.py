"""c6_guards.py -- C6 calibration + stress of the v4.4 guards (order guard WITHOUT the +0.01 N deadzone, R3-SW, R3-MG).
Simulation only (no IBM, no credentials, no sealed map).  scipy is used HERE only (chi-square quantiles, offline); the
analyst module rule_v44_guards.py needs none.
Stages:  (1) thresholds: R3-SW chi-square quantiles at alpha_SW / n_tests, R3-MG honest envelope + margins -> out/guards_calibration_v44.json
         (2) honest false-block rates (SPEC corners, driftlib BASE, readout-box laws), per guard and combined
         (3) stress: e01 in {0.45,0.5,0.6,0.7,0.9}: per-shot mixtures lambda in 0.5..0.9 AND contiguous 1-PUB windows;
             wrong certifications of v4.3.2 (rule S v3 + order guard frac 0.01 [+ dup rule not modelled]) vs v4.4
Run: PYTHONDONTWRITEBYTECODE=1 python -I -B c6_guards.py [tables_per_cell]"""
import json, math, os, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W18 = os.path.dirname(os.path.dirname(HERE))
R6 = os.path.dirname(W18)
OUT = os.path.join(W18, "integrate", "out")
sys.path.insert(0, os.path.join(W18, "analyst"))
sys.path.insert(0, os.path.join(R6, "w10_tools", "analyst"))
import numpy as np
from scipy.stats import chi2
import rule_s_v4 as R4
import rule_v44_guards as G
import importlib.util
_spec = importlib.util.spec_from_file_location("rule_s_v3_ro", os.path.join(R6, "w10_tools", "analyst", "rule_s_v3.py"))
R3 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(R3)

N = 8192
ALPHA_SW = 1e-4
ORDER_CFG = {"z": 8.0, "frac": 0.0}
OLD_ORDER_CFG = {"z": 8.0, "frac": 0.01}
E01 = (0.45, 0.5, 0.6, 0.7, 0.9)


def load_laws():
    z = np.load(os.path.join(OUT, "c6_laws.npz"))
    H = np.load(os.path.join(R6, "w8_hdirect", "out", "laws_dmsim.npz"), allow_pickle=True)
    honest = {}
    for k in H.keys():
        cid, s = k.split("|")
        if cid.startswith("W8"):
            P = np.clip(H[k].ravel(), 0, None); honest[k] = P / P.sum()
    for k in z.files:
        if k.startswith("good|"):
            P = np.clip(z[k], 0, None); honest["BASE|" + k.split("|")[1]] = P / P.sum()
    return z, honest


def rates(P):
    J = P.reshape(16, 16); pu, pv = J.sum(1), J.sum(0)
    bits = [sum(pu[u] for u in range(16) if (u >> i) & 1) for i in range(4)] + [sum(pv[v] for v in range(16) if (v >> i) & 1) for i in range(4)]
    return np.array(bits), pu[15], pv[15]


def thresholds(honest):
    sw = {"blocks": [2, 4], "alpha_SW_total": ALPHA_SW, "thresholds": {}, "statistics": {}}
    names = ["u", "v", "ones", "u15", "v15", "u0", "v0"]
    n_tests = len(names) * 2
    a_each = ALPHA_SW / n_tests
    sw["alpha_each"] = a_each
    for B in (2, 4):
        dfs = {"u": 15 * (B - 1), "v": 15 * (B - 1), "ones": 8 * (B - 1), "u15": B - 1, "v15": B - 1, "u0": B - 1, "v0": B - 1}
        sw["thresholds"][str(B)] = {n: float(chi2.isf(a_each, dfs[n])) for n in names}
        sw["statistics"][str(B)] = {n: dict(df=dfs[n]) for n in names}
    B = np.array([rates(P)[0] for P in honest.values()])
    mean_h = float(B.mean(1).max()); u15 = max(rates(P)[1] for P in honest.values()); v15 = max(rates(P)[2] for P in honest.values())
    mg = {"bit_rate_max": [float(round(x + 0.05, 4)) for x in B.max(0)], "mean_rate_max": round(mean_h + 0.05, 4),
          "p_u15_max": round(u15 + 0.045, 4), "p_v15_max": round(v15 + 0.045, 4),
          "kf_p_v15_max": 0.28,
          "honest_envelope": {"bit_rate_max": B.max(0).tolist(), "mean_rate_max": mean_h, "p_u15_max": u15, "p_v15_max": v15,
                              "kf_4axis_p_v15_max_observed": 0.245033,
                              "n_laws": len(honest)},
          "margins": {"bit": 0.05, "mean": 0.05, "p_u15": 0.045, "p_v15": 0.045, "kf_p_v15": 0.035,
                      "basis": "targets/KATs: honest max over SPEC corners + driftlib BASE laws + margin >= 9 sampling sigma (N = 8192: sigma <= 0.0055) plus 0.025 for control-readout e01 <= 0.05; KF role only: kf_p_v15_max = 0.28 recalibrated for 4-axis JointBranchDM unkeyed cb register (max 0.2450 across 4 regimes, + >= 6 sigma margin)"}}
    return {"R3_SW": sw, "R3_MG": mg}


def sample_iid(P, T, rng):
    C = np.cumsum(P); C[-1] = 1.0
    return np.searchsorted(C, rng.random((T, N)), side="right").clip(0, 255)


def sample_mix_iid(PG, PX, lam, T, rng):
    return sample_iid(lam * PX + (1 - lam) * PG, T, rng)


def sample_window(PG, PX, T, rng):
    """one contiguous 1-PUB window: fraction w ~ U(0.1, 0.95) of the rows, anchored at the START or the END of the table
    (a window straddling a PUB boundary), at the bad law; the rest at the honest law."""
    CG = np.cumsum(PG); CG[-1] = 1.0; CX = np.cumsum(PX); CX[-1] = 1.0
    cells = np.empty((T, N), dtype=np.int64)
    ws = rng.uniform(0.1, 0.95, T); front = rng.random(T) < 0.5
    U = rng.random((T, N))
    for t in range(T):
        k = int(ws[t] * N)
        bad = np.zeros(N, bool)
        if front[t]: bad[:k] = True
        else: bad[N - k:] = True
        cells[t] = np.where(bad, np.searchsorted(CX, U[t], side="right"), np.searchsorted(CG, U[t], side="right"))
    return cells.clip(0, 255), ws, front


def rule_v3_certs(cells):
    out = []
    rs = R3.RuleS(design="H-direct/T5/(4,4)")
    full = np.stack([np.bincount(c, minlength=256) for c in cells])
    d0 = np.stack([np.bincount(c[(np.arange(N) % 8) < 2], minlength=256) for c in cells])
    r = rs.decide_batch(full, d0, full - d0, return_pairs=False)
    return r["certified"], r["d_hat"]


def rule_v4_certs(cells, rs4):
    folds = np.stack([rs4.counts_from_cells(c)[1] for c in cells])
    r = rs4.decide_batch(folds, return_pairs=False)
    return r["certified"], r["d_hat"]


def _stress_cell(args):
    e, model, lam, T, cfg, seed_int = args
    z = np.load(os.path.join(OUT, "c6_laws.npz"))
    rng = np.random.default_rng(seed_int)
    rs4 = R4.RuleS(design="H-direct/T5/(4,4)")
    row = dict(tables=0, wrong_v3_order_old=0, wrong_v4_raw=0, wrong_v4_order=0, wrong_v4_all=0, blocked_by=dict(order=0, sw=0, mg=0))
    for d in range(1, 11):
        PG, PX = z[f"good|d{d}"], z[f"e01_{e}|d{d}"]
        PG = np.clip(PG, 0, None) / PG.sum(); PX = np.clip(PX, 0, None) / PX.sum()
        if model == "iid":
            cells = sample_mix_iid(PG, PX, lam, T, rng)
        else:
            cells, _, _ = sample_window(PG, PX, T, rng)
        c3, d3 = rule_v3_certs(cells)
        og_old = np.array([G.order_guard(c, 8.0, 0.01)["flag"] if c3[i] else False for i, c in enumerate(cells)])
        row["wrong_v3_order_old"] += int((c3 & ~og_old & (d3 != d)).sum())
        c4, d4 = rule_v4_certs(cells, rs4)
        wrong = c4 & (d4 != d)
        row["wrong_v4_raw"] += int(wrong.sum())
        for i in np.where(wrong)[0]:
            g = G.all_guards(cells[i], ORDER_CFG, cfg, role="target")
            row["wrong_v4_order"] += int(not g["order_guard"]["flag"])
            row["wrong_v4_all"] += int(not g["any_flag"])
            row["blocked_by"]["order"] += int(g["order_guard"]["flag"]); row["blocked_by"]["sw"] += int(g["block_homogeneity_guard"]["flag"]); row["blocked_by"]["mg"] += int(g["marginal_collapse_guard"]["flag"])
        row["tables"] += T
    return f"e01={e}|{model}|{lam}", row


def main():
    from concurrent.futures import ProcessPoolExecutor
    T = int(sys.argv[1]) if len(sys.argv) > 1 else 1200
    t0 = time.time()
    z, honest = load_laws()
    cfg = thresholds(honest)
    res = dict(N=N, thresholds=cfg, T_per_cell=T)
    # -------- (2) honest false-block rates
    rng = np.random.default_rng(20261208)
    keys = sorted(honest)
    sel = [k for k in keys if k.split("|")[1] in ("K-median", "K-layered", "K-median-x1.5", "K-mcm5", "K-slow", "K-good", "K-mcm3", "K-median-x2", "K-median-x2.5") or k.startswith("BASE|")]
    sel = sel[:: max(1, len(sel) // 30)] if len(sel) > 30 else sel
    cnt = dict(tables=0, order_new=0, order_old=0, sw=0, mg=0, any=0)
    for k in sel:
        role = "kf" if (k.endswith("|KF") or k.startswith("W8Z6UM|")) else "target"
        cells = sample_iid(honest[k], 1000, rng)
        for c in cells:
            g = G.all_guards(c, ORDER_CFG, cfg, role=role)
            cnt["tables"] += 1
            cnt["order_new"] += g["order_guard"]["flag"]; cnt["sw"] += g["block_homogeneity_guard"]["flag"]
            cnt["mg"] += g["marginal_collapse_guard"]["flag"]; cnt["any"] += g["any_flag"]
            cnt["order_old"] += G.order_guard(c, 8.0, 0.01)["flag"]
    res["honest_false_block"] = dict(laws=len(sel), **cnt)
    print("honest", res["honest_false_block"], round(time.time() - t0, 1), flush=True)
    # -------- (3) stress
    tasks = []
    idx = 0
    for e in E01:
        for model in ("iid", "window"):
            lams = (0.5, 0.6, 0.7, 0.8, 0.9) if model == "iid" else (None,)
            for lam in lams:
                idx += 1
                tasks.append((e, model, lam, T, cfg, 2026120800 + idx))
    stress = {}
    workers = min(10, os.cpu_count() or 4)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for key, row in ex.map(_stress_cell, tasks):
            stress[key] = row
            print(key, {k: v for k, v in row.items() if k != "blocked_by"}, row["blocked_by"], round(time.time() - t0, 1), flush=True)
    res["stress"] = stress
    tot = dict(tables=sum(r["tables"] for r in stress.values()), wrong_v3_order_old=sum(r["wrong_v3_order_old"] for r in stress.values()),
               wrong_v4_raw=sum(r["wrong_v4_raw"] for r in stress.values()), wrong_v4_all=sum(r["wrong_v4_all"] for r in stress.values()))
    res["stress_totals"] = tot
    res["seconds"] = time.time() - t0
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "guards_calibration_v44.json"), "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print(tot)


if __name__ == "__main__":
    main()
