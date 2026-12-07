# Noise-only pass rates of the success criteria used by two public small-ECDLP hardware claims.
# (1) Tippeconnic arXiv:2507.10592: 16,384 shots over a 32x32 (a,b) grid; success = k appears among the
#     top-100 highest-count invertible (b odd) pairs, decoding k = -a * b^-1 mod 32 (paper Fig. 2: a + 7b = 0 mod 32).
# (2) Lelli Q-Day Prize repo (github.com/GiancarloLelli/quantum, README as read 2026-12-07): each shot gives a
#     candidate d; success = the true d appears and passes classical check d*G == Q. Under uniform noise each shot's
#     candidate is uniform on Z_n.
import numpy as np, json
rng = np.random.default_rng(20261207)
T = 20000; hits = 0
inv = [b for b in range(32) if b % 2 == 1]
for _ in range(T):
    c = rng.multinomial(16384, np.full(1024, 1 / 1024)).reshape(32, 32)
    pairs = sorted(((c[a, b], a, b) for a in range(32) for b in inv), reverse=True)[:100]
    hits += 7 in {(-a * pow(b, -1, 32)) % 32 for _, a, b in pairs}
out = {"tippeconnic_top100_pass_rate_uniform_noise": hits / T, "trials": T}
for label, n, S in [("lelli_16bit_row", 32497, 20000), ("lelli_17bit_row", 65173, 20000)]:
    out[label] = {"n": n, "shots": S, "P_true_d_among_random_candidates": 1 - (1 - 1 / n) ** S, "expected_noise_hits": S / n}
json.dump(out, open("noise_baselines.json", "w"), indent=1); print(json.dumps(out, indent=1))
