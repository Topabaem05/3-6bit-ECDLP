#!/usr/bin/env python3
"""Goal 3 - published coordinate-arithmetic (d-independent, genuine EC group law) resource estimates evaluated at
n = 3..10 and compared with the package's claims.  Only formulas that were read directly in the cited sources are used.

Sources (accessed 2026-12-06):
 [RNSL17] Roetteler, Naehrig, Svore, Lauter, "Quantum resource estimates for computing elliptic curve discrete
          logarithms", ASIACRYPT 2017, https://arxiv.org/abs/1706.06752  (abstract + Sec.1 + Table 1)
          - full Shor ECDLP: <= 9n + 2 ceil(log2 n) + 10 qubits, <= 448 n^3 log2 n + 4090 n^3 Toffoli
          - one controlled point addition: ~224 n^2 log2 n + 2045 n^2 Toffoli (interpolation), run 2n times
          - ctrl add const modp: 2n+1 qubits (n dirty), 16 n log2 n - 26.9 n Toffoli (fit)
 [HJNRS20] Haener, Jaques, Naehrig, Roetteler, Soeken, "Improved quantum circuits for elliptic curve discrete
          logarithms", PQCrypto 2020, https://arxiv.org/abs/2001.09580  (Sec.6 text + Table 4, low-width variant)
          - full Shor ECDLP (low width): ~8n + 10.2 floor(lg n) - 1 qubits, T-count ~436 n^3 - 1.05*2^26
          - signed windowed point addition (low width): 8n + 3.8 floor(lg n) + 17.1 qubits, T-count 503 n^2 lg n + 1.26*2^20
 [CFS26]  Chevignard, Fouque, Schrottenloher, "Reducing the Number of Qubits in Quantum Discrete Logarithms on Elliptic
          Curves", EUROCRYPT 2026, https://eprint.iacr.org/2026/280 : 3.12 n + o(n) qubits (o(n) unspecified), n=256: 1193 qubits
 [LYWSL26] Luo, Yang, Wang, Su, Li, "Space-Efficient Quantum Algorithm for Elliptic Curve Discrete Logarithms with Resource
          Estimation", https://arxiv.org/abs/2604.02311 : 5n + 4 floor(log2 n) + O(1) qubits (O(1) unspecified); n=256: 1333
 [BZG26]  Babbush, Zalcman, Gidney et al., "Securing Elliptic Curve Cryptocurrencies against Quantum Vulnerabilities",
          https://arxiv.org/abs/2603.28846 : n=256: <1200 logical qubits & <90M Toffoli, or <1450 & <70M Toffoli
 [Lit23]  Litinski, "How to compute a 256-bit elliptic curve private key with only 50 million Toffoli gates",
          https://arxiv.org/abs/2306.08585 : ~50M Toffoli per 256-bit key (no closed form used here)
Conversion (ESTIMATE): exact Toffoli = 6 CZ (CNOT-optimal, Shende-Markov arXiv:0803.2316); "optimistic" 4 CZ/Toffoli
(relative-phase / measurement-assisted AND tricks).  T-count -> Toffoli: /4 (AND-gate accounting, optimistic) or /7 (exact).
All fits were made for cryptographic n (>= ~100); at n <= 10 they are NOT validated (HJNRS20's T-count fit is negative).
usage:  python -I g3_literature_estimates.py  -> out/g3_literature.json
"""
from __future__ import annotations

import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

PKG = {6: (14, 918, 9, 1), 7: (16, 1301, 10, 2), 8: (18, 1320, 11, 2), 9: (20, 1596, 12, 3), 10: (22, 1811, 13, 3)}


def rnsl(n):
    lg = math.log2(n)
    q = 9 * n + 2 * math.ceil(lg) + 10
    tof_full = 448 * n ** 3 * lg + 4090 * n ** 3
    tof_pa = 224 * n ** 2 * lg + 2045 * n ** 2
    return {"qubits": q, "toffoli_full": tof_full, "toffoli_per_point_addition": tof_pa,
            "cz_per_point_addition_x6": 6 * tof_pa, "cz_per_point_addition_x4": 4 * tof_pa,
            "cz_full_x6": 6 * tof_full, "cz_full_x4": 4 * tof_full}


def hjnrs(n):
    lg = math.log2(n)
    flg = math.floor(lg)
    q_full = 8 * n + 10.2 * flg - 1
    t_full = 436 * n ** 3 - 1.05 * 2 ** 26
    q_pa = 8 * n + 3.8 * flg + 17.1
    t_pa = 503 * n ** 2 * lg + 1.26 * 2 ** 20
    return {"qubits_full_lowW": q_full, "Tcount_full_lowW_fit": t_full, "Tcount_full_fit_valid": t_full > 0,
            "qubits_point_addition_lowW": q_pa, "Tcount_point_addition_lowW_fit": t_pa,
            "toffoli_equiv_point_addition_T/4": t_pa / 4, "toffoli_equiv_point_addition_T/7": t_pa / 7,
            "cz_point_addition_rough(T/4*4)": t_pa, "cz_point_addition_rough(T/7*6)": t_pa / 7 * 6}


def main():
    rows = []
    for n in range(3, 11):
        e = {"n": n, "RNSL17": rnsl(n), "HJNRS20": hjnrs(n),
             "CFS26_leading_term_qubits_3.12n": 3.12 * n, "LYWSL26_qubits_without_O1": 5 * n + 4 * math.floor(math.log2(n)),
             "affine_point_register_qubits_2n": 2 * n, "compressed_label_qubits_ceil_log2_r": n}
        if n in PKG:
            q, cz, mcm, runs = PKG[n]
            e["package"] = {"logical_qubits": q, "cz_per_run": cz, "mcm_per_run": mcm, "runs": runs,
                            "cz_per_stage": round(cz / mcm, 1)}
            e["ratio_RNSL_cz_x6_per_point_addition_to_pkg_cz_per_stage"] = e["RNSL17"]["cz_per_point_addition_x6"] / (cz / mcm)
            e["ratio_RNSL_full_x4_to_pkg_cz_per_run"] = e["RNSL17"]["cz_full_x4"] / cz
        rows.append(e)
        print(n, round(e["RNSL17"]["qubits"]), f"{e['RNSL17']['toffoli_per_point_addition']:.3g}",
              round(e["HJNRS20"]["qubits_full_lowW"], 1), f"{e['HJNRS20']['Tcount_full_lowW_fit']:.3g}",
              f"{e['HJNRS20']['Tcount_point_addition_lowW_fit']:.3g}")
    res = {"description": __doc__, "rows": rows,
           "n256_reference_points": {"RNSL17_qubits": 9 * 256 + 2 * 8 + 10, "RNSL17_paper_P256_qubits": 2330,
                                     "HJNRS20_lowW_P256_qubits": 2124, "CFS26_qubits": 1193, "LYWSL26_qubits": 1333,
                                     "BZG26": "<1200 qubits & <90M Toffoli, or <1450 & <70M Toffoli",
                                     "Lit23": "~50M Toffoli per key"}}
    with open(os.path.join(OUT, "g3_literature.json"), "w") as fh:
        json.dump(res, fh, indent=1)


if __name__ == "__main__":
    main()
