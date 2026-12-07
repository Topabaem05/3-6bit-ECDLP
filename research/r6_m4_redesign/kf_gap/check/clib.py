"""clib.py -- independent skeptical check of kf_gap (PART check).  Simulation only; nothing is submitted anywhere.

Own implementations (written for this check, not copied from producers):
  * MyRuleS        rule S v3 decision from the pinned prereg JSON constants (pair e-values, independence e-value with
                   the D0 profile fit by bisection and the v3 smallest-key tie rule).  Compared with the pinned module
                   only in c0_selftest.py.
  * kfg_log_e      general-alternative KF independence e-value, written from the mitigation RESULTS.md section 4.3 text.
  * record maps    key-free record-level noise (mixture with a push-forward of the law).
  * protocol       campaign v4 rev 1 gate / Job B validity / referee logic read from campaign_v4.json, plus the frame
                   consistency procedure F-C (2 frames) with FRAME_ALARM, from THEOREM_FRAME.md section 0.1.

Laws: key-ordered H-direct laws of W4 (w4_eval/out/s2_noise.npz) for targets and KATs; KF and CALA/CALB laws of W8 by
ROLE (campaign_v4.json lists the KF role); CALC/CALD of W11.  No file-ID -> key mapping is written anywhere; an in-memory
match is used only for the x1.5 laws (function laws_x15), and nothing from it is stored.
"""
from __future__ import annotations

import hashlib
import json
import math
import os

import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
CAMPAIGN = os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")
CAMPAIGN_SHA = "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a"
R = 11
KEYS = list(range(1, 11))
NC = 256
INV = {k: pow(k, -1, R) for k in KEYS}


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_campaign():
    sha = sha256_file(CAMPAIGN)
    if sha != CAMPAIGN_SHA:
        raise RuntimeError("campaign_v4.json sha256 changed: " + sha)
    with open(CAMPAIGN) as fh:
        return json.load(fh)


