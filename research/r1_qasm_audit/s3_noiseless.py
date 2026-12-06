"""Goal 3: noiseless simulation of the FULL dynamic circuit (8 MCMs, conditional resets,
feed-forward corrections) and comparison with the ideal Shor-ECDLP distribution.

Methods (independent of each other):
  A. own exact 256-branch statevector enumeration (dmsim.run_statevector_branches)
  B. own exact branch density-matrix simulator with all noise switched off
  C. qiskit-aer AerSimulator on the patched (`== true`) and 5-qubit-remapped QASM
     (shot sampling; compared with A by chi-square and by the null distribution of TVD)
"""
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import r1lib as L  # noqa: E402
import dmsim  # noqa: E402

AER_SHOTS = int(os.environ.get("R1_AER_SHOTS", 1_000_000))
rng = np.random.default_rng(20261206)
res = {}

ops, stages = L.parse_qasm(L.ORIG_QASM)

# --- A: exact branch enumeration
t0 = time.time()
P256 = dmsim.run_statevector_branches(ops)
res["A_seconds"] = round(time.time() - t0, 2)
res["A_total_prob"] = float(P256.sum())
np.save(os.path.join(L.HERE, "data_noiseless_P256.npy"), P256)

# --- B: branch DM with zero noise
t0 = time.time()
sim = dmsim.BranchDM(dmsim.Noise()).run_ops(ops)
P256_B = sim.probs256()
res["B_seconds"] = round(time.time() - t0, 2)
res["A_vs_B_max_abs_diff"] = float(np.max(np.abs(P256 - P256_B)))

# --- ordering determination against the ideal formula
tab = {}
for lsb in (True, False):
    P = dmsim.record_to_uv(P256, lsb_first=lsb)
    for neg in (False, True):
        Pn = P if not neg else P[(-np.arange(16)) % 16][:, (-np.arange(16)) % 16]
        for d in range(1, 11):
            tab[(lsb, neg, d)] = L.tvd(Pn, L.ideal_dist(d))
best = min(tab, key=tab.get)
res["ordering_table"] = {f"lsb_first={k[0]},negated={k[1]},d={k[2]}": v for k, v in sorted(tab.items(), key=lambda kv: kv[1])[:12]}
res["best_ordering"] = dict(lsb_first=best[0], negated=best[1], d=best[2], tvd=tab[best])
Puv = dmsim.record_to_uv(P256, lsb_first=True)
res["TVD_exact_vs_ideal_d7_lsbfirst"] = tab[(True, False, 7)]
res["TVD_exact_vs_ideal_d7_lsbfirst_negated"] = tab[(True, True, 7)]
res["TVD_exact_vs_ideal_d7_msbfirst"] = tab[(False, False, 7)]
res["max_abs_diff_exact_vs_ideal_d7"] = float(np.max(np.abs(Puv - L.ideal_dist(7))))
res["TVD_vs_ideal_other_d_min"] = min(tab[(True, False, d)] for d in range(1, 11) if d != 7)
res["ideal_dist_symmetric_under_negation"] = float(L.tvd(L.ideal_dist(7), L.ideal_dist(7)[(-np.arange(16)) % 16][:, (-np.arange(16)) % 16]))
res["package_claimed_TVD"] = 2.43e-15

