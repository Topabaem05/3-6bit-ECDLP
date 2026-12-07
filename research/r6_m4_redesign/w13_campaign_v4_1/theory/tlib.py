"""tlib.py -- shared helpers for w13_campaign_v4_1/theory (simulation and exact arithmetic only; nothing is submitted).

Rules followed here:
  * Read-only access to other tracks.  Files that this part relies on are byte-copied to ./sources/ with sha256
    (t0_provenance.py).  Operator-side law files (laws keyed by file ID) are read in place and never copied; only
    the key-free KF law is extracted, in memory, by its registered role "kf".
  * No file-ID -> key mapping is written anywhere.  IDs are never printed (mask()).
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))          # research/r6_m4_redesign
OUT = os.path.join(HERE, "out")
SRC = os.path.join(HERE, "sources")

CAMPAIGN = os.path.join(ROOT, "w11_campaign_v4", "campaign_v4.json")
CAMPAIGN_SHA = "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a"
LAWS = os.path.join(ROOT, "w8_hdirect", "out", "laws_dmsim.npz")
KF0_LAWS = os.path.join(ROOT, "w8_hdirect", "out", "kf0_laws_dmsim.npz")
SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
            "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
ID_RE = re.compile(r"W8[0-9A-Z]{4}")

N_T = 8192
SPLIT = (2, 8)                      # t mod 8 < 2 -> D0
N0 = N_T * SPLIT[0] // SPLIT[1]     # 2048
N1 = N_T - N0                       # 6144
LAMBDAS = (0.1, 0.3, 0.5, 0.8)
ALPHA_KF = 1e-3
ALPHA = 1e-7


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def mask(s):
    return ID_RE.sub("<ID>", str(s))


def dump(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    txt = json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=False, default=float)
    if ID_RE.search(txt):
        raise RuntimeError("refusing to write a file-ID-like string to " + path)
    with open(path, "w", encoding="utf-8") as f:
        f.write(txt + "\n")


def campaign():
    if sha256_file(CAMPAIGN) != CAMPAIGN_SHA:
        raise RuntimeError("campaign_v4.json sha256 mismatch")
    with open(CAMPAIGN, encoding="utf-8") as f:
        return json.load(f)


def registered_ids():
    """All PUB IDs of the frozen registration (in memory only; used for the leak scan)."""
    c = campaign()
    return sorted({p["id"] for j in c["jobs"] for p in j["pubs"] if ID_RE.fullmatch(str(p["id"]))})


def kf_laws():
    """Noisy dmsim laws of the delivered KF (role 'kf'), as dict setting -> (16,16) array, axis 0 = u, axis 1 = v."""
    c = campaign()
    kf = [p["id"] for p in c["jobs"][0]["pubs"] if p["role"] == "kf"]
    assert len(kf) == 1
    z = np.load(LAWS, allow_pickle=False)
    out = {}
    for s in SETTINGS:
        P = np.array(z[kf[0] + "|" + s], float)
        out[s] = P / P.sum()
    return out


def kf0_laws():
    z = np.load(KF0_LAWS, allow_pickle=False)
    return {s: np.array(z["KF0|" + s], float) / np.array(z["KF0|" + s]).sum() for s in SETTINGS}


# ---------------------------------------------------------------- Fejer kernel / visibility model (THEOREM.md 0.1)
def fejer(x, m=4):
    """F_M(x) = prod_{j<m} cos^2(pi 2^j x), M = 2^m (product formula)."""
    x = np.asarray(x, float)
    return np.prod([np.cos(np.pi * 2 ** j * x) ** 2 for j in range(m)], axis=0)


def fejer_closed(x, M=16):
    """|(1/M) sum_k e^{2 pi i k x}|^2 = sin^2(pi M x) / (M^2 sin^2(pi x)) (limit 1 at integers)."""
    x = np.asarray(x, float)
    s = np.sin(np.pi * x)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.sin(np.pi * M * x) ** 2 / (M ** 2 * s ** 2)
    return np.where(np.abs(s) < 1e-15, 1.0, r)


def a_vis(u, phi, V, m=4):
    """A_V(u | phi) = prod_s 1/2 (1 + V_s cos(2 pi 2^{m-1-s} (phi - u/M)))."""
    M = 2 ** m
    u = np.asarray(u, float)
    return np.prod([0.5 * (1 + V[s] * np.cos(2 * np.pi * 2 ** (m - 1 - s) * (phi - u / M))) for s in range(m)], axis=0)


def kf_ideal_law():
    """Corrected Proposition 2: L_KF(u, v) = 1[u = 0] * F_16(1/32 - v/16)."""
    v = np.arange(16)
    L = np.zeros((16, 16))
    L[0, :] = fejer(1 / 32 - v / 16)
    return L


# ---------------------------------------------------------------- KF-G (written from the formula in THEOREM_v4_1 2.4)
def xlogx_counts(c, n):
    c = np.asarray(c, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(c > 0, c * (np.log(np.where(c > 0, c, 1.0)) - np.log(n)[..., None]), 0.0).sum(-1)


def kfg_qhat(c0, A=16, B=16, lams=LAMBDAS):
    """Qhat_l for every D0 table: c0 shape (T, A*B) -> (T, L, A*B).  Generic grid: Emp = (c0+1/2)/(n0 + AB/2),
    pa = (row + 1/2)/(n0 + A/2), pb = (col + 1/2)/(n0 + B/2), Qhat_l = l Emp + (1-l) pa x pb."""
    c0 = np.atleast_2d(np.asarray(c0, float))
    T = c0.shape[0]
    n0 = c0.sum(1)
    C0 = c0.reshape(T, A, B)
    pa = (C0.sum(2) + 0.5) / (n0[:, None] + A / 2)
    pb = (C0.sum(1) + 0.5) / (n0[:, None] + B / 2)
    prod = (pa[:, :, None] * pb[:, None, :]).reshape(T, A * B)
    emp = (c0 + 0.5) / (n0[:, None] + A * B / 2)
    return np.stack([l * emp + (1 - l) * prod for l in lams], 1)


def kfg_den(c1, A=16, B=16):
    """log prod_{D1} phat_a(u) phat_b(v) (D1 marginal MLEs)."""
    c1 = np.atleast_2d(np.asarray(c1, float))
    T = c1.shape[0]
    n1 = c1.sum(1)
    C1 = c1.reshape(T, A, B)
    return xlogx_counts(C1.sum(2), n1) + xlogx_counts(C1.sum(1), n1)


def logmeanexp(a, axis):
    m = np.max(a, axis=axis, keepdims=True)
    return (m + np.log(np.mean(np.exp(a - m), axis=axis, keepdims=True))).squeeze(axis)


def kfg_log_e(c0, c1, A=16, B=16, lams=LAMBDAS):
    Q = kfg_qhat(c0, A, B, lams)
    c1 = np.atleast_2d(np.asarray(c1, float))
    nums = np.einsum("tx,tlx->tl", c1, np.log(Q))
    return logmeanexp(nums, 1) - kfg_den(c1, A, B)


def producer_kfg():
    """The producer's kfg() (kf_gap/mitigation/m2_mc.py), loaded from the byte copy in ./sources by AST extraction
    (the module itself is not imported, so its library mlib.py is not executed)."""
    p = os.path.join(SRC, "kf_gap__mitigation__m2_mc.py")
    tree = ast.parse(open(p, encoding="utf-8").read())
    fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("_xlx", "kfg")]
    mod = ast.Module(body=fns, type_ignores=[])
    ns = {"np": np}
    exec(compile(mod, p, "exec"), ns)
    return ns["kfg"]


# ---------------------------------------------------------------- small utilities
def mutual_info(P):
    pa, pb = P.sum(1), P.sum(0)
    pi = np.outer(pa, pb)
    m = P > 0
    return float((P[m] * np.log(P[m] / pi[m])).sum())


def tvd(P, Q):
    return 0.5 * float(np.abs(np.asarray(P) - np.asarray(Q)).sum())


def compositions(n, k):
    """All k-part compositions of n (rows), as an int array."""
    if k == 1:
        return np.array([[n]], dtype=np.int64)
    out = []
    for first in range(n + 1):
        rest = compositions(n - first, k - 1)
        out.append(np.hstack([np.full((rest.shape[0], 1), first, dtype=np.int64), rest]))
    return np.vstack(out)


def log_multinomial_pmf(C, p):
    C = np.asarray(C, float)
    n = C.sum(1)
    from scipy.special import gammaln
    with np.errstate(divide="ignore"):
        lp = np.where(C > 0, C * np.log(np.where(p > 0, p, 1.0))[None, :], 0.0).sum(1)
    bad = ((C > 0) & (p[None, :] <= 0)).any(1)
    r = gammaln(n + 1) - gammaln(C + 1).sum(1) + lp
    return np.where(bad, -np.inf, r)


def seed_of(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:15], 16)


def log10(x):
    return math.log10(x) if x > 0 else float("-inf")
