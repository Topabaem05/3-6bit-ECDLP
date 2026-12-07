"""e1_equivalence.py -- R6 / X2: rule S v3 (rule_s_v3.py) versus frozen v2 (w6_rigorous/rule_s.py) on >= 1e5 tables.

Claim tested: v3 makes the same decisions as v2; continuous statistics differ only through the D0 key-tie rule.
For every table and both designs (H-direct and L-direct visibilities) the script compares
  * pair log E (90 ordered pairs): must be bitwise equal (same code);
  * frozen-alpha decision fields: certified, cert_key, d_hat, n_pass, passes (10), indep_reject;
  * re-thresholded certification at alpha in {0.1, 0.01, 1e-3, 1e-5, 1e-7, 1e-8} (each version's own statistics);
  * log E_I, and classifies every table by its D0 fits: "tie table" (some component has >= 2 keys within the v3
    tolerance) and "choice-differs table" (v2 argmax != v3 smallest-tied key in some component).  Checks that log E_I
    differs ONLY on choice-differs tables and is bitwise equal elsewhere;
  * relative D0 log-likelihood gaps (distance of every table from the 1e-9 tie boundary) and a float-noise
    perturbation test of the key choice (v3 rule versus v2 argmax).
Table classes: natural (328 laws x 34 N x R tables, N = 1..65,536), single-cell, two-cell per-shot sequences,
constructed exact-tie tables (D0 mirror-symmetric under v -> -v, which ties keys j and 11-j exactly), near-threshold
tables, N = 0, decide_cells / sequential-path parity.
Laws are keyed by true key (no file IDs).  Output: out/e1_equivalence_<H|L>.json, logs/e1_equivalence_<H|L>.log
Run: OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 /Users/topamini/code/양자연구/.venv/bin/python -I e1_equivalence.py H [R]
     (... e1_equivalence.py L [R])
"""
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import x2lib as X  # noqa: E402

S2 = X.import_v2()
S3 = X.import_v3()

NGRID = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 24, 32, 33, 48, 64, 100, 128, 256, 512, 1024, 2048,
         4096, 6144, 8192, 12288, 16384, 32768, 65536]
ALPHAS = [0.1, 0.01, 1e-3, 1e-5, 1e-7, 1e-8]
DELTAS = [1e-13, 1e-12, 1e-11, 1e-10]
FIELDS = ["certified", "cert_key", "d_hat", "n_pass", "indep_reject"]


def law_catalogue():
    laws = []
    for s in X.SPEC6 + X.DEGR_W5:
        for d in range(1, 11):
            laws.append((f"H|{s}", X.h_law(s, d)))
    for s in X.L_SETTINGS:
        for d in range(1, 11):
            laws.append((f"L|{s}", X.l_law(s, d)))
    for tag, fn in (("H", X.h_law), ("L", X.l_law)):
        for s in ("K-median", "K-layered"):
            for d in range(1, 11):
                laws.append((f"prod|{tag}|{s}", X.product_of_marginals(fn(s, d))))
    laws.append(("uniform", np.full(256, 1 / 256)))
    for d in range(1, 11):
        laws.append(("ideal", S3.ideal_joint(d, 4, 4).ravel().copy()))
    for tag, fn in (("H", X.h_law), ("L", X.l_law)):
        for d in range(1, 11):
            laws.append((f"swap|{tag}|K-median", X.transpose_uv(fn("K-median", d))))
    rng = np.random.default_rng(X.seed("e1 dirichlet"))
    for a in (1.0, 0.05):
        for _ in range(10):
            laws.append((f"dirichlet{a}", rng.dirichlet(np.full(256, a))))
    for _ in range(6):
        pa = np.zeros(16)
        pb = np.zeros(16)
        pa[rng.choice(16, rng.integers(1, 4), replace=False)] = 1
        pb[rng.choice(16, rng.integers(1, 4), replace=False)] = 1
        laws.append(("sparse_product", np.outer(pa / pa.sum(), pb / pb.sum()).ravel()))
    for d in range(1, 11):
        laws.append(("mix_adjacent|H|K-median", 0.5 * X.h_law("K-median", d) + 0.5 * X.h_law("K-median", d % 10 + 1)))
    for j in range(1, 6):
        laws.append(("mix_mirror|H|K-median", 0.5 * X.h_law("K-median", j) + 0.5 * X.h_law("K-median", 11 - j)))
    for c in (0, 17, 255):
        q = np.zeros(256)
        q[c] = 1
        laws.append(("point", q))
    for a, b in ((0, 1), (16 * 3 + 5, 16 * 9 + 2), (0, 255)):
        q = np.zeros(256)
        q[a] = q[b] = 0.5
        laws.append(("two_cell", q))
    return laws


