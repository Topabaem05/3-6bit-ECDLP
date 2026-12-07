"""t5: own rule S v3 (h8lib.MyRuleS) vs the pinned rule_s_v3.py (side-by-side comparison only).
Tables: laws by key (own simulator) of 4 settings, KF laws, product laws, uniform, and mixtures
eta * ideal + (1 - eta) * product chosen to put decisions near the thresholds; N from 64 to 16,384.
Writes out/t5_rule_xcheck.json (aggregates)."""
import importlib.util
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402

t0 = time.time()
spec = importlib.util.spec_from_file_location("rule_s_v3_pinned", os.path.join(H.ROOT, "w9_rules3", "rule_s_v3.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
pinned = mod.RuleS(H.PREREG, design="H-direct/T5/(4,4)", expected_sha256=H.MyRuleS.PREREG_SHA)
mine = H.MyRuleS()
L = np.load(os.path.join(H.HERE, "out", "laws_by_key.npz"))
laws = []
for s in ["K-median", "K-good", "K-layered", "K-mcm5"]:
    for k in range(10):
        laws.append(L[f"target_by_key|{s}"][k])
    laws.append(L[f"kf|{s}"])
for k in range(1, 11):
    P = H.ideal_law(k)
    Pp = H.product_law(L["target_by_key|K-median"][k - 1])
    for eta in (0.01, 0.02, 0.03, 0.05, 0.08):
        laws.append(eta * P + (1 - eta) * Pp)
    laws.append(Pp)
laws.append(np.full(256, 1 / 256))
rng = np.random.default_rng(20261207)
stats = dict(tables=0, cert_disagree=0, key_disagree=0, dhat_disagree=0, indep_disagree=0, max_abs_dlogEI=0.0,
             max_abs_dminlog=0.0, n_certified=0, n_logEI_diff_gt_1e6=0, near_threshold_tables=0)
for N in (64, 512, 2048, 4096, 8192, 16384):
    for P in laws:
        T = 40
        c = np.cumsum(P)
        c /= c[-1]
        rows = np.searchsorted(c, rng.random((T, N)), side="right").clip(0, 255)
        full, d0, d1 = mine.split_counts(rows)
        a = mine.decide(full, d0, d1)
        b = pinned.decide_batch(full, d0, d1, return_pairs=False)
        stats["tables"] += T
        stats["cert_disagree"] += int(np.sum(a["certified"] != b["certified"]))
        stats["key_disagree"] += int(np.sum(a["cert_key"] != b["cert_key"]))
        stats["dhat_disagree"] += int(np.sum(a["d_hat"] != b["d_hat"]))
        stats["indep_disagree"] += int(np.sum(a["indep_reject"] != b["indep_reject"]))
        dl = np.abs(a["log_EI"] - b["log_EI"])
        stats["max_abs_dlogEI"] = max(stats["max_abs_dlogEI"], float(dl.max()))
        stats["n_logEI_diff_gt_1e6"] += int(np.sum(dl > 1e-6))
        dm = np.abs(np.where(np.isfinite(a["minlog"]), a["minlog"], 0) - b["pair_min_log_e"])
        stats["max_abs_dminlog"] = max(stats["max_abs_dminlog"], float(dm.max()))
        stats["n_certified"] += int(a["certified"].sum())
        near = (np.abs(a["log_EI"] - mine.thr2) < 2) | (np.abs(a["minlog"].max(1) - mine.thr1) < 2)
        stats["near_threshold_tables"] += int(near.sum())
stats["seconds"] = time.time() - t0
stats["pinned_sha256"] = H.sha256_file(os.path.join(H.ROOT, "w9_rules3", "rule_s_v3.py"))
json.dump(stats, open(os.path.join(H.HERE, "out", "t5_rule_xcheck.json"), "w"), indent=1)
print(json.dumps(stats, indent=1))
