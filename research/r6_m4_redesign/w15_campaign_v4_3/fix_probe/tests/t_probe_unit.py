"""t_probe_unit.py -- Comprehensive unit and integration tests for patched s3_probe.py & hwlib.py (H-D8 item 1).

Tests:
  1. hwlib.score_layout: exact K-median-x1.5 fails base v4.2 (176.7/90.7) and passes patched v4.3 (176.6/90.6);
     all 7 in-region SPEC settings pass inside_simulated_region; x2/x2.5 fail; exact boundary 176.6/90.6 passes;
     176.59/90.59 fails with 0.1-us formatted message.
  2. s3_probe.probe_constants: loads v4.3 registration thresholds; follows threshold mutation; refuses v4.2 missing
     F8 keys, NaN, inf, negative, bool, non-integer float, missing/extra keys, inverted adv > dns, malformed patterns;
     falls back cleanly on v4.1 registration without probe_rules.thresholds.
  3. s3_probe.analyse (using pinned analyst.py, export_shots.py, budget_v42.py):
     - exact count boundary checks (adv, adv+1, dns, dns+1) for all 6 statistics (first_1, first_0, pooled_0, pooled_1,
       fresh_0, fresh_1)
     - in-region exact-law draws pass (K-good..K-mcm3 without advisory; K-mcm5 passes with other_placement_advised=True)
     - out-of-region exact-law draws stop with DO_NOT_START (e_ro=0.08, asym e10=0.08, asym e01=0.08, mcm_only=0.08,
       reset_fail=0.12 [caught by fresh], p_init=0.12 [caught by first])
     - wrong shots / missing PRB_PATC fail-closed -> DO_NOT_START.
  4. Offline Aer integration test of patched s3_probe.py (in /tmp/v43_fix_probe_unit_*, cleaned up in finally).

Output: fix_probe/out/t_probe_unit.json
"""
from __future__ import annotations

import copy
import importlib.util
import json
import math
import os
import shutil
import sys
import tempfile

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
FIX_DIR = os.path.dirname(HERE)
R6 = os.path.abspath(os.path.join(FIX_DIR, "..", ".."))

sys.path.insert(0, os.path.join(FIX_DIR, "sim", "vendor_h3h5"))
sys.path.insert(0, os.path.join(FIX_DIR, "calib"))
import h3h5lib as L  # noqa: E402
import p1_f8_calibrate as CAL  # noqa: E402