class Acc:
    """accumulates comparison statistics for one table class."""

    def __init__(self):
        self.n = 0
        self.pair_neq_tables = 0
        self.pair_maxdiff = 0.0
        self.field_mismatch = {f: 0 for f in FIELDS + ["passes"]}
        self.alpha_mismatch = {str(a): 0 for a in ALPHAS}
        self.alpha_cert_v3 = {str(a): 0 for a in ALPHAS}
        self.li_diff_tables = 0
        self.li_maxdiff = 0.0
        self.li_diff_outside_choice_differs = 0
        self.tie_tables = 0
        self.choice_differs_tables = 0
        self.choice_differs_by_comp = [0, 0]
        self.v2_choice_reproduced_mismatch = 0
        self.li_diff_hist = {}
        self.choice_differs_N = {}
        self.cert_v3 = 0
        self.cert_v2 = 0
        self.near_thr_pair = 0
        self.near_thr_indep = 0
        self.max_gin = 0.0
        self.min_gout = math.inf
        self.n_gin_gt_1e12 = 0
        self.n_gout_lt_1e6 = 0
        self.gin_hist = {}
        self.pert_changes_v3 = {str(d): 0 for d in DELTAS}
        self.pert_changes_v2 = {str(d): 0 for d in DELTAS}
        self.max_li_choice_differs = -math.inf

    def as_dict(self):
        return {k: v for k, v in self.__dict__.items()}


def recert(LE, LI, thr):
    Lm = np.where(np.isnan(LE), np.inf, LE).min(2)
    passes = Lm >= thr
    npass = passes.sum(1)
    d_hat = np.argmax(Lm, axis=1) + 1
    return (npass == 1) & passes[np.arange(len(LE)), d_hat - 1] & (LI >= thr)


