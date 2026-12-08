"""t_v431_unit.py -- Comprehensive unit & 10,000-draw parity regression tests for Campaign v4.3.1 (Decision H-D8a).
Tests every code & documentation fix in w16_campaign_v4_3_1/USER_PACKAGE/:
  1. L2-M2: s4g_referee & s4p_order public submission_B.json verification (missing, inside $WS/$INST, symlink, bad JSON,
            tampered mismatch -> PUBLIC_SUBMISSION_B_MISMATCH, valid public copy)
  2. H4-F1: budget_v42 direct post-hoc defense-in-depth + 10,000-trial finite in-cap parity with w15 budget_v42.py
  3. prejob_v431: L82 CALZXT_minus_CALZ_err key fix, NaN/inf/bool remaining_after_s & usage_s guards,
                  s3c_calib.independent_evaluate agreement, and 10,000-draw finite parity with w13 prejob_v41.py
  4. L1-N3: hwlib.submit_job refuses Job B on same-attempt user_recorded_release / sigma_seal_opened / foreign burn,
            allows identical-attempt targets_job_submission_intent retry
  5. L1-N4: referee_v42.unseal never calls open_sigma() when Gate A STOP, Job B C1 fail, Job B F13 fail, or Job B INVALID
  6. L2-N1..N5, L3-M1, L3-M3, REHEARSE N1-N3: CLI hint, docstrings, Korean translation, R9 box, provenance.
"""
import importlib.util
import json
import math
import os
import random
import shutil
import sys
import tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
INTEGRATE = os.path.dirname(HERE)
W16 = os.path.dirname(INTEGRATE)
R6 = os.path.dirname(W16)
W15 = os.path.join(R6, "w15_campaign_v4_3")
W13 = os.path.join(R6, "w13_campaign_v4_1")
PKG = os.path.join(W16, "USER_PACKAGE")
DRAFT = os.path.join(W16, "campaign_v4_3_1_DRAFT.json")
DRAFT_SHA = open(os.path.join(W16, "campaign_v4_3_1_DRAFT.sha256")).read().split()[0]
OUT_JSON = os.path.join(INTEGRATE, "out", "unit_test_report.json")


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def expect_exit(fn, substr):
    try:
        fn()
    except SystemExit as exc:
        msg = str(exc)
        assert substr in msg, f"Expected {substr!r} in SystemExit message, got: {msg!r}"
        return msg
    raise AssertionError(f"Expected SystemExit containing {substr!r}, but call succeeded")


