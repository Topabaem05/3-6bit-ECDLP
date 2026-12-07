"""scenarios.py -- scenario definitions of the hetero track (ALL ASSUMPTIONS; medians = SPEC section 6 K-median).

Types
  fixed   one device (homogeneous SPEC setting or a fixed parameter set); campaigns only (no device spread)
  random  D random devices/days; per device M1 campaigns, plus M2 more when 0 < successes < M1 (refinement)
Random-device parameters (hlib.draw_params): per qubit T1, T2, e1, readout mean e_ro and asymmetry ratio
r = P(0|1) / P(1|0); per T5 edge the CZ error e2.  Log-normal with median = K-median value and width sigma (natural
log); 'bad' qubits (TLS: T1 ~ U(20, 80) us, or readout x U(4, 10)) and bad couplers (e2 x U(4, 10)) with the given
probabilities; an optional day factor f ~ LN(0, sigma_day) multiplies all error rates and divides T1, T2.
Caps: T2 <= 2 T1, e01, e10 <= 0.45, e2 <= 0.3, e1 <= 0.05.
"""

SIG = lambda s: dict(T1=s, T2=s, e1=s, e2=s, ro=s)  # noqa: E731

FIXED = {
    # homogeneous baselines (SPEC settings, w8lib.SETTINGS)
    "B_Kmedian": dict(type="fixed", setting="K-median", T=4000),
    "B_x1.5": dict(type="fixed", setting="K-median-x1.5", T=4000),
    "B_x2": dict(type="fixed", setting="K-median-x2", T=4000),
    # readout asymmetry only (all other parameters K-median); mean (e01 + e10) / 2 and ratio e10 / e01
    "A_ro1.5_r3": dict(type="fixed", asym_fixed=(0.0075, 0.0225), T=2000),
    "A_ro3_r3": dict(type="fixed", asym_fixed=(0.015, 0.045), T=2000),
    "A_ro5_r3": dict(type="fixed", asym_fixed=(0.025, 0.075), T=2000),
    "A_ro5_r1/3": dict(type="fixed", asym_fixed=(0.075, 0.025), T=2000),
    "A_ro5_sym": dict(type="fixed", asym_fixed=(0.05, 0.05), T=2000),
}
# single defects on an otherwise K-median device (which position matters, and who would see it)
for _q in range(5):
    FIXED[f"D_tls_q{_q}"] = dict(type="fixed", defect=dict(kind="tls", q=_q, T1=30e-6, T2=60e-6), T=2000)
for _e in ((0, 1), (1, 2), (1, 3), (3, 4)):
    FIXED[f"D_cz_{_e[0]}{_e[1]}"] = dict(type="fixed", defect=dict(kind="cz", edge=_e, e2=1.0e-2), T=2000)
FIXED["D_ro_ctrl10_r3"] = dict(type="fixed", defect=dict(kind="ro", q=1, e01=0.05, e10=0.15), T=2000)
# second severity level (stronger defects)
for _q in range(5):
    FIXED[f"D2_tls_q{_q}"] = dict(type="fixed", defect=dict(kind="tls", q=_q, T1=12e-6, T2=24e-6), T=2000)
for _e in ((0, 1), (1, 2), (1, 3), (3, 4)):
    FIXED[f"D2_cz_{_e[0]}{_e[1]}"] = dict(type="fixed", defect=dict(kind="cz", edge=_e, e2=2.5e-2), T=2000)
FIXED["D2_ro_ctrl20_r3"] = dict(type="fixed", defect=dict(kind="ro", q=1, e01=0.10, e10=0.30), T=2000)

RANDOM = {
    "H1_ln0.2": dict(type="random", sigma=SIG(0.2)),
    "H2_ln0.4": dict(type="random", sigma=SIG(0.4)),
    "H3_ln0.6": dict(type="random", sigma=SIG(0.6)),
    "H4_ln0.4_asym": dict(type="random", sigma=SIG(0.4), asym=(1.0, 4.0)),
    "H5_ln0.4_asym_bad5": dict(type="random", sigma=SIG(0.4), asym=(1.0, 4.0), p_bad_qubit=0.05, p_bad_edge=0.05),
    "H6_ln0.4_asym_bad15": dict(type="random", sigma=SIG(0.4), asym=(1.0, 4.0), p_bad_qubit=0.15, p_bad_edge=0.15),
    "H7_bad5_day0.25": dict(type="random", sigma=SIG(0.4), asym=(1.0, 4.0), p_bad_qubit=0.05, p_bad_edge=0.05,
                            sigma_day=0.25),
    "H8_heron_mix": dict(type="random", sigma=dict(T1=0.3, T2=0.4, e1=0.5, e2=0.5, ro=0.6), asym=(1.0, 4.0),
                         p_bad_qubit=0.05, p_bad_edge=0.05, sigma_day=0.2),
    "H9_heron_select10": dict(type="random", sigma=dict(T1=0.3, T2=0.4, e1=0.5, e2=0.5, ro=0.6), asym=(1.0, 4.0),
                              p_bad_qubit=0.05, p_bad_edge=0.05, sigma_day=0.2,
                              select=dict(K=10, sigma_report=0.0, sigma_drift=0.3, p_switch=0.05)),
    "H10_heron_driftAB": dict(type="random", sigma=dict(T1=0.3, T2=0.4, e1=0.5, e2=0.5, ro=0.6), asym=(1.0, 4.0),
                              p_bad_qubit=0.05, p_bad_edge=0.05, sigma_day=0.2,
                              drift_AB=dict(sigma=0.15, p_switch=0.05)),
    "H11_heron_day0.4": dict(type="random", sigma=dict(T1=0.3, T2=0.4, e1=0.5, e2=0.5, ro=0.6), asym=(1.0, 4.0),
                             p_bad_qubit=0.05, p_bad_edge=0.05, sigma_day=0.4),
    "H12_pessimistic": dict(type="random", sigma=SIG(0.6), asym=(1.0, 4.0), p_bad_qubit=0.15, p_bad_edge=0.15,
                            sigma_day=0.3),
}

ALL = dict(FIXED, **RANDOM)
ORDER = list(FIXED) + list(RANDOM)
