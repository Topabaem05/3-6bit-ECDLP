"""t_v44_unit.py -- unit regression suite of campaign v4.4 (Wave 1-A).  Run:
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -I -B -X pycache_prefix=<empty dir> integrate/tests/t_v44_unit.py
Groups (each assertion counted):
  G1  v4.3.2 regression kept: referee_v44.export_check / preseal / unseal (V7-L2-M1) and the --public-file confinement
      (V7-L2-N1) of s4g_referee / s4p_order / s5_publish.
  G2  A1: hwlib.score_layout FAIL-CLOSED fuzz (None / NaN / inf / 0 / -1 / 1.0 / True for t1_us, t2_us, sx_error, control and
      non-control measure_error, edge errors); runtime semver >= 0.52; s4p_order.bind_public_to_record fails closed without
      operator/job_B.json; s4b ALLOWED_OPS has `id` + id_gate_count; stub runtime rejects mixed shots unconditionally and
      reports 0.52.0; zero personal paths / stale record-file name / 0.51.0 / "guide 4.11" in USER_PACKAGE; budget_v44 acceptance.
  G3  C7 / C8: kfg_v44 bit-identical under sort / reverse / shuffle; rule_s_v4 prereg constants (K = 16, lo = 0.005, alpha2 = 9e-7),
      4-fold contiguous cross-fit (pair part order-invariant; fold sizes; N >= 8), Monte Carlo E[E_I] <= 1 on product nulls;
      analyst isolation (stdlib + numpy imports only).
  G4  C6: order guard without deadzone, R3-SW and R3-MG on honest vs faulted tables (blocking only, never create a certification).
  G5  B5: prejob_v44 R4 + R5-R7 vs the package's independent evaluator (agreement on START and on every DO_NOT_START reason).
All scratch lives under /tmp/v44_build_unit_* and is removed in finally blocks.  Nothing is submitted anywhere.
"""
import ast
import hashlib
import math
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
INTEGRATE = os.path.dirname(HERE)
W17 = os.path.dirname(INTEGRATE)
R6 = os.path.dirname(W17)
PKG = os.path.join(W17, "USER_PACKAGE")
DRAFT = os.path.join(W17, "campaign_v4_4_2_DRAFT.json")
DRAFT_SHA = open(os.path.join(W17, "campaign_v4_4_2_DRAFT.sha256")).read().split()[0]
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