def test_l2_m2(hwlib, s4g, s4p):
    tmp = tempfile.mkdtemp(prefix="v431_build_unit_l2m2_", dir="/tmp")
    try:
        ws = os.path.join(tmp, "ws")
        inst = os.path.join(tmp, "inst")
        rb = os.path.join(tmp, "rb")
        os.makedirs(os.path.join(ws, "publish"), exist_ok=True)
        os.makedirs(inst, exist_ok=True)
        os.makedirs(rb, exist_ok=True)
        cfg = {"instance": inst}
        rec = {"job": "B", "submitted_ids": ["T1", "T2"], "returned_metadata_ids": ["T1", "T2"], "ibm_job_id": "stub-1"}
        local_sub = os.path.join(ws, "publish", "submission_B.json")
        with open(local_sub, "w", encoding="utf-8") as fh:
            json.dump(rec, fh)
        pub_sub = os.path.join(rb, "submission_B.json")
        shutil.copyfile(local_sub, pub_sub)
        inst_sub = os.path.join(inst, "submission_B.json")
        shutil.copyfile(local_sub, inst_sub)
        tampered = os.path.join(rb, "tampered_dir", "submission_B.json")
        os.makedirs(os.path.dirname(tampered), exist_ok=True)
        with open(tampered, "w", encoding="utf-8") as fh:
            json.dump(dict(rec, submitted_ids=["T2", "T1"]), fh)
        bad_json = os.path.join(rb, "bad_dir", "submission_B.json")
        os.makedirs(os.path.dirname(bad_json), exist_ok=True)
        with open(bad_json, "w", encoding="utf-8") as fh:
            fh.write("{not valid json")
        list_json = os.path.join(rb, "list_dir", "submission_B.json")
        os.makedirs(os.path.dirname(list_json), exist_ok=True)
        with open(list_json, "w", encoding="utf-8") as fh:
            json.dump([1, 2, 3], fh)
        sym_ws = os.path.join(rb, "sym_dir", "submission_B.json")
        os.makedirs(os.path.dirname(sym_ws), exist_ok=True)
        os.symlink(local_sub, sym_ws)

        # s4g.public_values + require_public_submission
        expect_exit(lambda: s4g.public_values([local_sub], [], ws=ws, inst=inst), "outside $WS")
        expect_exit(lambda: s4g.public_values([inst_sub], [], ws=ws, inst=inst), "outside $INST")
        expect_exit(lambda: s4g.public_values([sym_ws], [], ws=ws, inst=inst), "outside $WS")
        expect_exit(lambda: s4g.public_values([bad_json], [], ws=ws, inst=inst), "not valid JSON")
        expect_exit(lambda: s4g.public_values([list_json], [], ws=ws, inst=inst), "JSON object")
        expect_exit(lambda: s4g.public_values([os.path.join(rb, "missing_dir", "submission_B.json")], [], ws=ws, inst=inst), "not found")
        expect_exit(lambda: s4g.require_public_submission(ws, cfg, "B", {}), "PUBLIC submission record")
        pub_tamp = s4g.public_values([tampered], [], ws=ws, inst=inst)
        expect_exit(lambda: s4g.require_public_submission(ws, cfg, "B", pub_tamp), "PUBLIC_SUBMISSION_B_MISMATCH")
        pub_ok = s4g.public_values([pub_sub], [], ws=ws, inst=inst)
        got = s4g.require_public_submission(ws, cfg, "B", pub_ok)
        assert got == rec

        # s4p.load_public_submission
        expect_exit(lambda: s4p.load_public_submission(ws, cfg, "B", None), "PUBLIC submission record")
        expect_exit(lambda: s4p.load_public_submission(ws, cfg, "B", local_sub), "outside $WS")
        expect_exit(lambda: s4p.load_public_submission(ws, cfg, "B", inst_sub), "outside $INST")
        expect_exit(lambda: s4p.load_public_submission(ws, cfg, "B", sym_ws), "outside $WS")
        expect_exit(lambda: s4p.load_public_submission(ws, cfg, "B", bad_json), "not valid JSON")
        expect_exit(lambda: s4p.load_public_submission(ws, cfg, "B", list_json), "JSON object")
        expect_exit(lambda: s4p.load_public_submission(ws, cfg, "B", tampered), "PUBLIC_SUBMISSION_B_MISMATCH")
        got2, sha2 = s4p.load_public_submission(ws, cfg, "B", pub_sub)
        assert got2 == rec and sha2 == hwlib.sha256_file(pub_sub)
        return {"ok": True, "checks": 16}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_h4_f1(bv_new, bv_old, campaign):
    R_new = bv_new.rules(campaign)
    R_old = bv_old.rules(campaign)
    assert R_new == R_old

    # 1. Forged submitted_cap > registered_cap
    for jname, jspec in R_new["jobs"].items():
        rcap = jspec["cap_s"]
        forged = rcap + 50
        assert bv_new.honoured(jspec, forged, 1.0) is False
        assert bv_new.honoured(jspec, forged, rcap + R_new["tol"] + 1.0) is False
        assert bv_new.after(R_new, jname, forged, 1.0) == "SUBMITTED_CAP_ABOVE_REGISTERED"
        assert bv_new.after(R_new, jname, forged, None) == "SUBMITTED_CAP_ABOVE_REGISTERED"

    # Clamping check via executed list in before()
    plan = bv_new.plan(R_new, [])
    dec_over = bv_new.before(R_new, plan, "A", [("P1", 50, 10.0), ("PRE", 35, 10.0)], 0.0, 500.0, 500.0)
    assert dec_over["submit"] is False and dec_over["reason"] == "SUBMITTED_CAP_ABOVE_REGISTERED"

    # 2. Invalid / non-finite / bool / negative submitted_cap
    bad_caps = [float("nan"), float("inf"), float("-inf"), -1, -0.01, True, False, None, "10"]
    for bc in bad_caps:
        assert bv_new.honoured(R_new["jobs"]["A"], bc, 10.0) is False
        assert bv_new.after(R_new, "A", bc, 10.0) == "SUBMITTED_CAP_INVALID"
        dec_bad = bv_new.before(R_new, plan, "A", [("P1", bc, 5.0), ("PRE", 35, 10.0)], 0.0, 500.0, 500.0)
        assert dec_bad["submit"] is False and dec_bad["reason"] == "SUBMITTED_CAP_INVALID"
        try:
            bv_new.counted_usage(R_new["jobs"]["A"], bc, 10.0)
            raise AssertionError(f"Expected BudgetError for submitted_cap={bc!r}")
        except bv_new.BudgetError:
            pass

    # 3. Non-finite prior_usage_s -> S_L invalid, never passes before()
    for bad_prior in (float("nan"), float("inf"), float("-inf"), -5.0, True):
        dec_p = bv_new.before(R_new, plan, "P1", [], bad_prior, 500.0, 500.0)
        assert dec_p["submit"] is False

    # 4. 10,000-trial random parity with w15 budget_v42.py on all finite 0 <= submitted_cap <= registered_cap
    rng = random.Random(20261208)
    job_names = list(R_new["jobs"].keys())
    diffs = 0
    for _ in range(10000):
        jn = rng.choice(job_names)
        rcap = R_new["jobs"][jn]["cap_s"]
        sub = rng.choice([0, rcap, max(0, rcap - rng.randint(0, rcap)), round(rng.uniform(0, rcap), 3)])
        u_kind = rng.choice(["normal", "over", "none", "nan", "neg", "inf"])
        if u_kind == "normal":
            u = round(rng.uniform(0.0, sub + 10.0), 3)
        elif u_kind == "over":
            u = round(rng.uniform(sub + 5.01, sub + 40.0), 3)
        elif u_kind == "none":
            u = None
        elif u_kind == "nan":
            u = float("nan")
        elif u_kind == "neg":
            u = -1.5
        else:
            u = float("inf")
        if bv_new.counted_usage(R_new["jobs"][jn], sub, u) != bv_old.counted_usage(R_old["jobs"][jn], sub, u):
            diffs += 1
        if bv_new.honoured(R_new["jobs"][jn], sub, u) != bv_old.honoured(R_old["jobs"][jn], sub, u):
            diffs += 1
        if bv_new.after(R_new, jn, sub, u) != bv_old.after(R_old, jn, sub, u):
            diffs += 1

    # Also test before() parity over 1,000 random plans/states
    before_diffs = 0
    for _ in range(1000):
        opt = [x for x in ("P1b", "P2") if rng.random() < 0.5]
        pl = bv_new.plan(R_new, opt)
        k = rng.randint(0, len(pl) - 1)
        nxt = pl[k]["name"]
        ex = []
        for jd in pl[:k]:
            nm = jd["name"]
            cap = R_new["jobs"][nm]["cap_s"]
            u = None if rng.random() < 0.1 else round(rng.uniform(0.0, cap + 3.0), 2)
            ex.append((nm, cap, u))
        prior = round(rng.uniform(0.0, 120.0), 2)
        rs = None if rng.random() < 0.05 else round(rng.uniform(100.0, 600.0), 2)
        rb = None if rng.random() < 0.05 else round(rng.uniform(100.0, 600.0), 2)
        if bv_new.before(R_new, pl, nxt, ex, prior, rs, rb) != bv_old.before(R_old, pl, nxt, ex, prior, rs, rb):
            before_diffs += 1

    assert diffs == 0 and before_diffs == 0, f"Parity mismatch: diffs={diffs}, before_diffs={before_diffs}"
    return {"ok": True, "parity_trials": 10000, "before_parity_trials": 1000, "diffs": diffs + before_diffs}


