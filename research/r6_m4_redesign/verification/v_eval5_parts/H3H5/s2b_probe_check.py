"""s2b_probe_check.py -- the P1 probe rule F8 under the SPEC noise model (found by the H3 run).

1. own probe laws vs the producer simulator dmsim.BranchDM (comparison only; ops converted to r1lib format)
2. own F8 statistic vs the pinned analyst.cal_check (comparison only)
3. per setting: 100,000 independent P1 draws (PRB_ALIGN 2048, PRB_PAT 512, PRB_PATC 1024): P(F5 / F6 / F7 / F8 fail),
   P(worst e_hat > readout_error_max_control = 0.03, 'other placement advised'), mean of the F8 components
4. e_ro sweep on K-median and on K-median-x1.5 (other parameters fixed): P(F8 fail)
Output: out/s2b_probe_check.json
"""
import hashlib
import importlib.util
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
import h3h5lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = L.R6
REG = json.load(open(L.REG))
PDIR = os.path.join(R6, REG["operator_chain"]["settings"]["probe_circuits"]["dir"])
PAT = {k: np.array([int(c) for c in v]) for k, v in REG["operator_chain"]["probe_rules"]["expected_patterns"].items()}
F5 = REG["operator_chain"]["probe_rules"]["thresholds"]["F5_min_frac_u_equals_v"]
LAY = REG["operator_chain"]["settings"]["layout"]


def to_r1(ops):
    out = []
    for o in ops:
        if o[0] == "m":
            out.append(("measure", o[1], ("ca" if o[2] < 4 else "cb", o[2] % 4)))
        elif o[0] == "if":
            out.append(("if", ("ca" if o[1] < 4 else "cb", o[1] % 4), [tuple(x) for x in o[2]]))
        else:
            out.append(tuple(o))
    return out


def probe_draw(rng, laws, T):
    xa = E.rows(rng, laws["PRB_ALIGN"], T, 2048)
    frac = ((xa >> 4) == (xa & 15)).mean(1)
    ogA, _ = L.order_guard_rows(xa)
    worst = np.zeros(T)
    comp = {}
    f7 = np.ones(T, bool)
    ogP = np.zeros(T, bool)
    for cid, N in (("PRB_PAT", 512), ("PRB_PATC", 1024)):
        x = E.rows(rng, laws[cid], T, N)
        f7 &= L.bincount_rows(x).argmax(1) == L.pattern_cell("".join(map(str, PAT[cid])))
        o, _ = L.order_guard_rows(x)
        ogP |= o
        a, b0, b1 = E.cal_errors(x, PAT[cid])
        comp[cid] = (a, b0, b1)
        worst = np.maximum(worst, np.maximum(a, np.maximum(b0, b1)))
    return dict(f5=frac < F5, f6=ogA | ogP, f7=~f7, f8=worst > LAY["sim_region"]["readout_error_max"],
                adv=worst > LAY["readout_error_max_control"], worst=worst, comp=comp)


def laws_for(setting_dict):
    out = {}
    for cid in ("PRB_ALIGN", "PRB_PAT", "PRB_PATC"):
        out[cid] = L.exact_law(L.parse_qasm(os.path.join(PDIR, cid + ".qasm")), setting_dict)[0]
    return out


