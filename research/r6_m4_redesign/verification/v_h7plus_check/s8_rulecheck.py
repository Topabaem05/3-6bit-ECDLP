"""s8_rulecheck.py -- checker: the producer's decision code (MyRuleS3 in vendor/h7lib.py, byte copy of the V-eval3 H7
part's h7lib.py; imported read-only from verification/v_eval3_parts/H7 after checking that the two files have the same
sha256) against the PINNED rule_s_v3.RuleS on tables drawn from the producer's and the checker's Aer laws at all 58
points (T tables per point and per law).  Counts certification decisions and certified keys that differ.
Run: python -I s8_rulecheck.py T"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cklib as K  # noqa: E402
from s3_points import MY_AER, PROD_AER, counts, crn_tables, point_list, seed_of  # noqa: E402

H7 = os.path.join(K.R6, "verification", "v_eval3_parts", "H7")
VEND = os.path.join(K.R6, "verification", "v_h7plus", "vendor", "h7lib.py")


def main():
    T = int(float(sys.argv[1]))
    a, b = K.sha256_file(os.path.join(H7, "h7lib.py")), K.sha256_file(VEND)
    assert a == b, "vendor copy differs"
    sys.path.append(H7)
    import h7lib
    mine_rule = h7lib.MyRuleS3()
    pinned = K.rule_cached()
    n, mism_cert, mism_key, n_cert = 0, 0, 0, 0
    for s, lab, N, _ in point_list():
        Cm, _ = counts(MY_AER, s, lab)
        Cp, _ = counts(PROD_AER, s, lab)
        for parts in crn_tables([Cm / Cm.sum(), Cp / Cp.sum()], N, T, seed_of("s8", s, lab, N)):
            for d0, d1 in parts:
                r1 = pinned.decide_batch(d0 + d1, d0, d1, return_pairs=False)
                r2 = mine_rule.decide(d0 + d1, d0, d1)
                n += len(d0)
                n_cert += int(r1["certified"].sum())
                mism_cert += int((r1["certified"] != r2["cert"]).sum())
                mism_key += int((r1["cert_key"] != r2["cert_key"]).sum())
    out = dict(T_per_point_per_law=T, tables=n, pinned_certified=n_cert, mismatched_certification=mism_cert,
               mismatched_cert_key=mism_key, h7lib_sha256=a)
    print(out)
    K.dumpj(out, os.path.join(HERE, "out", "s8_rulecheck.json"))


if __name__ == "__main__":
    main()
