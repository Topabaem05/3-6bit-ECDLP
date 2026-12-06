"""Goal 6c (extension): what hardware would the ACTUAL 2412-CZ file need?

Exact branch-DM simulation (same model as s6, ADDITIVE, timing 'fast') on two scans:
  (1) e2 scan at fixed coherence (T1, T2) in {(300,200), (150,100)} us, e_ro = 1e-2
  (2) coherence scan at e2 = 1e-3 and e2 = 0, T2 in {200, 400, 800, 1600} us, T1 = 1.5*T2
Reports eta, eta-decoder shots for the expected gap to reach tau_cert, and Monte-Carlo
P(ML correct) / P(certified) at 8,192 shots. All parameters are ASSUMPTIONS.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import r1lib as L  # noqa: E402
import dmsim  # noqa: E402

ops, _ = L.parse_qasm(L.ORIG_QASM)
FAST = dict(t1q=32e-9, t2q=68e-9, t_meas=0.5e-6, t_ff=0.5e-6)
P7 = L.ideal_dist(7)
rows = []
seed = 0


def one(e2, T1, T2, ero=1e-2, tag=""):
    global seed
    seed += 1
    nz = dmsim.Noise(e1=2e-4, e2=e2, e_ro=ero, T1=T1, T2=T2, **FAST)
    Q = dmsim.record_to_uv(dmsim.BranchDM(nz).run_ops(ops).probs256())
    eta = L.fit_eta(Q, P7)
    m = L.decode_metrics(Q, L.ideal_models(max(eta, 1e-12)), shots=8192, trials=2000, rng=np.random.default_rng(seed))
    r = dict(scan=tag, e2=e2, T1_us=T1 * 1e6, T2_us=T2 * 1e6, e_ro=ero, eta=eta, tvd_uniform=L.tvd(Q, L.UNIFORM_UV),
             shots_tau=m["shots_for_expected_gap_tau"], p_ml_8192=m["p_ml_correct"], p_cert_8192=m["p_certified"])
    rows.append(r)
    print(r, flush=True)


for T1, T2 in ((300e-6, 200e-6), (150e-6, 100e-6)):
    for e2 in (0.0, 1e-4, 2e-4, 3e-4, 5e-4, 7e-4, 1e-3):
        one(e2, T1, T2, tag="e2_scan")
for e2 in (0.0, 1e-3):
    for T2 in (200e-6, 400e-6, 800e-6, 1600e-6):
        one(e2, 1.5 * T2, T2, tag="coherence_scan")
json.dump(dict(timing=FAST, rows=rows), open(os.path.join(L.HERE, "out_s8_breakeven.json"), "w"), indent=1, default=float)