def _pack_pub(cid, arr):
    import base64, hashlib
    raw = np.asarray(arr, dtype=np.uint8).tobytes()
    return {
        "id": cid,
        "n": int(len(arr)),
        "cells_b64": base64.b64encode(raw).decode("ascii"),
        "cells_sha256": hashlib.sha256(raw).hexdigest(),
    }


def make_prejob_shots(rng, campaign, bad_modal=False, high_leak=False, high_q0=False, high_q1=False):
    n = 2048
    # KF0: 0..255, leakage cells: u = cell >> 4 in {8,12,14,15}, v = cell & 15 == 15
    kf0 = np.zeros(n, dtype=np.uint8)
    n_leak = rng.randint(93, 150) if high_leak else rng.randint(0, 95)
    leak_cells = [(u << 4) | 15 for u in (8, 12, 14, 15)]
    if n_leak > 0:
        kf0[:n_leak] = rng.choices(leak_cells, k=n_leak)
    if bad_modal:
        kf0[:] = 17
    # CALZ: 8-bit ints, expected 0
    p_z = rng.uniform(0.015, 0.04) if high_q0 else rng.uniform(0.001, 0.022)
    bits_z = (np.random.default_rng(rng.randint(0, 2**31 - 1)).random((n, 8)) < p_z).astype(np.uint8)
    calz = (bits_z @ (1 << np.arange(8, dtype=np.uint8))).astype(np.uint8)
    # CALT: expected 85 (01010101 -> bits[0..3]=1010 -> u=5, bits[4..7]=1010 -> v=5 -> cell 85)
    p_t = rng.uniform(0.025, 0.055) if high_q1 else rng.uniform(0.002, 0.038)
    bits_t = (np.random.default_rng(rng.randint(0, 2**31 - 1)).random((n, 8)) < p_t).astype(np.uint8)
    calt = ((bits_t @ (1 << np.arange(8, dtype=np.uint8))).astype(np.uint8) ^ np.uint8(85))
    # CALZXT: expected 0, slightly higher rate
    p_xt = p_z + rng.uniform(0.0, 0.02)
    bits_xt = (np.random.default_rng(rng.randint(0, 2**31 - 1)).random((n, 8)) < p_xt).astype(np.uint8)
    calzxt = (bits_xt @ (1 << np.arange(8, dtype=np.uint8))).astype(np.uint8)
    counts = {
        "KF0": np.bincount(kf0, minlength=256),
        "CALZ": np.bincount(calz, minlength=256),
        "CALT": np.bincount(calt, minlength=256),
        "CALZXT": np.bincount(calzxt, minlength=256),
    }
    export = {
        "job": "PRE",
        "exporter_sha256": campaign["pins"]["w10_tools/operator/export_shots.py"],
        "metadata_id_verified": True,
        "pubs": [
            _pack_pub("KF0", kf0),
            _pack_pub("CALZ", calz),
            _pack_pub("CALT", calt),
            _pack_pub("CALZXT", calzxt),
        ],
    }
    return export, counts


