"""c1b_compare_laws.py -- compare the checker's fc_sim proxy laws with the producer's delivered law files
(frontier_std/out/laws/*.npz, read only for comparison).  Output: out/c1b_compare_laws.json
"""
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ck_lib as CL  # noqa: E402
import numpy as np  # noqa: E402

PROD = "/Users/topamini/code/양자연구/research/r8_followup/frontier_std/out/laws"
mine_dir = os.path.join(CL.OUT, "laws")
out = {}
for fn in sorted(os.listdir(mine_dir)):
    pf = os.path.join(PROD, fn)
    if not os.path.exists(pf):
        out[fn] = "producer file missing"
        continue
    a = np.load(os.path.join(mine_dir, fn))
    b = np.load(pf)
    keys = [k for k in a.files]
    tv = {k: float(0.5 * np.abs(a[k] - b[k].ravel()).sum()) for k in keys}
    mx = float(max(np.abs(a[k] - b[k].ravel()).max() for k in keys))
    out[fn] = dict(n=len(keys), max_tvd=max(tv.values()), max_abs=mx, same_keys=sorted(a.files) == sorted(k for k in b.files if k != "dur_s"))
    print(fn, out[fn])
json.dump(out, open(os.path.join(CL.OUT, "c1b_compare_laws.json"), "w"), indent=1)
print("overall max abs", max(v["max_abs"] for v in out.values() if isinstance(v, dict)))
