"""ck_v0.py -- checker self-validation of the own simulator (writes out/ck_v0.json).

1. noiseless laws of d1..d10 = ideal Fejer law P(u,v|d) (and as a SET with keys 1..10 -- each compiled circuit is for
   the key it was compiled for, since compiled per key).
2. uniform parameters: own Sim = R1 dmsim.BranchDM (reference implementation, read-only) for all 19 circuits at
   K-median, x1.5, x2 and an asymmetric-free K-mcm5-like point.
3. eta* at K-median / x1.5 / x2 (compare to producer table E: 0.1639 / 0.0716 / 0.0331 min over keys).
4. heterogeneous cross-check against the PRODUCER's simulator (comparison only): 3 random heterogeneous devices,
   all 19 circuits, max |difference| of laws.
5. asymmetric-readout direction check on CALZ/CALT with an independent per-shot Markov-chain enumeration.
"""
import itertools
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import ck_lib as K  # noqa: E402

out = {}
C = K.circuits()
names = K.CAMP_CIRCS + K.PRE_CIRCS

# 1. noiseless
dev0 = K.Dev([1e9] * 5, [1e9] * 5, [0] * 5, [0] * 5, [0] * 5, {e: 0.0 for e in K.EDGES})
tv = {}
for d in K.KEYS:
    P = K.law(C[f"d{d}"], dev0)
    tv[d] = {j: 0.5 * float(np.abs(P - K.IDEAL[j]).sum()) for j in K.KEYS}
out["noiseless_tvd_own_key_max"] = max(tv[d][d] for d in K.KEYS)
out["noiseless_tvd_other_key_min"] = min(tv[d][j] for d in K.KEYS for j in K.KEYS if j != d)

# 2. vs dmsim
sys.path.insert(0, os.path.join(K.RESEARCH, "r1_qasm_audit"))
import dmsim  # noqa: E402

KMd = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6)
mx = 0.0
for f in (1.0, 1.5, 2.0):
    nz = dmsim.Noise(e1=KMd["e1"] * f, e2=KMd["e2"] * f, e_ro=min(0.5, KMd["e_ro"] * f), T1=KMd["T1"] / f,
                     T2=KMd["T2"] / f, t1q=32e-9, t2q=68e-9, t_meas=0.6e-6, t_ff=0.6e-6)
    dev = K.uniform_setting({1.0: "K-median", 1.5: "K-median-x1.5", 2.0: "K-median-x2"}[f])
    for nm in names:
        pr = dmsim.BranchDM(nz).run_ops(C[nm]).probs256()
        ref = K.cell_law(pr)
        mine = K.law(C[nm], dev)
        mx = max(mx, float(np.abs(ref - mine).max()))
out["uniform_vs_dmsim_max_abs"] = mx

# 3. eta*
eta = {}
for s in ("K-median", "K-median-x1.5", "K-median-x2"):
    dev = K.uniform_setting(s)
    e = [K.eta_star(K.law(C[f"d{d}"], dev), d) for d in K.KEYS]
    eta[s] = dict(min=min(e), max=max(e))
out["eta_star_uniform"] = eta

# 4. heterogeneous: compare with the producer's simulator (comparison only, not used for any result)
try:
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hetero"))
    import hlib as PH  # noqa: E402
    rng = np.random.default_rng(K.seed_of("v0|hetero"))
    diffs = []
    for i in range(3):
        devm, _, info = K.draw_device("H12", rng)
        nz = PH.HNoise(T1=devm.T1, T2=devm.T2, e1=devm.e1, e01=devm.e01, e10=devm.e10, e2=dict(devm.e2))
        PC = PH.circuits()
        for nm in names:
            pp = PH.HBranchDM(nz).run_ops(PC[nm]).probs256()
            ref = K.cell_law(pp)
            mine = K.law(C[nm], devm)
            diffs.append(float(np.abs(ref - mine).max()))
    out["hetero_vs_producer_sim_max_abs"] = max(diffs)
    out["hetero_vs_producer_sim_n"] = len(diffs)
except Exception as ex:  # noqa: BLE001
    out["hetero_vs_producer_sim_error"] = repr(ex)

# 5. Markov-chain check of asymmetric readout + feed-forward on control-only circuits (no CZ):
#    control state probability vector over {0, 1}; x = depolarized flip; relaxation over t_ff and gate time;
#    record flip P(1|0) = e01, P(0|1) = e10.  Enumerate all 2^8 records exactly.


def markov_law(ops, T1, e1, e01, e10, t1q, tm, tff):
    # populations only (circuits contain only x on the control and measurements; no coherences arise)
    p = 1.5 * e1
    flip = 2 * p / 3   # X and Y flip the population, Z does not

    def relaxp(v, t):
        g = 1 - math.exp(-t / T1)
        return np.array([v[0] + g * v[1], (1 - g) * v[1]])

    def xgate(v):
        w = v[::-1].copy()
        w = (1 - flip) * w + flip * w[::-1]
        return relaxp(w, t1q)
    states = {0: (np.array([1.0, 0.0]), 1.0)}   # record -> (state given record, prob) ; we track joint unnormalised
    joint = {0: np.array([1.0, 0.0])}
    t_fresh = {}
    for o in ops:
        if o[1] != K.CTRL and o[0] != "if":
            continue   # gates on other qubits do not touch the control population
        if o[0] in ("x", "sx"):
            joint = {r: xgate(v) for r, v in joint.items()}
        elif o[0] == "measure":
            b = o[2][1] + (4 if o[2][0] == "cb" else 0)
            nj = {}
            for r, v in joint.items():
                v0 = np.array([v[0], 0.0])
                v1 = np.array([0.0, v[1]])
                nj[r] = (1 - e01) * v0 + e10 * v1
                nj[r | (1 << b)] = e01 * v0 + (1 - e10) * v1
            joint = nj
        elif o[0] == "if":
            b = o[1][1] + (4 if o[1][0] == "cb" else 0)
            nj = {}
            for r, v in joint.items():
                v = relaxp(v, tff)       # fresh bit: wait t_ff (all CAL circuits condition on the fresh bit)
                if (r >> b) & 1:
                    for g in o[2]:
                        if g[0] == "x":
                            v = xgate(v)
                else:
                    v = relaxp(v, t1q * sum(1 for g in o[2] if g[0] != "rz"))
                nj[r] = v
            joint = nj
    P = np.zeros(256)
    for r, v in joint.items():
        P[r] = v.sum()
    return K.cell_law(P)


mx5 = 0.0
for nm in ("CALZ", "CALT", "CALA", "CALD", "CALZXT"):
    for (e01, e10, T1) in ((0.01, 0.05, 100e-6), (0.08, 0.02, 30e-6), (0.03, 0.03, 265e-6)):
        dev = K.Dev([265e-6, T1, 265e-6, 265e-6, 265e-6], [136e-6, min(2 * T1, 136e-6)] + [136e-6] * 3,
                    [2.5e-4, 1e-3, 2.5e-4, 2.5e-4, 2.5e-4], [0.01, e01, 0.01, 0.01, 0.01],
                    [0.01, e10, 0.01, 0.01, 0.01], {e: 2e-3 for e in K.EDGES})
        mine = K.law(C[nm], dev)
        mk = markov_law(C[nm], T1, 1e-3, e01, e10, dev.t1q, dev.tm, dev.tff)
        mx5 = max(mx5, float(np.abs(mine - mk).max()))
out["markov_readout_check_max_abs"] = mx5
K.dumpj(out, os.path.join(HERE, "out", "ck_v0.json"))
print(out)
