"""x2lib.py -- shared helpers of R6 / X2 (w9_rules3) test scripts (NOT part of the decision path).

Laws are keyed by the TRUE KEY of the simulated circuit (W4/W5/W6a store them that way).  No file IDs exist or are used
anywhere in this directory; per-key outputs are written in key order 1..10 only.
"""
import hashlib
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.dirname(HERE)
W6 = os.path.join(R6, "w6_rigorous")
W4NPZ = os.path.join(R6, "w4_eval", "out", "s2_noise.npz")
W5NPZ = os.path.join(R6, "w5_campaign", "out", "s2_dists.npz")
W6LNPZ = os.path.join(W6, "out", "s4_ldirect_laws.npz")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

SPEC6 = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5"]
DEGR_W5 = ["K-median-x1.5", "K-median-x2", "K-median-x2.5", "K-median-x3"]
L_SETTINGS = SPEC6 + ["K-median-x1.5", "K-median-x2", "K-median-x2.5", "K-median-x3", "K-median-x4"]
HD = "H-direct/T5/(4,4)"
LD = "L-direct/T5/(4,4)"


def seed(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:12], 16)


def norm(Q):
    Q = np.asarray(Q, float).ravel()
    return Q / Q.sum()


_CACHE = {}


def _npz(path):
    if path not in _CACHE:
        _CACHE[path] = np.load(path)
    return _CACHE[path]


def h_law(setting, d):
    """H-direct / T5 / (4,4) law of the key-d circuit: W4 for the 6 SPEC settings, W5 primary_m44 for x1.5..x3."""
    if setting in SPEC6:
        return norm(_npz(W4NPZ)[f"H-direct|T5|4,4|{d}|{setting}"])
    return norm(_npz(W5NPZ)[f"primary_m44|{d}|{setting}"])


def l_law(setting, d):
    """L-direct / T5 / (4,4) law (W6a out/s4_ldirect_laws.npz = W4 laws + W6a dmsim degradations)."""
    return norm(_npz(W6LNPZ)[f"L-direct|T5|4,4|{d}|{setting}"])


def import_v2():
    if W6 not in sys.path:
        sys.path.insert(0, W6)
    import rule_s as S2  # noqa: E402  (frozen v2; read-only import)
    return S2


def import_v3():
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import rule_s_v3 as S3  # noqa: E402
    return S3


def mirror_v(c):
    """(u, v) -> (u, -v mod 16) on a (..., 256) count/law array."""
    a = np.asarray(c).reshape(-1, 16, 16)
    v = (-np.arange(16)) % 16
    return a[:, :, v].reshape(np.asarray(c).shape)


def transpose_uv(c):
    a = np.asarray(c).reshape(-1, 16, 16)
    return np.swapaxes(a, 1, 2).reshape(np.asarray(c).shape)


def product_of_marginals(Q):
    Qm = norm(Q).reshape(16, 16)
    return np.outer(Qm.sum(1), Qm.sum(0)).ravel()
