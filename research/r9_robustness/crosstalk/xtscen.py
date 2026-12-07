"""xtscen.py -- scenario registry of the crosstalk track (all magnitudes are ASSUMPTIONS; see RESULTS.md section 2).

Each scenario: slug, group, setting (SPEC section 6 / physlib name or K-median-x<f>), XT parameters, campaigns.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xtlib import XT  # noqa: E402

# assumed bundles (RESULTS.md section 2.2)
PLAUSIBLE = dict(zz_khz=1.0, zz_spec_khz=1.0, p_th=0.01, p_md=0.005, spill_c=0.1, drive_phase=5e-4)
PESSIMISTIC = dict(zz_khz=3.0, zz_spec_khz=3.0, p_th=0.02, p_md=0.01, spill_c=0.3, drive_phase=1e-3)
STRESS = dict(zz_khz=10.0, zz_spec_khz=10.0, p_th=0.02, p_md=0.03, spill_c=0.5, drive_phase=3e-3)

SCEN = []


def add(slug, group, setting, T, **xt):
    SCEN.append(dict(slug=slug, group=group, setting=setting, xt=XT(**xt), T=T))


# ---- baselines (no crosstalk)
add("base_Kmedian", "baseline", "K-median", 10000)
add("base_x1.25", "baseline", "K-median-x1.25", 4000)
add("base_x1.5", "baseline", "K-median-x1.5", 10000)
add("base_x1.75", "baseline", "K-median-x1.75", 4000)
add("base_x2", "baseline", "K-median-x2", 10000)
# ---- always-on ZZ on the 4 internal T5 edges (K-median)
for z in (1, 3, 5, 10, 15, 20, 25, 30, 40, 50, 70, 100):
    add(f"zz_{z:g}kHz", "zz", "K-median", 4000, zz_khz=float(z))
for z in (-10, -30):
    add(f"zz_m{-z:g}kHz", "zz_sign", "K-median", 4000, zz_khz=float(z))
for e in ("0-1", "1-2", "1-3", "3-4"):
    add(f"zz_30kHz_edge{e}", "zz_edge", "K-median", 4000, zz_edges_khz={e: 30.0})
add("zz_30kHz_control_edges", "zz_edge", "K-median", 4000, zz_edges_khz={"0-1": 30.0, "1-2": 30.0, "1-3": 30.0})
for z in (1, 3, 10):
    add(f"zz_{z:g}kHz_x1.5", "zz_x1.5", "K-median-x1.5", 4000, zz_khz=float(z))
for z in (3, 10):
    add(f"zz_{z:g}kHz_x2", "zz_x2", "K-median-x2", 4000, zz_khz=float(z))
# ---- external heavy-hex spectators (excited with prob p_th) + internal ZZ
for z in (3, 10, 30):
    add(f"spec_{z:g}kHz_p0.02", "spectator", "K-median", 4000, zz_khz=float(z), zz_spec_khz=float(z), p_th=0.02)
add("spec_only_30kHz_p0.05", "spectator", "K-median", 4000, zz_spec_khz=30.0, p_th=0.05)
# ---- measurement-induced dephasing of the control's T5 neighbours (per control measurement)
for p in (0.003, 0.01, 0.02, 0.03, 0.05, 0.1, 0.2):
    add(f"md_{p:g}", "md", "K-median", 4000, p_md=p)
add("md_0.03_all4", "md", "K-median", 4000, p_md=0.03, p_md_far=0.03)
for p in (0.01, 0.03):
    add(f"md_{p:g}_x1.5", "md_x1.5", "K-median-x1.5", 4000, p_md=p)
# ---- incoherent spillover of gate errors to T5 neighbours
for cc in (0.1, 0.3, 0.5, 1.0, 3.0):
    add(f"spill_{cc:g}", "spill", "K-median", 4000, spill_c=cc)
for cc in (0.1, 0.3):
    add(f"spill_{cc:g}_x1.5", "spill_x1.5", "K-median-x1.5", 4000, spill_c=cc)
# ---- coherent drive-induced neighbour phase
for dp in (1e-3, 3e-3, 5e-3, 1e-2, 3e-2):
    add(f"drive_{dp:g}", "drive", "K-median", 4000, drive_phase=dp)
add("drive_m0.01", "drive", "K-median", 4000, drive_phase=-1e-2)
for dp in (1e-3, 3e-3):
    add(f"drive_{dp:g}_x1.5", "drive_x1.5", "K-median-x1.5", 4000, drive_phase=dp)
# ---- bundles
for s, tag in (("K-median", "Kmedian"), ("K-median-x1.5", "x1.5"), ("K-median-x2", "x2")):
    add(f"bundle_plausible_{tag}", "bundle", s, 6000, **PLAUSIBLE)
    add(f"bundle_pessimistic_{tag}", "bundle", s, 6000, **PESSIMISTIC)
add("bundle_stress_Kmedian", "bundle", "K-median", 6000, **STRESS)

BY_SLUG = {s["slug"]: s for s in SCEN}
assert len(BY_SLUG) == len(SCEN)
