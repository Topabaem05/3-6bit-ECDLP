# V-F1 / FR-S 검증: alpha 배분표, 규칙 C 필요 적중 수, 순위 p-값 표, 이중 중심화 보조정리,
# 정리 1(쌍 검정, Ville)의 느슨한 alpha 수치 점검(r = 13, 17; 직접 구현), KAT 조건, 'EC 검증 적중' 귀무 통과율.
# 사용: python -I vs1_stats.py <out.json> <T_trials>
import sys, json, math
import numpy as np
from scipy.stats import poisson, binom

out_p, T = sys.argv[1], int(sys.argv[2])
rng = np.random.default_rng(91207)
res = {}

# 1. alpha 배분
tab = {}
for r in [11, 13, 17, 19, 23, 29, 31]:
    a1 = 9e-7 / (r - 2)
    tab[r] = dict(keys=r - 1, ordered_pairs=(r - 1) * (r - 2), alpha1=a1, thr=math.log(1 / a1),
                  thr_increase=math.log(1 / a1) - math.log(1e7), thr_allocB=math.log(29 / 9e-7),
                  per_key_bound=max(1e-7, (r - 2) * a1), campaign_bound_allkeys=(r - 1) * 9e-7,
                  thr_campaign_1e-6=math.log((r - 1) * (r - 2) / 1e-6),
                  self_inverse_keys=[k for k in range(1, r) if (k * k) % r == 1])
res["alpha_table"] = tab

# 2. 규칙 C 필요 적중 수: log sum_k w (1+th)^h (1-th)^h2 >= log((|K|-1)/beta)
TH = np.geomspace(0.05, 0.95, 12)
def need(Kminus1, h2, beta=9e-7):
    thr = math.log(Kminus1 / beta)
    for h in range(0, 2000):
        v = np.log(np.mean((1 + TH) ** h * (1 - TH) ** h2))
        if v >= thr: return h, thr
rc = {}
for name, Km1 in [("r11", 9), ("r31", 29), ("n32497", 32495), ("n65173", 65171), ("n2^128", 2 ** 128 - 2)]:
    rc[name] = {str(h2): need(Km1, h2)[0] for h2 in [0, 1, 2, 5, 10, 20]}
    rc[name]["thr"] = need(Km1, 0)[1]
res["ruleC_needed_hits"] = rc

# 3. 'EC 검증 적중' 기준의 귀무(후보 균일) 통과율과 순위 p-값(Poisson)
ec = {}
for n, S in [(32497, 20000), (65173, 20000)]:
    lam = S / n
    ec[str(n)] = dict(P_hit_ge1=1 - (1 - 1 / n) ** S, poisson_tail={h: float(poisson.sf(h - 1, lam)) for h in range(1, 8)})
p8 = 1 - (30 / 31) ** 8
ec["n31_8cand"] = dict(per_run=p8, P_ge4_of_10=float(binom.sf(3, 10, p8)))
res["ec_hit_null"] = ec

# 4. 이중 중심화 보조정리 (M_a x M_b 일반)
mx = 0.0
for (Ma, Mb) in [(16, 16), (16, 32), (32, 32), (32, 16)]:
    for _ in range(100):
        f = rng.normal(size=(Ma, Mb)); h = f - f.mean(1, keepdims=True) - f.mean(0, keepdims=True) + f.mean()
        pa = rng.dirichlet(np.ones(Ma)); pb = rng.dirichlet(np.ones(Mb))
        lhs = pa @ h @ pb; rhs = (pa - 1 / Ma) @ h @ (pb - 1 / Mb)
        mx = max(mx, abs(lhs - rhs))
res["double_centering_max_err"] = mx


# 5. 정리 1 수치 점검: r = 13, 17의 이상 법칙 통계량, 경계 법칙에서 P(log E >= log(1/alpha)) <= alpha
def fejer(x, M):
    s = np.sin(np.pi * x)
    return np.where(np.abs(s) < 1e-12, 1.0, (np.sin(np.pi * M * x) / (M * np.where(np.abs(s) < 1e-12, 1, s))) ** 2)

def ideal(r, m):
    M = 1 << m; u = np.arange(M); k = np.arange(r)
    A = fejer(k[:, None] / r - u[None, :] / M, M)
    return np.array([((A.T @ fejer((k[:, None] * d % r) / r - u[None, :] / M, M)) / r).ravel() for d in range(1, r)])

val = {}
for r, m in [(13, 4), (17, 5)]:
    P = ideal(r, m); C = P.shape[1]; Ma = 1 << m
    F = []
    for p in P:
        f = np.log(0.5 * p + 0.5 / C).reshape(Ma, Ma)
        F.append((f - f.mean(1, keepdims=True) - f.mean(0, keepdims=True) + f.mean()).ravel())
    F = np.array(F)
    out = []
    for (d, j) in [(2, 3), (5, 8), (1, r - 1)]:
        fd, fj = F[d - 1], F[j - 1]
        b = np.max(fd - fj); Y = (fj - fd) / b       # 귀무 H0_{jd}: E[f_j - f_d] <= 0
        A_ = P[d - 1] @ (fj - fd); B_ = P[j - 1] @ (fj - fd)
        lam = B_ / (B_ - A_)                             # E_Q[f_j - f_d] = 0 정확
        Q = lam * P[d - 1] + (1 - lam) * P[j - 1]
        assert abs(Q @ (fj - fd)) < 1e-12
        for alpha in (0.1, 0.01):
            N = 1024; rej_fix = 0; rej_any = 0
            done = 0
            while done < T:
                t = min(2000, T - done)
                X = rng.choice(C, size=(t, N), p=Q / Q.sum())
                Yx = Y[X]                                  # (t, N)
                logM = np.cumsum(np.log1p(TH[None, None, :] * Yx[:, :, None]), axis=1)  # (t, N, K)
                logE = np.log(np.mean(np.exp(logM - logM.max(2, keepdims=True)), axis=2)) + logM.max(2)
                rej_fix += int(np.sum(logE[:, -1] >= math.log(1 / alpha)))
                rej_any += int(np.sum(logE.max(1) >= math.log(1 / alpha)))
                done += t
            out.append(dict(pair=(j, d), lam=float(lam), alpha=alpha, N=N, trials=T,
                            rej_fixed=rej_fix / T, rej_anytime=rej_any / T))
    val[str(r)] = out
res["theorem1_boundary_check"] = val
json.dump(res, open(out_p, "w"), indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "alpha_table"}, indent=1))
for r, v in tab.items():
    print(r, round(v["alpha1"], 12), round(v["thr"], 3), round(v["thr_increase"], 3), round(v["thr_allocB"], 3), v["per_key_bound"], v["campaign_bound_allkeys"], round(v["thr_campaign_1e-6"], 2), v["self_inverse_keys"])
