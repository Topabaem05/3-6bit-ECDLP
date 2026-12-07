"""grids2.py -- second-stage grid files, chosen from the single-type scans (run after c4_results.py on the K-median
grid): combined coherent errors scaled from the single-type 50 % points, model variants, and the error-free point.
Run: python -I -B grids2.py   (reads results.json; writes g_zero.json, g_combined.json, g_variants.json)"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "results.json")))


def w(name, pts):
    with open(os.path.join(HERE, name), "w") as fh:
        json.dump(pts, fh, indent=1)
    print(name, len(pts), pts[:3])


w("g_zero.json", [dict(base="none")])
f = R["families"]
x50 = {k: f[f"K-median|{k}|+"]["summary"]["x50"] for k in ("OR", "CP", "RB")}
print("single-type 50 % points (K-median, + sign):", x50)
comb = []
for s in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0):
    comb.append(dict(base="K-median", kind="ALL", eps=round(s * x50["OR"], 5), phi=round(s * x50["CP"], 5),
                     theta=round(s * x50["RB"], 5), s=s))
for s in (0.3, 0.5, 0.7):                                   # mixed signs: eps and phi negative
    comb.append(dict(base="K-median", kind="ALL", eps=-round(s * x50["OR"], 5), phi=-round(s * x50["CP"], 5),
                     theta=round(s * x50["RB"], 5), s=-s))
for s in (0.3, 0.5, 0.7):                                   # OR + CP only (no readout tilt: invisible to the pre-job?)
    comb.append(dict(base="K-median", kind="ALL", eps=round(s * x50["OR"], 5), phi=round(s * x50["CP"], 5),
                     theta=0.0, s=s, note="no RB"))
w("g_combined.json", comb)
var = [dict(base="K-median", kind="ORe", eps=e) for e in (0.07, 0.09, 0.1, 0.12, 0.15)]
var += [dict(base="K-median", kind="RBx", theta=t) for t in (0.2, 0.4, 0.5, 0.6, 0.7)]
w("g_variants.json", var)
