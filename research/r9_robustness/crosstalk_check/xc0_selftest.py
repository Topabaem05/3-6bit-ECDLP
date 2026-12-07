"""xc0_selftest.py -- self-tests of the checker's simulator (xclib).
C1  zero crosstalk == R1 dmsim.BranchDM for all 19 circuits, K-median and x2.
C2  noiseless ZZ / spectator shifts vs an INDEPENDENT pure-state implementation written here (own schedule code,
    lumped exact diagonal phases applied before every non-diagonal gate, global time order).
C3  analytic Ramsey: control superposition, neighbour in |1>, P(ca0 = 1) = sin^2(phi/2), phi = 2 pi zeta dt;
    spectator shift on local 0: same with the static shift.
C4  spill-over: x on the three control neighbours (CALZXT-like): control flip = (1 - (1 - 4p/3)^3)/2, p = c * p1.
C5  measurement dephasing / drive phase / ZZ leave the Z-eigenstate key-free circuits (CALA..D, CALZ, CALT, CALZXT)
    exactly unchanged in the noiseless model; KF0/KF unchanged under p_md and drive (noiseless).
Writes out/xc0_selftest.json."""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = "/Users/topamini/code/양자연구/research/r9_robustness/crosstalk_check"
sys.path.insert(0, HERE)
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r1_qasm_audit")
import numpy as np  # noqa: E402
import xclib as X  # noqa: E402
import xccirc as XC  # noqa: E402
import dmsim  # noqa: E402

NOISELESS = dict(e1=0.0, e2=0.0, e_ro=0.0, T1=None, T2=None, t1q=32e-9, t2q=68e-9, t_meas=0.6e-6, t_ff=0.6e-6)


