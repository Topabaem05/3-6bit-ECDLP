"""s5_swap_kat: a/b register-swap failure and known-answer-test (KAT) design.

Swap failure modes
  S1 compile-time G<->Q swap (a-stages built from multiples of Q, b-stages from multiples of G): the outcome
     distribution is EXACTLY P_{d^-1} of the SAME (m_a, m_b) -- for every config, symmetric or not
     (verified noiselessly in s0 and here under noise with the dynamic proxy).
  S2 record-level transposition (register a written into cb, register b into ca):
     m_a = m_b -> data = P_d^T = P_{d^-1}: identical to S1, undetectable from data;
     m_a != m_b -> the record has bits outside the (m_a, m_b) pattern (strict records_to_uv raises) and,
     if those are silently dropped, a stuck bit + inconsistent marginals.
KAT design: per config, KAT key k = a lowest-KL key with k != k^-1; N_KAT = N99 of k under the predicted noise;
  a swapped pipeline makes the KAT certify k^-1 (detected) -- passing KAT under a swap requires a false
  certification (<= 1e-6).  QPU-time per KAT = 2 s + N_KAT x (250 us rep_delay + circuit duration) [R5 model].
Writes out/s5_swap_kat.json.
"""
import json
import math
import os
import sys
import time
import zlib
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import decoder as D  # noqa: E402
import proxies as PX  # noqa: E402

KAT_CONFIGS = [(3, 3), (3, 4), (4, 3), (4, 4), (2, 3), (3, 2)]
REP_DELAY = 250e-6


def kat_key(ma, mb):
    best = None
    for d in D.KEYS:
        if d == D.inverse_mod(d):
            continue
        kl, _ = D.kl_min_ideal(d, ma, mb)
        if best is None or kl < best[0] - 1e-12:
            best = (kl, d)
    return best[1]


def transposed_records(P_uv_true, ma, mb):
    """S2: register a (ma bits, value u) written into cb[0..ma-1], register b (value v) into ca[0..mb-1]."""
    out = np.zeros(256)
    for u in range(1 << ma):
        for v in range(1 << mb):
            out[v | (u << 4)] += P_uv_true[u, v]
    return out


def swap_noisy_job(args):
    ma, mb, d, cz, var = args
    rng = np.random.default_rng(zlib.crc32(f"swap{ma}{mb}{d}{cz}{var}".encode()))
    Qs = PX.dynamic_proxy(d, ma, mb, cz, "K-median", var, swap=True)
    Qn = PX.dynamic_proxy(D.inverse_mod(d), ma, mb, cz, "K-median", var, swap=False)
    dinv = D.inverse_mod(d)
    tv = 0.5 * float(np.abs(Qs - Qn).sum())
    n = D.n90(Qn, dinv, ma, mb, trials=600, rng=rng)["n90"]
    N = int(2 * n) if np.isfinite(n) else 20000
    e = D.evaluate(Qs, dinv, ma, mb, N, 1000, rng=rng)
    return dict(ma=ma, mb=mb, d=d, dinv=dinv, cz=cz, variant=var, tvd_swapped_vs_unswapped_dinv_circuit=tv,
                shots=N, p_certify_dinv=e["p_cert"], winner_hist=e["winner_hist"])


def s2_job(args):
    ma, mb, lam = args
    out = []
    for d in (3, 7):
        Q = D.gd_proxy(d, ma, mb, lam)
        rec = transposed_records(Q, ma, mb)
        try:
            D.records_to_uv(rec, ma, mb, strict=True)
            strict = "accepted"
        except ValueError as err:
            strict = f"rejected: {err}"
        row = dict(ma=ma, mb=mb, lam=lam, d=d, strict=strict)
        if ma == mb:
            Puv = D.records_to_uv(rec, ma, mb, strict=False)
            row["tvd_to_P_dinv_gd"] = 0.5 * float(np.abs(Puv - D.gd_proxy(D.inverse_mod(d), ma, mb, lam)).sum())
        else:
            # silently dropping the out-of-pattern bits
            mask_rec = np.arange(256)
            keep_u = mask_rec & ((1 << ma) - 1)
            keep_v = (mask_rec >> 4) & ((1 << mb) - 1)
            Pd = np.zeros((1 << ma, 1 << mb))
            np.add.at(Pd, (keep_u, keep_v), rec)
            # stuck bit: top bit of the wider register position that the narrower register never writes
            if mb > ma:
                p_top = float(Pd[:, 1 << (mb - 1):].sum())
                p_top_ok = float(Q[:, 1 << (mb - 1):].sum())
            else:
                p_top = float(Pd[1 << (ma - 1):, :].sum())
                p_top_ok = float(Q[1 << (ma - 1):, :].sum())
            row["p_topbit_one_swapped"] = p_top
            row["p_topbit_one_correct"] = p_top_ok
            row["shots_to_detect_stuck_bit_at_1e-6"] = math.ceil(math.log(1e-6) / math.log(1 - p_top_ok))
            rng = np.random.default_rng(zlib.crc32(f"s2{ma}{mb}{lam}{d}".encode()))
            e = D.evaluate(Pd, None, ma, mb, 10000, 1000, rng=rng)
            row["dropped_bits_decode_10000"] = dict(p_any_cert=e["p_false_cert"], winners=e["winner_hist"])
        out.append(row)
    return out


