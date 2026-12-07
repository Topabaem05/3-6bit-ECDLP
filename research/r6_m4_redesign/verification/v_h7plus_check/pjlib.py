"""pjlib.py -- checker's OWN Aer model of the kf_gap/physics control-leakage and non-QND mechanisms (corner C* of the
v4.1 calibration pre-job), written from the physlib.PhysBranchDM documentation/semantics; physlib is used only as the
exact reference it is compared against.

Encoding: qubits 0..4 system (control c = 1), 5 = readout ancilla, 6 = leak flag F.  The control's |2> is |F=1, c=0>
(c is a placeholder |0>).  Sector F=0 = physlib R, sector F=1 = physlib RL; channels never create coherence between
the sectors, so 'conditioned on F' channels use block Kraus sets {K (x) |f><f|} u {I (x) |1-f><1-f|}.
Per event (physlib order):
  control 1Q gate (sx/x)     : gate, depolarizing, only in F=0 (controlled unitary / conditioned Kraus); relaxation
                               unconditional (identity on the |0> placeholder); rz unconditional (trivial on |0><0|)
  register 1Q gate           : as cklib (both sectors)
  CZ register-register       : as cklib (both sectors)
  CZ with the control        : idle relaxation; |2>->|1> decay since the last control event (Kraus on (c, F));
                               CZ (trivial in F=1); 2Q depolarizing on (c, p) only in F=0; relaxation t2q on c and p;
                               partner full Z dephasing only in F=1 (variant 'no_leak_dephase': omitted);
                               leakage |1>_c -> |2> with pL_cz (Kraus on (c, F))
  measure control            : decay; ancilla coin prepared by a (c, F)-controlled ry: P(rec 1) = e_ro | 1 - e_ro | p21
                               for (c, F) = (0,0) | (1,0) | (0,1); measure ancilla -> record; Z-dephase c;
                               non-QND flip (q0, q1) on c only in F=0
  conditional on the control : latency relaxation; decay; body X (+ depolarizing) only in F=0; else idle relaxation
"""
from __future__ import annotations

import math

import numpy as np

import cklib as K

CORNER = dict(pL_cz=1e-3, q0=0.01, q1=0.02)


def cond_kraus(Ks, dim_sys, flag_val):
    """Kraus set on (sys qubits..., F) (F most significant): Ks act when F == flag_val, identity otherwise."""
    P = [np.diag([1.0, 0.0]).astype(complex), np.diag([0.0, 1.0]).astype(complex)]
    out = [np.kron(P[flag_val], K_) for K_ in Ks]
    out.append(np.kron(P[1 - flag_val], np.eye(dim_sys, dtype=complex)))
    return out


def cond_unitary(U, flag_val):
    P = [np.diag([1.0, 0.0]).astype(complex), np.diag([0.0, 1.0]).astype(complex)]
    return np.kron(P[flag_val], U) + np.kron(P[1 - flag_val], np.eye(U.shape[0], dtype=complex))


SXM = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
XM = np.array([[0, 1], [1, 0]], complex)


