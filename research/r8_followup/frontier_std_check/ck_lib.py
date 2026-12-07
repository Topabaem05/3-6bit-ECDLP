"""ck_lib.py -- shared helpers of the independent check of TRACK F-B frontier_std (simulation only).

Law generation uses the UPSTREAM FR-C proxy simulator frontier_curves/fc_sim.py (BranchDMn + proxy_circuit), imported
read-only with bytecode writing disabled; the producer's fs_sim.py is NOT used.  Curve arithmetic, KF proxy circuit,
budget accounting, rule and Monte-Carlo are the checker's own code.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys

sys.dont_write_bytecode = True
for _v in ("OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "RAYON_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
FRC = "/Users/topamini/code/양자연구/research/r8_followup/frontier_curves"
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
sys.path.insert(0, FRC)
import fc_sim as S  # noqa: E402  (upstream FR-C simulator, read-only)

# FR-C canonical curves (frontier_curves/out/s1_catalog.json); r = 11 uses the R6 reference curve (7, 2, 6), G = (1, 3)
CURVES = {11: (7, 2, 6, (1, 3)), 13: (7, 0, 3, (1, 2)), 17: (11, 2, 4, (0, 2)), 19: (13, 0, 2, (1, 4)),
          23: (17, 3, 5, (1, 3))}
LAYS = {4: dict(n=5, edges=[(0, 1), (1, 2), (1, 3), (3, 4)], ctrl=1, reg=[0, 2, 3, 4]),
        5: dict(n=6, edges=[(0, 3), (0, 4), (1, 4), (1, 5), (2, 4)], ctrl=4, reg=[0, 1, 2, 3, 5])}
ONEQ = 2.2


def kappas():
    js = json.load(open(os.path.join(FRC, "out", "s6a_proxy_calib.json")))
    return {st: js["fitted"][f"H-direct|{st}"]["kappa_mean"] for st in ("K-median", "K-good")}


def seed_of(tag):
    return int(hashlib.sha256(("ck|" + tag).encode()).hexdigest()[:15], 16)


# ------------------------------------------------------------------ own EC arithmetic
def ec_points(p, a, b):
    pts = sorted((x, y) for x in range(p) for y in range(p) if (y * y - (x ** 3 + a * x + b)) % p == 0)
    return pts


def ec_add(P, Q, a, p):
    if P is None:
        return Q
    if Q is None:
        return P
    if P[0] == Q[0] and (P[1] + Q[1]) % p == 0:
        return None
    if P == Q:
        lam = (3 * P[0] * P[0] + a) * pow(2 * P[1], p - 2, p) % p
    else:
        lam = (Q[1] - P[1]) * pow((Q[0] - P[0]) % p, p - 2, p) % p
    x = (lam * lam - P[0] - Q[0]) % p
    return (x, (lam * (P[0] - x) - P[1]) % p)


class Curve:
    def __init__(self, r):
        p, a, b, G = CURVES[r]
        self.p, self.a, self.b, self.G, self.r = p, a, b, G, r
        self.pts = [None] + ec_points(p, a, b)
        assert len(self.pts) == r, (r, len(self.pts))
        self.lab = {P: i for i, P in enumerate(self.pts)}
        self.mult = [None]
        for _ in range(1, r):
            self.mult.append(ec_add(self.mult[-1], G, a, p))
        assert ec_add(self.mult[-1], G, a, p) is None

    def table(self, k):
        """label permutation l -> label(P_l + [k]G), padded with the identity on unused labels."""
        C = self.mult[k % self.r]
        L = (self.r - 1).bit_length()
        t = [self.lab[ec_add(self.pts[l], C, self.a, self.p)] for l in range(self.r)]
        return np.array(t + list(range(self.r, 1 << L)), dtype=np.int64)


def budgets(r, m, B):
    L = (r - 1).bit_length()
    a = ([4, 9, 20, 33] if L == 4 else [4, 10, 22, 45, 0.75 * B])[:m]
    return a + [B] * m


def setting(name, f):
    s = dict(S.SETTINGS[name])
    for k in ("e1", "e2", "e_ro"):
        s[k] *= f
    for k in ("T1", "T2"):
        s[k] /= f
    return s


def kf_proxy_circuit(r, ma, mb, stage_cz, stage_1q, layout):
    """key-free control proxy: same stage template and per-stage noise budgets as the targets; the register block is
    the IDENTITY; b-stage s gets a virtual rz kick alpha_s = 2 pi 2^(mb-1-s) phi_b on the control, phi_b = 1/2^(mb+1)
    (as w8_hdirect/kf_build.py: noiseless law = delta(u = 0) x F_Mb(phi_b - v / Mb))."""
    ctrl, regq, edges = layout["ctrl"], layout["reg"], layout["edges"]
    L = len(regq)
    ident = list(range(1 << L))
    phi_b = 1.0 / (1 << (mb + 1))
    ops, si = [], 0
    for reg, m in (("ca", ma), ("cb", mb)):
        done = []
        for i in range(m):
            ops += S.H_OPS(ctrl)
            if reg == "cb":
                ops.append(("rz", ctrl, 2 * math.pi * (2 ** (m - 1 - i)) * phi_b))
            ops += S.proxy_block(ctrl, regq, ident, stage_cz[si], stage_1q[si], edges)
            ops += S.stage_tail(ctrl, reg, i, done)
            done.append((reg, i))
            si += 1
    return ops


def sim_group(r, m, st, f, B, kap, keys=None, noiseless=False, skip_kf=False):
    """proxy laws {d: Q (Ma*Mb,)} for the target keys and 'KF', plus durations (s)."""
    C = Curve(r)
    L = (r - 1).bit_length()
    lay = LAYS[L]
    bud = budgets(r, m, B)
    cz = [kap * x for x in bud]
    oq = [ONEQ * kap * x for x in bud]
    s = setting(st, f)
    if noiseless:
        s = dict(s, e1=0.0, e2=0.0, e_ro=0.0, T1=1e30, T2=1e30)
    keys = list(range(1, r)) if keys is None else keys
    laws, durs = {}, {}
    for d in keys:
        ops = S.proxy_circuit(r, m, m, d, cz, oq, lay, C.table)
        Q, dur = S.simulate(ops, s, L + 1, m, m)
        laws[d] = Q.ravel()
        durs[d] = dur
    if not skip_kf:
        ops = kf_proxy_circuit(r, m, m, cz, oq, lay)
        Q, dur = S.simulate(ops, s, L + 1, m, m)
        laws["KF"] = Q.ravel()
        durs["KF"] = dur
    return laws, durs, float(sum(bud))


def group_name(r, m, st, f, B):
    return f"r{r}_m{m}{m}_{st}_x{f:g}_B{B:g}"
