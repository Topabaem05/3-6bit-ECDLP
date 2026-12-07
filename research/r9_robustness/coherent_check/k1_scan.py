"""k1_scan.py -- checker scan: exact laws (own CkDM) + 2,000 simulated campaigns (own driver, pinned rule S v3 / KF-G)
+ pre-job verdict per point.  Resumable: one JSON per point in out/points/.  At most 2 worker processes.

Run: OMP_NUM_THREADS=1 python -I -B k1_scan.py <phase> [workers=2] [T=2000]
phases: p1 (baseline, OR / CP / RB on K-median, combined), p2 (pure coherent, matched controls, beyond-cliff,
        mixed signs), pre (pre-job-only points), all
"""
import hashlib
import json
import math
import os
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import cklib as K  # noqa: E402

PTS = os.path.join(HERE, "out", "points")
LAWS = os.path.join(HERE, "laws")
# producer's stated 50 % points (used ONLY as the definition of the combined scale s, so s is comparable)
E50, P50, T50 = 0.07742, 0.09378, 0.52542


def P(fam, base="K-median", f=1.0, over=None, eps=0.0, phi=0.0, theta=0.0, axis="y", xmult=2.0, pre_only=False,
      grp=None, exact=False):
    sp = dict(fam=fam, base=base, f=f, over=over or {}, eps=round(eps, 6), phi=round(phi, 6),
              theta=round(theta, 6), axis=axis, xmult=xmult, pre_only=pre_only, grp=grp or fam, exact=exact)
    parts = [base + (f"x{f:g}" if f != 1.0 else "")] + [f"{k}={v:g}" for k, v in sorted((over or {}).items())]
    parts.append(fam)
    if eps:
        parts.append(f"eps={eps:+.5f}")
    if phi:
        parts.append(f"phi={phi:+.5f}")
    if theta:
        parts.append(f"theta={theta:+.5f}" + ("" if axis == "y" else "x"))
    if pre_only:
        parts.append("PREONLY")
    if exact:
        parts.append("EXACT")
    sp["tag"] = "|".join(parts)
    return sp


def phase(name):
    """Grids trimmed (machine shared, ~6x slower than unloaded) to the producer's own grid values around each
    cliff plus a few refinements; K-median and K-median x1.5 were run first in exact per-shot mode."""
    L = []
    if name in ("p1", "all"):
        for f in (1.0, 1.5, 1.6, 1.7, 1.8, 2.0):
            L.append(P("none", f=f, grp="baseline"))
        L.append(P("none", f=1.7, exact=True, grp="control exact"))
        L.append(P("OR", eps=0.08, exact=True, grp="control exact"))
        for e in (0.06, 0.07, 0.075, 0.08, 0.085, 0.09):
            L.append(P("OR", eps=e, grp="OR+"))
        for e in (0.07, 0.075, 0.08, 0.085, 0.09):
            L.append(P("OR", eps=-e, grp="OR-"))
        for ph in (0.08, 0.09, 0.095, 0.10, 0.11):
            L.append(P("CP", phi=ph, grp="CP+"))
        for ph in (0.08, 0.09, 0.10, 0.11):
            L.append(P("CP", phi=-ph, grp="CP-"))
        for th in (0.45, 0.5, 0.525, 0.55, 0.6):
            L.append(P("RB", theta=th, grp="RB"))
        for s in (0.5, 0.55, 0.6, 0.65, 0.7):
            L.append(P("ALL", eps=s * E50, phi=s * P50, theta=s * T50, grp="ALL"))
    if name in ("p2", "all"):
        for e in (0.10, 0.11, 0.12):
            L.append(P("OR", base="zero", eps=e, grp="pure OR+"))
        for e in (0.11, 0.12, 0.13):
            L.append(P("OR", base="zero", eps=-e, grp="pure OR-"))
        for ph in (0.12, 0.13, 0.14):
            L.append(P("CP", base="zero", phi=ph, grp="pure CP+"))
        for ph in (0.13, 0.14, 0.15):
            L.append(P("CP", base="zero", phi=-ph, grp="pure CP-"))
        for th in (0.6, 0.65, 0.7):
            L.append(P("RB", base="zero", theta=th, grp="pure RB"))
        for e2 in (5.5e-3, 6.0e-3):
            L.append(P("none", over=dict(e2=e2), grp="ctl e2"))
        for e1 in (1.5e-3, 1.75e-3):
            L.append(P("none", over=dict(e1=e1), grp="ctl e1"))
        for er in (0.13, 0.16):
            L.append(P("none", over=dict(e_ro=er), grp="ctl e_ro"))
        L.append(P("none", base="K-layered", grp="K-layered"))
        L.append(P("OR", eps=0.12, grp="far OR"))
        L.append(P("CP", phi=0.15, grp="far CP"))
        L.append(P("RB", theta=0.7, grp="far RB"))
        for s in (0.5, 0.7):
            L.append(P("ALL", eps=-s * E50, phi=-s * P50, theta=s * T50, grp="ALL mixed"))
        L.append(P("ORCP", eps=0.7 * E50, phi=0.7 * P50, grp="OR+CP"))
        for th in (1.3, 1.6):
            L.append(P("RBx", theta=th, axis="x", grp="RBx"))
    if name in ("p3", "all"):
        # refinement added after p1 / p2: mixed-sign combined scale between the producer's grid values 0.5 and 0.7
        for s in (0.55, 0.6, 0.65):
            L.append(P("ALL", eps=-s * E50, phi=-s * P50, theta=s * T50, grp="ALL mixed"))
    if name in ("pre", "all"):
        for th in (0.1, 0.125, 0.15, 0.175, 0.2, 0.3):
            L.append(P("RB", theta=th, pre_only=True, grp="pre RB"))
        for e in (0.15, 0.17, 0.18, 0.19, 0.2, 0.25):
            L.append(P("OR", eps=e, pre_only=True, grp="pre OR"))
        for e in (-0.15, -0.18, -0.2):
            L.append(P("OR", eps=e, pre_only=True, grp="pre OR-"))
        for ph in (0.2, 0.5, 1.0, 2.0, math.pi):
            L.append(P("CP", phi=ph, pre_only=True, grp="pre CP"))
        for s in (0.25, 0.3, 0.35, 0.4):
            L.append(P("ALL", eps=s * E50, phi=s * P50, theta=s * T50, pre_only=True, grp="pre ALL"))
        for th in (1.2, 1.3, 1.45, 1.6):
            L.append(P("RBx", theta=th, axis="x", pre_only=True, grp="pre RBx"))
    return L


