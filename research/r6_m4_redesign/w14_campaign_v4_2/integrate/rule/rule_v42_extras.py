"""rule_v42_extras.py -- campaign v4.2 (decision H-D7 item 3): two zero-cost referee rules on the Job B target claims.

Standard library only.  Nothing here reads a file, submits anything, or needs credentials.

(a) Duplicate-key blocking  -- dup_key_block(cert)
    Input: the certified keys of the TARGET PUBs of one valid Job B (target ID -> certified key, or None / 0 when rule S
    (after the order guard) certified nothing).  Replica KATs, KF and canaries are not inputs.
    Rule: if two or more target IDs are certified with the same key, NONE of them is certified (status
    BLOCKED_DUPLICATE); every other certification is kept unchanged.
    Reason: the sealed assignment sigma (target ID -> key) is a bijection, so two targets certified with the same key
    cannot both be correct; at least one of them is a false certification.
    The rule does not read sigma.  It can therefore be applied (and published) BEFORE the sealed map is opened.
    It only removes certifications: every reported false certification under v4.2 is also one under v4.1, and the
    event 'all 10 targets certified correctly' is identical under v4.1 and v4.2 (a correct full certification is a
    bijection and has no duplicate).

(b) Randomisation statistic  -- perm_pvalue(cert, true_map)
    cert      : the certification map AFTER rule (a) (target ID -> certified key or None / 0).
    true_map  : the sealed assignment sigma (target ID -> key), a bijection onto the key set (opened by the referee).
    M_obs     = #{ i : cert[i] == true_map[i] } (number of targets certified with their sealed key).
    p         = P( M_sigma' >= M_obs ),  sigma' uniform over all n! bijections target IDs -> key set, cert held fixed.
    The null distribution of M_sigma' depends only on cert.  It is computed EXACTLY in integers by two independent
    methods that must agree (else ValueError, fail closed):
      1. rook polynomial / inclusion-exclusion: with m_k = #{i : cert[i] == k}, the rook numbers of the board
         {(i, cert[i])} are r_j = e_j(m_1, ..., m_n) and N_h = sum_{j >= h} (-1)^(j-h) C(j, h) r_j (n - j)!;
      2. permanent: per(A(x)) = sum_h N_h x^h for A[i][k] = x if cert[i] == k else 1, by Ryser's formula over integer
         polynomials.
    (Full enumeration of the 10! bijections is the third check, run in the self-test r1_selftest.py.)
    Validity: if, conditional on the non-target sealed information S0, (R) sigma is uniform over the n! bijections and
    (H0) the joint law of all campaign data D does not depend on sigma, then P(p <= alpha | S0) <= alpha for every
    alpha, also conditional on any reporting event that is a function of (D, S0) (gate RUN_B, Job B VALID).  No class
    (i)/(ii) assumption is used.  10/10 correct gives p = 1/10! (about 2.76e-7).
    It does NOT give per-key guarantees: under key-dependent signal plus key-independent dependence H0 is false and p
    can be small while some certified keys are false.  It is void if sigma is not uniform or leaked (RULE_V42_NOTE.md).
"""
from __future__ import annotations

import math
from fractions import Fraction
from itertools import combinations

MODULE = "rule_v42_extras"
MODULE_VERSION = "1"
DOMAIN = "r6-campaign-v4.2|rule|dup-key-block+randomisation-p|v1"
KEY_SET_R11 = tuple(range(1, 11))
STATUS = ("CERTIFIED_CORRECT", "FALSE_CERTIFICATION", "NOT_CERTIFIED", "BLOCKED_DUPLICATE")


# ============================================================================================ helpers
def _norm_key(v):
    """None / 0 -> 0 (not certified); bool and non-integers are rejected."""
    if v is None:
        return 0
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError(f"certified key must be an int or None, got {type(v).__name__}")
    return int(v)


def _check_cert(cert, key_set):
    if not isinstance(cert, dict) or not cert:
        raise ValueError("cert must be a non-empty dict target ID -> certified key")
    ks = set(key_set)
    out = {}
    for cid, v in cert.items():
        if not isinstance(cid, str) or not cid:
            raise ValueError("target IDs must be non-empty strings")
        k = _norm_key(v)
        if k != 0 and k not in ks:
            raise ValueError("certified key outside the key set")
        out[cid] = k
    return out


