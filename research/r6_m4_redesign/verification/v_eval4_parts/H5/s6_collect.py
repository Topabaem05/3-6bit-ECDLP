"""s6_collect.py -- V-eval4 / H5: aggregate the null chunks of s4_nulls.py -> out/s6_nulls.json."""
import glob
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h5lib as H  # noqa: E402

FAM_NAME = {"U": "uniform", "P": "product of marginals", "O": "other-key noisy circuit", "K": "KF noise law"}
SUM = ("n_tables", "n_tables_reportable", "raw_any_cert", "raw_false_cert", "guard_any_cert", "guard_false_cert",
       "reported_any_cert", "reported_false_cert", "target_og_flags", "indep_reject", "wrong_key_passes_all_pairs",
       "any_key_passes_all_pairs", "correct_cert_after_guard")
MAX = ("max_logEI", "max_wrong_min_logE", "max_any_min_logE", "max_og_margin")


def wilson_upper0(n, z=1.959963984540054):
    return z * z / (n + z * z) if n else 1.0


def main(expected_chunks=40):
    files = sorted(glob.glob(os.path.join(H.OUT, "nulls", "*.json")))
    reg, rsha = H.load_registration()
    per = {}
    shas = set()
    for f in files:
        d = json.load(open(f))
        shas.add(d["registration_sha256"])
        s = d["setting"]
        p = per.setdefault(s, dict(chunks=0, n_campaigns=0, jobA={}, jobB={}, fam={}, eta_iters_max=0, seconds=0.0))
        p["chunks"] += 1
        p["n_campaigns"] += d["n_campaigns"]
        p["eta_iters_max"] = max(p["eta_iters_max"], d["rule_eta_iters_max"])
        p["seconds"] += d["seconds"]
        for blk in ("jobA", "jobB"):
            for k, v in d[blk].items():
                if k.endswith("max_logE"):
                    p[blk][k] = max(p[blk].get(k, -math.inf), v)
                else:
                    p[blk][k] = p[blk].get(k, 0) + v
        for f_, a in d["families"].items():
            q = p["fam"].setdefault(f_, {k: 0 for k in SUM} | {k: -math.inf for k in MAX} |
                                    dict(by_key_false=[0] * 10, by_key_max_wrong_min_logE=[-math.inf] * 10))
            for k in SUM:
                q[k] += a[k]
            for k in MAX:
                q[k] = max(q[k], a[k])
            q["by_key_false"] = [x + y for x, y in zip(q["by_key_false"], a["by_key_false"])]
            q["by_key_max_wrong_min_logE"] = [max(x, y) for x, y in zip(q["by_key_max_wrong_min_logE"],
                                                                         a["by_key_max_wrong_min_logE"])]
    tot = {}
    for f_ in FAM_NAME:
        t = {k: sum(per[s]["fam"][f_][k] for s in per) for k in SUM}
        t.update({k: max(per[s]["fam"][f_][k] for s in per) for k in MAX})
        t["name"] = FAM_NAME[f_]
        t["wilson95_upper_raw_false_rate"] = wilson_upper0(t["n_tables"]) if t["raw_false_cert"] == 0 else None
        t["wilson95_upper_reported_false_rate"] = (wilson_upper0(t["n_tables_reportable"])
                                                   if t["reported_false_cert"] == 0 else None)
        t["margin_to_pair_threshold_nats"] = H.math.log(1e7) - t["max_wrong_min_logE"]
        t["margin_to_indep_threshold_nats"] = (H.math.log(1e7) - t["max_logEI"]) if f_ != "O" else None
        tot[f_] = t
    out = dict(task="V-eval4 H5 s6_collect", registration_sha256_in_chunks=sorted(shas), n_chunk_files=len(files),
               complete=all(per.get(s, {}).get("chunks") == expected_chunks for s in H.SETTINGS),
               per_setting=per, totals=tot,
               grand=dict(n_target_tables=sum(t["n_tables"] for t in tot.values()),
                          raw_false_cert=sum(t["raw_false_cert"] for t in tot.values()),
                          reported_false_cert=sum(t["reported_false_cert"] for t in tot.values()),
                          n_campaigns=sum(p["n_campaigns"] for p in per.values()),
                          cpu_seconds=round(sum(p["seconds"] for p in per.values()), 1)))
    with open(os.path.join(H.OUT, "s6_nulls.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out["grand"]), out["complete"], out["registration_sha256_in_chunks"])
    for f_, t in tot.items():
        print(f_, {k: t[k] for k in ("n_tables", "n_tables_reportable", "raw_any_cert", "raw_false_cert",
                                     "reported_false_cert", "max_logEI", "max_wrong_min_logE")})
    for s in H.SETTINGS:
        if s in per:
            print(s, per[s]["n_campaigns"], "RUN_B", per[s]["jobA"]["run_b"], "B valid|RUN_B",
                  per[s]["jobB"]["valid_given_run_b"], "kfgA", per[s]["jobA"]["stop_kfg"], "kfgB",
                  per[s]["jobB"]["invalid_kfg"], "kfgmax", round(per[s]["jobA"]["kfg_A_max_logE"], 2),
                  round(per[s]["jobB"]["kfg_B_max_logE"], 2))


if __name__ == "__main__":
    main()
