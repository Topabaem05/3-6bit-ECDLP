"""V6c: independent re-run (v6 simulator) of R1's noise-source ablation at the representative
setting fast, e1=2e-4, e2=2e-3, e_ro=1e-2, T1/T2=300/200 us (ALL ASSUMED).
eta = argmin_eta KL(Q || eta P7 + (1-eta) U) (grid + ternary refinement, own code)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import vlib as V  # noqa: E402
import v6_noise_indep as S  # noqa: E402

P7 = V.ideal(7).ravel()
U = np.full(256, 1 / 256)


def kl(q, m):
    return float(np.sum(q * (np.log(q) - np.log(m))))


def fit_eta(q):
    lo, hi = 0.0, 1.0
    for _ in range(100):
        a, b = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        if kl(q, a * P7 + (1 - a) * U) < kl(q, b * P7 + (1 - b) * U):
            hi = b
        else:
            lo = a
    return 0.5 * (lo + hi)


base = dict(e1=2e-4, e2=2e-3, e_ro=1e-2, T1=300e-6, T2=200e-6, **S.FAST)
cases = {
    "all_noise": {},
    "gate_depol_only": dict(e_ro=0.0, T1=None, T2=None),
    "relaxation_only(gates+idle)": dict(e1=0.0, e2=0.0, e_ro=0.0),
    "relaxation_gates_only(no idle)": dict(e1=0.0, e2=0.0, e_ro=0.0, idle=False),
    "readout_mcm_only": dict(e1=0.0, e2=0.0, T1=None, T2=None),
    "all_but_idle_relax": dict(idle=False),
    "all_but_e2": dict(e2=0.0),
}
r1 = json.load(open(os.path.join(os.path.dirname(V.HERE), "out_s6_noise.json")))["ablations"]
out = {}
for name, ch in cases.items():
    kw = dict(base)
    kw.update(ch)
    q = S.to_uv(S.run(**kw)).ravel()
    q = q / q.sum()
    out[name] = dict(eta_v6c=fit_eta(q), eta_r1=r1[name]["eta_fit"], tvd_uniform_v6c=V.tvd(q, U),
                     tvd_uniform_r1=r1[name]["tvd_uniform"])
    print(name, out[name], flush=True)
json.dump(out, open(os.path.join(V.HERE, "out_v6c_ablation.json"), "w"), indent=1)
