"""s3_nulls_swap.py -- decoder null controls that need NO QPU time, and the KAT detection matrix for pipeline errors
(incl. the a/b register-swap failure mode) on the final primary design (H-direct / T5 / (4,4)).

Nulls (W2 rule R; every certification is false):
  N1 urandom: os.urandom bytes used directly as 8-bit records (ca = low nibble, cb = high nibble) -- the
     "/dev/urandom instead of the QPU" test (R5 L12/L13).  N = 4,096 (1e5 trials) and 16,384 (2e4 trials).
  N2 product of the marginals of each key's noisy distribution (K-median, K-layered): 1e4 trials per key at 4,096.
  N3 within-data permutation (the control the analyst runs on REAL tables): one simulated K-median data set per key
     and repeat, shots' v-values permuted across shots (keeps both empirical marginals, destroys the joint).
  N4 cross-key (data of key j certifying any key != j) is counted in s2 on the same samples as P(cert).
KAT detection matrix: KAT keys k = 3, 2; data from the noisy KAT circuit (K-median, K-layered) passed through
  E0 correct pipeline; E1 compile-time G<->Q swap (real swapped circuit, simulated); E2 record transposition ca<->cb;
  E3 bit order reversed within each register (MSB-first misread); E4 E2+E3 (joined 8-bit string read backwards);
  E5 registers counted separately / shots misaligned (product of marginals); E6 sign error in the b-register phase
  corrections (v -> -v mod 16).  Verdicts (W2 6.1): PASS / SWAP_ALARM (k^-1) / PIPELINE_ERROR / NOT_CERTIFIED.
Dispersion: distribution of the KAT phi_hat (D.kat_dispersion) at N_KAT under the correct pipeline.
Output: out/s3_nulls_swap.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s3_nulls_swap.py [workers]
"""
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w5lib as V  # noqa: E402

OUT = os.path.join(V.HERE, "out")
MA = MB = 4
N_KAT = 4096
REV4 = np.array([int(f"{i:04b}"[::-1], 2) for i in range(16)])


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def urandom_job(args):
    N, trials, chunk = args
    nR = nM = 0
    done = 0
    while done < trials:
        t = min(chunk, trials - done)
        b = np.frombuffer(os.urandom(t * N), dtype=np.uint8).reshape(t, N).astype(np.int64)
        idx = (np.arange(t)[:, None] * 256 + b).ravel()
        c = np.bincount(idx, minlength=t * 256).reshape(t, 256)
        # record byte: bits 0..3 = ca, bits 4..7 = cb  ->  u = rec & 15, v = rec >> 4
        uv = np.zeros((t, 16, 16), dtype=np.int64)
        rec = np.arange(256)
        uv[:, rec & 15, rec >> 4] = c
        res = V.D.decode_batch(uv, MA, MB)
        nR += int(res["certified_R"].sum())
        nM += int(res["certified_M"].sum())
        done += t
    return dict(N=N, trials=trials, n_cert_R=nR, n_cert_M=nM)


def product_job(args):
    d, sc, Q, N, trials = args
    B = np.outer(Q.sum(1), Q.sum(0))
    e = V.D.evaluate(B, None, MA, MB, N, trials=trials, rng=np.random.default_rng(seed(f"N2|{d}|{sc}|{N}")))
    return dict(d=d, scenario=sc, N=N, trials=trials, n_cert_R=e["n_false_cert_R"], n_cert_M=e["n_false_cert_M"])


def perm_job(args):
    d, Q, N, n_sets, n_perm = args
    rng = np.random.default_rng(seed(f"N3|{d}|{N}"))
    q = Q.ravel() / Q.sum()
    nR = nM = 0
    orig_cert = 0
    for _ in range(n_sets):
        x = rng.choice(256, size=N, p=q)
        u, v = x // 16, x % 16
        c0 = np.bincount(x, minlength=256).reshape(1, 16, 16)
        orig_cert += int(V.D.decode_batch(c0, MA, MB)["certified_R"][0])
        tabs = np.zeros((n_perm, 16, 16), dtype=np.int64)
        for j in range(n_perm):
            vp = v[rng.permutation(N)]
            tabs[j] = np.bincount(u * 16 + vp, minlength=256).reshape(16, 16)
        res = V.D.decode_batch(tabs, MA, MB)
        nR += int(res["certified_R"].sum())
        nM += int(res["certified_M"].sum())
    return dict(d=d, N=N, n_sets=n_sets, n_perm=n_perm, trials=n_sets * n_perm, n_cert_R=nR, n_cert_M=nM,
                original_tables_certified=orig_cert)