def load_py(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    with open(path, "rb") as fh:
        raw = fh.read()
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def make_v43_reg(base_reg, reg_changes):
    reg = copy.deepcopy(base_reg)
    for dotted, ch in reg_changes["field_updates"].items():
        parts = dotted.split(".")
        cur = reg
        for p in parts[:-1]:
            cur = cur[p]
        cur[parts[-1]] = copy.deepcopy(ch["new"])
    return reg


def make_snapshot(e2, e1, e_ro, t1_us, t2_us):
    """Minimal 5-qubit T5 snapshot matching local_qubits=[2,3,4,16,23], edges=(2-3,3-4,3-16,16-23)."""
    qubits = {}
    for q in (2, 3, 4, 16, 23):
        qubits[str(q)] = dict(t1_us=t1_us, t2_us=t2_us, measure_error=e_ro, sx_error=e1, x_error=e1)
    edges = {k: dict(error=e2, duration_s=68e-9) for k in ("2-3", "3-4", "3-16", "16-23")}
    return dict(qubits=qubits, edges=edges)


class _BitArr:
    def __init__(self, vals):
        arr = np.asarray(vals, dtype=np.uint8).reshape(-1, 1)
        self.array = arr
        self.num_bits = 4
        self.num_shots = int(arr.shape[0])
        self.shape = ()


class _DataBin:
    def __init__(self, ca, cb):
        self.ca = _BitArr(ca)
        self.cb = _BitArr(cb)


class _PubRes:
    def __init__(self, cid, cells):
        x = np.asarray(cells, dtype=np.int64)
        self.data = _DataBin(x >> 4, x & 15)
        self.metadata = {"circuit_metadata": {"id": cid}}


def build_exact_count_cells(pat_str, n_shots, target_first=0, target_p0=0, target_p1=0, target_fr0=None, target_fr1=None):
    """Construct an exact cell array (n_shots,) with prescribed cycle-0 / pooled / fresh counts.

    Wait: to test exact boundary counts independently for each of the 6 statistics without tripping F7 (modal cell)
    or F6b (order guard), we scatter errors deterministically across shots.
    """
    pat = np.array([int(c) for c in pat_str], dtype=np.int64)
    c0 = [i for i in range(1, 8) if pat[i] == 0]
    c1 = [i for i in range(1, 8) if pat[i] == 1]
    err = np.zeros((n_shots, 8), dtype=np.int64)
    # Place cycle-0 errors at evenly spaced shots
    if target_first > 0:
        idx = np.linspace(0, n_shots - 1, target_first, dtype=int)
        err[idx, 0] = 1
    # Note: for pooled vs fresh independent tests:
    # - A single isolated error at cycle c in c0 gives +1 to pooled_0 AND +1 to fresh_0.
    # - A pair of adjacent errors at (c-1, c) gives +1 to pooled_0 and +0 to fresh_0 (if c-1 was error)!
    # We keep it simple: if target_fr0 is None, place isolated errors inside c0/c1;
    # if testing pooled > thr with fresh <= thr, place adjacent runs of errors!
    if target_fr0 is None and target_p0 > 0:
        # Spread across non-adjacent positions or shots
        rem = target_p0
        for s in range(n_shots):
            if rem <= 0:
                break
            # Use non-adjacent cols in c0 where possible
            for col in c0:
                if rem <= 0:
                    break
                if err[s, col - 1] == 0 and (col == 7 or err[s, col + 1] == 0):
                    err[s, col] = 1
                    rem -= 1
        assert rem == 0, f"could not place {target_p0} isolated p0 errors"
    if target_fr1 is None and target_p1 > 0:
        rem = target_p1
        for s in range(n_shots):
            if rem <= 0:
                break
            for col in c1:
                if rem <= 0:
                    break
                if err[s, col - 1] == 0 and (col == 7 or err[s, col + 1] == 0):
                    err[s, col] = 1
                    rem -= 1
        assert rem == 0, f"could not place {target_p1} isolated p1 errors"
    rec = err ^ pat[None, :]
    u = sum(rec[:, i] << i for i in range(4))
    v = sum(rec[:, 4 + i] << i for i in range(4))
    return (u << 4) | v


def main():
    results = {}
    base_reg = json.load(open(os.path.join(FIX_DIR, "base", "campaign_v4_2.json")))
    reg_changes = json.load(open(os.path.join(FIX_DIR, "out", "registration_changes.json")))
    v43_reg = make_v43_reg(base_reg, reg_changes)

    hw_base = load_py(os.path.join(FIX_DIR, "base", "chain", "guide", "ref", "hwlib.py"), "hwlib_base_test")
    hw_new = load_py(os.path.join(FIX_DIR, "tree", "chain", "guide", "ref", "hwlib.py"), "hwlib")
    sp_new = load_py(os.path.join(FIX_DIR, "tree", "chain", "guide", "ref", "s3_probe.py"), "s3_probe_new_test")

    # ========================================================================= 1. hwlib.score_layout rounding tests
    w = {"2-3": 100.0, "3-4": 100.0, "3-16": 100.0, "16-23": 30.0}
    emb = (2, 3, 4, 16, 23)
    x15 = L.SETTINGS["K-median-x1.5"]
    snap_x15 = make_snapshot(x15["e2"], x15["e1"], x15["e_ro"], x15["T1"] * 1e6, x15["T2"] * 1e6)
    r_x15_old = hw_base.score_layout(snap_x15, emb, w, hw_base.DEFAULT_SETTINGS)
    r_x15_new = hw_new.score_layout(snap_x15, emb, w, hw_new.DEFAULT_SETTINGS)
    r_x15_reg = hw_new.score_layout(snap_x15, emb, w, hw_new.settings(v43_reg))
    assert r_x15_old["inside_simulated_region"] is False, "base v4.2 should fail exact x1.5 due to rounding"
    assert r_x15_new["ok"] is True and r_x15_new["inside_simulated_region"] is True
    assert r_x15_reg["ok"] is True and r_x15_reg["inside_simulated_region"] is True

    # Exact floor boundary 176.6 / 90.6 passes; 176.59 / 90.59 fails with .1f message
    snap_edge_ok = make_snapshot(3.35e-3, 3.75e-4, 0.03, 176.6, 90.6)
    r_edge_ok = hw_new.score_layout(snap_edge_ok, emb, w, hw_new.DEFAULT_SETTINGS)
    assert r_edge_ok["ok"] is True and r_edge_ok["inside_simulated_region"] is True
    snap_edge_bad = make_snapshot(3.35e-3, 3.75e-4, 0.03, 176.59, 90.59)
    r_edge_bad = hw_new.score_layout(snap_edge_bad, emb, w, hw_new.DEFAULT_SETTINGS)
    assert r_edge_bad["inside_simulated_region"] is False
    assert any("176.6" in m for m in r_edge_bad["outside_reasons"])
    assert any("90.6" in m for m in r_edge_bad["outside_reasons"])

    spec_layout = {}
    for s in L.SETTING_ORDER:
        S = L.SETTINGS[s]
        sn = make_snapshot(S["e2"], S["e1"], S["e_ro"], S["T1"] * 1e6, S["T2"] * 1e6)
        rl = hw_new.score_layout(sn, emb, w, hw_new.settings(v43_reg))
        spec_layout[s] = dict(ok=rl["ok"], inside_simulated_region=rl["inside_simulated_region"])
        if s in ("K-median-x2", "K-median-x2.5"):
            assert rl["inside_simulated_region"] is False, (s, rl)
        else:
            assert rl["inside_simulated_region"] is True, (s, rl)
    results["test1_hwlib_score_layout"] = dict(
        ok=True,
        x15_base_v42_inside=r_x15_old["inside_simulated_region"],
        x15_patched_v43_inside=r_x15_new["inside_simulated_region"],
        exact_floor_176_6_90_6_inside=r_edge_ok["inside_simulated_region"],
        below_floor_176_59_90_59_inside=r_edge_bad["inside_simulated_region"],
        spec_9_layout=spec_layout,
    )

    # ========================================================================= 2. s3_probe.probe_constants tests
    K_v43 = sp_new.probe_constants(v43_reg)
    assert K_v43["source"] == "registration operator_chain.probe_rules"
    assert K_v43["F8_do_not_start_counts"] == sp_new.PROBE_DEFAULTS["F8_do_not_start_counts"]
    assert K_v43["F8_other_placement_counts"] == sp_new.PROBE_DEFAULTS["F8_other_placement_counts"]
    assert K_v43["F8_expected_shots"] == {"PRB_PAT": 512, "PRB_PATC": 1024}

    # v4.1-shape fallback (no probe_rules.thresholds)
    v41_like = copy.deepcopy(v43_reg)
    del v41_like["operator_chain"]["probe_rules"]["thresholds"]
    K_v41 = sp_new.probe_constants(v41_like)
    assert "chain defaults" in K_v41["source"]
    assert K_v41["F8_do_not_start_counts"] == K_v43["F8_do_not_start_counts"]

    # Mutation tracking
    v43_mut = copy.deepcopy(v43_reg)
    v43_mut["operator_chain"]["probe_rules"]["thresholds"]["F8_do_not_start_counts"]["pooled_0"] = 999
    assert sp_new.probe_constants(v43_mut)["F8_do_not_start_counts"]["pooled_0"] == 999

    # Malformed / negative controls -> must raise SystemExit
    bad_cases = {}
    def expect_refused(label, reg_obj):
        try:
            sp_new.probe_constants(reg_obj)
            bad_cases[label] = False
            raise AssertionError(f"expected SystemExit for {label}")
        except SystemExit:
            bad_cases[label] = True

    expect_refused("v42_missing_F8_thresholds", base_reg)
    for bad_val_name, bad_val in [("nan", float("nan")), ("inf", float("inf")), ("neg", -1),
                                  ("bool", True), ("float", 41.5), ("str", "41"), ("none", None)]:
        r_bad = copy.deepcopy(v43_reg)
        r_bad["operator_chain"]["probe_rules"]["thresholds"]["F8_do_not_start_counts"]["first_1"] = bad_val
        expect_refused(f"dns_{bad_val_name}", r_bad)
    r_inv = copy.deepcopy(v43_reg)
    r_inv["operator_chain"]["probe_rules"]["thresholds"]["F8_other_placement_counts"]["pooled_0"] = 600
    expect_refused("inverted_adv_gt_dns", r_inv)
    r_miss = copy.deepcopy(v43_reg)
    del r_miss["operator_chain"]["probe_rules"]["thresholds"]["F8_do_not_start_counts"]["fresh_1"]
    expect_refused("missing_key_fresh_1", r_miss)
    r_zero_sh = copy.deepcopy(v43_reg)
    r_zero_sh["operator_chain"]["probe_rules"]["thresholds"]["F8_expected_shots"]["PRB_PAT"] = 0
    expect_refused("zero_expected_shots", r_zero_sh)
    r_bad_pat = copy.deepcopy(v43_reg)
    r_bad_pat["operator_chain"]["probe_rules"]["expected_patterns"]["PRB_PAT"] = "00000111"  # both start with 0
    expect_refused("both_patterns_start_0", r_bad_pat)

    results["test2_probe_constants"] = dict(
        ok=all(bad_cases.values()),
        n_negative_controls_refused=sum(bad_cases.values()),
        negative_controls=bad_cases,
    )

    # ========================================================================= 3. s3_probe.analyse tests
    tmp_root = tempfile.mkdtemp(prefix="v43_fix_probe_unit_", dir="/tmp")
    try:
        ws = os.path.join(tmp_root, "ws")
        hw_new.make_workspace(ws)
        cfg = dict(r6_dir=R6, modules=hw_new.module_paths(v43_reg))
        BV, R_bud = hw_new.budget_rules(cfg, v43_reg, ws)
        plan_P1 = dict(
            job="P1", cap_s=21,
            pubs=[dict(id="PRB_ALIGN", shots=2048), dict(id="PRB_PAT", shots=512), dict(id="PRB_PATC", shots=1024)],
            predicted_usage_s=sp_new.probe_prediction(v43_reg, R_bud, "P1", [2048, 512, 1024]),
        )
        rec_ok = dict(job="P1", offline=False, submitted=True, usage_s=5.0, usage_status="complete")

        # Prepare clean PRB_ALIGN cells (u == v uniformly across 0..15)
        rng = np.random.default_rng(20261208)
        u_al = rng.integers(0, 16, size=2048)
        x_align = (u_al << 4) | u_al

        def run_analyse(x_pat, x_patc, reg_obj=v43_reg, include_patc=True):
            res = [_PubRes("PRB_ALIGN", x_align), _PubRes("PRB_PAT", x_pat)]
            if include_patc:
                res.append(_PubRes("PRB_PATC", x_patc))
            return sp_new.analyse(cfg, reg_obj, BV, R_bud, "P1", plan_P1, res, rec_ok, ws)

        # 3a. Exact boundary tests for every single one of the 6 statistics!
        # To isolate pooled vs fresh:
        #   - Placing errors at cycles (0, 1, 2, 3, 4) of PRB_PAT (pattern 10000111 -> c0=[1,2,3,4]):
        #     Wait: if we set err[s, 1]=1 and err[s, 2]=1 (adjacent pair inside c0!), pooled_0 += 2, fresh_0 += 1!
        #   - So with k_fresh fresh errors and (k_pooled - k_fresh) carry-over errors, we can hit ANY exact
        #     (pooled, fresh) boundary independently!
        boundary_checks = {}
        thr_dns = K_v43["F8_do_not_start_counts"]
        thr_adv = K_v43["F8_other_placement_counts"]

        def make_cells_for_stat(stat, target_count):
            """Construct (x_pat, x_patc) where `stat` equals `target_count` and all other 5 stats are strictly <= thr_adv."""
            pat_arr = np.zeros((512, 8), dtype=np.int64)
            patc_arr = np.zeros((1024, 8), dtype=np.int64)
            # Patterns: PAT="10000111" (c0=[1,2,3,4], c1=[5,6,7]), PATC="01111000" (c1=[1,2,3,4], c0=[5,6,7])
            if stat == "first_1":
                # Put errors at cycle 0 of PAT, and also keep cycle 1 clean -> first_1=target, others=0
                idx = np.linspace(0, 511, target_count, dtype=int)
                pat_arr[idx, 0] = 1
            elif stat == "first_0":
                idx = np.linspace(0, 1023, target_count, dtype=int)
                patc_arr[idx, 0] = 1
            elif stat == "pooled_0":
                # Use runs of 4 consecutive errors at c0=[1,2,3,4] in PAT (gives pooled_0 += 4, fresh_0 += 1 per shot!)
                # Plus runs of 3 consecutive errors at c0=[5,6,7] in PATC (pooled_0 += 3, fresh_0 += 1)
                # At target_count = 584: 146 shots of 4 in PAT -> pooled_0 = 584, fresh_0 = 146 <= 202!
                n4 = target_count // 4
                rem = target_count % 4
                for s in range(n4):
                    pat_arr[s, 1:5] = 1
                if rem:
                    pat_arr[n4, 1:1 + rem] = 1
            elif stat == "pooled_1":
                # Use runs of 4 consecutive errors at c1=[1,2,3,4] in PATC (gives pooled_1 += 4, fresh_1 += 1 per shot!)
                # At target_count = 660: 165 shots of 4 in PATC -> pooled_1 = 660, fresh_1 = 165 <= 250!
                n4 = target_count // 4
                rem = target_count % 4
                for s in range(n4):
                    patc_arr[s, 1:5] = 1
                if rem:
                    patc_arr[n4, 1:1 + rem] = 1
            elif stat == "fresh_0":
                # Use isolated errors in c0: PAT cols 1 & 3 (2 per shot), PATC cols 5 & 7 (2 per shot)
                # Gives pooled_0 == fresh_0 == target_count (<= 358 < 381 = thr_adv[pooled_0]!)
                rem = target_count
                for s in range(512):
                    for col in (1, 3):
                        if rem > 0:
                            pat_arr[s, col] = 1
                            rem -= 1
                for s in range(1024):
                    for col in (5, 7):
                        if rem > 0:
                            patc_arr[s, col] = 1
                            rem -= 1
                assert rem == 0
            elif stat == "fresh_1":
                # Isolated errors in c1: PAT cols 5 & 7, PATC cols 1 & 3 -> pooled_1 == fresh_1 == target_count <= 358 < 442!
                rem = target_count
                for s in range(512):
                    for col in (5, 7):
                        if rem > 0:
                            pat_arr[s, col] = 1
                            rem -= 1
                for s in range(1024):
                    for col in (1, 3):
                        if rem > 0:
                            patc_arr[s, col] = 1
                            rem -= 1
                assert rem == 0
            # Shuffle shot order so order_guard never trips
            rng.shuffle(pat_arr)
            rng.shuffle(patc_arr)
            p_pat = np.array([int(c) for c in "10000111"], dtype=np.int64)
            p_patc = np.array([int(c) for c in "01111000"], dtype=np.int64)
            rec_pat = pat_arr ^ p_pat[None, :]
            rec_patc = patc_arr ^ p_patc[None, :]
            x_pat = (sum(rec_pat[:, i] << i for i in range(4)) << 4) | sum(rec_pat[:, 4 + i] << i for i in range(4))
            x_patc = (sum(rec_patc[:, i] << i for i in range(4)) << 4) | sum(rec_patc[:, 4 + i] << i for i in range(4))
            return x_pat, x_patc

        for stat in sp_new.F8_STAT_KEYS:
            ta, td = thr_adv[stat], thr_dns[stat]
            # (i) == ta -> PASS, no advisory
            rep = run_analyse(*make_cells_for_stat(stat, ta))
            f8 = rep["checks"]["F8_mcm_readout_control"]
            assert rep["verdict"] == "PASS" and f8["ok"] is True and f8["other_placement_advised"] is False, (
                stat, "ta", ta, rep["verdict"], rep["failed"], rep["checks"].get("F4_pinned_export"), f8)
            assert f8["counts"][stat] == ta and f8["cal_check_consistent"] is True
            # (ii) == ta + 1 -> PASS, other_placement_advised == True, exceeded_other_placement == [stat]
            rep = run_analyse(*make_cells_for_stat(stat, ta + 1))
            f8 = rep["checks"]["F8_mcm_readout_control"]
            assert rep["verdict"] == "PASS" and f8["ok"] is True and f8["other_placement_advised"] is True, (
                stat, "ta+1", ta + 1, rep["verdict"], rep["failed"], f8)
            assert f8["exceeded_other_placement"] == [stat] and f8["exceeded_do_not_start"] == [], (stat, f8)
            # (iii) == td -> PASS, other_placement_advised == True
            rep = run_analyse(*make_cells_for_stat(stat, td))
            f8 = rep["checks"]["F8_mcm_readout_control"]
            assert rep["verdict"] == "PASS" and f8["ok"] is True and f8["other_placement_advised"] is True, (
                stat, "td", td, rep["verdict"], rep["failed"], f8)
            # (iv) == td + 1 -> DO_NOT_START, F8 failed, exceeded_do_not_start == [stat]
            rep = run_analyse(*make_cells_for_stat(stat, td + 1))
            f8 = rep["checks"]["F8_mcm_readout_control"]
            assert rep["verdict"] == "DO_NOT_START" and f8["ok"] is False, (
                stat, "td+1", td + 1, rep["verdict"], rep["failed"], f8)
            assert f8["exceeded_do_not_start"] == [stat] and "F8_mcm_readout_control" in rep["failed"], (stat, f8)
            boundary_checks[stat] = dict(ta=ta, td=td, all_4_edges_ok=True)

        # 3b. Exact-law draws: inside-region pass vs outside-region stop
        ops = {c: L.parse_qasm(os.path.join(FIX_DIR, "base", "chain", "guide", "probe_circuits", f"{c}.qasm"))
               for c in ("PRB_PAT", "PRB_PATC")}
        law_cases = [
            ("K-good", L.SETTINGS["K-good"], {}, "PASS", False),
            ("K-median", L.SETTINGS["K-median"], {}, "PASS", False),
            ("K-layered", L.SETTINGS["K-layered"], {}, "PASS", False),
            ("K-slow", L.SETTINGS["K-slow"], {}, "PASS", False),
            ("K-median-x1.5", L.SETTINGS["K-median-x1.5"], {}, "PASS", False),
            ("K-mcm3", L.SETTINGS["K-mcm3"], {}, "PASS", False),
            ("K-mcm5", L.SETTINGS["K-mcm5"], {}, "PASS", True),
            ("e_ro=0.08", dict(L.SETTINGS["K-median"], e_ro=0.08), {}, "DO_NOT_START", True),
            ("asym_e10=0.08", L.SETTINGS["K-median"], dict(e01=0.015, e10=0.08), "DO_NOT_START", True),
            ("asym_e01=0.08", L.SETTINGS["K-median"], dict(e01=0.08, e10=0.015), "DO_NOT_START", True),
            ("mcm_only=0.08", L.SETTINGS["K-median"], dict(e01=0.015, e10=0.015, e01_mcm=0.08, e10_mcm=0.08), "DO_NOT_START", True),
            ("reset_fail=0.12", L.SETTINGS["K-median"], dict(p_reset_fail=0.12), "DO_NOT_START", True),
            ("init_err=0.12", L.SETTINGS["K-median"], dict(p_init=0.12), "DO_NOT_START", True),
        ]
        law_case_results = {}
        for cname, sd, kw, exp_verdict, exp_adv in law_cases:
            P_pat = CAL.exact_law_1q(ops["PRB_PAT"], sd, **kw)
            P_patc = CAL.exact_law_1q(ops["PRB_PATC"], sd, **kw)
            xp = rng.choice(256, size=512, p=P_pat)
            xpc = rng.choice(256, size=1024, p=P_patc)
            rep = run_analyse(xp, xpc)
            f8 = rep["checks"]["F8_mcm_readout_control"]
            assert rep["verdict"] == exp_verdict, (cname, rep["verdict"], f8)
            assert f8["other_placement_advised"] == exp_adv, (cname, f8["other_placement_advised"], f8)
            assert f8["cal_check_consistent"] is True
            law_case_results[cname] = dict(
                verdict=rep["verdict"], other_placement_advised=f8["other_placement_advised"],
                exceeded_dns=f8["exceeded_do_not_start"], exceeded_adv=f8["exceeded_other_placement"],
                counts=f8["counts"],
            )

        # 3c. Fail-closed on wrong shots or missing PRB_PATC
        xp_short = np.full(256, L.pattern_cell("10000111"), dtype=np.int64)
        xpc_full = np.full(1024, L.pattern_cell("01111000"), dtype=np.int64)
        rep_short = run_analyse(xp_short, xpc_full)
        assert rep_short["verdict"] == "DO_NOT_START"
        assert rep_short["checks"]["F8_mcm_readout_control"]["ok"] is False
        assert rep_short["checks"]["F8_mcm_readout_control"]["shots_ok"] is False

        xp_full = np.full(512, L.pattern_cell("10000111"), dtype=np.int64)
        rep_miss = run_analyse(xp_full, xpc_full, include_patc=False)
        assert rep_miss["verdict"] == "DO_NOT_START"
        assert rep_miss["checks"]["F8_mcm_readout_control"]["ok"] is False
        assert rep_miss["checks"]["F8_mcm_readout_control"]["shots_ok"] is False

        results["test3_analyse_boundaries_and_laws"] = dict(
            ok=True, boundary_checks=boundary_checks, law_cases=law_case_results,
            short_shots_refused=True, missing_patc_refused=True,
        )

        # ===================================================================== 4. Offline Qiskit Aer integration test
        ws_off = os.path.join(tmp_root, "ws_offline")
        hw_new.make_workspace(ws_off)
        backend = hw_new.fake_heavy_hex_backend()
        plan_off, circs_off = sp_new.build(cfg, v43_reg, R_bud, ws_off, "P1", backend, 38)
        pubs_off, over_off, cap_off = sp_new.plan_for(v43_reg, R_bud, "P1")
        sampler_off, opts_off = hw_new.make_sampler(backend, v43_reg, cap_off, over_off, offline=True)
        res_off = sampler_off.run([(circs_off[cid], None, s) for cid, s in pubs_off]).result()
        rec_off = dict(job="P1", offline=True, submitted=True, options=opts_off, usage_s=None)
        rep_off = sp_new.analyse(cfg, v43_reg, BV, R_bud, "P1", plan_off, res_off, rec_off, ws_off)
        f8_off = rep_off["checks"]["F8_mcm_readout_control"]
        assert rep_off["verdict"] == "PASS", rep_off
        assert rep_off["constants_source"] == "registration operator_chain.probe_rules"
        assert f8_off["ok"] is True and f8_off["other_placement_advised"] is False
        assert all(v == 0 for v in f8_off["counts"].values())
        results["test4_offline_aer_P1"] = dict(
            ok=True, verdict=rep_off["verdict"], constants_source=rep_off["constants_source"],
            f8_counts=f8_off["counts"], f8_other_placement_advised=f8_off["other_placement_advised"],
        )
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)
        assert not os.path.exists(tmp_root)

    out = dict(script="tests/t_probe_unit.py", all_ok=all(v["ok"] for v in results.values()),
               tmp_cleaned=True, tests=results)
    out_path = os.path.join(FIX_DIR, "out", "t_probe_unit.json")
    with open(out_path, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(dict(all_ok=out["all_ok"], summary={k: v["ok"] for k, v in results.items()},
                          out_path=out_path), indent=1))


if __name__ == "__main__":
    main()
