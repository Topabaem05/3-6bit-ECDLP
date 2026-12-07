"""flib.py -- w15 / PART freeze: shared helpers for Campaign v4.3 freeze (Decision H-D8).
Simulation only; nothing is submitted to IBM, no credentials, no git.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))          # .../w15_campaign_v4_3/freeze
W15 = os.path.dirname(HERE)                                 # .../w15_campaign_v4_3
R6 = os.path.dirname(W15)                                   # .../research/r6_m4_redesign
REPO = os.path.dirname(os.path.dirname(R6))                 # .../양자연구
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

# ---------------------------------------------------------------------------------------------- inputs
DRAFT_REL = "w15_campaign_v4_3/campaign_v4_3_DRAFT.json"
DRAFT_SHA = "0ac88bd3a413797b68ae34caad1e3d4e650e74ecd13516c16adb93d3dded3965"
BASE_REL = "w14_campaign_v4_2/campaign_v4_2.json"
BASE_SHA = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"
BASE_REVS_REL = "w14_campaign_v4_2/campaign_v4_2_revisions.json"
BASE_ALLOW_REL = "w14_campaign_v4_2/analyst_allowlist_v4_2.json"
BASE_ALLOW_SHA = "65e69fe323487b9e98cb24415a1e282dba953abeed073ead70d218334d583fc6"
V41_COMMITMENT = "77e48611c073d538fafb82ed8217d9d606964ce7f025aace663d339407e92972"
V42_COMMITMENT = "42b3e8a3fa2dd0a186d0a6cc17f1641361b030776cfb1c9a8594fee2b1d2f74d"

THEOREM_V42_REL = "w14_campaign_v4_2/theory/THEOREM_v4_2.md"
THEOREM_V42_SHA = "68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb"
THEOREM_V43_REL = "w15_campaign_v4_3/theory/THEOREM_v4_3.md"
THEOREM_V43_SHA = "3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0"

PKG_REL = "w15_campaign_v4_3/USER_PACKAGE"
INTEG_REL = "w15_campaign_v4_3/integrate"
PO_REL = "w13_campaign_v4_1/protocol/pub_order_v41.py"
SEALED_KEYS_REL = "w8_hdirect/referee_sealed/sealed_manifest.json"
LEAKSCAN_REL = "w10_tools/leakscan.py"
SIGMA_ENUM_REL = "w15_campaign_v4_3/integrate/tools/t_sigma_leak_enum.py"

# Sealed directory for canonical Job B PUB-order seed: strictly OUTSIDE the git repository
SEALED_TOP = os.path.join(os.path.expanduser("~"), "r6_sealed_campaign_v4_3")
SEALED_ROOT = os.path.join(SEALED_TOP, "referee_sealed")
SEED_FILE = os.path.join(SEALED_ROOT, "pub_order_seed_v4_3.json")
SEED_FILE_SHOWN = "~/r6_sealed_campaign_v4_3/referee_sealed/pub_order_seed_v4_3.json"

# ---------------------------------------------------------------------------------------------- outputs
REG_NAME = "campaign_v4_3.json"
REG_PATH = os.path.join(W15, REG_NAME)
REG_REL = "w15_campaign_v4_3/" + REG_NAME
SHA_PATH = os.path.join(W15, "campaign_v4_3.sha256")
REV_PATH = os.path.join(W15, "campaign_v4_3_revisions.json")
ALLOW_NAME = "analyst_allowlist_v4_3.json"
ALLOW_PATH = os.path.join(W15, ALLOW_NAME)
ALLOW_REL = "w15_campaign_v4_3/" + ALLOW_NAME
FREEZE_DATE = "2026-12-08"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def rel(path: str) -> str:
    return os.path.relpath(path, R6)


def ab(rel_path: str) -> str:
    return os.path.join(R6, rel_path)


def dumpj(obj, path: str, indent: int = 1):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=indent, ensure_ascii=False)
        fh.write("\n")


def loadj(path: str):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)