# ------------------------------------------------------------------ independent pure-state reference
def ref_pure(ops, nz, zz_hz=None, shift_hz=None, gf=0.0):
    """Pure-state branches; own schedule; exact diagonal phases lumped before each non-diagonal gate."""
    zz_hz = zz_hz or {}
    shift_hz = shift_hz or {}
    # own schedule (dmsim semantics)
    clock = [0.0] * 5
    btime = {}
    events = []          # (time, order, op, kind)
    czwin = {e: [] for e in zz_hz}
    for k, op in enumerate(ops):
        if op[0] == "rz":
            events.append((clock[op[1]], k, op, "diag"))
        elif op[0] in ("sx", "x"):
            events.append((clock[op[1]] + gf * nz["t1q"], k, op, "nd"))
            clock[op[1]] += nz["t1q"]
        elif op[0] == "cz":
            a, b = op[1], op[2]
            s = max(clock[a], clock[b])
            events.append((s + gf * nz["t2q"], k, op, "diag"))
            e = (min(a, b), max(a, b))
            if e in czwin:
                czwin[e].append((s, s + nz["t2q"]))
            clock[a] = clock[b] = s + nz["t2q"]
        elif op[0] == "measure":
            q = op[1]
            bpos = op[2][1] + (4 if op[2][0] == "cb" else 0)
            events.append((clock[q], k, op, "meas"))
            clock[q] += nz["t_meas"]
            btime[bpos] = clock[q]
        elif op[0] == "if":
            q = op[2][0][1]
            bpos = op[1][1] + (4 if op[1][0] == "cb" else 0)
            s = clock[q]
            if abs(btime[bpos] - s) < 1e-15:
                s = max(s, btime[bpos] + nz["t_ff"])
            dur = nz["t1q"] * sum(1 for o in op[2] if o[0] != "rz")
            events.append((s + gf * dur, k, op, "if"))
            clock[q] = s + dur
    events.sort(key=lambda z: (z[0], z[1]))
    psi = np.zeros((32, 1), complex)
    psi[0, 0] = 1
    rec = np.zeros(1, np.int64)
    last_e = {e: 0.0 for e in zz_hz}
    last_q = {q: 0.0 for q in shift_hz}
    idx = np.arange(32)

    def ontime(e, a, b):
        s = b - a
        for x, y in czwin[e]:
            s -= max(0.0, min(y, b) - max(x, a))
        return s

    def phases_before(q, t):
        nonlocal psi
        ph = np.zeros(32)
        for e, z in zz_hz.items():
            if q in e and t > last_e[e]:
                both = ((idx >> e[0]) & 1) & ((idx >> e[1]) & 1)
                ph -= 2 * math.pi * z * ontime(e, last_e[e], t) * both
                last_e[e] = t
        if q in shift_hz and t > last_q[q]:
            ph -= 2 * math.pi * shift_hz[q] * (t - last_q[q]) * ((idx >> q) & 1)
            last_q[q] = t
        psi = psi * np.exp(1j * ph)[:, None]

    def apply1(P, U, q):
        T = P.reshape(2 ** (4 - q), 2, 2 ** q, -1)
        T = np.einsum("ab,xbyk->xayk", U, T)
        return T.reshape(32, -1)

    for t, k, op, kind in events:
        if kind == "nd":
            phases_before(op[1], t)
            psi = apply1(psi, X.u1(op), op[1])
        elif op[0] == "rz":
            psi = apply1(psi, X.rz_mat(op[2]), op[1])
        elif op[0] == "cz":
            s = 1 - 2 * (((idx >> op[1]) & 1) & ((idx >> op[2]) & 1))
            psi = psi * s[:, None]
        elif op[0] == "measure":
            q = op[1]
            bpos = op[2][1] + (4 if op[2][0] == "cb" else 0)
            sel = (idx >> q) & 1
            psi = np.concatenate([psi * (sel == 0)[:, None], psi * (sel == 1)[:, None]], axis=1)
            rec = np.concatenate([rec, rec | (1 << bpos)])
        elif op[0] == "if":
            bpos = op[1][1] + (4 if op[1][0] == "cb" else 0)
            m = ((rec >> bpos) & 1) == 1
            for o in op[2]:
                if o[0] != "rz":
                    phases_before(o[1], t)
                if m.any():
                    psi[:, m] = apply1(psi[:, m], X.u1(o), o[1])
    P = np.zeros(256)
    np.add.at(P, rec, (np.abs(psi) ** 2).sum(0))
    return P


