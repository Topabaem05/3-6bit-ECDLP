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
    name, n, d, M, NS, seed = sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6]), int(sys.argv[7]), int(sys.argv[8])
    rng = np.random.default_rng(seed)
    k0 = np.arange(M, dtype=np.int64)
    xs = []
    B = max(1, int(2 ** 21 // M))
    done = 0
    while done < NS:
        b = min(B, NS - done)
        z = rng.integers(0, n, b); kk = rng.integers(0, M, b)
        j0b = (z[:, None] - d * k0[None, :]) % n           # (b, M)
        has2 = (j0b + n) < M
        X = np.zeros(b)
        for which in (0, 1):
            j1 = (z - d * kk) % n
            jj = j1 + which * n
            okj = (jj < M) & (kk % n != 0)
            ph_k = (k0[None, :] * kk[:, None]) % M
            amp = np.exp(-2j * np.pi * ((ph_k + j0b * jj[:, None]) % M) / M)
            amp2 = np.where(has2, np.exp(-2j * np.pi * ((ph_k + (j0b + n) * jj[:, None]) % M) / M), 0)
            A = (amp + amp2).sum(1) / M ** 2
            X += np.where(okj, np.abs(A) ** 2, 0.0)
        xs.append(X * n * n * M)
        done += b
    xs = np.concatenate(xs)
    res = dict(n=n, d=d, M=M, samples=NS, seed=seed, n_P_direct_hit=float(xs.mean()), se=float(xs.std(ddof=1) / math.sqrt(NS)))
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
