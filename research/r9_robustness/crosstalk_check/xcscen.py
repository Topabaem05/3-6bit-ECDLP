"""xcscen.py -- checker's scenario list (definitions transcribed from the producer's RESULTS.md sections 2 and 5.1;
magnitudes are the producer's ASSUMPTIONS, re-entered here by hand)."""
from __future__ import annotations

SC = {}


def add(name, f=1.0, **kw):
    SC[name] = dict(f=f, **kw)


for f, tag in ((1.0, "Kmedian"), (1.25, "x1.25"), (1.5, "x1.5"), (1.75, "x1.75"), (2.0, "x2")):
    add(f"base_{tag}", f)
for z in (1, 3, 5, 10, 15, 20, 25, 30, 40, 50, 70, 100):
    add(f"zz_{z}kHz", zz_khz=z)
add("zz_m10kHz", zz_khz=-10)
add("zz_m30kHz", zz_khz=-30)
for e in ((0, 1), (1, 2), (1, 3), (3, 4)):
    add(f"zz_30kHz_edge{e[0]}-{e[1]}", zz_edges={e: 30})
add("zz_30kHz_control_edges", zz_edges={(0, 1): 30, (1, 2): 30, (1, 3): 30})
for z in (1, 3, 10):
    add(f"zz_{z}kHz_x1.5", 1.5, zz_khz=z)
for z in (3, 10):
    add(f"zz_{z}kHz_x2", 2.0, zz_khz=z)
for z in (3, 10, 30):
    add(f"spec_{z}kHz_p0.02", zz_khz=z, spec_khz=z, p_th=0.02)
add("spec_only_30kHz_p0.05", spec_khz=30, p_th=0.05)
for p in (0.003, 0.01, 0.02, 0.03, 0.05, 0.1, 0.2):
    add(f"md_{p:g}", p_md=p)
add("md_0.03_all4", p_md=0.03, md_q=[0, 2, 3, 4])
add("md_0.01_x1.5", 1.5, p_md=0.01)
add("md_0.03_x1.5", 1.5, p_md=0.03)
for c in (0.1, 0.3, 0.5, 1, 3):
    add(f"spill_{c:g}", spill=c)
add("spill_0.1_x1.5", 1.5, spill=0.1)
add("spill_0.3_x1.5", 1.5, spill=0.3)
for d in (0.001, 0.003, 0.005, 0.01, 0.03):
    add(f"drive_{d:g}", drive=d)
add("drive_m0.01", drive=-0.01)
add("drive_0.001_x1.5", 1.5, drive=0.001)
add("drive_0.003_x1.5", 1.5, drive=0.003)
BUNDLES = dict(plausible=dict(zz_khz=1, spec_khz=1, p_th=0.01, p_md=0.005, spill=0.1, drive=5e-4),
               pessimistic=dict(zz_khz=3, spec_khz=3, p_th=0.02, p_md=0.01, spill=0.3, drive=1e-3),
               stress=dict(zz_khz=10, spec_khz=10, p_th=0.02, p_md=0.03, spill=0.5, drive=3e-3))
for b in ("plausible", "pessimistic"):
    for f, tag in ((1.0, "Kmedian"), (1.5, "x1.5"), (2.0, "x2")):
        add(f"bundle_{b}_{tag}", f, **BUNDLES[b])
add("bundle_stress_Kmedian", 1.0, **BUNDLES["stress"])
# extra exact-law points for the class (ii) break region (section 5.3 of the producer)
EXTRA = {}
for z in (60, 80):
    EXTRA[f"zz_{z}kHz"] = dict(f=1.0, zz_khz=z)
EXTRA["zz_m70kHz"] = dict(f=1.0, zz_khz=-70)
for d in (0.015, 0.02, 0.05):
    EXTRA[f"drive_{d:g}"] = dict(f=1.0, drive=d)
EXTRA["md_0.3"] = dict(f=1.0, p_md=0.3)
EXTRA["spill_5"] = dict(f=1.0, spill=5)
EXTRA["spill_10"] = dict(f=1.0, spill=10)
EXTRA["zz50_drive0.01"] = dict(f=1.0, zz_khz=50, drive=0.01)
# alternative timing conventions (checker sensitivity): dephasing at the measurement MIDPOINT, gate actions ordered at
# the gate MIDPOINT (the primary runs use the producer-matching start conventions, see xclib)
for _n in ("md_0.03", "md_0.05", "md_0.1", "md_0.01_x1.5", "md_0.03_x1.5", "drive_0.005", "drive_0.01",
           "drive_0.003_x1.5", "bundle_plausible_Kmedian", "bundle_plausible_x1.5", "bundle_pessimistic_Kmedian",
           "bundle_stress_Kmedian", "zz_30kHz", "spill_0.5"):
    EXTRA[_n + "_alt"] = dict(SC[_n], md_pos=0.5, gf=0.5)