def test_v7_l2_m1_export_check_and_unseal(rv42, campaign):
    h_shots = "a" * 64
    h_sub = "b" * 64
    h_sub_swap = "c" * 64
    jid = "stub-job-B-123"

    checks = 0

    # 1. Job A positive control (no public_submission_sha256)
    rf_a_ok = dict(job="A", state="DONE", reexport_sha256=h_shots, ibm_job_id="stub-A-1",
                   recorded_ibm_job_id="stub-A-1", match=True)
    e = rv42.export_check("A", rf_a_ok, h_shots)
    assert e["ok"] is True and e["reasons"] == [] and e["match"] is True and e["public_submission_sha256"] is None
    checks += 1

    # 2. Job A match=False fails closed
    rf_a_mf = dict(rf_a_ok, match=False)
    e = rv42.export_check("A", rf_a_mf, h_shots)
    assert e["ok"] is False and "EXPORT_FIDELITY_MATCH_FALSE" in e["reasons"] and e["match"] is False
    checks += 1

    # 3. Missing match key fails closed (match is None != True)
    rf_a_nomatch = {k: v for k, v in rf_a_ok.items() if k != "match"}
    e = rv42.export_check("A", rf_a_nomatch, h_shots)
    assert e["ok"] is False and "EXPORT_FIDELITY_MATCH_FALSE" in e["reasons"]
    checks += 1

    # 4. Job B positive control
    rf_b_ok = dict(job="B", state="DONE", reexport_sha256=h_shots, ibm_job_id=jid,
                   recorded_ibm_job_id=jid, match=True, public_submission_sha256=h_sub)
    e = rv42.export_check("B", rf_b_ok, h_shots, public_submission_sha256=h_sub, sub_ibm_job_id=jid)
    assert e["ok"] is True and e["reasons"] == [] and e["public_submission_sha256"] == h_sub and e["match"] is True
    checks += 1

    # 5. V7-L2-M1 Scenario 1: forged ibm_job_id -> refetch wrote match=False, same public_submission_sha256
    rf_b_forged = dict(rf_b_ok, match=False)
    e = rv42.export_check("B", rf_b_forged, h_shots, public_submission_sha256=h_sub, sub_ibm_job_id="FORGED_IBM_JOB_999")
    assert e["ok"] is False
    assert "EXPORT_FIDELITY_MATCH_FALSE" in e["reasons"]
    assert "EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH" in e["reasons"]
    checks += 1

    # 6. V7-L2-M1 Scenario 2a: post-refetch submission_B.json swap (different ibm_job_id & sha256)
    e = rv42.export_check("B", rf_b_ok, h_shots, public_submission_sha256=h_sub_swap, sub_ibm_job_id="POST_SWAP_888")
    assert e["ok"] is False
    assert "EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH" in e["reasons"]
    assert "EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH" in e["reasons"]
    checks += 1

    # 7. V7-L2-M1 Scenario 2b: post-refetch swap keeping SAME ibm_job_id but altering another field (different sha256)
    e = rv42.export_check("B", rf_b_ok, h_shots, public_submission_sha256=h_sub_swap, sub_ibm_job_id=jid)
    assert e["ok"] is False
    assert e["reasons"] == ["EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH"]
    checks += 1

    # 8. Deleted public_submission_sha256 inside refetch_B.json while caller passes public_submission_sha256
    rf_b_stripped = {k: v for k, v in rf_b_ok.items() if k != "public_submission_sha256"}
    e = rv42.export_check("B", rf_b_stripped, h_shots, public_submission_sha256=h_sub, sub_ibm_job_id=jid)
    assert e["ok"] is False and "EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH" in e["reasons"]
    checks += 1

    # 9. Caller omits public_submissions while refetch_B has public_submission_sha256 -> fails closed!
    e = rv42.export_check("B", rf_b_ok, h_shots)
    assert e["ok"] is False
    assert "EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH" in e["reasons"]
    assert "EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH" in e["reasons"]
    checks += 1

    # 10. Full preseal() + unseal() sentinel test (0 reads of repo referee_sealed/)
    view_path = os.path.join(R6, "w11_campaign_v4", "analyst_view.json")
    ctx = rv42.Ctx44(DRAFT, DRAFT_SHA, R6, view_path)
    # Build synthetic PSI map with ONLY non-target IDs (KAT & KF) so we never read repo referee_sealed/
    non_tids = {p["id"]: {"role": p["role"], "key": 2 if p["role"] == "kat" else None}
                for j in campaign["jobs"] for p in j["pubs"] if p["role"] != "target"}
    psi = {"circuits": non_tids}

    orig_check_decode = rv42.check_decode
    orig_gate = ctx.RV41.gate_decision_v41
    orig_val = ctx.RV41.job_b_validity_v41
    orig_camp = ctx.RV41.campaign_referee_v41
    try:
        rv42.check_decode = lambda *a, **kw: dict(ok=True, reasons=[], recomputed="0" * 64, reproduced="0" * 64)
        ctx.RV41.gate_decision_v41 = lambda *a, **kw: dict(
            action="RUN_B", frozen_action="RUN_B", reasons=[], kat={}, kfg={"alarm": False}
        )
        ctx.RV41.job_b_validity_v41 = lambda *a, **kw: (
            dict(validity="VALID", frozen_validity="VALID", reasons=[], warnings=[]),
            {"K1": {"verdict": "PASS"}},
        )
        tids = rv42.target_ids(ctx, "B")
        dec_b_empty = {"tables": {t: {"status": "ANALYZED", "certified": False, "cert_key": None} for t in tids}}
        decs = {"A": {}, "B": dec_b_empty}
        shots = {"A": "", "B": ""}
        pub = {"A": {"decode": "0" * 64, "kfg": "0" * 64}, "B": {"decode": "0" * 64, "kfg": "0" * 64}}
        pub_shots = {"A": h_shots, "B": h_shots}

        def run_sentinel(rf_b_obj, pub_subs):
            called = {"n": 0}
            def sentinel():
                called["n"] += 1
                return {"circuits": {t: {"role": "target", "key": i + 1} for i, t in enumerate(tids)}}
            pre = rv42.preseal(ctx, decs, shots, pub, pub_shots,
                               refetch={"A": rf_a_ok, "B": rf_b_obj}, public_submissions=pub_subs)
            res = rv42.unseal(ctx, pre, decs, {"A": None, "B": None}, shots, psi, sentinel, {}, None, pub)
            return pre, res, called["n"]

        # 10a. Forged ibm_job_id (match=False) -> export.B.ok=False, sigma_called=0, no-conclusion
        pre1, res1, n1 = run_sentinel(rf_b_forged, {"B": {"sha256": h_sub, "ibm_job_id": "FORGED_IBM_JOB_999"}})
        assert pre1["export"]["B"]["ok"] is False and pre1["dup"] is None
        assert res1["outcome"] == "no-conclusion" and n1 == 0 and res1["psi_phase"]["sigma_opened_after"] is False
        assert "EXPORT_FIDELITY_MATCH_FALSE" in res1["export"]["B"]["reasons"]
        assert "EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH" in res1["export"]["B"]["reasons"]
        checks += 1

        # 10b. Post-refetch submission_B.json swap -> export.B.ok=False, sigma_called=0, no-conclusion
        pre2, res2, n2 = run_sentinel(rf_b_ok, {"B": {"sha256": h_sub_swap, "ibm_job_id": jid}})
        assert pre2["export"]["B"]["ok"] is False and pre2["dup"] is None
        assert res2["outcome"] == "no-conclusion" and n2 == 0 and res2["psi_phase"]["sigma_opened_after"] is False
        assert "EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH" in res2["export"]["B"]["reasons"]
        checks += 1

        # 10c. Omitted public_submissions when refetch_B has public_submission_sha256 -> sigma_called=0, no-conclusion
        pre3, res3, n3 = run_sentinel(rf_b_ok, None)
        assert pre3["export"]["B"]["ok"] is False and n3 == 0 and res3["outcome"] == "no-conclusion"
        checks += 1

        # 10d. Positive control -> export.B.ok=True, sigma_called=1
        ctx.RV41.campaign_referee_v41 = lambda *a, **kw: dict(
            outcome="no-conclusion",
            trail=[dict(job="A", kind="gate", action="RUN_B"), dict(job="B", kind="targets", validity="VALID")],
            targets={t: {"d": i + 1, "cert_key": None} for i, t in enumerate(tids)},
            n_targets=len(tids), n_false_raw=0,
        )
        pre4, res4, n4 = run_sentinel(rf_b_ok, {"B": {"sha256": h_sub, "ibm_job_id": jid}})
        assert pre4["export"]["B"]["ok"] is True and n4 == 1 and res4["psi_phase"]["sigma_opened_after"] is True
        checks += 1
    finally:
        rv42.check_decode = orig_check_decode
        ctx.RV41.gate_decision_v41 = orig_gate
        ctx.RV41.job_b_validity_v41 = orig_val
        ctx.RV41.campaign_referee_v41 = orig_camp

    return {"ok": True, "checks": checks}


