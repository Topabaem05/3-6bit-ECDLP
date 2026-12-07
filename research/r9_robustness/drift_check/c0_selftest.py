"""c0_selftest.py -- checker self-test: pins, noiseless laws, own DM simulator vs R1 dmsim (external reference) and vs
kf_gap physlib (asymmetric readout, initial bit flips; external reference), and the frozen rule loads.
Run: OMP_NUM_THREADS=2 python -I -B c0_selftest.py"""
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import chklib as C  # noqa: E402

t0 = time.time()
out = dict(pins=C.PIN_REPORT)
nl = dict(C.KM, e1=0.0, e2=0.0, e_ro=0.0, T1=float("inf"), T2=float("inf"))
# 1. noiseless laws
tv = {}
for d in C.KEYS:
    tv[d] = 0.5 * float(np.abs(C.law(C.target_ops(d), nl) - C.ideal(d)).sum())
sys.path.insert(0, C.W8)
import kf_build as K  # noqa: E402

kfi = K.kf_ideal_law().ravel()
tv["KF"] = 0.5 * float(np.abs(C.law(C.kf_ops(), nl) - kfi).sum())
camp = C.campaign()
pats = camp["calibration"]["patterns"]
cal_ok = {}
for nm, pat in pats.items():
    P = C.law(C.cal_ops(nm), C.KM)
    u = sum(int(pat[i]) << i for i in range(4))
    v = sum(int(pat[4 + i]) << i for i in range(4))
    cal_ok[nm] = dict(modal=int(np.argmax(P)), pattern_cell=16 * u + v, p_pattern=float(P[16 * u + v]))
out["noiseless_tvd_to_ideal"] = tv
out["cal_modal_KM"] = cal_ok
# 2. vs dmsim
sys.path.insert(0, os.path.join(C.RESEARCH, "r1_qasm_audit"))
import dmsim  # noqa: E402


def dms(ops, prm):
    nz = dmsim.Noise(e1=prm["e1"], e2=prm["e2"], e_ro=prm["e_ro"], T1=prm["T1"], T2=prm["T2"], t1q=prm["t1q"],
                     t2q=prm["t2q"], t_meas=prm["t_meas"], t_ff=prm["t_ff"])
    p = dmsim.BranchDM(nz).run_ops(ops).probs256()
    r = np.arange(256)
    P = np.zeros(256)
    np.add.at(P, 16 * (r & 15) + (r >> 4), p)
    return P


dd = {}
for f in (1.0, 2.0, 4.0):
    prm = C.scaled(f)
    m = 0.0
    for nm in C.KEYS + ["KF", "CALA", "CALB", "CALC", "CALD"]:
        ops = C.circ_ops(nm)
        m = max(m, float(np.abs(C.law(ops, prm) - dms(ops, prm)).max()))
    dd[f"x{f:g}"] = m
out["max_abs_diff_vs_dmsim"] = dd
# 3. vs physlib (asymmetric readout and initial bit flips)
sys.path.insert(0, os.path.join(C.R6, "kf_gap", "physics"))
import physlib as PL  # noqa: E402

pd = {}
for e01, e10 in ((0.45, 0.015), (0.6, 0.015), (0.015, 0.5)):
    m = 0.0
    for nm in (1, 7, 10, "KF"):
        ops = C.circ_ops(nm)
        Pm = C.law(ops, dict(C.KM, e01=e01, e10=e10))
        Pp = PL.law(ops, "K-median", extra=PL.PhysExtra(e01=e01, e10=e10)).ravel()
        m = max(m, float(np.abs(Pm - Pp).max()))
    pd[f"e01={e01},e10={e10}"] = m
# initial flips: control p_c, register p_r (product initial diagonal)
pc, pr = 0.2, 0.3
diag = np.ones(32)
for idx in range(32):
    for q in range(5):
        b = (idx >> q) & 1
        p = pc if q == 1 else pr
        diag[idx] *= p if b else (1 - p)
m = 0.0
for nm in (3, 6, 10):
    ops = C.circ_ops(nm)
    Pm = C.law(ops, C.KM, init_diag=diag)
    Pp = PL.law(ops, "K-median", extra=PL.PhysExtra(p_init_c=pc, p_init_r=pr)).ravel()
    m = max(m, float(np.abs(Pm - Pp).max()))
pd["init_flips_pc0.2_pr0.3"] = m
out["max_abs_diff_vs_physlib"] = pd
# 4. K-median margins
mg = {d: C.margin(C.law_of(d, C.KM), d) for d in C.KEYS}
out["KM_margins"] = {d: dict(margin=v[0], argmin_j=v[1]) for d, v in mg.items()}
out["KM_min_margin"] = min(v[0] for v in mg.values())
out["seconds"] = time.time() - t0
C.dumpj(out, os.path.join(C.OUT, "c0_selftest.json"))
print({k: out[k] for k in ("noiseless_tvd_to_ideal", "max_abs_diff_vs_dmsim", "max_abs_diff_vs_physlib",
                           "KM_min_margin", "seconds")})
print(cal_ok)
