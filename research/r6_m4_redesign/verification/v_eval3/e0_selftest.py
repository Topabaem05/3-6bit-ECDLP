"""e0_selftest.py -- V-eval3 self-tests of v3lib against producer outputs (comparison only; aggregates only).
  (1) own noiseless law vs own ideal law for every delivered file (min over keys; no ID->key written)
  (2) own density-matrix law vs X1's dmsim law (laws_dmsim.npz) for every file x setting given on the command line
  (3) own rule S v3 vs the pinned rule_s_v3.py on random tables (decisions, d_hat, log E_I)
Usage: python -I e0_selftest.py [settings...]
"""
import importlib.util
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L

t0 = time.time()
sets = sys.argv[1:] or ["K-median"]
man = L.loadj(os.path.join(L.W8, "qasm", "manifest.json"))
ids = [c["id"] for c in man["circuits"]]
res = {}
# (1)+(2)
dm_ref = np.load(os.path.join(L.W8, "out", "laws_dmsim.npz"))
maxtv_ideal, maxdiff = 0.0, {}
for cid in ids:
    ops = L.qasm_ops(open(os.path.join(L.W8, "qasm", cid + ".qasm")).read())
    P0 = L.sv_law(ops)
    tv = min([L.tvd(P0, L.IDEAL[d]) for d in L.KEYS] + [L.tvd(P0, L.kf_ideal())])
    maxtv_ideal = max(maxtv_ideal, tv)
    for s in sets:
        P, dur = L.dm_law(ops, s)
        d = float(np.abs(P - dm_ref[cid + "|" + s]).max())
        maxdiff[s] = max(maxdiff.get(s, 0.0), d)
res["max_tvd_noiseless_vs_nearest_ideal_or_kf"] = maxtv_ideal
res["max_abs_diff_own_dm_vs_dmsim"] = maxdiff
print("noiseless", maxtv_ideal, "dm vs dmsim", maxdiff, f"{time.time()-t0:.1f}s", flush=True)

# (3) rule cross-check
spec = importlib.util.spec_from_file_location("rule_s_v3_pinned", os.path.join(L.W10, "analyst", "rule_s_v3.py"))
RS = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RS)
ref = RS.RuleS(os.path.join(L.W10, "analyst", "prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)")
mine = L.MyRuleS(os.path.join(L.W10, "analyst", "prereg_rule_s_v3.json"))
rng = np.random.default_rng(L.seed_of("e0"))
laws = [dm_ref[cid + "|" + s] for cid in ids for s in ["K-median", "K-median-x2", "K-median-x2.5"]]
laws += [np.full((16, 16), 1 / 256)]
nd = ndh = 0
mx = 0.0
ntab = 0
for N in (256, 1024, 2048, 4096, 8192):
    for P in laws:
        p = L.cell_law(P)
        rows = L.sample_rows(rng, p, N, 40)
        full, d0, d1 = L.split_counts(rows)
        a = mine.decide(full, d0, d1)
        b = ref.decide_batch(full, d0, d1, return_pairs=False)
        nd += int(np.sum(a["cert_key"] != b["cert_key"]))
        ndh += int(np.sum(a["d_hat"] != b["d_hat"]))
        mx = max(mx, float(np.max(np.abs(a["LI"] - b["log_EI"]))))
        ntab += len(full)
res["rule_crosscheck"] = dict(tables=ntab, cert_key_differences=nd, d_hat_differences=ndh, max_abs_logEI_diff=mx)
print(res["rule_crosscheck"], f"{time.time()-t0:.1f}s")
L.dumpj(res, os.path.join(L.V3, "out", "e0_selftest.json"))
