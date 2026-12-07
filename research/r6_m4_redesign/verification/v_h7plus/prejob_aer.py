"""prejob_aer -- own qiskit-aer construction of the campaign v4.1 calibration PRE-JOB circuits (KF0, CALZ, CALT,
CALZXT), with the kf_gap/physics mechanisms that define the pre-job thresholds (corner C*: control leakage per CZ
pL_cz [base leakage model: p21 = 0.9, T_L = T1/2, leaked CZ fully dephases the partner], non-QND post-measurement flips
q0 / q1).  NOT dmsim / PhysBranchDM: own event list + explicit Aer channel instructions.  The exact reference laws come
from kf_gap/physics/physlib.py (PhysBranchDM, read-only import) and are only compared with.

Semantics (read from the physlib.py / dmsim.py documentation and code; SPEC section 6 base model):
  * base model = h7lib.schedule semantics (1Q depolarising p = 1.5 e1 + T1/T2 after sx/x, 2Q depolarising
    p = 1.25 e2 + T1/T2 after cz, idle relaxation at synchronisation points, measured qubit busy t_meas without
    relaxation, record = truth xor assignment coin, conditional on a just-measured bit waits t_ff, rz virtual).
  * leakage (only if pL_cz > 0): a flag qubit L encodes |2> of the control as |L=1, c=0> (control slot = placeholder
    |0>).  Every operation on the control that would move the placeholder (sx, x, 1Q depolarising, 2Q depolarising of
    a cz on the control, non-QND flip) acts only in the L = 0 block; relaxation, rz and cz leave |0><0| invariant and are
    applied unconditionally.  After a cz on the control: partner fully Z-dephased in the L = 1 block, then the leak
    channel K = sqrt(pL)|L1 c0><L0 c1|.  |2> -> |1| decay K = sqrt(p)|L0 c1><L1 c0|, p = 1 - exp(-dt / T_L), evaluated
    at the control's cz / measurement / conditional events (dt = time since the last evaluation), after the control's
    idle relaxation.  Measurement: the readout coin is X with prob e_ro in the L = 0 block and X with prob p21 in the
    L = 1 block (record 1 with prob p21, state unchanged).
  * non-QND (q0, q1): Kraus {diag(sqrt(1-q0), sqrt(1-q1)), sqrt(q0)|1><0|, sqrt(q1)|0><1|} on the control after the
    record is assigned and before the conditional X (L = 0 block only).
Qubits of the Aer circuit: the local qubits the circuit touches (compact), then L (if leakage), then the readout ancilla.
"""
from __future__ import annotations

import math

import numpy as np

import hplib as HL

H = HL.H
CONTROL = 1          # local index of $3 (T5 order $2,$3,$4,$16,$23)
I2 = np.eye(2, dtype=complex)
X2 = np.array([[0, 1], [1, 0]], dtype=complex)
Y2 = np.array([[0, -1j], [1j, 0]], dtype=complex)
Z2 = np.diag([1.0, -1.0]).astype(complex)
PAU = {"I": I2, "X": X2, "Y": Y2, "Z": Z2}


