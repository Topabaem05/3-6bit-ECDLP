#!/usr/bin/env python3
"""s3_endtoend.py - chain the R-variant a-stage blocks for every (m_a, layout, register assignment) and check
(1) branch states vs the ideal full controlled translations (one global phase over all records),
(2) the a-record marginal (r1 dmsim, independent simulator) vs the ideal Fejer-kernel marginal,
(3) the register support after the a-stages equals D_{m_a} = {[j]G : j < 2^m_a}.
Also an explicit negative control: a deliberately wrong block (stage a1 used with its constant replaced by a different
multiple of G) must FAIL check (1).
Writes out/endtoend.json.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1c_lib as L  # noqa: E402
import endtoend as E  # noqa: E402

BLK = os.path.join(L.HERE, "blocks")


def load_ops(m, k, layout, rq):
    p = os.path.join(BLK, f"R_ma{m}_a{k}_{layout}_rq{''.join(map(str, rq))}.json")
    return L.ops_from_json(json.load(open(p))["ops"])


def main():
    res = []
    worst = {"branch": 0.0, "tvd": 0.0}
    for m in (2, 3, 4):
        for layout in ("T5", "path5"):
            for rq in L.assignments(layout):
                try:
                    blocks = [load_ops(m, k, layout, rq) for k in range(m)]
                except FileNotFoundError:
                    res.append({"m_a": m, "layout": layout, "register_qubits": rq, "missing": True})
                    continue
                r = E.check_chain(blocks, m, layout, rq)
                r.update({"m_a": m, "layout": layout, "register_qubits": rq})
                res.append(r)
                worst["branch"] = max(worst["branch"], r["branch_max_abs_dev_vs_ideal"])
                worst["tvd"] = max(worst["tvd"], r["a_marginal_tvd_vs_ideal"])
                assert r["support_ok"], r
    # negative control: swap stage a1 of m_a=4 for the (domain-correct) block of a DIFFERENT stage constant
    neg = {}
    layout, rq = "T5", [0, 2, 3, 4]
    try:
        good = [load_ops(4, k, layout, rq) for k in range(4)]
        bad = list(good)
        bad[1] = load_ops(3, 1, layout, rq)  # m_a=3 a1 adds [2]G on {O,[4]G} instead of [4]G on {O,[8]G}
        rb = E.check_chain(bad, 4, layout, rq)
        neg = {"description": "m_a=4 chain with stage a1 replaced by the m_a=3 a1 block (wrong constant/domain)",
               "branch_max_abs_dev_vs_ideal": rb["branch_max_abs_dev_vs_ideal"],
               "a_marginal_tvd_vs_ideal": rb["a_marginal_tvd_vs_ideal"], "support_ok": rb["support_ok"],
               "detected": rb["branch_max_abs_dev_vs_ideal"] > 1e-3}
    except FileNotFoundError:
        neg = {"missing": True}
    out = {"n_chains": sum(1 for r in res if not r.get("missing")), "n_missing": sum(1 for r in res if r.get("missing")),
           "worst_branch_max_abs_dev": worst["branch"], "worst_a_marginal_tvd": worst["tvd"],
           "negative_control": neg, "chains": res}
    json.dump(out, open(os.path.join(L.HERE, "out", "endtoend.json"), "w"), indent=1)
    print({k: v for k, v in out.items() if k != "chains"})


if __name__ == "__main__":
    main()