def compare(acc, rs2, rs3, full, d0, d1, rng):
    full = np.asarray(full, float)
    d0 = np.asarray(d0, float)
    d1 = np.asarray(d1, float)
    a = rs2.decide_batch(full, d0, d1)
    v2_last = rs2._last_d0[0].copy()            # v2 choice of its LAST component (product_d0), 1-based
    b = rs3.decide_batch(full, d0, d1)
    T = len(full)
    acc.n += T
    LE2, LE3 = a["pair_log_e"], b["pair_log_e"]
    neq = ~np.all((LE2 == LE3) | (np.isnan(LE2) & np.isnan(LE3)), axis=(1, 2))
    acc.pair_neq_tables += int(neq.sum())
    acc.pair_maxdiff = max(acc.pair_maxdiff, float(np.nanmax(np.abs(LE2 - LE3))))
    for f in FIELDS:
        acc.field_mismatch[f] += int((np.asarray(a[f]) != np.asarray(b[f])).sum())
    acc.field_mismatch["passes"] += int(np.any(a["passes"] != b["passes"], axis=1).sum())
    for al in ALPHAS:
        thr = math.log(1 / al)
        c2 = recert(LE2, a["log_EI"], thr)
        c3 = recert(LE3, b["log_EI"], thr)
        acc.alpha_mismatch[str(al)] += int((c2 != c3).sum())
        acc.alpha_cert_v3[str(al)] += int(c3.sum())
    acc.cert_v2 += int(a["certified"].sum())
    acc.cert_v3 += int(b["certified"].sum())
    acc.near_thr_pair += int((np.abs(b["pair_margin"]) < 1.0).sum())
    acc.near_thr_indep += int((np.abs(b["indep_margin"]) < 1.0).sum())
    # ---- D0 fits: v2 argmax versus v3 tie rule, per component
    choice_diff = np.zeros(T, bool)
    tie_any = np.zeros(T, bool)
    for ci, comp in enumerate(rs3.components):
        fit = rs3.d0_fit(comp, d0)
        ll = fit["ll"]
        k2 = np.argmax(ll, axis=1)
        k3 = fit["key0"]
        if ci == len(rs3.components) - 1:
            acc.v2_choice_reproduced_mismatch += int((k2 + 1 != v2_last).sum())
        dif = k2 != k3
        acc.choice_differs_by_comp[ci] += int(dif.sum())
        choice_diff |= dif
        tie_any |= fit["tie_size"] >= 2
        Lmax = ll.max(1, keepdims=True)
        scale = np.maximum(1.0, np.abs(Lmax))
        rel = (Lmax - ll) / scale
        tied = ll >= Lmax - rs3.tie_rel_tol * scale
        gin = np.where(tied, rel, -np.inf).max(1)
        gout = np.where(tied, np.inf, rel).min(1)
        acc.max_gin = max(acc.max_gin, float(gin.max()))
        acc.min_gout = min(acc.min_gout, float(gout.min()))
        acc.n_gin_gt_1e12 += int((gin > 1e-12).sum())
        acc.n_gout_lt_1e6 += int((gout < 1e-6).sum())
        for g in gin[gin > 0]:
            key = str(int(math.floor(math.log10(g))))
            acc.gin_hist[key] = acc.gin_hist.get(key, 0) + 1
        for dl in DELTAS:
            llp = ll + dl * np.maximum(1.0, np.abs(ll)) * rng.uniform(-1, 1, ll.shape)
            k3p, _ = S3.tie_select(llp, rs3.tie_rel_tol)
            acc.pert_changes_v3[str(dl)] += int((k3p != k3).sum())
            acc.pert_changes_v2[str(dl)] += int((np.argmax(llp, axis=1) != k2).sum())
    acc.tie_tables += int(tie_any.sum())
    acc.choice_differs_tables += int(choice_diff.sum())
    dLI = np.abs(a["log_EI"] - b["log_EI"])
    acc.li_diff_tables += int((dLI != 0).sum())
    acc.li_maxdiff = max(acc.li_maxdiff, float(dLI.max()))
    acc.li_diff_outside_choice_differs += int(((dLI != 0) & ~choice_diff).sum())
    if choice_diff.any():
        acc.max_li_choice_differs = max(acc.max_li_choice_differs,
                                        float(np.maximum(a["log_EI"], b["log_EI"])[choice_diff].max()))
        Ns = full.sum(1)[choice_diff]
        for Nv in np.unique(Ns):
            acc.choice_differs_N[str(int(Nv))] = acc.choice_differs_N.get(str(int(Nv)), 0) + int((Ns == Nv).sum())
    for x in dLI[dLI > 0]:
        key = str(int(math.floor(math.log10(x))))
        acc.li_diff_hist[key] = acc.li_diff_hist.get(key, 0) + 1


