"""d0_selftest.py -- checks of driftlib before any drift result is computed.

  1. pinned upstream files (sha256) and the registered job structure;
  2. own key-compiled circuits: noiseless law of d1..d10 equals the ideal law (TVD <= 1e-12); KF equals (A1.1);
  3. DriftDM reproduces unmodified dmsim.BranchDM (K-median and x2, all 15 circuits) when per-qubit values are
     uniform, there is no detuning and e01 = e10 = e_ro; and it reproduces kf_gap/physics PhysBranchDM for an
     asymmetric readout (e01 != e10) on d4 and KF;
  4. vectorised analysis == pinned analyst.analyze_table / order_guard / cal_check and kfg_v41.kfg_table on
     random tables, including tables with forced order-guard flags;
  5. timing of one exact law.
Run: OMP_NUM_THREADS=2 python -I -B d0_selftest.py
"""
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import driftlib as D  # noqa: E402


def main():
    t0 = time.time()
    res = dict(pins=D.PIN_REPORT, structure_ok=D.check_structure())
    C = D.circuits()
    rs = D.rule()
    # 2. noiseless
    tv = {}
    for d in D.KEYS:
        P = D.W8L.p256_to_uv(D.W8L.sv_p256(C[f"d{d}"])).ravel()
        tv[d] = D.W8L.tvd(P, D.ideal_law(d))
    F16 = D.RSM.fejer(16, 1 / 32 - np.arange(16) / 16)
    LKF = np.zeros((16, 16))
    LKF[0, :] = F16
    PKF = D.W8L.p256_to_uv(D.W8L.sv_p256(C["KF"])).ravel()
    res["noiseless"] = dict(max_tvd_targets=max(tv.values()), kf_tvd_A1_1=D.W8L.tvd(PKF, LKF.ravel()))
    assert res["noiseless"]["max_tvd_targets"] <= 1e-12 and res["noiseless"]["kf_tvd_A1_1"] <= 1e-12
    # 3. DriftDM vs dmsim
    diffs = {}
    for nm, prm in (("K-median", D.BASE), ("x2", D.scaled(2.0))):
        mx = 0.0
        for n in D.CIRC_ORDER:
            a = D.law(C[n], prm)[0]
            b = D.law_dmsim(C[n], prm)
            mx = max(mx, float(np.abs(a - b).max()))
        diffs[nm] = mx
    # per-qubit overrides equal to the uniform values
    prm = dict(D.BASE, T1q={q: D.BASE["T1"] for q in range(5)}, T2q={q: D.BASE["T2"] for q in range(5)},
               det={q: 0.0 for q in range(5)}, e01=D.BASE["e_ro"], e10=D.BASE["e_ro"])
    diffs["explicit_uniform_overrides"] = float(np.abs(D.law(C["d7"], prm)[0] - D.law_dmsim(C["d7"], D.BASE)).max())
    res["driftdm_vs_dmsim_max_abs"] = diffs
    assert max(diffs.values()) < 1e-12
    # asymmetric readout vs physlib
    sys.path.insert(0, os.path.join(D.R6, "kf_gap", "physics"))
    import physlib as PL  # read-only
    asym = {}
    for n in ("d4", "KF"):
        prm = dict(D.BASE, e01=0.006, e10=0.04)
        a = D.law(C[n], prm)[0]
        P = PL.law(C[n], "K-median", extra=PL.PhysExtra(e01=0.006, e10=0.04))
        b = np.asarray(P, float).ravel()
        asym[n] = float(np.abs(a - b).max())
    res["asym_readout_vs_physlib_max_abs"] = asym
    assert max(asym.values()) < 1e-12
    # T1 drop on one qubit changes the law (sanity) and detuning 0 == none
    prm = dict(D.BASE, T1q={1: 20e-6})
    res["tls_control_tvd_vs_kmedian_d5"] = D.W8L.tvd(D.law(C["d5"], prm)[0], D.law(C["d5"], D.BASE)[0])
    # 4. analysis cross-check
    rng = np.random.default_rng(D.seed_of("selftest"))
    Pd = D.law(C["d6"], D.BASE)[0]
    Pkf = D.law(C["KF"], D.BASE)[0]
    Pca = D.law(C["CALC"], D.BASE)[0]
    Cd = D.cdfs([Pd, Pkf, Pca, np.full(256, 1 / 256)])
    tabs = {"target": D.draw_rows(Cd, np.zeros(8192, int), np.zeros(8192), 12, rng),
            "kf": D.draw_rows(Cd, np.ones(8192, int), np.zeros(8192), 12, rng),
            "cal": D.draw_rows(Cd, np.full(2048, 2), np.zeros(2048), 12, rng)}
    # forced order-guard flags: sort two target tables and one cal table
    tabs["target"][0] = np.sort(tabs["target"][0])
    tabs["cal"][0] = np.sort(tabs["cal"][0])
    tabs["kf"][1] = np.sort(tabs["kf"][1])
    guard = dict(z=8.0, frac=0.01)
    mism = 0
    nflags = 0
    for role, cells in tabs.items():
        pc = D.pattern_cell("CALC") if role == "cal" else None
        v = D.analyse_tables(cells, role, pc, rs)
        for i in range(cells.shape[0]):
            x = cells[i].astype(np.int64)
            og = D.AN.order_guard(x, 8.0, 0.01)
            nflags += int(og["flag"])
            mism += int(og["flag"] != bool(v["og"][i]))
            if role == "cal":
                cc = D.AN.cal_check(x, [int(ch) for ch in D.campaign()["calibration"]["patterns"]["CALC"]])
                mism += int(cc["canary_ok"] != bool(v["canary_ok"][i]))
                continue
            t = D.AN.analyze_table(rs, x, guard)
            mism += int(t["certified"] != bool(v["cert"][i])) + int(t["cert_key"] != int(v["key"][i]))
            mism += int(t["d_hat"] != int(v["d_hat"][i])) + int(abs(t["log_EI"] - float(v["log_EI"][i])) > 1e-9)
            if role == "kf":
                k = D.KG.kfg_table(x)
                mism += int(abs(k["log_E"] - float(v["kfg"][i])) > 1e-9)
    res["analysis_crosscheck"] = dict(tables=sum(c.shape[0] for c in tabs.values()), mismatches=mism,
                                      forced_order_guard_flags=nflags)
    assert mism == 0 and nflags >= 3
    # 5. timing
    ts = time.time()
    D.law(C["d3"], D.BASE)
    res["seconds_one_target_law"] = time.time() - ts
    ts = time.time()
    D.law(C["KF"], D.BASE)
    res["seconds_KF_law"] = time.time() - ts
    res["seconds"] = time.time() - t0
    D.dumpj(res, os.path.join(D.OUT, "d0_selftest.json"))
    print({k: v for k, v in res.items() if k != "pins"})


if __name__ == "__main__":
    main()
