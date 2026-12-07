"""common.py -- shared helpers of the w12 audit tests (PART audit, R6 / w12_hw_package/audit_tests).

Simulation only.  Nothing here submits anything, needs credentials, opens a network connection or imports
qiskit-ibm-runtime.  Other tracks (w5, w8, w9, w10, w11) are read ONLY: files are opened read-only and modules are
loaded by path after a sha256 check against the campaign v4 rev 1 pins (or against the value recorded below when
the file is not pinned by the campaign).

Leak hygiene (MILESTONE_H H2, campaign v4 leak rule): the sealed manifest is read IN MEMORY only (referee role).
No output of this directory pairs a file ID with a key: every table is aggregated by role and fault family, or keyed
by KEY ORDER without IDs.  ISA circuits are never written to disk.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import sys
import time

import numpy as np

def _find_r6(start):
    """research/r6_m4_redesign = the nearest ancestor holding w11_campaign_v4/campaign_v4.json and w10_tools/
    (w13 package layout: three levels above a part; the old w12 layout: two).  Added in w13 PART fixes."""
    p = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(p, "w11_campaign_v4", "campaign_v4.json")) and \
                os.path.isdir(os.path.join(p, "w10_tools")):
            return p
        q = os.path.dirname(p)
        if q == p:
            raise RuntimeError(f"research/r6_m4_redesign not found above {start}")
        p = q


HERE = os.path.dirname(os.path.abspath(__file__))
R6 = _find_r6(HERE)
W12 = os.path.dirname(HERE)   # the package directory holding this part
W5 = os.path.join(R6, "w5_campaign")
W8 = os.path.join(R6, "w8_hdirect")
W9 = os.path.join(R6, "w9_rules3")
W10 = os.path.join(R6, "w10_tools")
W11 = os.path.join(R6, "w11_campaign_v4")
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
VENDOR = os.path.join(HERE, "vendor")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

CAMPAIGN = os.path.join(W11, "campaign_v4.json")
CAMPAIGN_SHA256 = "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a"   # rev 1 (frozen)

# files this part reads that the campaign does NOT pin (sha256 recorded when this part started, 2026-12-07)
EXTRA_PINS = {
    "w8_hdirect/kf_build.py": None,          # filled by s0_provenance.py into vendor/PROVENANCE.json
    "w8_hdirect/w8lib.py": None,
    "w8_hdirect/referee_sealed/sealed_manifest.json": None,
    "w9_rules3/prereg_rule_s_v3.json": "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d",
    "w5_campaign/w5lib.py": None,
}


# ============================================================================================== io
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
    if isinstance(o, (set, frozenset, tuple)):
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
    return int(hashlib.sha256(tag.encode()).hexdigest()[:12], 16)


def load_mod(path, name, expected_sha256=None):
    """Load a module from a file path; refuse a file whose sha256 differs from expected_sha256 (if given)."""
    if expected_sha256 is not None:
        sha = sha256_file(path)
        if sha != expected_sha256:
            raise RuntimeError(f"{path}: sha256 {sha} != pinned {expected_sha256}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def stats(xs):
    xs = sorted(float(x) for x in xs)
    if not xs:
        return None
    n = len(xs)
    return dict(n=n, min=xs[0], median=xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2]),
                p90=xs[min(n - 1, int(math.ceil(0.9 * n)) - 1)], max=xs[-1], mean=sum(xs) / n)


class Timer:
    def __init__(self):
        self.t0 = time.perf_counter()
        self.c0 = time.process_time()

    def wall(self):
        return time.perf_counter() - self.t0

    def cpu(self):
        return time.process_time() - self.c0


# ============================================================================================== campaign
_CAMP = {}


def campaign():
    """campaign_v4.json (rev 1), sha256-checked against the frozen value."""
    if "c" not in _CAMP:
        sha = sha256_file(CAMPAIGN)
        if sha != CAMPAIGN_SHA256:
            raise RuntimeError(f"campaign_v4.json sha256 {sha} != frozen rev 1 {CAMPAIGN_SHA256}")
        _CAMP["c"] = loadj(CAMPAIGN)
    return _CAMP["c"]


def pin(rel):
    """sha256 the campaign pins for a path relative to research/r6_m4_redesign."""
    return campaign()["pins"][rel]


def check_pin(rel):
    p = os.path.join(R6, rel)
    sha = sha256_file(p)
    if sha != pin(rel):
        raise RuntimeError(f"{rel}: sha256 {sha} != campaign pin {pin(rel)}")
    return p


def registered_audit():
    """The registered delivery audit: vendor copy of w10_tools/referee/circuit_audit.py.  Both the vendor copy and
    the original must have the campaign pin sha256 (so the copy is byte-identical to what the campaign registers)."""
    if "audit" not in _CAMP:
        rel = "w10_tools/referee/circuit_audit.py"
        check_pin(rel)
        vp = os.path.join(VENDOR, "circuit_audit_w10.py")
        _CAMP["audit"] = load_mod(vp, "circuit_audit_registered_w12", pin(rel))
    return _CAMP["audit"]


def compiler():
    """w8_hdirect/compile_hdirect.py (pinned), loaded by path, read-only."""
    if "comp" not in _CAMP:
        rel = "w8_hdirect/compile_hdirect.py"
        _CAMP["comp"] = load_mod(check_pin(rel), "compile_hdirect_w12", pin(rel))
    return _CAMP["comp"]


def kf_builder():
    """w8_hdirect/kf_build.py (not pinned by the campaign; sha256 recorded in vendor/PROVENANCE.json)."""
    if "kf" not in _CAMP:
        prov = loadj(os.path.join(VENDOR, "PROVENANCE.json"))
        rel = "w8_hdirect/kf_build.py"
        exp = prov["read_only_inputs"][rel]["sha256"]
        if W8 not in sys.path:
            sys.path.append(W8)       # kf_build imports compile_hdirect / w8lib from its own directory
        _CAMP["kf"] = load_mod(os.path.join(R6, rel), "kf_build_w12", exp)
    return _CAMP["kf"]


def rule_s():
    """Pinned rule S v3 (module + prereg sha256 checked) for the noiseless population-limit key of a law."""
    if "rule" not in _CAMP:
        rel = "w9_rules3/rule_s_v3.py"
        S = load_mod(check_pin(rel), "rule_s_v3_w12", pin(rel))
        pp = check_pin("w9_rules3/prereg_rule_s_v3.json")
        _CAMP["rule"] = S.RuleS(pp, design="H-direct/T5/(4,4)", expected_sha256=pin("w9_rules3/prereg_rule_s_v3.json"))
    return _CAMP["rule"]


def manifest():
    """Operator manifest of the 13 delivered circuits (pinned); every file sha256 is checked."""
    p = check_pin("w8_hdirect/qasm/manifest.json")
    m = loadj(p)
    for c in m["circuits"]:
        sha = sha256_file(os.path.join(W8, c["file"]))
        if sha != c["sha256"]:
            raise RuntimeError(f"delivered circuit sha256 mismatch for a {c['role']} file")
    return m


def delivered_texts():
    """{id: OpenQASM 3 text} of the 13 delivered circuits (operator side, in memory)."""
    return {c["id"]: open(os.path.join(W8, c["file"])).read() for c in manifest()["circuits"]}


def cal_texts():
    camp = campaign()
    out = {}
    for name, rel in camp["calibration"]["circuits"].items():
        out[name] = open(check_pin(rel)).read()
    return out


def sealed_truth():
    """REFEREE ONLY, IN MEMORY: {id: {"role", "key", "Q"}} from the W8 sealed manifest.  Never written to disk."""
    prov = loadj(os.path.join(VENDOR, "PROVENANCE.json"))
    rel = "w8_hdirect/referee_sealed/sealed_manifest.json"
    p = os.path.join(R6, rel)
    if sha256_file(p) != prov["read_only_inputs"][rel]["sha256"]:
        raise RuntimeError("sealed manifest changed since provenance was recorded")
    s = loadj(p)
    out = {}
    for cid, v in s["circuits"].items():
        out[cid] = dict(role=v["role"], key=(int(v["key"]) if v.get("key") else None),
                        Q=(tuple(v["Q"]) if v.get("Q") else None))
    return out


def pattern_cell(bits):
    """'01001101' (ca[0..3], cb[0..3]) -> cell x = 16 u + v."""
    b = [int(c) for c in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def key_label(role, key):
    return f"{role}" + (f"(d={key})" if key is not None else "")