def schedule_phys(ops, prm, extra):
    """Event list (h7lib op format) with the physics extras.  extra: dict(pL_cz, q0, q1, p21, T_L)."""
    pL = float(extra.get("pL_cz", 0.0))
    q0, q1 = float(extra.get("q0", 0.0)), float(extra.get("q1", 0.0))
    p21 = float(extra.get("p21", 0.9))
    TL = extra.get("T_L")
    TL = prm["T1"] / 2.0 if TL is None else TL
    leak = pL > 0
    assert float(extra.get("pL_meas", 0.0)) == 0.0 and float(extra.get("kappa", 0.0)) == 0.0
    c = CONTROL
    p1, p2 = 1.5 * prm["e1"], 1.25 * prm["e2"]
    t = [0.0] * 5
    bt = {}
    ev = []
    tL = [0.0]
    eps = 1e-15

    def decay(t0):
        if not leak:
            return
        dt = t0 - tL[0]
        if dt > 0:
            tL[0] = t0
            if math.isfinite(TL):
                p = 1.0 - math.exp(-dt / TL)
                if p > 0:
                    ev.append(("decay", p))

    def gate1(dst, op, q):
        if op[0] == "rz":
            dst.append(("g", q, "rz", op[2]))
            return 0.0
        cond = leak and q == c
        dst.append(("gc" if cond else "g", q, op[0], 0.0))
        if p1 > 0:
            dst.append(("dep1c" if cond else "dep1", q, p1))
        dst.append(("relax", q, prm["t1q"]))
        return prm["t1q"]

    for op in ops:
        k = op[0]
        if k in ("rz", "sx", "x"):
            t[op[1]] += gate1(ev, op, op[1])
        elif k == "cz":
            a, b = op[1], op[2]
            t0 = max(t[a], t[b])
            for q in (a, b):
                if t0 - t[q] > eps:
                    ev.append(("relax", q, t0 - t[q]))
                t[q] = t0
            on_c = c in (a, b)
            if leak and on_c:
                decay(t0)
            ev.append(("cz", a, b))
            if p2 > 0:
                ev.append(("dep2c" if (leak and on_c) else "dep2", a, b, p2))
            ev.append(("relax", a, prm["t2q"]))
            ev.append(("relax", b, prm["t2q"]))
            if leak and on_c:
                if extra.get("leak_cz", "dephase") == "dephase":
                    ev.append(("dephase_leaked", b if a == c else a))
                else:
                    assert extra["leak_cz"] == "none"      # negative-control option only
                ev.append(("leak", pL))
            t[a] = t[b] = t0 + prm["t2q"]
        elif k == "measure":
            q, bit = op[1], op[2]
            assert q == c, "only the control is measured"
            decay(t[q])
            ev.append(("meas", q, bit, prm["e_ro"], p21 if leak else None))
            if q0 > 0 or q1 > 0:
                ev.append(("nonqnd", q, q0, q1))
            t[q] += prm["t_meas"]
            bt[bit] = t[q]
        elif k == "if":
            bit, body = op[1], op[2]
            qs = {o[1] for o in body}
            assert len(qs) == 1 and all(o[0] in ("rz", "sx", "x") for o in body)
            q = qs.pop()
            assert q == c
            fresh = abs(bt[bit] - t[q]) < eps
            t0 = max(t[q], bt[bit] + prm["t_ff"]) if fresh else t[q]
            if t0 - t[q] > eps:
                ev.append(("relax", q, t0 - t[q]))
            decay(t0)
            tru, dur = [], 0.0
            for o in body:
                dur += gate1(tru, o, q)
            fal = [("relax", q, dur)] if dur > 0 else []
            ev.append(("if", bit, tru, fal))
            t[q] = t0 + dur
        else:
            raise ValueError(op)
    return ev, max(t), leak


def _block(A, B):
    n = A.shape[0]
    M = np.zeros((2 * n, 2 * n), dtype=complex)
    M[:n, :n] = A
    M[n:, n:] = B
    return M


