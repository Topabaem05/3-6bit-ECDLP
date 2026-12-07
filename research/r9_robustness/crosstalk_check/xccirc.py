"""xccirc.py -- circuits for the crosstalk checker, built in memory only.

Targets / KATs: the pinned table-keyed public compiler w8_hdirect/compile_hdirect.compile_public with Q = [d]G
(Q computed here by the checker, who plays the referee in simulation).  KF: w8_hdirect/kf_build.build_kf() (delivered
KF variant, phi_a = 0, phi_b = 1/32).  CAL canaries and pre-job circuits: the registered QASM files (CALA/CALB w7,
CALC/CALD w11, KF0/CALZ/CALT/CALZXT w13 protocol/circuits), loaded with w8lib.load_qasm_ops.  No delivered target
file, no file ID and no referee_sealed/ directory is opened.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
W8 = os.path.join(R6, "w8_hdirect")
for p in (W8, "/Users/topamini/code/양자연구/research/r1_qasm_audit"):
    if p not in sys.path:
        sys.path.insert(0, p)
import compile_hdirect as C  # noqa: E402
import kf_build as KB  # noqa: E402
import w8lib as WL8  # noqa: E402

P_, A_, B_ = 7, 2, 6
G = (1, 3)
CAMPAIGN = os.path.join(R6, "w13_campaign_v4_1", "campaign_v4_1.json")
CAMPAIGN_SHA = "ef50bd3b"


def ec_add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2 and (y1 + y2) % P_ == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_) * pow(2 * y1, -1, P_) % P_
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P_) % P_
    x3 = (lam * lam - x1 - x2) % P_
    return (x3, (lam * (x1 - x3) - y1) % P_)


def mult(d):
    Q = None
    for _ in range(d):
        Q = ec_add(Q, G)
    return Q


def target_ops(d):
    return C.compile_public(P_, A_, B_, G, mult(d))["ops"]


def kf_ops():
    return KB.build_kf()[0]


QASM = {"CALA": os.path.join(R6, "w7_campaign/circuits/CALA.qasm"),
        "CALB": os.path.join(R6, "w7_campaign/circuits/CALB.qasm"),
        "CALC": os.path.join(R6, "w11_campaign_v4/circuits/CALC.qasm"),
        "CALD": os.path.join(R6, "w11_campaign_v4/circuits/CALD.qasm"),
        "KF0": os.path.join(R6, "w13_campaign_v4_1/protocol/circuits/KF0.qasm"),
        "CALZ": os.path.join(R6, "w13_campaign_v4_1/protocol/circuits/CALZ.qasm"),
        "CALT": os.path.join(R6, "w13_campaign_v4_1/protocol/circuits/CALT.qasm"),
        "CALZXT": os.path.join(R6, "w13_campaign_v4_1/protocol/circuits/CALZXT.qasm")}


def sha256_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def campaign():
    raw = open(CAMPAIGN, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    assert sha.startswith(CAMPAIGN_SHA) and sha.endswith("4a56487"), sha
    return json.loads(raw.decode()), sha


def qasm_ops(name):
    c, _ = campaign()
    if name in c["calibration_prejob"] and False:
        pass
    pre = {p["id"]: p for p in c["calibration_prejob"]["pubs"]}
    if name in pre:
        assert sha256_file(QASM[name]) == pre[name]["sha256"], name
    return WL8.load_qasm_ops(QASM[name])[0]


def all_circuits():
    """name -> ops.  Targets 'T1'..'T10' (KAT keys 2, 3 are the same circuits as T2, T3)."""
    out = {f"T{d}": target_ops(d) for d in range(1, 11)}
    out["KF"] = kf_ops()
    for n in QASM:
        out[n] = qasm_ops(n)
    return out
