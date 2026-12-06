"""v2_exact.py -- own exact branch density-matrix simulation (vlib.DM; no dmsim code) of the delivered QASM3 files.

Compared element-wise with W4 (w4_eval/out/s2_noise.npz) and W5 (w5_campaign/out/s2_dists.npz) distributions.
Designs: W5 primary_m44 T01..T10 (H-direct / T5 / (4,4)) under K-median, K-layered, K-good, K-slow, K-mcm3, K-mcm5 and
W5 degradations x1.5, x2, x2.5 (e1, e2, e_ro x f; T1, T2 / f); L-merged T5 (4,4) (v0 export) and L-direct T5 (4,4)
(W4 export) for keys 1..10 under K-median. Extra pessimistic variant (not in SPEC): relaxation of the measured qubit
during t_meas before the collapse (measure_relax=True), primary design, K-median.
Output: out/v2_exact.npz (P(u, v) tables), out/v2_exact.json (max deviations, durations)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v2_exact.py
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vlib as V  # noqa: E402

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
sealed = json.load(open(os.path.join(R6, "w5_campaign/referee_sealed/sealed_manifest.json")))
W4 = np.load(os.path.join(R6, "w4_eval/out/s2_noise.npz"))
W5 = np.load(os.path.join(R6, "w5_campaign/out/s2_dists.npz"))


def degraded(f):
    s = dict(V.SETTINGS["K-median"])
    s.update(e1=s["e1"] * f, e2=s["e2"] * f, e_ro=min(0.5, s["e_ro"] * f), T1=s["T1"] / f, T2=s["T2"] / f)
    return s


t0 = time.time()
out = {}
rows = []
prim = {}
for tid in [f"T{i:02d}" for i in range(1, 11)]:
    d = sealed["files"][f"primary_m44/{tid}"]["key"]
    ops, _, _ = V.load_qasm(os.path.join(R6, "w5_campaign/qasm/primary_m44", tid + ".qasm"))
    prim[d] = ops
scen = {s: V.SETTINGS[s] for s in ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5"]}
scen.update({f"K-median-x{f}": degraded(f) for f in (1.5, 2, 2.5)})
for d, ops in sorted(prim.items()):
    for sname, prm in scen.items():
        p, dur = V.dm_branches(ops, prm)
        P = V.rec_to_uv(p, 4, 4)
        key = f"H-direct|T5|4,4|{d}|{sname}"
        out[key] = P
        k4 = f"H-direct|T5|4,4|{d}|{sname}"
        k5 = f"primary_m44|{d}|{sname}"
        rows.append(dict(design="H-direct|T5|4,4", d=d, setting=sname, duration_us=dur * 1e6, total=float(p.sum()),
                         maxdev_w4=float(np.abs(P - W4[k4]).max()) if k4 in W4.files else None,
                         maxdev_w5=float(np.abs(P - W5[k5]).max()) if k5 in W5.files else None))
    p, dur = V.dm_branches(ops, V.SETTINGS["K-median"], measure_relax=True)
    out[f"H-direct|T5|4,4|{d}|K-median-measrelax"] = V.rec_to_uv(p, 4, 4)
    print("primary", d, f"{time.time() - t0:.0f}s", flush=True)
for pol, src in (("L-merged", os.path.join(HERE, "circuits", "L-merged_T5_m44_d{d}.qasm")),
                 ("L-direct", os.path.join(R6, "w4_eval/circuits/qasm3", "L-direct_T5_m44_d{d}.qasm"))):
    for d in range(1, 11):
        ops, _, _ = V.load_qasm(src.format(d=d))
        p, dur = V.dm_branches(ops, V.SETTINGS["K-median"])
        P = V.rec_to_uv(p, 4, 4)
        key = f"{pol}|T5|4,4|{d}|K-median"
        out[key] = P
        rows.append(dict(design=f"{pol}|T5|4,4", d=d, setting="K-median", duration_us=dur * 1e6, total=float(p.sum()),
                         maxdev_w4=float(np.abs(P - W4[key]).max()) if key in W4.files else None, maxdev_w5=None))
    print(pol, f"{time.time() - t0:.0f}s", flush=True)
np.savez(os.path.join(HERE, "out", "v2_exact.npz"), **out)
dev4 = [r["maxdev_w4"] for r in rows if r["maxdev_w4"] is not None]
dev5 = [r["maxdev_w5"] for r in rows if r["maxdev_w5"] is not None]
summ = dict(n=len(rows), n_cmp_w4=len(dev4), max_dev_w4=max(dev4), n_cmp_w5=len(dev5), max_dev_w5=max(dev5),
            seconds=time.time() - t0)
json.dump(dict(summary=summ, rows=rows), open(os.path.join(HERE, "out", "v2_exact.json"), "w"), indent=1)
print(json.dumps(summ, indent=1))
