#!/usr/bin/env python3
"""R5: duration / error-budget estimate of the package's M4 QASM (heron_r2_gate_exact_ef7_d7.qasm).

Self-contained text parser (no qiskit, no code from the package). Reads the QASM read-only.
ASAP schedule per physical qubit with ASSUMED durations (scenarios below; all are assumptions,
sourced or derived as noted in sources.json).
Outputs out/qasm_timing.json.
Usage: python -I r5_qasm_timing.py [path_to_qasm]
"""
import json, re, sys, collections, math, pathlib

HERE = pathlib.Path(__file__).resolve().parent
QASM = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(
    "/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified/"
    "quantum_circuits_and_decoders/heron_r2_gate_exact_ef7_d7.qasm")

# Duration scenarios in ns. ASSUMPTIONS (see sources.json S-DUR-*):
SCEN = {
    # measure_2=520 ns is the package's own claim (consistent with IBM blog-derived ~0.5-0.7 us);
    # feed-forward ~600 ns from IBM blog 2025-11-19.
    "optimistic": dict(sx=24, x=24, cz=68, meas=520, ff=600),
    # mid-circuit measure_2 derived from blog (1.56us readout - 0.94us = ~0.62 us); ff 600 ns.
    "nominal": dict(sx=24, x=24, cz=68, meas=620, ff=600),
    # standard measure 1.66 us (IBM docs qpu-information example), ff 1.5 us, slower gates.
    "pessimistic": dict(sx=36, x=36, cz=88, meas=1660, ff=1500),
}

line_re = {
    "rz": re.compile(r"^rz\(([^)]*)\)\s+\$(\d+);$"),
    "sx": re.compile(r"^sx\s+\$(\d+);$"),
    "x": re.compile(r"^x\s+\$(\d+);$"),
    "cz": re.compile(r"^cz\s+\$(\d+),\s*\$(\d+);$"),
    "meas": re.compile(r"^measure\s+\$(\d+)\s*->\s*(\w+)\[(\d+)\];$"),
    "if": re.compile(r"^if\s*\(\s*(\w+)\[(\d+)\]\s*==\s*(\w+)\s*\)\s*\{$"),
}

def parse(text):
    ops = []  # (kind, qubits, extra)
    lines = text.split("\n")
    i = 0
    unknown = []
    while i < len(lines):
        ln = lines[i].split("//")[0].strip()
        i += 1
        if not ln or ln.startswith(("OPENQASM", "include", "bit[")):
            continue
        m = line_re["if"].match(ln)
        if m:
            body = []
            while i < len(lines):
                s = lines[i].split("//")[0].strip(); i += 1
                if s == "}":
                    break
                mm = line_re["rz"].match(s)
                if mm: body.append(("rz", (int(mm.group(2)),), mm.group(1))); continue
                mm = line_re["x"].match(s)
                if mm: body.append(("x", (int(mm.group(1)),), None)); continue
                mm = line_re["sx"].match(s)
                if mm: body.append(("sx", (int(mm.group(1)),), None)); continue
                unknown.append(s)
            ops.append(("if", tuple(sorted({q for _, qs, _ in body for q in qs})),
                        dict(reg=m.group(1), idx=int(m.group(2)), val=m.group(3), body=body)))
            continue
        for k in ("rz", "sx", "x", "cz", "meas"):
            mm = line_re[k].match(ln)
            if mm:
                if k == "rz": ops.append(("rz", (int(mm.group(2)),), mm.group(1)))
                elif k in ("sx", "x"): ops.append((k, (int(mm.group(1)),), None))
                elif k == "cz": ops.append(("cz", (int(mm.group(1)), int(mm.group(2))), None))
                else: ops.append(("meas", (int(mm.group(1)),), (mm.group(2), int(mm.group(3)))))
                break
        else:
            unknown.append(ln)
    return ops, unknown

def schedule(ops, d):
    qubits = sorted({q for _, qs, _ in ops for q in qs})
    t = {q: 0.0 for q in qubits}
    busy = {q: 0.0 for q in qubits}
    bit_ready = {}
    ff_wait_total = 0.0
    for kind, qs, ex in ops:
        if kind == "rz":
            continue  # virtual Z (frame change), 0 ns
        if kind in ("sx", "x"):
            q = qs[0]; t[q] += d[kind]; busy[q] += d[kind]
        elif kind == "cz":
            a, b = qs; s = max(t[a], t[b]); t[a] = t[b] = s + d["cz"]
            busy[a] += d["cz"]; busy[b] += d["cz"]
        elif kind == "meas":
            q = qs[0]; t[q] += d["meas"]; busy[q] += d["meas"]; bit_ready[ex] = t[q]
        elif kind == "if":
            key = (ex["reg"], ex["idx"])
            q = 3 if not qs else qs[0]
            start = max(t[q], bit_ready[key] + d["ff"])
            ff_wait_total += start - t[q]
            dur = sum(d[k] for k, _, _ in ex["body"] if k in ("x", "sx"))
            t[q] = start + dur; busy[q] += dur
    T = max(t.values())
    return T, busy, ff_wait_total

