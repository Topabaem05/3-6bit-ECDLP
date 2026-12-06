#!/usr/bin/env python3
"""V1 (independent of r3lib / qiskit): parse the ORIGINAL p=7 QASM read-only with plain text processing and
count, per stage header, CZ gates, CZ-only depth (ASAP layering on physical qubits), measurements and if-blocks.
Also re-derive the stage constants independently (own EC code) and check the header labels P_k are the
lexicographic labels of [8]G,[4]G,[2]G,[1]G and [8]Q,[4]Q,[2]Q,[1]Q for Q=(3,2).

usage: python -I v1_qasm_stage_counts.py  -> verification/out/v1_qasm.json
"""
import json
import os
import re

QASM = "/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified/quantum_circuits_and_decoders/heron_r2_gate_exact_ef7_d7.qasm"
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)

# ---- own EC arithmetic (projective-free affine, written independently)
P, A, B = 7, 2, 6


def add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    (x1, y1), (x2, y2) = p1, p2
    if x1 == x2 and (y1 + y2) % P == 0:
        return None
    if p1 == p2:
        s = (3 * x1 * x1 + A) * pow(2 * y1, P - 2, P) % P
    else:
        s = (y2 - y1) * pow((x2 - x1) % P, P - 2, P) % P
    x3 = (s * s - x1 - x2) % P
    return (x3, (s * (x1 - x3) - y1) % P)


def mult(k, pt):
    acc = None
    for _ in range(k):
        acc = add(acc, pt)
    return acc


pts = sorted((x, y) for x in range(P) for y in range(P) if (y * y - x ** 3 - A * x - B) % P == 0)
lab = {pt: i + 1 for i, pt in enumerate(pts)}
G = (1, 3)
Q_qasm = (3, 2)
expect = [("ca", mult(k, G)) for k in (8, 4, 2, 1)] + [("cb", mult(k, Q_qasm)) for k in (8, 4, 2, 1)]

stages = []
cur = None
lines = open(QASM, encoding="utf-8").read().splitlines()
hdr = re.compile(r"// === Stage (c[ab]\[\d\]): Controlled \+P_(\d+) \((\d+),(\d+)\) ===")
cz_re = re.compile(r"^\s*cz \$(\d+), \$(\d+);")
total = {"cz": 0, "measure": 0, "if": 0, "reset": 0}
level_glob = {}
lev_stage = {}
for ln in lines:
    m = hdr.search(ln)
    if m:
        cur = {"stage": m.group(1), "P_label": int(m.group(2)), "point": (int(m.group(3)), int(m.group(4))),
               "cz": 0, "measure": 0, "if_blocks": 0}
        stages.append(cur)
        lev_stage = {}
        continue
    c = cz_re.match(ln)
    if c:
        a, b = int(c.group(1)), int(c.group(2))
        total["cz"] += 1
        if cur is not None:
            cur["cz"] += 1
            lv = max(lev_stage.get(a, 0), lev_stage.get(b, 0)) + 1
            lev_stage[a] = lev_stage[b] = lv
            cur["cz_depth_within_stage"] = max(cur.get("cz_depth_within_stage", 0), lv)
        lg = max(level_glob.get(a, 0), level_glob.get(b, 0)) + 1
        level_glob[a] = level_glob[b] = lg
        continue
    if re.match(r"^\s*measure ", ln):
        total["measure"] += 1
        if cur is not None:
            cur["measure"] += 1
    if re.match(r"^\s*if \(", ln):
        total["if"] += 1
        if cur is not None:
            cur["if_blocks"] += 1
    if re.match(r"^\s*reset ", ln):
        total["reset"] += 1

checks = []
for st, (reg, pt) in zip(stages, expect):
    checks.append({"stage": st["stage"], "header_label": st["P_label"], "header_point": st["point"],
                   "expected_point": pt, "expected_lex_label": lab[pt],
                   "match": st["point"] == pt and st["P_label"] == lab[pt]})
out = {"qasm": QASM, "n_lines": len(lines), "totals": total, "cz_depth_global": max(level_glob.values()),
       "stages": stages, "sum_stage_cz": sum(s["cz"] for s in stages), "stage_constant_checks": checks,
       "all_stage_constants_match": all(c["match"] for c in checks),
       "lex_labels": {f"P_{v}": k for k, v in lab.items()},
       "multiples_of_G": {k: mult(k, G) for k in range(1, 11)}}
print(json.dumps(out, indent=1, default=str))
json.dump(out, open(os.path.join(HERE, "out", "v1_qasm.json"), "w"), indent=1, default=str)
