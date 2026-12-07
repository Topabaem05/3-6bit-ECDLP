# RE-L step 3: exact noiseless output law of the published circuit structures (own re-implementation of the
# mathematics, nothing from the external repository is imported or executed), and the behaviour of the
# published post-processing on it.
# Circuit (as read from the source text): |j0>|k0> uniform over [0,M)^2, point/acc register <- (j0 + d*k0) mod n
# (group-index encoding), measure it (r), apply T (x) T to the counting registers, measure (j, k).
#   T = inverse QFT (dense / permutation / ripple / coordinate after index translation)
#   T = semiclassical truncated inverse QFT with max_corrections = 1 and the solver's bit placement (semiclassical)
# Usage: python -I s3_ideal.py <out.json> [config ...]   (configs listed in CONFIGS below)
import sys, os, json, math, time
import numpy as np
import scipy.fft as sfft

CONFIGS = {
    # name: (structure, n, d, t, shots list)
    "ch4_dense":    ("qft", 7, 6, 4, [8192]),
    "ch4_semicl":   ("semi", 7, 6, 4, [256]),
    "ch6_dense":    ("qft", 31, 18, 6, [8, 8192]),
    "ch6_semicl":   ("semi", 31, 18, 6, [256]),
    "ch7_semicl":   ("semi", 79, 56, 8, [256]),
    "ch8_perm":     ("qft", 139, 103, 9, [8192]),
    "ch9_perm":     ("qft", 313, 135, 10, [8192]),
    "ch10_perm":    ("qft", 547, 165, 11, [1024]),
    # ripple layout: t = n_bits, M = 2^t < 2n (exact for the 4-bit ripple configuration, and for ripple-shaped
    # registers on the other challenge orders, to show the trend toward 16/17-bit)
    "rip_n7":       ("qft", 7, 6, 3, []),
    "rip_n31":      ("qft", 31, 18, 5, []),
    "rip_n79":      ("qft", 79, 56, 7, []),
    "rip_n139":     ("qft", 139, 103, 8, []),
    "rip_n313":     ("qft", 313, 135, 9, []),
    "rip_n547":     ("qft", 547, 165, 10, []),
    "rip_n1093":    ("qft", 1093, 756, 11, []),
}


def semiclassical_T(t, max_corr=1):
    """Deferred-measurement unitary of the solver's semiclassical register (qubit b <-> bit b of the index)."""
    M = 1 << t
    U = np.eye(M, dtype=complex)
    idx = np.arange(M)
    bit = lambda b: (idx >> b) & 1
    H1 = np.array([[1, 1], [1, -1]]) / math.sqrt(2)
    def apply_H(U, b):
        V = U.copy()
        lo = bit(b) == 0
        i0 = idx[lo]; i1 = i0 | (1 << b)
        V[i0, :] = (U[i0, :] + U[i1, :]) / math.sqrt(2)
        V[i1, :] = (U[i0, :] - U[i1, :]) / math.sqrt(2)
        return V
    for step in range(t):
        b = t - 1 - step
        start = max(0, step - max_corr) if max_corr is not None else 0
        for prev in range(start, step):
            bp = t - 1 - prev
            ang = -math.pi / (2 ** (bp - b))
            ph = np.where((bit(bp) == 1) & (bit(b) == 1), np.exp(1j * ang), 1.0)
            U = ph[:, None] * U
        U = apply_H(U, b)
    return U   # rows: output index j, cols: input j0


def bitrev(x, t):
    y = np.zeros_like(x)
    for b in range(t):
        y |= ((x >> b) & 1) << (t - 1 - b)
    return y


