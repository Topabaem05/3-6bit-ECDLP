"""make_pre_probes.py -- converts the R5-R7 PRE probe circuits (sources: integrate/probe_src/ = the spec_plus echo cores of
r10_physics_closure/spec_plus/qasms/ with a control-only readout for PRE_Q23 / PRE_CPOR, PRE_ZZ unchanged) (virtual
qubit[5] q, assignment-style measurement) into the physical-qubit form of this package ($2, $3, $4, $16, $23; arrow-style
measurement), gate for gate (no gate is added, removed or reordered).
Run: PYTHONDONTWRITEBYTECODE=1 python -I -B make_pre_probes.py --source <integrate/probe_src dir>   (standard library only)
Two physical-realisability changes that do not alter the ideal law or the modelled timing: (1) `id q` -> `delay[32ns] $q`
(the QASM 3 importer lowers `id` to u(0,0,0), which the transpiler deletes at optimization_level 1 and the referee audit rejects;
`delay` is kept by the transpiler and is accepted by both audits); (2) a `barrier` after every gate (not after delays), so that sx^k and CZ pairs are not fused / cancelled by the transpiler.
Mapping q[0..4] -> $2, $3, $4, $16, $23.  Expected record: all zero (cell 0), noiseless P(cell 0) = 1."""
import argparse
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PHYS = ["$2", "$3", "$4", "$16", "$23"]


def convert(text, name):
    out = ["OPENQASM 3.0;", 'include "stdgates.inc";',
           f"// R6 campaign v4.4 calibration PRE-JOB probe {name} (spec_plus calibrated circuit, converted to physical qubits)",
           "// q[0..4] -> $2,$3,$4,$16,$23; expected record all zero (cell 0), noiseless P(cell 0) = 1; NOT part of the campaign",
           "bit[4] ca;", "bit[4] cb;"]
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith(("OPENQASM", "include", "qubit[", "bit[")):
            continue
        if s.startswith("//"):
            out.append(s)
            continue
        s = re.sub(r"(ca|cb)\[(\d+)\] = measure q\[(\d+)\];", lambda m: f"measure {PHYS[int(m.group(3))]} -> {m.group(1)}[{m.group(2)}];", s)
        s = re.sub(r"barrier q;", "barrier $2, $3, $4, $16, $23;", s)
        s = re.sub(r"^id q\[(\d+)\];", lambda m: f"delay[32ns] q[{m.group(1)}];", s)
        s = re.sub(r"q\[(\d+)\]", lambda m: PHYS[int(m.group(1))], s)
        m = re.fullmatch(r"if \((\w+\[\d+\]) == true\) \{ *x (\$\d+); *\}", s)
        if m:
            out += [f"if ({m.group(1)} == true) {{", f"  x {m.group(2)};", "}"]
            continue
        # one statement per line
        for st in [x.strip() + ";" for x in s.split(";") if x.strip()]:
            out.append(st)
    # a barrier after every gate statement (not after delays: they are the physical idle, the transpiler keeps them)
    fin = []
    for i, line in enumerate(out):
        fin.append(line)
        gate = re.fullmatch(r"(sx|x|cz) (\$[\d, $]+);", line)
        nxt = out[i + 1] if i + 1 < len(out) else ""
        if gate and not nxt.startswith("barrier") and not nxt.startswith("measure"):
            fin.append("barrier " + gate.group(2) + ";")
    return "\n".join(fin) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    a = ap.parse_args()
    for name in ("PRE_Q23", "PRE_CPOR", "PRE_ZZ"):
        with open(os.path.join(a.source, name + ".qasm"), encoding="utf-8") as fh:
            txt = convert(fh.read(), name)
        with open(os.path.join(HERE, name + ".qasm"), "w", encoding="utf-8") as fh:
            fh.write(txt)
        print(name, "written")


if __name__ == "__main__":
    main()
