"""v3aer.py -- V-eval3 own Aer construction (H7).  NOT dmsim and not the producers' Aer builder.

Circuit: 5 data qubits (local 0..4) + 1 readout ancilla (index 5).  Noise is inserted as explicit Aer error
instructions following the SPEC section 6 semantics (own scheduler, same timing rules as v3lib.NoisyDM):
  sx/x  -> gate, Pauli depolarising p1 = 1.5 e1, thermal relaxation t1q
  rz    -> virtual, no error, no time
  cz    -> idle relaxation of both qubits to the common start, cz, 2q Pauli depolarising p2 = 1.25 e2, relaxation t2q
  MCM   -> ancilla readout: ideal cx(control, anc); X error on anc with prob e_ro; measure anc -> record bit; reset anc
           (record flipped with prob e_ro, control left in the true outcome; the conditional reset acts on the record)
  if    -> idle relaxation of the control to max(t, t_bit + t_ff) for a fresh bit; noisy body on the record-1 branch,
           relaxation of the same duration on the record-0 branch.
Simulator: AerSimulator(method='density_matrix', shot_branching_enable=True).
"""
import math

import numpy as np

import v3lib as L


def build(ops, prm):
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    from qiskit_aer.noise import pauli_error, thermal_relaxation_error
    q = QuantumRegister(6, "q")
    ca = ClassicalRegister(4, "ca")
    cb = ClassicalRegister(4, "cb")
    qc = QuantumCircuit(q, ca, cb)
    creg = {"ca": ca, "cb": cb}
    p1 = 1.5 * prm["e1"]
    p2 = 1.25 * prm["e2"]
    D1 = pauli_error([("X", p1 / 3), ("Y", p1 / 3), ("Z", p1 / 3), ("I", 1 - p1)]).to_instruction()
    paulis2 = [(a + b, p2 / 15) for a in "IXYZ" for b in "IXYZ" if a + b != "II"] + [("II", 1 - p2)]
    D2 = pauli_error(paulis2).to_instruction()
    RO = pauli_error([("X", prm["e_ro"]), ("I", 1 - prm["e_ro"])]).to_instruction()
    cache = {}

    def relax(dt):
        k = round(dt * 1e13)
        if k not in cache:
            cache[k] = thermal_relaxation_error(prm["T1"], prm["T2"], dt).to_instruction()
        return cache[k]

    t = [0.0] * 5
    bit_t = {}

    def g1(c, o):
        if o[0] == "rz":
            c.rz(o[2], o[1])
        elif o[0] == "sx":
            c.sx(o[1])
        else:
            c.x(o[1])

    for o in ops:
        k = o[0]
        if k == "rz":
            qc.rz(o[2], o[1])
        elif k in ("sx", "x"):
            g1(qc, o)
            qc.append(D1, [o[1]])
            qc.append(relax(prm["t1q"]), [o[1]])
            t[o[1]] += prm["t1q"]
        elif k == "cz":
            a, b = o[1], o[2]
            t0 = max(t[a], t[b])
            for x in (a, b):
                if t0 - t[x] > 1e-15:
                    qc.append(relax(t0 - t[x]), [x])
            qc.cz(a, b)
            qc.append(D2, [a, b])
            qc.append(relax(prm["t2q"]), [a])
            qc.append(relax(prm["t2q"]), [b])
            t[a] = t[b] = t0 + prm["t2q"]
        elif k == "measure":
            qq, (reg, i) = o[1], o[2]
            qc.cx(qq, 5)
            qc.append(RO, [5])
            qc.measure(5, creg[reg][i])
            qc.reset(5)
            t[qq] += prm["t_meas"]
            bit_t[L.bitpos((reg, i))] = t[qq]
        elif k == "if":
            (reg, i), body = o[1], o[2]
            qq = body[0][1]
            bp = L.bitpos((reg, i))
            fresh = abs(bit_t[bp] - t[qq]) < 1e-15
            t0 = max(t[qq], bit_t[bp] + prm["t_ff"]) if fresh else t[qq]
            if t0 - t[qq] > 1e-15:
                qc.append(relax(t0 - t[qq]), [qq])
            t[qq] = t0
            dur = sum(prm["t1q"] for oo in body if oo[0] != "rz")
            with qc.if_test((creg[reg][i], 1)) as else_:
                for oo in body:
                    g1(qc, oo)
                    if oo[0] != "rz":
                        qc.append(D1, [qq])
                        qc.append(relax(prm["t1q"]), [qq])
            if dur > 0:
                with else_:
                    qc.append(relax(dur), [qq])
            t[qq] += dur
        else:
            raise ValueError(o)
    return qc


def run_counts(qc, shots, seed):
    from qiskit_aer import AerSimulator
    sim = AerSimulator(method="density_matrix", shot_branching_enable=True, seed_simulator=seed,
                       max_parallel_threads=1)
    res = sim.run(qc, shots=shots).result()
    cnt = res.get_counts()
    C = np.zeros((16, 16), np.int64)
    for key, n in cnt.items():
        parts = key.split()
        # registers printed last-declared first: "cb ca"
        cbs, cas = parts[0], parts[1]
        C[int(cas, 2), int(cbs, 2)] += n
    return C