def transform(P, kind):
    if kind == "E0_correct":
        return P
    if kind == "E2_transpose_ca_cb":
        return P.T.copy()
    if kind == "E3_msb_first_each_register":
        return P[np.ix_(REV4, REV4)]
    if kind == "E4_joined_string_reversed":
        return P.T[np.ix_(REV4, REV4)]
    if kind == "E5_product_of_marginals":
        return np.outer(P.sum(1), P.sum(0))
    if kind == "E6_b_phase_sign_error":
        return P[:, (-np.arange(16)) % 16]
    raise ValueError(kind)


def kat_job(args):
    k, sc, kind, P, N, trials = args
    rng = np.random.default_rng(seed(f"KAT|{k}|{sc}|{kind}|{N}"))
    cnt = V.D.sample_counts(P, N, trials, rng)
    res = V.D.decode_batch(cnt, MA, MB)
    kinv = V.D.inverse_mod(k)
    cert = res["certified_R"]
    dh = res["d_hat"]
    v = dict(PASS=int((cert & (dh == k)).sum()), SWAP_ALARM=int((cert & (dh == kinv)).sum()),
             PIPELINE_ERROR=int((cert & (dh != k) & (dh != kinv)).sum()), NOT_CERTIFIED=int((~cert).sum()))
    pr = V.D.projection(P, MA, MB)
    return dict(k=k, k_inverse=kinv, scenario=sc, error=kind, N=N, trials=trials, verdicts=v,
                p_alarm=1 - v["PASS"] / trials, limit_decision=int(pr["limit_decision"]),
                margin_per_shot=float(pr["margin_per_shot"]))


def phi_job(args):
    k, sc, P, N, trials = args
    rng = np.random.default_rng(seed(f"PHI|{k}|{sc}|{N}"))
    cnt = V.D.sample_counts(P, N, trials, rng)
    ph, eh = [], []
    for c in cnt:
        r = V.D.kat_dispersion(c, k, MA, MB)
        ph.append(r["phi_hat"])
        eh.append(r["eta_hat"])
    ph = np.array(ph, float)
    return dict(k=k, scenario=sc, N=N, trials=trials, phi_hat_quantiles={q: float(np.nanquantile(ph, q)) for q in (0.1, 0.5, 0.9, 0.99)},
                eta_hat_quantiles={q: float(np.quantile(eh, q)) for q in (0.1, 0.5, 0.9)})