def kat_job(args):
    ma, mb, src = args
    k = kat_key(ma, mb)
    kinv = D.inverse_mod(k)
    rng = np.random.default_rng(zlib.crc32(f"kat{ma}{mb}{src}".encode()))
    kind, par = src
    if kind == "GD":
        Q = D.gd_proxy(k, ma, mb, par)
        Qsw = D.gd_proxy(kinv, ma, mb, par)
        dur = None
    else:
        cz, st = par
        Q, _, dur = PX.dynamic_proxy(k, ma, mb, cz, st, "local", return_records=True)
        Qsw = PX.dynamic_proxy(k, ma, mb, cz, st, "local", swap=True)
    r90 = D.n90(Q, k, ma, mb, target=0.9, trials=1000, rng=rng)["n90"]
    r99 = D.n90(Q, k, ma, mb, target=0.99, trials=1000, rng=rng)["n90"]
    row = dict(ma=ma, mb=mb, kat_key=k, kat_key_inverse=kinv, source=[kind, par], n90=r90, n99=r99,
               eta_star=D.projection(Q, ma, mb)["eta_star"][k])
    if np.isfinite(r99):
        e_ok = D.evaluate(Q, k, ma, mb, r99, 2000, rng=rng)
        e_sw = D.evaluate(Qsw, kinv, ma, mb, r99, 2000, rng=rng)    # swapped pipeline: truth is k^-1
        res = D.decode_batch(D.sample_counts(Q, r99, 2000, rng), ma, mb)
        okc = res["certified"] & (res["d_hat"] == k)
        g = res["gap"][okc] / r99
        row.update(p_pass_no_swap=e_ok["p_cert"], p_flag_swap=e_sw["p_cert"],
                   per_shot_gap_rel_sd=float(np.std(g) / np.mean(g)) if g.size > 10 else float("nan"))
        # under swap, 'pass' would need certifying k while the truth is k^-1: count it explicitly
        rs = D.decode_batch(D.sample_counts(Qsw, r99, 2000, rng), ma, mb)
        row["swap_false_pass_count"] = int((rs["certified"] & (rs["d_hat"] == k)).sum())
        row["p_pass_under_swap"] = row["swap_false_pass_count"] / 2000
        t_circ = dur if dur is not None else 100e-6
        row["qpu_seconds_kat"] = 2.0 + r99 * (REP_DELAY + t_circ)
        row["circuit_duration_us_assumed"] = t_circ * 1e6
    return row


if __name__ == "__main__":
    t0 = time.time()
    res = {}
    with Pool(int(os.environ.get("W2_WORKERS", 6))) as pool:
        sw = pool.map(swap_noisy_job, [(ma, mb, d, cz, var) for (ma, mb) in [(3, 3), (3, 4), (4, 3), (4, 4), (2, 3)]
                                       for d in (2, 7) for cz in (20,) for var in ("local", "global")])
        res["S1_compile_swap_noisy"] = sw
        for r in sw:
            print("S1", (r["ma"], r["mb"]), r["d"], "->", r["dinv"], r["variant"], f"TVD {r['tvd_swapped_vs_unswapped_dinv_circuit']:.2e}",
                  "N", r["shots"], "P(cert d^-1)", r["p_certify_dinv"], flush=True)
        s2 = pool.map(s2_job, [(ma, mb, lam) for ma, mb in D.CONFIGS for lam in (1.0, 0.3, 0.1)])
        res["S2_record_transposition"] = [x for xs in s2 for x in xs]
        for r in res["S2_record_transposition"]:
            print("S2", r, flush=True)
        jobs = []
        for ma, mb in KAT_CONFIGS:
            for lam in (0.5, 0.3, 0.2, 0.1, 0.05):
                jobs.append((ma, mb, ("GD", lam)))
            for cz in (10, 20, 40):
                for st in ("K-median", "K-good"):
                    jobs.append((ma, mb, ("dyn", (cz, st))))
        kat = pool.map(kat_job, jobs, chunksize=1)
    res["KAT"] = kat
    for r in kat:
        print("KAT", (r["ma"], r["mb"]), "k", r["kat_key"], r["source"], "eta*", round(r["eta_star"], 3), "N90", r["n90"], "N99", r["n99"],
              "pass", r.get("p_pass_no_swap"), "flag swap", r.get("p_flag_swap"), "swap false pass", r.get("swap_false_pass_count"),
              "QPU s", round(r.get("qpu_seconds_kat", float("nan")), 2), flush=True)
    res["kat_keys"] = {f"{ma},{mb}": kat_key(ma, mb) for ma, mb in KAT_CONFIGS}
    res["seconds"] = time.time() - t0
    json.dump(res, open(os.path.join(HERE, "out", "s5_swap_kat.json"), "w"), indent=1, default=float)
    print(f"done {res['seconds']:.0f}s")