# ============================================================================ own rule S v3 implementation
def _fejer(M, x):
    x = np.asarray(x, float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


def _reg_kernel(phi, V, m=4):
    """visibility kernel of one 4-bit semiclassical register: rows phi, columns outcome w = 0..15.
    stage s (bit s of w, measured s-th) has frequency 2^(m-1-s) and visibility V[s]."""
    M = 1 << m
    w = np.arange(M)
    K = np.ones((len(phi), M))
    for s in range(m):
        K = K * 0.5 * (1.0 + V[s] * np.cos(2.0 * np.pi * (2 ** (m - 1 - s)) * (phi[:, None] - w[None, :] / M)))
    return K


def vis_law(j, Va, Vb):
    k = np.arange(R)
    A = _reg_kernel(k / R, Va)
    B = _reg_kernel(((k * j) % R) / R, Vb)
    return np.einsum("ku,kv->uv", A, B).ravel() / R


class MyRuleS:
    """Rule S v3 written from prereg_rule_s_v3.json (constants read from the file; sha256 checked against the campaign pin)."""

    def __init__(self, design="H-direct/T5/(4,4)"):
        camp = load_campaign()
        path = os.path.join(R6, "w9_rules3", "prereg_rule_s_v3.json")
        sha = sha256_file(path)
        if sha != camp["pins"]["w9_rules3/prereg_rule_s_v3.json"]:
            raise RuntimeError("prereg sha256 mismatch")
        with open(path) as fh:
            cfg = json.load(fh)["rule"]
        self.cfg = cfg
        dv = cfg["designs"][design]
        self.Va, self.Vb = np.array(dv["Va"], float), np.array(dv["Vb"], float)
        self.alpha1, self.alpha2 = float(cfg["alpha1"]), float(cfg["alpha2"])
        self.t1, self.t2 = math.log(1 / self.alpha1), math.log(1 / self.alpha2)
        st = cfg["statistic"]
        assert st["family"] == "llr_etamix" and st["model"] == "vis" and st["center"] == "uniform"
        self.models = np.array([vis_law(j, self.Va, self.Vb) for j in KEYS])           # (10, 256)
        F = np.log(float(st["eta0"]) * self.models + (1 - float(st["eta0"])) / NC)
        F3 = F.reshape(10, 16, 16)
        F3 = F3 - F3.mean(2, keepdims=True) - F3.mean(1, keepdims=True) + F3.mean((1, 2), keepdims=True)
        self.f = F3.reshape(10, NC)
        tg = cfg["theta_grid"]
        assert tg["kind"] == "geometric"
        self.theta = np.geomspace(tg["lo"], tg["hi"], int(tg["K"]))
        self.logw = np.full(len(self.theta), -math.log(len(self.theta)))
        # pair increments Y_{ji} normalised so that min_x Y = -1
        self.LF = np.zeros((10, 10, len(self.theta), NC))
        self.bpair = np.ones((10, 10))
        for j in range(10):
            for i in range(10):
                if i == j:
                    continue
                y = self.f[j] - self.f[i]
                b = -y.min()
                self.bpair[j, i] = b
                self.LF[j, i] = np.log1p(self.theta[:, None] * np.maximum(y / b, -1.0)[None, :])
        ind = cfg["independence"]
        self.num, self.den = int(ind["split"]["num"]), int(ind["split"]["den"])
        self.tie = float(ind["d0_key_selection"]["tie_rel_tol"])
        self.comps = ind["components"]
        Pid = np.array([[0.0]])
        k = np.arange(R)
        fu = _fejer(16, k[:, None] / R - np.arange(16)[None, :] / 16)
        P1 = fu.T @ fu / R                                                                # ideal law of key 1
        self.ra, self.rb = P1.sum(1), P1.sum(0)
        self.LFflat = self.LF.reshape(100 * len(self.theta), NC)

    def split(self, N):
        q, r = divmod(int(N), self.den)
        n0 = q * self.num + min(r, self.num)
        return n0, int(N) - n0

    # ---- pair e-values
    def pair_min(self, full):
        """full (T,256) -> (T,10) min_i log E_{ji}."""
        S = np.asarray(full, float) @ self.LFflat.T                                       # (T, 100*K)
        S = S.reshape(-1, 10, 10, len(self.theta)) + self.logw
        m = S.max(3, keepdims=True)
        L = (m + np.log(np.exp(S - m).sum(3, keepdims=True)))[..., 0]                   # (T,10,10)
        idx = np.arange(10)
        L[:, idx, idx] = np.inf
        return L.min(2)

    # ---- independence e-value
    def _eta_profile(self, c0, B):
        """c0 (T,256), B (T,256) -> eta (T,10), ll (T,10); bisection on the (decreasing) score."""
        D = self.models[None, :, :] - B[:, None, :]                                       # (T,10,256)
        c = c0[:, None, :]
        Bx = B[:, None, :]

        def score(eta):
            return (c * D / (Bx + eta[:, :, None] * D)).sum(2)

        T = c0.shape[0]
        lo, hi = np.zeros((T, 10)), np.ones((T, 10))
        g0, g1 = score(lo), score(hi)
        for _ in range(64):
            mid = 0.5 * (lo + hi)
            g = score(mid)
            lo = np.where(g > 0, mid, lo)
            hi = np.where(g > 0, hi, mid)
        eta = 0.5 * (lo + hi)
        eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, eta))
        with np.errstate(divide="ignore", invalid="ignore"):
            lg = np.log(Bx + eta[:, :, None] * D)
        ll = np.where(c > 0, c * lg, 0.0).sum(2)
        return eta, ll

    def log_EI(self, d0, d1):
        d0 = np.asarray(d0, float)
        d1 = np.asarray(d1, float)
        T = d0.shape[0]
        n0 = d0.sum(1)
        nums = []
        for comp in self.comps:
            if comp["background"] == "uniform":
                B = np.full((T, NC), 1.0 / NC)
            else:
                s = float(comp["smooth_pseudocounts"])
                C = d0.reshape(T, 16, 16)
                pa = (C.sum(2) + s * self.ra) / (n0 + s)[:, None]
                pb = (C.sum(1) + s * self.rb) / (n0 + s)[:, None]
                B = (pa[:, :, None] * pb[:, None, :]).reshape(T, NC)
            eta, ll = self._eta_profile(d0, B)
            Lmax = ll.max(1, keepdims=True)
            tied = ll >= Lmax - self.tie * np.maximum(1.0, np.abs(Lmax))
            jsel = np.argmax(tied, 1)                                                     # smallest tied key
            es = eta[np.arange(T), jsel]
            eps = float(comp["eps"])
            Q = (1 - eps) * (B + es[:, None] * (self.models[jsel] - B)) + eps / NC
            nums.append((d1 * np.log(Q)).sum(1))
        nums = np.stack(nums, 1) + math.log(1.0 / len(self.comps))
        m = nums.max(1, keepdims=True)
        num = (m + np.log(np.exp(nums - m).sum(1, keepdims=True)))[:, 0]
        return num - prod_mle_loglik(d1)

    def decide(self, d0, d1):
        """-> dict of arrays: cert (T,) certified key or 0, LI (T,), dhat (T,)."""
        d0 = np.asarray(d0, float)
        d1 = np.asarray(d1, float)
        full = d0 + d1
        Lm = self.pair_min(full)
        passes = Lm >= self.t1
        dhat = np.argmax(Lm, 1) + 1
        LI = self.log_EI(d0, d1)
        ok = (passes.sum(1) == 1) & passes[np.arange(len(dhat)), dhat - 1] & (LI >= self.t2)
        return dict(cert=np.where(ok, dhat, 0), LI=LI, dhat=dhat, Lm=Lm)


