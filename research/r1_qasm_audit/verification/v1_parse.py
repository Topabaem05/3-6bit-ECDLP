"""V1 (independent check of R1-G1 and op counts).

* original text -> qiskit.qasm3.loads must fail (record message)
* line-based patch (different method from r1's regex): only lines starting with 'if (' that
  contain '== 1)' -> '== true)'; count; check there is no other '== 1' anywhere; check the
  patched text loads
* op counts from the qiskit object AND from plain text counting (two paths)
* saves the flattened instruction list (local qubits: 0=$3,1=$2,2=$4,3=$16,4=$23) to
  flat_items.json for the other v*-scripts
"""
import collections
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402
from qiskit import qasm3  # noqa: E402

out = {}
src = open(V.ORIG_QASM, encoding="utf-8").read()
out["n_lines_newlines"] = src.count("\n")
out["n_lines_splitlines"] = len(src.splitlines())
out["ends_with_newline"] = src.endswith("\n")
try:
    qasm3.loads(src)
    out["original_loads"] = True
except Exception as e:  # noqa: BLE001
    out["original_loads"] = False
    out["original_error"] = f"{type(e).__name__}: {str(e)[:300]}"

txt, nrep, changed = V.patched_text()
out["n_replaced"] = nrep
out["changed_lines_first5"] = changed[:5]
out["n_if_heads_total"] = sum(1 for ln in src.splitlines() if ln.strip().startswith("if"))
out["other_eq1_occurrences_outside_if_heads"] = sum(
    1 for ln in src.splitlines() if "== 1" in ln and not ln.strip().startswith("if ("))
diff = [i for i, (a, b) in enumerate(zip(src.split("\n"), txt.split("\n"))) if a != b]
out["n_lines_differing_after_patch"] = len(diff)
t0 = time.time()
qc = qasm3.loads(txt)
out["patched_loads"] = True
out["load_seconds"] = round(time.time() - t0, 1)
out["qiskit_num_qubits"] = qc.num_qubits
out["qiskit_num_clbits"] = qc.num_clbits

# --- counts, path A: plain text
cnt_txt = collections.Counter()
for ln in src.splitlines():
    s = ln.strip()
    m = re.match(r"^(rz|sx|x|cz|measure|if)\b", s)
    if m:
        cnt_txt[m.group(1)] += 1
out["text_counts"] = dict(cnt_txt)
phys = sorted({int(q) for q in re.findall(r"\$(\d+)", src)})
out["physical_qubits_in_text"] = phys

# --- counts, path B: qiskit object (recursing into if bodies)
items = V.flatten(qc)
cnt_q = collections.Counter()
inside = collections.Counter()
for it in items:
    if it[0] == "u":
        cnt_q[it[1]] += 1
    elif it[0] == "m":
        cnt_q["measure"] += 1
    else:
        cnt_q["if"] += 1
        for b in it[2]:
            cnt_q[b[1]] += 1
            inside[b[1]] += 1
out["qiskit_counts_incl_if_bodies"] = dict(cnt_q)
out["ops_inside_if_bodies"] = dict(inside)
out["text_and_qiskit_counts_agree"] = all(cnt_txt[k] == cnt_q[k] for k in set(cnt_txt) | set(cnt_q))
out["measured_qubits_phys"] = sorted({V.PHYS_OF_LOCAL[it[1]] for it in items if it[0] == "m"})
out["measure_targets"] = [it[2] for it in items if it[0] == "m"]

json.dump(items, open(os.path.join(V.HERE, "flat_items.json"), "w"))
print(json.dumps(out, indent=1, ensure_ascii=False))
json.dump(out, open(os.path.join(V.HERE, "out_v1_parse.json"), "w"), indent=1, ensure_ascii=False)
