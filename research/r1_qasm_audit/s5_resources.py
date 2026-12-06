"""Goal 5: resource metrics of the actual QASM file and comparison with roadmap claims.

Durations are ASSUMPTIONS (Heron-r2-class ranges): CZ 68-84 ns, sx/x 32-36 ns, rz virtual
(0 ns), measurement 0.5-1.6 us, feed-forward latency 0.5-2 us. ASAP schedule on the 5
qubits; a conditional block whose bit was measured just before waits for the
feed-forward latency; conditionals on older bits get `t_if_old` (0 in the base case,
= feed-forward latency in the 'every-if-pays' pessimistic case).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r1lib as L  # noqa: E402
import dmsim  # noqa: E402

ops, stages = L.parse_qasm(L.ORIG_QASM)
bounds = [s["op_start"] for s in stages] + [len(ops)]
res = {}

# ---- counts
cz = [o for o in ops if o[0] == "cz"]
res["cz_total"] = len(cz)
res["cz_per_stage"] = {f"{s['reg']}[{s['i']}]": sum(o[0] == "cz" for o in ops[bounds[k]:bounds[k + 1]]) for k, s in enumerate(stages)}
res["sx_total"] = sum(o[0] == "sx" for o in ops)
res["rz_total_unconditional"] = sum(o[0] == "rz" for o in ops)
res["measure_total"] = sum(o[0] == "measure" for o in ops)
res["mid_circuit_measurements"] = res["measure_total"] - 1
res["if_blocks"] = sum(o[0] == "if" for o in ops)
res["if_reset_x"] = sum(1 for o in ops if o[0] == "if" and o[2][0][0] == "x")
res["if_rz_corrections"] = sum(1 for o in ops if o[0] == "if" and o[2][0][0] == "rz")
pairs = {}
for o in cz:
    k = tuple(sorted((L.PHYS[o[1]], L.PHYS[o[2]])))
    pairs[str(k)] = pairs.get(str(k), 0) + 1
res["cz_per_coupler"] = pairs
res["cz_touching_q3"] = sum(1 for o in cz if L.CTRL in o[1:])


# ---- depths
def depths(ops, count_dyn=False):
    """Return (2Q depth, depth counting 2Q + measure + if layers, non-virtual-gate depth)."""
    lvl2 = [0] * 5
    lvldyn = [0] * 5
    lvlall = [0] * 5
    for o in ops:
        k = o[0]
        if k == "cz":
            a, b = o[1], o[2]
            m = max(lvl2[a], lvl2[b]) + 1
            lvl2[a] = lvl2[b] = m
            m = max(lvldyn[a], lvldyn[b]) + 1
            lvldyn[a] = lvldyn[b] = m
            m = max(lvlall[a], lvlall[b]) + 1
            lvlall[a] = lvlall[b] = m
        elif k in ("sx", "x"):
            lvlall[o[1]] += 1
        elif k == "measure":
            # a measurement is a barrier-like layer for the dynamic count; it syncs nothing else
            lvldyn[o[1]] += 1
            lvlall[o[1]] += 1
        elif k == "if":
            q = o[2][0][1]
            lvldyn[q] += 1
            if o[2][0][0] != "rz":
                lvlall[q] += 1
    return max(lvl2), max(lvldyn), max(lvlall)


d2, ddyn, dall = depths(ops)
res["depth_2q"] = d2
res["depth_2q_plus_measure_and_if_layers"] = ddyn
res["depth_nonvirtual_gates_incl_meas"] = dall
res["depth_2q_per_stage"] = {f"{s['reg']}[{s['i']}]": depths(ops[bounds[k]:bounds[k + 1]])[0] for k, s in enumerate(stages)}
try:
    from qiskit import qasm3
    qc5 = qasm3.loads(open(L.PATCHED_5Q_QASM, encoding="utf-8").read())
    res["qiskit_depth_2q_filter"] = qc5.depth(filter_function=lambda ins: ins.operation.num_qubits == 2)
    res["qiskit_depth_total"] = qc5.depth()
except Exception as e:  # noqa: BLE001
    res["qiskit_error"] = repr(e)


# ---- critical-path duration under assumed timings (uses dmsim's scheduler with noise off)
def duration(t1q, t2q, tm, tff, t_if_old):
    nz = dmsim.Noise(t1q=t1q, t2q=t2q, t_meas=tm, t_ff=tff, t_if_old=t_if_old)
    sim = dmsim.BranchDM(nz)
    # schedule only: run with tiny state to reuse the timing logic
    sim.run_ops(ops)
    return max(sim.time), sim.stats["idle_time"]


scen = {
    "fast": dict(t1q=32e-9, t2q=68e-9, tm=0.5e-6, tff=0.5e-6, t_if_old=0.0),
    "nominal": dict(t1q=34e-9, t2q=76e-9, tm=1.0e-6, tff=1.0e-6, t_if_old=0.0),
    "slow": dict(t1q=36e-9, t2q=84e-9, tm=1.6e-6, tff=2.0e-6, t_if_old=0.0),
    "slow_every_if_pays": dict(t1q=36e-9, t2q=84e-9, tm=1.6e-6, tff=2.0e-6, t_if_old=2.0e-6),
}
dur = {}
for name, s in scen.items():
    T, idle = duration(**s)
    dur[name] = dict(assumptions_seconds=s, critical_path_us=T * 1e6,
                     dynamic_overhead_us=(8 * s["tm"] + 8 * s["tff"] + 12 * s["t_if_old"]) * 1e6,
                     idle_time_us_per_qubit={str(L.PHYS[q]): idle[q] * 1e6 for q in range(5)})
res["durations"] = dur

# ---- comparison with roadmap claims
claims = {"M4": dict(cz=145, depth_2q=88), "M2": dict(cz=673, depth_2q=615)}
cmp = {}
for k, c in claims.items():
    cmp[k] = dict(claimed=c, actual_cz=res["cz_total"], actual_depth_2q=d2,
                  cz_ratio_actual_over_claim=res["cz_total"] / c["cz"],
                  depth_ratio_actual_over_claim=d2 / c["depth_2q"])
res["claims_comparison"] = cmp
res["claim_28_2x"] = dict(
    claimed_reduction=28.2,
    implied_baseline_depth_if_88_is_result=88 * 28.2,
    implied_baseline_cz_if_145_is_result=145 * 28.2,
    actual_depth_over_88=d2 / 88, actual_cz_over_145=res["cz_total"] / 145,
    m2_claim_minus_75_2pct_implied_baseline_cz=673 / (1 - 0.752))
res["lines_claimed"] = 15953
res["lines_actual_wc_l"] = open(L.ORIG_QASM, encoding="utf-8").read().count("\n")

print(json.dumps(res, indent=1))
with open(os.path.join(L.HERE, "out_s5_resources.json"), "w") as fh:
    json.dump(res, fh, indent=1)