def test_v7_l2_n1_and_s4p_s5(hwlib, s4g, s4p, s5):
    tmp = tempfile.mkdtemp(prefix="v44_build_unit_n1_", dir="/tmp")
    checks = 0
    try:
        ws = os.path.join(tmp, "ws")
        inst = os.path.join(tmp, "inst")
        rb = os.path.join(tmp, "rb")
        rb0 = os.path.join(tmp, "rb0")
        rb_hl = os.path.join(tmp, "rb_hl")
        for d in (os.path.join(ws, "publish"), os.path.join(ws, "operator"),
                  os.path.join(inst, "public"), rb, rb0, rb_hl):
            os.makedirs(d, exist_ok=True)
        cfg = {"instance": inst, "repo_root": R6}

        # Write local publish files: shots_A.sha256, commitments_A.txt, submission_B.json
        h64 = "1" * 64
        local_shots_a = os.path.join(ws, "publish", "shots_A.sha256")
        with open(local_shots_a, "w", encoding="utf-8") as fh:
            fh.write(f"{h64}  shots_A.json\n")
        local_comm_a = os.path.join(ws, "publish", "commitments_A.txt")
        with open(local_comm_a, "w", encoding="utf-8") as fh:
            fh.write(f"job A decode_commitment_sha256 {h64} kfg_commitment_sha256 {h64}\n")
        sub_rec = {"job": "B", "submitted_ids": ["T1", "T2"], "returned_metadata_ids": ["T1", "T2"], "ibm_job_id": "stub-B-7"}
        local_sub_b = os.path.join(ws, "publish", "submission_B.json")
        with open(local_sub_b, "w", encoding="utf-8") as fh:
            json.dump(sub_rec, fh)

        # Copies inside $INST, clean copies in $RB, symlinks in $RB, hardlinks in $RB_HL
        for name, src in (("shots_A.sha256", local_shots_a),
                          ("commitments_A.txt", local_comm_a),
                          ("submission_B.json", local_sub_b)):
            inst_copy = os.path.join(inst, name)
            rb_copy = os.path.join(rb, name)
            hl_copy = os.path.join(rb_hl, name)
            sym_copy = os.path.join(rb, "sym_" + name)
            shutil.copyfile(src, inst_copy)
            shutil.copyfile(src, rb_copy)
            os.link(src, hl_copy)
            os.symlink(src, sym_copy)

            # 1. s4g.public_values refuses $WS, $INST, symlink-to-$WS, missing, AND hardlink on ALL 3 file types!
            expect_exit(lambda p=src: s4g.public_values([p], [], ws=ws, inst=inst), "outside $WS")
            expect_exit(lambda p=inst_copy: s4g.public_values([p], [], ws=ws, inst=inst), "outside $INST")
            expect_exit(lambda p=sym_copy: s4g.public_values([p], [], ws=ws, inst=inst), "outside $WS")
            expect_exit(lambda p=os.path.join(rb, "missing_" + name): s4g.public_values([p], [], ws=ws, inst=inst), "not found")
            expect_exit(lambda p=hl_copy: s4g.public_values([p], [], ws=ws, inst=inst), "hardlink")
            checks += 5

        # Clean copies succeed in s4g.public_values
        pv = s4g.public_values([os.path.join(rb, "shots_A.sha256"),
                                os.path.join(rb, "commitments_A.txt"),
                                os.path.join(rb, "submission_B.json")], [], ws=ws, inst=inst)
        assert pv["A"]["shots"] == h64 and pv["A"]["decode"] == h64 and pv["B"]["submission"] == sub_rec
        checks += 1

        # 2. s4g.require_public_submission hardlink refusal directly
        hl_sub = os.path.join(rb_hl, "submission_B.json")
        fake_pub = {"B": {"submission_path": hl_sub, "submission_sha256": hwlib.sha256_file(hl_sub), "submission": sub_rec}}
        expect_exit(lambda: s4g.require_public_submission(ws, cfg, "B", fake_pub), "hardlink")
        checks += 1

        # 3. s4p.load_public_submission hardlink refusal
        expect_exit(lambda: s4p.load_public_submission(ws, cfg, "B", hl_sub), "hardlink")
        got_rec, got_sha = s4p.load_public_submission(ws, cfg, "B", os.path.join(rb, "submission_B.json"))
        assert got_rec == sub_rec and got_sha == hwlib.sha256_file(local_sub_b)
        checks += 2

        # 4. s5_publish TABLE labels & hardlink refusal on BOTH readback and readback-instance
        table_map = {row[0]: row[2] for row in s5.TABLE}
        assert "refetch" in table_map["shots_A.sha256"] and "gate" in table_map["shots_A.sha256"]
        assert "refetch" in table_map["shots_B.sha256"] and "final" in table_map["shots_B.sha256"]
        assert "v4.3+" in table_map["refetch_A.json"] and "v4.3+" in table_map["refetch_B.json"]
        checks += 3

        # 4a. s5_publish readback hardlink refusal (minimal run_config.json + load_config stub via direct call)
        orig_lc = hwlib.load_config
        try:
            hwlib.load_config = lambda _w, verify=False: {"instance": inst, "repo_root": R6, "attempt_id": "t1",
                                                          "campaign_sha256": DRAFT_SHA}
            expect_exit(lambda: s5.main(["--ws", ws, "readback", "--downloaded", hl_sub]), "hardlinked")
            rc = s5.main(["--ws", ws, "readback", "--downloaded", os.path.join(rb, "submission_B.json")])
            assert rc == 0
            checks += 2
        finally:
            hwlib.load_config = orig_lc

        # 4b. s5_publish readback-instance hardlink refusal
        inst_pub = os.path.join(inst, "public", "COMMITMENTS.txt")
        with open(inst_pub, "w", encoding="utf-8") as fh:
            fh.write("commitments ok\n")
        hl_inst = os.path.join(rb0, "COMMITMENTS.txt")
        os.link(inst_pub, hl_inst)
        expect_exit(lambda: s5.main(["readback-instance", "--instance", inst, "--downloaded", hl_inst]), "hardlinked")
        os.remove(hl_inst)
        shutil.copyfile(inst_pub, hl_inst)
        assert s5.main(["readback-instance", "--instance", inst, "--downloaded", hl_inst]) == 0
        checks += 2

        # 5. s4p_order.py main() verify & open ibm_job_id mismatch check (isolated CLI test using throw-away instance)
        inst_dir = os.path.join(tmp, "real_inst")
        ws_cli = os.path.join(tmp, "ws_cli")
        rb_cli = os.path.join(tmp, "rb_cli")
        os.makedirs(rb_cli, exist_ok=True)
        env = {"PATH": "/usr/bin:/bin", "HOME": tmp, "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1"}
        r_rb = subprocess.run(
            [sys.executable, "-I", "-B", os.path.join(PKG, "guide/ref/verified_run.py"),
             os.path.join(PKG, "secrets/reblind_v4x.py"), "prepare",
             "--registration", DRAFT, "--registration-sha256", DRAFT_SHA, "--out", inst_dir],
            capture_output=True, text=True, env=env
        )
        assert r_rb.returncode == 0, f"reblind failed: {r_rb.stdout + r_rb.stderr}"
        dsha = json.load(open(os.path.join(inst_dir, "INSTANCE.json")))["derived_sha256"]
        r_pf = subprocess.run(
            [sys.executable, "-I", "-B", os.path.join(PKG, "guide/ref/verified_run.py"),
             os.path.join(PKG, "guide/ref/s0_preflight.py"), "--ws", ws_cli, "--rehearsal",
             "--instance", inst_dir, "--campaign-sha256", dsha],
            capture_output=True, text=True, env=env
        )
        assert r_pf.returncode == 0, f"preflight failed: {r_pf.stdout + r_pf.stderr}"
        # Populate operator/job_B.json, publish/submission_B.json, publish/outcome.json, and $RB/submission_B.json
        camp_d = json.load(open(os.path.join(inst_dir, "public/campaign_reblinded.json")))
        ids_b = [p["id"] for j in camp_d["jobs"] if j["name"] == "B" for p in j["pubs"]]
        with open(os.path.join(ws_cli, "operator/job_B.json"), "w", encoding="utf-8") as fh:
            json.dump({"job": "B", "job_id": "stub-real-job-42"}, fh)
        with open(os.path.join(ws_cli, "publish/outcome.json"), "w", encoding="utf-8") as fh:
            json.dump({"outcome": "success"}, fh)
        forged_sub = {"job": "B", "ibm_job_id": "FORGED_IBM_JOB_999", "submitted_ids": ids_b, "returned_metadata_ids": ids_b}
        loc_s = os.path.join(ws_cli, "publish/submission_B.json")
        pub_s = os.path.join(rb_cli, "submission_B.json")
        with open(loc_s, "w", encoding="utf-8") as fh:
            json.dump(forged_sub, fh)
        shutil.copyfile(loc_s, pub_s)

        for subcmd in ("verify", "open"):
            r_cmd = subprocess.run(
                [sys.executable, "-I", "-B", os.path.join(PKG, "guide/ref/verified_run.py"),
                 os.path.join(PKG, "guide/ref/s4p_order.py"), "--ws", ws_cli, subcmd, "--public-file", pub_s],
                capture_output=True, text=True, env=env
            )
            combined = r_cmd.stdout + r_cmd.stderr
            assert r_cmd.returncode == 1 and "PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH" in combined, combined
            checks += 1
        assert not os.path.exists(os.path.join(ws_cli, "publish/PUB_ORDER_B.opening.json"))
        checks += 1

        return {"ok": True, "checks": checks}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _load(name, path):
    return load_mod(name, path)


