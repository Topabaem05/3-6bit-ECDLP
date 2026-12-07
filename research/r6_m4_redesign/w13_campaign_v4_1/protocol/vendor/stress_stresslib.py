"""stresslib.py -- kf_gap / stress: key-free dependence families on top of the exact campaign-v4 laws (r = 11, H-direct).

SIMULATION ONLY.  Nothing is submitted to IBM; no credentials; no network.
Other tracks are used READ-ONLY (sys.path imports with bytecode writing disabled; no file of another track is written):
  * w11_campaign_v4/w11lib.py, w11sim.py  -- the frozen-protocol simulator (operator + analyst + referee roles) and the
                                            pinned rule S v3 loader (sha256 checked by w11lib.rule()).
  * w8_hdirect/w8lib.py, compile_hdirect.py, kf_build.py -- the coordinate-only compiler, the KF builder and the
                                            dmsim noise settings (used by s1 for the exact branch-simulated families).
  * r1_qasm_audit/dmsim.py               -- BranchDM (subclassed in s1, never modified).
Leak rule: laws written by this track are indexed by KEY (target / KAT key d) or by role (KF, CAL pattern name), never
by file ID.  The sealed ID -> key map is read only inside the simulator (in memory, as w11sim does) and nothing derived
per ID is written anywhere.

Record convention (campaign_v4.json "registers"): ca[i] -> bit i, cb[i] -> bit 4+i, u = sum ca[i] 2^i,
v = sum cb[i] 2^i, cell x = 16 u + v.  Laws are 256-vectors over x.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
KFGAP = os.path.dirname(HERE)
R6 = os.path.dirname(KFGAP)
RESEARCH = os.path.dirname(R6)
W8 = os.path.join(R6, "w8_hdirect")
W11 = os.path.join(R6, "w11_campaign_v4")
R1 = os.path.join(RESEARCH, "r1_qasm_audit")
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

for p in (W11, W8):
    if p not in sys.path:
        sys.path.insert(0, p)
import w11lib as WL  # noqa: E402
import w11sim as WS  # noqa: E402

EPS_GRID = [0.005, 0.01, 0.02, 0.05, 0.1, 0.2]
KEYS = list(range(1, 11))
KAT_KEYS = (2, 3)
N_T = 8192
LN_ALPHA1 = math.log(1e7)          # pair threshold of rule S v3 (alpha1 = 1e-7), read back from the rule in s2
U = np.arange(256) >> 4
V = np.arange(256) & 15
REV4 = np.array([int(f"{i:04b}"[::-1], 2) for i in range(16)])


# ============================================================================================ io
def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def dumpj(obj, path):
    WL.dumpj(obj, path)


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def seed_of(tag):
    return WL.seed_of("kf_gap/stress|" + tag)


def wilson(k, n):
    return WL.wilson(k, n)


def wilson_upper_one_sided(k, n, conf=0.95):
    """one-sided upper Wilson bound at level conf (z = Phi^-1(conf))."""
    from statistics import NormalDist
    z = NormalDist().inv_cdf(conf)
    if n == 0:
        return 1.0
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return min(1.0, c + h)


def clopper_pearson_upper(k, n, conf=0.95):
    """exact one-sided upper bound (beta quantile by bisection on the binomial cdf; no scipy needed)."""
    if k >= n:
        return 1.0
    a = 1.0 - conf

    def cdf(p):                                   # P(Bin(n, p) <= k)
        if p <= 0:
            return 1.0
        lp, lq = math.log(p), math.log1p(-p)
        terms = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq
                 for i in range(k + 1)]
        m = max(terms)
        return math.exp(m) * sum(math.exp(t - m) for t in terms)
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if cdf(mid) > a:
            lo = mid
        else:
            hi = mid
    return hi


# ============================================================================================ rule S (pinned)
_RS = {}


def rule():
    """pinned rule S v3 object for design H-direct/T5/(4,4) (w11lib.rule checks both sha256 before import)."""
    if "rs" not in _RS:
        _RS["S"], _RS["rs"] = WL.rule()
    return _RS["rs"]


def ef(Q):
    """E_Q[f_j], j = 1..10 under the frozen statistic f (10, 256)."""
    return rule().f @ np.asarray(Q, float).ravel()


def margin_profile(Q, d=None):
    """exact population quantities of law Q under the frozen statistic.
    fmax = argmax_j E_Q f_j (1-based); fmax_margin = E f_fmax - max_{i != fmax} E f_i (> 0: strict maximiser);
    true_margin = E f_d - max_{i != d} E f_i (>= 0: class (ii) for an i.i.d. law, THEOREM.md);
    growth_fmax = expected per-shot log-growth of the weakest pair test of fmax (best theta of the grid);
    n_needed_fmax = ln(1/alpha1) / growth (inf if growth <= 0) -- order of magnitude of the shots at which fmax's
    weakest pair test reaches the threshold."""
    rs = rule()
    e = ef(Q)
    j = int(np.argmax(e))
    others = np.delete(e, j)
    out = dict(fmax=j + 1, fmax_margin=float(e[j] - others.max()))
    g = rs.growth(Q, j + 1)
    out["growth_fmax"] = float(g)
    out["n_needed_fmax"] = float(rs.thr1 / g) if g > 0 else math.inf
    if d is not None:
        out["true_margin"] = float(e[d - 1] - np.delete(e, d - 1).max())
        gd = rs.growth(Q, d)
        out["growth_true"] = float(gd)
    return out


# ============================================================================================ law helpers
def norm(P):
    P = np.clip(np.asarray(P, float).ravel(), 0, None)
    return P / P.sum()


def marg_u(P):
    return np.asarray(P, float).reshape(16, 16).sum(1)


def marg_v(P):
    return np.asarray(P, float).reshape(16, 16).sum(0)


def mutual_information(P):
    A = np.asarray(P, float).reshape(16, 16)
    pa, pb = A.sum(1), A.sum(0)
    PP = np.outer(pa, pb)
    m = A > 0
    return float((A[m] * np.log(A[m] / PP[m])).sum())


# ---------------------------------------------------------------------------------------- maps g: u -> v (16 -> 16)
def map_table(name):
    """v = g(u).  'id' identity on 4 bits (= the 'M_b u / M_a scaled' map, since M_a = M_b = 16); 'neg' v = -u mod 16;
    'rev' 4-bit reversal; 'mulC' v = C u mod 16 (key-like: u ~ 16k/11 -> v ~ 16 (Ck mod 11)/11, i.e. key C mod 11);
    mul2 is also the off-by-one register copy cb[i] <- ca[i-1] (cb[0] = 0); 'shr1' cb[i] <- ca[i+1]; 'rot1' / 'rotr1'
    cyclic off-by-one copies."""
    u = np.arange(16)
    if name == "id":
        return u.copy()
    if name == "neg":
        return (-u) % 16
    if name == "rev":
        return REV4.copy()
    if name.startswith("mul"):
        c = int(name[3:])
        return (c * u) % 16
    if name == "shr1":                      # cb[i] <- ca[i+1] (off-by-one copy downwards), v = u >> 1
        return u >> 1
    if name == "rot1":                      # cb[i] <- ca[i-1 mod 4] (cyclic off-by-one), v = rotl(u)
        return ((u << 1) | (u >> 3)) & 15
    if name == "rotr1":                     # cb[i] <- ca[i+1 mod 4], v = rotr(u)
        return ((u >> 1) | ((u & 1) << 3)) & 15
    raise ValueError(name)


MAPS_MAIN = ["id", "neg", "rev"]
MAPS_SCAN = (["id", "neg", "rev"] + [f"mul{c}" for c in range(2, 16) if c != 15]      # mul15 == neg
             + ["shr1", "rot1", "rotr1"])                                              # mul2 = off-by-one cb[i] <- ca[i-1]


# ---------------------------------------------------------------------------------------- N1 record-level copy
def copy_component(P, g):
    """sum_u p_a(u) delta(x = 16 u + g(u)): the record with v replaced by g(u) (u kept)."""
    pa = marg_u(P)
    out = np.zeros(256)
    out[16 * np.arange(16) + g] += pa
    return out


def n1_law(P, eps, mapname):
    return norm((1 - eps) * norm(P) + eps * copy_component(norm(P), map_table(mapname)))


# ---------------------------------------------------------------------------------------- N2r record-only carry-over
def cell_bits(x):
    return WL.cell_bits(x)


def bits_cell(b):
    return WL.bits_cell(b)


def carry_kernel(eps, links=tuple(range(1, 8))):
    """K[x, x'] for the record-level carry-over chain over bits in measurement order (ca0..ca3, cb0..cb3):
    b'_0 = b_0; for i in links: b'_i = b'_{i-1} with prob eps, else b_i (copies the previous RECORDED bit, so runs can
    propagate); bits not in links are kept.  links = (4,) isolates the cross-register link ca[3] -> cb[0]."""
    K = np.zeros((256, 256))
    B = cell_bits(np.arange(256))
    for x in range(256):
        # distribution over recorded bit strings, built bit by bit (state = recorded prefix)
        dist = {(int(B[x, 0]),): 1.0}
        for i in range(1, 8):
            nd = {}
            for pref, pr in dist.items():
                if i in links:
                    opts = ((pref[-1], eps), (int(B[x, i]), 1.0 - eps))
                else:
                    opts = ((int(B[x, i]), 1.0),)
                for bit, w in opts:
                    if w == 0:
                        continue
                    k = pref + (bit,)
                    nd[k] = nd.get(k, 0.0) + pr * w
            dist = nd
        for pref, pr in dist.items():
            K[x, int(bits_cell(np.array(pref)))] += pr
    return K


_KC = {}


def n2r_law(P, eps, links="all"):
    key = (round(eps, 12), links)
    if key not in _KC:
        _KC[key] = carry_kernel(eps, tuple(range(1, 8)) if links == "all" else (4,))
    return norm(norm(P) @ _KC[key])


# ---------------------------------------------------------------------------------------- N4 fixed key-free contaminant
def contaminant(m_u, g):
    out = np.zeros(256)
    out[16 * np.arange(16) + g] += np.asarray(m_u, float) / np.sum(m_u)
    return out


def n4_law(P, eps, m_u, mapname):
    return norm((1 - eps) * norm(P) + eps * contaminant(m_u, map_table(mapname)))


def shor_u_marginal():
    """ideal (key-independent) u-marginal of the Shor law = rule S v3's smoothing reference pa_ref."""
    return np.asarray(rule().pa_ref, float)


