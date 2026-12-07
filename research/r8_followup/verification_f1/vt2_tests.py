# V-F1 / RE-T 검증 2: 측정 데이터 검정(독립 구현).
# 사용: python -I vt2_tests.py <out.json> <c5.json> <c6.json> <result6.json> <B_perm> <T_null> [control.json ...]
import sys, os, json, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vf1_lib import (load_counts, parse_main, parse_visual, counts_grid, decode_bitarray, g_stat,
                     perm_test_G, double_center, pair_logE)
from scipy.stats import binom, chi2

out_path, c5p, c6p, r6p = sys.argv[1:5]
B_PERM = int(sys.argv[5]); T_NULL = int(sys.argv[6]); controls = sys.argv[7:]
rng = np.random.default_rng(71207)
res = {}


def line_law(M, s):
    m = np.zeros((M, M)); u = np.arange(M); m[u, (s * u) % M] = 1.0 / M; return m


def ridge_law(M, k):  # 저자의 u + k v = 0
    m = np.zeros((M, M)); v = np.arange(M); m[(-k * v) % M, v] = 1.0 / M; return m


def em_eta(g, sig, eta_fix=None, iters=3000):
    """Q = eta*sig + (1-eta)*pa x pb, pa, pb 자유. eta_fix가 있으면 고정하고 주변분포만 적합."""
    N = g.sum(); pa = g.sum(1) / N; pb = g.sum(0) / N
    eta = 0.01 if eta_fix is None else eta_fix
    for _ in range(iters):
        bg = np.outer(pa, pb)
        den = eta * sig + (1 - eta) * bg
        r = np.where(den > 0, eta * sig / np.where(den > 0, den, 1), 0)
        if eta_fix is None:
            eta_new = float(np.sum(g * r) / N)
        else:
            eta_new = eta_fix
        w = g * (1 - r)
        pa = w.sum(1) / w.sum(); pb = w.sum(0) / w.sum()
        if eta_fix is None and abs(eta_new - eta) < 1e-12:
            eta = eta_new; break
        eta = eta_new
    Q = eta * sig + (1 - eta) * np.outer(pa, pb)
    m = g > 0
    return eta, float(np.sum(g[m] * np.log(Q[m])))


def eta_upper(g, sig, crit=2.705543):  # 단측 95 % 프로파일 우도 상한
    eh, lh = em_eta(g, sig)
    lo, hi = eh, min(1.0, eh + 0.05)
    while 2 * (lh - em_eta(g, sig, hi)[1]) < crit:
        hi = min(1.0, hi + 0.05)
        if hi >= 1.0: break
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if 2 * (lh - em_eta(g, sig, mid, iters=1500)[1]) < crit: lo = mid
        else: hi = mid
    return eh, hi, lh


def stat_family(M, laws):
    return [double_center(np.log(0.5 * m + 0.5 / (M * M))) for m in laws]


