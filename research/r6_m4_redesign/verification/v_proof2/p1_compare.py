"""p1_compare.py -- V-proof2 task 2: independent implementation (vp2lib.Rule) vs rule_s_v3.py.

usage: python -I p1_compare.py H|L
Tables (identical for both designs, deterministic seeds):
  natural   : 355 laws x 26 N (0..49152) x 12 reps  (key laws H/L of all settings, KF/KF0/KF-sym, ideal, uniform,
              marginal products, a/b swapped, Dirichlet(1)/(0.05), sparse products, key mixtures, point masses)
  tie_mv    : D0 exactly symmetric under v -> -v   (keys j and 11-j tie exactly in every D0 fit)
  tie_mu    : D0 exactly symmetric under u -> -u   (same tie, other mirror)
  tie_rows  : D0 supported on rows u in {0, 8} or columns v in {0, 8} (natural exact j/11-j ties)
  edge      : N = 0, single-cell tables (all 256 cells), 2-cell tables
  near_thr  : tables at N where the pair statistic of the true key is near log(1/alpha) for several alpha
Compared: certified, cert_key, d_hat, n_pass, passes[10], indep at the frozen alpha (rule_s_v3 output as is) and at
alpha in {0.1, 0.01, 1e-3, 1e-5, 1e-7, 1e-8} (each implementation re-thresholded on its own statistics); pair log E,
log E_I, D0 key choice and tie-set size per component.  Plus decide_cells on per-shot sequences.
Output: out/p1_compare_<design>.json (aggregates only; laws are indexed by key or by kind, no file IDs).
"""
import importlib.util
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vp2lib as V

DES = sys.argv[1] if len(sys.argv) > 1 else "H"
DESIGN = V.DESIGN_H if DES == "H" else V.DESIGN_L
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rule_s_v3", os.path.join(V.ROOT, "w9_rules3", "rule_s_v3.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

ALPHAS = [0.1, 0.01, 1e-3, 1e-5, 1e-7, 1e-8]
NGRID = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 16, 17, 24, 32, 48, 64, 100, 128, 256, 512, 1024, 2048, 4096, 8192, 49152]
REPS = 12


def build_laws():
    laws = []
    KL = V.load_key_laws()
    for (des, s), A in sorted(KL.items()):
        for d in range(1, 11):
            laws.append((f"key|{des}|{s}", A[d - 1]))
    for name, q in sorted(V.load_kf_laws().items()):
        laws.append((f"kf|{name.split('|')[0]}", q))
    for d in range(1, 11):
        laws.append(("ideal", V.ideal_law(d)))
    laws.append(("uniform", np.full(256, 1 / 256)))
    rng = V.rng_of("p1|laws")
    Hm = KL[("H", "K-median")]
    Hx2 = KL[("H", "K-median-x2")]
    Lm = KL[("L", "K-median")]
    for d in range(1, 11):
        laws.append(("margprod|H", V.marg_product(Hm[d - 1])))
        laws.append(("margprod|L", V.marg_product(Lm[d - 1])))
        laws.append(("swap|H", Hm[d - 1][V.swap_index()]))
        laws.append(("dir1", rng.dirichlet(np.ones(256))))
        laws.append(("dir005", rng.dirichlet(0.05 * np.ones(256))))
        laws.append(("mix_adj|H", 0.5 * Hm[d - 1] + 0.5 * Hm[d % 10]))
        laws.append(("mix_mirror|Hx2", 0.5 * Hx2[d - 1] + 0.5 * Hx2[10 - d]))
    for _ in range(6):
        pa = np.zeros(16)
        pb = np.zeros(16)
        pa[rng.choice(16, 2, replace=False)] = rng.dirichlet(np.ones(2))
        pb[rng.choice(16, 3, replace=False)] = rng.dirichlet(np.ones(3))
        laws.append(("sparse_prod", np.outer(pa, pb).reshape(-1)))
    for cells in [[0], [8], [16 * 5 + 3], [0, 136], [0, 8], [16 * 2 + 11, 16 * 13 + 4]]:
        q = np.zeros(256)
        q[cells] = 1.0 / len(cells)
        laws.append(("point", q))
    return laws


def gen_natural(laws):
    rng = V.rng_of("p1|natural")
    for li, (kind, q) in enumerate(laws):
        for N in NGRID:
            full, d0, d1 = V.sample_tables(q, N, REPS, rng)
            yield kind, N, full, d0, d1


