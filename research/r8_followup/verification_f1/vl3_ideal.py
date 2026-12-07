# V-F1 / RE-L 검증 3: 공개 회로 수학의 무잡음 법칙에서 공개 추출 절차와 표준 Shor 후처리의 성공 확률.
# 상태 (1/M) sum_{j0,k0<M} |j0>|k0>|(j0 + d k0) mod n>, 점 레지스터 측정, 계수 레지스터마다 역 QFT(QFTGate().inverse()).
# 사용:
#   python -I vl3_ideal.py exact <out.json> <name> <n> <d> <M> [S_shots]
#   python -I vl3_ideal.py mc    <out.json> <name> <n> <d> <M> <samples> <seed>
#   python -I vl3_ideal.py ctl   <out.json> <n> <d> <M> <shots> <trials> <seed>
import sys, json, math, os
import numpy as np

mode = sys.argv[1]; out_p = sys.argv[2]


def merge(key, val):
    d = json.load(open(out_p)) if os.path.exists(out_p) else {}
    d[key] = val
    json.dump(d, open(out_p, "w"), indent=1)


def law_z(n, d, M, z):
    j0 = np.arange(M)[:, None]; k0 = np.arange(M)[None, :]
    I = ((j0 + d * k0) % n == z).astype(float)
    F = np.fft.fft2(I)  # sum exp(-2 pi i (j j0 + k k0)/M) : 역 QFT 부호
    return np.abs(F) ** 2 / M ** 4


if mode == "exact":
    name, n, d, M = sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
    S = int(sys.argv[7]) if len(sys.argv) > 7 else None
    j = np.arange(M)[:, None]; k = np.arange(M)[None, :]
    jm, km = j % n, k % n
    lj = np.rint(j * n / M).astype(np.int64) % n; lk = np.rint(k * n / M).astype(np.int64) % n
    inv = np.zeros(n, dtype=np.int64); inv[1:] = [pow(x, -1, n) for x in range(1, n)]
    std_ok = (lj != 0) & ((lk - d * lj) % n == 0)
    total = 0.0; hit = 0.0; std = 0.0; cand = np.zeros(n); Pz = np.zeros(n)
    for z in range(n):
        P = law_z(n, d, M, z)
        total += P.sum(); Pz[z] = P.sum()
        H = (km != 0) & (jm == (z - d * km) % n)
        hit += P[np.broadcast_to(H, P.shape)].sum()
        std += P[np.broadcast_to(std_ok, P.shape)].sum()
        c = ((z - jm) * inv[km]) % n
        valid = np.broadcast_to(km != 0, P.shape)
        cand += np.bincount(np.broadcast_to(c, P.shape)[valid], weights=P[valid], minlength=n)
    res = dict(n=n, d=d, M=M, total_prob=total, n_P_direct_hit=n * hit, P_standard_postproc=std,
               cand_max_times_n=float(cand.max() * n), cand_true_key_times_n=float(cand[d] * n),
               cand_true_key_rank=int(1 + np.sum(cand > cand[d])), Pz_max_times_n=float(Pz.max() * n))
    if S:
        res["S"] = S; res["P_success_direct_only_noiseless"] = 1 - (1 - hit) ** S
    merge("exact_" + name, res); print(name, res)