# ============================================================================================ base laws (key-indexed)
_BASE = {}


def base_laws(setting):
    """KEY-indexed exact v4 laws of one setting (in memory): dict(target={d: P}, kat={k: P}, kf=P, cal={name: P}).
    Uses w11lib.key_laws (reads the sealed map in memory; returns no IDs)."""
    if setting not in _BASE:
        tg, kt, kf = WL.key_laws(setting)
        cal = {n: norm(WL.cal_law(n, setting)) for n in ("CALA", "CALB", "CALC", "CALD")}
        _BASE[setting] = dict(target={d: norm(P) for d, P in tg.items()}, kat={k: norm(P) for k, P in kt.items()},
                              kf=norm(kf), cal=cal)
    return _BASE[setting]


# ============================================================================================ family specification
def family_specs():
    """All (family, variant) cells.  'kind' picks the law transform; exact branch-simulated families (N2f, N3) read the
    key-indexed npz written by s1_exact_laws.py."""
    out = []
    for m in MAPS_MAIN:
        out.append(dict(family="N1", variant=f"copy_{m}", kind="n1", map=m))
    out.append(dict(family="N2", variant="carry_record_all", kind="n2r", links="all"))
    out.append(dict(family="N2", variant="carry_record_cross", kind="n2r", links="cross"))
    out.append(dict(family="N2", variant="carry_ff_all", kind="exact", exact="n2f_all"))
    out.append(dict(family="N3", variant="reset_fail_all", kind="exact", exact="n3_all"))
    out.append(dict(family="N3", variant="reset_fail_cross", kind="exact", exact="n3_cross"))
    for mu in ("kfu", "shor"):
        for m in MAPS_MAIN:
            out.append(dict(family="N4", variant=f"mix_{mu}_{m}", kind="n4", mu=mu, map=m))
    return out


