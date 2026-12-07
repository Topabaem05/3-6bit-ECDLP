"""s1_catalog.py -- FR-C step 1: catalog of small curves y^2 = x^3 + a x + b over F_p (p >= 5 prime) whose group
order is a prime r in {11, 13, 17, 19, 23, 29, 31} (cofactor 1, hence cyclic, every affine point a generator), plus the
curves that only contain a subgroup of order r (cofactor h > 1).  Canonical curve per r: smallest p, then
lexicographic (a, b) among cofactor-1 curves; canonical generator G = lexicographically smallest affine point.
For each canonical curve: all points with labels, all multiples kG, and the label permutations pi_[k]G.
Also checks the project reference curve E(F_7): y^2 = x^3 + 2x + 6, G = (1, 3) (r = 11, used by R6/M4R).

Output: out/s1_catalog.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s1_catalog.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fc_lib as F  # noqa: E402

RSET = [11, 13, 17, 19, 23, 29, 31]
PRIMES = [p for p in range(5, 48) if F.is_prime(p)]


def describe(p, a, b, G=None):
    C = F.Curve(p, a, b, G)
    r = C.n
    assert F.is_prime(r)
    mult = C.multiples()
    assert len(set(mult)) == r and mult[0] is None, "G must generate"
    lab = C.label
    perms = {}
    for k in range(1, r):
        Ck = C.mul(k)
        pi = C.perm(Ck)
        # pi must be a single r-cycle
        seen, x, L = set(), 0, 0
        while x not in seen:
            seen.add(x)
            x = int(pi[x])
            L += 1
        assert L == r
        perms[str(k)] = [int(v) for v in pi]
    return dict(
        p=p, a=a, b=b, r=r, cofactor=1, cyclic=True, G=list(C.G),
        j_invariant=(None if (4 * a ** 3 + 27 * b * b) % p == 0 else
                     int(1728 * 4 * a ** 3 * pow(4 * a ** 3 + 27 * b * b, -1, p) % p)),
        anomalous=(r == p),
        hasse_t=p + 1 - r,
        points_lex=[None] + [list(P) for P in C.points],
        label_of_point={("O" if P is None else f"{P[0]},{P[1]}"): lab[P] for P in [None] + C.points},
        multiples=[(None if P is None else list(P)) for P in mult],
        multiples_labels=[lab[P] for P in mult],
        translation_perms_by_k=perms,
        label_bits=(r - 1).bit_length(),
    )


def main():
    exact, cof = F.enumerate_curves(PRIMES, set(RSET))
    out = dict(rset=RSET, primes_searched=PRIMES, counts={}, canonical={}, cofactor_curves_smallest={},
               all_cofactor1=[dict(p=p, a=a, b=b, r=n) for (p, a, b, n) in exact])
    for r in RSET:
        ex = sorted([(p, a, b) for (p, a, b, n) in exact if n == r])
        cf = sorted([(p, a, b, n) for (p, a, b, n, rr) in cof if rr == r])
        out["counts"][str(r)] = dict(
            n_cofactor1=len(ex),
            n_cofactor1_by_p={str(p): sum(1 for e in ex if e[0] == p) for p in sorted({e[0] for e in ex})},
            n_with_subgroup_cofactor_gt1=len(cf),
            smallest_p_cofactor1=(ex[0][0] if ex else None),
            smallest_p_cofactor_gt1=(cf[0][0] if cf else None))
        if ex:
            p, a, b = ex[0]
            out["canonical"][str(r)] = describe(p, a, b)
        if cf:
            p, a, b, n = cf[0]
            out["cofactor_curves_smallest"][str(r)] = dict(p=p, a=a, b=b, n=n, h=n // r)
    # project reference curve
    ref = describe(7, 2, 6, (1, 3))
    out["reference_r11_project"] = dict(curve=dict(p=7, a=2, b=6, G=[1, 3]), r=ref["r"],
                                        multiples=ref["multiples"],
                                        canonical_rule_picks_it=(out["canonical"]["11"]["a"] == 2 and
                                                                 out["canonical"]["11"]["b"] == 6),
                                        all_r11_curves_over_F7=[(a, b) for (p, a, b, n) in exact if p == 7 and n == 11],
                                        full=ref)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "s1_catalog.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    for r in RSET:
        c = out["canonical"][str(r)]
        print(f"r={r}: canonical p={c['p']} a={c['a']} b={c['b']} G={c['G']} L={c['label_bits']} "
              f"#cof1={out['counts'][str(r)]['n_cofactor1']} anomalous={c['anomalous']} "
              f"cof>1 smallest={out['cofactor_curves_smallest'].get(str(r))}")
    print("reference picked by canonical rule:", out["reference_r11_project"]["canonical_rule_picks_it"],
          "r11 curves over F7:", out["reference_r11_project"]["all_r11_curves_over_F7"])


if __name__ == "__main__":
    main()
