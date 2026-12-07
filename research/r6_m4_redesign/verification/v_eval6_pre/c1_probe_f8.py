"""Independent Check 1: Probe F8 exact 1-qubit Kraus / Markov derivation,
exact integer count convolution, threshold verification, corner & interior OC,
and out-of-region power for Campaign v4.3 DRAFT.

No imports from integrator test scripts or producer simulators (dmsim/h3h5lib).
Pure stdlib + numpy.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
DRAFT_PATH = os.path.join(R6, "w15_campaign_v4_3", "campaign_v4_3_DRAFT.json")
PROBE_DIR = os.path.join(R6, "w15_campaign_v4_3", "USER_PACKAGE", "guide", "probe_circuits")
OUT_PATH = os.path.join(R6, "verification", "v_eval6_pre", "c1_probe_f8_out.json")

F8_STATS = ("first_1", "first_0", "pooled_0", "pooled_1", "fresh_0", "fresh_1")


def sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def parse_1q_probe_qasm(path: str):
    """Minimal independent OpenQASM 3 parser for 1-qubit dynamic probe circuits."""
    with open(path, "r", encoding="utf-8") as fh:
        lines = [ln.strip() for ln in fh if ln.strip() and not ln.strip().startswith("//")]
    ops = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith(("OPENQASM", "include ", "bit[", "qubit[")):
            i += 1
            continue
        if ln == "x q[0];":
            ops.append(("x",))
            i += 1
            continue
        m = re.fullmatch(r"(ca|cb)\[(\d+)\]\s*=\s*measure\s+q\[0\];", ln)
        if m:
            reg, idx = m.group(1), int(m.group(2))
            bit = idx if reg == "ca" else 4 + idx
            ops.append(("measure", bit))
            i += 1
            continue
        m = re.fullmatch(r"if\s*\((ca|cb)\[(\d+)\]\)\s*\{", ln)
        if m:
            reg, idx = m.group(1), int(m.group(2))
            bit = idx if reg == "ca" else 4 + idx
            body = []
            i += 1
            while i < len(lines) and lines[i] != "}":
                if lines[i] == "x q[0];":
                    body.append(("x",))
                else:
                    raise ValueError(f"Unexpected body op: {lines[i]}")
                i += 1
            assert i < len(lines) and lines[i] == "}"
            ops.append(("if", bit, body))
            i += 1
            continue
        raise ValueError(f"Unrecognized QASM line {i}: {ln}")
    return ops


# ------------------------------------------------------------------ 1Q Kraus engine
I2 = np.eye(2, dtype=complex)
X2 = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=complex)
Y2 = np.array([[0.0, -1j], [1j, 0.0]], dtype=complex)
Z2 = np.array([[1.0, 0.0], [0.0, -1.0]], dtype=complex)
P0 = np.array([[1.0, 0.0], [0.0, 0.0]], dtype=complex)
P1 = np.array([[0.0, 0.0], [0.0, 1.0]], dtype=complex)


def apply_kraus(rho_batch: np.ndarray, ks: list[np.ndarray]) -> np.ndarray:
    """Apply Kraus list to batch of 2x2 density matrices (B, 2, 2)."""
    out = np.zeros_like(rho_batch)
    for K in ks:
        # K @ rho @ K^\dagger
        out += np.einsum("ij,bjk,lk->bil", K, rho_batch, K.conj())
    return out


def kraus_dep1(e1: float) -> list[np.ndarray]:
    p1 = 1.5 * e1
    return [
        math.sqrt(1.0 - p1) * I2,
        math.sqrt(p1 / 3.0) * X2,
        math.sqrt(p1 / 3.0) * Y2,
        math.sqrt(p1 / 3.0) * Z2,
    ]


def kraus_relax(dt: float, T1: float | None, T2: float | None) -> list[np.ndarray]:
    if dt <= 0.0 or (T1 is None and T2 is None):
        return [I2]
    g = 0.0 if (T1 is None or math.isinf(T1)) else (1.0 - math.exp(-dt / T1))
    # Amplitude damping Kraus
    A0 = np.array([[1.0, 0.0], [0.0, math.sqrt(max(0.0, 1.0 - g))]], dtype=complex)
    A1 = np.array([[0.0, math.sqrt(max(0.0, g))], [0.0, 0.0]], dtype=complex)
    ad = [A0, A1] if g > 0.0 else [I2]
    # Pure dephasing Kraus so total off-diag factor = exp(-dt/T2)
    if T2 is None or math.isinf(T2):
        lam = 1.0
    else:
        coh_target = math.exp(-dt / T2)
        coh_ad = math.sqrt(max(1e-300, 1.0 - g))
        lam = coh_target / coh_ad
        if lam > 1.0 + 1e-12:
            raise ValueError(f"Unphysical T2 > 2*T1: T1={T1}, T2={T2}")
        lam = min(1.0, max(0.0, lam))
    p_phi = 0.5 * (1.0 - lam)
    if p_phi > 0.0:
        Z0 = math.sqrt(1.0 - p_phi) * I2
        Z1 = math.sqrt(p_phi) * Z2
        return [Z @ A for Z in (Z0, Z1) for A in ad]
    return ad


def kraus_nonqnd(q0: float, q1: float) -> list[np.ndarray]:
    ks = [np.diag([math.sqrt(1.0 - q0), math.sqrt(1.0 - q1)]).astype(complex)]
    if q0 > 0.0:
        ks.append(math.sqrt(q0) * np.array([[0.0, 0.0], [1.0, 0.0]], dtype=complex))
    if q1 > 0.0:
        ks.append(math.sqrt(q1) * np.array([[0.0, 1.0], [0.0, 0.0]], dtype=complex))
    return ks


def simulate_1q_kraus(ops, *, e1: float, e_ro: float, T1: float | None, T2: float | None,
                      t1q: float = 32e-9, t_meas: float = 0.6e-6, t_ff: float = 0.6e-6,
                      p_reset_fail: float = 0.0, q0: float = 0.0, q1: float = 0.0) -> tuple[np.ndarray, float]:
    """Full 2x2 Kraus density-matrix branch simulation. Returns (probs256, max_offdiag)."""
    rhos = np.zeros((1, 2, 2), dtype=complex)
    rhos[0, 0, 0] = 1.0
    recs = np.zeros(1, dtype=np.int64)
    t_now = 0.0
    bit_t = {}

    K_x = [X2]
    K_dep = kraus_dep1(e1)
    K_rl1 = kraus_relax(t1q, T1, T2)
    K_nq = kraus_nonqnd(q0, q1) if (q0 > 0.0 or q1 > 0.0) else None

    max_off = 0.0

    for op in ops:
        kind = op[0]
        if kind == "x":
            rhos = apply_kraus(rhos, K_x)
            rhos = apply_kraus(rhos, K_dep)
            rhos = apply_kraus(rhos, K_rl1)
            t_now += t1q
        elif kind == "measure":
            bit = op[1]
            r0 = apply_kraus(rhos, [P0])
            r1 = apply_kraus(rhos, [P1])
            if K_nq is not None:
                r0 = apply_kraus(r0, K_nq)
                r1 = apply_kraus(r1, K_nq)
            rec0 = (1.0 - e_ro) * r0 + e_ro * r1
            rec1 = e_ro * r0 + (1.0 - e_ro) * r1
            rhos = np.concatenate([rec0, rec1], axis=0)
            recs = np.concatenate([recs, recs | (1 << bit)], axis=0)
            t_now += t_meas
            bit_t[bit] = t_now
        elif kind == "if":
            bit, body = op[1], op[2]
            assert body == [("x",)]
            # Feed-forward idle wait on fresh bit
            assert abs(bit_t[bit] - t_now) < 1e-15
            K_ff = kraus_relax(t_ff, T1, T2)
            rhos = apply_kraus(rhos, K_ff)
            t_now += t_ff
            m1 = ((recs >> bit) & 1) == 1
            m0 = ~m1
            if np.any(m1):
                r_exec = apply_kraus(apply_kraus(apply_kraus(rhos[m1], K_x), K_dep), K_rl1)
                if p_reset_fail > 0.0:
                    r_skip = apply_kraus(rhos[m1], K_rl1)
                    rhos[m1] = (1.0 - p_reset_fail) * r_exec + p_reset_fail * r_skip
                else:
                    rhos[m1] = r_exec
            if np.any(m0):
                rhos[m0] = apply_kraus(rhos[m0], K_rl1)
            t_now += t1q
        else:
            raise ValueError(op)
        max_off = max(max_off, float(np.max(np.abs(rhos[:, 0, 1]))), float(np.max(np.abs(rhos[:, 1, 0]))))

    tr = np.real(rhos[:, 0, 0] + rhos[:, 1, 1])
    probs = np.zeros(256, dtype=np.float64)
    np.add.at(probs, recs, tr)
    return probs, max_off


def simulate_1q_markov(ops, *, e1: float, e_ro: float, T1: float | None, T2: float | None,
                       t1q: float = 32e-9, t_meas: float = 0.6e-6, t_ff: float = 0.6e-6,
                       p_reset_fail: float = 0.0, q0: float = 0.0, q1: float = 0.0) -> np.ndarray:
    """Completely independent 2-state classical Markov trajectory tracker (no 2x2 matrices)."""
    # State vector: (B, 2) holding [prob(|0>), prob(|1>)]
    st = np.array([[1.0, 0.0]], dtype=np.float64)
    recs = np.zeros(1, dtype=np.int64)

    def relax_mat(dt):
        if dt <= 0.0 or T1 is None or math.isinf(T1):
            return np.eye(2)
        g = 1.0 - math.exp(-dt / T1)
        return np.array([[1.0, g], [0.0, 1.0 - g]])

    M_x = np.array([[0.0, 1.0], [1.0, 0.0]])
    # Depolarizing p1 = 1.5*e1 flips 0<->1 with prob (2/3)*p1 = e1
    M_dep = np.array([[1.0 - e1, e1], [e1, 1.0 - e1]])
    M_rl1 = relax_mat(t1q)
    M_x_noisy = M_rl1 @ M_dep @ M_x
    M_ff = relax_mat(t_ff)
    M_nq = np.array([[1.0 - q0, q1], [q0, 1.0 - q1]])

    for op in ops:
        kind = op[0]
        if kind == "x":
            st = st @ M_x_noisy.T
        elif kind == "measure":
            bit = op[1]
            # Collapse to 0 or 1, then non-QND flip
            c0 = np.stack([st[:, 0], np.zeros_like(st[:, 0])], axis=1) @ M_nq.T
            c1 = np.stack([np.zeros_like(st[:, 1]), st[:, 1]], axis=1) @ M_nq.T
            rec0 = (1.0 - e_ro) * c0 + e_ro * c1
            rec1 = e_ro * c0 + (1.0 - e_ro) * c1
            st = np.concatenate([rec0, rec1], axis=0)
            recs = np.concatenate([recs, recs | (1 << bit)], axis=0)
        elif kind == "if":
            bit = op[1]
            st = st @ M_ff.T
            m1 = ((recs >> bit) & 1) == 1
            m0 = ~m1
            M_cond = (1.0 - p_reset_fail) * M_x_noisy + p_reset_fail * M_rl1
            if np.any(m1):
                st[m1] = st[m1] @ M_cond.T
            if np.any(m0):
                st[m0] = st[m0] @ M_rl1.T
    probs = np.zeros(256, dtype=np.float64)
    np.add.at(probs, recs, st[:, 0] + st[:, 1])
    return probs


# ------------------------------------------------------------------ Per-shot stat tables & exact convolution
def per_record_stats(pattern_bits: str) -> dict[str, np.ndarray]:
    """For each 8-bit record r in 0..255 (ca[i]=bit i, cb[i]=bit 4+i), compute the single-shot
    contribution to each of the 6 F8 statistics."""
    p = np.array([int(b) for b in pattern_bits], dtype=np.int64)
    r = np.arange(256, dtype=np.int64)
    rec = np.stack([(r >> i) & 1 for i in range(8)], axis=1)  # (256, 8)
    err = (rec != p[None, :]).astype(np.int64)
    fresh = err.copy()
    fresh[:, 1:] = err[:, 1:] & (1 - err[:, :-1])

    out = {k: np.zeros(256, dtype=np.int64) for k in F8_STATS}
    out[f"first_{int(p[0])}"] = err[:, 0]
    for b in (0, 1):
        cols = [i for i in range(1, 8) if int(p[i]) == b]
        out[f"pooled_{b}"] = err[:, cols].sum(axis=1)
        out[f"fresh_{b}"] = fresh[:, cols].sum(axis=1)
    return out


def pmf_from_table(probs256: np.ndarray, vals256: np.ndarray) -> np.ndarray:
    m = int(vals256.max())
    pmf = np.zeros(m + 1, dtype=np.float64)
    np.add.at(pmf, vals256, probs256)
    return pmf


def conv_power_exact(pmf: np.ndarray, n: int) -> np.ndarray:
    """Exact discrete convolution power pmf^{*n} by binary exponentiation (no FFT approximation)."""
    res = np.array([1.0], dtype=np.float64)
    base = pmf.astype(np.float64, copy=True)
    k = n
    while k > 0:
        if k & 1:
            res = np.convolve(res, base)
        k >>= 1
        if k > 0:
            base = np.convolve(base, base)
    return res


def conv_power_fft(pmf: np.ndarray, n: int) -> np.ndarray:
    """Independent FFT convolution cross-check."""
    max_val = (len(pmf) - 1) * n
    L = 1
    while L <= max_val:
        L <<= 1
    f = np.fft.rfft(pmf, n=L)
    out = np.fft.irfft(f ** n, n=L)[: max_val + 1]
    return np.maximum(0.0, out)


def exact_f8_distributions(p_pat: np.ndarray, p_patc: np.ndarray,
                           tab_pat: dict[str, np.ndarray], tab_patc: dict[str, np.ndarray],
                           n_pat: int = 512, n_patc: int = 1024) -> tuple[dict[str, np.ndarray], float]:
    dists = {}
    max_fft_diff = 0.0
    for k in F8_STATS:
        pmf1 = pmf_from_table(p_pat, tab_pat[k])
        pmf2 = pmf_from_table(p_patc, tab_patc[k])
        d1 = conv_power_exact(pmf1, n_pat) if len(pmf1) > 1 else np.array([1.0])
        d2 = conv_power_exact(pmf2, n_patc) if len(pmf2) > 1 else np.array([1.0])
        d = np.convolve(d1, d2)
        dists[k] = d
        # Cross-check with FFT convolution
        f1 = conv_power_fft(pmf1, n_pat) if len(pmf1) > 1 else np.array([1.0])
        f2 = conv_power_fft(pmf2, n_patc) if len(pmf2) > 1 else np.array([1.0])
        L = 1
        while L < len(f1) + len(f2) - 1:
            L <<= 1
        df = np.fft.irfft(np.fft.rfft(f1, n=L) * np.fft.rfft(f2, n=L), n=L)[: len(d)]
        max_fft_diff = max(max_fft_diff, float(np.max(np.abs(d - df))))
    return dists, max_fft_diff


def tail_prob(dist: np.ndarray, thr: int) -> float:
    """Exact P(S > thr)."""
    if thr + 1 >= len(dist):
        return 0.0
    return float(np.sum(dist[thr + 1 :]))


def min_threshold_for_alpha(dists_list: list[dict[str, np.ndarray]], alpha_per_stat: float) -> dict[str, int]:
    """Minimal integer t_k such that max_s P_s(S_k > t_k) <= alpha_per_stat."""
    out = {}
    for k in F8_STATS:
        max_len = max(len(d[k]) for d in dists_list)
        for t in range(max_len):
            worst = max(tail_prob(d[k], t) for d in dists_list)
            if worst <= alpha_per_stat:
                out[k] = t
                break
    return out


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> list[float]:
    p = k / n
    den = 1.0 + z * z / n
    c = (p + z * z / (2.0 * n)) / den
    h = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def mc_f8_oc(p_pat: np.ndarray, p_patc: np.ndarray,
             mat_pat: np.ndarray, mat_patc: np.ndarray,
             thr_dns: np.ndarray, thr_adv: np.ndarray,
             n_trials: int = 200_000, seed: int = 20261208,
             n_pat: int = 512, n_patc: int = 1024) -> dict:
    """Independent vectorized multinomial Monte Carlo for joint F8 OC."""
    rng = np.random.default_rng(seed)
    p1 = p_pat / p_pat.sum()
    p2 = p_patc / p_patc.sum()
    batch = 50_000
    dns_hits = 0
    adv_hits = 0
    per_stat_dns = np.zeros(6, dtype=np.int64)
    per_stat_adv = np.zeros(6, dtype=np.int64)
    done = 0
    while done < n_trials:
        m = min(batch, n_trials - done)
        c1 = rng.multinomial(n_pat, p1, size=m)
        c2 = rng.multinomial(n_patc, p2, size=m)
        stats = c1 @ mat_pat + c2 @ mat_patc  # (m, 6)
        ex_d = stats > thr_dns[None, :]
        ex_a = stats > thr_adv[None, :]
        dns_hits += int(np.any(ex_d, axis=1).sum())
        adv_hits += int(np.any(ex_a, axis=1).sum())
        per_stat_dns += ex_d.sum(axis=0)
        per_stat_adv += ex_a.sum(axis=0)
        done += m
    return {
        "n_trials": n_trials,
        "p_do_not_start": dns_hits / n_trials,
        "p_do_not_start_ci95": wilson_ci(dns_hits, n_trials),
        "hits_do_not_start": dns_hits,
        "p_other_placement_advised": adv_hits / n_trials,
        "p_other_placement_advised_ci95": wilson_ci(adv_hits, n_trials),
        "hits_other_placement_advised": adv_hits,
        "per_stat_dns_mc": {F8_STATS[i]: per_stat_dns[i] / n_trials for i in range(6)},
        "per_stat_adv_mc": {F8_STATS[i]: per_stat_adv[i] / n_trials for i in range(6)},
    }


def main():
    t0 = time.time()
    with open(DRAFT_PATH, "r", encoding="utf-8") as fh:
        draft = json.load(fh)
    with open(os.path.join(PROBE_DIR, "probe_manifest.json"), "r", encoding="utf-8") as fh:
        pman = json.load(fh)

    pat_path = os.path.join(PROBE_DIR, "PRB_PAT.qasm")
    patc_path = os.path.join(PROBE_DIR, "PRB_PATC.qasm")
    sha_pat = sha256_file(pat_path)
    sha_patc = sha256_file(patc_path)

    pins = draft["pins"]
    pin_pat = pins["w15_campaign_v4_3/USER_PACKAGE/guide/probe_circuits/PRB_PAT.qasm"]
    pin_patc = pins["w15_campaign_v4_3/USER_PACKAGE/guide/probe_circuits/PRB_PATC.qasm"]
    man_map = {c["id"]: c["sha256"] for c in pman["circuits"]}

    assert sha_pat == pin_pat == man_map["PRB_PAT"], "PRB_PAT sha256 mismatch!"
    assert sha_patc == pin_patc == man_map["PRB_PATC"], "PRB_PATC sha256 mismatch!"

    ops_pat = parse_1q_probe_qasm(pat_path)
    ops_patc = parse_1q_probe_qasm(patc_path)

    # Verify noiseless structure & patterns
    p0_pat, off0_pat = simulate_1q_kraus(ops_pat, e1=0.0, e_ro=0.0, T1=None, T2=None)
    p0_patc, off0_patc = simulate_1q_kraus(ops_patc, e1=0.0, e_ro=0.0, T1=None, T2=None)
    r_pat = int(np.argmax(p0_pat))
    r_patc = int(np.argmax(p0_patc))
    bits_pat = "".join(str((r_pat >> i) & 1) for i in range(8))
    bits_patc = "".join(str((r_patc >> i) & 1) for i in range(8))
    assert abs(p0_pat[r_pat] - 1.0) < 1e-15 and bits_pat == "10000111", f"Bad PRB_PAT noiseless: {bits_pat}"
    assert abs(p0_patc[r_patc] - 1.0) < 1e-15 and bits_patc == "01111000", f"Bad PRB_PATC noiseless: {bits_patc}"

    tab_pat = per_record_stats(bits_pat)
    tab_patc = per_record_stats(bits_patc)
    mat_pat = np.stack([tab_pat[k] for k in F8_STATS], axis=1)
    mat_patc = np.stack([tab_patc[k] for k in F8_STATS], axis=1)

    pr = draft["operator_chain"]["probe_rules"]
    reg_thr_dns = pr["thresholds"]["F8_do_not_start_counts"]
    reg_thr_adv = pr["thresholds"]["F8_other_placement_counts"]
    thr_dns_vec = np.array([reg_thr_dns[k] for k in F8_STATS], dtype=np.int64)
    thr_adv_vec = np.array([reg_thr_adv[k] for k in F8_STATS], dtype=np.int64)

    # Define SPEC + corner + boundary + out-of-region scenarios
    scenarios = {
        # SPEC named settings
        "K-good":           dict(e1=2.0e-4, e_ro=0.010,  T1=300e-6,     T2=200e-6,     t_meas=0.6e-6, t_ff=0.6e-6),
        "K-median":         dict(e1=2.5e-4, e_ro=0.015,  T1=265e-6,     T2=136e-6,     t_meas=0.6e-6, t_ff=0.6e-6),
        "K-layered":        dict(e1=2.5e-4, e_ro=0.015,  T1=265e-6,     T2=136e-6,     t_meas=0.6e-6, t_ff=0.6e-6),
        "K-slow":           dict(e1=2.5e-4, e_ro=0.015,  T1=265e-6,     T2=136e-6,     t_meas=1.6e-6, t_ff=2.0e-6),
        "K-median-x1.5":    dict(e1=3.75e-4, e_ro=0.0225, T1=265e-6/1.5, T2=136e-6/1.5, t_meas=0.6e-6, t_ff=0.6e-6),
        "K-mcm3":           dict(e1=2.5e-4, e_ro=0.030,  T1=265e-6,     T2=136e-6,     t_meas=0.6e-6, t_ff=0.6e-6),
        "K-mcm5":           dict(e1=2.5e-4, e_ro=0.050,  T1=265e-6,     T2=136e-6,     t_meas=0.6e-6, t_ff=0.6e-6),
        # Floored sim_region corners (e_ro=0.05, T1=176.6us, T2=90.6us, e1=3.75e-4)
        "sim_corner":       dict(e1=3.75e-4, e_ro=0.050, T1=176.6e-6,   T2=90.6e-6,    t_meas=0.6e-6, t_ff=0.6e-6),
        "sim_corner_slow":  dict(e1=3.75e-4, e_ro=0.050, T1=176.6e-6,   T2=90.6e-6,    t_meas=1.6e-6, t_ff=2.0e-6),
        # Floored control-filter corners (e_ro=0.03, T1=176.6us, T2=90.6us, e1=3.75e-4)
        "ctrl_corner":      dict(e1=3.75e-4, e_ro=0.030, T1=176.6e-6,   T2=90.6e-6,    t_meas=0.6e-6, t_ff=0.6e-6),
        "ctrl_corner_slow": dict(e1=3.75e-4, e_ro=0.030, T1=176.6e-6,   T2=90.6e-6,    t_meas=1.6e-6, t_ff=2.0e-6),
        # Upper-T1 boundary of sim_region & ctrl_region (independent check for pooled_0 / fresh_0!)
        "sim_corner_infT1":  dict(e1=3.75e-4, e_ro=0.050, T1=None,      T2=None,       t_meas=0.6e-6, t_ff=0.6e-6),
        "ctrl_corner_infT1": dict(e1=3.75e-4, e_ro=0.030, T1=None,      T2=None,       t_meas=0.6e-6, t_ff=0.6e-6),
        # Out-of-region power test cases
        "out_ero070_med":      dict(e1=2.5e-4,  e_ro=0.070, T1=265e-6,   T2=136e-6,   t_meas=0.6e-6, t_ff=0.6e-6),
        "out_ero070_corner":   dict(e1=3.75e-4, e_ro=0.070, T1=176.6e-6, T2=90.6e-6,  t_meas=0.6e-6, t_ff=0.6e-6),
        "out_rfail10_med":     dict(e1=2.5e-4,  e_ro=0.015, T1=265e-6,   T2=136e-6,   t_meas=0.6e-6, t_ff=0.6e-6, p_reset_fail=0.10),
        "out_rfail10_q1_med":  dict(e1=2.5e-4,  e_ro=0.015, T1=265e-6,   T2=136e-6,   t_meas=0.6e-6, t_ff=0.6e-6, q1=0.10),
        "out_rfail10_corner":  dict(e1=3.75e-4, e_ro=0.050, T1=176.6e-6, T2=90.6e-6,  t_meas=0.6e-6, t_ff=0.6e-6, p_reset_fail=0.10),
    }

    dns_corner_names = ["K-good", "K-median", "K-layered", "K-slow", "K-median-x1.5",
                        "K-mcm3", "K-mcm5", "sim_corner", "sim_corner_slow"]
    adv_corner_names = ["K-good", "K-median", "K-layered", "K-slow", "K-median-x1.5",
                        "K-mcm3", "ctrl_corner", "ctrl_corner_slow"]
    mc_scenarios = [
        "K-median", "K-layered", "K-median-x1.5",
        "sim_corner", "sim_corner_slow", "sim_corner_infT1",
        "ctrl_corner", "ctrl_corner_slow", "ctrl_corner_infT1",
        "out_ero070_med", "out_ero070_corner",
        "out_rfail10_med", "out_rfail10_q1_med", "out_rfail10_corner",
    ]

    all_dists = {}
    scen_results = {}
    max_markov_diff = 0.0
    max_offdiag_all = 0.0
    max_fft_diff_all = 0.0
    max_sum_err = 0.0

    for idx, (name, params) in enumerate(scenarios.items()):
        p_pat, off1 = simulate_1q_kraus(ops_pat, **params)
        p_patc, off2 = simulate_1q_kraus(ops_patc, **params)
        m_pat = simulate_1q_markov(ops_pat, **params)
        m_patc = simulate_1q_markov(ops_patc, **params)

        mdiff = max(float(np.max(np.abs(p_pat - m_pat))), float(np.max(np.abs(p_patc - m_patc))))
        max_markov_diff = max(max_markov_diff, mdiff)
        max_offdiag_all = max(max_offdiag_all, off1, off2)
        max_sum_err = max(max_sum_err, abs(float(p_pat.sum()) - 1.0), abs(float(p_patc.sum()) - 1.0))

        dists, fdiff = exact_f8_distributions(p_pat, p_patc, tab_pat, tab_patc)
        max_fft_diff_all = max(max_fft_diff_all, fdiff)
        all_dists[name] = dists

        tails_dns = {k: tail_prob(dists[k], reg_thr_dns[k]) for k in F8_STATS}
        tails_adv = {k: tail_prob(dists[k], reg_thr_adv[k]) for k in F8_STATS}
        ub_dns = sum(tails_dns.values())
        ub_adv = sum(tails_adv.values())

        row = {
            "params": params,
            "kraus_vs_markov_max_abs_diff": mdiff,
            "exact_vs_fft_max_abs_diff": fdiff,
            "tails_do_not_start": tails_dns,
            "union_bound_do_not_start": ub_dns,
            "tails_other_placement": tails_adv,
            "union_bound_other_placement": ub_adv,
        }
        if name in mc_scenarios:
            row["mc"] = mc_f8_oc(p_pat, p_patc, mat_pat, mat_patc, thr_dns_vec, thr_adv_vec,
                                 n_trials=200_000, seed=20261208 + idx)
        scen_results[name] = row

    # Independent threshold derivation at alpha = 0.01 (per-stat alpha/6)
    alpha_stat = 0.01 / 6.0
    derived_dns = min_threshold_for_alpha([all_dists[n] for n in dns_corner_names], alpha_stat)
    derived_adv = min_threshold_for_alpha([all_dists[n] for n in adv_corner_names], alpha_stat)
    # Also check if including infT1 changes ANY threshold!
    derived_dns_with_inf = min_threshold_for_alpha(
        [all_dists[n] for n in dns_corner_names + ["sim_corner_infT1"]], alpha_stat)
    derived_adv_with_inf = min_threshold_for_alpha(
        [all_dists[n] for n in adv_corner_names + ["ctrl_corner_infT1"]], alpha_stat)

    worst_ub_dns = max(scen_results[n]["union_bound_do_not_start"] for n in dns_corner_names)
    worst_ub_dns_scen = max(dns_corner_names, key=lambda n: scen_results[n]["union_bound_do_not_start"])
    worst_ub_adv = max(scen_results[n]["union_bound_other_placement"] for n in adv_corner_names)
    worst_ub_adv_scen = max(adv_corner_names, key=lambda n: scen_results[n]["union_bound_other_placement"])

    worst_ub_dns_incl_inf = max(scen_results[n]["union_bound_do_not_start"]
                                for n in dns_corner_names + ["sim_corner_infT1"])
    worst_ub_adv_incl_inf = max(scen_results[n]["union_bound_other_placement"]
                                for n in adv_corner_names + ["ctrl_corner_infT1"])

    reg_ub_dns = pr["F8_calibration"]["do_not_start_exact_union_bound_at_worst_corner"]
    reg_ub_adv = pr["F8_calibration"]["other_placement_exact_union_bound_at_worst_corner"]

    # Also cross-check against producer dmsim.BranchDM (read-only verification of SPEC correspondence)
    import sys
    sys.path.insert(0, "/Users/topamini/code/양자연구/research/r1_qasm_audit")
    import dmsim  # noqa: E402
    dmsim_diffs = {}
    for chk_name in ("K-median", "sim_corner", "sim_corner_slow"):
        p = scenarios[chk_name]
        nz = dmsim.Noise(e1=p["e1"], e2=0.0, e_ro=p["e_ro"], T1=p["T1"], T2=p["T2"],
                         t1q=32e-9, t2q=68e-9, t_meas=p["t_meas"], t_ff=p["t_ff"])
        for cid, ops_here in (("PRB_PAT", ops_pat), ("PRB_PATC", ops_patc)):
            # Convert our parsed ops to dmsim 5Q ops on qubit 0
            dm_ops = []
            for op in ops_here:
                if op[0] == "x":
                    dm_ops.append(("x", 0))
                elif op[0] == "measure":
                    b = op[1]
                    dm_ops.append(("measure", 0, ("ca", b) if b < 4 else ("cb", b - 4)))
                elif op[0] == "if":
                    b = op[1]
                    dm_ops.append(("if", ("ca", b) if b < 4 else ("cb", b - 4), [("x", 0)]))
            dm = dmsim.BranchDM(nz).run_ops(dm_ops).probs256()
            ours, _ = simulate_1q_kraus(ops_here, **p)
            dmsim_diffs[f"{chk_name}|{cid}"] = float(np.max(np.abs(dm - ours)))

    out = {
        "check": "C1_probe_f8_independent",
        "elapsed_s": round(time.time() - t0, 3),
        "circuits": {
            "PRB_PAT": {"sha256": sha_pat, "matches_pin_and_manifest": True, "noiseless_pattern": bits_pat, "n_ops": len(ops_pat)},
            "PRB_PATC": {"sha256": sha_patc, "matches_pin_and_manifest": True, "noiseless_pattern": bits_patc, "n_ops": len(ops_patc)},
        },
        "numerical_sanity": {
            "max_kraus_vs_markov_diff": max_markov_diff,
            "max_offdiag_rho": max_offdiag_all,
            "max_prob_sum_err": max_sum_err,
            "max_exact_vs_fft_conv_diff": max_fft_diff_all,
            "max_diff_vs_dmsim_BranchDM": max(dmsim_diffs.values()),
            "dmsim_diffs": dmsim_diffs,
        },
        "thresholds": {
            "registered_do_not_start": reg_thr_dns,
            "independent_do_not_start": derived_dns,
            "independent_do_not_start_incl_infT1": derived_dns_with_inf,
            "do_not_start_exact_match": derived_dns == reg_thr_dns,
            "do_not_start_exact_match_incl_infT1": derived_dns_with_inf == reg_thr_dns,
            "registered_other_placement": reg_thr_adv,
            "independent_other_placement": derived_adv,
            "independent_other_placement_incl_infT1": derived_adv_with_inf,
            "other_placement_exact_match": derived_adv == reg_thr_adv,
            "other_placement_exact_match_incl_infT1": derived_adv_with_inf == reg_thr_adv,
        },
        "union_bounds_comparison": {
            "registered_worst_dns_ub": reg_ub_dns,
            "independent_worst_dns_ub": worst_ub_dns,
            "independent_worst_dns_corner": worst_ub_dns_scen,
            "abs_diff_dns_ub": abs(worst_ub_dns - reg_ub_dns),
            "independent_worst_dns_ub_incl_infT1": worst_ub_dns_incl_inf,
            "all_sim_region_le_0p01": worst_ub_dns_incl_inf <= 0.01,
            "registered_worst_adv_ub": reg_ub_adv,
            "independent_worst_adv_ub": worst_ub_adv,
            "independent_worst_adv_corner": worst_ub_adv_scen,
            "abs_diff_adv_ub": abs(worst_ub_adv - reg_ub_adv),
            "independent_worst_adv_ub_incl_infT1": worst_ub_adv_incl_inf,
        },
        "scenarios": scen_results,
    }

    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, sort_keys=True)

    print("=== CHECK 1 SUMMARY ===")
    print("Circuit SHA256 & noiseless patterns verified: OK")
    print(f"Kraus vs Markov max diff : {max_markov_diff:.3e}")
    print(f"Exact vs FFT conv diff   : {max_fft_diff_all:.3e}")
    print(f"Ours vs dmsim.BranchDM   : {max(dmsim_diffs.values()):.3e}")
    print("DNS thresholds match     :", derived_dns == reg_thr_dns, derived_dns)
    print("DNS thresholds w/ infT1  :", derived_dns_with_inf == reg_thr_dns, derived_dns_with_inf)
    print("ADV thresholds match     :", derived_adv == reg_thr_adv, derived_adv)
    print("ADV thresholds w/ infT1  :", derived_adv_with_inf == reg_thr_adv, derived_adv_with_inf)
    print(f"Worst DNS UB (corners)   : {worst_ub_dns:.12f} ({worst_ub_dns_scen}) vs reg {reg_ub_dns:.12f} (diff {abs(worst_ub_dns-reg_ub_dns):.2e})")
    print(f"Worst DNS UB (incl infT1): {worst_ub_dns_incl_inf:.12f} (<=0.01: {worst_ub_dns_incl_inf <= 0.01})")
    print(f"Worst ADV UB (corners)   : {worst_ub_adv:.12f} ({worst_ub_adv_scen}) vs reg {reg_ub_adv:.12f} (diff {abs(worst_ub_adv-reg_ub_adv):.2e})")
    print(f"Worst ADV UB (incl infT1): {worst_ub_adv_incl_inf:.12f}")
    print("\nScenario table (Union Bound | MC P(DNS) | MC P(ADV)):")
    for name in scenarios:
        r = scen_results[name]
        mc = r.get("mc")
        if mc:
            print(f"  {name:20s}: UB_dns={r['union_bound_do_not_start']:.6f}  MC_dns={mc['p_do_not_start']:.6f} {mc['p_do_not_start_ci95']} | "
                  f"UB_adv={r['union_bound_other_placement']:.6f}  MC_adv={mc['p_other_placement_advised']:.6f}")
        else:
            print(f"  {name:20s}: UB_dns={r['union_bound_do_not_start']:.6f}  | UB_adv={r['union_bound_other_placement']:.6f}")


if __name__ == "__main__":
    main()
