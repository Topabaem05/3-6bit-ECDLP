"""r2_sim.py -- w14 / PART rule: campaign v4.2 rules (a) duplicate-key block and (b) randomisation p-value on top of the
v4.1 end-to-end simulator (exact dmsim laws, simulation only; nothing is submitted to IBM).

Groups (python -I -B r2_sim.py GROUP [workers]):
  honest   the 9 honest settings on the SAME samples as w13 PART protocol p3_oc.py (same seed tags; the v4.1 numbers
           must reproduce out/p3_oc.json exactly); K-median, K-layered, x1.5 20,000 campaigns each, others 4,000.
           Then the exact-null (H0) families built from these honest samples (post hoc, exact, see below).
  stress   kf_gap stress families on every PUB (copy, mirror, carry-over, reset failure, map:2,8, mul10), the target-only
           positive control and the Job B slot families: the SAME samples as w13 p4_stress.py (v4.1 numbers must
           reproduce out/p4_stress.json); plus new target-only key-independent points, more slot points, the wrong-key
           law, the constructed counterexample C2 and the exact-null families 'all targets = one circuit'.
Every campaign: v4.1 decision path (v41sim.run_batch, unchanged) -> Job B target certification matrix (KEY order, in
memory) -> rule (a) -> v4.2 outcome; rule (b) p-value on every reported (gate RUN_B, Job B VALID) campaign.
'raw' counts use every drawn Job B (counterfactual) regardless of gate / validity.

Exact-null families (target data do not depend on the sealed assignment sigma):
  H0-perm    every campaign: target j runs the circuit of key pi(j) for a uniform permutation pi independent of sigma.
             Built from the honest samples: the certification of target j is that of the honest table of key pi(j)
             in the same campaign (tables of different PUBs are independent, so this is an exact sample).
  H0-iid     target j runs the circuit of an independent uniform key (with replacement); tables taken without reuse
             from the honest K-median pool (exact; each table used once).
  H0-const   every target runs the circuit of one fixed key k0 (k0 = 1, 2, 6) or the KF circuit (run directly).
Output: out/r2_<group>.json (aggregates only, key order; no file IDs).
"""
import math
import os
import sys
import time
from fractions import Fraction
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import sim42 as X  # noqa: E402

V = X.V
CHUNK = 500
REV1 = "6763d569c79bbfc7"                 # rev-1 sha prefix used in the w13 seed tags (same samples)
NEW = "w14rule|ef50bd3bdf0bb0cd"
ALL = ["target", "kat", "kf", "cal"]
ALPHAS = [1 / X.NFACT, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 0.05, 0.1, 0.5]
ALPHA_NAMES = ["1/10!", "1e-6", "1e-5", "1e-4", "1e-3", "1e-2", "0.05", "0.1", "0.5"]

HONEST = [("K-median", 20000), ("K-layered", 20000), ("K-median-x1.5", 20000), ("K-good", 4000), ("K-slow", 4000),
          ("K-mcm3", 4000), ("K-mcm5", 4000), ("K-median-x2", 4000), ("K-median-x2.5", 4000)]


def P4(name, setting, spec, T, group):
    return dict(group=group, name=name, setting=setting, kind="law", spec=spec, T=T, cf=True,
                tag=lambda i, n=name, s=setting: f"p4|{REV1}|{n}|{s}|{i}", w13_point=name)


def NEWP(name, setting, kind, spec, T, group, cf=True):
    return dict(group=group, name=name, setting=setting, kind=kind, spec=spec, T=T, cf=cf,
                tag=lambda i, n=name, s=setting: f"{NEW}|{n}|{s}|{i}", w13_point=None)


