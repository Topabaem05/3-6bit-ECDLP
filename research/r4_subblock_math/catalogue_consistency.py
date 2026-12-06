#!/usr/bin/env python3
"""R4 / Goal 7 - machine-checkable internal-consistency catalogue across README / roadmap / carbon report /
benchmarks JSONL / QASM / schedule JSON / pillar code / workbench HTML (all read as DATA; nothing from original/ is
executed or imported).

Computes: QASM line/op counts, CZ count and CZ-only ASAP depth (overall and per stage), if-block contents;
schedule sums; JSONL vs roadmap fields; ratios behind "28.2x" and "-75.2%"; which tools each pillar file
actually imports/calls vs the tools named in the docs; differences between shipped pillar files and the
copies embedded in the workbench HTML; presence/absence of artefacts the docs refer to.
Run: .venv/bin/python -I catalogue_consistency.py     (writes out/catalogue.json)
"""
from __future__ import annotations

import ast
import difflib
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
ORIG = HERE.parent.parent / "original" / "shor_ecdlp_m1_m9_carbon_verified"


def read(rel):
    return (ORIG / rel).read_text(encoding="utf-8")


def qasm_stats():
    txt = read("quantum_circuits_and_decoders/heron_r2_gate_exact_ef7_d7.qasm")
    lines = txt.split("\n")
    res = {"wc_l_newlines": txt.count("\n"), "ends_with_newline": txt.endswith("\n")}
    ops = {}
    qubits = set()
    depth = {}  # CZ-only ASAP layering per physical qubit
    stage, stage_cz, stage_depth_start = None, {}, {}
    in_if, if_blocks, if_contents = False, 0, {}
    cz_edges = {}
    for ln in lines:
        s = ln.strip()
        if s.startswith("// === Stage"):
            m = re.search(r"Stage (\w+\[\d\])", s)
            stage = m.group(1)
            stage_cz[stage] = 0
            stage_depth_start[stage] = max(depth.values()) if depth else 0
            continue
        if not s or s.startswith("//") or s.startswith("OPENQASM") or s.startswith("include") or s.startswith("bit"):
            continue
        if s.startswith("if"):
            in_if, if_blocks = True, if_blocks + 1
            continue
        if s == "}":
            in_if = False
            continue
        op = re.match(r"([a-z_]+)", s).group(1)
        qs = [int(q) for q in re.findall(r"\$(\d+)", s)]
        qubits.update(qs)
        ops[op] = ops.get(op, 0) + 1
        if in_if:
            if_contents[op] = if_contents.get(op, 0) + 1
        if op == "cz":
            a, b = qs
            cz_edges[tuple(sorted(qs))] = cz_edges.get(tuple(sorted(qs)), 0) + 1
            L = max(depth.get(a, 0), depth.get(b, 0)) + 1
            depth[a] = depth[b] = L
            if stage:
                stage_cz[stage] += 1
    res["op_counts"] = ops
    res["physical_qubits"] = sorted(qubits)
    res["cz_total"] = ops.get("cz", 0)
    res["cz_edges"] = {f"{a}-{b}": n for (a, b), n in sorted(cz_edges.items())}
    res["cz_only_asap_depth"] = max(depth.values())
    res["if_blocks"] = if_blocks
    res["ops_inside_if_blocks"] = if_contents
    res["cz_per_stage"] = stage_cz
    res["reset_ops"] = ops.get("reset", 0)
    res["header_Q"] = [l for l in lines[:6] if "Q=" in l]
    res["condition_syntax_samples"] = sorted({re.sub(r"\[\d\]", "[i]", l.strip()) for l in lines if l.strip().startswith("if")})
    return res


def schedule_stats():
    js = json.loads(read("quantum_circuits_and_decoders/open_plan_600s_campaign_schedule.json"))
    return {"jobs": len(js), "sum_pubs": sum(j["pubs"] for j in js), "sum_shots": sum(j["shots"] for j in js),
            "sum_qpu_sec": round(sum(j["qpu_sec"] for j in js), 2),
            "job04_stage_label": next(j["stage"] for j in js if j["id"] == "JOB-04"),
            "shots_per_pub": {j["id"]: (j["shots"] / j["pubs"] if j["pubs"] else None) for j in js},
            "sec_per_kshot": {j["id"]: (round(1000 * j["qpu_sec"] / j["shots"], 3) if j["shots"] else None) for j in js}}


def jsonl_rows():
    return [json.loads(l) for l in read("benchmarks/m1_to_m9_verified_benchmarks.jsonl").splitlines() if l.strip()]


def imports_and_calls(rel):
    src = read(rel)
    tree = ast.parse(src)
    imps = set()
    defs, calls = set(), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imps.update(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom):
            imps.add(n.module)
        elif isinstance(n, ast.FunctionDef):
            defs.add(n.name)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            calls.add(n.func.id)
    return {"imports": sorted(imps), "defined_but_never_called": sorted(defs - calls)}


