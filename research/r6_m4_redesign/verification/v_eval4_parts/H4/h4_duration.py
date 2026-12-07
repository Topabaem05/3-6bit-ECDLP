"""h4_duration.py -- independent ASAP duration estimate of the campaign and pre-job circuits (report-only cross-check of
the registered R5 durations; H4 itself uses the registered durations).

Own minimal OpenQASM-3 line parser (no qiskit, no producer code).  Timing (SPEC section 6, assumptions):
  base : CZ 68 ns, 1q (x, sx) 32 ns, rz virtual (0), measure 0.6 us, feed-forward 0.6 us
  slow : as base but measure 1.6 us, feed-forward 2.0 us (K-slow: plain measure instead of measure_2)
ASAP rules: a gate starts when all its qubits are free; measure q -> bit sets the bit ready time; an `if (bit) {...}`
block starts at max(bit ready + t_ff, free time of every body qubit), its body runs ASAP from there, and all body qubits
are released at the block end.  Duration = latest qubit release.

Target / KAT circuits are reported ONLY as role aggregates (min / max over the role), never per ID.
Output: out/h4_duration.json
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REG_REL = "w13_campaign_v4_1/campaign_v4_1.json"

TIMING = {"base": dict(cz=0.068, q1=0.032, meas=0.6, ff=0.6), "slow": dict(cz=0.068, q1=0.032, meas=1.6, ff=2.0)}
RE_Q = re.compile(r"\$(\d+)")
RE_IF = re.compile(r"^if\s*\(\s*(\w+)\[(\d+)\]\s*==\s*(true|1)\s*\)\s*\{\s*$")
RE_MEAS = re.compile(r"^measure\s+\$(\d+)\s*->\s*(\w+)\[(\d+)\]\s*;$")


def parse(path):
    """-> list of ops: ('g', name, qubits) | ('m', q, bit) | ('if', bit, [ops])."""
    ops, stack = [], []
    cur = ops
    for ln, raw in enumerate(open(path), 1):
        s = raw.split("//")[0].strip()
        if not s or s.startswith(("OPENQASM", "include", "bit[", "qubit")):
            continue
        m = RE_IF.match(s)
        if m:
            blk = []
            cur.append(("if", f"{m.group(1)}[{m.group(2)}]", blk))
            stack.append(cur)
            cur = blk
            continue
        if s == "}":
            cur = stack.pop()
            continue
        m = RE_MEAS.match(s)
        if m:
            cur.append(("m", int(m.group(1)), f"{m.group(2)}[{m.group(3)}]"))
            continue
        if not s.endswith(";"):
            raise ValueError(f"{path}:{ln}: unparsed line {s!r}")
        name = re.split(r"[\s(]", s, 1)[0]
        qs = [int(x) for x in RE_Q.findall(s)]
        if name not in ("rz", "sx", "x", "cz", "barrier", "delay", "id"):
            raise ValueError(f"{path}:{ln}: unknown op {name!r}")
        cur.append(("g", name, qs))
    if stack:
        raise ValueError("unbalanced braces")
    return ops


def gate_dur(name, t):
    return {"cz": t["cz"], "x": t["q1"], "sx": t["q1"], "id": t["q1"], "rz": 0.0, "barrier": 0.0}[name]


def schedule(ops, t):
    free, bit_ready = {}, {}
    counts = dict(cz=0, q1=0, meas=0, ifs=0)

    def run(seq, floor=0.0):
        for op in seq:
            if op[0] == "g":
                _, name, qs = op
                if name == "delay":
                    raise ValueError("delay not supported")
                st = max([free.get(q, 0.0) for q in qs] + [floor])
                en = st + gate_dur(name, t)
                for q in qs:
                    free[q] = en
                if name == "cz":
                    counts["cz"] += 1
                elif name in ("x", "sx", "id"):
                    counts["q1"] += 1
            elif op[0] == "m":
                _, q, b = op
                st = max(free.get(q, 0.0), floor)
                free[q] = st + t["meas"]
                bit_ready[b] = free[q]
                counts["meas"] += 1
            else:
                _, b, body = op
                counts["ifs"] += 1
                bq = sorted({q for o in body for q in _qubits(o)})
                st = max([bit_ready.get(b, 0.0) + t["ff"]] + [free.get(q, 0.0) for q in bq] + [floor])
                for q in bq:
                    free[q] = max(free.get(q, 0.0), st)
                run(body, st)
                en = max([free.get(q, st) for q in bq] + [st])
                for q in bq:
                    free[q] = en

    run(ops)
    return max(free.values()), counts


def _qubits(op):
    if op[0] == "g":
        return op[2]
    if op[0] == "m":
        return [op[1]]
    return [q for o in op[2] for q in _qubits(o)]


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    reg_path = os.path.join(ROOT, REG_REL)
    reg = json.load(open(reg_path))
    files = {}
    # pre-job circuits (registered paths + sha256 checked)
    for p in reg["calibration_prejob"]["pubs"]:
        fp = os.path.join(ROOT, p["circuit"])
        files[p["id"]] = dict(path=p["circuit"], role="prejob", sha_ok=sha(fp) == p["sha256"])
    for cid, rel in reg["calibration"]["circuits"].items():
        files[cid] = dict(path=rel, role="cal", sha_ok=None)
    roles = {}
    for j in reg["jobs"]:
        for p in j["pubs"]:
            if p["role"] in ("target", "kat", "kf"):
                roles[p["id"]] = p["role"]
    for pid, role in roles.items():
        files[pid] = dict(path=f"w8_hdirect/qasm/{pid}.qasm", role=role, sha_ok=None)
    res = {}
    for pid, f in files.items():
        ops = parse(os.path.join(ROOT, f["path"]))
        r = {}
        for tn, t in TIMING.items():
            d, c = schedule(ops, t)
            r[tn] = round(d, 4)
            r["counts"] = c
        res[pid] = dict(role=f["role"], sha_ok=f["sha_ok"], duration_us=r)
    reg_d = reg["budget"]["durations_us"]
    agg = {}
    for role in ("target", "kat", "kf"):
        xs = [v["duration_us"] for v in res.values() if v["role"] == role]
        agg[role] = dict(n=len(xs), base_min=min(x["base"] for x in xs), base_max=max(x["base"] for x in xs),
                         slow_min=min(x["slow"] for x in xs), slow_max=max(x["slow"] for x in xs),
                         cz_min=min(x["counts"]["cz"] for x in xs), cz_max=max(x["counts"]["cz"] for x in xs),
                         registered=reg_d[role])
    named = {k: v for k, v in res.items() if v["role"] in ("prejob", "cal")}
    out = dict(registration_sha256=sha(reg_path), timing_us=TIMING, role_aggregates=agg, prejob_and_cal=named,
               registered_cal=reg_d["cal"],
               note="report-only: ASAP with SPEC section 6 timings; IBM's real schedule (alignment, measure_2 vs "
                    "measure, feed-forward latency, init) is not modelled")
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    json.dump(out, open(os.path.join(HERE, "out", "h4_duration.json"), "w"), indent=1, sort_keys=True)
    print(json.dumps(agg, indent=1))
    for k, v in named.items():
        print(k, v)


if __name__ == "__main__":
    sys.exit(main())
