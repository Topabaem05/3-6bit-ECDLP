"""h2lib.py -- V-eval4 / part H2 (independent verifier of campaign v4.1 registration).  Own helpers only.

Simulation only.  Nothing is submitted to IBM; no credentials; no git; no network.
Nothing in this directory ever writes a file-ID -> key mapping (keys computed by h2truth.py live in memory only).
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", "..", ".."))          # research/r6_m4_redesign
REPO = os.path.abspath(os.path.join(R6, "..", ".."))                # 양자연구
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
REG_REL = "w13_campaign_v4_1/campaign_v4_1.json"
REG = os.path.join(R6, REG_REL)
REG_SHA_FILE = os.path.join(R6, "w13_campaign_v4_1/campaign_v4_1.sha256")
SEALED_SEED = os.path.join(os.path.expanduser("~"), "r6_sealed_campaign_v4_1", "referee_sealed",
                           "pub_order_seed_v4_1.json")
os.makedirs(OUT, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)


def sha_b(b):
    return hashlib.sha256(b).hexdigest()


def sha_f(path):
    with open(path, "rb") as fh:
        return sha_b(fh.read())


def ab(rel):
    return os.path.join(R6, rel)


def loadj(path):
    with open(path, "rb") as fh:
        return json.loads(fh.read().decode("utf-8"))


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def dumpj(obj, name):
    p = os.path.join(OUT, name)
    with open(p, "w") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False, sort_keys=False)
        fh.write("\n")
    return p


def registration():
    with open(REG, "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), sha_b(raw)


def published_sha():
    with open(REG_SHA_FILE) as fh:
        return fh.read().split()[0].strip()


def is_hex64(s):
    return isinstance(s, str) and len(s) == 64 and all(c in "0123456789abcdef" for c in s)


def walk_hex(o, path=""):
    """Yield (json-path, value) for every 64-hex string in a JSON object."""
    if isinstance(o, dict):
        for k, v in o.items():
            p = f"{path}/{k}"
            if is_hex64(v):
                yield p, v
            else:
                yield from walk_hex(v, p)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            p = f"{path}[{i}]"
            if is_hex64(v):
                yield p, v
            else:
                yield from walk_hex(v, p)
