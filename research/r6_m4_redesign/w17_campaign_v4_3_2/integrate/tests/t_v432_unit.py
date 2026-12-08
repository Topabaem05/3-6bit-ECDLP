"""t_v432_unit.py -- Comprehensive unit regression suite for Campaign v4.3.2 (Decision H-D8b).
Tests every code, package, and registration fix closing V-eval7 AUDIT & REHEARSE findings:
  1. V7-L2-M1 (CRITICAL fail-open bug):
     - Direct referee_v42.export_check() across forged ibm_job_id, match=False, match missing, post-refetch
       submission_B.json swap (both changed ibm_job_id AND same-ibm_job_id altered JSON), missing public_submission_sha256
       in refetch_B, omitted public_submissions in preseal when refetch_B has public_submission_sha256, and positive
       controls for Job A (no submission_B) and Job B (all matching).
     - Direct referee_v42.preseal() + referee_v42.unseal() with sentinel open_sigma counter:
       forged ibm_job_id / match=False / post-refetch swap -> export.B.ok == False, sigma_called == 0,
       psi_phase.sigma_opened_after == False, outcome == "no-conclusion"; positive control -> export.B.ok == True,
       sigma_called == 1.
     - s4p_order.py verify AND open ibm_job_id verification against operator/job_B.json
       (PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH) + hardlink refusal (os.path.samefile).
  2. V7-L2-N1 (Universal --public-file path confinement & hardlink defense):
     - s4g_referee.public_values() refuses $WS and $INST paths on shots_A.sha256, commitments_A.txt, AND
       submission_B.json, refuses symlinks into $WS/$INST, and refuses hardlinks (os.path.samefile) to local publish/
       files on ALL THREE file types.
     - s4g_referee.require_public_submission() independently refuses hardlinks to local publish/submission_B.json.
     - s4p_order.load_public_submission() refuses hardlinks to local publish/submission_B.json.
     - s5_publish.py readback AND readback-instance refuse hardlinks (os.path.samefile) to local files, and
       s5_publish.TABLE / list labels reflect shots_A.sha256 (refetch / gate / final), shots_B.sha256 (refetch / final),
       and refetch_{A,B}.json (v4.3+).
  3. V7-L2-N2 (Dead code removal in referee_v42.unseal) & V7-L1-N2 / V7-L1-N3 / V7-L2-N3 text/metadata assertions.
  4. Zero repository referee_sealed/ reads; all scratch under /tmp/v432_build_unit_* and cleaned up in finally blocks.
"""
import ast
import hashlib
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
DRAFT = os.path.join(W17, "campaign_v4_3_2_DRAFT.json")
DRAFT_SHA = open(os.path.join(W17, "campaign_v4_3_2_DRAFT.sha256")).read().split()[0]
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
    ctx = rv42.Ctx42(DRAFT, DRAFT_SHA, R6, view_path)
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
    tmp = tempfile.mkdtemp(prefix="v432_build_unit_n1_", dir="/tmp")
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


