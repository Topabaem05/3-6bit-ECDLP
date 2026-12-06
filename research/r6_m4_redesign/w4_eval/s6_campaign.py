"""s6_campaign.py -- MILESTONE criteria D (certified recovery of all 10 keys under K-median), E feed (QPU-time arithmetic,
R5 model), F (false-certification control on the REAL noisy distributions) and the KAT / a-b swap check, for the
recommended designs.

D: for every key d = 1..10, data sampled from the simulated K-median distribution of the key-d circuit; W2 rule R;
   P(cert) at the pre-registered N (same N for every key) with 10,000 trials per key.
E: shots = 10 x N + 2 KAT x N_KAT (N_KAT = max N99 of the two KAT keys, 2,000 trials per bisection point);
   QPU s = n_subjobs x 2 s + sum shots x (rep_delay 250 us + circuit duration) (R5 / IBM estimate, ASSUMPTION);
   scenarios: one job with one sub-job; every circuit (PUB) its own sub-job.  Fraction of 600 s (criterion: <= 80 %).
F: nulls at the same N: uniform (20,000 trials); product of the marginals of each key's noisy distribution
   (10 x 2,000); data of the noisy circuit of a DIFFERENT key (each key's data: any certification of another key is
   false; 10 x 10,000 trials, same samples as D); analytic: rule R bound (W2) and misspec_certificate per distribution.
KAT / swap: the compile-time G<->Q swap circuit (a-register gets [2^j]Q, b-register [2^j]G, full-domain W1a blocks)
   is simulated under K-median for the KAT keys; the decoder certifies k^-1 instead of k -> KAT flags the pipeline.
Output: out/s6_campaign.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s6_campaign.py
"""
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w4lib as W  # noqa: E402

OUT = os.path.join(W.HERE, "out")
REP_DELAY = 250e-6
DESIGNS = [("H-direct", "T5", 4, 4), ("H-direct", "T5", 4, 3), ("H-direct", "T5", 3, 4), ("H-direct", "path5", 4, 4)]
N_PRE = [2048, 4096]
# W2 KAT recommendation (lowest-KL key with k != k^-1) + a second key from a different inverse pair
KAT = {(4, 4): (3, 2), (4, 3): (3, 2), (3, 4): (4, 2), (3, 3): (2, 3)}