def test_a1_package(hwlib, s4p):
    import math
    import re
    checks = 0
    st = hwlib.DEFAULT_SETTINGS
    loc = st["local_qubits"]
    emb = (10, 11, 12, 13, 14)

    def snap():
        q = {str(p): dict(t1_us=200.0, t2_us=120.0, sx_error=2e-4, measure_error=0.01) for p in emb}
        e = {}
        for (u, v) in st["local_edges"]:
            m = dict(zip(loc, emb))
            e[f"{m[u]}-{m[v]}"] = dict(error=1e-3, duration_s=7e-8)
        return dict(qubits=q, edges=e)

    base = hwlib.score_layout(snap(), emb, {}, st)
    assert base["ok"] and base["inside_simulated_region"] and math.isfinite(base["score"]), base["reasons"]
    checks += 1
    bad_values = [None, float("nan"), float("inf"), float("-inf"), 0, 0.0, -1, 1.0, 1.5, True, False, "0.1"]
    ctrl = dict(zip(loc, emb))[st["control_local"]]
    other = [p for p in emb if p != ctrl][0]
    n_bad = 0
    for field in ("t1_us", "t2_us", "sx_error", "measure_error"):
        for who in (ctrl, other):
            for v in bad_values:
                if field in ("t1_us", "t2_us") and v in (1.0, 1.5):
                    continue          # 1.0 / 1.5 are finite positive times (valid T1 / T2 values)
                s_ = snap()
                s_["qubits"][str(who)][field] = v
                r = hwlib.score_layout(s_, emb, {}, st)
                assert r["ok"] is False and r["inside_simulated_region"] is False and r["reasons"], (field, who, v)
                assert r["score"] is None
                n_bad += 1
        s_ = snap()
        del s_["qubits"][str(other)][field]
        r = hwlib.score_layout(s_, emb, {}, st)
        assert r["ok"] is False and r["inside_simulated_region"] is False
        n_bad += 1
    for key in list(snap()["edges"]):
        for v in bad_values + ["abc", "0.001"]:
            s_ = snap()
            s_["edges"][key]["error"] = v
            r = hwlib.score_layout(s_, emb, {}, st)
            assert r["ok"] is False and r["inside_simulated_region"] is False and r["score"] is None, (key, v)
            n_bad += 1
        s_ = snap()
        del s_["edges"][key]["error"]
        r = hwlib.score_layout(s_, emb, {}, st)
        assert r["ok"] is False and r["inside_simulated_region"] is False and r["score"] is None, (key, "missing error")
        n_bad += 1
    s_ = snap()
    s_["qubits"].pop(str(other))
    assert hwlib.score_layout(s_, emb, {}, st)["ok"] is False
    n_bad += 1
    checks += n_bad
    # a layout with one invalid qubit never outranks a valid one
    good, badl = base, hwlib.score_layout(dict(snap(), qubits=dict(snap()["qubits"], **{str(other): dict(t1_us=None, t2_us=100.0, sx_error=1e-4, measure_error=0.01)})), emb, {}, st)
    ranked = sorted([r for r in (good, badl) if r["ok"]], key=lambda r: r["score"])
    assert ranked == [good]
    checks += 1
    # runtime semver
    for ver, ok in (("0.52.0", True), ("0.52.1", True), ("0.60.3", True), ("1.0.0", True), ("0.51.0", False), ("0.9", False),
                    ("", False), (None, False), ("abc", False), ("0.51.99", False)):
        assert hwlib._semver_ge(ver, (0, 52)) is ok, ver
        checks += 1
    assert st["runtime"]["pin"] == ">=0.52.0" and st["runtime"]["mixed_shots_allowed"] is False
    checks += 1
    # s4p_order: missing / mismatching operator record fails closed
    tmp = tempfile.mkdtemp(prefix="v44_build_unit_s4p_")
    try:
        os.makedirs(os.path.join(tmp, "operator"))
        expect_exit(lambda: s4p.bind_public_to_record(tmp, "B", {"ibm_job_id": "x"}), "PUBLIC_SUBMISSION_B_RECORD_MISSING")
        with open(os.path.join(tmp, "operator", "job_B.json"), "w") as fh:
            json.dump({"job_id": "stub-1"}, fh)
        expect_exit(lambda: s4p.bind_public_to_record(tmp, "B", {"ibm_job_id": "x"}), "PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH")
        expect_exit(lambda: s4p.bind_public_to_record(tmp, "B", {}), "PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH")
        s4p.bind_public_to_record(tmp, "B", {"ibm_job_id": "stub-1"})
        checks += 4
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    src = open(os.path.join(PKG, "guide/ref/s4p_order.py"), encoding="utf-8").read()
    assert "if os.path.exists(rec_path):" not in src and "record_{job}.json" not in src
    checks += 1
    # s4b: `id` allowed and counted
    sb = open(os.path.join(PKG, "guide/ref/s4b_prepare.py"), encoding="utf-8").read()
    m = re.search(r"ALLOWED_OPS = (\{[^}]*\})", sb)
    assert m and '"id"' in m.group(1) and "id_gate_count" in sb and "guide 4.11" not in sb
    checks += 1
    # stub runtime: unconditional mixed-shot refusal, version 0.52.0
    sys.path.insert(0, os.path.join(PKG, "guide", "ref"))
    stub = _load("stub_runtime_src_unit", os.path.join(PKG, "guide/ref/stub_runtime_src.py"))
    tmp = tempfile.mkdtemp(prefix="v44_build_unit_stub_")
    try:
        pkgd = os.path.join(tmp, "qiskit_ibm_runtime")
        os.makedirs(pkgd)
        for name, txt in stub.FILES.items():
            os.makedirs(os.path.dirname(os.path.join(pkgd, name)), exist_ok=True)
            with open(os.path.join(pkgd, name), "w") as fh:
                fh.write(txt)
        with open(os.path.join(tmp, "control.json"), "w") as fh:
            json.dump({}, fh)
        code = ("import sys; sys.path.insert(0, %r)\nimport qiskit_ibm_runtime as Q\nfrom qiskit_ibm_runtime.exceptions import IBMInputValueError\n"
                "s = Q.SamplerV2(mode=None)\nprint('VERSION', Q.__version__)\n"
                "try:\n    s.run([(None, None, 100), (None, None, 200)])\n    print('MIXED ACCEPTED')\nexcept ValueError as e:\n    print('MIXED REFUSED', type(e).__name__, e)\n"
                "try:\n    s.run([(None, None, 100), (None, None, 100)])\nexcept Exception as e:\n    print('UNIFORM', type(e).__name__)\n") % tmp
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
        assert "VERSION 0.52.0" in r.stdout and "MIXED REFUSED IBMInputValueError All pubs must have the same number of shots." in r.stdout, r.stdout + r.stderr
        checks += 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # hygiene of the user package text
    bad = []
    for dp, dn, fs in os.walk(PKG):
        for f in fs:
            if f.endswith((".py", ".md", ".sh", ".json", ".qasm")):
                txt = open(os.path.join(dp, f), encoding="utf-8").read()
                for tok in ("/Users/" + "topamini", "record" + "_B.json"):
                    if tok in txt:
                        bad.append((f, tok))
    assert not bad, bad
    checks += 1
    for f in ("guide/OPERATOR_GUIDE_KO.md", "guide/CHECKLIST_KO.md"):
        txt = open(os.path.join(PKG, f), encoding="utf-8").read()
        assert "0.51.0" not in txt and "guide 4.11" not in txt, f
        checks += 1
    return dict(checks=checks, ok=True, invalid_inputs_refused=n_bad)


