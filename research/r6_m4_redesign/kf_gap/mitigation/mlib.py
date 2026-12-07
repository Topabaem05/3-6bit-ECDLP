"""mlib.py -- kf_gap / mitigation: shared library (simulation only, nothing is submitted anywhere).

Inputs (read-only, never modified):
  * rule S v3: vendored byte-identical copies in ./vendor (sha256 checked at import against the campaign_v4 pins);
  * key-indexed exact H-direct laws: w4_eval/out/s2_noise.npz ("H-direct|T5|4,4|<key>|<setting>"), which equal the
    delivered W8 laws exactly at K-median and K-layered (checked in m0_selftest.py, aggregate only);
  * the key-free control law KF: w8_hdirect/out/laws_dmsim.npz under the KF PUB ID read from campaign_v4.json (role
    "kf"; the KF circuit has no key, so no ID -> key information is involved);
  * x1.5 / x2 target laws: W8 laws by target ID, re-indexed BY KEY IN MEMORY ONLY (key = the W4 K-median law that the
    ID's K-median law equals exactly).  No file-ID -> key mapping is ever printed or written.

Stress families (record level, key-free, common mode):
  N1 copy   : with probability eps the b record copies the a record, v <- u            (favours label 1)
  N2 mirror : with probability eps v <- (-u) mod 16                                      (favours label 10 = -1)
  map:<a>,<b>: with probability eps v <- (a*u + b) mod 16  (scan family, a odd)
  N1bit     : every bit cb[i] <- ca[i] independently with probability eps (bit-level crosstalk variant)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", ".."))
VENDOR = os.path.join(HERE, "vendor")
OUT = os.path.join(HERE, "out")
RULE_SHA = "b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9"
PREREG_SHA = "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d"
W4_LAWS = os.path.join(R6, "w4_eval", "out", "s2_noise.npz")
W8_LAWS = os.path.join(R6, "w8_hdirect", "out", "laws_dmsim.npz")
CAMPAIGN = os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")
W4_SETTINGS = ("K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5")
W8_ONLY = ("K-median-x1.5", "K-median-x2", "K-median-x2.5")
KEYS = list(range(1, 11))
INV = {k: pow(k, -1, 11) for k in KEYS}


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def load_rule():
    p = os.path.join(VENDOR, "rule_s_v3.py")
    if sha256_file(p) != RULE_SHA:
        raise RuntimeError("vendored rule_s_v3.py differs from the campaign_v4 pin")
    spec = importlib.util.spec_from_file_location("rule_s_v3_vendored", p)
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    rs = S.RuleS(os.path.join(VENDOR, "prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)", expected_sha256=PREREG_SHA)
    return S, rs


def dumpj(obj, path):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False, default=_np_default)


def _np_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def norm(P):
    P = np.clip(np.asarray(P, float).ravel(), 0, None)
    return P / P.sum()


# ============================================================================ laws
_cache = {}


def target_law(d, setting="K-median"):
    """exact H-direct law of the circuit compiled for point [d]G (key d), (256,), cell x = 16u + v."""
    k = ("t", d, setting)
    if k in _cache:
        return _cache[k]
    if setting in W4_SETTINGS:
        z = np.load(W4_LAWS)
        P = norm(z[f"H-direct|T5|4,4|{d}|{setting}"])
    else:
        P = _w8_by_key(setting)[d]
    _cache[k] = P
    return P


def _w8_by_key(setting):
    """W8 target laws re-indexed by key IN MEMORY (never returned with IDs, never written)."""
    k = ("w8", setting)
    if k in _cache:
        return _cache[k]
    camp = json.load(open(CAMPAIGN))
    ids = [p["id"] for j in camp["jobs"] for p in j["pubs"] if p["role"] == "target"]
    ids = sorted(set(ids))
    z8 = np.load(W8_LAWS)
    z4 = np.load(W4_LAWS)
    ref = {d: norm(z4[f"H-direct|T5|4,4|{d}|K-median"]) for d in KEYS}
    out = {}
    for cid in ids:
        pm = norm(z8[f"{cid}|K-median"])
        tv = {d: 0.5 * np.abs(pm - ref[d]).sum() for d in KEYS}
        d = min(tv, key=tv.get)
        if tv[d] > 1e-12:
            raise RuntimeError("W8 target law does not match a W4 key law exactly")
        out[d] = norm(z8[f"{cid}|{setting}"])
    if sorted(out) != KEYS:
        raise RuntimeError("W8 targets do not cover keys 1..10")
    _cache[k] = out
    return out


def kf_id():
    camp = json.load(open(CAMPAIGN))
    ids = {p["id"] for j in camp["jobs"] for p in j["pubs"] if p["role"] == "kf"}
    if len(ids) != 1:
        raise RuntimeError("expected exactly one KF PUB ID")
    return ids.pop()


def kf_law(setting="K-median"):
    k = ("kf", setting)
    if k not in _cache:
        z8 = np.load(W8_LAWS)
        _cache[k] = norm(z8[f"{kf_id()}|{setting}"])
    return _cache[k]


# ============================================================================ stress families
U = np.repeat(np.arange(16), 16)          # u of cell x = 16u + v
V = np.tile(np.arange(16), 16)


def map_kernel(pi):
    """deterministic record map v <- pi(u): returns K (256, 256) with K[x, y] = P(y | x)."""
    K = np.zeros((256, 256))
    for x in range(256):
        u = x // 16
        K[x, 16 * u + int(pi[u])] = 1.0
    return K


def bitcopy_kernel(eps):
    """every cb[i] <- ca[i] independently with prob eps (bit level)."""
    K = np.zeros((256, 256))
    for x in range(256):
        u, v = divmod(x, 16)
        for mask in range(16):           # mask bit i = 1: copy bit i
            p = 1.0
            for i in range(4):
                p *= eps if (mask >> i) & 1 else (1 - eps)
            v2 = (v & ~mask) | (u & mask)
            K[x, 16 * u + v2] += p
    return K


FAMILY_MAPS = {"N1": np.arange(16), "N2": (-np.arange(16)) % 16}


def family_pi(fam):
    if fam in FAMILY_MAPS:
        return FAMILY_MAPS[fam]
    if fam.startswith("map:"):
        a, b = (int(t) for t in fam[4:].split(","))
        return (a * np.arange(16) + b) % 16
    raise ValueError(fam)


def stress(Q, fam, eps, swap_direction=False):
    """law of the records after the key-free common-mode mechanism.  swap_direction: the a record follows the b record
    (u <- pi^-1(v) form is not used; for N1/N2 we use u <- pi(v), the same relation measured in the other order)."""
    Q = norm(Q)
    if eps == 0 or fam == "none":
        return Q
    if fam == "N1bit":
        K = bitcopy_kernel(eps)
        if swap_direction:
            raise ValueError("not used")
        return norm(Q @ K)
    pi = family_pi(fam)
    if not swap_direction:
        K = map_kernel(pi)
    else:
        K = np.zeros((256, 256))
        for x in range(256):
            v = x % 16
            K[x, 16 * int(pi[v]) + v] = 1.0
    return norm((1 - eps) * Q + eps * (Q @ K))


def swap_records(Q):
    """law of s(x) = (v, u) when x ~ Q."""
    return norm(np.asarray(Q).reshape(16, 16).T)


# ============================================================================ population quantities
def Ef(rs, Q):
    return rs.f @ norm(Q)


def fmax_labels(rs, Q, tol=1e-12):
    e = Ef(rs, Q)
    m = e.max()
    return [k + 1 for k in range(10) if e[k] >= m - tol * max(1.0, abs(m))]


def mutual_info(Q):
    M = norm(Q).reshape(16, 16)
    pa, pb = M.sum(1), M.sum(0)
    P = np.outer(pa, pb)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(M > 0, M * np.log(M / np.where(P > 0, P, 1)), 0.0)
    return float(t.sum())


# ============================================================================ simulation
def sample(Q, N, T, rng, S):
    return S.sample_split(norm(Q), int(N), int(T), rng, 2, 8)


def decide(rs, S, Q, N, T, rng):
    full, d0, d1 = sample(Q, N, T, rng, S)
    r = rs.decide_batch(full, d0, d1, return_pairs=False)
    return r, (full, d0, d1)


def kat_verdict(cert_key, k):
    """per trial: 0 PASS, 1 SWAP_ALARM, 2 PIPELINE_ERROR, 3 NOT_CERTIFIED."""
    ck = np.asarray(cert_key)
    out = np.full(ck.shape, 3)
    out[ck == k] = 0
    out[(ck != 0) & (ck == INV[k]) & (ck != k)] = 1
    out[(ck != 0) & (ck != k) & (ck != INV[k])] = 2
    return out


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def upper95_zero(n):
    """one-sided 95 % upper bound for 0 events in n trials (rule of three, exact: 1 - 0.05^(1/n))."""
    return 1.0 - 0.05 ** (1.0 / n) if n > 0 else 1.0


# ============================================================================ budget (R5 model, SPEC section 6)
BUD = dict(base=dict(ov=2.0, rep=250e-6, dur_q=42.7e-6, dur_cal=10.0e-6),
           pess=dict(ov=5.0, rep=500e-6, dur_q=86.2e-6, dur_cal=29.2e-6))


def job_cost(pubs, variant, mode="per_pub"):
    """pubs: list of (kind, shots), kind in {'q', 'cal'}."""
    b = BUD[variant]
    n = len(pubs) if mode == "per_pub" else 1
    return n * b["ov"] + sum(s * (b["rep"] + (b["dur_q"] if k == "q" else b["dur_cal"])) for k, s in pubs)


def caps_rule(jobs, limit=480.0, safety=10.0, ov_pess=5.0):
    """the campaign_v4 caps rule: caps sum to limit - safety with the same per-shot break-even c* for every job under
    the pessimistic per-PUB overhead: cap_j = floor(5 n_pubs_j + shots_j c*)."""
    tot_pubs = sum(len(p) for p in jobs.values())
    tot_shots = sum(s for p in jobs.values() for _, s in p)
    c_star = (limit - safety - ov_pess * tot_pubs) / tot_shots
    caps = {j: int(math.floor(ov_pess * len(p) + sum(s for _, s in p) * c_star)) for j, p in jobs.items()}
    return c_star, caps


def campaign_jobs(n_kat=2, N_kat=8192, N_kf=8192, n_frames=1, N_frame=8192, kf_replica=True, N_kf_b=8192,
                  extra_kf_a=0, n_kat_b=None):
    """job PUB lists of a v4-like campaign with the mitigation options."""
    n_kat_b = n_kat if n_kat_b is None else n_kat_b
    A = [("q", N_kat)] * n_kat + [("q", N_kf)] + [("q", N_kf)] * extra_kf_a + [("cal", 8192)] * 2 + [("cal", 2048)] * 2
    B = [("q", N_frame)] * (10 * n_frames) + [("q", 8192)] * n_kat_b + ([("q", N_kf_b)] if kf_replica else []) + \
        [("cal", 2048)] * 4
    return {"A": A, "B": B}


def budget_report(jobs, limit=480.0):
    c_star, caps = caps_rule(jobs, limit)
    rows = {}
    for j, p in jobs.items():
        rows[j] = dict(n_pubs=len(p), shots=sum(s for _, s in p), cap_s=caps[j],
                       cost_s={f"{v}_{m}": round(job_cost(p, v, m), 2) for v in BUD for m in ("per_job", "per_pub")})
        rows[j]["cap_covers_pess_per_pub"] = rows[j]["cost_s"]["pess_per_pub"] <= caps[j]
    tot = {k: round(sum(r["cost_s"][k] for r in rows.values()), 2) for k in rows["A"]["cost_s"]}
    return dict(c_star_ms=1e3 * c_star, caps=caps, sum_caps_s=sum(caps.values()), jobs=rows, path_AB_cost_s=tot,
                hard_ok=sum(caps.values()) <= limit and all(r["cap_covers_pess_per_pub"] for r in rows.values()))