STRESS = [
    # --- kf_gap stress families, noise on every PUB (w13 p4 points, same samples) ---------------------------------
    P4("copy eps=0.20", "K-median", dict(family="map", name="copy_id", eps=0.20), 4000, "common"),
    P4("mirror eps=0.20", "K-median", dict(family="map", name="copy_neg", eps=0.20), 4000, "common"),
    P4("copy eps=0.10 (risk window)", "K-layered", dict(family="map", name="copy_id", eps=0.10), 4000, "common"),
    P4("mirror eps=0.10 (risk window)", "K-layered", dict(family="map", name="copy_neg", eps=0.10), 4000, "common"),
    P4("carry_record_all eps=0.40", "K-median", dict(family="carry_record", eps=0.40), 4000, "common"),
    P4("carry_ff_all eps=0.40", "K-median", dict(family="carry_ff_all", eps=0.40), 2000, "common"),
    P4("carry_ff_all eps=0.45 (risk window)", "K-good", dict(family="carry_ff_all", eps=0.45), 2000, "common"),
    P4("reset_fail_all eps=0.50", "K-median", dict(family="reset_fail_all", eps=0.50), 2000, "common"),
    P4("reset_fail_cross eps=0.50", "K-median", dict(family="reset_fail_cross", eps=0.50), 2000, "common"),
    P4("map:2,8 eps=0.45 (rev-1 worst with canaries)", "K-median", dict(family="map", name="map:2,8", eps=0.45),
       10000, "common"),
    P4("map:2,8 eps=0.50", "K-median", dict(family="map", name="map:2,8", eps=0.50), 4000, "common"),
    P4("mul10 eps=0.4725 (rev-1 worst)", "K-good", dict(family="map", name="copy_mul10", eps=0.4725), 20000, "common"),
    P4("mul10 eps=0.3725", "K-median", dict(family="map", name="copy_mul10", eps=0.3725), 10000, "common"),
    P4("mul10 eps=0.3075", "K-layered", dict(family="map", name="copy_mul10", eps=0.3075), 4000, "common"),
    # --- target-only positive control (w13 p4) and Job B slot families (w13 p4, same samples) ---------------------
    P4("positive control: copy eps=0.20 on targets only", "K-median",
       dict(family="map", name="copy_id", eps=0.20, roles=["target"]), 1000, "target_only"),
    P4("slot: copy eps=0.20 on Job B slots 0-9", "K-median",
       dict(family="map", name="copy_id", eps=0.20, roles=ALL, jobs=["B"], b_slots=list(range(10))), 4000, "slot"),
    P4("slot: copy eps=0.20 on Job B slots 0-4", "K-median",
       dict(family="map", name="copy_id", eps=0.20, roles=ALL, jobs=["B"], b_slots=list(range(5))), 4000, "slot"),
    P4("slot: mul10 eps=0.4725 on Job B slots 0-9", "K-good",
       dict(family="map", name="copy_mul10", eps=0.4725, roles=ALL, jobs=["B"], b_slots=list(range(10))), 4000,
       "slot"),
    # --- new: target-only key-independent family (same channel on every TARGET circuit, nothing else noisy) -------
    NEWP("T: copy eps=0.10", "K-median", "law", dict(family="map", name="copy_id", eps=0.10, roles=["target"]), 2000,
         "target_only"),
    NEWP("T: copy eps=0.15", "K-median", "law", dict(family="map", name="copy_id", eps=0.15, roles=["target"]), 2000,
         "target_only"),
    NEWP("T: copy eps=0.30", "K-median", "law", dict(family="map", name="copy_id", eps=0.30, roles=["target"]), 2000,
         "target_only"),
    NEWP("T: copy eps=0.20", "K-layered", "law", dict(family="map", name="copy_id", eps=0.20, roles=["target"]), 2000,
         "target_only"),
    NEWP("T: mirror eps=0.20", "K-median", "law", dict(family="map", name="copy_neg", eps=0.20, roles=["target"]),
         2000, "target_only"),
    NEWP("T: mirror eps=0.30", "K-median", "law", dict(family="map", name="copy_neg", eps=0.30, roles=["target"]),
         2000, "target_only"),
    NEWP("T: mul10 eps=0.3725", "K-median", "law", dict(family="map", name="copy_mul10", eps=0.3725,
                                                         roles=["target"]), 2000, "target_only"),
    NEWP("T: mul10 eps=0.4725", "K-good", "law", dict(family="map", name="copy_mul10", eps=0.4725, roles=["target"]),
         2000, "target_only"),
    NEWP("T: map:2,8 eps=0.45", "K-median", "law", dict(family="map", name="map:2,8", eps=0.45, roles=["target"]),
         2000, "target_only"),
    NEWP("T: carry_record_all eps=0.40", "K-median", "law", dict(family="carry_record", eps=0.40, roles=["target"]),
         2000, "target_only"),
    NEWP("T: carry_ff_all eps=0.40", "K-median", "law", dict(family="carry_ff_all", eps=0.40, roles=["target"]), 2000,
         "target_only"),
    NEWP("T: reset_fail_all eps=0.50", "K-median", "law", dict(family="reset_fail_all", eps=0.50, roles=["target"]),
         2000, "target_only"),
    # --- new: more Job B slot points --------------------------------------------------------------------------------
    NEWP("slot: copy eps=0.30 on Job B slots 0-9", "K-median", "law",
         dict(family="map", name="copy_id", eps=0.30, roles=ALL, jobs=["B"], b_slots=list(range(10))), 4000, "slot"),
    NEWP("slot: copy eps=0.20 on Job B slots 0-9", "K-layered", "law",
         dict(family="map", name="copy_id", eps=0.20, roles=ALL, jobs=["B"], b_slots=list(range(10))), 4000, "slot"),
    # --- new: constructed / sigma-dependent families ----------------------------------------------------------------
    NEWP("wrong-key law d -> d%10+1 (targets only)", "K-median", "wrong_key", None, 2000, "constructed"),
    NEWP("C2: v <- -v on circuits with key not in {2,3}, eps=0.62", "K-median", "c2", dict(eps=0.62), 4000,
         "constructed"),
    # --- new: exact-null families run directly ----------------------------------------------------------------------
    NEWP("H0-const: every target = circuit of key 1", "K-median", "targets_as_key", dict(k0=1), 2000, "h0"),
    NEWP("H0-const: every target = circuit of key 2 (KAT key)", "K-median", "targets_as_key", dict(k0=2), 2000, "h0"),
    NEWP("H0-const: every target = circuit of key 6", "K-median", "targets_as_key", dict(k0=6), 2000, "h0"),
    NEWP("H0-const: every target = KF circuit", "K-median", "targets_as_kf", None, 2000, "h0"),
]