def html_embedded_sources():
    s = read("workbench/ecdlp_quantum_lab.html")
    out = {}
    for key, rel in [("qcec_p2", "verification_pillars/pillar2_qcec_qmdd_zx.py"),
                     ("z3_p3", "verification_pillars/pillar3_z3_sat_subblocks.py"),
                     ("aer_p4", "verification_pillars/pillar4_dynamic_qiskit_aer.py"),
                     ("suite_py", "quantum_circuits_and_decoders/shor_ecdlp_research_suite_v4.py")]:
        m = re.search(key + r":\s*`(.*?)`", s, re.S)
        if not m:
            out[rel] = {"embedded_found": False}
            continue
        emb = m.group(1)
        shipped = read(rel)
        out[rel] = {"embedded_found": True,
                    "similarity_ratio_vs_shipped": round(difflib.SequenceMatcher(None, emb, shipped).ratio(), 3),
                    "embedded_imports": sorted(set(re.findall(r"^\s*(?:from|import)\s+([\w\.]+)", emb, re.M))),
                    "shipped_imports": sorted(set(re.findall(r"^\s*(?:from|import)\s+([\w\.]+)", shipped, re.M)))}
    return out


def grep_presence():
    files = {p.relative_to(ORIG).as_posix(): p.read_text(encoding="utf-8", errors="replace")
             for p in ORIG.rglob("*") if p.is_file()}
    code = {k: v for k, v in files.items() if k.endswith((".py", ".cpp", ".zig"))}
    def anywhere_in_code(pat):
        return sorted(k for k, v in code.items() if re.search(pat, v))
    return {
        "code_files_mentioning_616_clauses": anywhere_in_code(r"\b616\b"),
        "code_files_with_peres_cz_lower_bound": anywhere_in_code(r"(?i)peres.*(cz|unsat)"),
        "code_files_with_fault_injection_cpp_zig": sorted(k for k in code if k.endswith((".cpp", ".zig")) and re.search(r"(?i)fault|inject|FI-", code[k])),
        "code_files_with_timing_cpp_zig": sorted(k for k in code if k.endswith((".cpp", ".zig")) and re.search(r"chrono|Timer|nanoTimestamp|clock", code[k])),
        "code_files_defining_F11_F13_adder_gate_lists": anywhere_in_code(r"(?m)^\s*F_?1[13]\w*ADD\w*\s*="),
        "pillar1_docstring_mentions_F11_F13_adders": bool(re.search(r"F_11/F_13 Adders", code["verification_pillars/pillar1_exhaustive_audit.py"])),
        "code_files_with_EF7_10point_oracles": anywhere_in_code(r"P7_ORACLES|P7_EXACT"),
        "code_files_with_LLL_3D_or_M5_M7": anywhere_in_code(r"(?i)lll_3d|verify_m7|verify_m5|verify_m6|p\s*=\s*251"),
        "code_files_with_F127_inversion": anywhere_in_code(r"\b127\b"),
        "pillar1_py_checks": sorted(set(re.findall(r"def (verify_\w+)", code["verification_pillars/pillar1_exhaustive_audit.py"]))),
        "pillar2_oracles_present": sorted(set(re.findall(r"^\s*(\d+):\s*\[", code["verification_pillars/pillar2_qcec_qmdd_zx.py"], re.M))),
        "suite_v4_functions": sorted(set(re.findall(r"def (\w+)", code["quantum_circuits_and_decoders/shor_ecdlp_research_suite_v4.py"]))),
    }


def main():
    res = {}
    res["qasm"] = qasm_stats()
    res["qasm_claims"] = {"roadmap_lines": 15953, "M4_cz": 145, "M4_depth_2q": 88, "M2_cz": 673, "M2_depth_2q": 615,
                          "M2_mcm_jsonl": 7, "M4_mcm_jsonl": 8}
    res["ratios"] = {"2478/88 (workbench litMinDepth p=7 / M4 depth)": round(2478 / 88, 3),
                     "615/88 (M2 depth / M4 depth)": round(615 / 88, 3),
                     "1-615/2478 (claimed -75.2%)": round(1 - 615 / 2478, 4),
                     "673/145": round(673 / 145, 3)}
    res["schedule"] = schedule_stats()
    res["schedule_claims"] = {"pubs": 456, "shots": 477184, "qpu_sec": 600.00, "jobs": "10+1"}
    res["jsonl"] = jsonl_rows()
    res["pillar_tools"] = {rel: imports_and_calls(rel) for rel in [
        "verification_pillars/pillar1_exhaustive_audit.py", "verification_pillars/pillar2_qcec_qmdd_zx.py",
        "verification_pillars/pillar3_z3_sat_subblocks.py", "verification_pillars/pillar4_dynamic_qiskit_aer.py",
        "quantum_circuits_and_decoders/shor_ecdlp_research_suite_v4.py"]}
    res["html_vs_shipped"] = html_embedded_sources()
    res["presence"] = grep_presence()
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "catalogue.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
