#!/usr/bin/env python3
"""Independent checks of R4-03 (616-clause claim), R4-20 (tools actually used) and the HTML-embedded z3 stub.

All original files are read as DATA (text / ast.parse); nothing from original/ is imported or executed.
(1) AST imports + call graph of the shipped pillar .py files (is dpll_sat ever called?).
(2) Re-count the CNF clauses that the workbench JS `verifySubblockViaSatMiter` would generate for the four
    miters run in `runCarbonPillar3SatSmt` (F11 12G, F13 16G, F13 17G, E(F_7) P_1 oracle), using the JS
    encoding rules re-implemented here (X:2, CX:4, CCX:3+4, C3X:4+4, spec rows, out-of-domain rows, miter 4n+1).
(3) The HTML-embedded "pillar3_z3_sat_subblocks.py" stub uses 4-bit z3 BitVecs for x*y % 11. Re-written here
    with identical z3 expressions to test whether that encoding can verify the (correct) 12G circuit, next to a
    corrected encoding (zero-extended to 8 bits, URem).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v_package_text_checks.py   (writes v_package_text_checks.json)
"""
from __future__ import annotations
import ast, json, pathlib, re

HERE = pathlib.Path(__file__).resolve().parent
ORIG = pathlib.Path("/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified")


def imports_and_calls(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imps = set()
    calls = {}
    defs = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imps |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            imps.add(n.module)
        elif isinstance(n, ast.FunctionDef):
            defs.add(n.name)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            calls[n.func.id] = calls.get(n.func.id, 0) + 1
    return {"imports": sorted(imps), "defined_functions": sorted(defs),
            "defined_but_never_called": sorted(d for d in defs if calls.get(d, 0) == 0 and d not in ("main",))}


def js_array(html, name):
    m = re.search(r"const " + name + r" = (\[.*?\]);", html, re.S)
    return json.loads(m.group(1))


def clause_count(nq, gates, domain_max):
    c = 0
    for g in gates:
        c += {"X": 2, "CX": 4, "CCX": 7, "C3X": 8}[g[0]]
    for x in range(1 << nq):
        c += 1 if x >= domain_max else nq
    c += 4 * nq + 1
    return c


def main():
    res = {}
    vp = ORIG / "verification_pillars"
    res["shipped_imports"] = {p.name: imports_and_calls(p) for p in sorted(vp.glob("*.py"))}
    res["shipped_imports"]["shor_ecdlp_research_suite_v4.py"] = imports_and_calls(
        ORIG / "quantum_circuits_and_decoders/shor_ecdlp_research_suite_v4.py")

    html = (ORIG / "workbench/ecdlp_quantum_lab.html").read_text(encoding="utf-8")
    F11 = js_array(html, "F11_INV_12G")
    F13_16 = js_array(html, "F13_INV_16G")
    F13_17 = js_array(html, "F13_INV_4CCX")
    m = re.search(r"const P1 = (\[.*?\]);", html, re.S)
    P1 = json.loads(m.group(1))
    cc = {"F11_12G": clause_count(4, F11, 11), "F13_16G": clause_count(4, F13_16, 13),
          "F13_17G": clause_count(4, F13_17, 13), "EF7_P1_oracle": clause_count(5, P1, 22)}
    cc["total"] = sum(cc.values())
    res["html_pillar3_miter_clause_counts"] = cc
    res["html_pillar3_note"] = ("the four miters are equivalence checks of GIVEN circuits against their specs; "
                                "none encodes a Peres <=4-CZ (or any gate-count lower-bound) query")
    res["peres_in_html_pillar3_miters"] = any(g[0] == "PERES" for g in F11 + F13_16 + F13_17 + P1)

    # (3) z3 stub semantics
    try:
        from z3 import BitVec, Solver, And, Or, ULT, ZeroExt, URem, unsat, sat

        def stub_check(gates, faithful_stub=True):
            s = Solver()
            x = BitVec("x", 4)
            w = [((x >> i) & 1) for i in range(4)]
            for g in gates:
                if g[0] == "X": w[g[1]] = w[g[1]] ^ 1
                elif g[0] == "CX": w[g[2]] = w[g[2]] ^ w[g[1]]
                elif g[0] == "CCX": w[g[3]] = w[g[3]] ^ (w[g[1]] & w[g[2]])
            y = (w[0]) | (w[1] << 1) | (w[2] << 2) | (w[3] << 3)
            s.add(ULT(x, 11))
            if faithful_stub:   # exactly the stub's expressions: 4-bit product, z3 '%' on 4-bit BitVec
                s.add(Or(And(x == 0, y != 0), And(x != 0, (x * y) % 11 != 1)))
            else:               # corrected: 8-bit unsigned arithmetic
                X8, Y8 = ZeroExt(4, x), ZeroExt(4, y)
                s.add(Or(And(x == 0, y != 0), And(x != 0, URem(X8 * Y8, 11) != 1)))
            r = s.check()
            return {"result": str(r), "counterexample_x": (s.model()[x].as_long() if r == sat else None)}

        wrong = [list(g) for g in F11]
        wrong[2] = ["CCX", 1, 2, 0]   # deliberately broken circuit
        res["z3_stub"] = {
            "stub_encoding_on_correct_12G": stub_check(F11, True),
            "corrected_encoding_on_correct_12G": stub_check(F11, False),
            "stub_encoding_on_broken_circuit": stub_check(wrong, True),
            "corrected_encoding_on_broken_circuit": stub_check(wrong, False),
        }
    except Exception as e:  # pragma: no cover
        res["z3_stub"] = {"error": repr(e)}

    # C++/Zig: any timing / fault-injection code?
    for f in ("pillar1_bitsliced_verifier.cpp", "pillar1_bitsliced_verifier.zig"):
        t = (vp / f).read_text(encoding="utf-8")
        res[f] = {"lines": t.count("\n"), "timing_tokens": len(re.findall(r"chrono|clock|std\.time|Timer|nanoTimestamp", t)),
                  "fault_injection_tokens": len(re.findall(r"(?i)fault|inject", t))}
    # pillar code vs. what README says the pillars use
    res["readme_named_tools_present_in_shipped_imports"] = {
        tool: any(any(tool in i for i in v["imports"]) for v in res["shipped_imports"].values())
        for tool in ("mqt", "qiskit", "z3", "pysat", "pyzx")}
    (HERE / "v_package_text_checks.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