_CTX = {}


def ctx():
    if not _CTX:
        c = X.load_v41()
        _CTX.update(c=c, rs=V.WL.rule()[1], truth=V.Truth())
    return _CTX


def source(sc):
    Q = ctx()
    k = sc["kind"]
    if k == "law":
        return V.LawSource(sc["setting"], sc["spec"], Q["truth"])
    if k == "targets_as_key":
        return X.LawSourceTargetsAs(sc["setting"], "key", sc["spec"]["k0"], Q["truth"], Q["c"])
    if k == "targets_as_kf":
        return X.LawSourceTargetsAs(sc["setting"], "kf", None, Q["truth"], Q["c"])
    if k == "wrong_key":
        return X.LawSourceWrongKey(sc["setting"], Q["truth"], Q["c"])
    if k == "c2":
        return X.LawSourceC2(sc["setting"], sc["spec"]["eps"], Q["truth"])
    raise ValueError(k)


def task(a):
    group, k, T, i = a
    sc = HONEST_SC[k] if group == "honest" else STRESS[k]
    Q = ctx()
    b, C, ran = X.run_batch_cert(Q["c"], source(sc), T, sc["tag"](i), Q["rs"], Q["truth"], counterfactual_B=sc["cf"])
    o = b["per"]["v41"]
    return k, dict(run=b["run_b_v41"], ran=ran, valid=o["valid"], C=C.astype(np.int8), oc41=o["outcome"],
                   n_ok41=o["n_ok"], n_fl41=o["n_false"])


