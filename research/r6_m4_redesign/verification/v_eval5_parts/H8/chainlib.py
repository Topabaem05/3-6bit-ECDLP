"""chainlib.py -- OWN driver of the guide steps (OPERATOR_GUIDE_KO.md sections 2-7) on the frozen v4.2 registration
with the verifier's stub runtime.  Each helper runs the pinned chain-R script of the mirror and returns its record.
Every workspace / instance lives in the session scratch (outside the repository and every git tree).
"""
from __future__ import annotations

import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h8lib as L  # noqa: E402
import stubctl as SC  # noqa: E402

REG_M = os.path.join(L.MIRROR_R6, L.REG_REL)
BK = "ibm_kingston"


def make_instance(R, inst, reg=REG_M, reg_sha=L.REG_SHA_EXPECTED):
    if os.path.exists(inst):
        shutil.rmtree(inst)
    R.call(None, "reblind_v4x.py", "prepare", "--registration", reg, "--registration-sha256", reg_sha, "--out", inst,
           where=SC.SECRETS, tag="reblind prepare")
    R.call(None, "derive_check.py", "--instance", inst, "--mode", "public", where=SC.SECRETS, tag="derive public")
    R.call(None, "derive_check.py", "--instance", inst, "--mode", "psi", "--mode", "operator", where=SC.SECRETS,
           tag="derive psi+operator")
    info = L.loadj(os.path.join(inst, "INSTANCE.json"))
    pub = os.path.join(inst, info["derived_registration"])
    return dict(derived=pub, derived_sha=L.sha256_file(pub))


def public_roles(derived_path):
    """PUBLIC role list of the derived registration (target IDs are public; their keys are not)."""
    c = L.loadj(derived_path)
    return {str(p["id"]): p["role"] for j in c["jobs"] for p in j["pubs"]}


def cal_cells(derived_path):
    c = L.loadj(derived_path)
    out = {}
    for k, s in c["calibration"]["patterns"].items():
        b = [int(x) for x in s]
        out[k] = 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))
    return out


def readback(R, ws, name, stub=None):
    rb = os.path.join(ws, "readback")
    os.makedirs(rb, exist_ok=True)
    shutil.copyfile(os.path.join(ws, "publish", name), os.path.join(rb, name))
    R.call(stub, "s5_publish.py", "--ws", ws, "readback", "--downloaded", os.path.join(rb, name),
           tag=f"readback {name}")
    return os.path.join(rb, name)


def rf_hex(ws):
    return L.sha256_file(os.path.join(ws, "publish", "RUN_FILES.sha256"))


def outcome(ws):
    p = os.path.join(ws, "publish", "outcome.json")
    return L.loadj(p) if os.path.exists(p) else None


def events(ws):
    p = os.path.join(ws, "events.jsonl")
    if not os.path.exists(p):
        p2 = [os.path.join(ws, f) for f in os.listdir(ws) if f.startswith("events")]
        if not p2:
            return []
        p = p2[0]
    out = []
    for line in open(p):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def setup(R, stub, ws, inst_info, inst):
    """preflight .. probe declaration (no QPU)."""
    R.call(stub, "s0_preflight.py", "--ws", ws, "--rehearsal", "--instance", inst, "--campaign-sha256",
           inst_info["derived_sha"], tag="preflight")
    readback(R, ws, "RUN_FILES.sha256", stub)
    R.call(stub, "api_smoke.py", "--ws", ws, "offline", tag="api_smoke offline")
    R.call(stub, "api_smoke.py", "--ws", ws, "account", "--backend", BK, tag="api_smoke account")
    R.call(stub, "s2_backend.py", "--ws", ws, "--list", tag="backend list")
    R.call(stub, "s2_backend.py", "--ws", ws, "--backend", BK, tag="backend check")
    snap = sorted(f for f in os.listdir(os.path.join(ws, "operator")) if f.startswith(f"calib_{BK}"))[-1]
    R.call(stub, "s4a_layout.py", "--ws", ws, "--snapshot", os.path.join(ws, "operator", snap), tag="layout")
    R.call(stub, "s4b_prepare.py", "--ws", ws, "--backend", BK, tag="prepare ISA")


def audits_and_order(R, stub, ws, expect_A=0, expect_B=0):
    R.call(stub, "s4c_audit.py", "--ws", ws, "--job", "A", expect=expect_A, tag="audit A")
    R.call(stub, "s4c_audit.py", "--ws", ws, "--job", "B", expect=expect_B, tag="audit B")
    R.call(stub, "s4p_order.py", "--ws", ws, "check", tag="order check")


