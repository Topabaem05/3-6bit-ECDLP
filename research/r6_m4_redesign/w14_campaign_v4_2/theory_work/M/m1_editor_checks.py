"""m1_editor_checks.py -- editor checks for the merged THEOREM_v4_2 text (new or changed numbers only).

Usage:  python -I -B m1_editor_checks.py out/m1_editor_checks.json
Reads only stored outputs (rule/out/r2_*.json, theory_work/X_A/out/*.json, B/out); never reads a sealed map.
Checks:
  c1  (A5.5) closed form C(17-k,3)/C(17,3) * (1 - C(4,k)/C(14,k)) equals exact enumeration of the stylised slot model
      for B = first k and last k slots, k = 0..17, and the registered order values.
  c2  Corollary B2.2: every certification vector c with J (F' = 0, r' >= 8 after rule (a)) and DUP has r' = 8, exactly
      one blocked pair, one removed false and one removed correct certification.  Exhaustive over all c in {0..10}^10
      that have at least 8 coordinates with c_t = t (sigma = identity w.l.o.g.); J implies this superset.
  c3  numbers read from rule/out/r2_stress.json and r2_honest.json used in the merged text.
  c4  arithmetic: b, 10b, 2/10!, (B3.4) sum, alpha_KF*rho*^n1 bracket from X_A.
"""
from __future__ import annotations
import itertools, json, math, os, sys, hashlib
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
W14 = os.path.abspath(os.path.join(HERE, "..", ".."))


def c1():
    def rand(B):
        tot = bad = 0
        for ctrl in itertools.combinations(range(17), 3):
            rest = [s for s in range(17) if s not in ctrl]
            for cal in itertools.combinations(rest, 4):
                tgt = [s for s in rest if s not in cal]
                tot += 1
                if not (set(ctrl) & B) and (set(tgt) & B):
                    bad += 1
        return Fraction(bad, tot)

    def closed(k):
        a = Fraction(math.comb(17 - k, 3), math.comb(17, 3))
        b = Fraction(math.comb(4, k), math.comb(14, k)) if k <= 14 else Fraction(0)
        return a * (1 - b)

    def reg(B):
        return 1 if (not ({10, 11, 12} & B) and (set(range(10)) & B)) else 0
    rows, ok = [], True
    for k in range(18):
        for name, B in (("first", set(range(k))), ("last", set(range(17 - k, 17)))):
            r = rand(B)
            ok &= (r == closed(k))
            rows.append(dict(k=k, B=name, random=float(r), closed=float(closed(k)), registered=reg(B),
                             A5_3_rhs=float(1 - Fraction(math.comb(17 - k, 10), math.comb(17, 10)))))
    return dict(all_equal=ok, rows=rows,
                k1_equals_A5_3=(closed(1) == 1 - Fraction(math.comb(16, 10), math.comb(17, 10))))


def block(c):
    cnt = {}
    for x in c:
        if x:
            cnt[x] = cnt.get(x, 0) + 1
    return [0 if (x and cnt[x] >= 2) else x for x in c]


def c2():
    n = 10
    sig = list(range(1, n + 1))
    seen = set()
    n_J = n_J_dup = 0
    bad = []
    for m in (8, 9, 10):
        for S in itertools.combinations(range(n), m):
            free = [t for t in range(n) if t not in S]
            for vals in itertools.product(range(n + 1), repeat=len(free)):
                c = list(sig)
                for t, v in zip(free, vals):
                    c[t] = v
                tc = tuple(c)
                if tc in seen:
                    continue
                seen.add(tc)
                cp = block(c)
                r = sum(1 for x in cp if x)
                F = sum(1 for t, x in enumerate(cp) if x and x != sig[t])
                p = Fraction(math.factorial(n - r), math.factorial(n)) if F == 0 else None
                J = (F == 0 and r >= 8)
                assert J == (p is not None and p <= Fraction(1, 10 ** 6)) or F != 0
                dup = any(c.count(k) >= 2 for k in range(1, n + 1))
                if J:
                    n_J += 1
                if J and dup:
                    n_J_dup += 1
                    blocked = [t for t in range(n) if c[t] and not cp[t]]
                    fr = sum(1 for t in blocked if c[t] != sig[t])
                    cr = sum(1 for t in blocked if c[t] == sig[t])
                    if not (r == 8 and len(blocked) == 2 and fr == 1 and cr == 1 and p == Fraction(2, math.factorial(10))):
                        bad.append(dict(c=c, r=r, blocked=len(blocked), fr=fr, cr=cr))
    return dict(vectors_checked=len(seen), n_J=n_J, n_J_and_DUP=n_J_dup, violations=len(bad), examples=bad[:3])