def _xlogx(c, n):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(c > 0, c * (np.log(np.where(c > 0, c, 1.0)) - np.log(n[:, None])), 0.0).sum(1)


def prod_mle_loglik(d1):
    """sum over D1 of log(p_a_hat(u) p_b_hat(v)) with the D1 marginal MLEs."""
    d1 = np.asarray(d1, float)
    T = d1.shape[0]
    n1 = d1.sum(1)
    C = d1.reshape(T, 16, 16)
    return _xlogx(C.sum(2), n1) + _xlogx(C.sum(1), n1)


# ============================================================================ KF-G (from mitigation RESULTS.md 4.3 text)
KFG_L = (0.1, 0.3, 0.5, 0.8)


def kfg_log_e(d0, d1, lams=KFG_L):
    d0 = np.asarray(d0, float)
    d1 = np.asarray(d1, float)
    T = d0.shape[0]
    n0 = d0.sum(1)
    emp = (d0 + 0.5) / (n0 + 128.0)[:, None]
    C = d0.reshape(T, 16, 16)
    pa = (C.sum(2) + 0.5) / (n0 + 8.0)[:, None]
    pb = (C.sum(1) + 0.5) / (n0 + 8.0)[:, None]
    prod = (pa[:, :, None] * pb[:, None, :]).reshape(T, NC)
    parts = np.stack([(d1 * np.log(l * emp + (1 - l) * prod)).sum(1) for l in lams], 1) - math.log(len(lams))
    m = parts.max(1, keepdims=True)
    num = (m + np.log(np.exp(parts - m).sum(1, keepdims=True)))[:, 0]
    return num - prod_mle_loglik(d1)


# ============================================================================ laws
def _w4():
    return np.load(os.path.join(R6, "w4_eval", "out", "s2_noise.npz"))


def _w8():
    return np.load(os.path.join(R6, "w8_hdirect", "out", "laws_dmsim.npz"))


def role_id(camp, role):
    ids = sorted({p["id"] for j in camp["jobs"] for p in j["pubs"] if p["role"] == role})
    return ids


def laws(setting):
    """key-ordered target laws (10,256) + dict of role laws (KF, CALA..CALD) for a W4/W8 setting name."""
    camp = load_campaign()
    z4 = _w4()
    P = np.array([z4[f"H-direct|T5|4,4|{d}|{setting}"].ravel() for d in KEYS])
    z8 = _w8()
    kf_id = role_id(camp, "kf")
    assert len(kf_id) == 1
    roles = {"KF": z8[f"{kf_id[0]}|{setting}"].ravel(), "CALA": z8[f"CALA|{setting}"].ravel(),
             "CALB": z8[f"CALB|{setting}"].ravel()}
    zc = np.load(os.path.join(R6, "w11_campaign_v4", "out", "cal_laws_x4.npz"))
    roles["CALC"], roles["CALD"] = zc[f"CALC|{setting}"].ravel(), zc[f"CALD|{setting}"].ravel()
    for k in roles:
        roles[k] = roles[k] / roles[k].sum()
    return P / P.sum(1, keepdims=True), roles