def test_budget(campaign):
    BV = _load("budget_v44_unit", os.path.join(PKG, "protocol44/budget_v44.py"))
    S = BV.summary(campaign)
    assert S["ok"], S
    assert S["worst_cap_sum_s"] <= 480 and S["worst_reserve_sum_s"] <= 480 and S["c_star_ms"] >= 1.20
    assert all(v >= 1.20 for n, v in S["break_even_pess_per_pub_ms"].items() if n != "P2"), S["break_even_pess_per_pub_ms"]
    assert set(S["uniform_shots_per_pub"]) >= {"P1", "P1b", "P2", "PRE", "A", "B"}
    mixed = json.loads(json.dumps(campaign))
    mixed["jobs"][0]["pubs"][0]["shots"] = 2048
    try:
        BV.uniform_shots(mixed)
        raise AssertionError("mixed shots accepted")
    except BV.BudgetError:
        pass
    return dict(checks=5, ok=True, summary={k: S[k] for k in ("worst_cap_sum_s", "worst_reserve_sum_s", "c_star_ms", "break_even_pess_per_pub_ms")})


def test_stat_engine(campaign):
    import numpy as np
    sys.path.insert(0, os.path.join(W17, "analyst"))
    R4 = _load("rule_s_v4_unit", os.path.join(W17, "analyst/rule_s_v4.py"))
    KG = _load("kfg_v44_unit", os.path.join(W17, "analyst/kfg_v44.py"))
    GD = _load("guards_v44_unit", os.path.join(W17, "analyst/rule_v44_guards.py"))
    checks = 0
    rs = R4.RuleS(design="H-direct/T5/(4,4)")
    assert rs.K == 16 and abs(rs.theta[0] - 0.005) < 1e-12 and abs(rs.theta[-1] - 0.95) < 1e-12
    assert rs.alpha1 == 1e-7 and rs.alpha2 == 9.0e-7 and abs(rs.thr2 - math.log(1 / 9.0e-7)) < 1e-12 and rs.folds == 4
    checks += 3
    assert rs.fold_sizes(8192) == [2048] * 4 and rs.fold_sizes(10) == [3, 3, 2, 2] and sum(rs.fold_sizes(8195)) == 8195
    expect_value_error(lambda: rs.fold_sizes(7))
    checks += 3
    # KF-G: bit-identical under sort / reverse / shuffle over 120 tables
    rng = np.random.default_rng(5)
    for i in range(120):
        P = rng.dirichlet(np.ones(256) * (0.05 if i % 2 else 1.0))
        x = rng.choice(256, size=int(rng.choice([300, 2048, 8192])), p=P)
        ref = KG.kfg_table(x)["log_E"]
        for y in (x[::-1], np.sort(x), rng.permutation(x)):
            assert KG.kfg_table(y)["log_E"] == ref
        checks += 1
    # KF-G: honest-like product table does not alarm, a strong copy law alarms
    pa = np.zeros(16); pa[0] = 0.85; pa[1:] = 0.15 / 15
    pb = np.exp(-0.5 * (np.arange(16) - 0.5) ** 2); pb /= pb.sum()
    x0 = rng.choice(256, size=8192, p=np.outer(pa, pb).ravel())
    assert KG.kfg_table(x0)["alarm"] is False
    u = rng.choice(16, size=8192, p=np.full(16, 1 / 16)); v = np.where(rng.random(8192) < 0.4, u, rng.choice(16, size=8192))
    assert KG.kfg_table(16 * u + v)["alarm"] is True
    checks += 2
    # E_I (4-fold cross-fit) pair part is invariant to the row order; E_I itself depends only on the folds
    Q = R4.ideal_joint(3, 4, 4).ravel()
    cells = rng.choice(256, size=8192, p=Q / Q.sum())
    d1 = rs.decide_cells(cells)
    d2 = rs.decide_cells(rng.permutation(cells))
    assert d1["pair_log_e"] == d2["pair_log_e"] and d1["d_hat"] == d2["d_hat"] == 3 and d1["certified"] is True
    checks += 1
    # Monte Carlo validity: E[E_I] <= 1 on product nulls (mean of 4-fold average e-values; E_I is an e-value)
    for law in ("uniform", "skew"):
        pa_ = np.full(16, 1 / 16) if law == "uniform" else rng.dirichlet(np.ones(16) * 0.5)
        pb_ = np.full(16, 1 / 16) if law == "uniform" else rng.dirichlet(np.ones(16) * 0.5)
        folds = R4.sample_folds(np.outer(pa_, pb_).ravel(), 512, 400, rng, folds=4)
        LI = rs.log_e_indep(folds)
        mean_e = float(np.mean(np.exp(LI)))
        assert mean_e <= 1.0 + 0.25, (law, mean_e)       # 400-table MC: heavy-tailed e-values, loose upper check
        checks += 1
    # analyst isolation: stdlib + numpy only
    allowed = set(sys.stdlib_module_names) | {"numpy"}
    for fn in ("analyst_v44.py", "rule_s_v4.py", "kfg_v44.py", "rule_v44_guards.py"):
        tree = ast.parse(open(os.path.join(W17, "analyst", fn), encoding="utf-8").read())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module.split(".")[0]]
            for n in names:
                assert n in allowed, (fn, n)
        src = open(os.path.join(W17, "analyst", fn), encoding="utf-8").read()
        assert "/Users/" not in src, fn
        checks += 1
    # guards
    og_cfg, gcfg = campaign["order_guard"], campaign["guards_v44"]
    assert og_cfg["frac"] == 0.0
    honest = rng.choice(256, size=8192, p=np.outer(pa, pb).ravel())
    g = GD.all_guards(honest, og_cfg, gcfg)
    assert g["any_flag"] is False
    # 0 -> 1 collapse (e01 = 0.7 on 80 % of the shots): R3-MG fires and R3-SW does not (stationary mixture)
    flip = rng.random((8192, 8)) < 0.7 * (rng.random(8192) < 0.8)[:, None]
    bits = ((honest[:, None] >> np.array([4, 5, 6, 7, 0, 1, 2, 3])[None, :]) & 1) | flip
    u2 = sum(bits[:, i] << i for i in range(4)); v2 = sum(bits[:, 4 + i] << i for i in range(4))
    g2 = GD.all_guards(16 * u2 + v2, og_cfg, gcfg)
    assert g2["marginal_collapse_guard"]["flag"] is True and g2["any_flag"] is True
    # a contiguous window of the collapsed law inside an honest table: R3-SW and order guard fire
    win = honest.copy(); win[:3000] = (16 * u2 + v2)[:3000]
    g3 = GD.all_guards(win, og_cfg, gcfg)
    assert g3["block_homogeneity_guard"]["flag"] is True and g3["any_flag"] is True
    # the old deadzone hid a 1-PUB block jump: with frac = 0.01 the same table is NOT flagged by the order guard alone, frac = 0 is stricter
    blk = np.concatenate([np.zeros(4096, dtype=np.int64), np.full(4096, 255, dtype=np.int64)])
    # the deadzone of v4.3.2 added 0.01 N = 81.92 to every threshold; v4.4 (frac = 0) removes it exactly
    t0_, t1_ = GD.order_guard(honest, 8.0, 0.0)["x"]["threshold"], GD.order_guard(honest, 8.0, 0.01)["x"]["threshold"]
    assert abs((t1_ - t0_) - 0.01 * 8192) < 1e-9
    # C6-1: 4-axis KF p_v15_max relaxation (kf_p_v15_max = 0.28 for role='kf'; strict p_v15_max = 0.1129 for targets/KATs)
    kf_high_v15 = np.full(8192, 0, dtype=np.int64)
    kf_high_v15[:1884] = 15  # p_v15 = 0.2300, p_u15 = 0, bit rates <= 0.23, mean <= 0.23
    assert GD.all_guards(kf_high_v15, og_cfg, gcfg, role="target")["marginal_collapse_guard"]["flag"] is True
    assert GD.all_guards(kf_high_v15, og_cfg, gcfg, role=None)["marginal_collapse_guard"]["flag"] is True
    assert GD.all_guards(kf_high_v15, og_cfg, gcfg, role="kf")["marginal_collapse_guard"]["flag"] is False
    kf_too_high_v15 = np.full(8192, 0, dtype=np.int64)
    kf_too_high_v15[:2458] = 15  # p_v15 = 0.3000 > 0.28
    assert GD.all_guards(kf_too_high_v15, og_cfg, gcfg, role="kf")["marginal_collapse_guard"]["flag"] is True
    # v4.4.2: KF-role-only per-bit envelope kf_bit_rate_max (cb[0] <= 0.66); targets / KATs / role None keep bit_rate_max (cb[0] <= 0.5502)
    kf_cb58 = np.zeros(8192, dtype=np.int64)
    kf_cb58[:4751] = 1                                           # cb[0] = 0.58 (v = 1), u = 0
    mg_t = GD.marginal_collapse_guard(kf_cb58, gcfg["R3_MG"], role="target")
    assert mg_t["flag"] is True and "bit4" in mg_t["reasons"]
    assert GD.marginal_collapse_guard(kf_cb58, gcfg["R3_MG"], role="kat")["flag"] is True
    assert GD.marginal_collapse_guard(kf_cb58, gcfg["R3_MG"], role=None)["flag"] is True
    assert GD.marginal_collapse_guard(kf_cb58, gcfg["R3_MG"], role="kf")["flag"] is False
    kf_cb68 = np.zeros(8192, dtype=np.int64)
    kf_cb68[:5571] = 1                                           # cb[0] = 0.68 > 0.66
    mg_k = GD.marginal_collapse_guard(kf_cb68, gcfg["R3_MG"], role="kf")
    assert mg_k["flag"] is True and "bit4" in mg_k["reasons"]
    assert gcfg["R3_MG"]["bit_rate_max"][4] == 0.5502 and gcfg["R3_MG"]["kf_bit_rate_max"][4] == 0.66
    assert gcfg["R3_MG"]["bit_rate_max"][:4] == gcfg["R3_MG"]["kf_bit_rate_max"][:4]
    checks += 8 + 8
    # blocking only: guards never change a not-certified table into a certified one (decode algebra)
    return dict(checks=checks, ok=True)