elif mode == "mc":
    # 조건부 추정량: (j, k) ~ q(j,k) = (1/n) sum_l F_M(j/M - l/n) F_M(k/M - d l/n) (위상 추정 주변분포),
    # A(z, j, k) 전체(z in Z_n)를 길이 n 순환 합성곱으로 정확히 계산, X = n * |A(w)|^2 / q(j,k) * 1[k mod n != 0],
    # w = (j + d k) mod n. 가중치 P_exact(j,k)/q(j,k)도 기록한다(1이면 q가 정확한 주변분포).
    name, n, d, M, NS, seed = sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6]), int(sys.argv[7]), int(sys.argv[8])
    rng = np.random.default_rng(seed)
    t = np.arange(M)

    def fejer_vec(phi):
        x = t / M - phi
        s_ = np.sin(np.pi * x)
        small = np.abs(s_) < 1e-13
        return np.where(small, 1.0, (np.sin(np.pi * M * x) / (M * np.where(small, 1, s_))) ** 2)

    res_k0 = t % n
    resd_k0 = (d * t) % n
    Xs = []; Ws = []; Xu = []
    for it in range(NS):
        l = int(rng.integers(0, n))
        pj = fejer_vec(l / n); pk = fejer_vec(((d * l) % n) / n)
        j = int(rng.choice(M, p=pj / pj.sum())); k = int(rng.choice(M, p=pk / pk.sum()))
        # q(j,k) 정확값: (1/n) sum_l F(j/M - l/n) F(k/M - d l/n)
        ls = np.arange(n)
        xj = j / M - ls / n; xk = k / M - ((d * ls) % n) / n
        def F(x):
            s_ = np.sin(np.pi * x); small = np.abs(s_) < 1e-13
            return np.where(small, 1.0, (np.sin(np.pi * M * x) / (M * np.where(small, 1, s_))) ** 2)
        q = float(np.mean(F(xj) * F(xk)))
        g = np.zeros(n, complex); np.add.at(g, res_k0, np.exp(-2j * np.pi * ((t * j) % M) / M))
        h = np.zeros(n, complex); np.add.at(h, resd_k0, np.exp(-2j * np.pi * ((t * k) % M) / M))
        A = np.fft.ifft(np.fft.fft(h) * np.fft.fft(g)) / M ** 2      # A(z) = (1/M^2) sum_c h(c) g(z-c)
        P = np.abs(A) ** 2
        pjk = float(P.sum())
        w = (j + d * k) % n
        ind = 1.0 if (k % n) != 0 else 0.0
        Xs.append(n * P[w] / q * ind); Ws.append(pjk / q); Xu.append(n * P[w] / pjk * ind)
    Xs = np.array(Xs); Ws = np.array(Ws); Xu = np.array(Xu)
    res = dict(n=n, d=d, M=M, samples=NS, seed=seed,
               n_P_direct_hit=float(Xs.mean()), se=float(Xs.std(ddof=1) / math.sqrt(NS)),
               weight_min_max=[float(Ws.min()), float(Ws.max())],
               cond_nP_mean_unweighted=float(Xu.mean()), cond_nP_min_max=[float(Xu.min()), float(Xu.max())])
    merge("mc_" + name, res); print(name, res)

elif mode == "ctl":
    n, d, M, S, T, seed = [int(x) for x in sys.argv[3:9]]
    rng = np.random.default_rng(seed)
    P = np.stack([law_z(n, d, M, z) for z in range(n)])  # (z, j, k)
    p = P.ravel() / P.sum()
    cp = np.cumsum(p)
    succ = 0; done = 0; ch = 200000
    while done < T:
        t = min(ch, T - done)
        idx = np.searchsorted(cp, rng.random((t, S)) * cp[-1])
        z = idx // (M * M); j = (idx // M) % M % n; k = idx % M % n
        s = (j + d * k) % n
        direct = np.any((k != 0) & (z == s), axis=1)
        key = z * n + s
        comp = key.astype(np.int64) * n + k
        cs = np.sort(comp, axis=1)
        pair = np.any((cs[:, 1:] // n == cs[:, :-1] // n) & (cs[:, 1:] != cs[:, :-1]), axis=1)
        succ += int((direct | pair).sum()); done += t
    p0 = succ / T
    from scipy.stats import binom
    res = dict(n=n, d=d, M=M, shots=S, trials=T, p0_noiseless=p0, se=math.sqrt(p0 * (1 - p0) / T),
               P_X_ge_4_of_10=float(binom.sf(3, 10, p0)))
    merge("ctl_noiseless_%d_%d" % (n, S), res); print(res)
