#!/usr/bin/env python3
"""Independent V-eval6 H8 Test 5: P1 Probe Offline Aer Execution & Exact F8 Boundary Threshold Flips."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from qiskit.primitives.containers import BitArray, DataBin, PrimitiveResult, SamplerPubResult

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REG_V43 = os.path.join(R6, "w15_campaign_v4_3/campaign_v4_3.json")
REG_V43_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
PKG = os.path.join(R6, "w15_campaign_v4_3/USER_PACKAGE")
G = os.path.join(PKG, "guide/ref")
LAUNCHER = os.path.join(G, "verified_run.py")
PY = sys.executable
TMP_DIR = "/tmp/v43_eval6_h8_probe"
OUT_JSON = os.path.join(R6, "verification/v_eval6_parts/H8/out/t5_probe_f8.json")


def load_json(p: str):
    with open(p) as fh:
        return json.load(fh)


def load_mod(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    with open(path, "rb") as fh:
        exec(compile(fh.read(), path, "exec"), mod.__dict__)
    return mod


def run_cli(script_path: str, args: list[str], expect: int | None = 0):
    cmd = [PY, "-I", "-B", LAUNCHER, script_path] + args
    env = {
        "PATH": "/usr/bin:/bin",
        "OMP_NUM_THREADS": "2",
        "VECLIB_MAXIMUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "2",
        "HOME": os.environ.get("HOME", "/tmp"),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=TMP_DIR, env=env)
    out = (r.stdout + "\n" + r.stderr).strip()
    if expect is not None and r.returncode != expect:
        raise RuntimeError(f"CLI failed: exit={r.returncode} expected={expect}\n{out[-1200:]}")
    return r.returncode, out


def bits_to_pub_result(bits_2d: np.ndarray, cid: str) -> SamplerPubResult:
    """bits_2d: shape (N, 8) with columns ca[0..3], cb[0..3]."""
    u = np.zeros(bits_2d.shape[0], dtype=np.uint8)
    v = np.zeros(bits_2d.shape[0], dtype=np.uint8)
    for i in range(4):
        u |= (bits_2d[:, i].astype(np.uint8) << i)
        v |= (bits_2d[:, 4 + i].astype(np.uint8) << i)
    ba = BitArray(u.reshape(-1, 1), num_bits=4)
    bb = BitArray(v.reshape(-1, 1), num_bits=4)
    return SamplerPubResult(DataBin(ca=ba, cb=bb, shape=()), metadata={"circuit_metadata": {"id": cid}})


def make_clean_align(N: int = 2048, seed: int = 12345) -> SamplerPubResult:
    rng = np.random.default_rng(seed)
    u = rng.integers(0, 16, size=N, dtype=np.uint8)
    ba = BitArray(u.reshape(-1, 1), num_bits=4)
    bb = BitArray(u.copy().reshape(-1, 1), num_bits=4)
    return SamplerPubResult(DataBin(ca=ba, cb=bb, shape=()), metadata={"circuit_metadata": {"id": "PRB_ALIGN"}})


def make_isolated_f8_p1_result(stat_name: str, target_count: int, pat_str: str = "10000111", patc_str: str = "01111000"):
    """Construct exact P1 PrimitiveResult where ONLY `stat_name` has count == target_count
    and all other 5 F8 statistics remain strictly below their thresholds, with clean F5/F6/F7."""
    n_pat, n_patc = 512, 1024
    p_pat = np.array([int(c) for c in pat_str], dtype=np.uint8)    # 1 0 0 0 0 1 1 1
    p_patc = np.array([int(c) for c in patc_str], dtype=np.uint8)  # 0 1 1 1 1 0 0 0
    b_pat = np.tile(p_pat, (n_pat, 1))
    b_patc = np.tile(p_patc, (n_patc, 1))

    def spaced_indices(n: int, k: int) -> np.ndarray:
        if k <= 0:
            return np.zeros(0, dtype=int)
        return np.linspace(0, n - 1, k, dtype=int)

    if stat_name == "first_1":
        # PRB_PAT cycle 0 is '1' (512 shots); cycle 1 is '0' with no error so other 5 stats stay 0
        assert target_count <= n_pat
        for r in spaced_indices(n_pat, target_count):
            b_pat[r, 0] ^= 1
    elif stat_name == "first_0":
        # PRB_PATC cycle 0 is '0' (1024 shots); cycle 1 is '1' with no error so other 5 stats stay 0
        assert target_count <= n_patc
        for r in spaced_indices(n_patc, target_count):
            b_patc[r, 0] ^= 1
    elif stat_name == "pooled_0":
        # PRB_PAT cycles 1,2,3,4 are ALL '0': flipping 4 consecutive cycles adds +4 pooled_0 and only +1 fresh_0!
        q, rem = divmod(target_count, 4)
        n_rows = q + (1 if rem else 0)
        assert n_rows <= n_pat
        rows = spaced_indices(n_pat, n_rows)
        for idx, r in enumerate(rows):
            k_bits = 4 if idx < q else rem
            for c in range(1, 1 + k_bits):
                b_pat[r, c] ^= 1
    elif stat_name == "pooled_1":
        # PRB_PATC cycles 1,2,3,4 are ALL '1': flipping 4 consecutive cycles adds +4 pooled_1 and only +1 fresh_1!
        q, rem = divmod(target_count, 4)
        n_rows = q + (1 if rem else 0)
        assert n_rows <= n_patc
        rows = spaced_indices(n_patc, n_rows)
        for idx, r in enumerate(rows):
            k_bits = 4 if idx < q else rem
            for c in range(1, 1 + k_bits):
                b_patc[r, c] ^= 1
    elif stat_name == "fresh_0":
        # Isolated 0-errors: in PRB_PAT cycles 1 and 3 are '0' separated by clean cycle 2 (+2 fresh_0, +2 pooled_0 per row)
        q, rem = divmod(target_count, 2)
        n_rows = q + (1 if rem else 0)
        assert n_rows <= n_pat
        rows = spaced_indices(n_pat, n_rows)
        for idx, r in enumerate(rows):
            b_pat[r, 1] ^= 1
            if idx < q:
                b_pat[r, 3] ^= 1
    elif stat_name == "fresh_1":
        # Isolated 1-errors: in PRB_PATC cycles 1 and 3 are '1' separated by clean cycle 2 (+2 fresh_1, +2 pooled_1 per row)
        q, rem = divmod(target_count, 2)
        n_rows = q + (1 if rem else 0)
        assert n_rows <= n_patc
        rows = spaced_indices(n_patc, n_rows)
        for idx, r in enumerate(rows):
            b_patc[r, 1] ^= 1
            if idx < q:
                b_patc[r, 3] ^= 1
    else:
        raise ValueError(stat_name)

    return PrimitiveResult(
        [
            make_clean_align(2048),
            bits_to_pub_result(b_pat, "PRB_PAT"),
            bits_to_pub_result(b_patc, "PRB_PATC"),
        ],
        metadata={},
    )


def main() -> int:
    if os.path.exists(TMP_DIR):
        shutil.rmtree(TMP_DIR)
    os.makedirs(TMP_DIR, mode=0o700)

    try:
        # 1. Create throwaway re-blinded instance + workspace via verified_run
        inst = os.path.join(TMP_DIR, "inst")
        run_cli(os.path.join(PKG, "secrets/reblind_v4x.py"), [
            "prepare", "--registration", REG_V43, "--registration-sha256", REG_V43_SHA, "--out", inst
        ])
        derived_sha = load_json(os.path.join(inst, "INSTANCE.json"))["derived_sha256"]
        ws = os.path.join(TMP_DIR, "ws_probe")
        run_cli(os.path.join(G, "s0_preflight.py"), [
            "--ws", ws, "--rehearsal", "--instance", inst, "--campaign-sha256", derived_sha
        ])

        # 2. Real offline Qiskit Aer P1 and P1b runs via CLI s3_probe.py
        offline_tests = {}
        for pjob in ("P1", "P1b"):
            rc, out = run_cli(os.path.join(G, "s3_probe.py"), [
                "--ws", ws, "offline", "--job", pjob, "--qubit", "38"
            ], expect=0)
            rep = load_json(os.path.join(ws, "operator/probe", f"{pjob}_report_offline.json"))["report"]
            row = {
                "ok": rc == 0 and rep["verdict"] == "PASS" and rep["failed"] == []
                      and rep["constants_source"] == "registration operator_chain.probe_rules",
                "verdict": rep["verdict"],
                "failed": rep["failed"],
                "constants_source": rep["constants_source"],
            }
            if pjob == "P1":
                f8 = rep["checks"]["F8_mcm_readout_control"]
                f5 = rep["checks"]["F5_row_alignment"]
                row.update(
                    f5_frac_u_eq_v=f5["frac_u_equals_v"],
                    f8_ok=f8["ok"],
                    f8_cal_check_consistent=f8["cal_check_consistent"],
                    f8_counts=f8["counts"],
                    f8_samples=f8["samples"],
                    f8_exceeded_dns=f8["exceeded_do_not_start"],
                    f8_exceeded_adv=f8["exceeded_other_placement"],
                )
                row["ok"] = row["ok"] and f8["ok"] and f8["cal_check_consistent"] and (f5["frac_u_equals_v"] == 1.0)
            offline_tests[pjob] = row

        # 3. Exact boundary threshold flip tests on all 6 F8 stats (DO_NOT_START & advisory)
        sys.path.insert(0, G)
        H = load_mod(os.path.join(G, "hwlib.py"), "hwlib_t5")
        S3 = load_mod(os.path.join(G, "s3_probe.py"), "s3_probe_t5")

        cfg = H.load_config(ws)
        campaign, _, _ = H.load_campaign(cfg)
        BV, R = H.budget_rules(cfg, campaign, ws)
        plan = load_json(os.path.join(ws, "operator/probe/P1_plan.json"))
        K = S3.probe_constants(campaign)
        thr_dns = K["F8_do_not_start_counts"]
        thr_adv = K["F8_other_placement_counts"]
        record_online_like = {"job": "P1", "offline": False, "submitted": True, "usage_s": 5.0, "usage_status": "complete"}

        dns_boundary = {}
        adv_boundary = {}

        for stat in S3.F8_STAT_KEYS:
            # 3a. DO_NOT_START boundary: thr vs thr + 1
            t_val = int(thr_dns[stat])
            res_at = make_isolated_f8_p1_result(stat, t_val)
            rep_at = S3.analyse(cfg, campaign, BV, R, "P1", plan, res_at, record_online_like, ws)
            f8_at = rep_at["checks"]["F8_mcm_readout_control"]

            res_over = make_isolated_f8_p1_result(stat, t_val + 1)
            rep_over = S3.analyse(cfg, campaign, BV, R, "P1", plan, res_over, record_online_like, ws)
            f8_over = rep_over["checks"]["F8_mcm_readout_control"]

            ok_dns = (
                f8_at["counts"][stat] == t_val
                and f8_at["cal_check_consistent"] is True
                and rep_at["verdict"] == "PASS"
                and f8_at["ok"] is True
                and f8_at["exceeded_do_not_start"] == []
                and f8_over["counts"][stat] == t_val + 1
                and f8_over["cal_check_consistent"] is True
                and rep_over["verdict"] == "DO_NOT_START"
                and f8_over["ok"] is False
                and f8_over["exceeded_do_not_start"] == [stat]
                and rep_over["failed"] == ["F8_mcm_readout_control"]
            )
            dns_boundary[stat] = {
                "ok": ok_dns,
                "threshold": t_val,
                "at_threshold": {
                    "count": f8_at["counts"][stat],
                    "all_counts": f8_at["counts"],
                    "verdict": rep_at["verdict"],
                    "f8_ok": f8_at["ok"],
                    "exceeded_dns": f8_at["exceeded_do_not_start"],
                },
                "at_threshold_plus_1": {
                    "count": f8_over["counts"][stat],
                    "all_counts": f8_over["counts"],
                    "verdict": rep_over["verdict"],
                    "f8_ok": f8_over["ok"],
                    "exceeded_dns": f8_over["exceeded_do_not_start"],
                    "failed": rep_over["failed"],
                },
            }

            # 3b. Advisory (other_placement_counts) boundary: thr_adv vs thr_adv + 1
            a_val = int(thr_adv[stat])
            res_a_at = make_isolated_f8_p1_result(stat, a_val)
            rep_a_at = S3.analyse(cfg, campaign, BV, R, "P1", plan, res_a_at, record_online_like, ws)
            f8_a_at = rep_a_at["checks"]["F8_mcm_readout_control"]

            res_a_over = make_isolated_f8_p1_result(stat, a_val + 1)
            rep_a_over = S3.analyse(cfg, campaign, BV, R, "P1", plan, res_a_over, record_online_like, ws)
            f8_a_over = rep_a_over["checks"]["F8_mcm_readout_control"]

            ok_adv = (
                f8_a_at["counts"][stat] == a_val
                and rep_a_at["verdict"] == "PASS"
                and f8_a_at["other_placement_advised"] is False
                and f8_a_at["exceeded_other_placement"] == []
                and f8_a_over["counts"][stat] == a_val + 1
                and rep_a_over["verdict"] == "PASS"  # advisory only!
                and f8_a_over["other_placement_advised"] is True
                and f8_a_over["exceeded_other_placement"] == [stat]
            )
            adv_boundary[stat] = {
                "ok": ok_adv,
                "threshold": a_val,
                "at_threshold": {
                    "count": f8_a_at["counts"][stat],
                    "verdict": rep_a_at["verdict"],
                    "other_placement_advised": f8_a_at["other_placement_advised"],
                },
                "at_threshold_plus_1": {
                    "count": f8_a_over["counts"][stat],
                    "verdict": rep_a_over["verdict"],
                    "other_placement_advised": f8_a_over["other_placement_advised"],
                    "exceeded_adv": f8_a_over["exceeded_other_placement"],
                },
            }

        # 4. Extra P1 fail-closed checks: wrong shot count (511 on PRB_PAT), F5 misalignment, F7 reversed bits
        extra = {}
        # 4a. Wrong shot count on PRB_PAT (511 instead of 512)
        p_pat = np.array([int(c) for c in "10000111"], dtype=np.uint8)
        p_patc = np.array([int(c) for c in "01111000"], dtype=np.uint8)
        res_short = PrimitiveResult([
            make_clean_align(2048),
            bits_to_pub_result(np.tile(p_pat, (511, 1)), "PRB_PAT"),
            bits_to_pub_result(np.tile(p_patc, (1024, 1)), "PRB_PATC"),
        ], metadata={})
        rep_short = S3.analyse(cfg, campaign, BV, R, "P1", plan, res_short, record_online_like, ws)
        extra["wrong_shots_511"] = {
            "ok": (
                rep_short["verdict"] == "DO_NOT_START"
                and rep_short["checks"]["F8_mcm_readout_control"]["reason"] == "MISSING_OR_WRONG_SHOTS"
                and "F2_registers_and_shots" in rep_short["failed"]
                and "F8_mcm_readout_control" in rep_short["failed"]
            ),
            "verdict": rep_short["verdict"],
            "failed": rep_short["failed"],
            "f8_reason": rep_short["checks"]["F8_mcm_readout_control"].get("reason"),
        }

        # 4b. F5 row misalignment (independent u and v on PRB_ALIGN)
        rng = np.random.default_rng(777)
        ba_m = BitArray(rng.integers(0, 16, size=(2048, 1), dtype=np.uint8), num_bits=4)
        bb_m = BitArray(rng.integers(0, 16, size=(2048, 1), dtype=np.uint8), num_bits=4)
        pr_mis = SamplerPubResult(DataBin(ca=ba_m, cb=bb_m, shape=()), metadata={"circuit_metadata": {"id": "PRB_ALIGN"}})
        res_mis = PrimitiveResult([
            pr_mis,
            bits_to_pub_result(np.tile(p_pat, (512, 1)), "PRB_PAT"),
            bits_to_pub_result(np.tile(p_patc, (1024, 1)), "PRB_PATC"),
        ], metadata={})
        rep_mis = S3.analyse(cfg, campaign, BV, R, "P1", plan, res_mis, record_online_like, ws)
        extra["f5_misaligned_rows"] = {
            "ok": rep_mis["verdict"] == "DO_NOT_START" and "F5_row_alignment" in rep_mis["failed"],
            "verdict": rep_mis["verdict"],
            "frac_u_eq_v": rep_mis["checks"]["F5_row_alignment"]["frac_u_equals_v"],
            "failed": rep_mis["failed"],
        }

        # 4c. F7 swapped ca/cb registers on PRB_PAT
        p_pat_swapped = np.concatenate([p_pat[4:], p_pat[:4]])
        res_f7 = PrimitiveResult([
            make_clean_align(2048),
            bits_to_pub_result(np.tile(p_pat_swapped, (512, 1)), "PRB_PAT"),
            bits_to_pub_result(np.tile(p_patc, (1024, 1)), "PRB_PATC"),
        ], metadata={})
        rep_f7 = S3.analyse(cfg, campaign, BV, R, "P1", plan, res_f7, record_online_like, ws)
        extra["f7_swapped_registers"] = {
            "ok": (
                rep_f7["verdict"] == "DO_NOT_START"
                and "F7_bit_convention" in rep_f7["failed"]
                and "registers_swapped" in (rep_f7["checks"]["F7_bit_convention"]["per_pub"]["PRB_PAT"]["diagnosis"] or [])
            ),
            "verdict": rep_f7["verdict"],
            "diagnosis": rep_f7["checks"]["F7_bit_convention"]["per_pub"]["PRB_PAT"]["diagnosis"],
            "failed": rep_f7["failed"],
        }

        all_ok = (
            all(v["ok"] for v in offline_tests.values())
            and all(v["ok"] for v in dns_boundary.values())
            and all(v["ok"] for v in adv_boundary.values())
            and all(v["ok"] for v in extra.values())
        )
        out = {
            "test": "t5_probe_f8",
            "ok": all_ok,
            "offline_aer": offline_tests,
            "f8_do_not_start_boundary_6stats": dns_boundary,
            "f8_other_placement_boundary_6stats": adv_boundary,
            "extra_fail_closed": extra,
            "counts": {
                "offline_aer": f"{sum(v['ok'] for v in offline_tests.values())}/{len(offline_tests)}",
                "dns_boundary": f"{sum(v['ok'] for v in dns_boundary.values())}/{len(dns_boundary)}",
                "adv_boundary": f"{sum(v['ok'] for v in adv_boundary.values())}/{len(adv_boundary)}",
                "extra": f"{sum(v['ok'] for v in extra.values())}/{len(extra)}",
            },
        }
        with open(OUT_JSON, "w") as fh:
            json.dump(out, fh, indent=1)
        print(json.dumps({"ok": all_ok, "counts": out["counts"]}, indent=2))
        return 0 if all_ok else 1
    finally:
        if os.path.exists(TMP_DIR):
            shutil.rmtree(TMP_DIR)


if __name__ == "__main__":
    sys.exit(main())
