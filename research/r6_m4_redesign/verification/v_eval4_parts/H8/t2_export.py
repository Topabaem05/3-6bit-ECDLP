"""t2_export.py -- operator tools under v4.1: pinned export_shots (row-wise ca/cb join, row order, no get_counts,
refusals) and the v4.1 Job B path operator_v41.submission_pubs -> (shuffled submission) -> reorder_to_registered ->
export_shots(require_metadata_id=True), run on qiskit-aer SamplerV2 (noiseless, local; nothing is submitted).
Own checks: own BitArray byte decoding, own noiseless laws of every registered circuit (h8lib.OwnSim)."""
import json
import os
import re
import secrets
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h8lib as L  # noqa: E402

SCR = os.path.join(L.SCRATCH, "export")


def own_rows(ba):
    """own decoding of a 4-bit BitArray: one byte per row, big-endian packing of the register."""
    arr = np.asarray(ba.array)
    v = np.zeros(arr.shape[0], np.int64)
    for j in range(arr.shape[1]):
        v = (v << 8) | arr[:, j].astype(np.int64)
    return v


def fake(cells, cid, md=True, nb=4):
    from qiskit.primitives.containers import BitArray, DataBin, SamplerPubResult
    x = np.asarray(cells, np.int64)
    A = BitArray(((x >> 4) & 15).astype(np.uint8)[:, None], nb)
    B = BitArray((x & 15).astype(np.uint8)[:, None], 4)
    return SamplerPubResult(DataBin(ca=A, cb=B, shape=()), metadata={"circuit_metadata": {"id": cid}} if md else {})


def logical5(text):
    from qiskit import QuantumCircuit, QuantumRegister
    import qiskit.qasm3 as Q3
    place = [2, 3, 4, 16, 23]
    m = {p: i for i, p in enumerate(place)}
    t2 = re.sub(r"\$(\d+)\b", lambda mm: f"${m[int(mm.group(1))]}", text)
    qc0 = Q3.loads(t2)
    qc = QuantumCircuit(QuantumRegister(5, "q"), *qc0.cregs)
    qc.compose(qc0, qubits=list(range(qc0.num_qubits)), clbits=list(range(qc0.num_clbits)), inplace=True)
    return qc


