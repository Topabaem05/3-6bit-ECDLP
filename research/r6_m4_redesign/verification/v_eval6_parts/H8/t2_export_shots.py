#!/usr/bin/env python3
"""Independent V-eval6 H8 Test 2: export_shots.py row-order preservation, ca/cb pairing & refusals."""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import types

import numpy as np
import qiskit.qasm3 as Q3
from qiskit.primitives.containers import BitArray, DataBin, SamplerPubResult
from qiskit_aer.primitives import SamplerV2 as AerSampler

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REG_V43 = os.path.join(R6, "w15_campaign_v4_3/campaign_v4_3.json")
OUT_JSON = os.path.join(R6, "verification/v_eval6_parts/H8/out/t2_export_shots.json")
TMP_DIR = "/tmp/v43_eval6_h8_export"


def load_verified(rel_path: str, pins: dict, name: str):
    p = os.path.join(R6, rel_path)
    with open(p, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    want = pins[rel_path]
    assert got == want, f"pin mismatch for {rel_path}: {got} != {want}"
    spec = importlib.util.spec_from_file_location(name, p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, p, "exec"), mod.__dict__)
    return mod


def make_bitarray_from_ints(vals: np.ndarray, num_bits: int = 4) -> BitArray:
    arr = np.asarray(vals, dtype=np.uint8).reshape(-1, 1)
    return BitArray(arr, num_bits=num_bits)


def make_pub_result(u: np.ndarray, v: np.ndarray, mid: str | None = "TEST",
                    reg_a: str = "ca", reg_b: str = "cb", ma: int = 4, mb: int = 4,
                    shape_2d: bool = False):
    ba = make_bitarray_from_ints(u, ma)
    bb = make_bitarray_from_ints(v, mb)
    if shape_2d:
        ba = BitArray(np.asarray(u, dtype=np.uint8).reshape(2, -1, 1), num_bits=ma)
        bb = BitArray(np.asarray(v, dtype=np.uint8).reshape(2, -1, 1), num_bits=mb)
    db = DataBin(**{reg_a: ba, reg_b: bb}, shape=(2,) if shape_2d else ())
    md = {"circuit_metadata": {"id": mid}} if mid is not None else {}
    return SamplerPubResult(db, metadata=md)


