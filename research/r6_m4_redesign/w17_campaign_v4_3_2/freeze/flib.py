"""flib.py -- w17 / PART freeze: shared helpers for Campaign v4.3.2 freeze (Decision H-D8b).
Simulation only; nothing is submitted to IBM, no credentials, no git.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))          # .../w17_campaign_v4_3_2/freeze
W17 = os.path.dirname(HERE)                                 # .../w17_campaign_v4_3_2
R6 = os.path.dirname(W17)                                   # .../research/r6_m4_redesign
REPO = os.path.dirname(os.path.dirname(R6))                 # .../양자연구
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

# ---------------------------------------------------------------------------------------------- inputs
DRAFT_REL = "w17_campaign_v4_3_2/campaign_v4_3_2_DRAFT.json"
DRAFT_SHA = "434186d1c669f492e8a084c38848569d1370c4ab53c807ca2c77730ae6fce2fb"
BASE_REL = "w16_campaign_v4_3_1/campaign_v4_3_1.json"
BASE_SHA = "17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8"
BASE_REVS_REL = "w16_campaign_v4_3_1/campaign_v4_3_1_revisions.json"
BASE_ALLOW_REL = "w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json"
BASE_ALLOW_SHA = "c89d9212a92ab35b22099e33c921f11889f58b58a9cdb83843cc477664154b3d"

V41_COMMITMENT = "77e48611c073d538fafb82ed8217d9d606964ce7f025aace663d339407e92972"
V42_COMMITMENT = "42b3e8a3fa2dd0a186d0a6cc17f1641361b030776cfb1c9a8594fee2b1d2f74d"
V43_COMMITMENT = "0d41fb23083466f8bcab46b723307066d3c56beb0596ab61e2566f4b893b6274"
V431_COMMITMENT = "b77db1ae203b1ee16e81829bc977aa41c31c64a4ed3a4cca4d94fe6fb8c4a559"

THEOREM_V431_REL = "w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md"
THEOREM_V431_SHA = "29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043"
THEOREM_V432_REL = "w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md"
THEOREM_V432_SHA = "7285321b9669f6999bc301b37257586582446241f6e1162523f00dd304a589ab"
W15_REG_REL = "w15_campaign_v4_3/campaign_v4_3.json"
W15_REG_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
W13_PREJOB_REL = "w13_campaign_v4_1/protocol/prejob_v41.py"
W13_PREJOB_SHA = "d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1"

PKG_REL = "w17_campaign_v4_3_2/USER_PACKAGE"
INTEG_REL = "w17_campaign_v4_3_2/integrate"
PO_REL = "w13_campaign_v4_1/protocol/pub_order_v41.py"
SEALED_KEYS_REL = "w8_hdirect/referee_sealed/sealed_manifest.json"
LEAKSCAN_REL = "w10_tools/leakscan.py"
SIGMA_ENUM_REL = "w17_campaign_v4_3_2/integrate/tools/t_sigma_leak_enum.py"

# Sealed directory for canonical Job B PUB-order seed: strictly OUTSIDE the git repository
SEALED_TOP = os.path.join(os.path.expanduser("~"), "r6_sealed_campaign_v4_3_2")
SEALED_ROOT = os.path.join(SEALED_TOP, "referee_sealed")
SEED_FILE = os.path.join(SEALED_ROOT, "pub_order_seed_v4_3_2.json")
SEED_FILE_SHOWN = "~/r6_sealed_campaign_v4_3_2/referee_sealed/pub_order_seed_v4_3_2.json"

# ---------------------------------------------------------------------------------------------- outputs
REG_NAME = "campaign_v4_3_2.json"
REG_PATH = os.path.join(W17, REG_NAME)
REG_REL = "w17_campaign_v4_3_2/" + REG_NAME
SHA_PATH = os.path.join(W17, "campaign_v4_3_2.sha256")
REV_PATH = os.path.join(W17, "campaign_v4_3_2_revisions.json")
ALLOW_NAME = "analyst_allowlist_v4_3_2.json"
ALLOW_PATH = os.path.join(W17, ALLOW_NAME)
ALLOW_REL = "w17_campaign_v4_3_2/" + ALLOW_NAME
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