def build_aer_phys(ops, prm, extra=None, variant="ok"):
    """variant: 'ok' | 'no_leak_dephase' (NC: no partner dephasing in leaked CZ) | 'p21_half' (NC: p21 = 0.5) |
    'no_decay' (NC: T_L = inf)."""
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    x = dict(pL_cz=0.0, q0=0.0, q1=0.0, p21=0.9, T_L=None)
    x.update(extra or {})
    if variant == "p21_half":
        x["p21"] = 0.5
    TL = prm["T1"] / 2.0 if x["T_L"] is None else x["T_L"]
    if variant == "no_decay":
        TL = math.inf
    c = K.CONTROL
    FL, ANC = 6, 5
    qc = QuantumCircuit(QuantumRegister(7, "q"), ClassicalRegister(8, "rec"))
    T1, T2 = prm["T1"], prm["T2"]
    KI = K.kraus_instruction
    rl1 = K.kraus_of(K.relax_fn(prm["t1q"], T1, T2), 2)
    dep1 = K.kraus_of(K.dep1_fn(1.5 * prm["e1"]), 2)
    k1_reg = KI(K.kraus_of(K.compose(K.relax_fn(prm["t1q"], T1, T2), K.dep1_fn(1.5 * prm["e1"])), 2))
    dep1_ctrl = KI(cond_kraus(dep1, 2, 0))          # qargs [c, F]
    rl1_i = KI(rl1)
    rl2 = K.relax_fn(prm["t2q"], T1, T2)
    k2_reg = KI(K.kraus_of(K.compose(K.kron_fn(rl2, rl2), K.dep2_fn(1.25 * prm["e2"])), 4))
    dep2_ctrl = KI(cond_kraus(K.kraus_of(K.dep2_fn(1.25 * prm["e2"]), 4), 4, 0))   # qargs [a, b, F]
    rl2_i = KI(K.kraus_of(rl2, 2))
    deph_full = [np.diag([1, 0]).astype(complex), np.diag([0, 1]).astype(complex)]
    deph_c = KI(deph_full)
    deph_p_leaked = KI(cond_kraus(deph_full, 2, 1))  # qargs [p, F]
    cu = {"sx": cond_unitary(SXM, 0), "x": cond_unitary(XM, 0)}
    nq = None
    if x["q0"] > 0 or x["q1"] > 0:
        nqk = [np.diag([math.sqrt(1 - x["q0"]), math.sqrt(1 - x["q1"])]).astype(complex),
               math.sqrt(x["q0"]) * np.array([[0, 0], [1, 0]], complex),
               math.sqrt(x["q1"]) * np.array([[0, 1], [0, 0]], complex)]
        nq = KI(cond_kraus(nqk, 2, 0))
    leak = None
    if x["pL_cz"] > 0:
        p = x["pL_cz"]
        Kl = np.zeros((4, 4), complex)
        Kl[2, 1] = math.sqrt(p)                      # index = c + 2F: |c=1,F=0> (1) -> |c=0,F=1> (2)
        Ks = np.diag([1.0, math.sqrt(1 - p), 1.0, 1.0]).astype(complex)
        leak = KI([Ks, Kl])
    leak_on = x["pL_cz"] > 0
    pr1 = {(0, 0): prm["e_ro"], (1, 0): 1 - prm["e_ro"], (0, 1): x["p21"], (1, 1): 0.0}
    Ucoin = np.zeros((8, 8), complex)                # qargs [anc, c, F]: index = anc + 2c + 4F
    for (cc, f), p1 in pr1.items():
        th = math.asin(math.sqrt(p1))
        b = 2 * cc + 4 * f
        Ucoin[b:b + 2, b:b + 2] = [[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]]
    cache = {}

    def idle(q, dt):
        if dt > 1e-15:
            key = round(dt * 1e15)
            if key not in cache:
                cache[key] = KI(K.kraus_of(K.relax_fn(dt, T1, T2), 2))
            qc.append(cache[key], [q])

    st = dict(tL=0.0)

    def decay(t):
        dt = t - st["tL"]
        if dt > 0:
            st["tL"] = t
            if leak_on and math.isfinite(TL):
                p = 1.0 - math.exp(-dt / TL)
                if p > 0:
                    Kd = np.zeros((4, 4), complex)
                    Kd[1, 2] = math.sqrt(p)          # |c=0,F=1> -> |c=1,F=0>
                    Ks = np.diag([1.0, 1.0, math.sqrt(1 - p), 1.0]).astype(complex)
                    qc.append(KI([Ks, Kd]), [c, FL])

    def g1(o):
        if o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[1] == c:
            qc.unitary(cu[o[0]], [c, FL])
            qc.append(dep1_ctrl, [c, FL])
            qc.append(rl1_i, [c])
        else:
            (qc.sx if o[0] == "sx" else qc.x)(o[1])
            qc.append(k1_reg, [o[1]])

    clk = [0.0] * 5
    bt = {}
    for o in ops:
        k = o[0]
        if k == "rz":
            g1(o)
        elif k in ("sx", "x"):
            g1(o)
            clk[o[1]] += prm["t1q"]
        elif k == "cz":
            a, b = o[1], o[2]
            t0 = max(clk[a], clk[b])
            idle(a, t0 - clk[a])
            idle(b, t0 - clk[b])
            if c in (a, b):
                p = b if a == c else a
                decay(t0)
                qc.cz(a, b)
                qc.append(dep2_ctrl, [a, b, FL])
                qc.append(rl2_i, [a])
                qc.append(rl2_i, [b])
                if leak_on and variant != "no_leak_dephase":
                    qc.append(deph_p_leaked, [p, FL])
                if leak is not None:
                    qc.append(leak, [c, FL])
            else:
                qc.cz(a, b)
                qc.append(k2_reg, [a, b])
            clk[a] = clk[b] = t0 + prm["t2q"]
        elif k == "measure":
            q, bb = o[1], K.bitpos(o[2])
            assert q == c
            decay(clk[q])
            qc.reset(ANC)
            qc.unitary(Ucoin, [ANC, c, FL])
            qc.measure(ANC, bb)
            qc.append(deph_c, [c])
            if nq is not None:
                qc.append(nq, [c, FL])
            clk[q] += prm["t_meas"]
            bt[bb] = clk[q]
        elif k == "if":
            bb, body = K.bitpos(o[1]), o[2]
            q = {g[1] for g in body}.pop()
            assert q == c
            fresh = abs(bt[bb] - clk[q]) < 1e-15
            t0 = max(clk[q], bt[bb] + prm["t_ff"]) if fresh else clk[q]
            idle(q, t0 - clk[q])
            decay(t0)
            dur = prm["t1q"] * sum(1 for g in body if g[0] != "rz")
            with qc.if_test((qc.clbits[bb], 1)) as other:
                for g in body:
                    g1(g)
            if dur > 0:
                with other:
                    idle(q, dur)
            clk[q] = t0 + dur
        else:
            raise ValueError(o)
    return qc


def aer_counts7(qc, shots, seed):
    from qiskit_aer import AerSimulator
    sim = AerSimulator(method="density_matrix", shot_branching_enable=True, seed_simulator=int(seed),
                       max_parallel_threads=1, max_parallel_experiments=1, max_parallel_shots=1)
    res = sim.run(qc, shots=int(shots)).result()
    T = np.zeros((16, 16), np.int64)
    for s, n in res.get_counts().items():
        r = int(s.replace(" ", ""), 2)
        T[r & 15, r >> 4] += n
    return T, res.results[0].metadata
