"""w11lib.py -- R6 / X4 (w11_campaign_v4): shared helpers for assembling and simulating campaign v4.

Simulation only.  Nothing here submits anything to IBM, needs credentials or opens a network connection.
Other tracks are used read-only (file reads, importlib loads by path); no file of another track is written.

Roles inside this track's code
  * operator/referee SIMULATION code (this module, s2..s8): may read X1's dmsim laws (ID-indexed) and the X1 sealed
    manifest IN MEMORY (to play the referee).  It never writes an ID -> key pairing outside referee_sealed/.
  * analyst code: X3's analyst.py (pinned), loaded by path; never sees a key.
Every public output (out/*.json, logs, RESULTS.md, results.json) is either aggregated or keyed by KEY ORDER only.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.dirname(HERE)
ROOT = os.path.dirname(R6)
W7 = os.path.join(R6, "w7_campaign")
W8 = os.path.join(R6, "w8_hdirect")
W9 = os.path.join(R6, "w9_rules3")
W10 = os.path.join(R6, "w10_tools")
R1 = os.path.join(ROOT, "r1_qasm_audit")
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
            "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
E_RO = {"K-median": 0.015, "K-layered": 0.015, "K-good": 0.010, "K-slow": 0.015, "K-mcm3": 0.03, "K-mcm5": 0.05,
        "K-median-x1.5": 0.0225, "K-median-x2": 0.03, "K-median-x2.5": 0.0375}

# pinned upstream files (sha256 recorded by the producing tracks)
PIN = {
    "rule_s_v3.py": ("w9_rules3/rule_s_v3.py", "b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9"),
    "prereg_rule_s_v3.json": ("w9_rules3/prereg_rule_s_v3.json",
                              "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d"),
    "analyst.py": ("w10_tools/analyst/analyst.py", "08e870bb4ed45db521185d19e4e69b1c9ffecfaf544ad7d4c1ef2f69bb74f191"),
}

# calibration + bit-order canary patterns (ca[0..3], cb[0..3]).  CALA/CALB: W7 circuits.  CALC/CALD: added by X4 (s0).
CAL_PATTERNS_W7 = {"CALA": "01001101", "CALB": "10110010"}
CAL_PATTERNS_X4 = {"CALC": "00011011", "CALD": "00100111"}


# ============================================================================================ io / hashing
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def _jdefault(o):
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


def dumpj(obj, path, indent=1):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=indent, default=_jdefault, ensure_ascii=False)


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def seed_of(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:15], 16)


def load_mod(path, name, expected_sha256=None):
    """Load a module from a file path; if expected_sha256 is given, refuse a file with another hash."""
    if expected_sha256 is not None:
        sha = sha256_file(path)
        if sha != expected_sha256:
            raise RuntimeError(f"{path}: sha256 {sha} != pinned {expected_sha256}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


# ============================================================================================ rule S v3
_RULES = {}


def rule(design="H-direct/T5/(4,4)"):
    """Pinned rule S v3 (X2 originals, sha256 checked before import)."""
    if design not in _RULES:
        p, s = PIN["rule_s_v3.py"]
        S = load_mod(os.path.join(R6, p), "rule_s_v3_x4", s)
        pp, ps = PIN["prereg_rule_s_v3.json"]
        _RULES[design] = (S, S.RuleS(os.path.join(R6, pp), design=design, expected_sha256=ps))
    return _RULES[design]


# ============================================================================================ laws / truth
_LAWS = {}


def x1_laws():
    if "x1" not in _LAWS:
        _LAWS["x1"] = np.load(os.path.join(W8, "out", "laws_dmsim.npz"))
    return _LAWS["x1"]


def law_of(cid, setting, src="x1"):
    z = x1_laws() if src == "x1" else np.load(src)
    P = np.asarray(z[f"{cid}|{setting}"], float).ravel()
    P = np.clip(P, 0, None)
    return P / P.sum()


def cal_law(name, setting):
    """CALA/CALB: X1 dmsim laws; CALC/CALD: this track's dmsim laws (out/cal_laws_x4.npz)."""
    if name in CAL_PATTERNS_W7:
        return law_of(name, setting)
    if "x4cal" not in _LAWS:
        _LAWS["x4cal"] = np.load(os.path.join(OUT, "cal_laws_x4.npz"))
    P = np.asarray(_LAWS["x4cal"][f"{name}|{setting}"], float).ravel()
    return np.clip(P, 0, None) / np.clip(P, 0, None).sum()


