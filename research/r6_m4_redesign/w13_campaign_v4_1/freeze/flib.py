"""flib.py -- w13 / PART freeze: shared helpers (simulation only; nothing is submitted to IBM, no credentials, no git).

Paths, sha256 helpers, aggregate tree digests (no per-file list is ever written for trees whose file names carry
circuit IDs), JSON I/O.  Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))          # .../w13_campaign_v4_1/freeze
W13 = os.path.dirname(HERE)                                 # .../w13_campaign_v4_1
R6 = os.path.dirname(W13)                                   # .../research/r6_m4_redesign
REPO = os.path.dirname(os.path.dirname(R6))                 # .../양자연구
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

# the sealed directory for the Job B PUB-order seed: OUTSIDE the repository (tools/autosync.sh pushes the repository);
# the directory name carries "referee_sealed" so the pinned leak scanner and the guide's rule 6 treat it as sealed.
SEALED_ROOT = os.path.join(os.path.expanduser("~"), "r6_sealed_campaign_v4_1", "referee_sealed")
SEED_FILE = os.path.join(SEALED_ROOT, "pub_order_seed_v4_1.json")

BASE_REL = "w11_campaign_v4/campaign_v4.json"
BASE_SHA = "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a"
FRAG_REL = "w13_campaign_v4_1/protocol/campaign_v4_1_protocol_fragment.json"
FRAG_SHA = "801113b45903f53c6a9d03a0752cf9bfc7af997e319266e26eb0bbe86645fc82"
SEALED_KEYS_REL = "w8_hdirect/referee_sealed/sealed_manifest.json"      # referee input of the leak scanner (read only)

REG_NAME = "campaign_v4_1.json"
REG_PATH = os.path.join(W13, REG_NAME)
REG_REL = "w13_campaign_v4_1/" + REG_NAME
SHA_PATH = os.path.join(W13, "campaign_v4_1.sha256")
REV_PATH = os.path.join(W13, "campaign_v4_1_revisions.json")
ALLOW_NAME = "analyst_allowlist_v4_1.json"
ALLOW_PATH = os.path.join(W13, ALLOW_NAME)
ALLOW_REL = "w13_campaign_v4_1/" + ALLOW_NAME
THEOREM_REL = "w13_campaign_v4_1/theory/THEOREM_v4_1.md"

# trees that this part must not modify (aggregate digests before / after)
READ_ONLY_TREES = ["w8_hdirect", "w9_rules3", "w10_tools", "w11_campaign_v4", "w12_hw_package", "verification",
                   "kf_gap", "w13_campaign_v4_1/protocol", "w13_campaign_v4_1/package", "w13_campaign_v4_1/theory"]
SKIP_DIRS = {"__pycache__", ".git", ".venv"}


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def rel(path):
    return os.path.relpath(path, R6)


def ab(rel_path):
    return os.path.join(R6, rel_path)


def _jd(o):
    try:
        import numpy as np
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.bool_):
            return bool(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
    except ImportError:
        pass
    raise TypeError(type(o))


def dumpj(obj, path, indent=1):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=indent, ensure_ascii=False, default=_jd)
        fh.write("\n")


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def tree_digest(rel_dir, exclude=()):
    """Aggregate digest of a directory tree: (n_files, sha256 over sorted 'relpath\\0sha256\\n').  No per-file list
    is returned (file names under w8_hdirect/qasm carry circuit IDs; per-ID file hashes narrow keys)."""
    root = ab(rel_dir)
    lines = []
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS)
        for f in sorted(fns):
            p = os.path.join(dp, f)
            r = os.path.relpath(p, R6)
            if r in exclude or f.endswith(".pyc"):
                continue
            lines.append(f"{r}\0{sha256_file(p)}\n")
    lines.sort()
    return dict(n_files=len(lines), digest=sha256_bytes("".join(lines).encode()))


def snapshot(exclude=()):
    return {t: tree_digest(t, exclude) for t in READ_ONLY_TREES}
