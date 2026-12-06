"""s0_inputs.py -- R6/W7 campaign v3: inputs, referee-side simulation truth, durations, MCM calibration circuits.

1. Frozen inputs: prereg_rule_s.json sha256 (must be d1dcf0c4...), rule_s.py sha256 vs the prereg provenance, W2
   decoder sha256, W6b manifest sha256 of every delivered QASM / ops file.
2. Delivered ops == ops parsed from the delivered QASM (W6b w6lib.load_qasm_ops), 12/12, exact.
3. Referee-side SIMULATION truth: the key of every delivered file from its NOISELESS record distribution (dmsim
   run_statevector_branches vs W2 ideal_joint; unique match).  The W6b sealed manifest is NOT opened.  The truth is
   written to referee_sim/sim_truth.json (referee side; the analyst tool never reads it).
4. Laws: W6b laws_dmsim.npz (by ID, 9 settings) vs W6a s4_ldirect_laws.npz (by key) and W4 s2_noise.npz (6 SPEC
   settings): max difference.  Class-(ii) margins of the frozen rule S statistic for every delivered law.
5. Durations: base = K-median ASAP (dmsim); pessimistic = K-slow with stage barriers and t_ff latency on every
   old-bit conditional (W4 s7 'both').  Also for the calibration circuits.
6. MCM calibration circuits CAL0 / CAL1 (circuits/CAL0.qasm, CAL1.qasm): qiskit load, noiseless records, exact noisy
   first-cycle error rates under the SPEC settings, and the shots needed for a 95 % Wilson half-width <= 0.005.
7. W6a eta_hat -> N table reproduced by w7lib.rule_NT (cap 65,536) at the 18 tabulated eta_hat values.
Output: out/s0_inputs.json, referee_sim/sim_truth.json, circuits/CAL0.qasm, circuits/CAL1.qasm
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s0_inputs.py
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w7lib as L  # noqa: E402
import w6lib as L6  # noqa: E402  (W6b, read-only)
sys.path.append(L.W4)
import w4lib as W4L  # noqa: E402  (W4, read-only)
import s7_sensitivity as W4S7  # noqa: E402  (W4 schedule variants: run_variant, with_barriers; read-only)

t0 = time.time()
res = {}

# ---------------------------------------------------------------- 1. hashes
prereg = json.load(open(L.PREREG_PATH))
res["hashes"] = dict(
    prereg_sha256=L.sha256_file(L.PREREG_PATH), prereg_expected=L.PREREG_SHA256,
    prereg_ok=L.sha256_file(L.PREREG_PATH) == L.PREREG_SHA256,
    rule_s_py_sha256=L.sha256_file(L.RULE_S_PY), rule_s_py_in_prereg_provenance=prereg["provenance"]["rule_s_py_sha256"],
    rule_s_py_ok=L.sha256_file(L.RULE_S_PY) == prereg["provenance"]["rule_s_py_sha256"],
    decoder_sha256=L.sha256_file(L.DECODER_PY), decoder_ok=L.sha256_file(L.DECODER_PY) == L.DECODER_SHA256,
    w6b_manifest_sha256=L.sha256_file(L.W6B_MANIFEST))
man = json.load(open(L.W6B_MANIFEST))
files = []
for c in man["circuits"]:
    q = os.path.join(L.W6B, c["file"])
    o = os.path.join(L.W6B, c["ops_file"])
    files.append(dict(id=c["id"], role=c["role"], qasm_sha256=L.sha256_file(q), qasm_ok=L.sha256_file(q) == c["sha256"],
                      ops_sha256=L.sha256_file(o), ops_ok=L.sha256_file(o) == c["ops_sha256"]))
res["hashes"]["delivered_files"] = files
res["hashes"]["all_delivered_ok"] = all(f["qasm_ok"] and f["ops_ok"] for f in files)
print("hashes ok:", res["hashes"]["prereg_ok"], res["hashes"]["rule_s_py_ok"], res["hashes"]["decoder_ok"],
      res["hashes"]["all_delivered_ok"], flush=True)

# ---------------------------------------------------------------- 2/3. ops == qasm, noiseless truth
targets, kats = L.delivered_ids()
ids = targets + kats
truth = {}
rows = []
ideal = {d: L.D.ideal_joint(d, 4, 4) for d in range(1, 11)}
for cid in ids:
    ops = L.load_ops(cid)
    ops_q = L6.load_qasm_ops(os.path.join(L.W6B, "qasm", f"{cid}.qasm"))
    same = L6.ops_exact_equal(ops, ops_q)
    P = L.D.records_to_uv(L.dmsim.run_statevector_branches(ops), 4, 4, strict=True, tol=1e-9)
    tv = {d: 0.5 * float(np.abs(P - ideal[d]).sum()) for d in range(1, 11)}
    match = [d for d, t in tv.items() if t < 1e-12]
    if len(match) != 1:
        raise RuntimeError(f"{cid}: no unique ideal match {match}")
    role = "target" if cid in targets else "kat"
    truth[cid] = dict(key=match[0], role=role)
    rows.append(dict(id=cid, role=role, ops_equal_qasm=bool(same), tvd_true=tv[match[0]],
                     tvd_nearest_other=min(t for d, t in tv.items() if d != match[0]), cz=L6.cz_count(ops)))
res["noiseless"] = dict(rows=[{k: v for k, v in r.items()} for r in rows],
                        all_ops_equal_qasm=all(r["ops_equal_qasm"] for r in rows),
                        max_tvd_true=max(r["tvd_true"] for r in rows),
                        target_keys_cover_1_to_10=sorted(truth[c]["key"] for c in targets) == list(range(1, 11)),
                        kat_keys=sorted(truth[c]["key"] for c in kats))
L.dumpj(dict(warning="REFEREE-SIDE SIMULATION TRUTH (key of each delivered ID, derived from the noiseless simulation "
                     "of the delivered files by W7 s0_inputs.py). Never give this file to the analyst. The W6b sealed "
                     "manifest was not opened.", circuits=truth), L.SIM_TRUTH)
print("noiseless truth: max TVD", res["noiseless"]["max_tvd_true"], "targets cover 1..10",
      res["noiseless"]["target_keys_cover_1_to_10"], "kat keys", res["noiseless"]["kat_keys"], flush=True)

# ---------------------------------------------------------------- 4. laws consistency + class-(ii) margins
zb = np.load(L.W6B_LAWS)
za = np.load(os.path.join(L.W6A, "out", "s4_ldirect_laws.npz"))
z4 = np.load(os.path.join(L.W4, "out", "s2_noise.npz"))
rs = L.rule_s()
lawrows = []
mx6a = mx4 = 0.0
for sc in L.SCENARIOS:
    marg = []
    for cid in ids:
        d = truth[cid]["key"]
        Q = np.asarray(zb[f"{cid}|{sc}"], float)
        dA = float(np.abs(Q - za[f"L-direct|T5|4,4|{d}|{sc}"]).max())
        mx6a = max(mx6a, dA)
        if f"L-direct|T5|4,4|{d}|{sc}" in z4.files:
            mx4 = max(mx4, float(np.abs(Q - z4[f"L-direct|T5|4,4|{d}|{sc}"]).max()))
        m, j = rs.margins(Q.ravel() / Q.sum(), d)
        marg.append((m, cid, d, j))
    mmin = min(marg)
    lawrows.append(dict(scenario=sc, ruleS_margin_min=mmin[0], at_key=mmin[2], competitor=mmin[3],
                        all_class_ii=all(m > 0 for m, *_ in marg),
                        margins_by_key={str(d): m for m, _, d, _ in sorted(marg, key=lambda t: t[2]) if True}))
res["laws"] = dict(max_diff_vs_W6a_keyed=mx6a, max_diff_vs_W4_keyed=mx4, rows=lawrows,
                   note="margins = min_j E_Q[f_d - f_j] of the FROZEN rule S statistic (SPEC 9 class (ii))")
print("laws: max diff vs W6a", mx6a, "vs W4", mx4, flush=True)
for r in lawrows:
    print(f"  {r['scenario']:14s} margin_min {r['ruleS_margin_min']:+.5f} (key {r['at_key']} vs {r['competitor']}) "
          f"class(ii) all: {r['all_class_ii']}", flush=True)

# ---------------------------------------------------------------- 5. durations
meta = json.load(open(L.W6B_LAWS_META))["laws_meta"]
dur_base, dur_pess, dur_check = {}, {}, {}
for cid in ids:
    ops = L.load_ops(cid)
    dur_base[cid] = meta[f"{cid}|K-median"]["duration_us"]
    sim = L.dmsim.BranchDM(L.noise_of("K-median")).run_ops(ops)
    dur_check[cid] = max(sim.time) * 1e6
    _, T = W4S7.run_variant(W4S7.with_barriers(ops, L.CONTROL_LOCAL), "K-slow", "both")
    dur_pess[cid] = T * 1e6
for b in (0, 1):
    ops = L.cal_ops(b)
    sim = L.dmsim.BranchDM(L.noise_of("K-median")).run_ops(ops)
    dur_base[f"CAL{b}"] = max(sim.time) * 1e6
    _, T = W4S7.run_variant(W4S7.with_barriers(ops, L.CONTROL_LOCAL), "K-slow", "both")
    dur_pess[f"CAL{b}"] = T * 1e6
res["durations_us"] = dict(base=dur_base, pess=dur_pess,
                           max_abs_diff_base_vs_dmsim_recheck=max(abs(dur_base[c] - dur_check[c]) for c in ids),
                           note="base = K-median ASAP (dmsim, W6b laws_meta); pess = K-slow + stage barriers + t_ff on "
                                "every old-bit conditional (W4 s7 'both' schedule)")
print("durations base", min(dur_base[c] for c in ids), max(dur_base[c] for c in ids), "pess",
      min(dur_pess[c] for c in ids), max(dur_pess[c] for c in ids), "CAL", dur_base["CAL0"], dur_base["CAL1"],
      dur_pess["CAL0"], dur_pess["CAL1"], flush=True)

# ---------------------------------------------------------------- 6. calibration circuits
import qiskit.qasm3  # noqa: E402
os.makedirs(os.path.join(HERE, "circuits"), exist_ok=True)
cal = {}
for b in (0, 1):
    txt = L.cal_qasm(b)
    p = os.path.join(HERE, "circuits", f"CAL{b}.qasm")
    open(p, "w").write(txt)
    qc = qiskit.qasm3.loads(txt)
    ops_back = L6.load_qasm_ops(p)
    P0 = L.dmsim.run_statevector_branches(L.cal_ops(b))
    rb0 = L.record_bits(P0)
    exact = {}
    for sc in ("K-median", "K-good", "K-mcm3", "K-mcm5", "K-slow", "K-median-x2"):
        P = L.dmsim.BranchDM(L.noise_of(sc)).run_ops(L.cal_ops(b)).probs256()
        rbits = L.record_bits(P)
        exact[sc] = dict(e_ro_setting=L6.SETTINGS[sc]["e_ro"],
                         first_cycle_error=float(rbits[0, 1 - b]),
                         per_cycle_error=[float(rbits[i, 1 - b]) for i in range(8)])
    cal[f"CAL{b}"] = dict(file=os.path.relpath(p, HERE), sha256=L.sha256_file(p), qiskit_loads=True,
                          num_qubits=qc.num_qubits, num_clbits=qc.num_clbits, ops_roundtrip_equal=L6.ops_exact_equal(
                              L.cal_ops(b), ops_back), noiseless_record_bits_equal_b=bool(np.allclose(rb0[:, b], 1.0)),
                          exact_noisy=exact)
# shots for a 95 % Wilson half-width <= 0.005 on the first-cycle estimate, as a function of the true error
need = {}
for e in (0.01, 0.015, 0.02, 0.03, 0.05, 0.075, 0.10):
    n = 64
    while True:
        lo, hi = L.wilson(round(e * n), n)
        if (hi - lo) / 2 <= 0.005:
            break
        n = int(n * 1.02) + 1
    need[str(e)] = n
hw = {str(e): (lambda lo_hi: (lo_hi[1] - lo_hi[0]) / 2)(L.wilson(round(e * L.N_CAL_A), L.N_CAL_A))
      for e in (0.01, 0.015, 0.02, 0.03, 0.05, 0.06, 0.075, 0.10)}
hwB = {str(e): (lambda lo_hi: (lo_hi[1] - lo_hi[0]) / 2)(L.wilson(round(e * L.N_CAL_B), L.N_CAL_B))
       for e in (0.01, 0.015, 0.03, 0.05)}
emax = max(float(e) for e, h in hw.items() if h <= 0.005)
res["calibration"] = dict(circuits=cal, N_CAL_A=L.N_CAL_A, N_CAL_B=L.N_CAL_B, cycles=L.CAL_CYCLES,
                          shots_needed_for_halfwidth_0p005=need, halfwidth_at_N_CAL_A=hw, halfwidth_at_N_CAL_B=hwB,
                          max_tabulated_e_with_halfwidth_le_0p005_at_N_CAL_A=emax)
print("cal", {k: (v["exact_noisy"]["K-median"]["first_cycle_error"], v["noiseless_record_bits_equal_b"]) for k, v in cal.items()},
      "need", need, "hw@8192", {k: round(v, 4) for k, v in hw.items()}, flush=True)

# ---------------------------------------------------------------- 7. W6a table reproduction
tab = []
for t in L.W6A_TABLE:
    n, info = L.rule_NT(t["eta_hat"], cap=65536)
    tab.append(dict(eta_hat=t["eta_hat"], w6a=t["N_T"], w7=n if n is not None else "STOP",
                    same=(t["N_T"] == (n if n is not None else "STOP"))))
res["w6a_table_reproduction"] = dict(rows=tab, all_same=all(r["same"] for r in tab), powerlaw=dict(p=L.NT_P, A=L.NT_A),
                                     sd_table=dict(eta=L.SD_ETA, sd=L.SD_VAL))
print("W6a table reproduced:", res["w6a_table_reproduction"]["all_same"], flush=True)
# eta thresholds of the capped rule
thr = {}
for n in L.NT_GRID:
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        v, _i = L.rule_NT(mid, cap=65536)
        if v is not None and v <= n:
            hi = mid
        else:
            lo = mid
    thr[str(n)] = hi
res["eta_threshold_for_N_T_le"] = thr
res["sec"] = time.time() - t0
L.dumpj(res, os.path.join(L.OUT, "s0_inputs.json"))
print("eta thresholds", {k: round(v, 4) for k, v in thr.items()})
print("sec", round(res["sec"], 1))
