# RE-L step 3b: noiseless per-shot hit probability of the published post-processing for the ripple-carry
# structure at 16/17-bit size, where the exact enumeration of s3_ideal.py is too large.
# Exact closed forms (ripple layout, M = 2^m, n < M < 2n, L = M - n):
#   P(j) = [M + 2 L cos(theta_j)] / M^2,  theta_j = 2 pi n j / M
#   P(r | j) = [M + a_r + 2 a_r cos(theta_j)] / (M (M + 2 L cos(theta_j))),  a_r = #{k0 in [0,M): (r - k0 d) mod n < L}
#   P(k | r, j) = |sum_k0 w^(-k0 k) c_k0|^2 / (M sum_k0 |c_k0|^2),  c_k0 = w^(-t j) (1 + [t < L] w^(-n j)), t = (r - k0 d) mod n
# Estimator: j ~ P(j); importance sampling over r (equivalently k* = (r - j) d^-1 mod n) with proposal
#   q(k*) = 1/2 uniform + 1/2 [P(k | r0, j) folded mod n] for an independent uniform r0; target h(r, j) = sum_{k = k* mod n, k* != 0} P(k | r, j).
# Usage: python -I s3b_ripple_is.py <out.json> <name> <n> <d> <m> <Nj> <R> [seed]
import sys, json, math, time, os
import numpy as np

out_path, name = sys.argv[1], sys.argv[2]
n, d, m, Nj, R = (int(x) for x in sys.argv[3:8])
seed = int(sys.argv[8]) if len(sys.argv) > 8 else 20261207
rng = np.random.default_rng(seed)
M = 1 << m
L = M - n
assert 0 < L < n
t0 = time.time()
W = np.exp(-2j * np.pi * np.arange(M) / M)
k0 = np.arange(M, dtype=np.int64)
# a_r via difference array: for each k0 the set {r : (r - k0 d) mod n < L} is the cyclic interval [k0 d, k0 d + L)
diff = np.zeros(n + 1, dtype=np.int64)
st = (k0 * d) % n
en = st + L
np.add.at(diff, st, 1)
wrap = en > n
np.add.at(diff, np.where(wrap, n, en), -1)
np.add.at(diff, np.zeros(np.count_nonzero(wrap), dtype=np.int64), 1)
np.add.at(diff, en[wrap] - n, -1)
a_r = np.cumsum(diff)[:n]
assert a_r.sum() == M * L
# P(j)
jj = np.arange(M)
th = 2 * np.pi * n * jj / M
Pj = (M + 2 * L * np.cos(th)) / M ** 2
Pj = Pj / Pj.sum()


def c_vec(j, r):
    t = (r - k0 * d) % n
    base = W[(t * j) % M]
    extra = (t < L)
    return base * np.where(extra, 1 + W[(n * j) % M], 1.0)


vals = []
for it in range(Nj):
    j = int(rng.choice(M, p=Pj))
    cth = math.cos(2 * math.pi * n * j / M)
    r0 = int(rng.integers(n))
    c0 = c_vec(j, r0)
    Pk = np.abs(np.fft.fft(c0)) ** 2
    Pk /= Pk.sum()
    Pf = np.bincount(np.arange(M) % n, weights=Pk, minlength=n)
    q = 0.5 / n + 0.5 * Pf
    ks = rng.choice(n, size=R, p=q / q.sum())
    est = 0.0
    for ks_ in ks:
        ks_ = int(ks_)
        if ks_ == 0:
            continue
        r = (j + d * ks_) % n
        c = c_vec(j, r)
        kk = [ks_] + ([ks_ + n] if ks_ + n < M else [])
        amp2 = sum(abs(np.dot(c, W[(k0 * k) % M])) ** 2 for k in kk)
        norm = M * float(np.sum(np.abs(c) ** 2))
        h = amp2 / norm
        Prj = (M + a_r[r] + 2 * a_r[r] * cth) / (M * (M + 2 * L * cth))
        est += Prj * h / (q[ks_] / q.sum())
    vals.append(est / R)
    if (it + 1) % max(1, Nj // 10) == 0:
        v = np.array(vals)
        print(f"{name}: {it + 1}/{Nj} n*p = {n * v.mean():.5f} +- {n * v.std(ddof=1) / math.sqrt(len(v)):.5f} [{time.time() - t0:.0f}s]", flush=True)

v = np.array(vals)
rec = dict(name=name, n=n, d=d, m=m, M=M, Nj=Nj, R=R, seed=seed, p_direct_hit_per_shot=float(v.mean()),
           se=float(v.std(ddof=1) / math.sqrt(len(v))), n_times_p=float(n * v.mean()),
           n_times_se=float(n * v.std(ddof=1) / math.sqrt(len(v))), seconds=time.time() - t0)
res = json.load(open(out_path)) if os.path.exists(out_path) else {}
res[name] = rec
json.dump(res, open(out_path, "w"), indent=1)
print(json.dumps(rec))