def main():
    t0 = time.time()
    from qiskit import QuantumCircuit, ClassicalRegister, QuantumRegister
    from qiskit_aer.primitives import SamplerV2
    from qiskit.primitives.containers import BitArray
    c, csha = L.registration()
    EX = L.load_sut("w10_tools/operator/export_shots.py", "export_sut_t2")
    po = c["job_b_pub_order"]
    PO = L.load_sut(po["module_file"], "pub_order_sut_t2", po["module_sha256"])
    OP = L.load_sut(po["operator_module_file"], "operator_sut_t2", po["operator_module_sha256"])
    if os.path.exists(SCR):
        shutil.rmtree(SCR)
    os.makedirs(SCR)
    out = dict(registration_sha256=csha)
    rng = np.random.default_rng(L.seed_of("t2"))
    # ---------------- (1) row-wise join on Aer: cb = ca XOR 0101 via feed-forward
    q = QuantumRegister(8, "q")
    ca, cb = ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb")
    qc = QuantumCircuit(q, ca, cb)
    for i in range(4):
        qc.h(i)
        qc.measure(i, ca[i])
    for i in range(4):
        with qc.if_test((ca[i], 1)):
            qc.x(4 + i)
    qc.x(4)
    qc.x(6)
    for i in range(4):
        qc.measure(4 + i, cb[i])
    qc.metadata = {"id": "JOIN01"}
    sam = SamplerV2(seed=11)
    res = sam.run([(qc, None, 8192)]).result()
    p = os.path.join(SCR, "join.json")
    ex = EX.export_shots(res, ["JOIN01"], p, "T", require_metadata_id=True)
    import base64
    x = np.frombuffer(base64.b64decode(ex["pubs"][0]["cells_b64"]), np.uint8).astype(np.int64)
    u_own, v_own = own_rows(res[0].data.ca), own_rows(res[0].data.cb)
    bs_u = np.array([int(s, 2) for s in res[0].data.ca.get_bitstrings()])
    sep = 16 * np.sort(u_own) + np.sort(v_own)
    out["row_join"] = dict(shots=int(len(x)), rows_v_eq_u_xor5=int(((x & 15) == ((x >> 4) ^ 5)).sum()),
                           cells_eq_own_bytes=int((x == 16 * u_own + v_own).sum()),
                           u_eq_bitstrings=int((u_own == bs_u).sum()), distinct_u=int(len(set((x >> 4).tolist()))),
                           control_separately_sorted_join_ok=float(((sep & 15) == ((sep >> 4) ^ 5)).mean()))
    # ---------------- (2) get_counts never used
    saved = (BitArray.get_counts, BitArray.get_int_counts)

    def boom(*a, **k):
        raise RuntimeError("get_counts called")
    BitArray.get_counts = boom
    BitArray.get_int_counts = boom
    try:
        EX.export_shots(res, ["JOIN01"], p, "T", require_metadata_id=True)
        out["get_counts_not_used"] = True
    except RuntimeError:
        out["get_counts_not_used"] = False
    finally:
        BitArray.get_counts, BitArray.get_int_counts = saved
    # ---------------- (3) row order preserved (synthetic results with known order)
    ok = 0
    for k in range(20):
        cells = rng.integers(0, 256, 4096)
        if k % 4 == 1:
            cells = np.sort(cells)
        elif k % 4 == 2:
            cells = cells[np.argsort(cells & 15, kind="stable")]
        elif k % 4 == 3:
            cells = cells[::-1]
        e = EX.export_shots([fake(cells, "ORD")], ["ORD"], p, "T", require_metadata_id=True)
        y = np.frombuffer(base64.b64decode(e["pubs"][0]["cells_b64"]), np.uint8).astype(np.int64)
        ok += int(np.array_equal(y, cells))
    out["row_order_preserved"] = f"{ok}/20"
    # ---------------- (4) refusals of the pinned exporter
    regA = [pp["id"] for j in c["jobs"] if j["name"] == "A" for pp in j["pubs"]]
    good = [fake(rng.integers(0, 256, int(pp["shots"])), pp["id"]) for j in c["jobs"] if j["name"] == "A"
            for pp in j["pubs"]]
    from qiskit.primitives.containers import DataBin, SamplerPubResult
    ref = {}

    def tryx(name, results, ids, **kw):
        try:
            EX.export_shots(results, ids, p, "A", **kw)
            ref[name] = "ACCEPTED"
        except (ValueError, TypeError) as e:
            ref[name] = "REFUSED: " + str(e)[:70]
    tryx("honest_registered", good, regA, campaign_path=L.REG_PATH, require_metadata_id=True)
    tryx("ids_not_registered_order", good[::-1], regA[::-1], campaign_path=L.REG_PATH, require_metadata_id=True)
    sw = list(good)
    sw[0], sw[1] = sw[1], sw[0]
    tryx("results_mispaired_metadata", sw, regA, campaign_path=L.REG_PATH, require_metadata_id=True)
    nomd = [fake(rng.integers(0, 256, 8192), cid, md=False) for cid in regA]
    tryx("no_metadata_required", nomd, regA, campaign_path=L.REG_PATH, require_metadata_id=True)
    tryx("no_metadata_default_flag", nomd, regA, campaign_path=L.REG_PATH)
    tryx("duplicate_ids", good[:2], [regA[0], regA[0]])
    tryx("count_mismatch", good[:6], regA)
    r0 = good[0]
    bad_reg = SamplerPubResult(DataBin(cx=r0.data.ca, cy=r0.data.cb, shape=()), metadata=r0.metadata)
    tryx("register_names_wrong", [bad_reg] + good[1:], regA, campaign_path=L.REG_PATH, require_metadata_id=True)
    ba5 = BitArray(np.zeros((8192, 1), np.uint8), 5)
    bad_w = SamplerPubResult(DataBin(ca=ba5, cb=r0.data.cb, shape=()), metadata=r0.metadata)
    tryx("bit_width_wrong", [bad_w] + good[1:], regA, campaign_path=L.REG_PATH, require_metadata_id=True)
    short_b = BitArray(np.zeros((8000, 1), np.uint8), 4)
    bad_s = SamplerPubResult(DataBin(ca=r0.data.ca, cb=short_b, shape=()), metadata=r0.metadata)
    tryx("register_shot_counts_differ", [bad_s] + good[1:], regA, campaign_path=L.REG_PATH, require_metadata_id=True)
    ba2 = BitArray(np.zeros((2, 8192, 1), np.uint8), 4)
    bad_d = SamplerPubResult(DataBin(ca=ba2, cb=ba2, shape=(2,)), metadata=r0.metadata)
    tryx("non_0d_pub", [bad_d] + good[1:], regA, campaign_path=L.REG_PATH, require_metadata_id=True)
    out["export_refusals"] = ref
    out["export_refusals_expected_refused_all"] = all(v.startswith("REFUSED") for k, v in ref.items()
                                                      if k not in ("honest_registered", "no_metadata_default_flag"))
    # ---------------- (5) v4.1 Job B path on Aer with the registered circuits (logical 5-qubit versions)
    man = L.loadj(os.path.join(L.R6, "w8_hdirect/qasm/manifest.json"))
    texts = {r["id"]: open(os.path.join(L.R6, "w8_hdirect/qasm", f"{r['id']}.qasm")).read() for r in man["circuits"]}
    for nm, rel in c["calibration"]["circuits"].items():
        texts[nm] = open(os.path.join(L.R6, rel)).read()
    laws = {cid: L.law_of_text(t) for cid, t in texts.items()}
    circs = {cid: logical5(t) for cid, t in texts.items()}
    regB = [pp["id"] for j in c["jobs"] if j["name"] == "B" for pp in j["pubs"]]
    seed = PO.new_seed()
    order = PO.derive_order(seed, regB)
    pubs, sub_ids = OP.submission_pubs(EX, L.REG_PATH, "B", circs, order)
    t1 = time.time()
    resB = SamplerV2(seed=5).run(pubs).result()
    aer_s = time.time() - t1
    reg_res, ret = OP.reorder_to_registered(list(resB), sub_ids, regB)
    pB = os.path.join(SCR, "shots_B.json")
    exB = EX.export_shots(reg_res, regB, pB, "B", campaign_path=L.REG_PATH, require_metadata_id=True)
    rec = OP.submission_record("B", csha, regB, sub_ids, ret, ibm_job_id="AER-LOCAL")
    v = PO.verify(seed, PO.commitment(seed, regB), regB, rec["submitted_ids"], rec["returned_metadata_ids"])
    pair_ok, tv_self_max, tv_other_min = 0, 0.0, 1.0
    roles = {pp["id"]: pp["role"] for j in c["jobs"] for pp in j["pubs"]}
    shots_reg = {pp["id"]: int(pp["shots"]) for pp in c["jobs"][1]["pubs"]}
    n_ok = 0
    extra = {}
    for r in exB["pubs"]:
        y = np.frombuffer(base64.b64decode(r["cells_b64"]), np.uint8).astype(np.int64)
        emp = np.bincount(y, minlength=256) / len(y)
        tv = {cid: L.tvd(emp, laws[cid]) for cid in regB}
        best = min(tv, key=tv.get)
        pair_ok += int(L.tvd(laws[best], laws[r["id"]]) < 1e-9)      # identical laws (KAT = target circuit) tie
        tv_self_max = max(tv_self_max, tv[r["id"]])
        tv_other_min = min(tv_other_min, min(val for cid, val in tv.items() if cid != r["id"] and
                                             L.tvd(laws[cid], laws[r["id"]]) > 1e-9))
        n_ok += int(len(y) == shots_reg[r["id"]])
        if roles[r["id"]] == "kf":
            extra["kf_rows_u0"] = int(((y >> 4) == 0).sum())
        if roles[r["id"]] == "cal":
            extra.setdefault("cal_modal_is_pattern", 0)
            extra["cal_modal_is_pattern"] += int(np.bincount(y, minlength=256).argmax() ==
                                                 L.pattern_cell(c["calibration"]["patterns"][r["id"]]))
    out["v41_jobB_aer"] = dict(n_pubs=len(exB["pubs"]), submitted_order_is_registered=sub_ids == regB,
                               returned_metadata_equals_submitted=ret == sub_ids,
                               exported_in_registered_order=[r["id"] for r in exB["pubs"]] == regB,
                               shots_as_registered=n_ok, pairing_by_law_correct_up_to_identical_laws=pair_ok,
                               max_tvd_empirical_vs_own_law_same_id=tv_self_max,
                               min_tvd_empirical_vs_other_law=tv_other_min, verify=v, aer_seconds=aer_s, **extra)
    # reorder / export refusals
    rr = {}

    def tryr(name, fn):
        try:
            fn()
            rr[name] = "ACCEPTED"
        except (ValueError, TypeError) as e:
            rr[name] = "REFUSED: " + str(e)[:70]
    lst = list(resB)
    tryr("returned_in_other_order", lambda: OP.reorder_to_registered(lst[::-1], sub_ids, regB))
    tryr("one_result_missing", lambda: OP.reorder_to_registered(lst[:-1], sub_ids[:-1], regB))
    nm = [SamplerPubResult(x.data, metadata={}) for x in lst]
    tryr("metadata_missing", lambda: OP.reorder_to_registered(nm, sub_ids, regB))
    tryr("position_reorder_then_export", lambda: EX.export_shots(lst, regB, pB + "x", "B", campaign_path=L.REG_PATH,
                                                                require_metadata_id=True))
    tryr("submission_order_not_permutation", lambda: OP.submission_pubs(EX, L.REG_PATH, "B", circs,
                                                                        order[:-1] + [order[0]]))
    out["v41_reorder_refusals"] = rr
    # ---------------- (6) package chain-T exporter (fix 1 file) with the v4.1 registration
    fx = c["hardware_package"]["fix_files_sha256"]["1"]
    eh_rel = "w13_campaign_v4_1/package/tools/operator/export_hw.py"
    EH = L.load_sut(eh_rel, "export_hw_sut_t2", fx[eh_rel])
    PN = EH._common("pinning")
    try:
        camp = PN.load_campaign(L.REG_PATH, csha)
        EH.export_shots(reg_res, regB, pB + ".hw", "B", camp, os.path.join(SCR, "manifest.json"))
        out["export_hw_on_v41"] = "ACCEPTED"
    except Exception as e:                                            # noqa: BLE001
        out["export_hw_on_v41"] = f"REFUSED ({type(e).__name__}): {str(e)[:120]}"
    shutil.rmtree(SCR)
    out["seconds"] = time.time() - t0
    L.dumpj(out, os.path.join(L.OUT, "t2_export.json"))
    print(json.dumps(out, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
