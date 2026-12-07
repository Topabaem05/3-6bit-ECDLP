"""t3_operator_aer.py -- operator export tool on the qiskit-aer SamplerV2 (track X3).

(a) toy dynamic circuits with registers ca / cb: (a1) repeated measurement q_i -> ca[i], q_i -> cb[i];
    (a2) feed-forward through if_else: measure q_i -> ca[i]; if (ca[i]) x q_{4+i}; measure q_{4+i} -> cb[i].
    In both, every shot must have ca == cb after export (row alignment), the exported cells must equal the rows in the
    order Aer returned them (independent reconstruction from get_bitstrings), and the circuit-metadata ID check passes.
(b) the real H-direct circuits (W4 qasm3, noiseless) of a synthetic v4 campaign run through Aer: prepare_pubs (metadata
    IDs) -> SamplerV2 -> export_shots -> analyze -> referee.  KF = a control-only toy circuit (oracle removed),
    CALA / CALB built in qiskit.  Expected: success, no false certification.
(c) Aer with shot branching sampling (+ depolarizing noise) returns rows GROUPED by outcome: the export keeps that order
    exactly, and the analyst's order guard flags it -> gate STOP (no certification from grouped rows).
(d) a BitArray rebuilt with BitArray.from_counts (grouped) is flagged the same way.
(e) export refusals: register missing by name, wrong bit width, mis-paired IDs (metadata), IDs not in registered order,
    a single SamplerPubResult is accepted.
IBM Runtime row order = acquisition order is NOT verified (offline); only Aer is tested.
Output: out/t3_operator_aer.json (aggregate; no IDs)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I tests/t3_operator_aer.py
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
W10 = os.path.dirname(HERE)
sys.path.insert(0, W10)
import numpy as np  # noqa: E402
import qiskit.qasm3  # noqa: E402
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister  # noqa: E402
from qiskit.primitives.containers import BitArray  # noqa: E402
from qiskit_aer.noise import NoiseModel, depolarizing_error  # noqa: E402
from qiskit_aer.primitives import SamplerV2  # noqa: E402
import w10lib as W  # noqa: E402

W4Q = os.path.join(W.R6, "w4_eval", "circuits", "qasm3")
t0 = time.time()
res = {}
tmp = tempfile.mkdtemp(prefix="x3_t3_")


def refused(fn):
    try:
        fn()
        return False
    except (ValueError, TypeError):
        return True


def recon(pr):
    a = [int(s, 2) for s in pr.data.ca.get_bitstrings()]
    b = [int(s, 2) for s in pr.data.cb.get_bitstrings()]
    return np.array(a) * 16 + np.array(b)


try:
    # ---------------------------------------------------------------- (a) toy circuits
    q, ca, cb = QuantumRegister(8, "q"), ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb")
    c1 = QuantumCircuit(q, ca, cb, metadata={"id": "TOY1"})
    for i in range(4):
        c1.h(q[i])
        c1.measure(q[i], ca[i])
        c1.measure(q[i], cb[i])
    c2 = QuantumCircuit(q, ca, cb, metadata={"id": "TOY2"})
    for i in range(4):
        c2.h(q[i])
        c2.measure(q[i], ca[i])
        with c2.if_test((ca[i], 1)):
            c2.x(q[4 + i])
        c2.measure(q[4 + i], cb[i])
    pr = SamplerV2(seed=W.seed_of("t3a") % 2**31).run([(c1, None, 8192), (c2, None, 8192)]).result()
    p = os.path.join(tmp, "toy.json")
    ex = W.EX.export_shots(pr, ["TOY1", "TOY2"], p, "toy", require_metadata_id=True)
    rows = []
    for k, rec in enumerate(ex["pubs"]):
        x = W.A.cells_from_b64(rec["cells_b64"], rec["cells_sha256"])
        rows.append(dict(circuit=["repeat_measure", "feed_forward_if_else"][k], n=int(len(x)),
                         ca_equals_cb_every_row=bool(np.array_equal(x >> 4, x & 15)),
                         rows_in_aer_order=bool(np.array_equal(x, recon(pr[k]))),
                         distinct_u=int(len(np.unique(x >> 4))), metadata_id_checked=rec["metadata_id_checked"],
                         order_guard_flag=W.A.order_guard(x, 8.0, 0.01)["flag"]))
    res["a_toy_alignment"] = rows
    print("(a)", rows, flush=True)

    # ---------------------------------------------------------------- (b) real H-direct circuits through Aer
    fx = W.build_fixture(os.path.join(tmp, "fx"), W.seed_of("t3b"))
    c = fx["campaign_obj"]

    def w4(d):
        return qiskit.qasm3.loads(open(os.path.join(W4Q, f"H-direct_T5_m44_d{d}.qasm")).read())

    def kf_toy():
        txt = open(os.path.join(W4Q, "H-direct_T5_m44_d1.qasm")).read().split("\n")
        keep = []
        depth = 0
        for ln in txt:
            s = ln.strip()
            qs = re.findall(r"\$(\d+)", s)
            if s.startswith("if") or s == "}" or depth:
                keep.append(ln)
                depth += s.count("{") - s.count("}")
                continue
            if not qs or set(qs) == {"3"}:
                keep.append(ln)
        return qiskit.qasm3.loads("\n".join(keep))

    def cal(name):
        qq, a, b = QuantumRegister(1, "q"), ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb")
        qc = QuantumCircuit(qq, a, b)
        for i, bit in enumerate(W.CAL_PATTERNS[name]):
            reg = a[i] if i < 4 else b[i - 4]
            if bit == "1":
                qc.x(0)
            qc.measure(0, reg)
            with qc.if_test((reg, 1)):
                qc.x(0)
        return qc
    circuits = {cid: w4(k) for cid, k in fx["truth"].items()}
    circuits[fx["kf"]] = kf_toy()
    circuits["CALA"], circuits["CALB"] = cal("CALA"), cal("CALB")
    sampler = SamplerV2(seed=W.seed_of("t3b-aer") % 2**31)
    decodes, shots = {}, {}
    for job in ("A", "B"):
        pubs, ids = W.EX.prepare_pubs(fx["campaign"], job, circuits)
        r = sampler.run(pubs).result()
        sp = os.path.join(tmp, f"shots_{job}.json")
        shots[job] = W.EX.export_shots(r, ids, sp, job, campaign_path=fx["campaign"], require_metadata_id=True)
        decodes[job] = W.A.analyze([sp], fx["view"], fx["campaign"], fx["prereg"], os.path.join(tmp, "dec"))[job]
    v = W.RF.campaign_referee(decodes, fx["sealed"], c, shot_files=shots)
    gA = decodes["A"]["job_flags"]
    res["b_hdirect_aer_noiseless"] = dict(outcome=v["outcome"], n_certified_correct=v["n_certified_correct"],
                                          n_false=v["n_false_reported"], gate_flags=dict(canary_ok=gA["canary_ok"],
                                                                                         kf_alarm=gA["kf_alarm"],
                                                                                         guard_flags=gA["n_order_guard_flags"]),
                                          trail=[dict(job=t["job"], action=t.get("action", t.get("validity"))) for t in v["trail"]],
                                          note="noiseless Aer; KF = control-only toy (oracle removed, not timing-matched)")
    print("(b)", res["b_hdirect_aer_noiseless"], flush=True)

    # ---------------------------------------------------------------- (c) grouped rows from Aer shot branching
    nm = NoiseModel()
    nm.add_all_qubit_quantum_error(depolarizing_error(2e-3, 2), ["cz"])
    nm.add_all_qubit_quantum_error(depolarizing_error(2.5e-4, 1), ["sx", "x"])
    sb = SamplerV2(seed=W.seed_of("t3c") % 2**31,
                   options=dict(backend_options=dict(noise_model=nm, shot_branching_enable=True,
                                                     shot_branching_sampling_enable=True)))
    pubs, ids = W.EX.prepare_pubs(fx["campaign"], "A", circuits)
    r = sb.run(pubs).result()
    sp = os.path.join(tmp, "shots_A_grouped.json")
    exg = W.EX.export_shots(r, ids, sp, "A", campaign_path=fx["campaign"], require_metadata_id=True)
    kept = all(np.array_equal(W.A.cells_from_b64(rec["cells_b64"]), recon(r[i])) for i, rec in enumerate(exg["pubs"]))
    dg = W.A.analyze([sp], fx["view"], fx["campaign"], fx["prereg"], os.path.join(tmp, "decg"))["A"]
    kat = W.RF.referee_kat(dg, fx["sealed"], c)
    g = W.RF.gate_decision(dg, kat, c, W.RF.referee_canary(exg, c))
    res["c_aer_shot_branching_grouped_rows"] = dict(export_kept_aer_row_order=bool(kept),
                                                   n_tables_flagged=dg["job_flags"]["n_order_guard_flags"],
                                                   n_tables=len(dg["tables"]), gate_action=g["action"],
                                                   gate_reasons=g["reasons"],
                                                   n_certified=sum(t["certified"] for t in dg["tables"].values()))
    print("(c)", res["c_aer_shot_branching_grouped_rows"], flush=True)

    # ---------------------------------------------------------------- (d) from_counts rebuilt rows
    pr0 = pr[1]
    ba = BitArray.from_counts(pr0.data.ca.get_counts(), num_bits=4)
    x = W.EX.bitarray_row_ints(ba)
    res["d_from_counts_flagged"] = bool(W.A.order_guard(x * 16 + x, 8.0, 0.01)["flag"])

    # ---------------------------------------------------------------- (e) refusals
    from qiskit.primitives.containers import DataBin, SamplerPubResult
    good = pr[1]
    bad_name = SamplerPubResult(DataBin(ca=good.data.ca, cx=good.data.cb, shape=()), metadata={})
    wide = SamplerPubResult(DataBin(ca=BitArray(np.zeros((10, 1), np.uint8), 5), cb=BitArray(np.zeros((10, 1), np.uint8), 4),
                                    shape=()), metadata={})
    e = {}
    e["register_missing_by_name"] = refused(lambda: W.EX.export_shots([bad_name], ["X"], os.path.join(tmp, "e1.json"), "t"))
    e["wrong_bit_width"] = refused(lambda: W.EX.export_shots([wide], ["X"], os.path.join(tmp, "e2.json"), "t"))
    e["mispaired_ids_metadata"] = refused(lambda: W.EX.export_shots(pr, ["TOY2", "TOY1"], os.path.join(tmp, "e3.json"), "t"))
    pubsB, idsB = W.EX.prepare_pubs(fx["campaign"], "A", circuits)
    e["ids_not_registered_order"] = refused(lambda: W.EX.export_shots(r, idsB[::-1], os.path.join(tmp, "e4.json"), "A",
                                                                      campaign_path=fx["campaign"]))
    one = W.EX.export_shots(pr[1], ["TOY2"], os.path.join(tmp, "e5.json"), "t")
    e["single_pub_result_accepted"] = len(one["pubs"]) == 1
    e["missing_metadata_refused_when_required"] = refused(lambda: W.EX.export_shots(
        [SamplerPubResult(good.data, metadata={})], ["TOY2"], os.path.join(tmp, "e6.json"), "t", require_metadata_id=True))
    res["e_refusals"] = e
    print("(e)", e, flush=True)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

res["ibm_runtime_row_order"] = ("NOT verified (offline; qiskit-ibm-runtime not installed).  Aer returns rows in an "
                                "outcome-independent order by default but GROUPED with shot_branching_sampling_enable; "
                                "the export never reorders rows and the order guard blocks certification on grouped rows.")
res["all_ok"] = bool(all(r["ca_equals_cb_every_row"] and r["rows_in_aer_order"] and r["metadata_id_checked"] and
                         not r["order_guard_flag"] for r in res["a_toy_alignment"]) and
                     res["b_hdirect_aer_noiseless"]["outcome"] == "success" and
                     res["b_hdirect_aer_noiseless"]["n_false"] == 0 and
                     res["c_aer_shot_branching_grouped_rows"]["export_kept_aer_row_order"] and
                     res["c_aer_shot_branching_grouped_rows"]["gate_action"] == "STOP" and
                     res["c_aer_shot_branching_grouped_rows"]["n_certified"] == 0 and res["d_from_counts_flagged"] and
                     all(res["e_refusals"].values()))
res["sec"] = round(time.time() - t0, 1)
W.dumpj(res, os.path.join(W10, "out", "t3_operator_aer.json"))
print("ALL_OK", res["all_ok"], "sec", res["sec"])
