"""Self-tests of the track-R1 helper code (run first). Each check prints PASS/FAIL.

* apply_1q / apply_cz vs explicit Kronecker products
* thermal relaxation superoperator: P(1) = exp(-t/T1) from |1>, |rho01| = exp(-t/T2)/2 from |+>
* depolarizing superoperators are trace preserving, with the intended Pauli probabilities
* BranchDM single-qubit relaxation through the scheduler (idle gap) matches the formula
* a deliberately WRONG oracle (one stage's CZ removed) is detected by the stage check
  (negative control for the Goal-2 verifier) and by the end-to-end TVD (Goal 3)
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import r1lib as L  # noqa: E402
import dmsim  # noqa: E402

ok_all = True


def check(name, cond, info=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info else ""))


rng = np.random.default_rng(0)
# 1) apply_1q vs kron (little-endian)
M = np.linalg.qr(rng.normal(size=(2, 2)) + 1j * rng.normal(size=(2, 2)))[0]
for q in range(5):
    ops = [np.eye(2)] * 5
    ops[q] = M
    K = ops[4]
    for j in (3, 2, 1, 0):
        K = np.kron(K, ops[j])
    check(f"apply_1q qubit {q}", np.allclose(L.apply_1q(np.eye(32, dtype=complex), M, q), K))
U = L.apply_cz(np.eye(32, dtype=complex), 1, 3)
idx = np.arange(32)
check("apply_cz diag", np.allclose(np.diag(U), np.where(((idx >> 1) & 1) & ((idx >> 3) & 1), -1, 1)))

# 2) relaxation channel
T1, T2, t = 150e-6, 100e-6, 37e-6
S = dmsim.relax_sop(t, T1, T2).reshape(4, 4)
r1 = np.array([[0, 0], [0, 1]], dtype=complex).reshape(4)
out = (S @ r1).reshape(2, 2)
check("relax P1", abs(out[1, 1].real - math.exp(-t / T1)) < 1e-12, f"{out[1,1].real:.6f} vs {math.exp(-t/T1):.6f}")
rp = 0.5 * np.ones((2, 2), dtype=complex).reshape(4)
out = (S @ rp).reshape(2, 2)
check("relax coherence", abs(abs(out[0, 1]) - 0.5 * math.exp(-t / T2)) < 1e-12)
check("relax trace preserving", np.allclose(np.trace((S @ rp).reshape(2, 2)), 1))

# 3) depolarizing
for p in (1e-3, 0.3):
    D1 = dmsim.dep1_sop(p).reshape(4, 4)
    rho = np.array([[1, 0], [0, 0]], dtype=complex)
    o = (D1 @ rho.reshape(4)).reshape(2, 2)
    check(f"dep1 p={p} population", abs(o[1, 1].real - 2 * p / 3) < 1e-12)
    D2 = dmsim.dep2_sop(p).reshape(16, 16)
    # trace preservation on random 2q density matrix in the [ra rb ca cb] layout
    A = rng.normal(size=(4, 4)) + 1j * rng.normal(size=(4, 4))
    R = A @ A.conj().T
    R /= np.trace(R)
    v = R.reshape(2, 2, 2, 2).reshape(16)  # (ra, rb, ca, cb)
    o = (D2 @ v).reshape(4, 4)
    check(f"dep2 p={p} trace", abs(np.trace(o) - 1) < 1e-12)
    o00 = (D2 @ np.eye(4)[0].reshape(4, 1) @ np.eye(4)[0].reshape(1, 4).conj()).reshape(-1) if False else None
    e00 = np.zeros((4, 4), dtype=complex)
    e00[0, 0] = 1
    o = (D2 @ e00.reshape(16)).reshape(4, 4)
    check(f"dep2 p={p} leaves |00> w.p. 1-12p/15", abs(o[0, 0].real - (1 - 12 * p / 15)) < 1e-12)

# 4) BranchDM idle relaxation via the scheduler: X on q0 then CZ(q1,q2) chain on others,
#    then measure q0 later -> P(1) = exp(-idle/T1) (no gate noise)
nz = dmsim.Noise(T1=T1, T2=T2, t1q=0.0, t2q=1e-6)
sim = dmsim.BranchDM(nz)
sim.gate1(("x", 0))
for _ in range(20):
    sim.cz(1, 2)
sim.cz(0, 1)  # forces q0 to idle until t = 20 us
sim.measure(0, 0)
P = sim.probs256()
check("scheduler idle relaxation", abs(P[1] - math.exp(-20e-6 / T1) * math.exp(-1e-6 / T1)) < 1e-12,
      f"{P[1]:.8f} vs {math.exp(-21e-6/T1):.8f}")

# 5) negative controls: remove one CZ from stage cb[1]
ops, stages = L.parse_qasm(L.ORIG_QASM)
bounds = [s["op_start"] for s in stages] + [len(ops)]
k = next(i for i in range(bounds[5], bounds[6]) if ops[i][0] == "cz")
bad = ops[:k] + ops[k + 1:]
H1 = L.apply_1q(np.eye(32, dtype=complex), L.HM, L.CTRL)
seg = bad[bounds[5]:bounds[6] - 1]
meas = [o[0] for o in seg].index("measure")
C = H1 @ L.unitary_of([o for o in seg[:meas] if o[0] != "if"]) @ H1
check("negative control: corrupted stage is not a generalized permutation",
      not np.allclose(np.abs(C).max(axis=0), 1, atol=1e-6), f"min col max |C| = {np.abs(C).max(axis=0).min():.3f}")
Pbad = dmsim.record_to_uv(dmsim.run_statevector_branches(bad))
tv = L.tvd(Pbad, L.ideal_dist(7))
check("negative control: corrupted circuit TVD vs ideal >> 1e-12", tv > 1e-3, f"TVD={tv:.4f}")
# wrong key d=8 (roadmap Q=(5,6)) would be distinguishable
check("ideal(d=7) vs ideal(d=8) distinguishable", L.tvd(L.ideal_dist(7), L.ideal_dist(8)) > 0.5,
      f"TVD={L.tvd(L.ideal_dist(7), L.ideal_dist(8)):.4f}")
print("ALL PASS" if ok_all else "SOME CHECKS FAILED")