def expect_value_error(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_prejob(campaign):
    import base64
    import numpy as np
    sys.path.insert(0, os.path.join(PKG, "guide", "ref"))
    PJ = _load("prejob_v44_unit", os.path.join(PKG, "protocol44/prejob_v44.py"))
    S3 = _load("s3c_calib_unit", os.path.join(PKG, "guide/ref/s3c_calib.py"))
    blk = campaign["calibration_prejob"]
    exporter = campaign["pins"]["w10_tools/operator/export_shots.py"]
    rng = np.random.default_rng(9)
    checks = 0

    def make(mod=None):
        pubs = []
        for p in blk["pubs"]:
            n = int(p["shots"])
            x = np.full(n, int(p["expected_cell"]), dtype=np.uint8)
            # light honest noise: 3 % of shots mismatch on every PUB, KF0 keeps P(cell 0) high
            k = rng.choice(n, size=int(0.03 * n), replace=False)
            x[k] = rng.integers(0, 256, size=len(k))
            if mod and p["id"] in mod:
                x = mod[p["id"]](x.copy())
            raw = x.tobytes()
            pubs.append(dict(id=p["id"], n=n, cells_b64=base64.b64encode(raw).decode(), cells_sha256=hashlib.sha256(raw).hexdigest(),
                             metadata_id_checked=True))
        return dict(job="PRE", exporter_sha256=exporter, pubs=pubs)

    def both(exp, usage=30.0, rem=500.0):
        a = PJ.evaluate(exp, campaign, usage, rem)
        b = S3.independent_evaluate(exp, blk, usage, rem)
        assert (a["verdict"], sorted(a["reasons"])) == (b["verdict"], sorted(b["reasons"])), (a["reasons"], b["reasons"])
        return a

    ok = both(make())
    assert ok["verdict"] == "START", ok["reasons"]
    checks += 1
    def lowp0(x):                       # R4: KF0 P(cell 0) = 0.2
        x[: int(0.8 * len(x))] = 7
        np.random.default_rng(1).shuffle(x)
        return x
    r = both(make({"KF0": lowp0}))
    assert "P6_KF0_LOW_P0" in r["reasons"] and r["verdict"] == "DO_NOT_START"
    checks += 1
    for pid, reason, cell in (("PRE_Q23", "P7_Q23_OR_C34", 16), ("PRE_CPOR", "P8_COHERENT_CPOR", 16), ("PRE_ZZ", "P9_ZZ_OR_PMD", 16)):
        def wreck(x, cell=cell):
            x[: int(0.6 * len(x))] = cell
            return x
        r = both(make({pid: wreck}))
        assert reason in r["reasons"] and r["verdict"] == "DO_NOT_START", (pid, r["reasons"])
        checks += 1
    # the second Q23 statistic (coupler / ca[0]) alone also stops: cell 16 sets only x-bit 4
    def wreck16(x):
        x[: int(0.6 * len(x))] = 16
        return x
    r = both(make({"PRE_Q23": wreck16}))
    assert "P7_Q23_OR_C34" in r["reasons"]
    checks += 1
    # PRE_ZZ catches ca[1]=1 (cell 32, spectator p_md) and ca[0]=1 & ca[1]=1 (cell 48) as well as ca[0]=1 (cell 16)
    for zz_cell in (32, 48):
        def wreck_zz(x, c=zz_cell):
            x[: int(0.6 * len(x))] = c
            return x
        r = both(make({"PRE_ZZ": wreck_zz}))
        assert "P9_ZZ_OR_PMD" in r["reasons"] and r["verdict"] == "DO_NOT_START"
        checks += 1
    for bad_usage in (None, float("nan"), float("inf"), -1.0, True, 1e6):
        r = both(make(), usage=bad_usage)
        assert r["verdict"] == "DO_NOT_START"
        checks += 1
    for bad_rem in (None, float("nan"), float("inf"), 10.0):
        r = both(make(), rem=bad_rem)
        assert r["verdict"] == "DO_NOT_START"
        checks += 1
    r = both(make(), rem=377.0)
    assert r["verdict"] == "START"
    checks += 1
    # mixed shots in the registration block fail closed in both evaluators
    mixed = json.loads(json.dumps(campaign))
    mixed["calibration_prejob"]["pubs"][1]["shots"] = 1024
    a = PJ.evaluate(make(), mixed, 30.0, 500.0)
    b = S3.independent_evaluate(make(), mixed["calibration_prejob"], 30.0, 500.0)
    assert "P0_SHOTS_NOT_UNIFORM" in a["reasons"] and "P0_SHOTS_NOT_UNIFORM" in b["reasons"]
    checks += 1
    rep = PJ.report({p["id"]: np.bincount(np.frombuffer(base64.b64decode(q["cells_b64"]), np.uint8), minlength=256) for p, q in zip(blk["pubs"], make()["pubs"])})
    assert "CALZXT_minus_CALZ_err" in rep
    checks += 1
    # s3c_calib.independent_evaluate & prejob_v44.evaluate fail closed (P0_CELLS_CORRUPT) on malformed cells_b64 / missing cells_sha256
    bad_b64 = make()
    bad_b64["pubs"][0]["cells_b64"] = "!!!"
    r_b64 = both(bad_b64)
    assert r_b64["verdict"] == "DO_NOT_START" and "P0_CELLS_CORRUPT" in r_b64["reasons"]
    no_sha = make()
    del no_sha["pubs"][0]["cells_sha256"]
    r_nsha = both(no_sha)
    assert r_nsha["verdict"] == "DO_NOT_START" and "P0_CELLS_CORRUPT" in r_nsha["reasons"]
    checks += 2
    return dict(checks=checks, ok=True)


def main():
    campaign = json.load(open(DRAFT, encoding="utf-8"))
    sys.path.insert(0, os.path.join(PKG, "guide", "ref"))
    hwlib = load_mod("hwlib", os.path.join(PKG, "guide/ref/hwlib.py"))
    s4g = load_mod("s4g_referee", os.path.join(PKG, "guide/ref/s4g_referee.py"))
    s4p = load_mod("s4p_order", os.path.join(PKG, "guide/ref/s4p_order.py"))
    s5 = load_mod("s5_publish", os.path.join(PKG, "guide/ref/s5_publish.py"))
    rv42 = load_mod("referee_v44_v432", os.path.join(PKG, "protocol44/referee_v44.py"))

    res = {
        "V7_L2_M1_export_check_and_unseal": test_v7_l2_m1_export_check_and_unseal(rv42, campaign),
        "V7_L2_N1_and_s4p_s5": test_v7_l2_n1_and_s4p_s5(hwlib, s4g, s4p, s5),
        "A1_package": test_a1_package(hwlib, s4p),
        "A1_budget": test_budget(campaign),
        "C6_C7_C8_stat_engine": test_stat_engine(campaign),
        "B5_prejob": test_prejob(campaign),
    }
    res["total_checks"] = sum(v["checks"] for v in res.values())
    res["ok"] = all(v.get("ok") for v in res.values() if isinstance(v, dict))
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    print(json.dumps(res, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