def main() -> int:
    if os.path.exists(TMP_DIR):
        shutil.rmtree(TMP_DIR)
    os.makedirs(TMP_DIR, mode=0o700)

    try:
        with open(REG_V43, "rb") as fh:
            raw_c = fh.read()
        csha = hashlib.sha256(raw_c).hexdigest()
        c43 = json.loads(raw_c.decode("utf-8"))
        pins = c43["pins"]

        EX = load_verified("w10_tools/operator/export_shots.py", pins, "ex_v43")
        AN = load_verified("w10_tools/analyst/analyst.py", pins, "an_v43")
        OP = load_verified("w13_campaign_v4_1/protocol/operator_v41.py", pins, "op_v43")

        checks = {}

        # 1. Exact row-order preservation & row-wise ca/cb pairing (synthetic deterministic sequence)
        rng = np.random.default_rng(20261208)
        N = 512
        u_seq = rng.integers(0, 16, size=N, dtype=np.int64)
        v_seq = (u_seq * 3 + 5) % 16  # deterministic row-wise relation
        expected_cells = (u_seq << 4) | v_seq
        pr = make_pub_result(u_seq, v_seq, mid="P_TEST")
        p1 = os.path.join(TMP_DIR, "seq.json")
        ex1 = EX.export_shots([pr], ["P_TEST"], p1, "TEST", campaign_path=None, require_metadata_id=True)
        raw_cells = base64.b64decode(ex1["pubs"][0]["cells_b64"])
        got_cells = np.frombuffer(raw_cells, dtype=np.uint8).astype(np.int64)
        exact_order_ok = bool(np.array_equal(got_cells, expected_cells))
        sha_ok = hashlib.sha256(raw_cells).hexdigest() == ex1["pubs"][0]["cells_sha256"]
        # Cross-check LSB bit convention: ca[i] -> bit i of u, cb[i] -> bit i of v
        bs_a = pr.data.ca.get_bitstrings()
        bs_b = pr.data.cb.get_bitstrings()
        bit_conv_ok = all(
            int(sa, 2) == int(got_cells[t] >> 4) and int(sb, 2) == int(got_cells[t] & 15)
            for t, (sa, sb) in enumerate(zip(bs_a, bs_b))
        )
        checks["row_order_and_pairing_synthetic"] = {
            "ok": exact_order_ok and sha_ok and bit_conv_ok,
            "exact_row_order": exact_order_ok,
            "cells_sha256_ok": sha_ok,
            "bit_convention_ok": bit_conv_ok,
            "N": N,
        }

        # 2. Real Aer SamplerV2 run on pinned PRB_ALIGN.qasm (u == v row-wise)
        prb_align_path = os.path.join(R6, "w15_campaign_v4_3/USER_PACKAGE/guide/probe_circuits/PRB_ALIGN.qasm")
        qc_align = Q3.loads(open(prb_align_path).read())
        qc_align.metadata = {"id": "PRB_ALIGN"}
        aer = AerSampler(options={"run_options": {"seed_simulator": 42}})
        aer_res = aer.run([(qc_align, None, 1024)]).result()
        p2 = os.path.join(TMP_DIR, "aer_align.json")
        ex2 = EX.export_shots(aer_res, ["PRB_ALIGN"], p2, "P1", campaign_path=None, require_metadata_id=True)
        got_aer = np.frombuffer(base64.b64decode(ex2["pubs"][0]["cells_b64"]), dtype=np.uint8).astype(np.int64)
        frac_eq_aer = float(np.mean((got_aer >> 4) == (got_aer & 15)))
        og_aer = AN.order_guard(got_aer, float(c43["order_guard"]["z"]), float(c43["order_guard"]["frac"]))
        # Compare with independently shuffled cb rows
        u_aer = got_aer >> 4
        v_aer_shuf = (got_aer & 15).copy()
        rng.shuffle(v_aer_shuf)
        frac_eq_shuf = float(np.mean(u_aer == v_aer_shuf))
        checks["aer_prb_align_row_pairing"] = {
            "ok": (frac_eq_aer == 1.0) and (not og_aer["flag"]) and (frac_eq_shuf < 0.2),
            "frac_u_eq_v_aer": frac_eq_aer,
            "order_guard_flag_aer": og_aer["flag"],
            "frac_u_eq_v_after_cb_shuffle": frac_eq_shuf,
        }

        # 3. Regrouped / sorted rows (BitArray.from_counts) caught by order_guard
        cnt_a = aer_res[0].data.ca.get_counts()
        cnt_b = aer_res[0].data.cb.get_counts()
        ba_grp = BitArray.from_counts(cnt_a)
        bb_grp = BitArray.from_counts(cnt_b)
        pr_grp = SamplerPubResult(DataBin(ca=ba_grp, cb=bb_grp), metadata={"circuit_metadata": {"id": "PRB_ALIGN"}})
        p3 = os.path.join(TMP_DIR, "grouped.json")
        ex3 = EX.export_shots([pr_grp], ["PRB_ALIGN"], p3, "P1", campaign_path=None, require_metadata_id=True)
        got_grp = np.frombuffer(base64.b64decode(ex3["pubs"][0]["cells_b64"]), dtype=np.uint8).astype(np.int64)
        og_grp = AN.order_guard(got_grp, float(c43["order_guard"]["z"]), float(c43["order_guard"]["frac"]))
        # Also test sorted cells of a keyed distribution (uniform 0..255 sorted)
        x_sorted = np.sort(rng.integers(0, 256, size=8192, dtype=np.int64))
        og_sorted = AN.order_guard(x_sorted, float(c43["order_guard"]["z"]), float(c43["order_guard"]["frac"]))
        checks["grouped_and_sorted_rows_flagged_by_order_guard"] = {
            "ok": bool(og_grp["flag"]) and bool(og_sorted["flag"]),
            "from_counts_order_guard_flag": og_grp["flag"],
            "sorted_8192_order_guard_flag": og_sorted["flag"],
        }

        # Helper to assert refusal
        def expect_refuse(label, fn):
            try:
                fn()
                return {"ok": False, "error": "DID NOT REFUSE"}
            except (ValueError, TypeError, RuntimeError) as exc:
                return {"ok": True, "exc_type": type(exc).__name__, "msg": str(exc)[:180]}

        # 4. Refusal tests in export_shots
        refusals = {}

        # 4a. Mismatched shot counts between ca and cb
        pr_diff_n = make_pub_result(np.zeros(100, np.int64), np.zeros(99, np.int64), mid="X")
        refusals["diff_ca_cb_shots"] = expect_refuse(
            "diff_ca_cb_shots",
            lambda: EX.export_shots([pr_diff_n], ["X"], os.path.join(TMP_DIR, "r1.json"), "A"),
        )

        # 4b. Wrong register name (cb missing -> renamed to cx)
        pr_bad_reg = make_pub_result(np.zeros(64, np.int64), np.zeros(64, np.int64), mid="X", reg_b="cx")
        refusals["wrong_register_name"] = expect_refuse(
            "wrong_register_name",
            lambda: EX.export_shots([pr_bad_reg], ["X"], os.path.join(TMP_DIR, "r2.json"), "A"),
        )

        # 4c. Wrong bit width (5 bits instead of 4)
        pr_bad_bits = make_pub_result(np.zeros(64, np.int64), np.zeros(64, np.int64), mid="X", ma=5)
        refusals["wrong_bit_width"] = expect_refuse(
            "wrong_bit_width",
            lambda: EX.export_shots([pr_bad_bits], ["X"], os.path.join(TMP_DIR, "r3.json"), "A"),
        )

        # 4d. Non-0d PUB shape
        pr_2d = make_pub_result(np.zeros(64, np.int64), np.zeros(64, np.int64), mid="X", shape_2d=True)
        refusals["non_0d_pub_shape"] = expect_refuse(
            "non_0d_pub_shape",
            lambda: EX.export_shots([pr_2d], ["X"], os.path.join(TMP_DIR, "r4.json"), "A"),
        )

        # 4e. Bitstring corruption (get_bitstrings disagrees with BitArray.array)
        class CorruptBitArray:
            def __init__(self, real_ba):
                self.array = real_ba.array
                self.num_bits = real_ba.num_bits
                self.num_shots = real_ba.num_shots
                self.shape = real_ba.shape
                self._bs = list(real_ba.get_bitstrings())
                # Flip 1 bit in shot 0 bitstring only
                s0 = self._bs[0]
                self._bs[0] = ("1" if s0[0] == "0" else "0") + s0[1:]

            def get_bitstrings(self):
                return self._bs

        bad_ba = CorruptBitArray(make_bitarray_from_ints(np.arange(16, dtype=np.int64), 4))
        good_bb = make_bitarray_from_ints(np.arange(16, dtype=np.int64), 4)
        pr_corrupt_bs = types.SimpleNamespace(
            data=types.SimpleNamespace(ca=bad_ba, cb=good_bb),
            metadata={"circuit_metadata": {"id": "X"}},
        )
        refusals["bitstring_packing_corruption"] = expect_refuse(
            "bitstring_packing_corruption",
            lambda: EX.export_shots([pr_corrupt_bs], ["X"], os.path.join(TMP_DIR, "r5.json"), "A"),
        )

        # 4f. Metadata ID mismatch
        pr_meta_bad = make_pub_result(np.zeros(64, np.int64), np.zeros(64, np.int64), mid="OTHER")
        refusals["metadata_id_mismatch"] = expect_refuse(
            "metadata_id_mismatch",
            lambda: EX.export_shots([pr_meta_bad], ["X"], os.path.join(TMP_DIR, "r6.json"), "A"),
        )

        # 4g. Missing metadata ID when require_metadata_id=True
        pr_meta_none = make_pub_result(np.zeros(64, np.int64), np.zeros(64, np.int64), mid=None)
        refusals["metadata_id_missing_required"] = expect_refuse(
            "metadata_id_missing_required",
            lambda: EX.export_shots([pr_meta_none], ["X"], os.path.join(TMP_DIR, "r7.json"), "A",
                                    require_metadata_id=True),
        )

        # 4h. Duplicate IDs
        refusals["duplicate_ids"] = expect_refuse(
            "duplicate_ids",
            lambda: EX.export_shots([pr, pr], ["DUP", "DUP"], os.path.join(TMP_DIR, "r8.json"), "A"),
        )

        # 4i. PUB count != ID count
        refusals["pub_id_count_mismatch"] = expect_refuse(
            "pub_id_count_mismatch",
            lambda: EX.export_shots([pr], ["X1", "X2"], os.path.join(TMP_DIR, "r9.json"), "A"),
        )

        # 4j. Registered Job A PUB order shuffled
        ids_A = EX.pub_ids(REG_V43, "A")
        ids_A_swapped = [ids_A[1], ids_A[0]] + ids_A[2:]
        prs_A = [make_pub_result(np.zeros(16, np.int64), np.zeros(16, np.int64), mid=cid) for cid in ids_A_swapped]
        refusals["registered_pub_order_swapped"] = expect_refuse(
            "registered_pub_order_swapped",
            lambda: EX.export_shots(prs_A, ids_A_swapped, os.path.join(TMP_DIR, "r10.json"), "A",
                                    campaign_path=REG_V43, require_metadata_id=True),
        )

        # 4k. operator_v41.reorder_to_registered refuses swapped returned metadata order
        ids_B = EX.pub_ids(REG_V43, "B")
        sub_B = list(reversed(ids_B))
        prs_B_swapped = [make_pub_result(np.zeros(16, np.int64), np.zeros(16, np.int64), mid=cid) for cid in sub_B]
        prs_B_swapped[0], prs_B_swapped[1] = prs_B_swapped[1], prs_B_swapped[0]
        refusals["operator_v41_returned_order_swapped"] = expect_refuse(
            "operator_v41_returned_order_swapped",
            lambda: OP.reorder_to_registered(prs_B_swapped, sub_B, ids_B),
        )

        # 5. Wrong shot count vs registered Job A -> analyst marks INCOMPLETE and blocks all certifications
        jobA_pubs = EX.registered_pubs(c43, "A")
        prs_A_short = []
        for idx, (cid, shots, _role) in enumerate(jobA_pubs):
            n_use = shots - 1 if idx == 0 else shots  # 1 shot short on first KAT
            prs_A_short.append(
                make_pub_result(rng.integers(0, 16, n_use), rng.integers(0, 16, n_use), mid=cid)
            )
        p_short = os.path.join(TMP_DIR, "shots_A_short.json")
        EX.export_shots(prs_A_short, ids_A, p_short, "A", campaign_path=REG_V43, require_metadata_id=True)
        actx = AN.verify_inputs(
            os.path.join(R6, "w11_campaign_v4/analyst_view.json"),
            REG_V43,
            os.path.join(R6, "w10_tools/analyst/prereg_rule_s_v3.json"),
            os.path.join(R6, "w10_tools/analyst/rule_s_v3.py"),
            csha,
        )
        dec_short = AN.analyze_job(actx, p_short)
        wrong_shots_blocked = (
            dec_short["job_flags"]["complete"] is False
            and ids_A[0] in dec_short["job_flags"]["short_ids"]
            and dec_short["tables"][ids_A[0]]["status"] == "INCOMPLETE"
            and all(not t["certified"] for t in dec_short["tables"].values())
        )
        checks["wrong_shot_count_blocked_by_analyst"] = {
            "ok": wrong_shots_blocked,
            "complete": dec_short["job_flags"]["complete"],
            "short_ids": dec_short["job_flags"]["short_ids"],
            "status_first_pub": dec_short["tables"][ids_A[0]]["status"],
        }

        # 6. Corrupted cells_b64 in exported JSON refused by analyst cells_from_b64
        with open(p_short) as fh:
            d_cor = json.load(fh)
        raw0 = bytearray(base64.b64decode(d_cor["pubs"][0]["cells_b64"]))
        raw0[0] ^= 0x01
        d_cor["pubs"][0]["cells_b64"] = base64.b64encode(bytes(raw0)).decode("ascii")
        p_cor = os.path.join(TMP_DIR, "shots_A_corrupt.json")
        with open(p_cor, "w") as fh:
            json.dump(d_cor, fh)
        refusals["cells_b64_sha256_corruption_in_analyst"] = expect_refuse(
            "cells_b64_sha256_corruption_in_analyst",
            lambda: AN.analyze_job(actx, p_cor),
        )

        all_ok = all(v["ok"] for v in checks.values()) and all(v["ok"] for v in refusals.values())
        out = {
            "test": "t2_export_shots",
            "ok": all_ok,
            "checks": checks,
            "refusals": refusals,
            "n_checks_pass": sum(v["ok"] for v in checks.values()),
            "n_checks_total": len(checks),
            "n_refusals_pass": sum(v["ok"] for v in refusals.values()),
            "n_refusals_total": len(refusals),
        }
        with open(OUT_JSON, "w") as fh:
            json.dump(out, fh, indent=1)
        print(json.dumps({
            "ok": all_ok,
            "checks": f"{out['n_checks_pass']}/{out['n_checks_total']}",
            "refusals": f"{out['n_refusals_pass']}/{out['n_refusals_total']}",
        }, indent=2))
        return 0 if all_ok else 1
    finally:
        if os.path.exists(TMP_DIR):
            shutil.rmtree(TMP_DIR)


if __name__ == "__main__":
    sys.exit(main())