def probes(R, stub, ws, declare="P1,P1b,P2"):
    R.call(stub, "s3_probe.py", "--ws", ws, "declare", "--set", declare, tag="probe declare")
    rfh = rf_hex(ws)
    for j in declare.split(","):
        R.call(stub, "s3_probe.py", "--ws", ws, "build", "--job", j, "--backend", BK, tag=f"{j} build")
    for j in declare.split(","):
        R.call(stub, "s3_probe.py", "--ws", ws, "submit", "--job", j, "--backend", BK, "--confirm", j,
               "--public-run-files", rfh, tag=f"{j} submit")
        R.call(stub, "s3_probe.py", "--ws", ws, "fetch", "--job", j, tag=f"{j} fetch")


def prejob(R, stub, ws, expect_eval=0):
    rfh = rf_hex(ws)
    R.call(stub, "s3c_calib.py", "--ws", ws, "build", "--backend", BK, tag="PRE build")
    R.call(stub, "s4c_audit.py", "--ws", ws, "--job", "PRE", tag="audit PRE")
    R.call(stub, "s3c_calib.py", "--ws", ws, "submit", "--backend", BK, "--confirm", "PRE", "--public-run-files", rfh,
           tag="PRE submit")
    R.call(stub, "s3c_calib.py", "--ws", ws, "fetch", tag="PRE fetch")
    R.call(stub, "s3c_calib.py", "--ws", ws, "evaluate", expect=expect_eval, tag="PRE evaluate")


def job_a(R, stub, ws):
    rfh = rf_hex(ws)
    R.call(stub, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", tag="A plan")
    R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rfh,
           tag="A submit")
    R.call(stub, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", tag="A fetch")
    R.call(stub, "s4e_fetch.py", "--ws", ws, "usage", "--job", "A", expect=None, tag="A usage")


def analyst(R, stub, ws, job, expect_run=0):
    R.call(stub, "s4f_analyst.py", "--ws", ws, "prepare", "--job", job, tag=f"analyst prepare {job}")
    R.call(stub, "s4f_analyst.py", "--ws", ws, "run", "--job", job, expect=expect_run, tag=f"analyst run {job}")


def publics(R, ws, job, stub=None, refetch=True, expect_refetch=None):
    out = []
    for f in (f"commitments_{job}.txt", f"shots_{job}.sha256"):
        out += ["--public-file", readback(R, ws, f, stub)]
    if refetch:
        R.call(stub, "s4g_referee.py", "--ws", ws, "refetch", "--job", job, "--public-file",
               os.path.join(ws, "readback", f"shots_{job}.sha256"), expect=expect_refetch, tag=f"refetch {job}")
    return out


def gate(R, stub, ws, expect=0, refetch=True):
    pf = publics(R, ws, "A", stub, refetch=refetch)
    return R.call(stub, "s4g_referee.py", "--ws", ws, "gate", *pf, expect=expect, tag="gate A")


def job_b(R, stub, ws, expect_submit=0, reaudit=False):
    rfh = rf_hex(ws)
    R.call(stub, "s4p_order.py", "--ws", ws, "release", tag="order release")
    if reaudit:                                   # guide 7.1: recommended, not required (receipt B exists)
        R.call(stub, "s4c_audit.py", "--ws", ws, "--job", "B", tag="audit B again")
    R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "B", "--confirm", "B", "--public-run-files", rfh,
           expect=expect_submit, tag="B submit")
    if expect_submit == 0:
        R.call(stub, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "B", tag="B fetch")
        R.call(stub, "s4e_fetch.py", "--ws", ws, "usage", "--job", "B", expect=None, tag="B usage")


def final(R, stub, ws, jobs=("A", "B"), expect=0, refetch=True, extra_public=None):
    R.call(stub, "s4p_order.py", "--ws", ws, "verify", expect=None, tag="order verify")
    pf = []
    for j in jobs:
        pf += publics(R, ws, j, stub, refetch=(refetch and j == "B"))
    pf += extra_public or []
    rec = R.call(stub, "s4g_referee.py", "--ws", ws, "final", *pf, expect=expect, tag="final")
    R.call(stub, "s4p_order.py", "--ws", ws, "open", expect=None, tag="order open")
    return rec