def main():
    out = {}
    C = XC.all_circuits()
    # C1
    mx = 0.0
    for f in (1.0, 2.0):
        nz = X.setting(f)
        for n, ops in C.items():
            P = X.simulate(ops, nz)
            D = dmsim.BranchDM(dmsim.Noise(**{k: nz[k] for k in ("e1", "e2", "e_ro", "T1", "T2", "t1q", "t2q",
                                                                    "t_meas", "t_ff")})).run_ops(ops).probs256()
            mx = max(mx, float(np.abs(P - D).max()))
    out["C1_zero_xt_vs_dmsim_max_abs"] = mx
    # C2
    rows = []
    cases = [("T7", {e: 30e3 for e in X.EDGES}, {}), ("T2", {e: -30e3 for e in X.EDGES}, {}),
             ("T9", {e: 100e3 for e in X.EDGES}, {}),
             ("T4", {(0, 1): 12e3, (1, 2): 47e3, (1, 3): -8e3, (3, 4): 25e3}, {0: 20e3, 4: -15e3}),
             ("KF", {e: 100e3 for e in X.EDGES}, {}), ("KF0", {e: 100e3 for e in X.EDGES}, {2: 30e3})]
    for gf in (0.0, 0.5):
        for n, zz, sh in cases:
            P = X.simulate(C[n], NOISELESS, dict(zz=zz, shift=sh, gf=gf))
            R = ref_pure(C[n], NOISELESS, zz, sh, gf)
            P0 = X.simulate(C[n], NOISELESS)
            rows.append(dict(circ=n, gf=gf, max_abs=float(np.abs(P - R).max()),
                             tvd_vs_noiseless=float(0.5 * np.abs(X.p256_to_cells(P) - X.p256_to_cells(P0)).sum())))
    out["C2_noiseless_zz_vs_independent"] = rows
    out["C2_max_abs"] = max(r["max_abs"] for r in rows)
    # C3 Ramsey
    H = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2)]
    rr = []
    for zeta, nczs in ((50e3, 20), (20e3, 50), (-35e3, 33)):
        ops = [("x", 0)] + H + [("cz", 3, 4)] * nczs + [("cz", 1, 3)] + H + [("measure", 1, ("ca", 0))]
        P = X.simulate(ops, NOISELESS, dict(zz={(0, 1): zeta}, gf=0.5))
        dt = nczs * 68e-9 + 68e-9 + 16e-9 + 16e-9 + 32e-9 - 16e-9 - 16e-9
        # sx_1 midpoint 16 ns; cz(1,3) starts at nczs*68 ns, ends +68; second sx midpoint +16 ns after that
        dt = (nczs * 68e-9 + 68e-9 + 16e-9) - 16e-9
        phi = 2 * math.pi * zeta * dt
        rr.append(dict(zeta=zeta, dt=dt, p1=float(P[1]), analytic=math.sin(phi / 2) ** 2,
                       diff=abs(float(P[1]) - math.sin(phi / 2) ** 2)))
    H0 = [("rz", 0, math.pi / 2), ("sx", 0), ("rz", 0, math.pi / 2)]
    ops = H0 + [("cz", 1, 3)] * 30 + [("cz", 0, 1)] + H0 + [("measure", 0, ("ca", 0))]
    P = X.simulate(ops, NOISELESS, dict(shift={0: 40e3}, gf=0.5))
    dt = (30 * 68e-9 + 68e-9 + 16e-9) - 16e-9
    phi = 2 * math.pi * 40e3 * dt
    rr.append(dict(shift_local0=40e3, dt=dt, p1=float(P[1]), analytic=math.sin(phi / 2) ** 2,
                   diff=abs(float(P[1]) - math.sin(phi / 2) ** 2)))
    out["C3_ramsey"] = rr
    out["C3_max_diff"] = max(r["diff"] for r in rr)
    # C4 spill-over
    nz = dict(NOISELESS, e1=2.5e-4)
    c = 3.0
    ops = [("x", 0), ("x", 2), ("x", 3), ("measure", 1, ("ca", 0))]
    P = X.simulate(ops, nz, dict(spill=c))
    p = c * 1.5 * 2.5e-4
    pred = (1 - (1 - 4 * p / 3) ** 3) / 2
    out["C4_spill"] = dict(p1_control=float(P[1]), predicted=pred, diff=abs(float(P[1]) - pred))
    # C5 invariances (noiseless)
    inv = {}
    for n in ("CALA", "CALB", "CALC", "CALD", "CALZ", "CALT", "CALZXT", "KF0", "KF"):
        P0 = X.simulate(C[n], NOISELESS)
        d = {}
        for lab, xt in (("p_md_0.2", dict(p_md=0.2)), ("drive_0.03", dict(drive=0.03)),
                        ("zz_100kHz", dict(zz={e: 100e3 for e in X.EDGES})),
                        ("spec_30kHz", dict(shift={0: 30e3, 2: 30e3, 4: 60e3}))):
            d[lab] = float(np.abs(X.simulate(C[n], NOISELESS, xt) - P0).max())
        inv[n] = d
    out["C5_noiseless_invariance_max_abs"] = inv
    ok = (out["C1_zero_xt_vs_dmsim_max_abs"] < 1e-12 and out["C2_max_abs"] < 1e-12 and out["C3_max_diff"] < 1e-12
          and out["C4_spill"]["diff"] < 1e-12)
    out["all_pass_C1_C4"] = bool(ok)
    with open(os.path.join(HERE, "out", "xc0_selftest.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
