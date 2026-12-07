"""grids.py -- writes the scenario grid files used by c1_scan.py (file:<name>.json).  Run: python -I -B grids.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def w(name, pts):
    with open(os.path.join(HERE, name), "w") as fh:
        json.dump(pts, fh, indent=1)
    print(name, len(pts))


base = [dict(base="K-median")] + [dict(base=f"K-median-x{f}") for f in
                                  ("1.25", "1.5", "1.6", "1.7", "1.8", "1.9", "2", "2.5")]
w("g_baseline.json", base)
km = []
for s in (1, -1):
    km += [dict(base="K-median", kind="OR", eps=s * e) for e in
           (0.03, 0.05, 0.06, 0.07, 0.075, 0.08, 0.085, 0.09, 0.1, 0.12, 0.15, 0.2, 0.3)]
    km += [dict(base="K-median", kind="CP", phi=s * p) for p in
           (0.02, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.1, 0.11, 0.12, 0.15, 0.2, 0.3, 0.6)]
    km += [dict(base="K-median", kind="RB", theta=s * t) for t in
           (0.1, 0.2, 0.3, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.8, 1.0, 1.3)]
w("g_kmedian.json", km)
no = []
for s in (1, -1):
    no += [dict(base="none", kind="OR", eps=s * e) for e in (0.05, 0.08, 0.1, 0.11, 0.12, 0.13, 0.14, 0.15, 0.2)]
    no += [dict(base="none", kind="CP", phi=s * p) for p in (0.05, 0.1, 0.11, 0.12, 0.13, 0.14, 0.15, 0.2)]
    no += [dict(base="none", kind="RB", theta=s * t) for t in (0.3, 0.5, 0.55, 0.6, 0.65, 0.7, 1.0)]
w("g_none.json", no)
# matched incoherent controls: ONE incoherent parameter raised, the rest K-median (for the per-infidelity comparison)
mt = [dict(base=f"K-median:e2={v:g}") for v in (3e-3, 3.5e-3, 4e-3, 4.5e-3, 5e-3, 6e-3)]
mt += [dict(base=f"K-median:e1={v:g}") for v in (1e-3, 2e-3, 4e-3, 8e-3)]
mt += [dict(base=f"K-median:e_ro={v:g}") for v in (0.05, 0.07, 0.1, 0.13, 0.16)]
w("g_matched.json", mt)
# refinement of the e1-only control (after the first matched run: e1 = 1e-3 -> 1.0, 2e-3 -> 0.0) and e2 / e_ro
mt2 = [dict(base=f"K-median:e1={v:g}") for v in (1.25e-3, 1.5e-3, 1.75e-3)]
mt2 += [dict(base=f"K-median:e2={v:g}") for v in (5.5e-3, 7e-3)]
mt2 += [dict(base=f"K-median:e_ro={v:g}") for v in (0.2, 0.25)]
w("g_matched2.json", mt2)
# x-axis readout tilt (variant RBx) did not fail up to theta = 0.7: extend until success falls to 0
w("g_variants2.json", [dict(base="K-median", kind="RBx", theta=t) for t in (1.0, 1.3, 1.6, 2.0, 2.5)])