def split_counts(rs, N, T, Q, rng):
    return S3.sample_split(Q, N, T, rng, rs.split_num, rs.split_den)


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "H"
    R = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    design = X.HD if which == "H" else X.LD
    t0 = time.time()
    rs2 = S2.RuleS(design=design)
    rs3 = S3.RuleS(design=design)
    laws = law_catalogue()
    Qs = np.array([X.norm(q) for _, q in laws])
    accs = {k: Acc() for k in ("natural", "single_cell", "two_cell_seq", "constructed_tie", "near_threshold")}
    rngp = np.random.default_rng(X.seed(f"e1 perturb {which}"))
    log = []

    def say(s):
        print(s, flush=True)
        log.append(s)

    say(f"design {design}: {len(laws)} laws, N grid {len(NGRID)}, R = {R}")
    # ---------------- natural tables: same data for both designs (seed does not depend on the design)
    for N in NGRID:
        rng = np.random.default_rng(X.seed(f"e1 natural N={N}"))
        F, D0, D1 = [], [], []
        for Q in Qs:
            f, a, b = split_counts(rs3, N, R, Q, rng)
            F.append(f)
            D0.append(a)
            D1.append(b)
        compare(accs["natural"], rs2, rs3, np.concatenate(F), np.concatenate(D0), np.concatenate(D1), rngp)
    say(f"natural done: {accs['natural'].n} tables, {time.time() - t0:.0f} s")
    # ---------------- single-cell tables
    cells = [0, 1, 17, 34, 136, 255, 16 * 7 + 9, 16 * 12 + 3]
    for N in NGRID:
        n0, n1 = rs3.split_sizes(N)
        F = np.zeros((len(cells), 256))
        D0 = np.zeros_like(F)
        D1 = np.zeros_like(F)
        for i, c in enumerate(cells):
            F[i, c], D0[i, c], D1[i, c] = N, n0, n1
        compare(accs["single_cell"], rs2, rs3, F, D0, D1, rngp)
    # ---------------- two-cell per-shot sequences (counts via counts_from_cells, also checks decide_cells parity)
    rng = np.random.default_rng(X.seed("e1 two-cell"))
    cells_parity = 0
    cells_parity_mismatch = 0
    for N in NGRID:
        F, D0, D1 = [], [], []
        for _ in range(20):
            x, y = rng.choice(256, 2, replace=False)
            seq = np.where(rng.random(N) < rng.uniform(0.05, 0.95), x, y)
            f, a, b = rs3.counts_from_cells(seq)
            f2, a2, b2 = rs2.counts_from_cells(seq)
            assert np.array_equal(f, f2) and np.array_equal(a, a2) and np.array_equal(b, b2)
            F.append(f)
            D0.append(a)
            D1.append(b)
        compare(accs["two_cell_seq"], rs2, rs3, np.array(F), np.array(D0), np.array(D1), rngp)
    # decide_cells parity on random sequences from the law catalogue
    for t in range(300):
        N = int(rng.choice([1, 2, 7, 16, 100, 1000, 5000, 8192]))
        Q = Qs[rng.integers(len(Qs))]
        seq = rng.choice(256, N, p=Q)
        r2 = rs2.decide_cells(seq)
        r3 = rs3.decide_cells(seq)
        cells_parity += 1
        same = all(r2[k] == r3[k] for k in ("d_hat", "certified", "cert_key", "n_pass", "passes", "indep_reject", "N",
                                             "n0", "n1")) and r2["pair_log_e"] == r3["pair_log_e"]
        cells_parity_mismatch += int(not same)
    seq_maxdiff = 0.0
    fc_mismatch = 0
    for t in range(40):
        Q = X.h_law("K-median", int(rng.integers(1, 11))) if which == "H" else X.l_law("K-median", int(rng.integers(1, 11)))
        seq = rng.choice(256, 3000, p=Q)
        for j in (1, 5, 10):
            p2 = rs2.pair_log_e_sequential(seq, j)
            p3 = rs3.pair_log_e_sequential(seq, j)
            seq_maxdiff = max(seq_maxdiff, float(np.abs(p2 - p3).max()))
            fc_mismatch += int(rs2.first_crossing(seq, j) != rs3.first_crossing(seq, j))
    say(f"edge (single/two-cell/cells) done, {time.time() - t0:.0f} s")
    # ---------------- constructed exact-tie tables: D0 = s + mirror_v(s), keys j and 11-j tie exactly
    tie_laws = ([X.h_law("K-median", d) for d in range(1, 11)] + [X.h_law("K-median-x2", d) for d in range(1, 11)]
                + [X.product_of_marginals(X.h_law("K-median", d)) for d in range(1, 11)] + [np.full(256, 1 / 256)])
    if which == "L":
        tie_laws = ([X.l_law("K-median", d) for d in range(1, 11)] + [X.l_law("K-median-x2", d) for d in range(1, 11)]
                    + [X.product_of_marginals(X.l_law("K-median", d)) for d in range(1, 11)]
                    + [np.full(256, 1 / 256)])
    rng = np.random.default_rng(X.seed(f"e1 constructed tie {which}"))
    for N in NGRID:
        n0, n1 = rs3.split_sizes(N)
        if n0 < 2 or n0 % 2:
            continue
        F, D0, D1 = [], [], []
        for Q in tie_laws:
            s = rng.multinomial(n0 // 2, X.norm(Q), size=3)
            a = s + X.mirror_v(s)
            b = rng.multinomial(n1, X.norm(Q), size=3) if n1 > 0 else np.zeros((3, 256), np.int64)
            F.append(a + b)
            D0.append(a)
            D1.append(b)
        compare(accs["constructed_tie"], rs2, rs3, np.concatenate(F), np.concatenate(D0), np.concatenate(D1), rngp)
    say(f"constructed ties done, {time.time() - t0:.0f} s")
    # ---------------- near-threshold tables
    if which == "H":
        groups = [("K-median", [384, 512, 640, 768]), ("K-layered", [1024, 1536, 2048]),
                  ("K-median-x1.5", [3072, 4096, 5120]), ("K-median-x2", [12288, 16384, 20480])]
        lawf = X.h_law
    else:
        groups = [("K-median", [2048, 3072, 4096]), ("K-layered", [6144, 8192, 10240]),
                  ("K-median-x1.5", [24576, 32768]), ("K-mcm5", [4096, 6144])]
        lawf = X.l_law
    rng = np.random.default_rng(X.seed(f"e1 near threshold {which}"))
    for s, Ns in groups:
        for N in Ns:
            F, D0, D1 = [], [], []
            for d in range(1, 11):
                f, a, b = split_counts(rs3, N, 60, lawf(s, d), rng)
                F.append(f)
                D0.append(a)
                D1.append(b)
            compare(accs["near_threshold"], rs2, rs3, np.concatenate(F), np.concatenate(D0), np.concatenate(D1), rngp)
    say(f"near threshold done, {time.time() - t0:.0f} s")
    # ---------------- N = 0
    z = np.zeros((1, 256))
    out0 = {}
    for name, rs in (("v2", rs2), ("v3", rs3)):
        try:
            r = rs.decide_batch(z, z, z)
            out0[name] = dict(certified=bool(r["certified"][0]), log_EI=float(r["log_EI"][0]),
                              n_pass=int(r["n_pass"][0]))
        except Exception as e:  # noqa: BLE001
            out0[name] = dict(error=type(e).__name__)
    total = sum(a.n for a in accs.values())
    res = dict(design=design, R=R, n_laws=len(laws), law_groups=sorted({n for n, _ in laws}), N_grid=NGRID,
               alphas=ALPHAS, perturb_deltas=DELTAS, total_tables=total,
               classes={k: a.as_dict() for k, a in accs.items()},
               decide_cells_parity=dict(n=cells_parity, mismatches=cells_parity_mismatch),
               sequential_path=dict(max_abs_diff=seq_maxdiff, first_crossing_mismatch=fc_mismatch, n_paths=120),
               N0=out0, prereg_v3_sha256=rs3.prereg_sha256, seconds=time.time() - t0)
    allacc = list(accs.values())
    res["summary"] = dict(
        total_tables=total,
        pair_log_e_not_bitwise_equal=sum(a.pair_neq_tables for a in allacc),
        frozen_alpha_decision_mismatches={f: sum(a.field_mismatch[f] for a in allacc) for f in FIELDS + ["passes"]},
        rethreshold_mismatches={str(al): sum(a.alpha_mismatch[str(al)] for a in allacc) for al in ALPHAS},
        log_EI_diff_tables=sum(a.li_diff_tables for a in allacc),
        log_EI_diff_outside_choice_differs=sum(a.li_diff_outside_choice_differs for a in allacc),
        choice_differs_tables=sum(a.choice_differs_tables for a in allacc),
        tie_tables=sum(a.tie_tables for a in allacc),
        log_EI_max_abs_diff=max(a.li_maxdiff for a in allacc),
        v2_choice_reproduction_mismatch=sum(a.v2_choice_reproduced_mismatch for a in allacc),
        certified_v3=sum(a.cert_v3 for a in allacc), certified_v2=sum(a.cert_v2 for a in allacc))
    with open(os.path.join(X.HERE, "out", f"e1_equivalence_{which}.json"), "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True, default=float)
    say(json.dumps(res["summary"], indent=1, default=float))
    with open(os.path.join(X.HERE, "logs", f"e1_equivalence_{which}.log"), "w") as fh:
        fh.write("\n".join(log) + "\n")


if __name__ == "__main__":
    main()
