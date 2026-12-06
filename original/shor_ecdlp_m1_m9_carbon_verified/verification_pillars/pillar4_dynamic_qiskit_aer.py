#!/usr/bin/env python3
"""Pillar 4: Exact 256-Branch Shot-Noise-Free Semiclassical Dynamic Circuit & Canary Verifier."""
from __future__ import annotations
import math
import numpy as np

def fejer(M: int, delta: float) -> float:
    f = delta - round(delta)
    if abs(f) < 1e-12: return 1.0
    return (math.sin(math.pi * M * f) / (M * math.sin(math.pi * f))) ** 2

def exact_dynamic_iqft_distribution(r: int = 11, d_star: int = 7, m: int = 4, canary_k: int | None = None, sym_sign_flip: bool = False) -> np.ndarray:
    M = 1 << m
    # Decompose into exact eigenmodes k in 0..r-1
    modes = [canary_k] if canary_k is not None else list(range(r))
    dist = np.zeros((M, M), dtype=np.float64)
    sgn = +1.0 if sym_sign_flip else -1.0

    for k in modes:
        # Propagate 1-qubit control density/statevector across m stages for reg A then m stages for reg B
        for reg_idx, phi in enumerate([(k / r), ((k * d_star) % r) / r]):
            probs_reg = np.zeros(M, dtype=np.float64)
            for c_val in range(M):
                p_branch = 1.0
                for s in range(m):
                    exp_scale = 1 << (m - 1 - s)
                    theta = 2.0 * math.pi * exp_scale * phi
                    for t in range(s):
                        if (c_val >> t) & 1:
                            theta += sgn * math.pi / (1 << (s - t))
                    # H * diag(1, e^{i*theta}) * H |0> -> P(0) = cos^2(theta/2), P(1) = sin^2(theta/2)
                    bit_s = (c_val >> s) & 1
                    p_s = (math.sin(0.5 * theta) ** 2) if bit_s else (math.cos(0.5 * theta) ** 2)
                    p_branch *= p_s
                probs_reg[c_val] = p_branch
            if reg_idx == 0: pA = probs_reg
            else: pB = probs_reg
        dist += np.outer(pB, pA) / len(modes)
    return dist

if __name__ == "__main__":
    p_dyn = exact_dynamic_iqft_distribution(11, 7, 4, canary_k=None, sym_sign_flip=False)
    p_coh = np.zeros((16, 16), dtype=np.float64)
    for k in range(11):
        for v in range(16):
            for u in range(16):
                p_coh[v, u] += fejer(16, k / 11 - u / 16) * fejer(16, ((7 * k) % 11) / 11 - v / 16) / 11.0
    tvd_clean = 0.5 * float(np.sum(np.abs(p_dyn - p_coh)))

    # Verify Silent Conjugate Masking Trap (Fault 1B) & Canary Gate detection!
    p_sym_masked = exact_dynamic_iqft_distribution(11, 7, 4, canary_k=None, sym_sign_flip=True)
    tvd_masked = 0.5 * float(np.sum(np.abs(p_sym_masked - p_coh)))

    p_canary_ok = exact_dynamic_iqft_distribution(11, 7, 4, canary_k=1, sym_sign_flip=False)
    p_canary_bug = exact_dynamic_iqft_distribution(11, 7, 4, canary_k=1, sym_sign_flip=True)
    tvd_canary_caught = 0.5 * float(np.sum(np.abs(p_canary_ok - p_canary_bug)))

    assert abs(float(np.sum(p_dyn)) - 1.0) < 1e-14
    assert tvd_clean < 1e-14, f"Unexpected clean TVD {tvd_clean}"
    assert tvd_masked < 1e-14 and tvd_canary_caught > 0.98
    print(f"[CARBON PILLAR 4] Exact 256-Branch TVD={tvd_clean:.2e} (<1e-12) & Fault-1B Canary Catch TVD={tvd_canary_caught:.4f}: PASS")
