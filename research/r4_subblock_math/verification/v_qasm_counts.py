#!/usr/bin/env python3
"""Independent QASM audit (separate code path from catalogue_consistency.py).

Two methods:
  (1) a hand-written line parser that counts ops, CZ per stage, and computes ASAP depths
      (CZ-only depth, and 2-qubit depth where every op incl. 1q gates/measure/if-blocks occupies its qubits);
  (2) Qiskit: load a PATCHED copy (if-conditions `== 1` -> `== true`, needed because qiskit.qasm3.loads rejects
      `bit == const int`), then count_ops() and depth(filter 2q).  The original file is never modified.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v_qasm_counts.py   (writes v_qasm_counts.json)
"""
from __future__ import annotations
import json, pathlib, re
from collections import Counter, defaultdict

HERE = pathlib.Path(__file__).resolve().parent
QASM = pathlib.Path("/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified/"
                    "quantum_circuits_and_decoders/heron_r2_gate_exact_ef7_d7.qasm")


def parse(text):
    ops = []          # (name, qubits tuple, stage, in_if)
    stage = None
    in_if = False
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        m = re.match(r"// === Stage (\w+\[\d\]): Controlled \+(P_\d+) \((\d),(\d)\) ===", s)
        if m:
            stage = f"{m.group(1)} +{m.group(2)}({m.group(3)},{m.group(4)})"
            continue
        if s.startswith("//") or s.startswith("OPENQASM") or s.startswith("include") or s.startswith("bit["):
            continue
        if s.startswith("if ("):
            in_if = True
            ops.append(("if_open", (3,), stage, True))
            continue
        if s == "}":
            in_if = False
            continue
        m = re.match(r"(\w+)(\([^)]*\))?\s+(.*);$", s)
        if not m:
            raise ValueError(f"unparsed: {s}")
        name = m.group(1)
        qs = tuple(int(q) for q in re.findall(r"\$(\d+)", m.group(3)))
        ops.append((name, qs, stage, in_if))
    return ops


def asap_depth(ops, count_pred, occupy_pred):
    level = defaultdict(int)
    depth = 0
    for name, qs, _, _ in ops:
        if not occupy_pred(name, qs):
            continue
        l = max(level[q] for q in qs)
        if count_pred(name, qs):
            l += 1
        for q in qs:
            level[q] = l
        depth = max(depth, l)
    return depth


def main():
    text = QASM.read_text(encoding="utf-8")
    ops = parse(text)
    real = [o for o in ops if o[0] != "if_open"]
    cnt = Counter(o[0] for o in real)
    qubits = sorted({q for o in real for q in o[1]})
    cz_per_stage = Counter(o[2] for o in real if o[0] == "cz")
    if_contents = Counter(o[0] for o in real if o[3])
    cz_pairs = Counter(tuple(sorted(o[1])) for o in real if o[0] == "cz")
    res = {
        "n_lines_wc": text.count("\n"),
        "op_counts": dict(cnt),
        "qubits": qubits,
        "cz_per_stage": dict(cz_per_stage),
        "cz_pairs": {f"{a}-{b}": n for (a, b), n in cz_pairs.items()},
        "if_blocks": sum(1 for o in ops if o[0] == "if_open"),
        "ops_inside_if": dict(if_contents),
        # CZ-only depth: only CZs occupy/advance (1q gates ignored)
        "cz_only_depth": asap_depth(real, lambda n, q: n == "cz", lambda n, q: n == "cz"),
        # 2q-depth with all ops occupying their qubits (Qiskit-like depth(filter=2q) semantics)
        "twoq_depth_all_ops_block": asap_depth(real, lambda n, q: len(q) == 2, lambda n, q: True),
    }
    # Qiskit cross-check on a patched in-memory copy
    try:
        from qiskit import qasm3
        patched = re.sub(r"if \((\w+\[\d\]) == 1\)", r"if (\1 == true)", text)
        qc = qasm3.loads(patched)
        res["qiskit"] = {
            "num_qubits_loaded": qc.num_qubits,
            "count_ops": {k: int(v) for k, v in qc.count_ops().items()},
            "depth_2q": qc.depth(lambda ci: ci.operation.num_qubits == 2),
            "depth_total": qc.depth(),
            "note": "patched copy: `== 1` -> `== true` in if-conditions only",
        }
    except Exception as e:  # pragma: no cover
        res["qiskit"] = {"error": repr(e)}
    res["claims"] = {"M4_cz": 145, "M4_2q_depth": 88, "M2_cz": 673, "M2_2q_depth": 615, "lines": 15953,
                     "litMinDepth_workbench_const": 2478}
    res["ratios"] = {"2478/88": round(2478 / 88, 3), "615/88": round(615 / 88, 3), "1-615/2478": round(1 - 615 / 2478, 4),
                     "actual_cz/145": round(cnt["cz"] / 145, 2)}
    (HERE / "v_qasm_counts.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
