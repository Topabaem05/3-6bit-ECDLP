"""s1_bitarray.py -- per-shot data path for rule S (index-parity split D0/D1) with qiskit SamplerV2 / BitArray.

Checks (qiskit 2.6.3, qiskit-aer 0.18.4; Aer SamplerV2 stands in for the IBM Runtime SamplerV2, which is NOT
installed here -- both return qiskit.primitives.containers.BitArray objects):
 (a) static facts: BitArray stores one row per shot (array shape (num_shots, num_bytes)); w7lib.bitarray_ints(row
     order) == int(get_bitstrings()[t], 2) for every row; get_counts() == bincount of the per-shot integers.
 (b) per-shot ALIGNMENT of the two registers (the join is by register NAME and by row index):
     b1: measure q_i -> ca[i], then measure q_i -> cb[i] again (cb == ca in every shot);
     b2: feed-forward: measure q_i -> ca[i]; if (ca[i]) x q_{4+i}; measure q_{4+i} -> cb[i] (cb == ca in every shot,
         through if_else, the campaign's control-flow construct).
 (c) row order of Aer SamplerV2 output is not grouped by outcome (order guard, adjacency statistics); a BitArray
     rebuilt with BitArray.from_counts IS grouped and the guard flags it.
 (d) order-guard false-alarm rate on i.i.d. per-shot sequences from the exact laws of the 12 delivered files
     (K-median and K-layered, N = 8,192 and 40,960) and on calibration-like data; detection rate on grouped rows,
     rows grouped by u only (sorted by ca) and by v only.
 (e) rule S decide_cells on per-shot cells == decide on the (full, D0, D1) counts built by the index rule.
What cannot be checked here: that the IBM Runtime returns the rows in ACQUISITION order (offline; qiskit-ibm-runtime
not installed).  Rule S's validity needs only that the row order does not depend on the outcomes; the guard catches
grouped/sorted orders.
Output: out/s1_bitarray.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s1_bitarray.py
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w7lib as L  # noqa: E402
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister  # noqa: E402
from qiskit.primitives.containers import BitArray  # noqa: E402
from qiskit_aer.primitives import SamplerV2  # noqa: E402

t0 = time.time()
res = {}
SHOTS = 8192


def regs():
    q = QuantumRegister(8, "q")
    ca = ClassicalRegister(4, "ca")
    cb = ClassicalRegister(4, "cb")
    return q, ca, cb


# (b1) repeated measurement
q, ca, cb = regs()
c1 = QuantumCircuit(q, ca, cb)
for i in range(4):
    c1.h(q[i])
    c1.measure(q[i], ca[i])
    c1.measure(q[i], cb[i])
# (b2) feed-forward through if_else
q, ca, cb = regs()
c2 = QuantumCircuit(q, ca, cb)
for i in range(4):
    c2.h(q[i])
    c2.measure(q[i], ca[i])
    with c2.if_test((ca[i], 1)):
        c2.x(q[4 + i])
    c2.measure(q[4 + i], cb[i])
pr = SamplerV2(seed=20261207).run([(c1,), (c2,)], shots=SHOTS).result()
rows = []
for name, p in zip(("b1_repeat_measure", "b2_feed_forward_if_else"), pr):
    A, B = p.data.ca, p.data.cb
    a, b = L.bitarray_ints(A), L.bitarray_ints(B)
    bs_a = [int(s, 2) for s in A.get_bitstrings()]
    cnt = A.get_counts()
    bc = np.bincount(a, minlength=16)
    cells = L.cells_from_registers(a, b)
    og = L.order_guard(cells)
    rows.append(dict(test=name, num_shots_ca=int(A.num_shots), num_shots_cb=int(B.num_shots),
                     array_shape=list(np.asarray(A.array).shape), rows_equal_get_bitstrings=bool(np.array_equal(a, bs_a)),
                     get_counts_equal_bincount=all(cnt.get(format(v, "04b"), 0) == int(bc[v]) for v in range(16)),
                     per_shot_ca_equals_cb=bool(np.array_equal(a, b)), distinct_values=int(len(set(a.tolist()))),
                     order_guard=og))
# (c) grouped rows from counts
ba = BitArray.from_counts(pr[0].data.ca.get_counts(), num_bits=4)
g = L.bitarray_ints(ba)
og_counts = L.order_guard(L.cells_from_registers(g, g))
res["a_b_c_aer_samplerv2"] = dict(rows=rows, from_counts_rebuilt_rows_order_guard=og_counts,
                                  all_ok=all(r["per_shot_ca_equals_cb"] and r["rows_equal_get_bitstrings"] and
                                             r["get_counts_equal_bincount"] and not r["order_guard"]["flag"] for r in rows)
                                  and og_counts["flag"])
print("aer per-shot:", [(r["test"], r["per_shot_ca_equals_cb"], r["rows_equal_get_bitstrings"], r["order_guard"]["flag"])
                        for r in rows], "from_counts flagged:", og_counts["flag"], flush=True)

# (d) order-guard false alarms / detection
truth = L.sim_truth()
targets, kats = L.delivered_ids()
rng = np.random.default_rng(L.seed_of("s1_guard"))
fa = []
for sc in ("K-median", "K-layered"):
    Q = L.laws(sc)
    for N, reps in ((8192, 300), (40960, 60)):
        flags = 0
        zmax = -1e9
        n = 0
        for cid in targets + kats:
            for _ in range(reps // 12 + 1):
                cells = rng.choice(256, size=N, p=Q[cid])
                og = L.order_guard(cells)
                flags += int(og["flag"])
                for k in ("x", "u", "v"):
                    zmax = max(zmax, (og[k]["A"] - og[k]["E"]) / np.sqrt(og[k]["E"] + 1))
                n += 1
        fa.append(dict(scenario=sc, N=N, sequences=n, flags=flags, max_z=float(zmax)))
# calibration-like (almost constant) data
calf = 0
for _ in range(200):
    e = 0.015
    cells = np.where(rng.random(8192) < e, rng.integers(1, 256, 8192), 0)
    calf += int(L.order_guard(cells)["flag"])
# detection
det = dict(grouped_full=0, grouped_u=0, grouped_v=0, block_drift_not_grouped=0)
Q = L.laws("K-median")
for _ in range(100):
    cells = rng.choice(256, size=8192, p=Q[targets[0]])
    det["grouped_full"] += int(L.order_guard(np.sort(cells))["flag"])
    det["grouped_u"] += int(L.order_guard(cells[np.argsort(cells >> 4, kind="stable")])["flag"])
    det["grouped_v"] += int(L.order_guard(cells[np.argsort(cells & 15, kind="stable")])["flag"])
    # slow drift (outcome-INDEPENDENT order, non-stationary law): first half K-median, second half K-layered
    QL = L.laws("K-layered")
    c2_ = np.concatenate([rng.choice(256, size=4096, p=Q[targets[0]]), rng.choice(256, size=4096, p=QL[targets[0]])])
    det["block_drift_not_grouped"] += int(L.order_guard(c2_)["flag"])
res["d_order_guard"] = dict(false_alarm=fa, calibration_like_flags_of_200=calf, detection_of_100=det,
                            rule="flag iff A > E + 8 sqrt(E + 1) + 0.01 N for x, u or v; a flag only blocks certification")
print("guard false alarms:", fa, "cal-like", calf, "detection", det, flush=True)

# (e) decide_cells == decide(counts by index rule)
rs = L.rule_s()
mx = 0.0
same = True
for cid in targets[:4] + kats:
    cells = rng.choice(256, size=8192, p=Q[cid])
    a = rs.decide_cells(cells)
    full, d0, d1 = rs.counts_from_cells(cells)
    m0 = (np.arange(8192) % rs.split_den) < rs.split_num
    d0b = np.bincount(cells[m0], minlength=256)
    b = rs.decide(np.bincount(cells, minlength=256), d0b, np.bincount(cells, minlength=256) - d0b)
    same &= (a["cert_key"] == b["cert_key"]) and (a["d_hat"] == b["d_hat"])
    mx = max(mx, abs(a["log_EI"] - b["log_EI"]), max(abs(a["pair_log_e"][k] - b["pair_log_e"][k]) for k in a["pair_log_e"]))
    w = L.analyze_cells(cells)
    same &= w["cert_key"] == a["cert_key"] or (not w["certified"] and w["order_guard"]["flag"])
res["e_decide_cells_consistency"] = dict(same_decisions=bool(same), max_abs_diff=mx,
                                         split=dict(num=rs.split_num, den=rs.split_den))
res["how_the_tool_gets_per_shot_data"] = (
    "export_shots(pub_results, ids): for each SamplerV2 PubResult (same order as the submitted PUBs) read "
    "pub_result.data.ca and pub_result.data.cb BY NAME (BitArray, one row per shot), convert every row to the integer "
    "sum_i reg[i] 2^i (w7lib.bitarray_ints), join ca and cb ROW BY ROW into cells x = 16 u + v, and store the per-shot "
    "cells in row order (base64 bytes + sha256) together with the counts.  get_counts()/get_int_counts() are never used "
    "for the analysis (they discard the order).  The analyst's tool splits by row index t: t mod 8 < 2 -> D0.")
res["unverified"] = ("IBM Runtime SamplerV2 row order == acquisition order is not verified (offline, runtime package not "
                     "installed). Rule S needs only an outcome-independent row order; grouped orders are flagged.")
res["sec"] = time.time() - t0
L.dumpj(res, os.path.join(L.OUT, "s1_bitarray.json"))
print("decide_cells consistency", res["e_decide_cells_consistency"], "sec", round(res["sec"], 1))