def fn(tag):
    return hashlib.sha256(tag.encode()).hexdigest()[:20]


def setting_of(sp):
    return K.setting(sp["base"], f=sp["f"], **sp["over"])


def work(a):
    sp, T = a
    import ckcamp as CC
    path = os.path.join(PTS, fn(sp["tag"]) + ".json")
    if os.path.exists(path):
        return sp["tag"], "cached"
    t0 = time.time()
    s = setting_of(sp)
    coh = dict(eps=sp["eps"], phi=sp["phi"], theta=sp["theta"], rb_axis=sp["axis"], xmult=sp["xmult"])
    names = K.PREJOB_CIRCS if sp["pre_only"] else None
    laws = K.all_laws(s, coh, names)
    np.savez_compressed(os.path.join(LAWS, fn(sp["tag"]) + ".npz"), tag=sp["tag"], **laws)
    t_law = time.time() - t0
    out = dict(spec=sp, setting=s, sec_laws=t_law)
    out["infidelity"] = dict(r_sx=K.avg_infid_1q(K.rxm(sp["eps"]) @ K.SXM, K.SXM),
                             r_x=K.avg_infid_1q(K.rxm(sp["xmult"] * sp["eps"]) @ K.XM, K.XM),
                             r_cz=0.3 * (1 - math.cos(sp["phi"])), p_ro_tilt=math.sin(sp["theta"] / 2) ** 2)
    out["prejob"] = CC.prejob_eval(laws, 20000, sp["tag"])
    if not sp["pre_only"]:
        rs = CC.ctx()["rs"]
        mg = [rs.margins(laws[f"T{d}"], d) for d in range(1, 11)]
        Ef = {d: rs.f @ laws[f"T{d}"] for d in range(1, 11)}
        out["class_ii"] = dict(margin_by_key=[m[0] for m in mg], argmin_by_key=[m[1] for m in mg],
                               min_margin=min(m[0] for m in mg), all_class_ii=all(m[0] >= 0 for m in mg),
                               wrong_key_strict_gmax=[int(np.argmax(Ef[d]) + 1 != d) for d in range(1, 11)])
        # K-median and K-median x1.5 (first two points) and the 'exact' controls: per-shot rows + order guard
        exact = sp.get("exact", False) or sp["tag"] in ("K-median|none", "K-medianx1.5|none")
        out["campaign"] = CC.run_campaigns(laws, T, sp["tag"], fast=not exact)
    out["sec"] = time.time() - t0
    K.dumpj(out, path)
    c = out.get("campaign", {})
    return sp["tag"], dict(p=c.get("p_success"), pprod=c.get("p_success_product"), fc=c.get("false_cert_campaigns"),
                           dns=out["prejob"]["p_do_not_start"], sec=round(out["sec"], 1))


def main():
    ph = sys.argv[1]
    nw = min(2, int(sys.argv[2])) if len(sys.argv) > 2 else 2
    T = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
    os.makedirs(PTS, exist_ok=True)
    os.makedirs(LAWS, exist_ok=True)
    pts = phase(ph)
    print(ph, len(pts), "points", flush=True)
    t0 = time.time()
    with Pool(nw) as pool:
        for tag, r in pool.imap_unordered(work, [(p, T) for p in pts], chunksize=1):
            print(f"{time.time() - t0:7.0f}s {tag:55s} {r}", flush=True)


if __name__ == "__main__":
    main()
