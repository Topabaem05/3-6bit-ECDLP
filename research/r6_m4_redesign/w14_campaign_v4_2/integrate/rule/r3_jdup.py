"""r3_jdup.py -- w14 PART integrate (orchestrator item 4, THEOREM_v4_2 Corollary B2.2 and the open count of section B2):
count the campaigns in which the pre-registered reading J (p <= 1e-6, exact fraction) and the DUPLICATE_KEY flag occur
TOGETHER, on the SAME samples as the PART rule stress run (w14_campaign_v4_2/rule/out/r2_stress.json).

The PART rule simulator (r2_sim.py on sim42.py on the pinned w13 v4.1 simulator; exact dmsim laws; nothing submitted)
is imported READ-ONLY from the ORIGINAL rule directory with bytecode writing disabled; the same seed tags give the same
campaigns, and every re-run row must reproduce its r2_stress.json aggregates (v4.1 / v4.2 outcomes, duplicates, the
post-block p-value histogram) before its J-and-DUP count is used.  The certification matrices stay in memory in KEY
order (the simulator's referee simulation); only aggregates are written (no file ID, no key -> ID pairing).

Rows re-run: every stress row with >= 1 reported campaign and >= 1 duplicate (the only rows where J and DUP can occur
together); for the other rows J-and-DUP = 0 follows from the stored aggregates (no duplicate, or no reported campaign)
and is recorded with that reason.  The honest group has no duplicate in 84,000 campaigns (r2_honest.json) and its
exact-null families have no p <= 1e-6, so J-and-DUP = 0 there as well.

  $PY -I -B rule/r3_jdup.py [workers]        # -> integrate/out/r3_jdup.json   (about 2 min with 8 workers)
"""
import json
import os
import sys
import time
from fractions import Fraction
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
INTEG = os.path.dirname(HERE)
ORIG = os.path.join(os.path.dirname(INTEG), "rule")
sys.path.insert(0, ORIG)
import numpy as np  # noqa: E402

import r2_sim as S  # noqa: E402  (read-only import from the PART rule directory)

X = S.X
J_LEVEL = Fraction(1, 10 ** 6)


def run_row(k, nw):
    sc = S.STRESS[k]
    jobs = [("stress", k, min(S.CHUNK, sc["T"] - i), i) for i in range(0, sc["T"], S.CHUNK)]
    with Pool(nw) as pool:
        parts = [d for _k, d in pool.map(S.task, jobs, chunksize=1)]
    res, arrs = S.summarize(sc, parts)
    C, rep = arrs["C"], arrs["rep"]
    C42 = X.dup_block_arr(C)
    dup = ((C != 0) & (C42 == 0)).any(1)
    ps, M, fr = X.pvalues_arr(C42[rep])
    J = np.array([f <= J_LEVEL for f in fr], dtype=bool)
    dup_rep = dup[rep]
    jd = J & dup_rep
    # Corollary B2.2 on every J-and-DUP campaign: r = 8 after the block, one blocked pair, p = 2/10!,
    # one false and one correct certification removed
    truth = X.KEYS[None, :]
    Cr, C42r = C[rep], C42[rep]
    removed = (Cr != 0) & (C42r == 0)
    r_after = (C42r != 0).sum(1)
    fr_rm = (removed & (Cr != truth)).sum(1)
    cr_rm = (removed & (Cr == truth)).sum(1)
    false_after = ((C42r != 0) & (C42r != truth)).sum(1)
    ok_b22 = bool(all(r_after[i] == 8 and removed[i].sum() == 2 and fr_rm[i] == 1 and cr_rm[i] == 1 and
                      false_after[i] == 0 and fr[i] == Fraction(2, X.NFACT) for i in np.where(jd)[0]))
    return dict(name=sc["name"], setting=sc["setting"], trials=res["trials"], n_reported=res["n_reported"],
                campaigns_with_duplicate=res["v42"]["campaigns_with_duplicate"], n_J=int(J.sum()),
                n_J_and_DUP=int(jd.sum()), n_J_without_DUP=int((J & ~dup_rep).sum()),
                n_false_removed_in_J_and_DUP=int(fr_rm[jd].sum()), corollary_B2_2_holds=ok_b22,
                label_partial_DUPLICATE_KEY=int(jd.sum()),
                reproduces_r2_stress=None), res


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    t0 = time.time()
    ref = json.load(open(os.path.join(ORIG, "out", "r2_stress.json")))
    by_name = {(r["name"], r["setting"]): r for r in ref["rows"]}
    rows = []
    for k, sc in enumerate(S.STRESS):
        r0 = by_name[(sc["name"], sc["setting"])]
        dupn = r0["v42"]["campaigns_with_duplicate"]
        if r0["n_reported"] == 0 or dupn == 0:
            pv = r0.get("pvalue_post_block", {})
            nJ = 0
            for d in pv.get("distinct_values", []) if pv.get("n") else []:
                if Fraction(d[0]) <= J_LEVEL:
                    nJ += d[2]
            rows.append(dict(name=sc["name"], setting=sc["setting"], trials=r0["trials"], n_reported=r0["n_reported"],
                             campaigns_with_duplicate=dupn, n_J=nJ, n_J_and_DUP=0, n_J_without_DUP=nJ,
                             rerun=False, reason="no reported campaign" if r0["n_reported"] == 0 else
                             "no duplicate among the reported campaigns (r2_stress.json)"))
            continue
        row, res = run_row(k, nw)
        same = (res["v41"]["outcomes"] == r0["v41"]["outcomes"] and res["v42"]["outcomes"] == r0["v42"]["outcomes"]
                and res["v42"]["campaigns_with_duplicate"] == dupn and res["n_reported"] == r0["n_reported"]
                and res["pvalue_post_block"] == r0["pvalue_post_block"])
        row.update(rerun=True, reproduces_r2_stress=bool(same))
        rows.append(row)
        print(f"{sc['name'][:52]:52s} {sc['setting']:12s} rep {row['n_reported']:5d} dup {dupn:5d} J {row['n_J']:5d} "
              f"J&DUP {row['n_J_and_DUP']:4d} B2.2 {row['corollary_B2_2_holds']} reproduces {same}", flush=True)
    tot = dict(trials=sum(r["trials"] for r in rows), reported=sum(r["n_reported"] for r in rows),
               J=sum(r["n_J"] for r in rows), J_and_DUP=sum(r["n_J_and_DUP"] for r in rows),
               rows_rerun=sum(1 for r in rows if r["rerun"]),
               all_rerun_rows_reproduce=all(r["reproduces_r2_stress"] for r in rows if r["rerun"]),
               corollary_B2_2_on_every_J_and_DUP=all(r.get("corollary_B2_2_holds", True) for r in rows))
    out = dict(format="w14-integrate-r3-jdup/1", source="w14_campaign_v4_2/rule/r2_sim.py (read-only, same seed tags)",
               reference="w14_campaign_v4_2/rule/out/r2_stress.json", J_definition="p <= 1e-6 as an exact fraction "
               "(post-block statistic)", honest_group="r2_honest.json: 0 duplicates in 84,000 campaigns, exact-null "
               "families without p <= 1e-6 -> J-and-DUP = 0", rows=rows, totals=tot, sec=round(time.time() - t0, 1))
    with open(os.path.join(INTEG, "out", "r3_jdup.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(tot))


if __name__ == "__main__":
    main()