def sealed_truth():
    """REFEREE SIMULATION ONLY: {id: {"role", "key"}} from the X1 sealed manifest, kept in memory.
    Never write the result (or anything derived per ID) outside referee_sealed/."""
    s = loadj(os.path.join(W8, "referee_sealed", "sealed_manifest.json"))
    return {cid: dict(role=v["role"], key=(int(v["key"]) if v.get("key") else None)) for cid, v in s["circuits"].items()}


def ldirect_truth():
    s = loadj(os.path.join(W8, "referee_sealed", "ldirect_sealed_manifest.json"))
    return {cid: dict(role=v["role"], key=int(v["key"])) for cid, v in s["circuits"].items()}


def key_laws(setting, truth=None):
    """KEY-indexed laws (no IDs): targets {d: law}, kats {k: law}, kf law, from the ID-indexed X1 file + truth."""
    truth = truth or sealed_truth()
    tg, kt, kf = {}, {}, None
    for cid, v in truth.items():
        P = law_of(cid, setting)
        if v["role"] == "target":
            tg[v["key"]] = P
        elif v["role"] == "kat":
            kt[v["key"]] = P
        elif v["role"] == "kf":
            kf = P
    return tg, kt, kf


# ============================================================================================ record helpers
def pattern_cell(s):
    b = [int(c) for c in s]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def cell_bits(x):
    """x (array) -> (len, 8) record bits, bit i = ca[i] (i < 4), cb[i-4] (i >= 4)."""
    x = np.asarray(x, dtype=np.int64)
    u, v = x >> 4, x & 15
    return np.stack([(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)], axis=-1)


def bits_cell(b):
    b = np.asarray(b, dtype=np.int64)
    u = sum(b[..., i] << i for i in range(4))
    v = sum(b[..., 4 + i] << i for i in range(4))
    return 16 * u + v


def perm_cells(sigma):
    """Record-bit permutation: new bit i = old bit sigma[i].  Returns the map old cell -> new cell (256,)."""
    b = cell_bits(np.arange(256))
    return bits_cell(b[:, list(sigma)])


def transform_law(P, cellmap):
    out = np.zeros(256)
    np.add.at(out, cellmap, np.asarray(P, float).ravel())
    return out


def order_guard(cells, z_thr=8.0, frac=0.01):
    """Own implementation of the registered order guard (same formula as campaign v3 / X3 analyst)."""
    x = np.asarray(cells, dtype=np.int64)
    N = len(x)
    flag = False
    for arr in (x, x >> 4, x & 15):
        A = int(np.count_nonzero(arr[1:] == arr[:-1])) if N > 1 else 0
        c = np.bincount(arr).astype(float)
        E = float((c * (c - 1)).sum() / N) if N else 0.0
        if A > E + z_thr * math.sqrt(E + 1.0) + frac * N:
            flag = True
    return flag


def kat_verdict(cert_key, k):
    if cert_key == k:
        return "PASS"
    if cert_key and cert_key == pow(int(k), -1, 11):
        return "SWAP_ALARM"
    if cert_key:
        return "PIPELINE_ERROR"
    return "NOT_CERTIFIED"


# ============================================================================================ budget (own code, R5)
def job_cost_own(pubs, durations_us, model, mode):
    """pubs: list of (role, shots).  usage = n_sub * overhead + sum shots (rep_delay + duration(role))."""
    nsub = 1 if mode == "per_job" else len(pubs)
    return nsub * model["overhead_s"] + sum(n * (model["rep_delay_s"] + durations_us[r] * 1e-6) for r, n in pubs)