def main():
    t0 = time.time()
    res = {}
    # ---- 1. producer simulator cross-check (comparison only)
    sys.path.insert(0, os.path.join(os.path.dirname(R6), "r1_qasm_audit"))
    import dmsim  # noqa: E402
    mx = 0.0
    for s in L.SETTING_ORDER:
        S = L.SETTINGS[s]
        nz = dmsim.Noise(e1=S["e1"], e2=S["e2"], e_ro=S["e_ro"], T1=S["T1"], T2=S["T2"], t1q=S["t1q"], t2q=S["t2q"],
                         t_meas=S["t_meas"], t_ff=S["t_ff"])
        for cid in ("PRB_ALIGN", "PRB_PAT", "PRB_PATC"):
            ops = L.parse_qasm(os.path.join(PDIR, cid + ".qasm"))
            mine = L.exact_law(ops, s)[0]
            b = dmsim.BranchDM(nz).run_ops(to_r1(ops))
            P = dmsim.record_to_uv(b.probs256()).ravel()
            mx = max(mx, float(np.abs(mine - P).max()))
    res["probe_laws_vs_dmsim_max_abs_diff"] = mx
    # ---- 2. own F8 components vs pinned analyst.cal_check (comparison only)
    raw = open(os.path.join(R6, "w10_tools/analyst/analyst.py"), "rb").read()
    assert hashlib.sha256(raw).hexdigest() == REG["pins"]["w10_tools/analyst/analyst.py"]
    spec = importlib.util.spec_from_file_location("p_an2", os.path.join(R6, "w10_tools/analyst/analyst.py"))
    AN = importlib.util.module_from_spec(spec)
    exec(compile(raw, "analyst.py", "exec"), AN.__dict__)
    z = np.load(os.path.join(HERE, "laws", "laws_own.npz"))
    rng = np.random.default_rng(77)
    mism = 0
    maxd = 0.0
    for k in range(300):
        s = L.SETTING_ORDER[k % 9]
        cid = ("PRB_PAT", "PRB_PATC")[k % 2]
        N = 512 if cid == "PRB_PAT" else 1024
        x = E.rows(rng, z[f"{cid}|{s}"], 1, N)
        a, b0, b1 = E.cal_errors(x, PAT[cid])
        cc = AN.cal_check(x[0], [int(c) for c in PAT[cid]])
        th = (cc["first_cycle"]["e_hat"], cc["pooled_cycles_1_7"]["prepared_0"]["e_hat"],
              cc["pooled_cycles_1_7"]["prepared_1"]["e_hat"])
        d = max(abs(a[0] - th[0]), abs(b0[0] - th[1]), abs(b1[0] - th[2]))
        maxd = max(maxd, d)
        mism += int(d > 1e-12)
    res["f8_components_vs_pinned_cal_check"] = dict(n=300, mismatches=mism, max_abs_diff=maxd)
    # ---- 3. per setting P1 verdict rates
    per = {}
    for s in L.SETTING_ORDER:
        laws = {c: z[f"{c}|{s}"] for c in ("PRB_ALIGN", "PRB_PAT", "PRB_PATC")}
        acc = dict(n=0, F5=0, F6=0, F7=0, F8=0, any=0, advised=0)
        means = {}
        for rep in range(20):
            d = probe_draw(rng, laws, 5000)
            acc["n"] += 5000
            for k, kk in (("F5", "f5"), ("F6", "f6"), ("F7", "f7"), ("F8", "f8")):
                acc[k] += int(d[kk].sum())
            acc["any"] += int((d["f5"] | d["f6"] | d["f7"] | d["f8"]).sum())
            acc["advised"] += int(d["adv"].sum())
            for cid, (a, b0, b1) in d["comp"].items():
                m = means.setdefault(cid, [0.0, 0.0, 0.0])
                m[0] += a.mean() / 20
                m[1] += b0.mean() / 20
                m[2] += b1.mean() / 20
        acc["P_DO_NOT_START"] = acc["any"] / acc["n"]
        acc["P_other_placement_advised"] = acc["advised"] / acc["n"]
        acc["mean_first_cycle_pooled0_pooled1"] = {c: [round(v, 5) for v in m] for c, m in means.items()}
        acc["e_ro_model"] = L.SETTINGS[s]["e_ro"]
        per[s] = acc
    res["per_setting_100k"] = per
    # ---- 4. e_ro sweeps
    sweep = {}
    for base in ("K-median", "K-median-x1.5"):
        rows = []
        for ero in (0.010, 0.0125, 0.015, 0.0175, 0.020, 0.0225, 0.025, 0.0275, 0.030):
            S = dict(L.SETTINGS[base], e_ro=ero)
            laws = laws_for(S)
            d = probe_draw(rng, laws, 20000)
            rows.append(dict(e_ro=ero, P_F8_fail=float(d["f8"].mean()), P_advised=float(d["adv"].mean()),
                             mean_worst=float(d["worst"].mean())))
        sweep[base] = rows
    res["e_ro_sweep_20k"] = sweep
    res["thresholds"] = dict(F8_do_not_run=LAY["sim_region"]["readout_error_max"],
                             other_placement_advised=LAY["readout_error_max_control"], F5=F5)
    res["seconds"] = round(time.time() - t0, 1)
    json.dump(res, open(os.path.join(HERE, "out", "s2b_probe_check.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
