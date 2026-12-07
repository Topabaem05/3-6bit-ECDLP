"""t10: pre-submission delivery audit.  The pinned w10_tools/referee/circuit_audit.audit_qasm_text (system under
test) on OpenQASM 3 texts of erroneous circuits (own mini-compiler + own emitter), compared with the own audit
decision (own noiseless law vs ideal law of the intended key, TVD > 1e-9).  Sample: every stage-error label with two
keys (rotating), the 20 law-identical circuits, all swap and bsign circuits, and the 12 correct compiles.
Writes out/t10_audit_xcheck.json."""
import importlib.util
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402
import t4_error_laws as T4  # noqa: E402

t0 = time.time()
camp = json.load(open(H.CAMPAIGN))
ap = os.path.join(H.ROOT, "w10_tools", "referee", "circuit_audit.py")
assert H.sha256_file(ap) == camp["pins"]["w10_tools/referee/circuit_audit.py"]
spec = importlib.util.spec_from_file_location("audit_pinned", ap)
AU = importlib.util.module_from_spec(spec)
spec.loader.exec_module(AU)
EL = np.load(os.path.join(H.HERE, "out", "error_laws.npz"))
LAB = list(EL["labels"])
TVI = EL["tvd_noiseless_vs_intended"]


def emit(ops):
    out = ["OPENQASM 3.0;", 'include "stdgates.inc";', "bit[4] ca;", "bit[4] cb;"]

    def em(o, ind=""):
        P = H.PHYS
        if o[0] == "rz":
            return [f"{ind}rz({float(o[2])!r}) ${P[o[1]]};"]
        if o[0] in ("sx", "x"):
            return [f"{ind}{o[0]} ${P[o[1]]};"]
        if o[0] == "cz":
            return [f"{ind}cz ${P[o[1]]}, ${P[o[2]]};"]
        if o[0] == "measure":
            return [f"{ind}measure ${P[o[1]]} -> {o[2][0]}[{o[2][1]}];"]
        if o[0] == "if":
            lines = [f"{ind}if ({o[1][0]}[{o[1][1]}] == true) {{"]
            for oo in o[2]:
                lines += em(oo, ind + "  ")
            return lines + [f"{ind}}}"]
        raise ValueError(o)
    for o in ops:
        out += em(o)
    return "\n".join(out) + "\n"


cases = []
stage_labs = [l for l in LAB if l.startswith("stage|")]
for i, lab in enumerate(stage_labs):
    for k in (1 + (i % 10), 1 + ((i + 5) % 10)):
        cases.append((lab, k))
for lab in ("stage|0|3", "stage|4|3"):
    for k in range(1, 11):
        cases.append((lab, k))
for lab in ("swap", "bsign", "correct"):
    for k in range(1, 11):
        cases.append((lab, k))
cases = sorted(set(cases))
agree = 0
alarms_prod = 0
alarms_own = 0
roundtrip = 0
for lab, k in cases:
    ops, _ = T4.build(lab, k)
    txt = emit(ops)
    roundtrip += int(len(H.parse_qasm_text(txt)) == len(ops))
    r = AU.audit_qasm_text(txt, k, tol=1e-9)
    prod_alarm = not r["ok"]
    own_alarm = bool(TVI[LAB.index(lab), k - 1] > 1e-9)
    agree += int(prod_alarm == own_alarm)
    alarms_prod += int(prod_alarm)
    alarms_own += int(own_alarm)
res = dict(circuits=len(cases), decisions_agree=agree, alarms_pinned_audit=alarms_prod, alarms_own_audit=alarms_own,
           correct_compiles_without_alarm=sum(1 for lab, k in cases if lab == "correct" and TVI[0, k - 1] <= 1e-9),
           qasm_roundtrip_ok=roundtrip, seconds=time.time() - t0)
json.dump(res, open(os.path.join(H.HERE, "out", "t10_audit_xcheck.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
