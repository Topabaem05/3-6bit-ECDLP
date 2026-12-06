#!/usr/bin/env python3
"""R5: arithmetic on published formulas (literature context) + tau_cert consistency.
- Roetteler-Naehrig-Svore-Lauter 2017 (arXiv:1706.06752) upper bounds:
    qubits <= 9n + 2*ceil(log2 n) + 10 ;  Toffoli <= 448 n^3 log2 n + 4090 n^3   (whole Shor ECDLP)
  These are generic arithmetic-oracle bounds, NOT optimal for tiny n (estimate only).
- Package claims (roadmap): logical qubits and CZ per run for M5..M9.
- tau_cert(r) = ln(1e6) + ln(r-1) recomputed vs. values printed in roadmap / HTML-embedded table.
Output: out/literature_numbers.json.  Usage: python -I r5_literature_numbers.py
"""
import json, math, pathlib
HERE = pathlib.Path(__file__).resolve().parent
claims = {  # milestone: (bits n, r, logical qubits claimed, CZ per run claimed, tau roadmap, tau html-embedded)
    "M4": (3, 11, 5, 145, 16.12, None), "M5": (6, 59, 14, 918, 17.88, None), "M6": (7, 113, 16, 1301, 18.53, None),
    "M7": (8, 241, 18, 1320, 19.30, 19.30), "M8": (9, 499, 20, 1596, 20.03, 20.05), "M9": (10, 983, 22, 1811, 20.71, 20.74)}
out = {"rnsl2017_formula": {}, "tau_cert_check": {}}
for k, (n, r, q, cz, tr, th) in claims.items():
    qub = 9 * n + 2 * math.ceil(math.log2(n)) + 10
    tof = 448 * n**3 * math.log2(n) + 4090 * n**3
    out["rnsl2017_formula"][k] = dict(n=n, rnsl_qubits_bound=qub, rnsl_toffoli_bound_total=round(tof),
        rnsl_toffoli_per_point_add_approx=round(tof / (2 * n)),  # ~2n controlled point additions
        claimed_logical_qubits=q, claimed_cz_per_run=cz)
    tau = math.log(1e6) + math.log(r - 1)
    out["tau_cert_check"][k] = dict(r=r, tau_exact=round(tau, 4), roadmap=tr, html_embedded=th,
        roadmap_ok=abs(round(tau, 2) - tr) < 1e-9, html_embedded_ok=(None if th is None else abs(round(tau, 2) - th) < 1e-9))
n = 256
out["P256_rnsl_bounds"] = dict(qubits=9 * n + 2 * math.ceil(math.log2(n)) + 10,
                              toffoli_bound=448 * n**3 * math.log2(n) + 4090 * n**3,
                              note="RNSL report 2330 qubits and ~1.26e11 Toffoli (simulated count) for P-256; bound formula gives ~1.29e11")
(HERE / "out/literature_numbers.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=1))
