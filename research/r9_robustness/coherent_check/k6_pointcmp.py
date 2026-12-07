"""k6_pointcmp.py -- point-by-point comparison, at every scenario both of us ran with 2,000 campaigns, of
P(success), P(RUN_B), P(Job B valid and RUN_B), E[correct certifications], P(DO_NOT_START), reported false certs.
Mine: out/points/*.json.  Producer: ../coherent/results.json all_points (read-only).  z = difference / pooled binomial
SE (both 2,000 independent campaigns).  Output: out/k6_pointcmp.json
"""
import glob
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cklib as K  # noqa: E402
from k2_lawcmp import my_to_prod  # noqa: E402


def z(a, b, n1=2000, n2=2000):
    p = (a * n1 + b * n2) / (n1 + n2)
    se = math.sqrt(max(p * (1 - p), 0.25 / n1) * (1 / n1 + 1 / n2))
    return (a - b) / se


def main():
    prod = {r["tag"]: r for r in json.load(open(os.path.join(K.R9, "coherent", "results.json")))["all_points"]}
    rows = []
    for f in sorted(glob.glob(os.path.join(HERE, "out", "points", "*.json"))):
        p = json.load(open(f))
        if "campaign" not in p:
            continue
        pt = my_to_prod(p["spec"]["tag"])
        if pt not in prod or prod[pt]["trials"] < 2000:
            continue
        q, c = prod[pt], p["campaign"]
        rows.append(dict(my_tag=p["spec"]["tag"], producer_tag=pt,
                         p_success=[c["p_success"], q["p_success"]], z_success=z(c["p_success"], q["p_success"]),
                         p_run_b=[c["p_run_b"], q["p_run_b"]], z_run_b=z(c["p_run_b"], q["p_run_b"]),
                         p_valid_and_run=[c["p_jobB_valid_and_run"], q["p_valid_and_run"]],
                         expected_correct=[c["expected_correct_reported"], q["expected_correct_certs"]],
                         p_do_not_start=[p["prejob"]["p_do_not_start"], q["p_do_not_start"]],
                         false_cert_campaigns=[c["false_cert_campaigns"], q["false_cert_campaigns"]]))
    zs = [abs(r["z_success"]) for r in rows if 0 < r["p_success"][0] + r["p_success"][1] < 2]
    out = dict(n_points=len(rows), max_abs_z_success=max(zs) if zs else None, n_abs_z_gt_2=sum(1 for v in zs if v > 2),
               n_abs_z_gt_3=sum(1 for v in zs if v > 3), n_informative=len(zs),
               max_abs_diff_expected_correct=max(abs(r["expected_correct"][0] - r["expected_correct"][1]) for r in rows),
               max_abs_diff_dns=max(abs(r["p_do_not_start"][0] - r["p_do_not_start"][1]) for r in rows),
               rows=rows)
    K.dumpj(out, os.path.join(HERE, "out", "k6_pointcmp.json"))
    for r in rows:
        print(f"{r['producer_tag']:50s} P {r['p_success'][0]:.4f} vs {r['p_success'][1]:.4f} z={r['z_success']:+.2f} "
              f"| RUN_B {r['p_run_b'][0]:.4f} vs {r['p_run_b'][1]:.4f} | E[ok] {r['expected_correct'][0]:.2f} vs "
              f"{r['expected_correct'][1]:.2f} | DNS {r['p_do_not_start'][0]:.4f} vs {r['p_do_not_start'][1]:.4f}")
    print({k: v for k, v in out.items() if k != "rows"})


if __name__ == "__main__":
    main()