def spec_by_variant(variant, extra=None):
    for s in family_specs() + list(extra or []):
        if s["variant"] == variant:
            return s
    if variant.endswith("_targets_only"):                       # positive control: noise on targets only
        sp = dict(spec_by_variant(variant[: -len("_targets_only")]))
        sp.update(variant=variant, roles=["target"], family=sp["family"] + "-ctl")
        return sp
    if variant.startswith("copy_") and variant[5:] in MAPS_SCAN:
        return dict(family="N1", variant=variant, kind="n1", map=variant[5:])
    if variant.startswith("mix_"):
        _, mu, m = variant.split("_", 2)
        return dict(family="N4", variant=variant, kind="n4", mu=mu, map=m)
    raise KeyError(variant)


_EXACT = {}


def exact_npz(name):
    if name not in _EXACT:
        _EXACT[name] = np.load(os.path.join(OUT, f"exact_laws_{name}.npz"))
    return _EXACT[name]


def eps_tag(eps):
    return f"{eps:.4f}"


class NoisyLaws:
    """Noisy law of every PUB role under one (spec, eps, setting).  role in target / kat / kf / cal; for target and kat
    the circuit is identified by its key, for cal by the pattern name."""

    def __init__(self, spec, eps, setting):
        self.spec, self.eps, self.setting = spec, float(eps), setting
        self.base = base_laws(setting)
        if spec["kind"] == "n4":
            self.m_u = marg_u(self.base["kf"]) if spec["mu"] == "kfu" else shor_u_marginal()
        self._c = {}

    def transform(self, P):
        s, e = self.spec, self.eps
        if e == 0:
            return norm(P)
        if s["kind"] == "n1":
            return n1_law(P, e, s["map"])
        if s["kind"] == "n2r":
            return n2r_law(P, e, s["links"])
        if s["kind"] == "n4":
            return n4_law(P, e, self.m_u, s["map"])
        raise ValueError(s["kind"])

    def law(self, role, ident):
        """ident: key (target / kat), None (kf) or pattern name (cal)."""
        k = (role, ident)
        if k in self._c:
            return self._c[k]
        s = self.spec
        if "roles" in s and role not in s["roles"]:
            P = self._base(role, ident)
        elif s["kind"] == "exact":
            z = exact_npz(s["exact"])
            if self.eps == 0:
                P = self._base(role, ident)
            else:
                name = {"target": f"d{ident}", "kat": f"d{ident}", "kf": "KF", "cal": str(ident)}[role]
                key = f"{name}|{self.setting}|{eps_tag(self.eps)}"
                if key not in z.files:                      # finer eps grid of s1b (n3_all, n2f_all only)
                    z = exact_npz(s["exact"] + "_fine")
                P = norm(z[key])
        else:
            P = self.transform(self._base(role, ident))
        self._c[k] = P
        return P

    def _base(self, role, ident):
        b = self.base
        if role == "target":
            return b["target"][ident]
        if role == "kat":
            return b["kat"][ident]
        if role == "kf":
            return b["kf"]
        if role == "cal":
            return b["cal"][ident]
        raise ValueError(role)
