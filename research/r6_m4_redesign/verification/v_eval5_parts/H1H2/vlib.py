"""vlib.py -- shared helpers of the independent H1/H2 verifier (V-eval5 part H1H2).

Own code (standard library only).  Nothing here reads a sealed map; nothing here contacts IBM.
"""
from __future__ import annotations

import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", "..", ".."))          # research/r6_m4_redesign
REG_REL = "w14_campaign_v4_2/campaign_v4_2.json"
REG = os.path.join(R6, REG_REL)
REG41_REL = "w13_campaign_v4_1/campaign_v4_1.json"
REG41 = os.path.join(R6, REG41_REL)
OUT = os.path.join(HERE, "out")
SCR = os.environ.get("VSCR", "/private/tmp/claude-501/s/460337186513/scratchpad/v5h1h2")
HEX64 = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
HEX_ANY = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{16,}(?![0-9a-fA-F])")

assert os.path.isfile(os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")), R6


def sha_b(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_f(p: str) -> str:
    with open(p, "rb") as fh:
        return sha_b(fh.read())


def read_bytes(p):
    with open(p, "rb") as fh:
        return fh.read()


def load_json(p):
    with open(p, "rb") as fh:
        return json.loads(fh.read().decode("utf-8"))


def dump(obj, name):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name)
    with open(p, "w") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False, default=str)
        fh.write("\n")
    return p, sha_f(p)


def walk_json(o, path=()):
    """Yield (path, leaf) for every leaf; dict keys are yielded as ('__key__', path+(k,)) leaves too."""
    if isinstance(o, dict):
        for k, v in o.items():
            yield path + (k, "__key__"), k
            yield from walk_json(v, path + (k,))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk_json(v, path + (i,))
    else:
        yield path, o


def hex64_in(obj_or_text):
    t = obj_or_text if isinstance(obj_or_text, str) else json.dumps(obj_or_text)
    return set(HEX64.findall(t))