def seed_of(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def per_key(args):
    pol, lay, ma, mb, d, st, N = args
    Z = np.load(os.path.join(OUT, "s2_noise.npz"))
    Q = Z[f"{pol}|{lay}|{ma},{mb}|{d}|{st}"]
    rng = np.random.default_rng(seed_of(f"D|{pol}|{lay}|{ma}{mb}|{d}|{st}|{N}"))
    e = W.D.evaluate(Q, d, ma, mb, N, trials=10000, rng=rng)
    B = np.outer(Q.sum(1), Q.sum(0))
    eb = W.D.evaluate(B, None, ma, mb, N, trials=2000, rng=rng)
    return dict(policy=pol, layout=lay, ma=ma, mb=mb, d=d, setting=st, N=N, p_ml=e["p_ml"], p_cert=e["p_cert"],
                p_false_cert=e["p_false_cert"], n_false_cert=e["n_false_cert"], trials=10000,
                p_cert_M=e["p_cert_M"], n_false_cert_M=e["n_false_cert_M"],
                null_product_n_false=eb["n_false_cert"], null_product_n_false_M=eb["n_false_cert_M"], null_product_trials=2000)


def n99_job(args):
    pol, lay, ma, mb, d, st = args
    Z = np.load(os.path.join(OUT, "s2_noise.npz"))
    Q = Z[f"{pol}|{lay}|{ma},{mb}|{d}|{st}"]
    rng = np.random.default_rng(seed_of(f"N99|{pol}|{lay}|{ma}{mb}|{d}|{st}"))
    return dict(policy=pol, layout=lay, ma=ma, mb=mb, d=d, setting=st,
                n99=W.D.n90(Q, d, ma, mb, target=0.99, trials=2000, rng=rng)["n90"])


def main():
    t0 = time.time()
    s2 = json.load(open(os.path.join(OUT, "s2_noise.json")))["rows"]
    s3 = json.load(open(os.path.join(OUT, "s3_decode.json")))["rows"]
    dur = {(r["policy"], r["layout"], r["ma"], r["mb"], r["d"], r["setting"]): r["duration_us"] for r in s2}
    mis = {(r["policy"], r["layout"], r["ma"], r["mb"], r["d"], r["setting"]): r.get("misspec_p_false_cert_max") for r in s2}
    n90 = {(r["policy"], r["layout"], r["ma"], r["mb"], r["d"], r["setting"]): r["n90"] for r in s3}
    tasks = [(p, l, ma, mb, d, st, N) for (p, l, ma, mb) in DESIGNS for d in range(1, 11) for st in ("K-median",) for N in N_PRE]
    tasks += [(p, l, ma, mb, d, "K-layered", 4096) for (p, l, ma, mb) in DESIGNS[:1] for d in range(1, 11)]
    t99 = [(p, l, ma, mb, d, st) for (p, l, ma, mb) in DESIGNS for d in range(1, 11) for st in ("K-median", "K-layered")]
    with Pool(12) as pool:
        rowsD = pool.map(per_key, tasks)
        rows99 = pool.map(n99_job, t99)
    n99 = {(r["policy"], r["layout"], r["ma"], r["mb"], r["d"], r["setting"]): r["n99"] for r in rows99}
    # uniform null
    rng = np.random.default_rng(777)
    unif = {}
    for (ma, mb) in sorted({(d[2], d[3]) for d in DESIGNS}):
        for N in N_PRE:
            U = np.full((1 << ma, 1 << mb), 1.0 / (1 << (ma + mb)))
            e = W.D.evaluate(U, None, ma, mb, N, trials=20000, rng=rng)
            unif[f"{ma},{mb}|{N}"] = dict(n_false_cert=e["n_false_cert"], n_false_cert_M=e["n_false_cert_M"], trials=20000)
    # KAT / swap check with real circuits
    swap = []
    lib = W.lib_w1a()
    for (p, l, ma, mb) in DESIGNS[:2]:
        for k in KAT[(ma, mb)]:
            Qp = W.ec_mul(k, W.G)
            A, B = W.stage_constants(Qp, ma, mb)
            ab, bb, a = W.compile_stage_blocks(p, l, Qp, ma, mb)
            # swapped compile: a-register gets the b constants' multiples of Q (count m_a), b-register multiples of G
            Aq = W.stage_constants(Qp, mb, ma)[1]  # [2^(ma-1-s)]Q
            Bg = W.stage_constants(Qp, mb, ma)[0]  # [2^(mb-1-s)]G
            sa = [lib[(l, C, tuple(a))] for C in Aq]
            sb = [lib[(l, C, tuple(a))] for C in Bg]
            ops, _ = W.assemble(sa, sb, l)
            Qs, _, T = W.noisy(ops, ma, mb, "K-median")
            kinv = W.D.inverse_mod(k)
            Nk = n99[(p, l, ma, mb, k, "K-median")]
            e = W.D.evaluate(Qs, k, ma, mb, Nk, trials=2000, rng=rng)
            pr = W.D.projection(Qs, ma, mb)
            swap.append(dict(design=f"{p}|{l}|{ma},{mb}", kat_key=k, k_inverse=kinv, N_kat=Nk, cz_swapped=W.cz_count(ops),
                             limit_decision_swapped=pr["limit_decision"], p_cert_true_k=e["p_cert"],
                             winner_hist=e["winner_hist"], p_flag=1 - e["p_cert"]))
    # campaign arithmetic
    camp = []
    for (p, l, ma, mb) in DESIGNS:
        for st_n, N in (("K-median", 2048), ("K-median", 4096), ("K-layered", 4096)):
            ks = KAT[(ma, mb)]
            nkat = max(n99[(p, l, ma, mb, k, st_n)] for k in ks)
            durs = [dur[(p, l, ma, mb, d, "K-median")] * 1e-6 for d in range(1, 11)]
            shots_keys = 10 * N
            t_keys = sum(N * (REP_DELAY + t) for t in durs)
            t_kat = sum(nkat * (REP_DELAY + dur[(p, l, ma, mb, k, "K-median")] * 1e-6) for k in ks)
            tot1 = 2.0 + t_keys + t_kat
            tot12 = 12 * 2.0 + t_keys + t_kat
            worst90 = max(n90[(p, l, ma, mb, d, st_n)] for d in range(1, 11))
            camp.append(dict(design=f"{p}|{l}|{ma},{mb}", setting_for_N=st_n, N_per_key=N, worst_key_N90=worst90,
                             kat_keys=list(ks), N_kat=nkat, shots_total=shots_keys + 2 * nkat,
                             circuit_us_range=[min(durs) * 1e6, max(durs) * 1e6],
                             qpu_s_one_subjob=tot1, qpu_s_subjob_per_pub=tot12, fraction_of_600_one=tot1 / 600,
                             fraction_of_600_per_pub=tot12 / 600, meets_E_80pct=(tot1 <= 480), meets_E_80pct_per_pub=(tot12 <= 480)))
    # criterion D summary
    Dsum = {}
    for (p, l, ma, mb) in DESIGNS:
        for N in N_PRE:
            rr = [r for r in rowsD if (r["policy"], r["layout"], r["ma"], r["mb"], r["N"], r["setting"]) == (p, l, ma, mb, N, "K-median")]
            Dsum[f"{p}|{l}|{ma},{mb}|N={N}"] = dict(
                min_p_cert=min(r["p_cert"] for r in rr), p_cert_by_key={r["d"]: r["p_cert"] for r in rr},
                all_keys_ge_0_9=all(r["p_cert"] >= 0.9 for r in rr), false_cert_total=sum(r["n_false_cert"] for r in rr),
                trials_total=sum(r["trials"] for r in rr),
                false_cert_upper95=W.D.wilson_upper(sum(r["n_false_cert"] for r in rr), sum(r["trials"] for r in rr)),
                product_null_false=sum(r["null_product_n_false"] for r in rr),
                product_null_trials=sum(r["null_product_trials"] for r in rr),
                misspec_max=max(mis[(p, l, ma, mb, d, "K-median")] for d in range(1, 11)))
    rr = [r for r in rowsD if r["setting"] == "K-layered"]
    Dsum["H-direct|T5|4,4|N=4096|K-layered"] = dict(min_p_cert=min(r["p_cert"] for r in rr),
                                                    false_cert_total=sum(r["n_false_cert"] for r in rr),
                                                    trials_total=sum(r["trials"] for r in rr))
    out = dict(designs=[list(d) for d in DESIGNS], criterion_D=Dsum, rows_D=rowsD, n99=rows99, uniform_null=unif,
               kat_swap=swap, campaign=camp, rep_delay_s=REP_DELAY, sec=time.time() - t0)
    W.dumpj(out, os.path.join(OUT, "s6_campaign.json"))
    for k, v in Dsum.items():
        print(k, {kk: vv for kk, vv in v.items() if kk != "p_cert_by_key"})
    for c in camp:
        print(c)
    for s in swap:
        print(s)
    print(unif)
    print("sec", time.time() - t0)


if __name__ == "__main__":
    main()