def test_prejob(pj_new, pj_old, s3c, campaign):
    rng = random.Random(20261209)
    # 1. Verify report() emits exact CALZXT_minus_CALZ_err (fixed L82 bug!)
    sf, counts = make_prejob_shots(rng, campaign)
    rep_new = pj_new.report(counts)
    rep_old = pj_old.report(counts)
    assert "CALZXT_minus_CALZ_err" not in rep_old, "Expected w13 prejob_v41 to still have L82 bug (untouched)"
    assert "CALZXT_minus_CALZ_err" in rep_new
    assert math.isclose(rep_new["CALZXT_minus_CALZ_err"], rep_new["CALZXT_err_rate"] - rep_new["CALZ_err_rate"],
                        rel_tol=0.0, abs_tol=1e-15)

    # 2. NaN / inf / bool / non-numeric remaining_after_s -> DO_NOT_START with P5_REMAINING_INVALID
    for bad_rem in (float("nan"), float("inf"), float("-inf"), True, False, "399"):
        ev = pj_new.evaluate(sf, campaign, usage_s=10.0, remaining_after_s=bad_rem)
        assert ev["verdict"] == "DO_NOT_START" and "P5_REMAINING_INVALID" in ev["reasons"], (bad_rem, ev)
        iv = s3c.independent_evaluate(sf, campaign["calibration_prejob"], 10.0, bad_rem)
        assert (ev["verdict"], sorted(ev["reasons"])) == (iv["verdict"], sorted(iv["reasons"])), (bad_rem, ev, iv)

    # 3. NaN / inf / negative / bool usage_s -> DO_NOT_START with P5_USAGE_MALFORMED
    for bad_u in (float("nan"), float("inf"), float("-inf"), -1.0, True, "10"):
        ev = pj_new.evaluate(sf, campaign, usage_s=bad_u, remaining_after_s=450.0)
        assert ev["verdict"] == "DO_NOT_START" and "P5_USAGE_MALFORMED" in ev["reasons"], (bad_u, ev)

    # 4. 10,000-draw random finite parity between prejob_v431.evaluate() and prejob_v41.evaluate()
    #    Use fast synthetic arrays covering thresholds 92/193/192, modal mismatches, usage & remaining boundaries.
    nprng = np.random.default_rng(20261208)
    diffs = 0
    s3c_diffs = 0
    leak_cells = np.array([(u << 4) | 15 for u in (8, 12, 14, 15)], dtype=np.uint8)
    pow2 = (1 << np.arange(8, dtype=np.uint8))
    for i in range(10000):
        n = 2048
        kf0 = np.zeros(n, dtype=np.uint8)
        nl = int(nprng.integers(85, 100)) if i % 2 == 0 else int(nprng.integers(0, 140))
        if nl > 0:
            kf0[:nl] = nprng.choice(leak_cells, size=nl)
        if i % 50 == 0:
            kf0[:] = 1
        pz = float(nprng.uniform(0.012, 0.020))
        pt = float(nprng.uniform(0.025, 0.040))
        pxt = float(nprng.uniform(0.010, 0.030))
        calz = ((nprng.random((n, 8)) < pz).astype(np.uint8) @ pow2).astype(np.uint8)
        calt = (((nprng.random((n, 8)) < pt).astype(np.uint8) @ pow2).astype(np.uint8) ^ np.uint8(85))
        calzxt = ((nprng.random((n, 8)) < pxt).astype(np.uint8) @ pow2).astype(np.uint8)
        s = {
            "job": "PRE",
            "exporter_sha256": campaign["pins"]["w10_tools/operator/export_shots.py"],
            "metadata_id_verified": True,
            "pubs": [
                _pack_pub("KF0", kf0),
                _pack_pub("CALZ", calz),
                _pack_pub("CALT", calt),
                _pack_pub("CALZXT", calzxt),
            ],
        }
        u = None if i % 40 == 1 else float(round(nprng.uniform(5.0, 44.0), 2))
        rem = None if i % 40 == 2 else float(round(nprng.uniform(390.0, 415.0), 2))
        e_new = pj_new.evaluate(s, campaign, usage_s=u, remaining_after_s=rem)
        e_old = pj_old.evaluate(s, campaign, usage_s=u, remaining_after_s=rem)
        if (e_new["verdict"] != e_old["verdict"] or e_new["reasons"] != e_old["reasons"] or
                e_new["statistics"] != e_old["statistics"]):
            diffs += 1
        for k, v in e_old["report_only"].items():
            if e_new["report_only"].get(k) != v:
                diffs += 1
        if "CALZXT_minus_CALZ_err" not in e_new["report_only"]:
            diffs += 1
        if i < 200:
            iv = s3c.independent_evaluate(s, campaign["calibration_prejob"], u, rem)
            if (iv["verdict"], sorted(iv["reasons"])) != (e_new["verdict"], sorted(e_new["reasons"])):
                s3c_diffs += 1

    assert diffs == 0 and s3c_diffs == 0, f"prejob parity failed: diffs={diffs}, s3c_diffs={s3c_diffs}"
    return {"ok": True, "parity_draws": 10000, "s3c_parity_draws": 200, "diffs": diffs + s3c_diffs}