def swapped_circuit_dist(k, sc):
    """Compile-time G<->Q swap: a-register gets [2^j]Q', b-register [2^j]G (full-domain W1a blocks, as in W4 s6)."""
    lib = V.W.lib_w1a()
    Qp = V.W.ec_mul(k, V.G)
    a = tuple(V.compile_public(Qp, V.PRIMARY)[2])
    Aq = V.W.stage_constants(Qp, MB, MA)[1]
    Bg = V.W.stage_constants(Qp, MB, MA)[0]
    sa = [lib[("T5", C, a)] for C in Aq]
    sb = [lib[("T5", C, a)] for C in Bg]
    ops, _ = V.W.assemble(sa, sb, "T5")
    noiseless = V.D.records_to_uv(V.dmsim.run_statevector_branches(ops), MA, MB)
    Q, _T = V.noisy_uv(ops, MA, MB, sc)
    return Q, V.W.cz_count(ops), V.tvd(noiseless, V.D.ideal_joint(V.D.inverse_mod(k), MA, MB))


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    Z = np.load(os.path.join(OUT, "s2_dists.npz"))
    dist = lambda d, sc: Z[f"primary_m44|{d}|{sc}"]  # noqa: E731
    jobs_u = [(4096, 10000, 2500)] * 10 + [(16384, 4000, 1000)] * 5
    jobs_p = [(d, sc, dist(d, sc), 4096, 10000) for d in range(1, 11) for sc in ("K-median", "K-layered")]
    jobs_p += [(d, "K-median", dist(d, "K-median"), 16384, 2000) for d in range(1, 11)]
    jobs_perm = [(d, dist(d, "K-median"), 4096, 2, 500) for d in range(1, 11)]
    swap = {}
    for k in V.KAT_KEYS:
        for sc in ("K-median", "K-layered"):
            swap[(k, sc)] = swapped_circuit_dist(k, sc)
    kinds = ["E0_correct", "E2_transpose_ca_cb", "E3_msb_first_each_register", "E4_joined_string_reversed",
             "E5_product_of_marginals", "E6_b_phase_sign_error"]
    jobs_k = [(k, sc, kind, transform(dist(k, sc), kind), N_KAT, 2000) for k in V.KAT_KEYS
              for sc in ("K-median", "K-layered") for kind in kinds]
    jobs_k += [(k, sc, "E1_compile_GQ_swap", swap[(k, sc)][0], N_KAT, 2000) for k in V.KAT_KEYS for sc in ("K-median", "K-layered")]
    jobs_phi = [(k, sc, dist(k, sc), N_KAT, 300) for k in V.KAT_KEYS for sc in ("K-median", "K-layered")]
    with Pool(nw) as pool:
        ru = pool.map(urandom_job, jobs_u)
        rp = pool.map(product_job, jobs_p)
        rperm = pool.map(perm_job, jobs_perm)
        rk = pool.map(kat_job, jobs_k)
        rphi = pool.map(phi_job, jobs_phi)
    uni = {}
    for r in ru:
        u = uni.setdefault(r["N"], dict(N=r["N"], trials=0, n_cert_R=0, n_cert_M=0))
        for f in ("trials", "n_cert_R", "n_cert_M"):
            u[f] += r[f]
    for u in uni.values():
        u["wilson95_R"] = V.D.wilson_upper(u["n_cert_R"], u["trials"])
    prod = {}
    for r in rp:
        key = f"{r['scenario']}|N={r['N']}"
        p = prod.setdefault(key, dict(trials=0, n_cert_R=0, n_cert_M=0))
        for f in ("trials", "n_cert_R", "n_cert_M"):
            p[f] += r[f]
    for p in prod.values():
        p["wilson95_R"] = V.D.wilson_upper(p["n_cert_R"], p["trials"])
    perm = dict(trials=sum(r["trials"] for r in rperm), n_cert_R=sum(r["n_cert_R"] for r in rperm),
                n_cert_M=sum(r["n_cert_M"] for r in rperm),
                original_tables_certified=sum(r["original_tables_certified"] for r in rperm),
                original_tables=sum(r["n_sets"] for r in rperm))
    perm["wilson95_R"] = V.D.wilson_upper(perm["n_cert_R"], perm["trials"])
    swap_info = {f"k={k}|{sc}": dict(cz_swapped=v[1], noiseless_tvd_to_ideal_k_inverse=v[2]) for (k, sc), v in swap.items()}
    out = dict(urandom=list(uni.values()), product_null=prod, permutation_null=perm, permutation_rows=rperm,
               kat_matrix=rk, kat_phi=rphi, swapped_circuit=swap_info, N_KAT=N_KAT, sec=time.time() - t0)
    V.dumpj(out, os.path.join(OUT, "s3_nulls_swap.json"))
    print("urandom", list(uni.values()))
    print("product", prod)
    print("perm", perm)
    for r in rk:
        print(r["k"], r["scenario"], r["error"], r["verdicts"], "limit", r["limit_decision"])
    for r in rphi:
        print(r)
    print(swap_info)
    print("sec", time.time() - t0)


if __name__ == "__main__":
    main()
