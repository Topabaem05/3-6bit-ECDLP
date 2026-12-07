"""flib.py -- w14 / PART freeze: shared helpers (simulation only; nothing is submitted to IBM, no credentials, no git).

Paths of the freeze inputs and outputs, sha256 helpers, JSON I/O, and the protected-tree snapshot in hashed-path form
(every file keyed by sha256(relative path)[:32], never by its path: file names under w8_hdirect/qasm carry the exposed
circuit IDs, and a path -> circuit sha256 list would pair them).  Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))          # .../w14_campaign_v4_2/freeze
W14 = os.path.dirname(HERE)                                 # .../w14_campaign_v4_2
R6 = os.path.dirname(W14)                                   # .../research/r6_m4_redesign
REPO = os.path.dirname(os.path.dirname(R6))                 # .../양자연구
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

# ---------------------------------------------------------------------------------------------- inputs
DRAFT_REL = "w14_campaign_v4_2/integrate/campaign_v4_2_DRAFT.json"
DRAFT_SHA = "4c30b57eebc8c80376a05106698fef0e1e552fc5a3cf1fbaa7ddf16db563a001"
DRAFT_REVISION = 2
BASE_REL = "w13_campaign_v4_1/campaign_v4_1.json"
BASE_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
BASE_REVS_REL = "w13_campaign_v4_1/campaign_v4_1_revisions.json"
BASE_ALLOW_REL = "w13_campaign_v4_1/analyst_allowlist_v4_1.json"
BASE_ALLOW_SHA = "cdfc457efc8299c9adeee9c3bc87ddb5a69d1d656d0bcb177f53b88bcfc3965e"
THEOREM_REL = "w14_campaign_v4_2/theory/THEOREM_v4_2.md"
THEOREM_DRAFT_SHA = "68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb"
CHAIN_REL = "w14_campaign_v4_2/integrate/chain"
INTEG_REL = "w14_campaign_v4_2/integrate"
PO_REL = "w13_campaign_v4_1/protocol/pub_order_v41.py"
SEALED_KEYS_REL = "w8_hdirect/referee_sealed/sealed_manifest.json"      # referee input of the leak scanner (read only)
LEAKSCAN_REL = "w10_tools/leakscan.py"
SIGMA_ENUM_REL = "w14_campaign_v4_2/integrate/tools/t_sigma_leak_enum.py"

# the sealed directory for the canonical Job B PUB-order seed: OUTSIDE the repository (tools/autosync.sh pushes the
# repository); the component "referee_sealed" makes the pinned leak scanner and the guide treat it as sealed.
SEALED_TOP = os.path.join(os.path.expanduser("~"), "r6_sealed_campaign_v4_2")
SEALED_ROOT = os.path.join(SEALED_TOP, "referee_sealed")
SEED_FILE = os.path.join(SEALED_ROOT, "pub_order_seed_v4_2.json")
SEED_FILE_SHOWN = "~/r6_sealed_campaign_v4_2/referee_sealed/pub_order_seed_v4_2.json"

# ---------------------------------------------------------------------------------------------- outputs (w14 top level)
REG_NAME = "campaign_v4_2.json"
REG_PATH = os.path.join(W14, REG_NAME)
REG_REL = "w14_campaign_v4_2/" + REG_NAME
SHA_PATH = os.path.join(W14, "campaign_v4_2.sha256")
REV_PATH = os.path.join(W14, "campaign_v4_2_revisions.json")
ALLOW_NAME = "analyst_allowlist_v4_2.json"
ALLOW_PATH = os.path.join(W14, ALLOW_NAME)
ALLOW_REL = "w14_campaign_v4_2/" + ALLOW_NAME
FREEZE_DATE = "2026-12-08"

# ---------------------------------------------------------------------------------------------- protected trees
PROTECTED = ["w8_hdirect", "w9_rules3", "w10_tools", "w11_campaign_v4", "w12_hw_package", "w13_campaign_v4_1",
             "kf_gap", "verification"]
OTHER_W14 = ["api", "caps", "docs", "integrate", "package", "rule", "theory", "theory_work"]
# rounds that OTHER sessions may write while this part runs (current rounds, not earlier ones): a change confined to
# them is reported, not attributed to this part
CONCURRENT = ("verification/v_h7plus/",)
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


def pkey(rel_path):
    return hashlib.sha256(rel_path.encode("utf-8")).hexdigest()[:32]


def tree_files(root):
    """hashed-path key -> sha256 (or LINK:target) for every file under root (no per-path list is returned)."""
    out = {}
    for dp, dn, fs in os.walk(root):
        dn[:] = sorted(dn)
        for f in sorted(fs):
            p = os.path.join(dp, f)
            r = os.path.relpath(p, R6)
            out[pkey(r)] = ("LINK:" + os.readlink(p)) if os.path.islink(p) else sha256_file(p)
    return out


def names_under(root):
    return {pkey(os.path.relpath(os.path.join(dp, f), R6)): os.path.relpath(os.path.join(dp, f), R6)
            for dp, _dn, fs in os.walk(root) for f in fs}