def aer_circuit_phys(ops, prm, extra, nbits=8):
    """Own Aer circuit (density_matrix method) of the pre-job circuit with the physics extras."""
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    from qiskit_aer.noise import kraus_error, pauli_error
    ev, dur, leak = schedule_phys(ops, prm, extra)
    used = sorted({e[1] for e in _flat(ev) if e[0] in ("g", "gc", "dep1", "dep1c", "relax", "meas", "nonqnd")} |
                  {q for e in _flat(ev) if e[0] in ("cz", "dep2", "dep2c") for q in (e[1], e[2])} | {CONTROL})
    qmap = {q: i for i, q in enumerate(used)}
    nq = len(used) + (1 if leak else 0) + 1
    qr = QuantumRegister(nq, "q")
    cr = ClassicalRegister(nbits, "rec")
    qc = QuantumCircuit(qr, cr)
    Lq = len(used) if leak else None
    anc = nq - 1
    cache = {}
    T1, T2 = prm["T1"], prm["T2"]

    def inst(key, make):
        if key not in cache:
            cache[key] = make()
        return cache[key]

    def Q(q):
        return qr[qmap[q]]

    def emit(e):
        k = e[0]
        if k == "g":
            q = e[1]
            if e[2] == "rz":
                qc.rz(e[3], Q(q))
            elif e[2] == "sx":
                qc.sx(Q(q))
            else:
                qc.x(Q(q))
        elif k == "gc":           # gate on the control, L = 0 block only; qubits [c, L] -> index c + 2 L
            G = H.u1(e[2], e[3])
            qc.unitary(_block(G, I2), [Q(e[1]), qr[Lq]], label=f"{e[2]}_L0")
        elif k == "dep1":
            qc.append(inst(("d1", e[2]), lambda: pauli_error(
                [("I", 1 - e[2]), ("X", e[2] / 3), ("Y", e[2] / 3), ("Z", e[2] / 3)]).to_instruction()), [Q(e[1])])
        elif k == "dep1c":
            p = e[2]
            qc.append(inst(("d1c", p), lambda: kraus_error(
                [_block(math.sqrt(1 - p) * I2, 0 * I2)] + [_block(math.sqrt(p / 3) * PAU[s], 0 * I2) for s in "XYZ"]
                + [_block(0 * I2, I2)]).to_instruction()), [Q(e[1]), qr[Lq]])
        elif k == "relax":
            dt = e[2]
            qc.append(inst(("r", round(dt * 1e15)), lambda: kraus_error(H.relax_kraus(dt, T1, T2)).to_instruction()),
                      [Q(e[1])])
        elif k == "cz":
            qc.cz(Q(e[1]), Q(e[2]))
        elif k == "dep2":
            p = e[3]
            qc.append(inst(("d2", p), lambda: pauli_error(
                [("II", 1 - p)] + [(a + b, p / 15) for a in "IXYZ" for b in "IXYZ" if a + b != "II"]).to_instruction()),
                [Q(e[1]), Q(e[2])])
        elif k == "dep2c":        # qubits [a, b, L] -> index a + 2 b + 4 L
            p = e[3]

            def mk():
                Ks = []
                Z4 = np.zeros((4, 4), dtype=complex)
                for s1 in "IXYZ":
                    for s2 in "IXYZ":
                        w = (1 - p) if s1 + s2 == "II" else p / 15
                        Ks.append(_block(math.sqrt(w) * np.kron(PAU[s2], PAU[s1]), Z4))
                Ks.append(_block(Z4, np.eye(4, dtype=complex)))
                return kraus_error(Ks).to_instruction()
            qc.append(inst(("d2c", p), mk), [Q(e[1]), Q(e[2]), qr[Lq]])
        elif k == "dephase_leaked":   # partner fully Z-dephased in the L = 1 block; qubits [p, L]
            qc.append(inst(("dl",), lambda: kraus_error(
                [_block(I2, 0 * I2), _block(0 * I2, math.sqrt(0.5) * I2), _block(0 * I2, math.sqrt(0.5) * Z2)]
            ).to_instruction()), [Q(e[1]), qr[Lq]])
        elif k == "leak":             # qubits [c, L]: index 1 = |L0 c1>, 2 = |L1 c0>
            p = e[1]

            def mk():
                Kl = np.zeros((4, 4), dtype=complex)
                Kl[2, 1] = math.sqrt(p)
                Ks = np.diag([1.0, math.sqrt(1 - p), 1.0, 1.0]).astype(complex)
                return kraus_error([Ks, Kl]).to_instruction()
            qc.append(inst(("lk", p), mk), [Q(CONTROL), qr[Lq]])
        elif k == "decay":
            p = e[1]

            def mk():
                Kd = np.zeros((4, 4), dtype=complex)
                Kd[1, 2] = math.sqrt(p)
                Ks = np.diag([1.0, 1.0, math.sqrt(1 - p), 1.0]).astype(complex)
                return kraus_error([Ks, Kd]).to_instruction()
            qc.append(mk(), [Q(CONTROL), qr[Lq]])
        elif k == "meas":
            q, bit, er, p21 = e[1], e[2], e[3], e[4]
            qc.reset(qr[anc])
            if p21 is None:
                if er > 0:
                    qc.append(inst(("coin", er), lambda: pauli_error([("X", er), ("I", 1 - er)]).to_instruction()),
                              [qr[anc]])
            else:                     # qubits [anc, L]
                qc.append(inst(("coinL", er, p21), lambda: kraus_error(
                    [_block(math.sqrt(1 - er) * I2, math.sqrt(1 - p21) * I2),
                     _block(math.sqrt(er) * X2, math.sqrt(p21) * X2)]).to_instruction()), [qr[anc], qr[Lq]])
            qc.cx(qr[anc], Q(q))
            qc.measure(Q(q), cr[bit])
            qc.cx(qr[anc], Q(q))
        elif k == "nonqnd":
            q, a0, a1 = e[1], e[2], e[3]
            Ks = [np.diag([math.sqrt(1 - a0), math.sqrt(1 - a1)]).astype(complex),
                  math.sqrt(a0) * np.array([[0, 0], [1, 0]], dtype=complex),
                  math.sqrt(a1) * np.array([[0, 1], [0, 0]], dtype=complex)]
            if leak:
                qc.append(inst(("nqL", a0, a1), lambda: kraus_error(
                    [_block(K, 0 * I2) for K in Ks] + [_block(0 * I2, I2)]).to_instruction()), [Q(q), qr[Lq]])
            else:
                qc.append(inst(("nq", a0, a1), lambda: kraus_error(Ks).to_instruction()), [Q(q)])
        elif k == "if":
            bit, tru, fal = e[1], e[2], e[3]
            if fal:
                with qc.if_test((cr[bit], 1)) as else_:
                    for ee in tru:
                        emit(ee)
                with else_:
                    for ee in fal:
                        emit(ee)
            else:
                with qc.if_test((cr[bit], 1)):
                    for ee in tru:
                        emit(ee)
        else:
            raise ValueError(e)

    for e in ev:
        emit(e)
    return qc, dict(duration_us=dur * 1e6, n_qubits=nq, leak=leak, used_locals=used,
                    n_events=len(ev))


def _flat(ev):
    for e in ev:
        if e[0] == "if":
            yield e
            for ee in e[2] + e[3]:
                yield ee
        else:
            yield e