def _check_bijection(true_map, ids):
    if not isinstance(true_map, dict) or set(true_map) != set(ids):
        raise ValueError("true_map must have exactly the target IDs of cert")
    vals = [_norm_key(v) for v in true_map.values()]
    if 0 in vals or len(set(vals)) != len(vals):
        raise ValueError("true_map must be a bijection onto a key set (no 0 / None, no repeated key)")
    return {cid: _norm_key(v) for cid, v in true_map.items()}, tuple(sorted(vals))


# ============================================================================================ (a) duplicate-key block
def dup_key_block(cert, key_set=KEY_SET_R11):
    """Rule (a).  Returns dict(cert=<blocked map, same IDs, 0 = not certified>, blocked=[IDs], duplicate_keys=[keys],
    n_blocked, n_certified_in, n_certified_out).  Pure function of cert (never of the sealed map)."""
    c = _check_cert(cert, key_set)
    mult = {}
    for k in c.values():
        if k:
            mult[k] = mult.get(k, 0) + 1
    dup = sorted(k for k, m in mult.items() if m >= 2)
    dset = set(dup)
    out = {cid: (0 if k in dset else k) for cid, k in c.items()}
    blocked = sorted(cid for cid, k in c.items() if k in dset)
    return dict(cert=out, blocked=blocked, duplicate_keys=dup, n_blocked=len(blocked),
                n_certified_in=sum(1 for k in c.values() if k), n_certified_out=sum(1 for k in out.values() if k))


# ============================================================================================ (b) exact null of M
def multiplicities(cert, key_set):
    """m_k = number of targets certified with key k, in key order (list over key_set)."""
    c = _check_cert(cert, key_set)
    return [sum(1 for v in c.values() if v == k) for k in key_set]


def elementary_symmetric(ms):
    """e_0..e_len(ms) of the integers ms (exact)."""
    e = [1] + [0] * len(ms)
    for m in ms:
        for j in range(len(ms), 0, -1):
            e[j] += e[j - 1] * m
    return e


def hit_counts_rook(cert, key_set=KEY_SET_R11):
    """N_h (h = 0..n): number of bijections sigma' (IDs -> key_set) with exactly h hits sigma'(i) == cert[i].
    Method 1: rook numbers r_j = e_j(m) and inclusion-exclusion."""
    n = len(key_set)
    c = _check_cert(cert, key_set)
    if len(c) != n:
        raise ValueError("cert must have exactly one entry per key (n targets)")
    r = elementary_symmetric(multiplicities(c, key_set))
    N = []
    for h in range(n + 1):
        s = 0
        for j in range(h, n + 1):
            s += (-1) ** (j - h) * math.comb(j, h) * r[j] * math.factorial(n - j)
        N.append(s)
    return N


def _pmul(a, b):
    out = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                out[i + j] += x * y
    return out


def hit_counts_permanent(cert, key_set=KEY_SET_R11):
    """Method 2: per(A(x)), A[i][k] = x if cert[i] == k else 1, by Ryser's formula over integer polynomials in x.
    Coefficient of x^h = N_h."""
    n = len(key_set)
    c = _check_cert(cert, key_set)
    if len(c) != n:
        raise ValueError("cert must have exactly one entry per key (n targets)")
    rows = list(c.values())
    col_of = {k: j for j, k in enumerate(key_set)}
    rc = [col_of.get(k, -1) for k in rows]                 # column of each row's x-entry (-1: none)
    total = [0] * (n + 1)
    for size in range(1, n + 1):
        sign = (-1) ** (n - size)
        for S in combinations(range(n), size):
            Sset = set(S)
            poly = [1]
            for j in rc:
                # sum over columns in S of A[i][col] = (size - [j in S]) * 1 + [j in S] * x
                if j >= 0 and j in Sset:
                    term = [size - 1, 1]
                else:
                    term = [size]
                poly = _pmul(poly, term)
            for h, v in enumerate(poly):
                total[h] += sign * v
    return total


def null_counts(cert, key_set=KEY_SET_R11):
    """Exact N_h by both methods; ValueError if they differ or do not sum to n!."""
    a = hit_counts_rook(cert, key_set)
    b = hit_counts_permanent(cert, key_set)
    n = len(key_set)
    b = (b + [0] * (n + 1))[:n + 1]
    if a != b:
        raise ValueError("rook-polynomial and permanent counts differ (fail closed)")
    if sum(a) != math.factorial(n) or min(a) < 0:
        raise ValueError("null counts do not sum to n! (fail closed)")
    return a


