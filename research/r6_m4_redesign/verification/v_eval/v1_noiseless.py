"""v1_noiseless.py -- criterion C (independent): every exported OpenQASM 3 file, noiseless, vs the ideal distribution.

Path: qiskit.qasm3.loads -> vlib.load_qasm (own walker, own local-qubit map) -> vlib.sv_branches (own branch state-vector
simulator) -> 256 records -> P(u, v); compared with (i) vlib.fejer_joint (own formula) and (ii) W2 decoder.ideal_joint.
Structural checks per file: 5 qubits, native gates only (rz, sx, x, cz + measure + if), CZ only on layout edges,
measurement only on the control qubit, record bookkeeping strict (no weight on unused bits).
Blinding checks for the W5 campaign files: no comment line mentions Q coordinates, d, k or a CZ count; KAT files vs targets.
Negative controls: wrong key ideal, one CZ deleted, MSB-first readout, ca/cb swapped.
Files: W5 qasm/primary_m44 (12), qasm/backup_m43 (12), W4 circuits/qasm3 (178).
Output: out/v1_noiseless.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v1_noiseless.py
"""
import glob
import json
import os
import re
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w2_decoder")
import vlib as V  # noqa: E402
import decoder as D  # noqa: E402

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
EDGES = {"T5": {(0, 1), (1, 2), (1, 3), (3, 4)}, "path5": {(0, 1), (1, 2), (2, 3), (3, 4)}}
CTRL = {"T5": 1, "path5": 2}
sealed = json.load(open(os.path.join(R6, "w5_campaign/referee_sealed/sealed_manifest.json")))


def key_of_w5(setname, fid):
    f = sealed["files"][f"{setname}/{fid}"]
    return f["key"]


def check(path, layout, ma, mb, d):
    ops, phys, qc = V.load_qasm(path)
    bad = []
    if layout == "T5" and phys != [2, 3, 4, 16, 23]:
        bad.append(f"phys {phys}")
    ncz = 0

    def walk(seq, inside=False):
        nonlocal ncz
        for o in seq:
            if o[0] == "cz":
                ncz += 1
                if tuple(sorted(o[1:3])) not in EDGES[layout]:
                    bad.append(f"cz off-edge {o}")
            elif o[0] == "meas":
                if o[1] != CTRL[layout]:
                    bad.append(f"measure on {o[1]}")
            elif o[0] == "if":
                walk(o[2], True)
            elif o[0] not in ("rz", "sx", "x"):
                bad.append(f"gate {o[0]}")
    walk(ops)
    p = V.sv_branches(ops)
    P = V.rec_to_uv(p, ma, mb, tol=1e-12)
    t_own = V.tvd(P, V.fejer_joint(d, ma, mb))
    t_w2 = V.tvd(P, D.ideal_joint(d, ma, mb))
    return dict(file=os.path.relpath(path, R6), layout=layout, ma=ma, mb=mb, d=d, cz=ncz, n_ops=len(ops),
                tvd_own_fejer=t_own, tvd_w2_ideal=t_w2, total_prob=float(p.sum()), structural_problems=bad), ops, P


t0 = time.time()
rows = []
ops_by = {}
# W5 campaign files
for setname, (ma, mb) in (("primary_m44", (4, 4)), ("backup_m43", (4, 3))):
    for path in sorted(glob.glob(os.path.join(R6, "w5_campaign/qasm", setname, "*.qasm"))):
        fid = os.path.basename(path)[:-5]
        d = key_of_w5(setname, fid)
        r, ops, P = check(path, "T5", ma, mb, d)
        r["set"] = setname
        r["id"] = fid
        txt = open(path).read()
        comments = "\n".join(l for l in txt.splitlines() if l.lstrip().startswith("//"))
        Qs = {tuple(v["Q"]) for v in sealed["targets"].values()}
        leak = []
        for (x, y) in Qs:
            if re.search(rf"\(\s*{x}\s*,\s*{y}\s*\)", comments.replace("G = (1,3)", "")):
                leak.append(f"Q{(x, y)}")
        if re.search(r"\b(d|k|key)\s*=\s*\d", comments):
            leak.append("d/k=")
        if re.search(r"\bcz\b.*\d{3}", comments, re.I):
            leak.append("cz count")
        r["header_leak"] = leak
        rows.append(r)
        ops_by[(setname, fid)] = ops