def test_dead_code_and_docs():
    checks = 0
    # 1. V7-L2-N2: dead code removed from protocol42/referee_v42.py
    rv_src = open(os.path.join(PKG, "protocol42/referee_v42.py"), encoding="utf-8").read()
    assert "if second in bad and tr and tr[-1].get" not in rv_src
    assert "campaign v4.3.2" in rv_src.splitlines()[0]
    assert "to be pinned" not in rv_src[:400]
    checks += 3

    # 2. V7-L2-N3 & V7-L1-N2 across USER_PACKAGE
    hw_src = open(os.path.join(PKG, "guide/ref/hwlib.py"), encoding="utf-8").read()
    assert 'CHAIN = "r6-chain-R/v4.3.2"' in hw_src
    assert "w17_campaign_v4_3_2/USER_PACKAGE/guide/probe_circuits" in hw_src
    checks += 2

    vr_src = open(os.path.join(PKG, "guide/ref/verified_run.py"), encoding="utf-8").read()
    assert "verified-byte launcher for campaign v4.3.2" in vr_src.splitlines()[0]
    checks += 1

    s0_src = open(os.path.join(PKG, "guide/ref/s0_preflight.py"), encoding="utf-8").read()
    assert "v4.2 DRAFT" not in s0_src
    checks += 1

    note_src = open(os.path.join(PKG, "rule/RULE_V42_NOTE.md"), encoding="utf-8").read()
    assert "v4.2 초안 체인" not in note_src
    assert "등록 초안은" not in note_src
    assert "판 2의 `target_statuses_v42`" not in note_src and "판 3의 `target_statuses_v42`" in note_src
    assert "THEOREM_v4_3_2.md" in note_src
    checks += 4

    rb_rule = json.load(open(os.path.join(PKG, "secrets/REBLIND_V4X_RULE.json"), encoding="utf-8"))
    assert "v4.3.2" in rb_rule["status"]
    assert "dupblock_B.json is written by final before opening SIGMA" in rb_rule["outputs"]["referee_sigma"]
    assert "w17_campaign_v4_3_2/integrate/tools/t_sigma_leak_enum.py" in rb_rule["checks"]["regression_test"]
    checks += 3

    rb_py = open(os.path.join(PKG, "secrets/reblind_v4x.py"), encoding="utf-8").read()
    assert "duplicate-key block are public" not in rb_py
    assert "dupblock_B.json is written by final before opening" in rb_py
    checks += 2

    # 3. V7-L1-N2 & V7-L1-N3 in DRAFT registration
    reg = json.load(open(DRAFT, encoding="utf-8"))
    assert "C1 decode integrity failure" in reg["randomisation_statistic"]["computed_by"]
    assert "AUDIT_BINDING_NOT_SIGMA" in reg["randomisation_statistic"]["computed_by"]
    assert "design_assumption (U_sigma)" in reg["reblind_derivation"]["randomisation_dependency"]
    assert "design_assumption (R)" not in reg["reblind_derivation"]["randomisation_dependency"]
    assert any("w16_campaign_v4_3_1/USER_PACKAGE/" in x for x in reg["hardware_package"]["deprecated_copies"])
    assert all("refused by v4.3 check_user_package.py" not in x for x in reg["hardware_package"]["deprecated_copies"])
    assert reg["theory"]["supplement"]["file"] == "w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md"
    assert reg["theory"]["supplement"]["sha256"] == "29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043"
    checks += 8

    # 4. Syntax parse every .py file in USER_PACKAGE
    py_count = 0
    for dp, _dn, fs in os.walk(PKG):
        for f in sorted(fs):
            if f.endswith(".py"):
                ast.parse(open(os.path.join(dp, f), encoding="utf-8").read(), filename=f)
                py_count += 1
    assert py_count >= 24
    checks += 1

    return {"ok": True, "checks": checks, "py_files_parsed": py_count}


def main():
    campaign = json.load(open(DRAFT, encoding="utf-8"))
    sys.path.insert(0, os.path.join(PKG, "guide", "ref"))
    hwlib = load_mod("hwlib", os.path.join(PKG, "guide/ref/hwlib.py"))
    s4g = load_mod("s4g_referee", os.path.join(PKG, "guide/ref/s4g_referee.py"))
    s4p = load_mod("s4p_order", os.path.join(PKG, "guide/ref/s4p_order.py"))
    s5 = load_mod("s5_publish", os.path.join(PKG, "guide/ref/s5_publish.py"))
    rv42 = load_mod("referee_v42_v432", os.path.join(PKG, "protocol42/referee_v42.py"))

    res = {
        "V7_L2_M1_export_check_and_unseal": test_v7_l2_m1_export_check_and_unseal(rv42, campaign),
        "V7_L2_N1_and_s4p_s5": test_v7_l2_n1_and_s4p_s5(hwlib, s4g, s4p, s5),
        "V7_L2_N2_N3_L1_N2_N3_docs_and_ast": test_dead_code_and_docs(),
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