def perm_pvalue(cert, true_map, key_set=None):
    """Rule (b).  cert: map after rule (a); true_map: sealed bijection (onto key_set when given).  Returns dict(M_obs,
    r_certified, multiplicities_sorted, null_counts (N_0..N_n), tail_count, n_factorial, p (Fraction as 'num/den'),
    p_float, log10_p).  Pure function; prints nothing."""
    tm, ks = _check_bijection(true_map, list(cert.keys()) if isinstance(cert, dict) else [])
    if key_set is not None and tuple(sorted(key_set)) != ks:
        raise ValueError("true_map is not a bijection onto the registered key set")
    key_set = ks
    c = _check_cert(cert, key_set)
    n = len(key_set)
    M = sum(1 for cid, k in c.items() if k and k == tm[cid])
    N = null_counts(c, key_set)
    tail = sum(N[M:])
    p = Fraction(tail, math.factorial(n))
    return dict(M_obs=M, r_certified=sum(1 for k in c.values() if k),
                multiplicities_sorted=sorted((m for m in multiplicities(c, key_set) if m), reverse=True),
                null_counts=N, tail_count=tail, n_factorial=math.factorial(n), p=f"{p.numerator}/{p.denominator}",
                p_float=float(p), log10_p=math.log10(float(p)))


# ============================================================================================ referee convenience
def target_statuses_v42(cert_v41, true_map, key_set=KEY_SET_R11):
    """Per-target status after rule (a), for ONE valid Job B (to be called by the referee after unsealing).
    Returns dict(blocked=<dup_key_block result>, status={ID: STATUS}, n_correct, n_false, n_blocked,
    n_false_removed, n_correct_removed, outcome, randomisation=<perm_pvalue>).
    outcome (valid Job B): success (10 correct, none false) / failure-false-certification (>= 1 false) /
    partial (1..n-1 correct, none false) / no-conclusion (no certification left).  Kept IN MEMORY by the caller:
    the status map pairs IDs with correctness and must only be written where the registration allows."""
    b = dup_key_block(cert_v41, key_set)
    tm, _ = _check_bijection(true_map, list(b["cert"].keys()))
    c_in = _check_cert(cert_v41, key_set)
    st = {}
    for cid, k in b["cert"].items():
        if cid in b["blocked"]:
            st[cid] = "BLOCKED_DUPLICATE"
        elif k == 0:
            st[cid] = "NOT_CERTIFIED"
        elif k == tm[cid]:
            st[cid] = "CERTIFIED_CORRECT"
        else:
            st[cid] = "FALSE_CERTIFICATION"
    n_ok = sum(1 for s in st.values() if s == "CERTIFIED_CORRECT")
    n_fl = sum(1 for s in st.values() if s == "FALSE_CERTIFICATION")
    fr = sum(1 for cid in b["blocked"] if c_in[cid] != tm[cid])
    cr = sum(1 for cid in b["blocked"] if c_in[cid] == tm[cid])
    n = len(key_set)
    if n_fl:
        outcome = "failure-false-certification"
    elif n_ok == n:
        outcome = "success"
    elif n_ok:
        outcome = "partial"
    else:
        outcome = "no-conclusion"
    return dict(blocked=b, status=st, n_correct=n_ok, n_false=n_fl, n_blocked=b["n_blocked"], n_false_removed=fr,
                n_correct_removed=cr, duplicate_flag=bool(b["n_blocked"]), outcome=outcome,
                randomisation=perm_pvalue(b["cert"], tm, key_set))


def certified_keys_from_decode(decode, target_ids):
    """Target ID -> certified key (None when the table is not ANALYZED or not certified) from an analyst decode dict
    (the pinned analyst's decode_<job>.json, already loaded and checked by the caller).  'certified' there already
    includes the order guard and the incomplete-job rule.  Fails closed on a malformed entry."""
    tabs = decode.get("tables") if isinstance(decode, dict) else None
    if not isinstance(tabs, dict):
        raise ValueError("decode has no tables")
    out = {}
    for cid in target_ids:
        t = tabs.get(cid)
        if not isinstance(t, dict):
            out[cid] = None
            continue
        if t.get("status") == "ANALYZED" and t.get("certified") is True:
            k = t.get("cert_key")
            if isinstance(k, bool) or not isinstance(k, int) or k == 0:
                raise ValueError("certified table without a valid cert_key")
            out[cid] = k
        else:
            out[cid] = None
    return out