def main():
    text = QASM.read_text(encoding="utf-8")
    ops, unknown = parse(text)
    cnt = collections.Counter(k for k, _, _ in ops)
    body_cnt = collections.Counter(k for kind, _, ex in ops if kind == "if" for k, _, _ in ex["body"])
    pairs = collections.Counter(tuple(sorted(qs)) for k, qs, _ in ops if k == "cz")
    per_q_cz = collections.Counter(q for k, qs, _ in ops if k == "cz" for q in qs)
    per_q_sx = collections.Counter(qs[0] for k, qs, _ in ops if k in ("sx", "x"))
    # 2Q depth (layers of CZ, ASAP, ignoring 1Q gates)
    depth = collections.defaultdict(int)
    for k, qs, _ in ops:
        if k == "cz":
            a, b = qs; l = max(depth[a], depth[b]) + 1; depth[a] = depth[b] = l
    cz_depth = max(depth.values())
    res = {
        "qasm_path": str(QASM), "n_lines": text.count("\n"),
        "op_counts_top_level": dict(cnt), "op_counts_inside_if": dict(body_cnt),
        "cz_total": cnt["cz"], "cz_by_pair": {f"${a}-${b}": n for (a, b), n in sorted(pairs.items())},
        "cz_per_qubit": {f"${q}": n for q, n in sorted(per_q_cz.items())},
        "sx_x_per_qubit_top_level": {f"${q}": n for q, n in sorted(per_q_sx.items())},
        "cz_layer_depth_asap": cz_depth,
        "unparsed_lines": unknown[:10], "n_unparsed": len(unknown),
        "scenarios": {},
    }
    for name, d in SCEN.items():
        T, busy, ffw = schedule(ops, d)
        idle = {f"${q}": round((T - b) / 1000, 3) for q, b in busy.items()}
        res["scenarios"][name] = {
            "durations_ns_assumed": d,
            "circuit_duration_us": round(T / 1000, 3),
            "feedforward_wait_us": round(ffw / 1000, 3),
            "idle_time_us_per_qubit": idle,
        }
    # crude error budget (ASSUMPTION: independent errors; depolarizing-equivalent; no crosstalk/leakage)
    eb = {}
    for label, ecz in [("cz_err_1.6e-3(low-subgraph,HTML)", 1.6e-3), ("cz_err_2.0e-3(median,2025-26 snapshots)", 2.0e-3),
                       ("cz_err_3.35e-3(IBM 2Q-layered, 2026-12-06)", 3.347e-3)]:
        esq = 3e-4; ero = 1.08e-2
        p_gate = (1 - ecz) ** cnt["cz"] * (1 - esq) ** (cnt["sx"] + cnt["x"] + body_cnt["x"])
        p_meas = (1 - ero) ** cnt["meas"]
        out = {"gate_only": p_gate, "gate_and_readout": p_gate * p_meas}
        for sname in ("nominal", "pessimistic"):
            T = res["scenarios"][sname]["circuit_duration_us"]
            # data qubits $2,$4,$16,$23 hold the point register during the whole circuit; T2 ~130-160 us
            for T2 in (130.0, 160.0):
                idle_sum = sum(v for k, v in res["scenarios"][sname]["idle_time_us_per_qubit"].items())
                out[f"x_idle_dephasing[{sname},T2={T2:g}us]"] = p_gate * p_meas * math.exp(-idle_sum / T2)
        eb[label] = out
    res["esp_estimates_assumption_independent_errors"] = eb
    # same crude ESP for roadmap-claimed CZ counts (claims, not verified circuits)
    claimed = {"M2(roadmap 673)": 673, "M4(roadmap 145)": 145, "M3 p=13 (196)": 196, "M5 p=61 (918)": 918,
               "M6 (1301/run)": 1301, "M7 (1320/run)": 1320, "M8 (1596/run)": 1596, "M9 (1811/run)": 1811,
               "M4 actual QASM": cnt["cz"]}
    res["esp_cz_only_for_claimed_counts"] = {
        k: {"e=2.0e-3": (1 - 2.0e-3) ** n, "e=3.347e-3": (1 - 3.347e-3) ** n} for k, n in claimed.items()}
    out = HERE / "out" / "qasm_timing.json"
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps({k: res[k] for k in ("n_lines", "op_counts_top_level", "op_counts_inside_if", "cz_by_pair",
                                          "cz_per_qubit", "cz_layer_depth_asap", "n_unparsed")}, indent=1))
    for n, s in res["scenarios"].items():
        print(n, "T_circ =", s["circuit_duration_us"], "us; ff wait", s["feedforward_wait_us"], "us; idle", s["idle_time_us_per_qubit"])
    for k, v in eb.items():
        print(k, {kk: f"{vv:.3e}" for kk, vv in v.items()})
    for k, v in res["esp_cz_only_for_claimed_counts"].items():
        print(k, {kk: f"{vv:.3e}" for kk, vv in v.items()})
    print("wrote", out)

if __name__ == "__main__":
    main()
