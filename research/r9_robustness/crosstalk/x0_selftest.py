"""x0_selftest.py -- checks of the crosstalk extension (xtlib.XtBranchDM + insert_xt).  Simulation only.

T1  every crosstalk parameter 0 -> law equals physlib.PhysBranchDM / dmsim on the original (program-order) op list
    (19 circuits x K-median, K-median-x2).  Also checks that time ordering alone changes nothing.
T2  noiseless ZZ (+ spectator shift) against an INDEPENDENT brute-force implementation: own ASAP scheduler, statevector
    branches, global event order, total ZZ phase of all edges applied between consecutive events (CZ on the same
    edge excluded).  Circuits d2, d7, KF; zeta = +-30 kHz, 100 kHz, per-edge pattern; spectator shift 50 kHz on q4.
T3  analytic Ramsey: x(0); H(1); 4k sx(2); cz(1,2) cz(1,2); H(1); measure(1) with ZZ only on edge 0-1:
    P(record 1) = sin^2(phi/2), phi = 2 pi zeta dt, dt = H-midpoint separation.  Same for a static spectator shift.
T4  measurement-induced dephasing and coherent drive phase leave KF, CAL and pre-job laws unchanged (registers in
    |0> are Z eigenstates); they change the target laws.  ZZ leaves the control-only CAL circuits unchanged (noisy) and
    KF / KF0 unchanged noiselessly; with noise KF / KF0 move a little (noise excites the register): size reported.
T5  spillover: CALZXT-like circuit with only e1 and spill_c = 1: P(ca0 = 1) = (1 - (1 - 4p/3)^3) / 2, p = 1.5 e1.
T6  trace and positivity of every law in a stress combination.
Output: out/x0_selftest.json.  Run: OMP_NUM_THREADS=2 python -I -B x0_selftest.py
"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import xtlib as X  # noqa: E402

dmsim, P = X.dmsim, X.P


def nz_free(**ov):
    s = dict(e1=0.0, e2=0.0, e_ro=0.0, T1=None, T2=None, t1q=32e-9, t2q=68e-9, t_meas=0.6e-6, t_ff=0.6e-6)
    s.update(ov)
    return dmsim.Noise(**s)


# ------------------------------------------------------------------------------------------ independent brute force
def _u1(op):
    k = op[0]
    if k == "rz":
        t = op[2]
        return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])
    if k == "sx":
        return 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    if k == "x":
        return np.array([[0, 1], [1, 0]], dtype=complex)
    raise ValueError(op)


def _apply1(psi, U, q):
    # psi: (32, B), basis index bit q = qubit q
    sh = psi.reshape((2,) * 5 + (psi.shape[1],))
    ax = 4 - q
    sh = np.moveaxis(np.tensordot(U, sh, axes=([1], [ax])), 0, ax)
    return sh.reshape(32, -1)


def brute_probs(ops, nz, edge_hz, shift_hz=None):
    shift_hz = shift_hz or {}
    # own scheduler (dmsim timing rules re-implemented)
    clk = [0.0] * 5
    btime = {}
    ev = []
    for i, op in enumerate(ops):
        k = op[0]
        if k in ("rz", "sx", "x"):
            d = 0.0 if k == "rz" else nz.t1q
            s = clk[op[1]]
            clk[op[1]] = s + d
        elif k == "cz":
            s = max(clk[op[1]], clk[op[2]])
            d = nz.t2q
            clk[op[1]] = clk[op[2]] = s + d
        elif k == "measure":
            s = clk[op[1]]
            d = nz.t_meas
            clk[op[1]] = s + d
            btime[op[2]] = clk[op[1]]
        elif k == "if":
            q = op[2][0][1]
            bt = btime[op[1]]
            s = max(clk[q], bt + nz.t_ff) if abs(bt - clk[q]) < 1e-15 else clk[q]
            d = sum(1 for o in op[2] if o[0] != "rz") * nz.t1q
            clk[q] = s + d
        ev.append((s + 0.5 * d, i, op, s, d))
    ev.sort(key=lambda e: (e[0], e[1]))
    psi = np.zeros((32, 1), complex)
    psi[0, 0] = 1
    rec = [dict()]
    idx = np.arange(32)
    cz_iv = {e: [] for e in edge_hz}
    for (_, _, op, s, d) in ev:
        if op[0] == "cz":
            cz_iv[tuple(sorted(op[1:3]))].append((s, s + d))
    tlast = 0.0
    for (tm, _, op, s, d) in ev:
        # global ZZ / shift phases on [tlast, tm]
        if tm > tlast:
            ph = np.zeros(32)
            for e, hz in edge_hz.items():
                if hz:
                    excl = sum(max(0.0, min(b, tm) - max(a, tlast)) for a, b in cz_iv[e])
                    n = ((idx >> e[0]) & 1) & ((idx >> e[1]) & 1)
                    ph += 2 * math.pi * hz * ((tm - tlast) - excl) * n
            for q, hz in shift_hz.items():
                ph += 2 * math.pi * hz * (tm - tlast) * ((idx >> q) & 1)
            psi = psi * np.exp(-1j * ph)[:, None]
            tlast = tm
        k = op[0]
        if k in ("rz", "sx", "x"):
            psi = _apply1(psi, _u1(op), op[1])
        elif k == "cz":
            sgn = np.where(((idx >> op[1]) & 1) & ((idx >> op[2]) & 1), -1.0, 1.0)
            psi = psi * sgn[:, None]
        elif k == "measure":
            q = op[1]
            m1 = ((idx >> q) & 1) == 1
            p0 = psi * (~m1)[:, None]
            p1 = psi * m1[:, None]
            psi = np.concatenate([p0, p1], axis=1)
            rec = [{**r, op[2]: 0} for r in rec] + [{**r, op[2]: 1} for r in rec]
        elif k == "if":
            sel = np.array([r[op[1]] == 1 for r in rec])
            if sel.any():
                sub = psi[:, sel]
                for b in op[2]:
                    sub = _apply1(sub, _u1(b), b[1])
                psi[:, sel] = sub
    out = np.zeros(256)
    for j, r in enumerate(rec):
        x = sum(v << (i + (4 if reg == "cb" else 0)) for (reg, i), v in r.items())
        out[x] += float(np.sum(np.abs(psi[:, j]) ** 2))
    return out


def xt_probs(ops, nz, xt, shift=None):
    ops2 = X.insert_xt(ops, nz, xt, shift)
    return X.XtBranchDM(nz, None, xt).run_ops(ops2).probs256()


def main():
    t0 = time.time()
    C = X.circuits()
    res = {}
    # ---------------------------------------------------------------- T1
    mx = 0.0
    mx_order = 0.0
    for setting in ("K-median", "K-median-x2"):
        nz = X.noise(setting)
        for k, ops in C.items():
            a = X.law256(ops, setting, X.XT())
            b = P.PhysBranchDM(nz).run_ops(ops).probs256()
            c = dmsim.BranchDM(nz).run_ops(ops).probs256()
            mx = max(mx, float(np.abs(a - b).max()), float(np.abs(a - c).max()))
            ot, _ = X.time_order(ops, nz)
            mx_order = max(mx_order, float(np.abs(dmsim.BranchDM(nz).run_ops(ot).probs256() - c).max()))
    res["T1"] = dict(max_abs_diff_vs_physlib_dmsim=mx, max_abs_diff_time_ordered_dmsim=mx_order,
                     ok=bool(mx < 1e-13 and mx_order < 1e-13))
    print("T1", res["T1"], flush=True)
    # ---------------------------------------------------------------- T2
    nzf = nz_free()
    cases = []
    for cid in ("d2", "d7", "KF"):
        for xt, shift in ((X.XT(zz_khz=30.0), None), (X.XT(zz_khz=-30.0), None), (X.XT(zz_khz=100.0), None),
                          (X.XT(zz_edges_khz={"0-1": 40.0, "1-2": -25.0, "1-3": 10.0, "3-4": 60.0}), None),
                          (X.XT(zz_khz=20.0), {4: 50e3, 0: -30e3})):
            a = xt_probs(C[cid], nzf, xt, shift)
            b = brute_probs(C[cid], nzf, xt.edge_rates_hz(), shift)
            z = brute_probs(C[cid], nzf, {e: 0.0 for e in X.T5_EDGES})
            cases.append(dict(circuit=cid if cid == "KF" else "target", zz=xt.zz_khz, edges=xt.zz_edges_khz,
                              shift=bool(shift), max_abs_diff=float(np.abs(a - b).max()),
                              tvd_vs_no_zz=float(0.5 * np.abs(b - z).sum())))
    res["T2"] = dict(cases=cases, max_abs_diff=max(c["max_abs_diff"] for c in cases),
                     ok=bool(max(c["max_abs_diff"] for c in cases) < 1e-10))
    print("T2 max diff", res["T2"]["max_abs_diff"], [round(c["tvd_vs_no_zz"], 4) for c in cases], flush=True)
    # ---------------------------------------------------------------- T3
    t3 = []
    H = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2)]
    for k4, zk in ((5, 50.0), (40, 20.0), (80, -35.0)):
        ops = [("x", 0)] + H + [("sx", 2)] * (4 * k4) + [("cz", 1, 2), ("cz", 1, 2)] + H + [("measure", 1, ("ca", 0))]
        dt = 4 * k4 * nzf.t1q + 2 * nzf.t2q          # H midpoints: 16 ns and 4k*32 + 136 + 16 ns
        phi = 2 * math.pi * zk * 1e3 * dt
        xt = X.XT(zz_edges_khz={"0-1": zk})
        p1 = float(xt_probs(ops, nzf, xt)[1])
        # static spectator-like shift on the control: same Ramsey, no x(0)
        ops2 = H + [("sx", 2)] * (4 * k4) + [("cz", 1, 2), ("cz", 1, 2)] + H + [("measure", 1, ("ca", 0))]
        p1s = float(xt_probs(ops2, nzf, X.XT(), {1: zk * 1e3})[1])
        t3.append(dict(k=k4, zeta_khz=zk, dt_ns=dt * 1e9, expected=math.sin(phi / 2) ** 2, zz=p1, shift=p1s))
    res["T3"] = dict(cases=t3, ok=all(abs(c["zz"] - c["expected"]) < 1e-12 and abs(c["shift"] - c["expected"]) < 1e-12
                                      for c in t3))
    print("T3", res["T3"], flush=True)
    # ---------------------------------------------------------------- T4
    t4 = {}
    for name, xt in (("md 0.3 all", X.XT(p_md=0.3, p_md_far=0.3)), ("drive 0.05", X.XT(drive_phase=0.05))):
        inv = max(float(np.abs(X.law256(C[k], "K-median", xt) - X.law256(C[k], "K-median")).max())
                  for k in ("KF", "KF0", "CALA", "CALB", "CALC", "CALD", "CALZ", "CALT", "CALZXT"))
        tgt = float(0.5 * np.abs(X.law256(C["d7"], "K-median", xt) - X.law256(C["d7"], "K-median")).sum())
        t4[name] = dict(max_diff_register_zero_circuits=inv, tvd_target_d7=tgt)
    # ZZ: control-only circuits (control never in superposition) are invariant even with noise; KF / KF0 are
    # invariant only noiselessly (noise excites the register, then ZZ acts on the control's phase): report the size.
    t4["zz 100kHz CAL (noisy)"] = dict(max_diff_register_zero_circuits=max(
        float(np.abs(X.law256(C[k], "K-median", X.XT(zz_khz=100.0)) - X.law256(C[k], "K-median")).max())
        for k in ("CALA", "CALB", "CALC", "CALD", "CALZ", "CALT", "CALZXT")))
    t4["zz 100kHz KF/KF0 (noiseless)"] = dict(max_diff_register_zero_circuits=max(
        float(np.abs(xt_probs(C[k], nz_free(), X.XT(zz_khz=100.0)) - xt_probs(C[k], nz_free(), X.XT())).max())
        for k in ("KF", "KF0")))
    t4_info = {k: float(0.5 * np.abs(X.law256(C[k], "K-median", X.XT(zz_khz=z)) - X.law256(C[k], "K-median")).sum())
               for k in ("KF", "KF0") for z in (100.0,)}
    res["T4"] = dict(cases=t4, info_tvd_KF_KF0_K_median_zz100kHz=t4_info,
                     ok=all(v["max_diff_register_zero_circuits"] < 1e-13 for v in t4.values()) and
                     all(v["tvd_target_d7"] > 1e-3 for k, v in t4.items() if "tvd_target_d7" in v))
    print("T4", res["T4"], flush=True)
    # ---------------------------------------------------------------- T5
    e1 = 1e-2
    nz5 = nz_free(e1=e1)
    p = 1.5 * e1
    ops = [("x", 0), ("x", 2), ("x", 3), ("measure", 1, ("ca", 0)), ("if", ("ca", 0), [("x", 1)])]
    pr = xt_probs(ops, nz5, X.XT(spill_c=1.0))
    got = float(pr[1::2].sum())                     # record bit 0 = 1
    exp = (1 - (1 - 4 * p / 3) ** 3) / 2
    res["T5"] = dict(p_ca0_1=got, expected=exp, ok=abs(got - exp) < 1e-13)
    print("T5", res["T5"], flush=True)
    # ---------------------------------------------------------------- T6
    xt = X.XT(zz_khz=30.0, zz_spec_khz=30.0, p_th=0.05, p_md=0.05, spill_c=1.0, drive_phase=0.01)
    tr, mn = 0.0, 1.0
    for k in ("d1", "d7", "d10", "KF", "KF0", "CALZXT"):
        L = X.law256(C[k], "K-median-x2", xt)
        tr = max(tr, abs(L.sum() - 1))
        mn = min(mn, float(L.min()))
    res["T6"] = dict(max_trace_dev=tr, min_prob=mn, ok=bool(tr < 1e-10 and mn > -1e-12))
    print("T6", res["T6"], flush=True)
    res["all_ok"] = all(v["ok"] for v in res.values() if isinstance(v, dict) and "ok" in v)
    res["sec"] = round(time.time() - t0, 1)
    res["upstream_sha256"] = X.upstream_hashes()
    X.dumpj(res, os.path.join(X.OUT, "x0_selftest.json"))
    print("all_ok", res["all_ok"], "sec", res["sec"])


if __name__ == "__main__":
    main()
