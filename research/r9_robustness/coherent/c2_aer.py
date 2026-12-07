"""c2_aer.py -- r9 / coherent: independent (NOT dmsim) re-simulation with qiskit-aer of coherent-error laws.

Construction (own code; the ASAP schedule w8lib.schedule has the SPEC section 6 semantics of dmsim):
  incoherent part as in w8lib.aer_circuit (explicit depolarizing_error / thermal_relaxation_error instructions,
  readout = noiseless ancilla coin + CX so the record is flipped while the state keeps the true outcome; NO NoiseModel);
  coherent part as explicit qiskit gates:  sx -> sx; rx(eps_sx)   x -> x; rx(eps_x)   (also inside if-bodies)
                                           cz -> cz; cp(phi)       (diag(1,1,1,-e^{i phi}))
                                           measure -> ry(-theta) [or rx]; coin; measure; coin; ry(theta) [or rx]
  AerSimulator(method="density_matrix", shot branching), 2 threads.
Comparison per (point, circuit): TVD(Aer counts / N, CohBranchDM law) against the multinomial null of the same N
(400 draws from the CohBranchDM law; ratio to its 99 % quantile), G-test p-value.  Negative control: the same Aer
circuit WITHOUT the coherent gates must be rejected at the larger error points (shows the test has power).
Output: out/c2_aer.json.  Run: OMP_NUM_THREADS=2 python -I -B c2_aer.py [shots=200000]
"""
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import cohlib as C  # noqa: E402

THREADS = 2


def aer_circuit_coh(ops, prm, kw, coherent=True):
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    from qiskit_aer.noise import depolarizing_error, pauli_error, thermal_relaxation_error
    qr = QuantumRegister(6, "q")
    rec = ClassicalRegister(8, "rec")
    qc = QuantumCircuit(qr, rec)
    ev, dur = C.W8L.schedule(ops, prm)
    T1, T2 = prm["T1"], prm["T2"]
    relax_on = T1 is not None and T2 is not None
    dep1 = depolarizing_error(2.0 * prm["e1"], 1) if prm["e1"] > 0 else None
    dep2 = depolarizing_error(4.0 / 3.0 * prm["e2"], 2) if prm["e2"] > 0 else None
    coin = pauli_error([("X", prm["e_ro"]), ("I", 1.0 - prm["e_ro"])]) if prm["e_ro"] > 0 else None
    es, ex, ph, th, ax = kw["eps_sx"], kw["eps_x"], kw["phi_cz"], kw["theta_ro"], kw["ro_axis"]
    if not coherent:
        es = ex = ph = th = 0.0
    cache = {}

    def rl(dt):
        key = round(dt * 1e14)
        if key not in cache:
            cache[key] = thermal_relaxation_error(T1, T2, dt)
        return cache[key]

    def g(c, o):
        if o[0] == "rz":
            c.rz(o[2], o[1])
        elif o[0] == "sx":
            c.sx(o[1])
            if es:
                c.rx(es, o[1])
        else:
            c.x(o[1])
            if ex:
                c.rx(ex, o[1])

    def tilt(c, q, sign):
        if th:
            (c.ry if ax == "y" else c.rx)(sign * th, q)

    for e in ev:
        k = e[0]
        if k == "g1":
            g(qc, e[1])
            if e[1][0] != "rz":
                if dep1 is not None:
                    qc.append(dep1, [e[1][1]])
                if relax_on:
                    qc.append(rl(prm["t1q"]), [e[1][1]])
        elif k == "cz":
            qc.cz(e[1], e[2])
            if ph:
                qc.cp(ph, e[1], e[2])
            if dep2 is not None:
                qc.append(dep2, [e[1], e[2]])
            if relax_on:
                qc.append(rl(prm["t2q"]), [e[1]])
                qc.append(rl(prm["t2q"]), [e[2]])
        elif k in ("idle", "relax"):
            if relax_on:
                qc.append(rl(e[2]), [e[1]])
        elif k == "meas":
            q, b = e[1], e[2]
            tilt(qc, q, -1)
            if coin is not None:
                qc.reset(5)
                qc.append(coin, [5])
                qc.cx(5, q)
                qc.measure(q, rec[b])
                qc.cx(5, q)
            else:
                qc.measure(q, rec[b])
            tilt(qc, q, +1)
        elif k == "if":
            with qc.if_test((rec[e[1]], 1)):
                for gg in e[2]:
                    g(qc, gg)
                    if gg[0] != "rz" and dep1 is not None:
                        qc.append(dep1, [gg[1]])
        else:
            raise ValueError(e)
    return qc