HONEST_SC = [dict(group="honest", name=s, setting=s, kind="law", spec=None, T=T, cf=False,
                  tag=lambda i, s=s: f"p3oc|{REV1}|{s}|{i}", w13_point=s) for s, T in HONEST]


# ============================================================================================ summaries
def pv_summary(fr, ps):
    n = len(ps)
    if n == 0:
        return dict(n=0)
    vals = {}
    for f in fr:
        key = f"{f.numerator}/{f.denominator}"
        vals[key] = vals.get(key, 0) + 1
    table = sorted(([kk, float(eval_frac(kk)), vv] for kk, vv in vals.items()), key=lambda r: r[1])
    le = {}
    for a, nm in zip(ALPHAS, ALPHA_NAMES):
        kk = int((ps <= a * (1 + 1e-12)).sum())
        le[nm] = dict(count=kk, frac=kk / n, wilson95=X.wilson(kk, n))
    return dict(n=n, distinct_values=table[:40], n_distinct=len(table), P_p_le=le,
                quantiles=[float(x) for x in np.quantile(ps, [0.5, 0.9, 0.99])], max=float(ps.max()),
                min=float(ps.min()))


def eval_frac(s):
    a, b = s.split("/")
    return int(a) / int(b)


def summarize(sc, parts):
    run = np.concatenate([p["run"] for p in parts])
    ran = np.concatenate([p["ran"] for p in parts])
    valid = np.concatenate([p["valid"] for p in parts])
    C = np.concatenate([p["C"] for p in parts]).astype(np.int64)
    oc41 = np.concatenate([p["oc41"] for p in parts])
    T = len(run)
    rep = run & ran & valid
    ok41, fl41 = X.counts(C)
    C42 = X.dup_block_arr(C)
    ok42, fl42 = X.counts(C42)
    oc41_re = X.outcome_arr(rep, ok41, fl41)
    assert (oc41_re == oc41).all(), "v4.1 outcome re-derivation"
    oc42 = X.outcome_arr(rep, ok42, fl42)
    removed = (C != 0) & (C42 == 0)
    dup = removed.any(1)
    fr_rm = (removed & (C != X.KEYS[None, :])).sum(1)
    cr_rm = (removed & (C == X.KEYS[None, :])).sum(1)
    # stricter variant (NOT registered): any duplicate -> the whole Job B gives no conclusion
    oc42s = oc42.copy()
    oc42s[rep & dup] = "no-conclusion"
    ident_nodup = bool(((C42 == C)[~dup]).all() and (oc42[~dup] == oc41[~dup]).all())
    succ41, succ42 = oc41 == "success", oc42 == "success"
    names = ("success", "failure-false-certification", "partial", "no-conclusion")
    trans = {f"{a} -> {b}": int(((oc41 == a) & (oc42 == b)).sum()) for a in names for b in names
             if ((oc41 == a) & (oc42 == b)).any()}
    res = dict(name=sc["name"], group=sc["group"], setting=sc["setting"],
               spec=({kk: (vv if kk != "b_slots" else f"{min(vv)}-{max(vv)}") for kk, vv in sc["spec"].items()}
                     if sc["spec"] else None), kind=sc["kind"], trials=T, counterfactual_B=sc["cf"],
               n_reported=int(rep.sum()),
               v41=dict(outcomes={o: int((oc41 == o).sum()) for o in names},
                        false_cert_campaigns=int((oc41 == "failure-false-certification").sum()),
                        false_cert_tables=int(fl41[rep].sum()), correct_tables=int(ok41[rep].sum()),
                        n_success=int(succ41.sum()), wilson95_success=X.wilson(int(succ41.sum()), T)),
               v42=dict(outcomes={o: int((oc42 == o).sum()) for o in names},
                        false_cert_campaigns=int((oc42 == "failure-false-certification").sum()),
                        wilson95_false_cert_campaign=X.wilson(int((oc42 == "failure-false-certification").sum()), T),
                        false_cert_tables=int(fl42[rep].sum()), correct_tables=int(ok42[rep].sum()),
                        n_success=int(succ42.sum()), wilson95_success=X.wilson(int(succ42.sum()), T),
                        campaigns_with_duplicate=int((rep & dup).sum()),
                        tables_blocked=int(removed[rep].sum()), false_removed=int(fr_rm[rep].sum()),
                        correct_removed=int(cr_rm[rep].sum()),
                        failure_campaigns_removed=int(((oc41 == "failure-false-certification") &
                                                        (oc42 != "failure-false-certification")).sum())),
               v42_strict_variant_not_registered=dict(
                   outcomes={o: int((oc42s == o).sum()) for o in names},
                   false_cert_campaigns=int((oc42s == "failure-false-certification").sum())),
               outcome_transitions_v41_to_v42=trans,
               success_identical_per_campaign=bool((succ41 == succ42).all()),
               decisions_identical_when_no_duplicate=ident_nodup,
               raw=dict(job_b_drawn=int(ran.sum()),
                        false_tables_v41=int(fl41[ran].sum()), false_tables_v42=int(fl42[ran].sum()),
                        campaigns_with_false_v41=int(((fl41 > 0) & ran).sum()),
                        campaigns_with_false_v42=int(((fl42 > 0) & ran).sum()),
                        correct_tables_v41=int(ok41[ran].sum()), correct_tables_v42=int(ok42[ran].sum()),
                        campaigns_with_duplicate=int((dup & ran).sum()),
                        false_removed=int(fr_rm[ran].sum()), correct_removed=int(cr_rm[ran].sum())))
    # p-values on reported campaigns (post-block = registered statistic; pre-block for information)
    ps, M, fr = X.pvalues_arr(C42[rep])
    ps0, M0, fr0 = X.pvalues_arr(C[rep])
    if sc["group"] == "h0" and rep.any():
        res["exact_null_check"] = exact_null_check(C42[rep], ps)
    res["pvalue_post_block"] = pv_summary(fr, ps)
    res["pvalue_pre_block_info"] = pv_summary(fr0, ps0)
    if rep.any():
        f42 = fl42[rep] > 0
        res["joint_false_and_p"] = dict(
            reported_with_false_v42=int(f42.sum()),
            false_v42_and_p_le_1e6=int((f42 & (ps <= 1e-6)).sum()),
            false_v42_and_p_le_1e3=int((f42 & (ps <= 1e-3)).sum()),
            no_false_and_p_gt_1e6=int((~f42 & (ps > 1e-6)).sum()),
            max_n_false_with_p_le_1e6=int(fl42[rep][ps <= 1e-6].max()) if (ps <= 1e-6).any() else 0)
    return res, dict(C=C, rep=rep, ran=ran)