def test_l1_n3(hwlib, campaign):
    tmp = tempfile.mkdtemp(prefix="v431_build_unit_l1n3_", dir="/tmp")
    try:
        inst = os.path.join(tmp, "inst")
        ws = os.path.join(tmp, "ws")
        os.makedirs(inst, exist_ok=True)
        os.makedirs(os.path.join(ws, "operator"), exist_ok=True)
        cfg = {"instance": inst, "attempt_id": "att_same_01", "campaign_sha256": DRAFT_SHA}
        ledger = os.path.join(inst, "USE_LEDGER.jsonl")

        class _DummySampler:
            def __init__(self):
                self.called = 0
            def run(self, pubs):
                self.called += 1
                raise RuntimeError("REACHED_SAMPLER")

        def reset_ledger(entries):
            with open(ledger, "w", encoding="utf-8") as fh:
                for e in entries:
                    fh.write(json.dumps(e) + "\n")
            ip = hwlib.intent_path(ws, "B")
            if os.path.exists(ip):
                os.remove(ip)

        # (i) same-attempt user_recorded_release (--record-burn) -> REFUSED for Job B
        reset_ledger([{"kind": "user_recorded_release", "burn": True, "attempt_id": "att_same_01", "what": "shared"}])
        sm = _DummySampler()
        expect_exit(lambda: hwlib.submit_job(ws, cfg, campaign, "B", sm, [], ["t"], {"cap_s": 200}), "instance is BURNED")
        assert sm.called == 0

        # (ii) same-attempt sigma_seal_opened -> REFUSED for Job B
        reset_ledger([{"kind": "sigma_seal_opened", "burn": True, "attempt_id": "att_same_01"}])
        sm = _DummySampler()
        expect_exit(lambda: hwlib.submit_job(ws, cfg, campaign, "B", sm, [], ["t"], {"cap_s": 200}), "instance is BURNED")
        assert sm.called == 0

        # (iii) foreign-attempt targets_job_submission_intent -> REFUSED for Job B
        reset_ledger([{"kind": "targets_job_submission_intent", "burn": True, "attempt_id": "att_other_99"}])
        sm = _DummySampler()
        expect_exit(lambda: hwlib.submit_job(ws, cfg, campaign, "B", sm, [], ["t"], {"cap_s": 200}), "instance is BURNED")
        assert sm.called == 0

        # (iv) same-attempt targets_job_submission_intent ONLY (void retry after dashboard check) -> passes burn guard
        reset_ledger([{"kind": "targets_job_submission_intent", "burn": True, "attempt_id": "att_same_01"}])
        sm = _DummySampler()
        msg = expect_exit(lambda: hwlib.submit_job(ws, cfg, campaign, "B", sm, [], ["t"], {"cap_s": 200}), "AMBIGUOUS (RuntimeError)")
        assert sm.called == 1 and "BURNED" not in msg
        return {"ok": True, "cases": 4}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_l1_n4(rv42, campaign):
    view_path = os.path.join(R6, "w11_campaign_v4", "analyst_view.json")
    ctx = rv42.Ctx42(DRAFT, DRAFT_SHA, R6, view_path)
    sealed_base = json.load(open(os.path.join(R6, "w8_hdirect", "referee_sealed", "sealed_manifest.json")))
    psi = {"circuits": {cid: info for cid, info in sealed_base["circuits"].items() if info["role"] != "target"}}

    called = {"n": 0}

    def sentinel_open_sigma():
        called["n"] += 1
        raise AssertionError("SIGMA MUST NOT OPEN!")

    # Preserve originals and test all 5 branches of referee_v42.unseal() directly against sentinel_open_sigma
    orig_gate = ctx.RV41.gate_decision_v41
    orig_val = ctx.RV41.job_b_validity_v41
    try:
        # Case 1: Job A C1 failed -> SIGMA must stay closed
        pre_a_bad = {
            "c1": {"A": {"ok": False, "reasons": ["DECODE_INTEGRITY_BAD_A"]}, "B": {"ok": True, "reasons": []}},
            "export": {"A": {"ok": True}, "B": {"ok": True}},
            "dup": None,
        }
        r1 = rv42.unseal(ctx, pre_a_bad, {"A": {}, "B": {}}, {"A": None, "B": None}, {"A": "", "B": ""},
                         psi, sentinel_open_sigma, {}, None, {"A": {}, "B": {}})
        assert r1["outcome"] == "no-conclusion" and called["n"] == 0

        # Stub gate A -> RUN_B for Cases 2, 3, 4
        ctx.RV41.gate_decision_v41 = lambda *a, **kw: {
            "action": "RUN_B", "frozen_action": "RUN_B", "reasons": [], "kat": {}, "kfg": {"alarm": False}
        }

        # Case 2: Job A RUN_B, Job B C1 failed -> SIGMA must stay closed
        pre_c1_fail = {
            "c1": {"A": {"ok": True, "reasons": []}, "B": {"ok": False, "reasons": ["DECODE_INTEGRITY_COMMITMENT_MISMATCH"]}},
            "export": {"A": {"ok": True}, "B": {"ok": True}},
            "dup": None,
        }
        r2 = rv42.unseal(ctx, pre_c1_fail, {"A": {}, "B": {}}, {"A": None, "B": None}, {"A": "", "B": ""},
                         psi, sentinel_open_sigma, {}, None, {"A": None, "B": None})
        assert r2["outcome"] == "no-conclusion" and r2["psi_phase"]["sigma_opened_after"] is False and called["n"] == 0

        # Case 3: Job A RUN_B, Job B F13 export fidelity failed -> SIGMA must stay closed
        pre_f13_fail = {
            "c1": {"A": {"ok": True, "reasons": []}, "B": {"ok": False, "reasons": ["EXPORT_FIDELITY_MISMATCH"]}},
            "export": {"A": {"ok": True}, "B": {"ok": False, "reasons": ["EXPORT_FIDELITY_MISMATCH"]}},
            "dup": None,
        }
        r3 = rv42.unseal(ctx, pre_f13_fail, {"A": {}, "B": {}}, {"A": None, "B": None}, {"A": "", "B": ""},
                         psi, sentinel_open_sigma, {}, None, {"A": None, "B": None})
        assert r3["outcome"] == "no-conclusion" and r3["psi_phase"]["sigma_opened_after"] is False and called["n"] == 0

        # Case 4: Job A RUN_B, Job B passes C1 & F13, but psi_phase marks Job B INVALID (e.g. PUB-order mismatch / KF-G)
        ctx.RV41.job_b_validity_v41 = lambda *a, **kw: (
            {"validity": "INVALID", "frozen_validity": "VALID", "reasons": ["PUB_ORDER_MISMATCH"], "warnings": []},
            {"K1": {"verdict": "PASS"}},
        )
        pre_clean = {
            "c1": {"A": {"ok": True, "reasons": []}, "B": {"ok": True, "reasons": []}},
            "export": {"A": {"ok": True}, "B": {"ok": True}},
            "dup": None,
        }
        r4 = rv42.unseal(ctx, pre_clean, {"A": {}, "B": {}}, {"A": None, "B": None}, {"A": "", "B": ""},
                         psi, sentinel_open_sigma, {"_missing": True}, None, {"A": None, "B": None})
        assert r4["outcome"] == "no-conclusion" and r4["psi_phase"]["validity"] == "INVALID"
        assert r4["psi_phase"]["sigma_opened_after"] is False and called["n"] == 0

        # Case 5: Gate A STOP -> SIGMA must stay closed
        ctx.RV41.gate_decision_v41 = lambda *a, **kw: {
            "action": "STOP", "frozen_action": "STOP", "reasons": ["KFG_ALARM"], "kat": {}, "kfg": {"alarm": True}
        }
        r5 = rv42.unseal(ctx, pre_clean, {"A": {}, "B": {}}, {"A": None, "B": None}, {"A": "", "B": ""},
                         psi, sentinel_open_sigma, {}, None, {"A": None, "B": None})
        assert r5["outcome"] == "no-conclusion" and r5["psi_phase"]["gate_action"] == "STOP"
        assert r5["psi_phase"]["sigma_opened_after"] is False and called["n"] == 0

        return {"ok": True, "cases": 5, "sentinel_calls": called["n"]}
    finally:
        ctx.RV41.gate_decision_v41 = orig_gate
        ctx.RV41.job_b_validity_v41 = orig_val


