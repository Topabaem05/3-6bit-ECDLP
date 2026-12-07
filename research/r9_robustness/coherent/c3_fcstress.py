"""c3_fcstress.py -- r9 / coherent: false-certification stress at the scenario points where a WRONG key is favoured.

For every scanned point (out/points/*.json, coherent kinds) and every key d, the law Q_d of target d and, for every
wrong candidate j != d, the rule S v3 population growth rs.growth(Q_d, j) (expected per-shot log growth of the
weakest of j's 9 pair tests, best theta).  g_wrong(d) = max_j growth(Q_d, j) > 0 means that the pair tests of a
wrong key grow in expectation (class (ii) violated in the dangerous direction); only the independence test, the
order guard and the campaign defences can then block a false certification.
The TOP points by g_wrong get a single-table stress: TT i.i.d. 8,192-shot tables of Q_d analysed exactly as a target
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
    pos.sort(key=lambda x: -x["g_wrong"])
    sel = pos[:top]
    rng = np.random.default_rng(C.seed_of("c3_fcstress"))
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
               all_pairs_g_wrong_positive=[dict(tag=x["tag"], key=x["key"], g_wrong=x["g_wrong"], wrong_key=x["wrong_key"],
                                                mi=x["mi"]) for x in pos],
               note="per (point, key) rows are key-indexed (our own compiled circuits); no delivered file IDs",
               sec=round(time.time() - t0, 1))
    C.dumpj(out, os.path.join(C.OUT, "c3_fcstress.json"))
    print("total raw false", out["total_raw_false"], "of", out["total_stress_tables"], "sec", out["sec"])


if __name__ == "__main__":
    main()
