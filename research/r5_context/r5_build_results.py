#!/usr/bin/env python3
"""R5: assemble results.json from out/*.json + sources.json. Run after the other r5_*.py scripts."""
import json, pathlib
HERE = pathlib.Path(__file__).resolve().parent
L = lambda n: json.loads((HERE / "out" / n).read_text())
tim, bud, sig, html, z3, lit = (L("qasm_timing.json"), L("budget.json"), L("signal.json"), L("html_audit.json"),
                                 L("z3_stub_check.json"), L("literature_numbers.json"))
src = json.loads((HERE / "sources.json").read_text())
m = bud["qpu_time_model"]
sn = {r["scenario"]: r for r in sig["shots_needed"]}
F = [
 dict(id="R5-F1", title="IBM Open Plan / ibm_kingston external facts", verdict="partially_confirmed", evidence_type="literature",
      claim="ibm_kingston 156Q Heron r2; 600.00 s Open Plan budget per 28 days",
      key_numbers="Open Plan 10 min/28-day rolling (S1,S2); kingston Heron r2, 156 prog. qubits, Open-Plan access since blog 2026-03-16 (S3); "
                  "IBM table 2026-12-06: 2Q best 8.575e-4, layered 3.347e-3, readout 1.080e-2, CLOPS 340K, MCPS 3.8 kHz (S4); "
                  "median CZ ~2.0e-3 (C1 2.07e-3 @2025-07-11, C2 2e-3 Sep-2025); T1 260-270 us, T2 130-143 us; CZ 68 ns (S6,C1)",
      sources=["S1", "S2", "S3", "S4", "C1", "C2"]),
 dict(id="R5-F2", title="Dynamic-circuit features vs package QEM plan", verdict="partially_confirmed", evidence_type="literature",
      claim="measure_2 520 ns + K=16 twirling + stretch XY4 DD + M3 on a dynamic circuit",
      key_numbers="MidCircuitMeasure/measure_2 exists (runtime>=0.43.0), 940 ns faster, 65% shorter, ff ~600 ns (S10) -> derived 0.5-0.7 us (520 ns plausible, unconfirmed); "
                  "built-in DD and gate twirling incompatible with dynamic circuits (client-side >=0.50), twirling incompatible with stretch (S8); stretch experimental (S9); "
                  "shipped QASM uses plain measure + if(..==1) x reset, no measure_2/stretch/twirling",
      sources=["S8", "S9", "S10", "S12"]),
 dict(id="R5-F3", title="Schedule arithmetic", verdict="confirmed", evidence_type="executed",
      claim="456 PUBs / 477,184 shots / 600.00 s", key_numbers=f"JSON totals {bud['json_totals']}; roadmap & HTML tables identical ({len(bud['cross_source_mismatches'])} mismatches); "
                  f"ms/shot 1.03-1.28; best linear fit max residual {bud['linear_fits_to_package_seconds']['a+b*shots']['max_abs_resid_s']:.2f} s; JOB-09==JOB-10 seconds despite different circuits",
      sources=[]),
 dict(id="R5-F4", title="QPU-time model (IBM documented formula)", verdict="partially_confirmed", evidence_type="estimate",
      claim="600 s suffices for the campaign",
      key_numbers="; ".join(f"{k}: {v['total_s']} s" for k, v in m.items()), sources=["S7", "S4"]),
 dict(id="R5-F5", title="Shipped M4 circuit vs noise: shots needed", verdict="refuted", evidence_type="estimate",
      claim="M4 10/10 keys certifiable within the 600-s plan (145 CZ / 88 depth)",
      key_numbers=f"QASM CZ {tim['cz_total']}, CZ-layer depth {tim['cz_layer_depth_asap']}, hub $3 in {tim['cz_per_qubit']['$3']} CZ; "
                  f"T_circ {tim['scenarios']['nominal']['circuit_duration_us']} us (nominal) / {tim['scenarios']['pessimistic']['circuit_duration_us']} us; "
                  f"ESP CZ-only(2e-3) {tim['esp_cz_only_for_claimed_counts']['M4 actual QASM']['e=2.0e-3']:.4f}; "
                  f"shots for mean LLR>=tau(16.12): {sn['actual QASM 2412 CZ only, e=2e-3 (eta~8.0e-3)']['shots_for_mean_LLR_ge_tau']:.0f} (CZ only), "
                  f"{sn['actual QASM CZ+SX+readout, e=2e-3 (eta~1.8e-3)']['shots_for_mean_LLR_ge_tau']:.0f} (CZ+SX+RO) vs 8,192 planned per key",
      sources=["S4", "C1", "C2"]),
 dict(id="R5-F6", title="Pillar-4 canary values", verdict="partially_confirmed", evidence_type="executed",
      claim="fault 1B hidden in marginal (TVD 0) but canary TVD 0.9866",
      key_numbers=f"1B full TVD {sig['canary']['full_dist_tvd_fault1B_vs_clean']:.1e}, 1B canary {sig['canary']['tvd_fault1B_both']:.5f} (confirmed); "
                  f"1A canary {sig['canary']['tvd_fault1A_cb_only']:.5f} but HTML hard-codes 0.9866", sources=[]),
 dict(id="R5-F7", title="Workbench HTML: network/security (static)", verdict="new_result", evidence_type="executed",
      claim="browser workbench", key_numbers=f"{len(html['external_tags'])} external tags (4 scripts: Tailwind Play CDN, jsDelivr chart.js/JSZip, unpkg lucide; Google Fonts), SRI none, CSP none; "
                  "fetch/XHR/WebSocket/beacon/storage/cookie/credential hits 0; innerHTML sinks 9 (internal data)", sources=[]),
 dict(id="R5-F8", title="Workbench HTML: computed vs hard-coded", verdict="refuted", evidence_type="executed",
      claim="Carbon 4-pillar verification center for M1-M9", key_numbers=f"{len(html['hardcoded_or_decorative'])} hard-coded/decorative items; embedded table vs roadmap CZ/depth differ for M2,M5-M9; "
                  f"tau 20.05/20.74 vs exact 20.03/20.71; embedded z3 stub verifies? {z3['embedded_stub_returns_unsat(=verified)']} (spurious cex {z3['embedded_stub_counterexample']}); corrected: {z3['corrected_8bit_unsigned_returns_unsat']}",
      sources=[]),
 dict(id="R5-F9", title="Resource-estimate literature vs package circuit sizes", verdict="new_result", evidence_type="mixed",
      claim="M9: 22 logical qubits, 1,811 CZ per run", key_numbers=f"RNSL bound n=10: {lit['rnsl2017_formula']['M9']['rnsl_qubits_bound']} qubits, ~{lit['rnsl2017_formula']['M9']['rnsl_toffoli_per_point_add_approx']} Toffoli per point addition; "
                  "256-bit: 2330 (RNSL17) -> 1193 (CFS26, 22 runs) / <1200-1450 (Babbush26) / 835 (Luo26) logical qubits", sources=["L2", "L3", "L4", "L5", "L6", "L7", "L8"]),
 dict(id="R5-F10", title="Small-key hardware ECC claims and criticisms", verdict="new_result", evidence_type="literature",
      claim="context", key_numbers="5-bit (ibm_torino, top-100), 6-bit (web), Q-Day prize 2026-04-24 ('15-bit' press vs 17-bit repo) reproduced with os.urandom (16-bit 4/5, 17-bit 2/5); SSV 2013; Gutmann-Neuhaus 2025",
      sources=["L9", "L10", "L11", "L12", "L13", "L14", "L15"]),
 dict(id="R5-F11", title="Ekera multi-run post-processing / semiclassical QFT context", verdict="new_result", evidence_type="literature",
      claim="3-run s=(1,8,64) + 4D LLL", key_numbers="Ekera-Hastad 2017, Ekera DCC 2020, JMC 2021, arXiv:1905.09084 (60-82% single run); Griffiths-Niu 1996; Beauregard 2003",
      sources=["L16", "L17", "L18", "L19", "L20", "L21"]),
]
out = {"track": "R5 context / budget / workbench audit", "date": "2026-12-06", "findings": F,
       "data": {"qasm_timing": tim, "budget": bud, "signal": sig, "html_audit": html, "z3_stub_check": z3, "literature_numbers": lit},
       "sources": src}
(HERE / "results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
print("wrote results.json with", len(F), "findings")
for f in F: print(f["id"], f["verdict"], "|", f["key_numbers"][:200])
