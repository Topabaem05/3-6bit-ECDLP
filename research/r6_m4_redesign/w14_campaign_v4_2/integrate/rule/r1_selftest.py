"""r1_selftest.py -- w14 / PART rule: self-test of rule_v42_extras.py (exact null by three methods, rule (a) lemmas,
vectorised-vs-module identity, input validation).  Synthetic IDs only (T00..T09); no sealed file is read.

Checks
  1. Null counts N_h of M for every multiplicity class of the certification board (all partitions of r <= 10 cells
     over distinct keys, 139 classes) by (i) rook polynomial, (ii) Ryser permanent (both inside the module), (iii) full
     enumeration of the 10! = 3,628,800 bijections (numpy).  Plus 300 random labelled certifications (random rows,
     random keys, duplicates allowed): enumeration = module = sim42 canonical-signature cache (labelling invariance).
  2. Known values: 10/10 -> 1/10!; 9 certified correct -> 1/10!; 8 correct + 2 uncertified -> 2/10!; a permutation
     with 8 fixed points -> 46/10!; 10 targets on one key -> p = 1.
  3. Exact validity on the null: for every class and every attainable M, P_sigma(p <= p(M)) = p(M) (enumeration).
  4. Rule (a): unit cases; vectorised dup_block_arr == module on 200,000 random rows; lemmas on random rows with a
     random sealed bijection: (L1) a duplicate group has at most one correct member, (L2) false removed >= correct
     removed in every row, (L3) n_false never increases, nothing is added, (L4) a fully correct row is unchanged and the
     success event is identical, (L5) rows without a duplicate are unchanged.
  5. Validation: malformed inputs raise ValueError.
  7. (v2, w14 PART integrate fixes F10 / F11) NOT COMPUTED path: with the exact computation forced to fail, the
     statuses, the duplicate block and the outcome are unchanged and p = "NOT COMPUTED"; 'partial (DUPLICATE_KEY)'
     label; J and DUPLICATE_KEY (THEOREM_v4_2 Corollary B2.2): every certification vector with >= 8 correct coordinates
     under sigma = identity (4,601 vectors) is enumerated; every J-and-DUP vector has r = 8, one blocked pair, one false
     and one correct certification removed, p = 2/10! and the label 'partial (DUPLICATE_KEY)'.
Integrate copy: the module is the v2 copy next to this file; sim42 is imported READ-ONLY from the ORIGINAL PART rule
directory (w14_campaign_v4_2/rule, bytecode off); output integrate/out/r1_selftest_v2.json.
Run: python -I -B rule/r1_selftest.py
"""
import json
import math
import os
import sys
import time
from fractions import Fraction

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ORIG_RULE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "rule")       # w14_campaign_v4_2/rule (read-only)
sys.path.append(ORIG_RULE)
import numpy as np  # noqa: E402

import rule_v42_extras as R  # noqa: E402

N = 10
NF = math.factorial(N)
IDS = [f"T{i:02d}" for i in range(N)]


def all_perms(n):
    P = np.zeros((1, 0), dtype=np.int8)
    for k in range(n):
        parts = [np.insert(P, pos, k, axis=1) for pos in range(k + 1)]
        P = np.concatenate(parts, axis=0)
    return P                                            # (n!, n), entries 0..n-1


def partitions(r, maxpart=None):
    maxpart = r if maxpart is None else maxpart
    if r == 0:
        yield ()
        return
    for first in range(min(r, maxpart), 0, -1):
        for rest in partitions(r - first, first):
            yield (first,) + rest


def enum_counts(perms1, c):
    """perms1: (n!, n) keys 1..n; c: length-n array of certified keys (0 = none) -> N_h by enumeration."""
    hits = (perms1 == np.asarray(c, dtype=np.int8)[None, :]).sum(1)
    return np.bincount(hits, minlength=N + 1).tolist()


def cert_of(arr):
    return {IDS[i]: int(arr[i]) for i in range(N)}