def run_config(name, structure, n, d, t, shots, seed=20261207):
    t0 = time.time()
    M = 1 << t
    J, K = np.meshgrid(np.arange(M), np.arange(M), indexing="ij")
    Fmap = (J + d * K) % n                     # pre-QFT point index; also the direct-hit map on (j, k)
    Km = K % n
    Jm = J % n
    kz = Km == 0
    inv = np.zeros(n, dtype=np.int64)
    inv[1:] = [pow(int(x), -1, n) for x in range(1, n)]
    invK = inv[Km]
    # standard Shor estimator (what a correct post-processing would use): l_j = round(j n / M), l_k = round(k n / M)
    def std_mask(JJ, KK):
        lj = np.rint(JJ * n / M).astype(np.int64) % n
        lk = np.rint(KK * n / M).astype(np.int64) % n
        dh = (lk * inv[lj]) % n
        return (lj != 0) & (dh == d)
    m_std = std_mask(J, K)
    m_std_rev = std_mask(bitrev(J, t), bitrev(K, t)) if structure == "semi" else None
    Tm = semiclassical_T(t) if structure == "semi" else None
    keep_full = M * M * n <= 6_000_000 and any(S <= 64 for S in shots)
    full = np.zeros((n, M, M)) if keep_full else None
    Pr = np.zeros(n)
    Pmarg = np.zeros((M, M))
    H_jkr = 0.0
    p_dir = 0.0
    p_std = 0.0
    p_std_rev = 0.0
    pi_c = np.zeros(n)
    pair_sq = 0.0      # sum_{r,s} [(sum_kappa W)^2 - sum_kappa W^2]
    for r in range(n):
        X = (Fmap == r).astype(float)
        if structure == "semi":
            A = Tm @ X @ Tm.T / M
        else:
            A = sfft.fft2(X, workers=-1) / (M * M)
        P = A.real ** 2 + A.imag ** 2
        if keep_full:
            full[r] = P
        Pr[r] = P.sum()
        Pmarg += P
        nz = P > 0
        H_jkr -= float(np.sum(P[nz] * np.log(P[nz])))
        hit = (Fmap == r) & ~kz
        p_dir += float(P[hit].sum())
        p_std += float(P[m_std].sum())
        if m_std_rev is not None:
            p_std_rev += float(P[m_std_rev].sum())
        c = ((r - Jm) % n * invK) % n
        pi_c += np.bincount(c[~kz], weights=P[~kz], minlength=n)
        if any(S > 1 for S in shots) and n <= 600:
            W = np.bincount((Fmap * n + Km).ravel(), weights=P.ravel(), minlength=n * n).reshape(n, n)
            pair_sq += float(np.sum(W.sum(axis=1) ** 2) - np.sum(W ** 2))
    H_r = -float(np.sum(Pr[Pr > 0] * np.log(Pr[Pr > 0])))
    H_jk = -float(np.sum(Pmarg[Pmarg > 0] * np.log(Pmarg[Pmarg > 0])))
    MI = H_r + H_jk - H_jkr
    rec = dict(name=name, structure=structure, n=n, d=d, t=t, M=M, total_prob=float(Pr.sum()),
               p_direct_hit_per_shot=p_dir, n_times_p_direct=p_dir * n,
               p_std_estimator_per_shot=p_std, p_std_estimator_bitreversed=(p_std_rev if structure == "semi" else None),
               mutual_info_r_vs_jk_nats=MI, H_r_nats=H_r, log_n=math.log(n),
               candidate_pi_d_times_n=float(pi_c[d] / pi_c.sum() * n), candidate_pi_max_times_n=float(pi_c.max() / pi_c.sum() * n),
               candidate_rank_of_d=int(np.sum(pi_c > pi_c[d]) + 1), shots={})
    rng = np.random.default_rng(seed)
    for S in shots:
        e = dict(expected_direct_hits=S * p_dir, P_success_direct_only=-math.expm1(S * math.log1p(-p_dir)))
        if n <= 600:
            e["expected_pair_hits_all_pairs"] = S * (S - 1) / 2 * pair_sq   # includes pairs with dk = 0? no: see note
        if keep_full and S <= 64:
            flat = full.reshape(-1) / full.sum()
            T = 400_000
            draws = rng.choice(flat.size, size=(T, S), p=flat)
            rr, rem = np.divmod(draws, M * M)
            jj, kk = np.divmod(rem, M)
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from lib_lelli import success_from_shots
            succ, nd = success_from_shots(jj % n, kk % n, rr, n, d, "direct+pairs")
            e["P_success_code_MC"] = float(succ.mean())
            e["MC_trials"] = T
            e["MC_se"] = math.sqrt(succ.mean() * (1 - succ.mean()) / T)
            # brief.md 'mode' procedure on ideal shots (unverified direct candidates, random tie-break)
            c = np.where(kk % n != 0, ((rr - jj % n) % n * inv[kk % n]) % n, -1)
            wins = 0.0
            for row in c[:20000]:
                v = row[row >= 0]
                if v.size == 0:
                    continue
                cnt = np.bincount(v, minlength=n)
                mx = cnt.max()
                if cnt[d] == mx:
                    wins += 1.0 / np.count_nonzero(cnt == mx)
            e["P_mode_procedure_returns_d"] = wins / 20000
        else:
            e["P_success_poisson_approx"] = -math.expm1(-(S * p_dir + e.get("expected_pair_hits_all_pairs", 0.0)))
        rec["shots"][str(S)] = e
    rec["seconds"] = time.time() - t0
    return rec


if __name__ == "__main__":
    out_path = sys.argv[1]
    names = sys.argv[2:] or list(CONFIGS)
    res = json.load(open(out_path)) if os.path.exists(out_path) else {}
    for nm in names:
        st, n, d, t, shots = CONFIGS[nm]
        rec = run_config(nm, st, n, d, t, shots)
        res[nm] = rec
        json.dump(res, open(out_path, "w"), indent=1)
        print(f'{nm:12s} n={n:5d} M={1 << t:5d} sum={rec["total_prob"]:.12f} n*p_dir={rec["n_times_p_direct"]:.5f} '
              f'p_std={rec["p_std_estimator_per_shot"]:.4f} p_std_rev={rec["p_std_estimator_bitreversed"]} '
              f'I(r;jk)={rec["mutual_info_r_vs_jk_nats"]:.2e} pi_d*n={rec["candidate_pi_d_times_n"]:.3f} '
              f'shots={json.dumps(rec["shots"])} [{rec["seconds"]:.1f}s]', flush=True)
