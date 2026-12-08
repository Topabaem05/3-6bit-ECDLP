"""flib.py -- w16 / PART freeze: shared helpers for Campaign v4.3.1 freeze (Decision H-D8a).
Simulation only; nothing is submitted to IBM, no credentials, no git.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))          # .../w16_campaign_v4_3_1/freeze
W16 = os.path.dirname(HERE)                                 # .../w16_campaign_v4_3_1
R6 = os.path.dirname(W16)                                   # .../research/r6_m4_redesign
REPO = os.path.dirname(os.path.dirname(R6))                 # .../양자연구
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

# ---------------------------------------------------------------------------------------------- inputs
DRAFT_REL = "w16_campaign_v4_3_1/campaign_v4_3_1_DRAFT.json"
DRAFT_SHA = "e7926956b8a69b4d03cc75af7c8f960d1cf4b68530a457166db06a9979fbea07"
BASE_REL = "w15_campaign_v4_3/campaign_v4_3.json"
BASE_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
BASE_REVS_REL = "w15_campaign_v4_3/campaign_v4_3_revisions.json"
BASE_ALLOW_REL = "w15_campaign_v4_3/analyst_allowlist_v4_3.json"
BASE_ALLOW_SHA = "d865c36b03d4f004667b4c0f0c72d305f110d71262ddb91c45851c6bab561004"

V41_COMMITMENT = "77e48611c073d538fafb82ed8217d9d606964ce7f025aace663d339407e92972"
V42_COMMITMENT = "42b3e8a3fa2dd0a186d0a6cc17f1641361b030776cfb1c9a8594fee2b1d2f74d"
V43_COMMITMENT = "0d41fb23083466f8bcab46b723307066d3c56beb0596ab61e2566f4b893b6274"

THEOREM_V43_REL = "w15_campaign_v4_3/theory/THEOREM_v4_3.md"
THEOREM_V43_SHA = "3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0"
THEOREM_V431_REL = "w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md"
THEOREM_V431_SHA = "29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043"
W13_PREJOB_REL = "w13_campaign_v4_1/protocol/prejob_v41.py"
W13_PREJOB_SHA = "d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1"

PKG_REL = "w16_campaign_v4_3_1/USER_PACKAGE"
INTEG_REL = "w16_campaign_v4_3_1/integrate"
PO_REL = "w13_campaign_v4_1/protocol/pub_order_v41.py"
SEALED_KEYS_REL = "w8_hdirect/referee_sealed/sealed_manifest.json"
LEAKSCAN_REL = "w10_tools/leakscan.py"
SIGMA_ENUM_REL = "w16_campaign_v4_3_1/integrate/tools/t_sigma_leak_enum.py"

# Sealed directory for canonical Job B PUB-order seed: strictly OUTSIDE the git repository
SEALED_TOP = os.path.join(os.path.expanduser("~"), "r6_sealed_campaign_v4_3_1")
SEALED_ROOT = os.path.join(SEALED_TOP, "referee_sealed")
SEED_FILE = os.path.join(SEALED_ROOT, "pub_order_seed_v4_3_1.json")
SEED_FILE_SHOWN = "~/r6_sealed_campaign_v4_3_1/referee_sealed/pub_order_seed_v4_3_1.json"

# ---------------------------------------------------------------------------------------------- outputs
REG_NAME = "campaign_v4_3_1.json"
REG_PATH = os.path.join(W16, REG_NAME)
REG_REL = "w16_campaign_v4_3_1/" + REG_NAME
SHA_PATH = os.path.join(W16, "campaign_v4_3_1.sha256")
REV_PATH = os.path.join(W16, "campaign_v4_3_1_revisions.json")
ALLOW_NAME = "analyst_allowlist_v4_3_1.json"
ALLOW_PATH = os.path.join(W16, ALLOW_NAME)
ALLOW_REL = "w16_campaign_v4_3_1/" + ALLOW_NAME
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
