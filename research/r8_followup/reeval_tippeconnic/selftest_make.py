# selftest_make.py — synthetic fixtures in the published counts format (own code)
import json, sys, numpy as np
out, kind, eta = sys.argv[1], sys.argv[2], float(sys.argv[3])
n, M, N = 5, 32, 16384
rng = np.random.default_rng(99)
P = np.full((M, M), 1 / M**2)
if kind == "signal":
    L = np.zeros((M, M)); u = np.arange(M); L[u, (23 * u) % M] = 1 / M
    P = eta * L + (1 - eta) * P
elif kind == "product_skewed":
    pa = rng.dirichlet(np.full(M, 2.0)); pb = rng.dirichlet(np.full(M, 2.0)); P = np.outer(pa, pb)
T = rng.multinomial(N, P.ravel()).reshape(M, M)
counts = {}
for a in range(M):
    for b in range(M):
        if T[a, b]:
            key = format(b, f"0{n}b")[::-1] + format(a, f"0{n}b")[::-1]
            counts[key] = int(T[a, b])
json.dump({"experiment": f"selftest_{kind}", "backend": "none", "physical_qubits": [], "shots": N, "counts": counts}, open(out, "w"))