def gen_ties(laws):
    rng = V.rng_of("p1|ties")
    mv, mu = V.mirror_v_index(), V.mirror_u_index()
    selfv = np.array([x for x in range(256) if mv[x] == x])
    selfu = np.array([x for x in range(256) if mu[x] == x])
    pick = [q for kind, q in laws if kind.startswith(("key|H|K-median", "key|L|K-median", "kf|", "mix_"))]
    Ns = [3, 5, 8, 9, 17, 24, 64, 256, 1024, 4096, 8192, 49152]
    for tag, mir, selfc in [("tie_mv", mv, selfv), ("tie_mu", mu, selfu)]:
        for qi, q in enumerate(pick[::3]):
            for N in Ns:
                n0, n1 = V.split_sizes(N)
                T = 4
                half = rng.multinomial(n0 // 2, q, size=T)
                d0 = half + half[:, mir]
                if n0 % 2:
                    extra = np.zeros((T, 256), np.int64)
                    extra[np.arange(T), rng.choice(selfc, T)] = 1
                    d0 = d0 + extra
                d1 = rng.multinomial(n1, q, size=T) if n1 > 0 else np.zeros((T, 256), np.int64)
                yield tag, N, d0 + d1, d0, d1
    # D0 on rows u in {0, 8} / columns v in {0, 8}
    rows = np.array([u * 16 + v for u in (0, 8) for v in range(16)])
    cols = np.array([u * 16 + v for u in range(16) for v in (0, 8)])
    for tag, sup in [("tie_rows", rows), ("tie_cols", cols)]:
        for qi, q in enumerate(pick[::5]):
            qs = np.zeros(256)
            qs[sup] = q[sup] + 1e-3
            qs /= qs.sum()
            for N in Ns:
                n0, n1 = V.split_sizes(N)
                T = 4
                d0 = rng.multinomial(n0, qs, size=T) if n0 > 0 else np.zeros((T, 256), np.int64)
                d1 = rng.multinomial(n1, q, size=T) if n1 > 0 else np.zeros((T, 256), np.int64)
                yield tag, N, d0 + d1, d0, d1


def gen_edge():
    rng = V.rng_of("p1|edge")
    for N in [0]:
        z = np.zeros((2, 256), np.int64)
        yield "edge_N0", 0, z, z, z
    for N in [1, 2, 3, 9, 64, 8192]:
        n0, n1 = V.split_sizes(N)
        d0 = np.zeros((256, 256), np.int64)
        d1 = np.zeros((256, 256), np.int64)
        d0[np.arange(256), np.arange(256)] = n0
        d1[np.arange(256), np.arange(256)] = n1
        yield "edge_single", N, d0 + d1, d0, d1
    for N in [4, 16, 100, 4096]:
        n0, n1 = V.split_sizes(N)
        T = 200
        a = rng.integers(0, 256, T)
        b = rng.integers(0, 256, T)
        k0 = rng.integers(0, n0 + 1, T)
        k1 = rng.integers(0, n1 + 1, T)
        d0 = np.zeros((T, 256), np.int64)
        d1 = np.zeros((T, 256), np.int64)
        for t in range(T):
            d0[t, a[t]] += k0[t]
            d0[t, b[t]] += n0 - k0[t]
            d1[t, a[t]] += k1[t]
            d1[t, b[t]] += n1 - k1[t]
        yield "edge_2cell", N, d0 + d1, d0, d1


def gen_near(rule_t):
    """N chosen so that the true-key min pair statistic is near log(1/alpha) (several alpha), H and L key laws."""
    rng = V.rng_of("p1|near")
    KL = V.load_key_laws()
    for (des, s) in [("H", "K-median"), ("H", "K-layered"), ("H", "K-median-x1.5"), ("H", "K-median-x2"),
                     ("L", "K-median"), ("L", "K-layered")]:
        A = KL[(des, s)]
        for d in range(1, 11):
            q = A[d - 1]
            # expected log growth per shot of the weakest true-key pair (best theta) ~ slope; scan N for each alpha
            for a in [0.1, 1e-3, 1e-7]:
                thr = -math.log(a)
                Ns = []
                for N in [64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768]:
                    LE = rule_t.pair_log_e(N * q[None, :])[0]
                    Ns.append((N, np.nanmin(LE[d - 1])))
                Ncross = None
                for (n1_, v1), (n2_, v2) in zip(Ns[:-1], Ns[1:]):
                    if v1 < thr <= v2:
                        Ncross = int(n1_ + (thr - v1) / (v2 - v1) * (n2_ - n1_))
                        break
                if Ncross is None:
                    continue
                for N in sorted({max(8, int(Ncross * f)) for f in (0.8, 0.9, 1.0, 1.1, 1.25)}):
                    full, d0, d1 = V.sample_tables(q, N, 20, rng)
                    yield "near_thr", N, full, d0, d1


def compare_chunk(acc, kind, N, full, d0, d1, mine, theirs, stats):
    a = mine.decide(full, d0, d1)
    b = theirs.decide_batch(full, d0, d1)
    T = full.shape[0]
    rec = acc.setdefault(kind, dict(tables=0, dec_mismatch_frozen=0, dec_mismatch_by_alpha={str(x): 0 for x in ALPHAS},
                                    LE_maxabs=0.0, LE_maxrel=0.0, LI_maxabs=0.0, LI_maxabs_tie=0.0,
                                    LI_maxrel=0.0, d0_key_mismatch=0, tie_size_mismatch=0, tie_tables=0,
                                    tie_tables_big=0, near_thr_1nat=0, near_thr_1e3=0, min_gap_to_tol=np.inf,
                                    max_in_set_rel=0.0, min_out_set_rel=np.inf, N_values=set()))
    rec["tables"] += T
    rec["N_values"].add(int(N))
    # frozen-alpha decisions straight from rule_s_v3 output
    mm = (a["certified"] != b["certified"]) | (a["cert_key"] != b["cert_key"]) | (a["d_hat"] != b["d_hat"]) | \
         (a["n_pass"] != b["n_pass"]) | np.any(a["passes"] != b["passes"], axis=1) | (a["indep"] != b["indep_reject"])
    rec["dec_mismatch_frozen"] += int(mm.sum())
    if mm.any():
        stats["examples"].append(dict(kind=kind, N=int(N), which="frozen", n=int(mm.sum())))
    for al in ALPHAS:
        thr = -math.log(al)
        da = mine.decide_parts(a["LE"], a["LI"], thr, thr)
        db = mine.decide_parts(b["pair_log_e"], b["log_EI"], thr, thr)
        m2 = (da["certified"] != db["certified"]) | (da["cert_key"] != db["cert_key"]) | \
             (da["n_pass"] != db["n_pass"]) | np.any(da["passes"] != db["passes"], axis=1) | (da["indep"] != db["indep"])
        rec["dec_mismatch_by_alpha"][str(al)] += int(m2.sum())
        if m2.any():
            stats["examples"].append(dict(kind=kind, N=int(N), which=f"alpha={al}", n=int(m2.sum())))
        # near-threshold counting (statistics of the true-or-best key and independence)
        near1 = (np.abs(da["Lm"] - thr) < 1.0).any(axis=1) | (np.abs(da["LI"] - thr) < 1.0)
        near3 = (np.abs(da["Lm"] - thr) < 1e-3).any(axis=1) | (np.abs(da["LI"] - thr) < 1e-3)
        rec["near_thr_1nat"] += int(near1.sum())
        rec["near_thr_1e3"] += int(near3.sum())
    dLE = np.abs(a["LE"] - b["pair_log_e"])
    dLE = np.where(np.isnan(dLE), 0.0, dLE)
    rec["LE_maxabs"] = max(rec["LE_maxabs"], float(dLE.max()))
    rec["LE_maxrel"] = max(rec["LE_maxrel"], float(np.max(dLE / np.maximum(1.0, np.abs(np.nan_to_num(a["LE"]))))))
    dLI = np.abs(a["LI"] - b["log_EI"])
    rec["LI_maxabs"] = max(rec["LI_maxabs"], float(dLI.max()))
    rec["LI_maxrel"] = max(rec["LI_maxrel"], float(np.max(dLI / np.maximum(1.0, np.abs(a["LI"])))))
    tie = (a["d0_size"] >= 2).any(axis=1)
    rec["tie_tables"] += int(tie.sum())
    rec["tie_tables_big"] += int((tie & (full.sum(1) >= 256)).sum())
    if tie.any():
        rec["LI_maxabs_tie"] = max(rec["LI_maxabs_tie"], float(dLI[tie].max()))
    km = np.any(a["d0_key"] != b["d0_key"], axis=1)
    rec["d0_key_mismatch"] += int(km.sum())
    rec["tie_size_mismatch"] += int(np.any(a["d0_size"] != b["d0_tie_size"], axis=1).sum())
    if km.any():
        stats["examples"].append(dict(kind=kind, N=int(N), which="d0_key", n=int(km.sum())))
    for rel, size in zip(a["d0_rel"], a["d0_size"].T):
        # rel (T,10) relative gaps to Lmax; tie set = rel <= 1e-9
        ins = np.where(rel <= mine.tie_rel, rel, -np.inf).max(axis=1)
        outs = np.where(rel > mine.tie_rel, rel, np.inf).min(axis=1)
        rec["max_in_set_rel"] = max(rec["max_in_set_rel"], float(ins.max()))
        rec["min_out_set_rel"] = min(rec["min_out_set_rel"], float(outs.min()))
        gap = np.minimum(np.abs(mine.tie_rel - np.where(np.isfinite(ins), ins, 1.0)),
                         np.abs(outs - mine.tie_rel))
        rec["min_gap_to_tol"] = min(rec["min_gap_to_tol"], float(gap.min()))


def run():
    t0 = time.time()
    mine = V.Rule(DESIGN)
    theirs = S.RuleS(design=DESIGN)
    laws = build_laws()
    acc, stats = {}, dict(examples=[])
    gens = [gen_natural(laws), gen_ties(laws), gen_edge(), gen_near(theirs)]
    for g in gens:
        for kind, N, full, d0, d1 in g:
            bucket = kind if kind.startswith(("tie_", "edge_", "near_")) else "natural"
            compare_chunk(acc, bucket, N, full, d0, d1, mine, theirs, stats)
    # per-shot path
    rng = V.rng_of("p1|cells")
    KL = V.load_key_laws()
    cmis, cLE, cLI, ncell_seq = 0, 0.0, 0.0, 0
    for s in range(300):
        q = KL[("H" if s % 2 == 0 else "L", "K-median")][s % 10]
        N = int(rng.choice([5, 17, 100, 1000, 4096]))
        cells = rng.choice(256, size=N, p=q)
        if s % 5 == 0:
            cells = np.sort(cells)
        r_t = theirs.decide_cells(cells)
        full, d0, d1 = mine.split_cells(cells)
        r_m = mine.decide(full, d0, d1)
        ok = (r_t["certified"] == bool(r_m["certified"][0]) and r_t["cert_key"] == int(r_m["cert_key"][0]) and
              r_t["d_hat"] == int(r_m["d_hat"][0]) and r_t["n_pass"] == int(r_m["n_pass"][0]) and
              r_t["indep_reject"] == bool(r_m["indep"][0]) and r_t["d0_key"] == [int(x) for x in r_m["d0_key"][0]])
        cmis += (not ok)
        cLI = max(cLI, abs(r_t["log_EI"] - float(r_m["LI"][0])))
        ncell_seq += 1
    out = dict(design=DESIGN, alphas=ALPHAS, reps=REPS, n_laws=len(laws), seconds=None,
               prereg_sha256_mine=mine.prereg_sha256, prereg_sha256_theirs=theirs.prereg_sha256,
               decide_cells=dict(sequences=ncell_seq, mismatches=cmis, LI_maxabs=cLI),
               buckets={}, examples=stats["examples"][:50])
    tot = dict(tables=0, dec_mismatch_frozen=0, dec_mismatch_any_alpha=0)
    for k, r in acc.items():
        r = dict(r)
        r["N_values"] = sorted(r["N_values"])
        r["min_out_set_rel"] = None if not np.isfinite(r["min_out_set_rel"]) else r["min_out_set_rel"]
        r["min_gap_to_tol"] = None if not np.isfinite(r["min_gap_to_tol"]) else r["min_gap_to_tol"]
        out["buckets"][k] = r
        tot["tables"] += r["tables"]
        tot["dec_mismatch_frozen"] += r["dec_mismatch_frozen"]
        tot["dec_mismatch_any_alpha"] += sum(r["dec_mismatch_by_alpha"].values())
    out["totals"] = tot
    out["seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(HERE, "out", f"p1_compare_{DES}.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    print(json.dumps(dict(design=DESIGN, totals=tot, seconds=out["seconds"], decide_cells=out["decide_cells"],
                          buckets={k: dict(tables=v["tables"], frozen=v["dec_mismatch_frozen"],
                                           alpha=v["dec_mismatch_by_alpha"], LE=v["LE_maxabs"], LI=v["LI_maxabs"],
                                           LI_tie=v["LI_maxabs_tie"], key_mm=v["d0_key_mismatch"],
                                           tie_tables=v["tie_tables"], gap=v["min_gap_to_tol"])
                                   for k, v in out["buckets"].items()}), indent=1, default=float))


if __name__ == "__main__":
    run()