def test_docs_and_nits():
    s4d_txt = open(os.path.join(PKG, "guide/ref/s4d_submit.py"), encoding="utf-8").read()
    assert "next: s4e_fetch.py --ws $WS fetch --job {a.job}" in s4d_txt
    vr_txt = open(os.path.join(PKG, "guide/ref/verified_run.py"), encoding="utf-8").read()
    assert "prints the base sha256" not in vr_txt
    api_txt = open(os.path.join(PKG, "guide/ref/api_smoke.py"), encoding="utf-8").read()
    assert "guide section 4" in api_txt
    s4a_txt = open(os.path.join(PKG, "guide/ref/s4a_layout.py"), encoding="utf-8").read()
    assert "guide section 3" in s4a_txt
    guide_txt = open(os.path.join(PKG, "guide/OPERATOR_GUIDE_KO.md"), encoding="utf-8").read()
    assert "85 s가 남아" not in guide_txt
    assert "이미 85 s가 사용·산입되어" in guide_txt
    assert "REPORT_R9.md" in guide_txt and r"e_{01} \ge 0.45" in guide_txt
    assert "Claude Opus 5.5" in guide_txt and "Antigravity" in guide_txt and "Fable 5.2 Max" in guide_txt
    assert "$RH/inst_manual" in guide_txt and "research/r6_m4_redesign/MILESTONE_H.md" in guide_txt
    chk_txt = open(os.path.join(PKG, "guide/CHECKLIST_KO.md"), encoding="utf-8").read()
    assert "Claude Opus 5.5" in chk_txt and "Antigravity" in chk_txt and "Fable 5.2 Max" in chk_txt
    note_txt = open(os.path.join(PKG, "rule/RULE_V42_NOTE.md"), encoding="utf-8").read()
    assert "DRAFT" not in note_txt.splitlines()[0] and "v4.3.1" in note_txt
    rb_rule = json.load(open(os.path.join(PKG, "secrets/REBLIND_V4X_RULE.json"), encoding="utf-8"))
    assert "v4.3.1" in rb_rule["status"] and "w16_campaign_v4_3_1/integrate/tools/t_sigma_leak_enum.py" in rb_rule["checks"]["regression_test"]
    return {"ok": True, "checks": 14}