# ============================================================================================ exact-null post hoc
_LEVELS = {}


def _levels(r):
    """For a post-block board with r certified (distinct keys): the attainable p-values G_r(m), m = 0..r."""
    if r not in _LEVELS:
        cert = {f"T{i:02d}": (i + 1 if i < r else 0) for i in range(10)}
        N = X.R.null_counts(cert)
        _LEVELS[r] = [Fraction(sum(N[m:]), X.NFACT) if N[m] else None for m in range(11)]
    return _LEVELS[r]


def _binom_pmf(n, q, kmax):
    if q <= 0:
        out = np.zeros(kmax + 1); out[0] = 1.0
        return out
    if q >= 1:
        out = np.zeros(kmax + 1)
        if n <= kmax:
            out[n] = 1.0
        return out
    k = np.arange(kmax + 1)
    lg = np.array([math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) if i <= n else -np.inf
                   for i in k])
    with np.errstate(invalid="ignore"):
        lp = lg + k * math.log(q) + (n - k) * math.log1p(-q)
    return np.where(k <= n, np.exp(lp), 0.0)


def exact_null_check(C42, ps):
    """Validity diagnostic for an exact-null family: conditional on the observed boards, the number of campaigns with
    p <= alpha is a sum of independent Bernoulli(level_r(alpha)) (level = largest attainable p <= alpha).  Returns
    expected count, observed count and the exact tail probabilities P(X >= obs), P(X <= obs) per alpha."""
    r = (np.asarray(C42) != 0).sum(1)
    out = {}
    for a, nm in zip(ALPHAS, ALPHA_NAMES):
        groups = {}
        for rr in np.unique(r):
            lv = [x for x in _levels(int(rr)) if x is not None and float(x) <= a * (1 + 1e-12)]
            groups[int(rr)] = (int((r == rr).sum()), float(max(lv)) if lv else 0.0)
        obs = int((ps <= a * (1 + 1e-12)).sum())
        lam = sum(n * q for n, q in groups.values())
        kmax = int(max(obs, lam + 10 * math.sqrt(lam + 1) + 20))
        pmf = np.zeros(kmax + 1); pmf[0] = 1.0
        for n, q in groups.values():
            pmf = np.convolve(pmf, _binom_pmf(n, q, kmax))[:kmax + 1]
        out[nm] = dict(observed=obs, expected_exact=lam, P_X_ge_obs=float(pmf[obs:].sum()),
                       P_X_le_obs=float(pmf[:obs + 1].sum()), bound_alpha_times_n=a * len(ps))
    return out


