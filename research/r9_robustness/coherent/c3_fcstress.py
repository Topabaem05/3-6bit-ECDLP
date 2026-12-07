"""c3_fcstress.py -- r9 / coherent: false-certification stress at the scenario points where a WRONG key is favoured.

For every scanned point (out/points/*.json, coherent kinds) and every key d, the law Q_d of target d and, for every
wrong candidate j != d, the rule S v3 population growth rs.growth(Q_d, j) (expected per-shot log growth of the
weakest of j's 9 pair tests, best theta).  g_wrong(d) = max_j growth(Q_d, j) > 0 means that the pair tests of a
wrong key grow in expectation (class (ii) violated in the dangerous direction); only the independence test, the
order guard and the campaign defences can then block a false certification.
Sweep: every such (point, key) gets 400 rule-S tables (how often a wrong key passes its 9 pair tests, how often the
independence test rejects, how often both).  The TOP pairs (by P(both), then min of the two, then g_wrong) get a
single-table stress: TT i.i.d. 8,192-shot tables of Q_d analysed exactly as a target
PUB (w11sim.analyse_pub: rule S v3 + order guard), counting raw wrong-key certifications (no gate, no replica).
Output: out/c3_fcstress.json.  Run: OMP_NUM_THREADS=2 python -I -B c3_fcstress.py [top=12] [tables=20000]
"""
import glob
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import cohlib as C  # noqa: E402
import cohcamp as K  # noqa: E402


def main():
    top = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    TT = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
    t0 = time.time()
    c, _, rs = K.campaign()
    guard = (float(c["order_guard"]["z"]), float(c["order_guard"]["frac"]))
    rows = []
    for f in sorted(glob.glob(os.path.join(C.OUT, "points", "*.json"))):
        r = C.loadj(f)
        sp = r["spec"]
        if sp.get("kind", "none") == "none":
            continue
        laws = C.get_laws(sp)
        for d in C.KEYS:
            Q = C.norm(laws[f"d{d}"])
            gw = [(rs.growth(Q, j), j) for j in C.KEYS if j != d]
            g, j = max(gw)
            rows.append(dict(tag=r["tag"], spec=sp, key=d, g_wrong=float(g), wrong_key=int(j),
                             g_true=float(rs.growth(Q, d)), mi=C.W8L.mutual_information(Q.reshape(16, 16)),
                             margin_true=float(rs.margins(Q, d)[0])))
    pos = [x for x in rows if x["g_wrong"] > 0]
    print(f"{len(rows)} (point, key) pairs, {len(pos)} with g_wrong > 0", flush=True)
    rng = np.random.default_rng(C.seed_of("c3_fcstress"))
    # sweep: every (point, key) with g_wrong > 0, TS tables: how often does a WRONG key pass its 9 pair tests, how
    # often does the independence test reject, how often both (= a rule-S false certification before uniqueness / OG)
    TS = 400
    for x in pos:
        Q = C.norm(C.get_laws(x["spec"])[f"d{x['key']}"])
        cells = K.V.WS.draw_cells(Q, 8192, TS, rng)
        full = K.V.WS.counts_rows(cells)
        m0 = (np.arange(8192) % rs.split_den) < rs.split_num
        d0 = K.V.WS.counts_rows(cells[:, m0])
        rr = rs.decide_batch(full, d0, full - d0, return_pairs=False)
        wrong_pass = (rr["n_pass"] >= 1) & (rr["d_hat"] != x["key"])
        x.update(sweep_tables=TS, p_wrong_key_passes_pairs=float(wrong_pass.mean()),
                 p_indep_reject=float(rr["indep_reject"].mean()),
                 p_both=float((wrong_pass & rr["indep_reject"]).mean()),
                 log_EI_median=float(np.median(rr["log_EI"])),
                 sweep_false_cert=int((rr["certified"].astype(bool) & (rr["d_hat"] != x["key"])).sum()))
    print("sweep: pairs", len(pos), "max P(wrong key passes pairs)", max(x["p_wrong_key_passes_pairs"] for x in pos),
          "max P(indep reject | g_wrong>0)", max(x["p_indep_reject"] for x in pos),
          "max P(both)", max(x["p_both"] for x in pos), "false", sum(x["sweep_false_cert"] for x in pos), flush=True)
    # stress the most dangerous pairs: rank by P(both), then by min(P(wrong passes), P(indep reject)), then g_wrong
    pos.sort(key=lambda x: (-x["p_both"], -min(x["p_wrong_key_passes_pairs"], x["p_indep_reject"]), -x["g_wrong"]))
    sel = pos[:top]
    stress = []
    for x in sel:
        Q = C.norm(C.get_laws(x["spec"])[f"d{x['key']}"])
        n_false = n_ok = n_cert_s_false = 0
        for k in range(0, TT, 2000):
            T = min(2000, TT - k)
            cells = K.V.WS.draw_cells(Q, 8192, T, rng)
            a = K.V.WS.analyse_pub(rs, cells, "target", None, guard)
            ck = a["cert_key"]
            n_false += int(((ck != 0) & (ck != x["key"])).sum())
            n_ok += int((ck == x["key"]).sum())
            n_cert_s_false += int((a["cert_s"] & (a["d_hat"] != x["key"])).sum())
        s = dict(x, tables=TT, raw_false_cert=n_false, raw_false_cert_upper95=C.upper95_one_sided(n_false, TT),
                 raw_correct_cert=n_ok, false_cert_before_order_guard=n_cert_s_false)
        stress.append(s)
        print(x["tag"], "key", x["key"], "-> j", x["wrong_key"], f"g_wrong {x['g_wrong']:.2e} N*g {8192 * x['g_wrong']:.1f}",
              f"MI {x['mi']:.2e}", "false", n_false, "ok", n_ok, flush=True)
    out = dict(n_pairs=len(rows), n_pairs_g_wrong_positive=len(pos),
               n_points_with_g_wrong_positive=len({x["tag"] for x in pos}),
               g_wrong_max=max(x["g_wrong"] for x in rows), top=stress,
               total_stress_tables=TT * len(stress), total_raw_false=sum(s["raw_false_cert"] for s in stress),
               pooled_upper95=C.upper95_one_sided(sum(s["raw_false_cert"] for s in stress), TT * len(stress)),
               sweep_tables_per_pair=400, sweep_total_tables=400 * len(pos),
               sweep_false_cert_total=sum(x["sweep_false_cert"] for x in pos),
               sweep_max_p_wrong_key_passes_pairs=max(x["p_wrong_key_passes_pairs"] for x in pos),
               sweep_max_p_indep_reject=max(x["p_indep_reject"] for x in pos),
               sweep_max_p_both=max(x["p_both"] for x in pos),
               sweep_pairs_wrong_key_passes_ge_0_5=sum(1 for x in pos if x["p_wrong_key_passes_pairs"] >= 0.5),
               all_pairs_g_wrong_positive=[{k: x[k] for k in ("tag", "key", "g_wrong", "wrong_key", "mi",
                                                              "p_wrong_key_passes_pairs", "p_indep_reject", "p_both",
                                                              "log_EI_median", "sweep_false_cert")} for x in pos],
               note="per (point, key) rows are key-indexed (our own compiled circuits); no delivered file IDs",
               sec=round(time.time() - t0, 1))
    C.dumpj(out, os.path.join(C.OUT, "c3_fcstress.json"))
    print("total raw false", out["total_raw_false"], "of", out["total_stress_tables"], "sec", out["sec"])


if __name__ == "__main__":
    main()