# W4 exported files
for path in sorted(glob.glob(os.path.join(R6, "w4_eval/circuits/qasm3", "*.qasm"))):
    m = re.match(r"(.+)_(T5|path5)_m(\d)(\d)_d(\d+)\.qasm", os.path.basename(path))
    pol, lay, ma, mb, d = m.group(1), m.group(2), int(m.group(3)), int(m.group(4)), int(m.group(5))
    r, ops, P = check(path, lay, ma, mb, d)
    r["set"] = "w4_" + pol
    rows.append(r)
    ops_by[("w4", pol, lay, ma, mb, d)] = ops


# W5 primary vs W4 H-direct T5 (4,4) same key; KAT vs target of the same key
def same(a, b):
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x[0] != y[0] or len(x) != len(y):
            return False
        if x[0] == "rz":
            if x[1] != y[1] or abs((x[2] - y[2] + np.pi) % (2 * np.pi) - np.pi) > 1e-12:
                return False
        elif x[0] == "if":
            if x[1] != y[1] or not same(x[2], y[2]):
                return False
        elif x != y:
            return False
    return True


cross = {}
for kk, ops in ops_by.items():
    if len(kk) != 2 or kk[0] != "primary_m44":
        continue
    setname, fid = kk
    d = key_of_w5(setname, fid)
    cross[fid] = dict(d=d, equals_w4_Hdirect=same(ops, ops_by[("w4", "H-direct", "T5", 4, 4, d)]))
for kid in ("K01", "K02"):
    k = key_of_w5("primary_m44", kid)
    tid = [t for t, v in sealed["targets"].items() if v["d"] == k][0]
    cross[kid]["identical_to_target"] = tid if same(ops_by[("primary_m44", kid)], ops_by[("primary_m44", tid)]) else None

# negative controls on one file (T02)
ops = ops_by[("primary_m44", "T02")]
d = key_of_w5("primary_m44", "T02")
P = V.rec_to_uv(V.sv_branches(ops), 4, 4)
neg = {}
neg["wrong_key_ideal(d+1)"] = V.tvd(P, V.fejer_joint(d % 10 + 1, 4, 4))
i = next(j for j, o in enumerate(ops) if o[0] == "cz")
neg["first_cz_deleted"] = V.tvd(V.rec_to_uv(V.sv_branches(ops[:i] + ops[i + 1:]), 4, 4), V.fejer_joint(d, 4, 4))
Pm = P.reshape(16, 16)
rev = [int(f"{x:04b}"[::-1], 2) for x in range(16)]
neg["msb_first_readout"] = V.tvd(Pm[rev][:, rev], V.fejer_joint(d, 4, 4))
neg["ca_cb_swapped"] = V.tvd(Pm.T, V.fejer_joint(d, 4, 4))
neg["ca_cb_swapped_vs_inverse_key"] = V.tvd(Pm.T, V.fejer_joint(pow(d, -1, 11), 4, 4))

w5 = [r for r in rows if r["set"] in ("primary_m44", "backup_m43")]
w4 = [r for r in rows if r["set"].startswith("w4_")]
summ = dict(
    n_w5=len(w5), n_w4=len(w4),
    w5_max_tvd_own=max(r["tvd_own_fejer"] for r in w5), w5_max_tvd_w2=max(r["tvd_w2_ideal"] for r in w5),
    w4_max_tvd_own=max(r["tvd_own_fejer"] for r in w4), w4_max_tvd_w2=max(r["tvd_w2_ideal"] for r in w4),
    n_structural_problems=sum(len(r["structural_problems"]) for r in rows),
    n_header_leaks=sum(len(r.get("header_leak", [])) for r in w5),
    w5_primary_equals_w4=all(v.get("equals_w4_Hdirect", True) for v in cross.values()),
    kat_identical=[cross["K01"].get("identical_to_target"), cross["K02"].get("identical_to_target")],
    primary_cz=sorted({r["cz"] for r in w5 if r["set"] == "primary_m44"}),
    pass_C=all(r["tvd_own_fejer"] <= 1e-12 and r["tvd_w2_ideal"] <= 1e-12 and not r["structural_problems"] for r in rows),
    negative_controls=neg, seconds=time.time() - t0)
json.dump(dict(summary=summ, cross=cross, rows=rows), open(os.path.join(HERE, "out", "v1_noiseless.json"), "w"), indent=1)
print(json.dumps(summ, indent=1))