def rule_s_like(g, laws, alpha_total=1e-6, split_idx=None, rng=None):
    """규칙 S식: 쌍 검정(키당 K-1개, alpha1 = 1e-6/(K-1)) + 단일 성분 보편 추론 독립성 e-값."""
    M = g.shape[0]; K = len(laws)
    F = stat_family(M, laws)
    thr = math.log((K - 1) / alpha_total)
    L = np.full((K, K), np.inf)
    for j in range(K):
        for i in range(K):
            if i != j: L[j, i] = pair_logE(g, F[j], F[i])
    minrow = L.min(1)
    passing = [j for j in range(K) if minrow[j] >= thr]
    # 독립성: D0/D1 분할
    if split_idx is None:  # 샷 순서 없음: 시드 고정 무작위 분할
        shots = np.repeat(np.arange(M * M), g.ravel())
        perm = rng.permutation(len(shots)); d0 = shots[perm[: len(shots) // 4]]; d1 = shots[perm[len(shots) // 4:]]
    else:
        d0, d1 = split_idx
    g0 = np.bincount(d0, minlength=M * M).reshape(M, M); g1 = np.bincount(d1, minlength=M * M).reshape(M, M)
    pa0 = (g0.sum(1) + 1) / (g0.sum() + M); pb0 = (g0.sum(0) + 1) / (g0.sum() + M)
    best = None
    for j, m in enumerate(laws):
        e, _ = em_eta(g0, m, iters=400)
        bg = np.outer(pa0, pb0)
        Qh = 0.99 * (e * m + (1 - e) * bg) + 0.01 / (M * M)
        ll = float(np.sum(g0 * np.log(Qh)))
        if best is None or ll > best[0]: best = (ll, j, e, Qh)
    _, j0, e0, Qh = best
    n1 = g1.sum(); pa1 = g1.sum(1) / n1; pb1 = g1.sum(0) / n1
    m1 = g1 > 0
    logEI = float(np.sum(g1[m1] * np.log(Qh[m1])) - np.sum(g1[m1] * np.log(np.outer(pa1, pb1)[m1])))
    cert = (len(passing) == 1) and (logEI >= math.log(1 / alpha_total))
    return dict(threshold=thr, best_key=int(np.argmax(minrow)), best_min_logE=float(minrow.max()),
                max_pair_logE=float(L[np.isfinite(L)].max()), passing=passing, logE_I=logEI,
                D0_fit_key=int(j0), D0_fit_eta=float(e0), certified=(passing[0] if cert else None), _L=L)


def top100_keys(g, M, tie="random", rng=None, order=None):
    """홀수 b 셀을 계수 순으로 100개. tie: 'random' 또는 'given'(order 배열 순서 = 안정 정렬)."""
    a, b = np.nonzero(np.ones((M, M)))
    sel = b % 2 == 1
    a, b = a[sel], b[sel]
    c = g[a, b].astype(float)
    if tie == "random":
        key = c + rng.random(len(c)) * 0.5
        idx = np.argsort(-key, kind="stable")[:100]
    else:
        pos = order[a, b]
        idx = np.lexsort((pos, -c))[:100]
    ks = (-a[idx] * np.array([pow(int(x), -1, M) for x in b[idx]])) % M
    return ks


def null_pass_uniform(M, N, claimed, T, rng, chunk=500):
    cells = np.array([(a, b) for a in range(M) for b in range(M) if b % 2 == 1])
    kdec = np.array([(-a * pow(int(b), -1, M)) % M for a, b in cells])
    flat = cells[:, 0] * M + cells[:, 1]
    hits = 0; per_key = np.zeros(M); nd = []
    done = 0
    while done < T:
        t = min(chunk, T - done)
        X = rng.multinomial(N, np.full(M * M, 1.0 / (M * M)), size=t)[:, flat].astype(float)
        X += rng.random(X.shape) * 0.5  # 무작위 동률 처리
        top = np.argpartition(-X, 100, axis=1)[:, :100]
        K = kdec[top]
        pres = np.zeros((t, M), dtype=bool)
        np.put_along_axis(pres, K, True, axis=1)
        hits += pres[:, claimed].sum(); per_key += pres.sum(0); nd += list(pres.sum(1))
        done += t
    return hits / T, (per_key / T).min(), (per_key / T).max(), float(np.mean(nd))


def null_pass_perm(g, M, claimed, T, rng):
    a_list = np.repeat(np.arange(M), g.sum(1)); b_list = np.repeat(np.arange(M), g.sum(0))
    hits = 0
    for _ in range(T):
        h = np.bincount(a_list * M + rng.permutation(b_list), minlength=M * M).reshape(M, M)
        ks = top100_keys(h, M, "random", rng)
        hits += claimed in set(ks.tolist())
    return hits / T


for tag, path, n, s_comp, claimed in [("5bit", c5p, 5, 23, 7), ("6bit", c6p, 6, 42, 42)]:
    M = 1 << n
    counts, meta = load_counts(path)
    g = counts_grid(counts, n)
    N = int(g.sum())
    r = {}
    # (a) 독립성
    G0, p, Gm, G99 = perm_test_G(g, B_PERM, rng)
    df = (M - 1) ** 2
    r["G_obs"] = G0; r["perm_p"] = p; r["perm_mean"] = Gm; r["perm_q99"] = G99; r["chi2_asym_p_df"] = [float(chi2.sf(G0, df)), df]
    # 직선 표적 검정: max_s (O_s - E_s)/sqrt(E_s), 주변분포 곱 기대, 순열 보정
    def line_T(h):
        pa = h.sum(1) / h.sum(); pb = h.sum(0) / h.sum(); u = np.arange(M)
        vals = []
        for s in range(M):
            O = h[u, (s * u) % M].sum(); E = h.sum() * np.sum(pa[u] * pb[(s * u) % M])
            vals.append((O - E) / math.sqrt(E))
        return max(vals), vals
    T0, vals0 = line_T(g)
    a_list = np.repeat(np.arange(M), g.sum(1)); b_list = np.repeat(np.arange(M), g.sum(0))
    Tn = []
    for _ in range(min(B_PERM, 5000)):
        h = np.bincount(a_list * M + rng.permutation(b_list), minlength=M * M).reshape(M, M)
        Tn.append(line_T(h)[0])
    r["line_maxZ"] = T0; r["line_maxZ_argmax_s"] = int(np.argmax(vals0)); r["line_maxZ_perm_p"] = (1 + np.sum(np.array(Tn) >= T0)) / (1 + len(Tn))
    r["line_Z_compiled"] = vals0[s_comp]; r["line_Z_claimed_s"] = vals0[claimed]
    # (c) 컴파일 지지집합 비율
    u = np.arange(M)
    O = int(g[u, (s_comp * u) % M].sum())
    r["on_compiled_support"] = O; r["frac"] = O / N; r["binom_p_greater"] = float(binom.sf(O - 1, N, 1.0 / M))
    # 신호 비율 (EM, 주변분포 자유) + 프로파일 상한
    eh, eu, _ = eta_upper(g, line_law(M, s_comp))
    r["eta_hat_compiled"] = eh; r["eta_up95_compiled"] = eu
    if claimed != s_comp:
        eh2, eu2, _ = eta_upper(g, line_law(M, claimed)); r["eta_hat_line_claimed"] = eh2; r["eta_up95_line_claimed"] = eu2
    # (b) 규칙 S식 인증, 틀 A(직선) / 틀 B(저자 ridge)
    split = None
    if tag == "6bit":
        vals, nb, _ = decode_bitarray(r6p)
        cells = []
        for v in vals:
            key = format(int(v), "0%db" % nb); a_, b_ = parse_main(key, n); cells.append(a_ * M + b_)
        cells = np.array(cells); t = np.arange(len(cells))
        assert np.array_equal(np.bincount(cells, minlength=M * M).reshape(M, M), g)
        split = (cells[t % 8 < 2], cells[t % 8 >= 2])
    for frame, laws, ck in [("A_line", [line_law(M, s) for s in range(M)], [claimed, s_comp]),
                            ("B_ridge", [ridge_law(M, k) for k in range(M)], [claimed, (-pow(s_comp, -1, M)) % M if s_comp % 2 else None])]:
        rr = rule_s_like(g, laws, split_idx=split, rng=np.random.default_rng(20261207))
        L = rr.pop("_L")
        rr["claimed_pass_count"] = int(np.sum(L[claimed][np.arange(M) != claimed] >= rr["threshold"]))
        rr["claimed_min_logE"] = float(L[claimed][np.arange(M) != claimed].min())
        r["ruleS_" + frame] = rr
    # (d) top-100
    order = np.full((M, M), 10 ** 9)
    for i, k in enumerate(counts.keys()):
        a_, b_ = parse_main(k, n); order[a_, b_] = min(order[a_, b_], i)
    ks_given = top100_keys(g, M, "given", order=order)
    r["top100_distinct_keys_author_order"] = int(len(set(ks_given.tolist())))
    r["top100_claimed_multiplicity_author_order"] = int(np.sum(ks_given == claimed))
    allk = 0; dk = []
    for _ in range(500):
        ks = top100_keys(g, M, "random", rng); dk.append(len(set(ks.tolist()))); allk += (len(set(ks.tolist())) == M)
    r["top100_distinct_keys_random_ties_min_max"] = [int(min(dk)), int(max(dk))]
    pu, pmin, pmax, nd = null_pass_uniform(M, N, claimed, T_NULL, rng)
    r["null_uniform_pass_claimed"] = pu; r["null_uniform_pass_key_min_max"] = [pmin, pmax]; r["null_uniform_mean_distinct"] = nd
    r["null_perm_pass_claimed"] = null_pass_perm(g, M, claimed, max(1000, T_NULL // 10), rng)
    # 복원 k 히스토그램 (홀수 b, 주 파싱 / 시각화 파싱)
    for nm, parser in [("hist_main", parse_main), ("hist_visual", parse_visual)]:
        gg = counts_grid(counts, n, parser); hst = np.zeros(M, dtype=int)
        for a_ in range(M):
            for b_ in range(1, M, 2):
                hst[(-a_ * pow(b_, -1, M)) % M] += gg[a_, b_]
        order_k = np.argsort(-hst, kind="stable")
        r[nm] = dict(top5=[[int(k), int(hst[k])] for k in order_k[:5]], claimed_count=int(hst[claimed]),
                     claimed_rank=int(1 + np.sum(hst > hst[claimed])))
    r["odd_b_fraction"] = float(g[:, 1::2].sum() / N)
    r["odd_b_binom_two_sided_p"] = float(min(1.0, 2 * min(binom.cdf(g[:, 1::2].sum(), N, 0.5), binom.sf(g[:, 1::2].sum() - 1, N, 0.5))))
    res[tag] = r

# 합성 점검: 신호(η = 0.15, s = 23) 인증, 곱 법칙 비인증
M = 32
pa = np.random.default_rng(1).dirichlet(np.ones(M) * 20); pb = np.random.default_rng(2).dirichlet(np.ones(M) * 20)
syn = {}
for nm, law in [("signal_0.15", 0.15 * line_law(M, 23) + 0.85 * np.outer(pa, pb)), ("product", np.outer(pa, pb))]:
    gs = rng.multinomial(16384, law.ravel()).reshape(M, M)
    rr = rule_s_like(gs, [line_law(M, s) for s in range(M)], rng=np.random.default_rng(5)); rr.pop("_L")
    syn[nm] = dict(certified=rr["certified"], logE_I=rr["logE_I"], best_key=rr["best_key"], best_min_logE=rr["best_min_logE"])
res["synthetic_check"] = syn

# 저자 대조 실행
ctl = {}
for p in controls:
    counts, meta = load_counts(p)
    g = counts_grid(counts, 5)
    order = np.full((32, 32), 10 ** 9)
    for i, k in enumerate(counts.keys()):
        a_, b_ = parse_main(k, 5); order[a_, b_] = min(order[a_, b_], i)
    ks = top100_keys(g, 32, "given", order=order)
    G0, pp, _, _ = perm_test_G(g, 2000, rng)
    ctl[os.path.basename(p)] = dict(experiment=meta.get("experiment"), backend=meta.get("backend"), shots=int(g.sum()),
                                    k7_in_top100=bool(7 in set(ks.tolist())), k7_mult=int(np.sum(ks == 7)),
                                    distinct=int(len(set(ks.tolist()))), perm_G_p=pp)
res["controls"] = ctl
json.dump(res, open(out_path, "w"), indent=1, default=float)
print(json.dumps(res, indent=1, default=float))