def h0_perm(arrs, rng, label):
    C, rep = arrs["C"][arrs["rep"]], None
    n = len(C)
    pi = np.argsort(rng.random((n, 10)), axis=1)                   # uniform permutations, independent of sigma
    Cp = np.take_along_axis(C, pi, axis=1)                         # target j gets the table of key pi(j)+1
    Cp42 = X.dup_block_arr(Cp)
    ps, M, fr = X.pvalues_arr(Cp42)
    ok, fl = X.counts(Cp42)
    fixed = (pi == np.arange(10)[None, :]).sum(1)
    return dict(name=label, n=n, pvalue_post_block=pv_summary(fr, ps), exact_null_check=exact_null_check(Cp42, ps),
                mean_false_tables_per_campaign=float(fl.mean()), mean_correct=float(ok.mean()),
                campaigns_with_false=int((fl > 0).sum()), mean_fixed_points_of_pi=float(fixed.mean()))


def h0_iid(arrs, rng, ncamp, label):
    C = arrs["C"][arrs["ran"]]                                      # pool: honest tables, column k = key k+1
    pools = [C[:, k].copy() for k in range(10)]
    for p in pools:
        rng.shuffle(p)
    ptr = [0] * 10
    keys = rng.integers(0, 10, (ncamp, 10))
    out = np.zeros((ncamp, 10), dtype=np.int64)
    for t in range(ncamp):
        for j in range(10):
            k = keys[t, j]
            if ptr[k] >= len(pools[k]):
                raise RuntimeError("pool exhausted")
            out[t, j] = pools[k][ptr[k]]
            ptr[k] += 1
    C42 = X.dup_block_arr(out)
    ps, M, fr = X.pvalues_arr(C42)
    ok, fl = X.counts(C42)
    ok0, fl0 = X.counts(out)
    return dict(name=label, n=ncamp, pvalue_post_block=pv_summary(fr, ps), exact_null_check=exact_null_check(C42, ps),
                false_tables_v41=int(fl0.sum()), false_tables_v42=int(fl.sum()),
                campaigns_with_false_v41=int((fl0 > 0).sum()), campaigns_with_false_v42=int((fl > 0).sum()),
                max_pool_use=int(max(ptr)), pool_size_min=int(min(len(p) for p in pools)))


def exact_perm_reference():
    """Exact law of p when the certification is a full permutation independent of sigma (perfect certification)."""
    from fractions import Fraction
    cert = {f"T{i:02d}": i + 1 for i in range(10)}
    N = X.R.null_counts(cert)
    le = {}
    for a, nm in zip(ALPHAS, ALPHA_NAMES):
        tot = Fraction(0)
        for h in range(11):
            p = Fraction(sum(N[h:]), X.NFACT)
            if N[h] and p <= Fraction(a) * (1 + Fraction(1, 10 ** 12)):
                tot += Fraction(N[h], X.NFACT)
        le[nm] = float(tot)
    return dict(null_counts=N, P_p_le=le)