def laws_w8_targets(setting):
    """laws of all W8 target and KAT circuits for a setting, as an UNORDERED list (no IDs kept)."""
    camp = load_campaign()
    z8 = _w8()
    ids = role_id(camp, "target") + role_id(camp, "kat")
    return [z8[f"{i}|{setting}"].ravel() for i in ids]


def laws_keyed_from_w8(setting, ref_setting="K-median"):
    """key-ordered laws for a W8-only setting (e.g. K-median-x1.5): each W8 circuit is matched IN MEMORY to the key whose
    W4 ref_setting law equals its own W8 ref_setting law.  Nothing about the match is returned or stored except the
    key-ordered law array."""
    camp = load_campaign()
    z4, z8 = _w4(), _w8()
    ref = np.array([z4[f"H-direct|T5|4,4|{d}|{ref_setting}"].ravel() for d in KEYS])
    out = [None] * 10
    for i in role_id(camp, "target"):
        q = z8[f"{i}|{ref_setting}"].ravel()
        tv = 0.5 * np.abs(ref - q[None, :]).sum(1)
        k = int(np.argmin(tv))
        if tv[k] > 1e-9 or out[k] is not None:
            raise RuntimeError("in-memory law match failed")
        out[k] = z8[f"{i}|{setting}"].ravel()
    P = np.array(out)
    return P / P.sum(1, keepdims=True)


# ============================================================================ key-free record-level noise
def cellmap_v_from_u(fn):
    """record map (u, v) -> (u, fn(u))."""
    return np.array([16 * u + (fn(u) % 16) for u in range(16) for v in range(16)], dtype=np.int64)


def cellmap_general(fn):
    """record map (u, v) -> fn(u, v) = (u', v')."""
    out = []
    for u in range(16):
        for v in range(16):
            a, b = fn(u, v)
            out.append(16 * (a % 16) + (b % 16))
    return np.array(out, dtype=np.int64)


def push(P, cmap):
    """push-forward of a law (..., 256) through a cell map."""
    P = np.asarray(P, float)
    out = np.zeros_like(P)
    np.add.at(out.T if P.ndim > 1 else out, cmap, P.T if P.ndim > 1 else P)
    return out


def mix(P, cmap, eps):
    return (1.0 - eps) * np.asarray(P, float) + eps * push(P, cmap)


NAMED_MAPS = {
    "copy_mul10": cellmap_v_from_u(lambda u: 10 * u),            # stress worst: v <- 10u mod 16
    "map2_8": cellmap_v_from_u(lambda u: 2 * u + 8),             # mitigation worst: v <- 2u + 8 mod 16
    "N1_copy": cellmap_v_from_u(lambda u: u),                    # v <- u
    "N2_mirror": cellmap_v_from_u(lambda u: -u),                 # v <- -u mod 16
    # maps OUTSIDE the producers' v <- g(u) families (used for the refutation attempt)
    "vneg": cellmap_general(lambda u, v: (u, -v)),               # v <- -v mod 16 (b-register phase conjugation)
    "uneg": cellmap_general(lambda u, v: (-u, v)),               # u <- -u mod 16
    "swap": cellmap_general(lambda u, v: (v, u)),                # register swap
    "v3": cellmap_general(lambda u, v: (u, 3 * v)),              # v <- 3v mod 16
}


def mulkey(d, c):
    return (d * c) % R


# ============================================================================ sampling
def sample_counts(P, N, T, rng, num=2, den=8):
    q, r = divmod(int(N), den)
    n0 = q * num + min(r, num)
    P = np.clip(np.asarray(P, float), 0, None)
    P = P / P.sum()
    d0 = rng.multinomial(n0, P, size=T).astype(float)
    d1 = rng.multinomial(N - n0, P, size=T).astype(float)
    return d0, d1


def pattern_cell(bits):
    b = [int(c) for c in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def seed_of(tag):
    return int.from_bytes(hashlib.sha256(("check|" + tag).encode()).digest()[:8], "little")
