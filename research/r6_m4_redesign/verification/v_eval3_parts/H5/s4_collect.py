"""s4_collect.py -- H5: aggregate the null Monte Carlo chunks (out/nulls/*.json) into out/s4_nulls.json.
Per-key values only in key order; no file IDs anywhere."""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

import h5lib as H
from s3_nulls import LE_BINS, LI_BINS, job_list

VERDICT_FAMILIES = ("U", "PM", "OK", "KF")


def hist_quantile(h, bins, q):
    c = np.cumsum(h)
    k = np.searchsorted(c, q * c[-1])
    return float(bins[min(k + 1, len(bins) - 1)])     # upper edge of the bin (conservative)


def main():
    rows = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(H.OUT, "nulls", "*.json")))]
    expected = job_list()
    have = {(r["family"], r["setting"], r["chunk"]) for r in rows}
    missing = [j for j in expected if j not in have]
    groups = {}
    for r in rows:
        groups.setdefault((r["family"], r["setting"]), []).append(r)
    out = {}
    for (fam, s), rs in sorted(groups.items()):
        T = sum(r["tables"] for r in rs)
        hLI = np.sum([r["hist_LI"] for r in rs], axis=0)
        hW = np.sum([r["hist_wrong"] for r in rs], axis=0)
        g = dict(family=fam, setting=s, tables=T, chunks=len(rs), N=rs[0]["N"],
                 false_cert=sum(r["false_cert"] for r in rs), any_cert=sum(r["any_cert"] for r in rs),
                 true_cert=sum(r["true_cert"] for r in rs), indep_reject=sum(r["indep_reject"] for r in rs),
                 wrong_key_passes_all_pairs=sum(r["wrong_key_passes_all_pairs"] for r in rs),
                 max_log_EI=max(r["max_log_EI"] for r in rs),
                 mean_log_EI=float(sum(r["mean_log_EI"] * r["tables"] for r in rs) / T),
                 max_wrong_key_min_logE=max(r["max_wrong_key_min_logE"] for r in rs),
                 mean_wrong_key_min_logE=float(sum(r["mean_wrong_key_min_logE"] * r["tables"] for r in rs) / T),
                 q999_log_EI_hist_upper=hist_quantile(hLI, LI_BINS, 0.999),
                 q999_wrong_hist_upper=hist_quantile(hW, LE_BINS, 0.999),
                 thr=rs[0]["thr"])
        g["false_cert_rate_wilson95_upper"] = H.wilson_hi(g["false_cert"], T)
        g["margin_to_thr_wrong_nats"] = g["thr"] - g["max_wrong_key_min_logE"]
        if fam in ("PM", "OK", "PMX"):
            byk = {}
            for r in rs:
                kk = r["true_key"] if fam == "OK" else None
                if kk is None:
                    continue
                b = byk.setdefault(kk, dict(tables=0, true_cert=0, false_cert=0, max_wrong=-1e300, max_LI=-1e300))
                b["tables"] += r["tables"]
                b["true_cert"] += r["true_cert"]
                b["false_cert"] += r["false_cert"]
                b["max_wrong"] = max(b["max_wrong"], r["max_wrong_key_min_logE"])
                b["max_LI"] = max(b["max_LI"], r["max_log_EI"])
            if byk:
                g["by_true_key_in_key_order"] = {str(k): byk[k] for k in sorted(byk)}
        out["%s|%s" % (fam, s)] = g
    verdict_groups = {k: v for k, v in out.items() if v["family"] in VERDICT_FAMILIES}
    summary = dict(
        chunks=len(rows), missing_chunks=len(missing),
        verdict_groups=len(verdict_groups),
        verdict_total_tables=sum(v["tables"] for v in verdict_groups.values()),
        verdict_false_cert=sum(v["false_cert"] for v in verdict_groups.values()),
        verdict_min_tables_per_group=min(v["tables"] for v in verdict_groups.values()) if verdict_groups else 0,
        verdict_max_log_EI_product_and_KF=max(v["max_log_EI"] for v in verdict_groups.values()
                                              if v["family"] in ("U", "PM", "KF")),
        verdict_max_wrong_key_min_logE=max(v["max_wrong_key_min_logE"] for v in verdict_groups.values()),
        by_family={f: dict(tables=sum(v["tables"] for v in verdict_groups.values() if v["family"] == f),
                           false_cert=sum(v["false_cert"] for v in verdict_groups.values() if v["family"] == f),
                           any_cert=sum(v["any_cert"] for v in verdict_groups.values() if v["family"] == f),
                           max_log_EI=max(v["max_log_EI"] for v in verdict_groups.values() if v["family"] == f),
                           max_wrong_key_min_logE=max(v["max_wrong_key_min_logE"] for v in verdict_groups.values()
                                                      if v["family"] == f))
                   for f in VERDICT_FAMILIES if any(v["family"] == f for v in verdict_groups.values())},
        supplementary_false_cert=sum(v["false_cert"] for k, v in out.items() if v["family"] not in VERDICT_FAMILIES),
        supplementary_any_cert=sum(v["any_cert"] for k, v in out.items() if v["family"] not in VERDICT_FAMILIES))
    res = dict(summary=summary, groups=out)
    json.dump(res, open(os.path.join(H.OUT, "s4_nulls.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))
    for k, v in out.items():
        print("%-22s T=%6d false=%d any=%d true=%d indepRej=%d wrongPassAll=%d maxLI=%8.2f maxWrong=%7.2f" % (
            k, v["tables"], v["false_cert"], v["any_cert"], v["true_cert"], v["indep_reject"],
            v["wrong_key_passes_all_pairs"], v["max_log_EI"], v["max_wrong_key_min_logE"]))


if __name__ == "__main__":
    main()