def main():
    campaign = json.load(open(DRAFT, encoding="utf-8"))
    sys.path.insert(0, os.path.join(PKG, "guide", "ref"))
    hwlib = load_mod("hwlib", os.path.join(PKG, "guide/ref/hwlib.py"))
    s4g = load_mod("s4g_referee", os.path.join(PKG, "guide/ref/s4g_referee.py"))
    s4p = load_mod("s4p_order", os.path.join(PKG, "guide/ref/s4p_order.py"))
    s3c = load_mod("s3c_calib", os.path.join(PKG, "guide/ref/s3c_calib.py"))
    bv_new = load_mod("budget_v42_new", os.path.join(PKG, "protocol42/budget_v42.py"))
    bv_old = load_mod("budget_v42_old", os.path.join(W15, "USER_PACKAGE/protocol42/budget_v42.py"))
    pj_new = load_mod("prejob_v431_new", os.path.join(PKG, "protocol42/prejob_v431.py"))
    pj_old = load_mod("prejob_v41_old", os.path.join(W13, "protocol/prejob_v41.py"))
    rv42 = load_mod("referee_v42_new", os.path.join(PKG, "protocol42/referee_v42.py"))

    res = {
        "L2_M2_public_submission_B": test_l2_m2(hwlib, s4g, s4p),
        "H4_F1_budget_v42": test_h4_f1(bv_new, bv_old, campaign),
        "prejob_v431": test_prejob(pj_new, pj_old, s3c, campaign),
        "L1_N3_burn_guard": test_l1_n3(hwlib, campaign),
        "L1_N4_sigma_stays_closed": test_l1_n4(rv42, campaign),
        "docs_and_nits": test_docs_and_nits(),
    }
    res["ok"] = all(v.get("ok") for v in res.values())
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    print(json.dumps(res, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