# --- C: qiskit-aer
try:
    import qiskit_aer
    from qiskit import qasm3
    from qiskit_aer import AerSimulator
    qc5 = qasm3.loads(open(L.PATCHED_5Q_QASM, encoding="utf-8").read())
    sim_aer = AerSimulator(method="statevector", seed_simulator=12345)
    t0 = time.time()
    job = sim_aer.run(qc5, shots=AER_SHOTS, shot_branching_enable=True)
    counts = job.result().get_counts()
    res["C_aer_seconds"] = round(time.time() - t0, 1)
    res["C_aer_version"] = qiskit_aer.__version__
    res["C_aer_shots"] = AER_SHOTS
    # qiskit bitstring: clbits listed MSB..LSB = cb[3] cb[2] cb[1] cb[0] ca[3] .. ca[0] (registers ca then cb)
    Pc = np.zeros(256)
    for k, v in counts.items():
        s = k.replace(" ", "")
        # with two registers qiskit prints "cb ca"
        rec = int(s, 2)
        Pc[rec] += v
    clbit_order = [f"{r.name}" for r in qc5.cregs]
    res["C_aer_cregs"] = clbit_order
    Pc_emp = Pc / Pc.sum()
    res["C_tvd_aer_vs_exact"] = L.tvd(Pc_emp, P256)
    res["C_tvd_aer_vs_ideal_d7"] = L.tvd(dmsim.record_to_uv(Pc_emp), L.ideal_dist(7))
    # null distribution of TVD for AER_SHOTS samples from the exact distribution
    null = [L.tvd(rng.multinomial(AER_SHOTS, P256 / P256.sum()) / AER_SHOTS, P256) for _ in range(400)]
    res["C_null_tvd_mean"] = float(np.mean(null))
    res["C_null_tvd_q95"] = float(np.quantile(null, 0.95))
    res["C_tvd_percentile_in_null"] = float(np.mean(np.array(null) <= res["C_tvd_aer_vs_exact"]))
    from scipy.stats import chisquare
    mask = P256 > 0
    exp = P256[mask] / P256[mask].sum() * AER_SHOTS
    chi = chisquare(Pc[mask], exp)
    res["C_chi2"] = float(chi.statistic)
    res["C_chi2_dof"] = int(mask.sum() - 1)
    res["C_chi2_pvalue"] = float(chi.pvalue)
    res["C_counts_outside_support"] = int(Pc[~mask].sum())
except Exception as e:  # noqa: BLE001
    res["C_error"] = repr(e)

# --- canary: eigenstate input |psi_k> of the "add G" map instead of |O> (sign convention of feed-forward)
def run_with_init(init):
    import numpy as _np
    ops2 = ops
    psi0 = _np.zeros(32, dtype=complex)
    for j in range(11):
        P = L.ec_mul(j, L.G_PT)
        lab = L.LABEL_OF[P]
        idx = sum(((lab >> b) & 1) << [0, 2, 3, 4][b] for b in range(4))
        psi0[idx] = init(j)
    return dmsim.run_statevector_branches(ops2, psi0=psi0)


canary = {}
for kk in (1, 2):
    Pk = dmsim.record_to_uv(run_with_init(lambda j, kk=kk: np.exp(-2j * np.pi * j * kk / 11) / np.sqrt(11)))
    def single(k, d=7):
        fu = np.array([L.fejer(16, k / 11 - u / 16) for u in range(16)])
        fv = np.array([L.fejer(16, (k * d % 11) / 11 - v / 16) for v in range(16)])
        return np.outer(fu, fv)
    canary[f"k={kk}"] = dict(tvd_vs_mode_k=L.tvd(Pk, single(kk)), tvd_vs_mode_minus_k=L.tvd(Pk, single(11 - kk)),
                             argmax_uv=[int(x) for x in np.unravel_index(np.argmax(Pk), Pk.shape)])
res["canary_eigenstate_inputs"] = canary
res["canary_note"] = "psi_k = (1/sqrt r) sum_j exp(-2 pi i j k / r) |[j]G>; mode k ideal peaks at (u,v) ~ (16k/r, 16kd/r)"

# --- public data check
pub = []
Qpub = (3, 2)
for st in stages:
    j = 3 - st["i"]
    base = L.G_PT if st["reg"] == "ca" else Qpub
    pub.append(dict(stage=f"{st['reg']}[{st['i']}]", point=st["point"], equals=f"[{1 << j}]{'G' if st['reg'] == 'ca' else 'Q'}",
                    computed_by_doubling=L.ec_mul(1 << j, base), ok=tuple(st["point"]) == L.ec_mul(1 << j, base)))
res["public_data_check"] = pub
res["public_data_ok"] = all(p["ok"] for p in pub)

print(json.dumps(res, indent=1, default=str))
with open(os.path.join(L.HERE, "out_s3_noiseless.json"), "w") as fh:
    json.dump(res, fh, indent=1, default=str)
