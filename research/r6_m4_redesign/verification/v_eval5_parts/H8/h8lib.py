"""h8lib.py -- shared helpers of the independent V-eval5 H8 verifier (campaign v4.2).

Own code.  Paths, hashing, JSON I/O, scratch locations, and ID-free logging helpers.
Nothing here imports producer code.  Nothing here reads a sealed map.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", "..", ".."))           # research/r6_m4_redesign
REG_REL = "w14_campaign_v4_2/campaign_v4_2.json"
REG = os.path.join(R6, REG_REL)
REG_SHA_EXPECTED = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
SCR = "/private/tmp/claude-501/s/460337186513/scratchpad/h8"           # session scratch (outside the repository)
MIRROR_ROOT = os.path.join(SCR, "mirror")                              # scratch copy of the repository tree
MIRROR_R6 = os.path.join(MIRROR_ROOT, "research", "r6_m4_redesign")
os.makedirs(OUT, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def _default(o):
    try:
        import numpy as np
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, np.bool_):
            return bool(o)
    except Exception:
        pass
    if isinstance(o, set):
        return sorted(o)
    return str(o)


def dumpj(obj, path):
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=False, default=_default)
        fh.write("\n")
    os.replace(tmp, path)
    return sha256_file(path)


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def upper95_zero(n):
    """one-sided 95 % upper bound for 0 events in n trials (exact binomial)."""
    return 1.0 - 0.05 ** (1.0 / n) if n else 1.0


def tree_hashes(root, skip_prefixes=()):
    """{relative path: sha256} of every regular file below root (symlinks recorded as 'LINK')."""
    out = {}
    for dp, dn, fs in os.walk(root):
        rel_dp = os.path.relpath(dp, root)
        if any(rel_dp == s or rel_dp.startswith(s + os.sep) for s in skip_prefixes):
            dn[:] = []
            continue
        for f in fs:
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root)
            if os.path.islink(p):
                out[rel] = "LINK"
            elif os.path.isfile(p):
                out[rel] = sha256_file(p)
    return out


def digest_of_map(m):
    return sha256_bytes("".join(f"{k}\t{v}\n" for k, v in sorted(m.items())).encode())
