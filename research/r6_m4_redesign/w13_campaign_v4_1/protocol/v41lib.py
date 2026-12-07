"""v41lib.py -- w13 / PART protocol: shared simulation library for campaign v4.1 (simulation only, nothing submitted).

Upstream code is used READ-ONLY (bytecode writing disabled; sha256 checked before import):
  w11_campaign_v4/w11lib.py, w11sim.py   frozen-protocol primitives (per-shot draws, analyst + referee arrays)
  kf_gap files                            COPIED into ./vendor (PROVENANCE.json: source sha256 = copy sha256)
Roles: this module plays operator and referee in SIMULATION.  It reads the X1 sealed ID -> key manifest IN MEMORY only
(as w11sim does); every value it returns is aggregated or key-indexed; it never writes an ID -> key pairing.

Stress families (kf_gap/stress + kf_gap/mitigation definitions, same record convention x = 16 u + v):
  map:<g>      with prob eps the b record is replaced by g(u) (u kept): copy_id g = u, copy_neg g = -u, copy_mul10
               g = 10u, map:2,8 g = 2u + 8 (mod 16)                      [exact law transform]
  carry_record carry-over chain over recorded bits ca0..cb3 (copy of stresslib.carry_kernel, verbatim)
  carry_ff_all / reset_fail_all / reset_fail_cross: exact dmsim-subclass laws written by kf_gap/stress (vendored npz,
               key-indexed: d<key>, KF, CALA..CALD)
Placement of the noise: roles (target / kat / kf / cal), jobs (A / B) and, for slot-dependent noise, the set of Job B
SUBMISSION SLOTS that are noisy (the slot of a PUB = its position in the submitted order).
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
W13 = os.path.dirname(HERE)
R6 = os.path.dirname(W13)
RESEARCH = os.path.dirname(R6)
W11 = os.path.join(R6, "w11_campaign_v4")
W10 = os.path.join(R6, "w10_tools")
W8 = os.path.join(R6, "w8_hdirect")
VENDOR = os.path.join(HERE, "vendor")
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

UPSTREAM_PINS = {
    "w11_campaign_v4/w11sim.py": "0cfbbbbfc5c53286e877ff6464f3d4ad042f4051cfa6938050277ba4957dc65f",
    "w11_campaign_v4/w11lib.py": "5ef77289c6686f3fc391c01cd8d1174872683e01f4c00a652b3376b4ab8ca7a7",
    "w10_tools/w10lib.py": "755d6ed6557e2ad03abae8d2c87101ca03b91e2fe1b526e9fe8ec6a8b5bad6be",
    "w11_campaign_v4/out/cal_laws_x4.npz": "f44a6df8f97c4b6aa27b50946464c58879d0360ba1c4865b7fe382a01fdf77a4",
    "w8_hdirect/out/laws_dmsim.npz": "d8b3d88f28ffa7f90ab5b325de86753eba3b0a95a1bff55965fc299d78dd66ea",
    "w11_campaign_v4/campaign_v4.json": "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a",
}
SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2",
            "K-median-x2.5"]
KEYS = list(range(1, 11))


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def check_upstream():
    bad = {rel: sha256_file(os.path.join(R6, rel)) for rel, s in UPSTREAM_PINS.items()
           if sha256_file(os.path.join(R6, rel)) != s}
    if bad:
        raise RuntimeError(f"upstream file changed: {sorted(bad)}")
    return True


check_upstream()
for _p in (HERE, W11):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import w11lib as WL  # noqa: E402
import w11sim as WS  # noqa: E402
import kfg_v41 as KG  # noqa: E402


# ============================================================================================ io
def _jd(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, tuple)):
        return list(o)
    raise TypeError(type(o).__name__)


def dumpj(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, default=_jd, ensure_ascii=False)


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def seed_of(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:15], 16)


def wilson(k, n, z=1.959963984540054):
    return WL.wilson(k, n, z)


def upper95_zero(n):
    return 1.0 - 0.05 ** (1.0 / n) if n > 0 else 1.0


def norm(P):
    P = np.clip(np.asarray(P, float).ravel(), 0, None)
    return P / P.sum()


# ============================================================================================ truth (referee simulation)
class Truth:
    """Sealed ID -> (role, key) of X1, IN MEMORY ONLY (referee simulation).  Never written."""

    def __init__(self):
        self.t = WL.sealed_truth()

    def key(self, cid):
        return self.t[cid]["key"]

    def role(self, cid):
        return self.t[cid]["role"]


# ============================================================================================ stress laws
U = np.arange(256) >> 4


def map_g(name):
    u = np.arange(16)
    if name in ("copy_id", "N1"):
        return u.copy()
    if name in ("copy_neg", "N2"):
        return (-u) % 16
    if name.startswith("copy_mul"):
        return (int(name[8:]) * u) % 16
    if name.startswith("map:"):
        a, b = (int(t) for t in name[4:].split(","))
        return (a * u + b) % 16
    raise ValueError(name)


def copy_component(P, g):
    """sum_u p_a(u) delta(x = 16 u + g(u))  (stresslib.copy_component, same formula)."""
    P = norm(P)
    pa = P.reshape(16, 16).sum(1)
    out = np.zeros(256)
    out[16 * np.arange(16) + g] += pa
    return out


def map_law(P, name, eps):
    return norm((1 - eps) * norm(P) + eps * copy_component(P, map_g(name)))


# --- verbatim copy of kf_gap/stress/stresslib.py carry_kernel (source sha256 in PROVENANCE.json) -------------------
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
# --- end of verbatim copy ----------------------------------------------------------------------------------------


_KC = {}


def carry_law(P, eps, links="all"):
    k = (round(eps, 12), links)
    if k not in _KC:
        _KC[k] = carry_kernel(eps, tuple(range(1, 8)) if links == "all" else (4,))
    return norm(norm(P) @ _KC[k])


EXACT_FILES = {"carry_ff_all": ("stress_out_exact_laws_n2f_all.npz", "stress_out_exact_laws_n2f_all_fine.npz"),
               "reset_fail_all": ("stress_out_exact_laws_n3_all.npz", "stress_out_exact_laws_n3_all_fine.npz"),
               "reset_fail_cross": ("stress_out_exact_laws_n3_cross.npz", None)}
_NPZ = {}


def _npz(fn):
    if fn not in _NPZ:
        _NPZ[fn] = np.load(os.path.join(VENDOR, fn))
    return _NPZ[fn]


def exact_law(family, name, setting, eps):
    tag = f"{name}|{setting}|{eps:.4f}"
    coarse, fine = EXACT_FILES[family]
    z = _npz(coarse)
    if tag in z.files:
        return norm(z[tag])
    if fine is not None and tag in _npz(fine).files:
        return norm(_npz(fine)[tag])
    raise KeyError(f"{family} {tag} not in the vendored exact laws")


class LawSource:
    """Noisy law of every PUB of a campaign under one noise spec.

    spec = None (honest) or dict(family=..., eps=..., roles=[...] or None (all), jobs=[...] or None (all),
                                 b_slots=[...] or None (slot-independent), name=<map name for map family>)."""

    def __init__(self, setting, spec=None, truth=None):
        self.setting = setting
        self.spec = spec
        self.truth = truth or Truth()
        self.base = WS.Laws("x1")
        self._c = {}

    @property
    def slot_dependent(self):
        return bool(self.spec) and self.spec.get("b_slots") is not None

    def _ident(self, cid, role):
        if role in ("target", "kat"):
            return f"d{self.truth.key(cid)}"
        if role == "kf":
            return "KF"
        return cid                                       # CALA..CALD

    def noisy(self, cid, role, job):
        s = self.spec
        if not s or float(s.get("eps", 0)) == 0:
            return False
        if s.get("roles") is not None and role not in s["roles"]:
            return False
        if s.get("jobs") is not None and job not in s["jobs"]:
            return False
        return True

    def law(self, cid, role, job, noisy=None):
        if noisy is None:
            noisy = self.noisy(cid, role, job)
        k = (cid, bool(noisy))
        if k in self._c:
            return self._c[k]
        P = norm(self.base.get(cid, role, self.setting))
        if noisy:
            s = self.spec
            fam, eps = s["family"], float(s["eps"])
            if fam == "map":
                P = map_law(P, s["name"], eps)
            elif fam == "carry_record":
                P = carry_law(P, eps, s.get("links", "all"))
            elif fam in EXACT_FILES:
                P = exact_law(fam, self._ident(cid, role), self.setting, eps)
            else:
                raise ValueError(fam)
        self._c[k] = P
        return P