def c3():
    st = json.load(open(os.path.join(W14, "rule", "out", "r2_stress.json")))
    ho = json.load(open(os.path.join(W14, "rule", "out", "r2_honest.json")))
    rows = {r["name"] + "|" + r["setting"]: r for r in st["rows"]}
    c2r = rows["C2: v <- -v on circuits with key not in {2,3}, eps=0.62|K-median"]
    common_raw = sum(r["raw"]["false_tables_v41"] for r in st["rows"] if r["group"] == "common")
    common_raw42 = sum(r["raw"]["false_tables_v42"] for r in st["rows"] if r["group"] == "common")
    common_rep_fc41 = sum(r["v41"]["false_cert_campaigns"] for r in st["rows"] if r["group"] == "common")
    kl = rows["slot: copy eps=0.20 on Job B slots 0-9|K-layered"]
    perm = {e["name"]: {k: (v["count"], e["pvalue_post_block"]["n"]) for k, v in e["pvalue_post_block"]["P_p_le"].items()}
            for e in ho["h0_post_hoc"]["perm"]}
    tails = {e["name"]: e["exact_null_check"]["1e-4"]["P_X_ge_obs"] for e in ho["h0_post_hoc"]["perm"]}
    return dict(
        C2=dict(trials=c2r["trials"], reported=c2r["n_reported"], fc41=c2r["v41"]["false_cert_campaigns"],
                fc42=c2r["v42"]["false_cert_campaigns"], strict=c2r["v42_strict_variant_not_registered"]["false_cert_campaigns"],
                dup=c2r["v42"]["campaigns_with_duplicate"],
                dup_with_residual_false=c2r["v42"]["false_cert_campaigns"] - c2r["v42_strict_variant_not_registered"]["false_cert_campaigns"]),
        common_raw_false_tables_v41=common_raw, common_raw_false_tables_v42=common_raw42,
        common_reported_false_campaigns_v41=common_rep_fc41,
        slot09_Klayered=dict(trials=kl["trials"], reported=kl["n_reported"], fc41=kl["v41"]["false_cert_campaigns"],
                             fc42=kl["v42"]["false_cert_campaigns"], removed_false=kl["v42"]["false_removed"],
                             removed_correct=kl["v42"]["correct_removed"]),
        h0perm_counts=perm, h0perm_tail_1e4=tails,
        sha256=dict(r2_stress=hashlib.sha256(open(os.path.join(W14, "rule", "out", "r2_stress.json"), "rb").read()).hexdigest(),
                    r2_honest=hashlib.sha256(open(os.path.join(W14, "rule", "out", "r2_honest.json"), "rb").read()).hexdigest()))


def c4():
    xa = json.load(open(os.path.join(W14, "theory_work", "X_A", "out", "xa_check.json")))
    ns = xa["noisy_summary"]
    b = max(1e-7, 9e-7)
    lo, up = ns["rho_m1_lo_range"], ns["rho_m1_up_range"]
    akf = [1e-3 * (1 + x) ** 6144 for x in lo]
    a2 = [1e-7 * (1 + x) ** 6144 for x in lo]
    return dict(b=b, ten_b=10 * b, two_over_10fact=2 / math.factorial(10), B34_sum=10 * b + 2 / math.factorial(10),
                rho_m1_lo_range=lo, rho_m1_up_range=up, max_gap_log_rho=ns["max_gap_log_rho"],
                alpha2_rho_n1_range=a2, alphaKF_rho_n1_range=akf, n_vacuous_alphaKF=ns["n_vacuous_alphaKF_by_lower"],
                need_rho_m1=10 ** (1 / 6144) - 1)


def main(out):
    res = dict(c1=c1(), c2=c2(), c3=c3(), c4=c4())
    res["all_ok"] = bool(res["c1"]["all_equal"] and res["c1"]["k1_equals_A5_3"] and res["c2"]["violations"] == 0)
    with open(out, "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: (v if k != "c1" else {kk: vv for kk, vv in v.items() if kk != "rows"}) for k, v in res.items()}, indent=1)[:4000])
    for r in res["c1"]["rows"]:
        if r["k"] in (1, 2, 4, 5, 7, 10):
            print(r)
    return 0 if res["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "out/m1_editor_checks.json"))