def main():
    group = sys.argv[1]
    nw = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    t0 = time.time()
    scs = HONEST_SC if group == "honest" else STRESS
    jobs = [(group, k, min(CHUNK, sc["T"] - i), i) for k, sc in enumerate(scs) for i in range(0, sc["T"], CHUNK)]
    with Pool(nw) as pool:
        res = pool.map(task, jobs, chunksize=1)
    by = {}
    for k, d in res:
        by.setdefault(k, []).append(d)
    w13 = V.loadj(os.path.join(X.R6, "w13_campaign_v4_1", "protocol", "out",
                               "p3_oc.json" if group == "honest" else "p4_stress.json"))
    rows, keep = [], {}
    for k, sc in enumerate(scs):
        r, arrs = summarize(sc, by[k])
        if sc["w13_point"] is not None:                       # same samples as w13: v4.1 numbers must reproduce
            if group == "honest":
                ref = w13["scenarios"][sc["w13_point"]]["v41"]
                r["reproduces_w13"] = bool(ref["outcomes"] == r["v41"]["outcomes"] and
                                           ref["n_success"] == r["v41"]["n_success"])
            else:
                ref = next(p for p in w13["points"] if p["point"] == sc["w13_point"] and p["setting"] == sc["setting"])
                r["reproduces_w13"] = bool(ref["v41"]["outcomes"] == r["v41"]["outcomes"])
        rows.append(r)
        if group == "honest":
            keep[sc["name"]] = arrs
        pv = r["pvalue_post_block"]
        print(f"{sc['name'][:58]:58s} {sc['setting']:14s} T {r['trials']:6d} rep {r['n_reported']:6d} "
              f"FC41 {r['v41']['false_cert_campaigns']:5d} FC42 {r['v42']['false_cert_campaigns']:5d} "
              f"strict {r['v42_strict_variant_not_registered']['false_cert_campaigns']:5d} "
              f"rawF {r['raw']['false_tables_v41']:6d}->{r['raw']['false_tables_v42']:6d} "
              f"succ {r['v41']['n_success']}={r['v42']['n_success']} dup {r['v42']['campaigns_with_duplicate']} "
              f"same {r['decisions_identical_when_no_duplicate']} w13 {r.get('reproduces_w13')} "
              f"P(p<=1e-6) {pv.get('P_p_le', {}).get('1e-6', {}).get('frac')}", flush=True)
    out = dict(group=group, registration_v41_sha256=X.REG41_SHA,
               rule_module_sha256=X.sha256_file(os.path.join(HERE, "rule_v42_extras.py")),
               sim42_sha256=X.sha256_file(os.path.join(HERE, "sim42.py")), rows=rows, trials_total=sum(r["trials"] for r in rows),
               note="aggregates only, KEY order; 'reported' = gate RUN_B (v4.1) and Job B VALID; rule (a) applied "
                    "after v4.1 validity; p-value = rule (b) on the post-block certification")
    if group == "honest":
        rng = np.random.default_rng(V.seed_of("w14rule|h0"))
        out["h0_post_hoc"] = dict(
            perm=[h0_perm(keep[s], rng, f"H0-perm on honest {s}") for s in ("K-median", "K-layered",
                                                                              "K-median-x1.5")],
            iid=[h0_iid(keep["K-median"], rng, 15000, "H0-iid on honest K-median pool")],
            exact_reference_full_permutation=exact_perm_reference())
        for h in out["h0_post_hoc"]["perm"] + out["h0_post_hoc"]["iid"]:
            print(h["name"], "n", h["n"], {a: round(v["frac"], 6) for a, v in h["pvalue_post_block"]["P_p_le"].items()})
    out["sec"] = round(time.time() - t0, 1)
    V.dumpj(out, os.path.join(X.OUT, f"r2_{group}.json"))
    print("sec", out["sec"])


if __name__ == "__main__":
    main()