def prm_of(base):
    if base == "none":
        return dict(C.ZERO)
    return dict(C.W8L.SETTINGS[base])


def aer_counts(ops, spec, shots, seed, coherent=True):
    from qiskit_aer import AerSimulator
    qc = aer_circuit_coh(ops, prm_of(spec["base"]), C.coh_params(spec), coherent=coherent)
    sim = AerSimulator(method="density_matrix", shot_branching_enable=True, shot_branching_sampling_enable=True,
                       seed_simulator=seed, max_parallel_threads=THREADS)
    res = sim.run(qc, shots=shots).result()
    T = C.W8L.counts_to_uv(res.get_counts()).ravel()
    return T


def null_tvd(P, N, M=400, seed=1):
    rng = np.random.default_rng(seed)
    p = C.norm(P)
    X = rng.multinomial(N, p, size=M) / N
    return 0.5 * np.abs(X - p[None, :]).sum(1)


def g_test(T, P):
    from scipy.stats import chi2
    n = T.astype(float)
    N = n.sum()
    p = C.norm(P)
    m = p > 1e-15
    e = N * p
    mask = n > 0
    G = 2.0 * float(np.sum(n[mask] * np.log(n[mask] / e[mask])))
    return G, int(m.sum()) - 1, float(chi2.sf(G, int(m.sum()) - 1))


POINTS = [
    dict(base="K-median", kind="OR", eps=0.05),
    dict(base="K-median", kind="CP", phi=-0.3),
    dict(base="K-median", kind="RB", theta=0.4),
    dict(base="K-median", kind="ALL", eps=0.02, phi=0.15, theta=0.2),
    dict(base="none", kind="ALL", eps=-0.04, phi=0.3, theta=-0.3),
]
CIRCS = ["d7", "d3", "KF", "CALA", "KF0", "CALZ"]


def main():
    shots = int(sys.argv[1]) if len(sys.argv) > 1 else 200000
    t0 = time.time()
    circ = C.circuits()
    rows = []
    for sp in POINTS:
        laws = C.get_laws(sp)
        for n in CIRCS:
            P = laws[n]
            seed = C.seed_of(f"aer|{C.spec_tag(sp)}|{n}") % (2 ** 31)
            ta = time.time()
            T = aer_counts(circ[n], sp, shots, seed)
            dt = time.time() - ta
            tv = C.tvd(T, P)
            nul = null_tvd(P, shots)
            q99 = float(np.quantile(nul, 0.99))
            G, df, pv = g_test(T, P)
            row = dict(spec=C.spec_tag(sp), circuit=n if n[0] != "d" else "target(key %s)" % n[1:], shots=shots,
                       tvd=tv, null_q99=q99, ratio_to_null_q99=tv / q99, p_null_ge=float((nul >= tv).mean()),
                       g_test_p=pv, sec=round(dt, 1))
            # negative control: same Aer circuit without the coherent gates, compared with the coherent law
            if n in ("d7", "KF", "CALZ"):
                T0 = aer_counts(circ[n], sp, shots, seed + 1, coherent=False)
                tv0 = C.tvd(T0, P)
                row.update(neg_control_tvd=tv0, neg_control_ratio=tv0 / q99, neg_control_g_p=g_test(T0, P)[2])
            rows.append(row)
            print(row, flush=True)
    pos = [r for r in rows]
    neg = [r for r in rows if "neg_control_tvd" in r]
    pvals = sorted(r["g_test_p"] for r in pos)
    out = dict(points=[C.spec_tag(s) for s in POINTS], rows=rows,
               max_ratio_to_null_q99=max(r["ratio_to_null_q99"] for r in pos),
               min_g_test_p=min(pvals), bonferroni_min_p=min(1.0, min(pvals) * len(pvals)),
               n_comparisons=len(pos),
               neg_controls_rejected=sum(1 for r in neg if r["neg_control_ratio"] > 1.0),
               n_neg_controls=len(neg),
               pass_rule="all coherent comparisons within the 99 % multinomial null band (ratio < 1, up to the "
                         "expected ~1 % of exceedances) and Bonferroni min p > 0.01",
               sec=round(time.time() - t0, 1))
    out["pass"] = bool(out["bonferroni_min_p"] > 0.01 and sum(r["ratio_to_null_q99"] > 1 for r in pos) <= 1)
    C.dumpj(out, os.path.join(C.OUT, "c2_aer.json"))
    print("pass", out["pass"], "max ratio", out["max_ratio_to_null_q99"], "bonf p", out["bonferroni_min_p"],
          "neg rejected", out["neg_controls_rejected"], "/", out["n_neg_controls"], "sec", out["sec"])


if __name__ == "__main__":
    main()