def main():
    t0 = time.time()
    out = {}
    perms1 = (all_perms(N) + 1).astype(np.int8)
    assert perms1.shape == (NF, N)
    assert len({tuple(r) for r in perms1[:: 9973]}) == len(perms1[:: 9973])
    # ---------------------------------------------------------------- 1 + 3: all multiplicity classes
    classes = []
    worst_validity_gap = 0.0
    for r in range(0, N + 1):
        for lam in partitions(r):
            c = np.zeros(N, dtype=np.int64)
            row = 0
            for key, m in enumerate(lam, start=1):
                c[row:row + m] = key
                row += m
            Ne = enum_counts(perms1, c)
            Nr = R.hit_counts_rook(cert_of(c))
            Np = R.hit_counts_permanent(cert_of(c))
            Np = (Np + [0] * (N + 1))[:N + 1]
            Nm = R.null_counts(cert_of(c))
            ok = Ne == Nr == Np == Nm
            # exact validity: for each attainable M, P(p <= p(M)) = p(M)
            attain = [h for h in range(N + 1) if Ne[h] > 0]
            pv = {h: Fraction(sum(Ne[h:]), NF) for h in attain}
            for h in attain:
                prob = sum(Fraction(Ne[g], NF) for g in attain if pv[g] <= pv[h])
                assert prob == pv[h], "validity identity"
                worst_validity_gap = max(worst_validity_gap, float(prob - pv[h]))
            classes.append(dict(r=r, multiplicities=list(lam), counts_equal=ok, null_counts=Ne))
    out["classes"] = dict(n_classes=len(classes), all_three_methods_equal=all(x["counts_equal"] for x in classes),
                          max_P_p_le_alpha_minus_alpha=worst_validity_gap,
                          examples=[x for x in classes if x["multiplicities"] in ([], [1] * 10, [10], [2, 2, 1],
                                                                                   [1] * 8, [1] * 9)])
    # random labelled certifications (labelling invariance, sim42 cache)
    import sim42  # noqa: E402  (imports the w13 simulator read-only; used here only for _p_of)
    rng = np.random.default_rng(20261207)
    n_rand, bad = 300, 0
    for i in range(n_rand):
        c = np.where(rng.random(N) < rng.random(), rng.integers(1, N + 1, N), 0)
        true = rng.permutation(N) + 1
        Ne = enum_counts(perms1, c)
        if Ne != R.null_counts(cert_of(c)):
            bad += 1
        res = R.perm_pvalue(cert_of(c), cert_of(true))
        M = int((c == true).sum())
        p_enum = Fraction(int(((perms1 == c[None, :].astype(np.int8)).sum(1) >= M).sum()), NF)
        ps, Ms, fr = sim42.pvalues_arr(c[None, :], true)
        if not (res["M_obs"] == M == int(Ms[0]) and Fraction(res["p"]) == p_enum == fr[0]):
            bad += 1
    out["random_labelled"] = dict(n=n_rand, mismatches=bad)
    # ---------------------------------------------------------------- 2 known values
    ident = np.arange(1, N + 1)
    kv = {}
    kv["10_of_10"] = R.perm_pvalue(cert_of(ident), cert_of(ident))["p"]
    c9 = ident.copy(); c9[0] = 0
    kv["9_correct_1_uncert"] = R.perm_pvalue(cert_of(c9), cert_of(ident))["p"]
    c8 = ident.copy(); c8[:2] = 0
    kv["8_correct_2_uncert"] = R.perm_pvalue(cert_of(c8), cert_of(ident))["p"]
    c7 = ident.copy(); c7[:3] = 0
    kv["7_correct_3_uncert"] = R.perm_pvalue(cert_of(c7), cert_of(ident))["p"]
    sw = ident.copy(); sw[[0, 1]] = sw[[1, 0]]
    kv["8_fixed_points_one_swap"] = R.perm_pvalue(cert_of(sw), cert_of(ident))["p"]
    one = np.full(N, 1)
    kv["all_on_key_1_pre_block"] = R.perm_pvalue(cert_of(one), cert_of(ident))["p"]
    kv["all_on_key_1_post_block"] = R.perm_pvalue(R.dup_key_block(cert_of(one))["cert"], cert_of(ident))["p"]
    kv["none_certified"] = R.perm_pvalue(cert_of(np.zeros(N, int)), cert_of(ident))["p"]
    expect = {"10_of_10": f"1/{NF}", "9_correct_1_uncert": f"1/{NF}", "8_correct_2_uncert": "1/1814400",
              "7_correct_3_uncert": "1/604800", "8_fixed_points_one_swap": str(Fraction(46, NF)),
              "all_on_key_1_pre_block": "1/1", "all_on_key_1_post_block": "1/1", "none_certified": "1/1"}
    out["known_values"] = dict(values=kv, expected=expect, all_ok=all(kv[k] == expect[k] for k in expect),
                               p_10_of_10_float=1 / NF)
    # ---------------------------------------------------------------- 4 rule (a)
    unit = []
    u1 = R.dup_key_block({"T00": 3, "T01": 3, "T02": 5, "T03": None, "T04": 0, "T05": 7, "T06": 7, "T07": 7,
                          "T08": 1, "T09": 2})
    unit.append(u1["blocked"] == ["T00", "T01", "T05", "T06", "T07"] and u1["duplicate_keys"] == [3, 7]
                and u1["cert"]["T02"] == 5 and u1["cert"]["T08"] == 1 and u1["n_certified_out"] == 3)
    u2 = R.dup_key_block(cert_of(ident))
    unit.append(u2["n_blocked"] == 0 and u2["cert"] == cert_of(ident))
    u3 = R.dup_key_block(cert_of(np.zeros(N, int)))
    unit.append(u3["n_blocked"] == 0)
    st = R.target_statuses_v42({"T00": 1, "T01": 1, "T02": 3, "T03": 4, "T04": 6, "T05": 0, "T06": 7, "T07": 8,
                                "T08": 9, "T09": 10}, cert_of(ident))
    unit.append(st["n_blocked"] == 2 and st["n_false_removed"] == 1 and st["n_correct_removed"] == 1
                and st["n_false"] == 1 and st["n_correct"] == 6 and st["outcome"] == "failure-false-certification"
                and st["status"]["T00"] == "BLOCKED_DUPLICATE" and st["status"]["T04"] == "FALSE_CERTIFICATION")
    st2 = R.target_statuses_v42(cert_of(ident), cert_of(ident))
    unit.append(st2["outcome"] == "success" and st2["randomisation"]["p"] == f"1/{NF}")
    dec = {"tables": {"T00": dict(status="ANALYZED", certified=True, cert_key=4),
                      "T01": dict(status="ANALYZED", certified=False, cert_key=0),
                      "T02": dict(status="MISSING", certified=False, cert_key=0),
                      "K00": dict(status="ANALYZED", certified=True, cert_key=2)}}
    ck = R.certified_keys_from_decode(dec, ["T00", "T01", "T02", "T03"])
    unit.append(ck == {"T00": 4, "T01": None, "T02": None, "T03": None})
    out["rule_a_unit"] = dict(n=len(unit), all_ok=all(unit))
    # vectorised identity + lemmas
    T = 200000
    dup_rate = rng.random(T)
    C = np.where(rng.random((T, N)) < 0.8, rng.integers(1, N + 1, (T, N)), 0)
    keepc = rng.random((T, N)) < (1 - dup_rate[:, None])          # many rows close to correct
    C = np.where(keepc, np.arange(1, N + 1)[None, :], C)
    C42 = sim42.dup_block_arr(C)
    mism = 0
    for t in range(0, T, 997):
        if [v for v in R.dup_key_block(cert_of(C[t]))["cert"].values()] != C42[t].tolist():
            mism += 1
    truth = np.arange(1, N + 1)[None, :]
    okb, flb = (C == truth).sum(1), ((C != 0) & (C != truth)).sum(1)
    oka, fla = (C42 == truth).sum(1), ((C42 != 0) & (C42 != truth)).sum(1)
    removed = (C != 0) & (C42 == 0)
    fr = (removed & (C != truth)).sum(1)
    cr = (removed & (C == truth)).sum(1)
    # L1: in each duplicate group at most one correct member
    l1 = True
    for t in range(0, T, 499):
        for k in set(C[t][C[t] != 0].tolist()):
            g = np.where(C[t] == k)[0]
            if len(g) >= 2 and int((C[t][g] == truth[0][g]).sum()) > 1:
                l1 = False
    nodup = ~(removed.any(1))
    out["rule_a_vectorised"] = dict(
        rows=T, rows_checked_against_module=len(range(0, T, 997)), mismatches=mism,
        rows_with_duplicate=int((~nodup).sum()),
        L1_at_most_one_correct_per_group=l1,
        L2_false_removed_ge_correct_removed=bool((fr >= cr).all()),
        L3_no_new_certification=bool(((C42 == 0) | (C42 == C)).all()),
        L3_n_false_not_increased=bool((fla <= flb).all()),
        L4_success_identical=bool(np.array_equal(okb == N, oka == N)),
        L5_no_duplicate_rows_unchanged=bool((C42[nodup] == C[nodup]).all()),
        total_false_removed=int(fr.sum()), total_correct_removed=int(cr.sum()))
    # ---------------------------------------------------------------- 5 validation
    bad_inputs = [
        lambda: R.dup_key_block({}),
        lambda: R.dup_key_block({"T00": 11}),
        lambda: R.dup_key_block({"T00": 1.0}),
        lambda: R.dup_key_block({"T00": True}),
        lambda: R.perm_pvalue(cert_of(ident), {**cert_of(ident), "T09": 1}),        # not a bijection
        lambda: R.perm_pvalue(cert_of(ident), {k: v for k, v in cert_of(ident).items() if k != "T09"}),
        lambda: R.perm_pvalue({**cert_of(ident), "T09": 12}, cert_of(ident)),
        lambda: R.perm_pvalue(cert_of(ident), {**cert_of(ident), "T09": 0}),
        lambda: R.hit_counts_rook({"T00": 1}),
        lambda: R.perm_pvalue(cert_of(ident), {k: v + 1 for k, v in cert_of(ident).items()}, R.KEY_SET_R11),
        lambda: R.certified_keys_from_decode({"tables": {"T00": dict(status="ANALYZED", certified=True,
                                                                      cert_key=0)}}, ["T00"]),
        lambda: R.certified_keys_from_decode({}, ["T00"]),
    ]
    raised = 0
    for f in bad_inputs:
        try:
            f()
        except ValueError:
            raised += 1
    out["validation"] = dict(n=len(bad_inputs), raised_ValueError=raised)
    # ---------------------------------------------------------------- 6 post-block table p(r, M) and the 1e-6 reading
    tab, equiv, min_p_false = [], True, None
    for r in range(N + 1):
        cert = {IDS[i]: (i + 1 if i < r else 0) for i in range(N)}
        Nc = R.null_counts(cert)
        for M in range(r + 1):
            if Nc[M] == 0:
                continue                                  # not attainable (e.g. r = 10, M = 9)
            pf = Fraction(sum(Nc[M:]), NF)
            f = r - M
            tab.append(dict(r=r, M=M, f=f, p=f"{pf.numerator}/{pf.denominator}", p_float=float(pf)))
            if (pf <= Fraction(1, 10 ** 6)) != (f == 0 and r >= 8):
                equiv = False
            if f >= 1 and (min_p_false is None or pf < min_p_false):
                min_p_false = pf
    out["post_block_table"] = dict(rows=tab, p_le_1e6_iff_no_false_and_r_ge_8=equiv,
                                   min_p_given_a_false_certification=f"{min_p_false.numerator}/{min_p_false.denominator}",
                                   min_p_given_a_false_certification_float=float(min_p_false))
    # ---------------------------------------------------------------- 7 v2: NOT COMPUTED path, label, J and DUP
    import itertools
    v2 = {}
    dupc = cert_of(ident)
    dupc["T09"] = 9                                       # targets 8, 9 (0-based) certified with key 9: J and DUP
    a = R.target_statuses_v42(dupc, cert_of(ident))
    v2["J_and_DUP_example"] = dict(outcome=a["outcome"], outcome_base=a["outcome_base"], flags=a["flags"],
                                   n_false_removed=a["n_false_removed"], n_correct_removed=a["n_correct_removed"],
                                   p=a["randomisation"]["p"])
    orig_nc = R.null_counts

    def broken(*_a, **_k):
        raise ValueError("rook-polynomial and permanent counts differ (fail closed)")
    same = True
    for c_ in (dupc, cert_of(ident), cert_of(sw), cert_of(c8), cert_of(np.zeros(N, int))):
        good = R.target_statuses_v42(c_, cert_of(ident))
        R.null_counts = broken
        try:
            bad_ = R.target_statuses_v42(c_, cert_of(ident))
        finally:
            R.null_counts = orig_nc
        keep = ("status", "n_correct", "n_false", "n_blocked", "n_false_removed", "n_correct_removed", "outcome",
                "outcome_base", "flags", "duplicate_flag")
        same &= all(good[k] == bad_[k] for k in keep) and bad_["randomisation"]["p"] == R.NOT_COMPUTED and \
            bad_["randomisation"]["computed"] is False and good["randomisation"]["computed"] is True
    v2["not_computed_keeps_statuses_and_outcome"] = bool(same)
    jd, j_all, bad_jd = 0, 0, 0
    lab_ok = True
    for nc in range(0, 3):                                 # number of incorrect coordinates (>= 8 correct)
        for pos in itertools.combinations(range(N), nc):
            choices = [[v for v in range(0, N + 1) if v != i + 1] for i in pos]
            for vals in itertools.product(*choices):
                c_ = ident.copy()
                for i, v in zip(pos, vals):
                    c_[i] = v
                st_ = R.target_statuses_v42(cert_of(c_), cert_of(ident))
                pf = Fraction(st_["randomisation"]["p"])
                J = pf <= Fraction(1, 10 ** 6)
                j_all += int(J)
                if J and st_["duplicate_flag"]:
                    jd += 1
                    if not (st_["n_blocked"] == 2 and st_["n_false_removed"] == 1 and st_["n_correct_removed"] == 1
                            and st_["blocked"]["n_certified_out"] == 8 and pf == Fraction(2, NF)
                            and st_["outcome"] == R.PARTIAL_DUP and st_["n_false"] == 0):
                        bad_jd += 1
                if st_["outcome_base"] == "partial":
                    lab_ok &= st_["outcome"] == (R.PARTIAL_DUP if st_["duplicate_flag"] else "partial")
                else:
                    lab_ok &= st_["outcome"] == st_["outcome_base"]
    v2["enumeration_ge8_correct"] = dict(n_vectors=sum(math.comb(N, k) * N ** k for k in range(3)), n_J=j_all,
                                         n_J_and_DUP=jd, J_and_DUP_violating_B2_23=bad_jd, labels_ok=bool(lab_ok))
    v2["all_ok"] = bool(v2["J_and_DUP_example"]["outcome"] == R.PARTIAL_DUP and
                        v2["J_and_DUP_example"]["p"] == "1/1814400" and v2["not_computed_keeps_statuses_and_outcome"]
                        and bad_jd == 0 and jd > 0 and lab_ok)
    out["v2_checks"] = v2
    out["all_ok"] = bool(out["v2_checks"]["all_ok"] and out["post_block_table"]["p_le_1e6_iff_no_false_and_r_ge_8"] and out["classes"]["all_three_methods_equal"] and out["random_labelled"]["mismatches"] == 0
                         and out["known_values"]["all_ok"] and out["rule_a_unit"]["all_ok"]
                         and out["rule_a_vectorised"]["mismatches"] == 0
                         and all(v for k, v in out["rule_a_vectorised"].items() if k.startswith("L"))
                         and raised == len(bad_inputs))
    out["module_sha256"] = sim42.sha256_file(os.path.join(HERE, "rule_v42_extras.py"))
    out["sec"] = round(time.time() - t0, 1)
    out["sim42_imported_from"] = os.path.relpath(sim42.__file__, os.path.dirname(os.path.dirname(HERE)))
    with open(os.path.join(os.path.dirname(HERE), "out", "r1_selftest_v2.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("classes", out["classes"]["n_classes"], out["classes"]["all_three_methods_equal"], "| random", bad,
          "| known", out["known_values"]["all_ok"], kv, "| unit", out["rule_a_unit"], "| vec",
          {k: v for k, v in out["rule_a_vectorised"].items()}, "| validation", raised, "/", len(bad_inputs),
          "| 1e-6 reading", equiv, "min p with a false", out["post_block_table"]["min_p_given_a_false_certification"],
          "| v2", out["v2_checks"], "| ALL", out["all_ok"], "| sec", out["sec"])


if __name__ == "__main__":
    main()
