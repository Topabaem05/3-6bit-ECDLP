"""Goal 1: parsing audit of the original OpenQASM 3 file.

- confirm qiskit.qasm3.loads fails on the original text
- apply the minimal patch: in if-conditions only, `== 1)` -> `== true)`
- confirm the patched file loads, count replacements, and check that the patch is the
  only change (diff restricted to those lines)
- write a 5-qubit remapped copy ($2,$3,$4,$16,$23 -> $0..$4) for simulation
- cross-check op counts: own parser vs. qiskit-loaded circuit
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r1lib as L  # noqa: E402

import qiskit  # noqa: E402
from qiskit import qasm3  # noqa: E402

out = {}
src = open(L.ORIG_QASM, encoding="utf-8").read()
out["orig_bytes"] = len(src.encode("utf-8"))
out["orig_newline_count_wc_l"] = src.count("\n")
out["orig_ends_with_newline"] = src.endswith("\n")

# 1) original load
try:
    qasm3.loads(src)
    out["orig_loads"] = True
    out["orig_error"] = None
except Exception as e:  # noqa: BLE001
    out["orig_loads"] = False
    out["orig_error_type"] = type(e).__name__
    out["orig_error"] = str(e)[:400]

# 2) minimal patch, only inside `if (...)` heads
pat = re.compile(r"^(\s*if\s*\(\s*(?:ca|cb)\[\d\]\s*==\s*)1(\s*\)\s*\{\s*)$", re.M)
patched, nrep = pat.subn(r"\1true\2", src)
out["n_if_conditions_total"] = len(re.findall(r"^\s*if\s*\(", src, re.M))
out["n_replacements"] = nrep
orig_lines, new_lines = src.split("\n"), patched.split("\n")
assert len(orig_lines) == len(new_lines)
changed = [i + 1 for i, (a, b) in enumerate(zip(orig_lines, new_lines)) if a != b]
out["changed_line_numbers"] = changed
out["all_changed_lines_are_if_heads"] = all(orig_lines[i - 1].lstrip().startswith("if (") for i in changed)

os.makedirs(L.PATCH_DIR, exist_ok=True)
with open(L.PATCHED_QASM, "w", encoding="utf-8") as fh:
    fh.write(patched)

try:
    qc24 = qasm3.loads(patched)
    out["patched_loads"] = True
    out["patched_num_qubits_qiskit"] = qc24.num_qubits
    out["patched_num_clbits"] = qc24.num_clbits
    out["patched_count_ops_toplevel"] = {k: int(v) for k, v in qc24.count_ops().items()}
except Exception as e:  # noqa: BLE001
    out["patched_loads"] = False
    out["patched_error"] = str(e)[:400]

# 3) 5-qubit remap of the patched text (only `$N` physical-qubit tokens are renamed)
remap = {"$" + str(p): "$" + str(i) for i, p in enumerate(L.PHYS)}
patched5 = re.sub(r"\$(\d+)", lambda m: remap["$" + m.group(1)], patched)
with open(L.PATCHED_5Q_QASM, "w", encoding="utf-8") as fh:
    fh.write(patched5)
qc5 = qasm3.loads(patched5)
out["remap"] = remap
out["remap5_num_qubits"] = qc5.num_qubits

# 4) own-parser op counts (recursing into if-blocks)
ops, stages = L.parse_qasm(L.ORIG_QASM)
cnt = {}
n_if_ops = {}


def walk(seq, inside=False):
    for op in seq:
        if op[0] == "if":
            cnt["if"] = cnt.get("if", 0) + 1
            walk(op[2], True)
        else:
            cnt[op[0]] = cnt.get(op[0], 0) + 1
            if inside:
                n_if_ops[op[0]] = n_if_ops.get(op[0], 0) + 1


walk(ops)
out["own_parser_counts_incl_if_bodies"] = cnt
out["own_parser_ops_inside_if_bodies"] = n_if_ops
out["n_stages"] = len(stages)
out["stages"] = [dict(reg=s["reg"], i=s["i"], label=s["label"], point=s["point"], line=s["line"]) for s in stages]
used = sorted({q for op in ops if op[0] != "if" for q in op[1:2] + (op[2:3] if op[0] == "cz" else ())})
out["physical_qubits_used"] = [L.PHYS[i] for i in used]


# qiskit count incl. if bodies
def qk_counts(circ):
    c = {}
    for inst in circ.data:
        name = inst.operation.name
        c[name] = c.get(name, 0) + 1
        if name == "if_else":
            for blk in inst.operation.blocks:
                if blk is None:
                    continue
                for k, v in qk_counts(blk).items():
                    c[k] = c.get(k, 0) + v
    return c


out["qiskit_counts_incl_if_bodies"] = qk_counts(qc5)
agree = all(out["qiskit_counts_incl_if_bodies"].get(k, 0) == v for k, v in cnt.items() if k != "if")
agree = agree and out["qiskit_counts_incl_if_bodies"].get("if_else", 0) == cnt.get("if", 0)
out["own_vs_qiskit_counts_agree"] = bool(agree)
out["qiskit_version"] = qiskit.__version__

print(json.dumps(out, indent=1, ensure_ascii=False))
with open(os.path.join(L.HERE, "out_s1_parse.json"), "w") as fh:
    json.dump(out, fh, indent=1, ensure_ascii=False)
