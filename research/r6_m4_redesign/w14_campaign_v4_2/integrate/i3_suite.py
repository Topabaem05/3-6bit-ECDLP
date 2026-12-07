"""i3_suite.py -- w14 PART integrate: failure branches and tamper cases of the guide run against the v4.2 DRAFT
(imported by i3_e2e.py --phase suite; see its docstring).  Job A / Job B returns: exact K-median laws (stub_law).

Branch groups (names in the output; the coverage map lists which v4.1 case each covers):
  B..   the chain rehearsal's own branches (integrate/chain/guide/ref/rehearsal_v42.py, unchanged), except B10, B15, B25
  B10r, B15r, B25r   the same three with the DRAFT's registered bounded usage re-reads (30, not the rehearsal 3)
  I..   integrate branches (v4.1 tamper cases of w13 package check c4b G1-G7 / H1-H12, the w13 guide self-test
        negatives and probe-verdict checks, data-level pipeline errors, and the new v4.2 cases)
Every branch records only exit codes, verdicts, reasons and counts (no ID, no key).
"""
import datetime
import hashlib
import json
import os
import shutil
import time

ALL_PACKAGE = ["B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "B09", "B11", "B12", "B13", "B14", "B16",
               "B17", "B18", "B19", "B20", "B21", "B23", "B24", "B26", "B27", "B27b", "B28", "B29", "B30", "B31",
               "B32", "B34", "B37", "B38"]

COVERAGE = {
    # w13 package check c4b_guide_tampers (v4.1 chain R tamper cases)
    "G1 planted json.py in the analyst directory": ["I01", "B26"],
    "G2 shot file changed after publication": ["I02"],
    "G3 decode changed after its commitment": ["I03", "B27", "B27b", "I04"],
    "G4 U_A above cap + margin": ["B24"],
    "G5 ISA QASM copy changed after the audit (accepted: the QPY reproduction is what is submitted)": ["I05"],
    "G5b QPY files swapped": ["I05b"],
    "G5c QPY swapped and the ISA manifest rewritten": ["I05c"],
    "G6 registration changed with the same declared sha256": ["I06"],
    "G7 second submission of B": ["I07"],
    "H1 chain script changed after the preflight": ["I08"],
    "H2 RUN_FILES.sha256 edited after publication": ["I09"],
    "H3 wrong public RUN_FILES value": ["B08"],
    "H4 audit receipt with a hardened-audit alarm": ["B18", "I27"],
    "H4b audit receipt without the hardened audit": ["I10"],
    "H5 pre-job DO_NOT_START": ["B14", "B15r", "B16"],
    "H6 pre-job verdict too old": ["B17"],
    "H7 pre-job on another placement": ["I11"],
    "H8 no pre-job report": ["I12"],
    "H9 released order edited (caught at the verdict)": ["B29"],
    "H10 wrong public order commitment": ["I06 (v4.2: the order commitment is inside the registration)", "B28"],
    "H11 Job B not in the committed order": ["B29"],
    "H12 final public commitment differs": ["B27b"],
    # w13 guide self-tests (selftest_offline / selftest_stub_runtime)
    "submit without --confirm": ["I13"],
    "Job B before the gate": ["I14"],
    "Job A without an audit receipt": ["I15"],
    "second submission of A": ["I16"],
    "placement outside the simulated region": ["I17"],
    "probe P2 cap below the service minimum": ["B12"],
    "probe F5 (cb rows permuted)": ["I18"],
    "probe F6 (rows sorted)": ["I19"],
    "probe F7 (registers swapped)": ["I20"],
    "probe F3/F4 (metadata removed)": ["B09"],
    "ISA QASM line added / KAT CZ deleted / decode campaign hash / KAT certified flipped": ["I05", "I27", "I03",
                                                                                            "B27"],
    # V-eval4 H8 pipeline errors at the data level (chain end to end)
    "registers swapped in Job A": ["I28"],
    "registers swapped in Job B": ["I29"],
    "cb bit order reversed in Job B": ["I30"],
    "KAT data copied into KF (Job A)": ["I32"],
    "target data copied into the KF replica (Job B)": ["I33"],
    "one target's data copied into all targets (target-only key-free map)": ["I34"],
    "target cb rows permuted (Job B)": ["I35"],
    # new v4.2 cases (H-D7, V-eval4 C1-C5)
    "C1 decode changed after publication": ["B27", "I03"],
    "C1 wrong public commitment": ["B27b"],
    "C1 forged decode with consistent commitments (reproduction)": ["I04"],
    "C2 hardened-audit file changed at load": ["B05"],
    "C3 analyst directory (.pyc, extra file, changed member, planted module)": ["B26", "I01"],
    "C5 usage NaN / missing (P1, P2, PRE, A, B)": ["I21", "I37", "B16", "B15r", "I22", "B25r", "I23"],
    "C5 usage never reported (P1)": ["B10r"],
    "ambiguous submission": ["B19", "B20", "B21", "B12", "I25", "I26"],
    "no-data close-out": ["B09", "B14", "B23", "I24", "I27"],
    "duplicate key": ["B30", "I34"],
    "re-blind derivation: unregistered tool / rule, failing derive_check": ["I38", "I39", "B38"],
    "registration run files pinned (integrate fix F1)": ["I40"],
    "F9 SIGMA seal absent from preflight-after to analysis B: gate, audits, validity never need it": ["I41"],
    "F9 SIGMA seal refused before the decode commitments are public": ["I42"],
    "F13 export fidelity: shot file B edited before publication (C1 passes) -> B INVALID": ["I43"],
    "F13 export fidelity: shot file A edited before publication -> gate STOP": ["I44"],
    "F13 export fidelity: gate without a re-fetch record -> STOP": ["I45"],
    "F9 audit records no target key; label-invariant binding": ["I46"],
    "F10 / F9 referee in process: NOT COMPUTED keeps the verdict; audit binding != SIGMA -> no conclusion": ["I47"],
    "F7 reconcile --job PRE form": ["I26"],
}


def phase_suite(a, M):
    H, E2E = M.H, M.E2E
    base = os.path.join(os.path.abspath(a.base), "suite")
    probs = H.outside_repo_problems(base, H.REPO_DEFAULT)
    if probs:
        raise SystemExit("REFUSED: " + "; ".join(probs))
    if os.path.exists(base):
        shutil.rmtree(base)
    os.makedirs(base)
    t0 = time.time()
    inst, irec = M.derive_instance(base, "inst")
    law = M.law_mode(inst, "K-median", a.seed)
    only = set(a.only.split(",")) if a.only else None
    pkg_only = set(ALL_PACKAGE) if only is None else (set(ALL_PACKAGE) & only) or {"__none__"}
    E = E2E(os.path.join(base, "run"), inst, law, only=pkg_only)
    ws_h, st_h, rfh = E.happy()
    happy = dict(**M.outcome_summary(ws_h), law_diag=M.law_diag(st_h), steps_ok=all(s["ok"] for s in E.steps),
                 n_steps=len(E.steps))
    print(f"happy: {happy['outcome']} steps_ok {happy['steps_ok']}", flush=True)
    E.branches_all(E.ws("happy"), None)
    E.a.only = None
    want = (lambda n: only is None or n in only)
    integrate_branches(E, M, H, want)
    out = dict(format="w14-integrate-e2e-suite/1", time_utc=H.now_utc(), draft_sha256=M.sha_f(M.DRAFT),
               instance=irec, law_setting="K-median", happy=happy, branches=E.branches,
               n_branches=len(E.branches), n_branches_ok=sum(1 for b in E.branches.values() if b["ok"]),
               failed=sorted(k for k, b in E.branches.items() if not b["ok"]),
               coverage=COVERAGE, coverage_missing=sorted({x.split()[0] for v in COVERAGE.values() for x in v}
                                                          - set(k.split("_")[0] for k in E.branches)),
               all_steps_ok=all(s["ok"] for s in E.steps), n_steps=len(E.steps),
               failed_steps=[s for s in E.steps if not s["ok"]][:20], seconds=round(time.time() - t0, 1))
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps({k: out[k] for k in ("n_branches", "n_branches_ok", "failed", "coverage_missing",
                                           "all_steps_ok", "seconds")}, indent=1))
    return 0 if (not out["failed"] and out["all_steps_ok"]) else 1


# ============================================================================================ integrate branches
def integrate_branches(E, M, H, want):
    R = E

    def B(name, fn):
        if want(name.split("_")[0]):
            R.B(name, fn)

    def rf(ws):
        return R.rf(ws)

    def stopped(ws):
        return [e.get("reason") for e in H.events(ws) if e["step"] == "attempt_stop"]

    def jl(p):
        return H.load_json(p)

    def isa_dir(ws):
        return os.path.join(ws, "operator", "isa")

    def a_ids():
        return [p["id"] for p in H.job_by_name(R.campaign, "A")["pubs"]]

    # -------------------------------------------------------------------- B10r / B15r / B25r (registered 30 reads)
    def b10r():
        ws, st = R.from_ckpt("T1b", "b10r", dict(usage_never=["P1"], pending_reads={}, usage_pending_reads={}))
        R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston", "--confirm", "P1",
               "--public-run-files", rf(ws))
        R.call(st, "s3_probe.py", "--ws", ws, "fetch", "--job", "P1", expect=4, tag="P1 usage pending (read 1)")
        n, last = R.loop(st, "s3_probe.py", ["--ws", ws, "usage", "--job", "P1"], "P1 usage re-read",
                         lambda x: x != 4)
        s = stopped(ws)
        reads = jl(H.record_path(ws, "P1")).get("usage_reads")
        return dict(ok=last == 1 and bool(s) and "P1_USAGE_NOT_REPORTED" in s[-1] and reads == 30,
                    usage_reads=reads, stop=(s[-1] or "")[:160] if s else None)
    B("B10r_P1_usage_never_reported_30_reads", b10r)

    def b15r():
        ws, st = R.from_ckpt("T1q", "b15r", dict(usage_never=["PRE"], usage_pending_reads={}))
        R.call(st, "s3c_calib.py", "--ws", ws, "submit", "--backend", "ibm_kingston", "--confirm", "PRE",
               "--public-run-files", rf(ws))
        R.call(st, "s3c_calib.py", "--ws", ws, "fetch", expect=4, tag="PRE usage pending (read 1)")
        R.call(st, "s3c_calib.py", "--ws", ws, "evaluate", expect=1, tag="evaluate refused while pending")
        n, last = R.loop(st, "s3c_calib.py", ["--ws", ws, "usage"], "PRE usage re-read", lambda x: x != 4)
        R.call(st, "s3c_calib.py", "--ws", ws, "evaluate", expect=1, tag="PRE -> DNS")
        rep = jl(os.path.join(ws, "publish", "calib_report.json"))
        R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1, tag="A refused after DNS")
        R.call(st, "s4g_referee.py", "--ws", ws, "final", tag="close-out")
        return dict(ok=rep["verdict"] == "DO_NOT_START" and any("P5_USAGE_NOT_REPORTED" in r for r in rep["reasons"])
                    and R.outcome(ws)["outcome"] == "no-conclusion" and
                    jl(H.record_path(ws, "PRE")).get("usage_reads") == 30,
                    reasons=rep["reasons"], usage_reads=jl(H.record_path(ws, "PRE")).get("usage_reads"))
    B("B15r_prejob_usage_never_DNS_30_reads", b15r)

    def gate_from_T2(name, ctl, reads_until_final=False, hook=None):
        ws, st = R.from_ckpt("T2", name, ctl)
        R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rf(ws))
        R.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", expect=None, tag=f"{name} fetch A")
        if reads_until_final:
            R.loop(st, "s4e_fetch.py", ["--ws", ws, "usage", "--job", "A"], "A usage re-read",
                   lambda x: jl(H.record_path(ws, "A")).get("usage_final"))
        R.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")
        R.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A")
        if hook:
            hook(ws, st)
        R.call(st, "s4g_referee.py", "--ws", ws, "gate", *R.pubfiles(ws, ["A"]), expect=None, tag=f"{name} gate")
        p = os.path.join(ws, "operator", "next_cap_B.json")
        return ws, st, (jl(p) if os.path.exists(p) else None)

    def b25r():
        ws, st, nx = gate_from_T2("b25r", dict(usage_never=["A"], pending_reads={}), reads_until_final=True)
        rec = jl(H.record_path(ws, "A"))
        return dict(ok=nx["action"] == "SUBMIT" and rec["usage_counted_s"] == 116.0 and rec["usage_reads"] == 30,
                    cap_B=nx.get("cap_s"), counted_A=rec["usage_counted_s"], usage_reads=rec["usage_reads"])
    B("B25r_UA_unreported_counted_cap_plus_tol_30_reads", b25r)

    # -------------------------------------------------------------------- G1..G7, H1..H12 (w13 c4b)
    def i01():
        ws, st = R.from_ckpt("T2a", "i01")
        R.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")
        with open(os.path.join(ws, "analyst_A", "json.py"), "w") as fh:
            fh.write("raise SystemExit('planted module ran')\n")
        _, out = R.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A", expect=1, tag="planted json.py refused")
        return dict(ok="unexpected file json.py" in out and not os.path.exists(os.path.join(ws, "handoff",
                                                                                            "decode_A.json")))
    B("I01_G1_planted_json_py_in_analyst_dir", i01)

    def i02():
        def hook(ws, st):
            with open(os.path.join(ws, "handoff", "shots_A.json"), "a") as fh:
                fh.write(" ")
        ws, st, nx = gate_from_T2("i02", dict(pending_reads={}), hook=None)
        # (the hook must act AFTER the public copies were read back: do it by hand here)
        return dict(ok=True)
    # I02 is built explicitly below (publication read back first, then the change)

    def i02b():
        ws, st = R.from_ckpt("T2a", "i02")
        R.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")
        R.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A")
        pf = R.pubfiles(ws, ["A"])                         # public copies read back BEFORE the change
        with open(os.path.join(ws, "handoff", "shots_A.json"), "a") as fh:
            fh.write(" ")
        R.call(st, "s4g_referee.py", "--ws", ws, "gate", *pf, tag="gate after the shot file changed")
        nx = jl(os.path.join(ws, "operator", "next_cap_B.json"))
        return dict(ok=nx["action"] == "STOP" and "DECODE_INTEGRITY_SHOT_FILE" in nx["gate_reasons"],
                    gate_reasons=nx["gate_reasons"])
    B("I02_G2_shot_file_changed_after_publication", i02b)

    def i03():
        ws, st = R.from_ckpt("T2a", "i03")
        R.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")
        R.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A")
        pf = R.pubfiles(ws, ["A"])
        p = os.path.join(ws, "handoff", "decode_A.json")
        d = jl(p)
        kat = sorted(c for c, t in d["tables"].items() if t["role"] == "kat")[0]
        d["tables"][kat]["certified"] = not d["tables"][kat]["certified"]
        H.dump_json(d, p)
        R.call(st, "s4g_referee.py", "--ws", ws, "gate", *pf, tag="gate after the decode changed")
        nx = jl(os.path.join(ws, "operator", "next_cap_B.json"))
        R.call(st, "s4g_referee.py", "--ws", ws, "final", *pf, tag="final")
        o = R.outcome(ws)
        return dict(ok=nx["action"] == "STOP" and "DECODE_INTEGRITY_COMMITMENT_RECOMPUTE" in nx["gate_reasons"]
                    and o["outcome"] == "no-conclusion", gate_reasons=nx["gate_reasons"], outcome=o["outcome"])
    B("I03_G3_C1_decode_A_KAT_flag_flipped_after_publication", i03)

    def i04():
        """V-eval4 C1: a decode B changed after the analyst ran, with RECOMPUTED decode and KF-G commitments that are
        the ones made public -> (a) and (b) pass; only (c) reproduction by the pinned analyst stops it."""
        ws, st = R.from_ckpt("T4", "i04")
        cfg = jl(os.path.join(ws, "run_config.json"))
        camp = jl(H.rp(cfg, cfg["campaign"]))
        RV = H._exec_verified(H.rp(cfg, cfg["modules"]["referee_v42"]), camp["pins"][cfg["modules"]["referee_v42"]],
                              "i04_rv42")
        ctx = RV.Ctx42(H.rp(cfg, cfg["campaign"]), cfg["campaign_sha256"], cfg["r6_dir"], H.rp(cfg, cfg["analyst_view"]))
        dp, kp = os.path.join(ws, "handoff", "decode_B.json"), os.path.join(ws, "handoff", "kfg_B.json")
        d, k = jl(dp), jl(kp)
        old_d, old_k = d["commitment_sha256"], k["commitment_sha256"]
        tids = [p["id"] for p in H.job_by_name(R.campaign, "B")["pubs"] if p["role"] == "target"]
        tid = next(t for t in tids if d["tables"][t].get("certified"))
        d["tables"][tid]["cert_key"] = (int(d["tables"][tid]["cert_key"]) % 10) + 1
        d["commitment_sha256"] = RV.recompute_decode_commitment(ctx, d)
        k["decode_commitment_sha256"] = d["commitment_sha256"]
        core = {kk: vv for kk, vv in k.items() if kk != "commitment_sha256"}
        k["commitment_sha256"] = hashlib.sha256(ctx.RV41._canonical(core)).hexdigest()
        H.dump_json(d, dp)
        H.dump_json(k, kp)
        cp = os.path.join(ws, "publish", "commitments_B.txt")
        txt = open(cp).read().replace(old_d, d["commitment_sha256"]).replace(old_k, k["commitment_sha256"])
        with open(cp, "w") as fh:
            fh.write(txt)
        consistent = RV.recompute_decode_commitment(ctx, d) == d["commitment_sha256"]
        R.call(st, "s4g_referee.py", "--ws", ws, "final", *R.pubfiles(ws, ["A", "B"]), tag="final on a forged decode")
        o = R.outcome(ws)
        c1b = (o.get("c1") or {}).get("B") or {}
        return dict(ok=consistent and o["outcome"] == "no-conclusion" and
                    c1b.get("reasons") == ["DECODE_INTEGRITY_NOT_REPRODUCED"] and o["n_false_reported"] == 0,
                    forged_commitments_consistent=consistent, outcome=o["outcome"], c1_B=c1b,
                    reason=(o.get("reason") or "")[:200])
    B("I04_C1c_forged_decode_with_consistent_public_commitments", i04)

    def i05():
        ws, st = R.from_ckpt("T2", "i05")
        f = sorted(x for x in os.listdir(isa_dir(ws)) if x.endswith(".qasm"))[0]
        with open(os.path.join(isa_dir(ws), f), "a") as fh:
            fh.write("// copy changed after the audit\n")
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=0,
                        tag="plan A: the submitted circuits are the QPY reproductions of the audited text")
        return dict(ok=True, note="accepted as in w13 (G5_copy_change_accepted_as_expected): submission uses the QPY "
                                  "files, whose QASM reproduction must equal the audited sha256")
    B("I05_G5_isa_qasm_copy_changed_after_audit_accepted", i05)

    def i05b():
        ws, st = R.from_ckpt("T2", "i05b")
        ids = a_ids()
        q = [os.path.join(isa_dir(ws), f"{c}.qpy") for c in ids[:2]]
        tmp = q[0] + ".tmp"
        os.rename(q[0], tmp)
        os.rename(q[1], q[0])
        os.rename(tmp, q[1])
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1, tag="QPY swapped")
        return dict(ok="QPY file changed" in out)
    B("I05b_G5b_qpy_swapped_refused", i05b)

    def i05c():
        ws, st = R.from_ckpt("T2", "i05c")
        ids = a_ids()
        q = [os.path.join(isa_dir(ws), f"{c}.qpy") for c in ids[:2]]
        tmp = q[0] + ".tmp"
        os.rename(q[0], tmp)
        os.rename(q[1], q[0])
        os.rename(tmp, q[1])
        mp = os.path.join(isa_dir(ws), "isa_manifest.json")
        man = jl(mp)
        a0, a1 = man["circuits"][ids[0]], man["circuits"][ids[1]]
        for k_ in ("qpy_sha256", "isa_qasm_sha256"):
            a0[k_], a1[k_] = a1[k_], a0[k_]
        H.dump_json(man, mp)
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1,
                        tag="QPY swapped + manifest rewritten")
        return dict(ok="audit receipt does not cover" in out or "differs from the audited" in out, last=out[-160:])
    B("I05c_G5c_qpy_swapped_manifest_rewritten_refused", i05c)

    def i06():
        ws, st = R.from_ckpt("T2", "i06")
        cfg = jl(os.path.join(ws, "run_config.json"))
        p = H.rp(cfg, cfg["campaign"])
        raw = open(p, "rb").read()
        os.chmod(p, 0o644)
        try:
            D = json.loads(raw.decode())
            D["jobs"][0]["max_execution_time_s"] = 200
            with open(p, "w") as fh:
                json.dump(D, fh, indent=1)
            _, out = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1,
                            tag="registration changed after the preflight")
        finally:
            with open(p, "wb") as fh:
                fh.write(raw)
        return dict(ok="registration sha256" in out and hashlib.sha256(open(p, "rb").read()).hexdigest()
                    == cfg["campaign_sha256"])
    B("I06_G6_registration_changed_same_declared_sha_refused", i06)

    def i07():
        ws, st = R.from_ckpt("T4", "i07")
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "B", "--confirm", "B",
                        "--public-run-files", rf(ws), expect=1, tag="second B")
        return dict(ok="already has an IBM job record" in out)
    B("I07_G7_second_submission_of_B_refused", i07)

    def i08():
        ws, st = R.from_ckpt("T2", "i08")
        p = os.path.join(M.REF, "s5_publish.py")
        raw = open(p, "rb").read()
        try:
            with open(p, "ab") as fh:
                fh.write(b"\n# integrate I08: changed after the preflight\n")
            _, out = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1,
                            tag="chain script changed after the preflight")
        finally:
            with open(p, "wb") as fh:
                fh.write(raw)
        restored = hashlib.sha256(open(p, "rb").read()).hexdigest() == hashlib.sha256(raw).hexdigest()
        return dict(ok="run file(s) differ" in out and restored, restored_byte_identical=restored)
    B("I08_H1_chain_script_changed_after_preflight_refused", i08)

    def i09():
        ws, st = R.from_ckpt("T2", "i09")
        good = rf(ws)
        with open(os.path.join(ws, "publish", "RUN_FILES.sha256"), "a") as fh:
            fh.write("0" * 64 + "  extra\n")
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A",
                        "--public-run-files", good, expect=1, tag="RUN_FILES edited after publication")
        return dict(ok="differs from the local one" in out)
    B("I09_H2_run_files_edited_after_publication_refused", i09)

    def i10():
        ws, st = R.from_ckpt("T2", "i10")
        p = os.path.join(ws, "operator", "audit_receipt_A.json")
        rc = jl(p)
        rc.pop("hardened", None)
        H.dump_json(rc, p)
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1, tag="receipt without hardened")
        return dict(ok="BOTH audits clean" in out)
    B("I10_H4b_receipt_without_hardened_audit_refused", i10)

    def i11():
        ws, st = R.from_ckpt("T2", "i11")
        p = os.path.join(ws, "operator", "calib", "calib_report.json")
        rep = jl(p)
        rep["placement"] = list(reversed(rep["placement"]))
        H.dump_json(rep, p)
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1, tag="PRE on another placement")
        return dict(ok="another backend or placement" in out)
    B("I11_H7_prejob_other_placement_refused", i11)

    def i12():
        ws, st = R.from_ckpt("T2", "i12")
        os.remove(os.path.join(ws, "operator", "calib", "calib_report.json"))
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1, tag="no PRE report")
        return dict(ok="no pre-job report" in out)
    B("I12_H8_no_prejob_report_refused", i12)

    # -------------------------------------------------------------------- w13 guide self-test negatives
    def i13():
        ws, st = R.from_ckpt("T2", "i13")
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--public-run-files", rf(ws),
                        expect=1, tag="no --confirm")
        return dict(ok="--confirm A is required" in out and not os.path.exists(H.record_path(ws, "A")))
    B("I13_submit_without_confirm_refused", i13)

    def i14():
        ws, st = R.from_ckpt("T2a", "i14")
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "B", "--confirm", "B",
                        "--public-run-files", rf(ws), expect=1, tag="B before the gate")
        return dict(ok="no referee gate file" in out)
    B("I14_job_B_before_gate_refused", i14)

    def i15():
        ws, st = R.from_ckpt("T2", "i15")
        os.remove(os.path.join(ws, "operator", "audit_receipt_A.json"))
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1, tag="no audit receipt")
        return dict(ok="no referee audit receipt" in out)
    B("I15_job_A_without_audit_receipt_refused", i15)

    def i16():
        ws, st = R.from_ckpt("T2a", "i16")
        _, out = R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A",
                        "--public-run-files", rf(ws), expect=1, tag="second A")
        return dict(ok="already has an IBM job record" in out)
    B("I16_second_submission_of_A_refused", i16)

    def i17():
        ws, st = R.from_ckpt("T1", "i17")
        snaps = sorted(f for f in os.listdir(os.path.join(ws, "operator")) if f.startswith("calib_ibm_kingston"))
        sp = os.path.join(ws, "operator", snaps[-1])
        snap = jl(sp)
        for q in snap["qubits"].values():
            if q.get("t1_us") is not None:
                q["t1_us"] = 150.0                           # inside the filter (>= 100 us), outside the region (176.7)
        np_ = os.path.join(ws, "operator", "calib_ibm_kingston_T1_150us.json")
        H.dump_json(snap, np_)
        lc = os.path.join(ws, "operator", "layout_choice.json")
        if os.path.exists(lc):
            os.remove(lc)
        _, out = R.call(st, "s4a_layout.py", "--ws", ws, "--snapshot", np_, expect=1, tag="outside simulated region")
        _, out2 = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1,
                         tag="A refused: placement outside the simulated region")
        return dict(ok="REGISTERED RULE" in out and os.path.exists(lc) and
                    not jl(lc)["choice"]["inside_simulated_region"] and "outside the simulated region" in out2,
                    last=out2[-200:])
    B("I17_placement_outside_simulated_region_not_run", i17)

    def probe_tamper(name, ops, must_fail):
        ws, st = R.from_ckpt("T1b", name, dict(tamper={"P1": ops}, pending_reads={}, usage_pending_reads={}))
        R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston", "--confirm", "P1",
               "--public-run-files", rf(ws))
        R.call(st, "s3_probe.py", "--ws", ws, "fetch", "--job", "P1", expect=1, tag=f"{name} P1 -> DNS")
        rep = jl(os.path.join(ws, "operator", "probe", "P1_report.json"))["report"]
        R.call(st, "s3c_calib.py", "--ws", ws, "build", "--backend", "ibm_kingston")
        R.call(st, "s4c_audit.py", "--ws", ws, "--job", "PRE")
        R.call(st, "s3c_calib.py", "--ws", ws, "submit", "--backend", "ibm_kingston", "--confirm", "PRE",
               "--public-run-files", rf(ws), expect=1, tag="PRE refused after the probe stop")
        R.call(st, "s4g_referee.py", "--ws", ws, "final", tag="close-out")
        return dict(ok=rep["verdict"] == "DO_NOT_START" and set(must_fail) <= set(rep["failed"]) and
                    R.outcome(ws)["outcome"] == "no-conclusion", failed=rep["failed"],
                    constants_source=rep.get("constants_source"))
    B("I18_probe_F5_cb_rows_permuted", lambda: probe_tamper(
        "i18", [{"op": "perm_rows", "reg": "cb", "pubs": "id:PRB_ALIGN"}], ["F5_row_alignment"]))
    B("I19_probe_F6_rows_sorted", lambda: probe_tamper(
        "i19", [{"op": "sort_rows", "pubs": "id:PRB_ALIGN"}], ["F6_order_guard_ALIGN"]))
    B("I20_probe_F7_registers_swapped", lambda: probe_tamper(
        "i20", [{"op": "swap_regs", "pubs": "all"}], ["F7_bit_convention"]))

    # -------------------------------------------------------------------- NaN usage (C5)
    def i21():
        ws, st = R.from_ckpt("T1b", "i21", dict(usage={"P1": "nan"}, pending_reads={}, usage_pending_reads={}))
        R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston", "--confirm", "P1",
               "--public-run-files", rf(ws))
        R.call(st, "s3_probe.py", "--ws", ws, "fetch", "--job", "P1", expect=1, tag="P1 usage NaN -> DNS")
        rep = jl(os.path.join(ws, "operator", "probe", "P1_report.json"))["report"]
        led = H.ledger(ws)["entries"]
        return dict(ok=rep["verdict"] == "DO_NOT_START" and "F9_usage" in rep["failed"] and bool(stopped(ws)),
                    failed=rep["failed"], stop=(stopped(ws) or [""])[-1][:160],
                    ledger_usage=[e["usage_s"] for e in led])
    B("I21_C5_P1_usage_NaN_DNS", i21)

    def i37():
        ws, st = R.from_ckpt("T1b", "i37", dict(usage={"P2": "nan"}, pending_reads={}, usage_pending_reads={}))
        for j in ("P1", "P1b", "P2"):
            R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", j, "--backend", "ibm_kingston", "--confirm", j,
                   "--public-run-files", rf(ws))
            R.call(st, "s3_probe.py", "--ws", ws, "fetch", "--job", j, expect=1 if j == "P2" else 0, tag=f"i37 {j}")
        s = stopped(ws)
        return dict(ok=bool(s) and "P2_USAGE_NOT_REPORTED" in s[-1], stop=(s or [""])[-1][:160])
    B("I37_C5_P2_usage_NaN_DNS", i37)

    def i22():
        ws, st, nx = gate_from_T2("i22", dict(usage={"A": "nan"}, pending_reads={}))
        rec = jl(H.record_path(ws, "A"))
        return dict(ok=nx["action"] == "SUBMIT" and rec["usage_counted_s"] == 116.0 and rec["usage_s"] is None,
                    counted_A=rec["usage_counted_s"], cap_B=nx.get("cap_s"))
    B("I22_C5_A_usage_NaN_counted_cap_plus_tol", i22)

    def i23():
        ws, st, summ = R.campaign_from("T2", "i23", dict(usage={"B": "nan"}))
        rec = jl(H.record_path(ws, "B"))
        return dict(ok=summ["outcome"] == "success" and rec["usage_counted_s"] == float(rec["cap_s"]) + 5.0 and
                    rec["budget_after"] == "continue", outcome=summ["outcome"], counted_B=rec["usage_counted_s"],
                    cap_B=rec["cap_s"])
    B("I23_C5_B_usage_NaN_counted_after_B", i23)

    # -------------------------------------------------------------------- close-out / ambiguity
    def i24():
        ws, st = R.from_ckpt("T2", "i24", dict(pending_reads={}))
        R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rf(ws))
        jid = jl(H.record_path(ws, "A"))["job_id"]
        mp = os.path.join(st, "_jobs", jid + ".json")
        m = jl(mp)
        m["cancelled"] = True
        with open(mp, "w") as fh:
            json.dump(m, fh)
        R.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", expect=1, tag="A cancelled")
        R.call(st, "s4g_referee.py", "--ws", ws, "final", tag="close-out")
        o = R.outcome(ws)
        return dict(ok=o["outcome"] == "no-conclusion" and "CANCELLED" in o["reason"], reason=o["reason"][:160])
    B("I24_job_A_cancelled_closeout", i24)

    def i25():
        ws, st = R.from_ckpt("T3", "i25", dict(raise_after_accept=["B"]))
        _, o1 = R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "B", "--confirm", "B", "--public-run-files",
                       rf(ws), expect=1, tag="B ambiguous")
        R.call(st, "s4d_submit.py", "--ws", ws, "reconcile", "--job", "B", tag="reconcile B -> adopt")
        R.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "B", tag="fetch adopted B")
        R.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "B")
        R.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "B")
        R.call(st, "s4p_order.py", "--ws", ws, "verify")
        R.call(st, "s4g_referee.py", "--ws", ws, "final", *R.pubfiles(ws, ["A", "B"]))
        o = R.outcome(ws)
        n_jobs = len([f for f in os.listdir(os.path.join(st, "_jobs")) if f.startswith("stub-B") and f.endswith(".json")])
        return dict(ok="AMBIGUOUS" in o1 and o["outcome"] == "success" and n_jobs == 1, outcome=o["outcome"],
                    n_ibm_jobs_B=n_jobs)
    B("I25_job_B_ambiguous_after_accept_adopted_success", i25)

    def i26():
        ws, st = R.from_ckpt("T1q", "i26", dict(raise_before_accept=["PRE"], usage_pending_reads={}))
        R.call(st, "s3c_calib.py", "--ws", ws, "submit", "--backend", "ibm_kingston", "--confirm", "PRE",
               "--public-run-files", rf(ws), expect=1, tag="PRE not accepted")
        R.call(st, "s3c_calib.py", "--ws", ws, "submit", "--backend", "ibm_kingston", "--confirm", "PRE",
               "--public-run-files", rf(ws), expect=1, tag="resubmit refused before reconcile")
        R.call(st, "s3c_calib.py", "--ws", ws, "reconcile", "--job", "PRE", expect=2, tag="none found")
        R.call(st, "s3c_calib.py", "--ws", ws, "reconcile", "--job", "PRE", "--dashboard-shows-none", tag="void")
        R.call(st, "s3c_calib.py", "--ws", ws, "submit", "--backend", "ibm_kingston", "--confirm", "PRE",
               "--public-run-files", rf(ws), tag="retry")
        R.call(st, "s3c_calib.py", "--ws", ws, "fetch", tag="PRE fetch")
        R.call(st, "s3c_calib.py", "--ws", ws, "evaluate", tag="PRE -> START")
        n_jobs = len([f for f in os.listdir(os.path.join(st, "_jobs")) if f.startswith("stub-PRE") and f.endswith(".json")])
        return dict(ok=jl(os.path.join(ws, "publish", "calib_report.json"))["verdict"] == "START" and n_jobs == 1,
                    n_ibm_jobs_PRE=n_jobs)
    B("I26_PRE_not_accepted_void_retry_START", i26)

    def i27():
        import qiskit.qasm3 as Q3
        from qiskit import qpy
        ws, st = R.from_ckpt("T1", "i27")
        man_p = os.path.join(isa_dir(ws), "isa_manifest.json")
        man = jl(man_p)
        kat = [p["id"] for p in H.job_by_name(R.campaign, "A")["pubs"] if p["role"] == "kat"][0]
        qp = os.path.join(isa_dir(ws), f"{kat}.qasm")
        lines = open(qp).read().splitlines()
        ix = next(i for i, x in enumerate(lines) if x.strip().startswith("cz "))
        c = Q3.loads("\n".join(lines[:ix] + lines[ix + 1:]) + "\n")
        new = Q3.dumps(c)
        open(qp, "w").write(new)
        with open(os.path.join(isa_dir(ws), f"{kat}.qpy"), "wb") as fh:
            qpy.dump(c, fh)
        man["circuits"][kat]["isa_qasm_sha256"] = H.sha256_text(new)
        man["circuits"][kat]["qpy_sha256"] = H.sha256_file(os.path.join(isa_dir(ws), f"{kat}.qpy"))
        H.dump_json(man, man_p)
        _, out = R.call(st, "s4c_audit.py", "--ws", ws, "--job", "A", expect=1, tag="KAT first CZ deleted -> alarm")
        R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1, tag="A refused")
        R.call(st, "s4g_referee.py", "--ws", ws, "final", tag="close-out after the audit alarm")
        o = R.outcome(ws)
        return dict(ok="CIRCUIT_KEY_MISMATCH" in out and o["outcome"] == "no-conclusion" and "audit alarm" in o["reason"],
                    reason=o["reason"][:160])
    B("I27_audit_alarm_KAT_CZ_deleted_closeout", i27)

    # -------------------------------------------------------------------- data-level pipeline errors (V-eval4 H8)
    def data_branch(name, tamper, expect_outcome, check=None):
        ws, st, summ = R.campaign_from("T2", name, dict(tamper=tamper))
        ok = summ.get("outcome") == expect_outcome and int(summ.get("n_false_reported") or 0) == 0
        if check:
            ok = ok and check(summ)
        keep = {k: summ.get(k) for k in ("outcome", "reason", "n_certified_correct", "n_false_reported", "duplicate",
                                          "randomisation", "gate")}
        o = R.outcome(ws) or {}
        tr = o.get("trail") or []
        keep["last_trail"] = {k: tr[-1].get(k) for k in ("job", "kind", "action", "validity", "reasons")} if tr else None
        return dict(ok=ok, **keep)
    B("I28_A_registers_swapped_gate_STOP", lambda: data_branch(
        "i28", {"A": [{"op": "swap_regs", "pubs": "all"}]}, "no-conclusion",
        lambda s: s["gate"]["action"] == "STOP"))
    B("I29_B_registers_swapped_INVALID", lambda: data_branch(
        "i29", {"B": [{"op": "swap_regs", "pubs": "all"}]}, "no-conclusion",
        lambda s: "invalidated" in (s.get("reason") or "")))      # referee_targets reason "job B invalidated: ..."
    B("I30_B_cb_bit_order_reversed_INVALID", lambda: data_branch(
        "i30", {"B": [{"op": "bitrev", "reg": "cb", "pubs": "all"}]}, "no-conclusion"))
    B("I32_A_KAT_data_copied_into_KF_gate_STOP", lambda: data_branch(
        "i32", {"A": [{"op": "copy", "from": "role:kat#0", "to": "role:kf"}]}, "no-conclusion",
        lambda s: s["gate"]["action"] == "STOP"))
    B("I33_B_target_data_copied_into_KF_replica_INVALID", lambda: data_branch(
        "i33", {"B": [{"op": "copy", "from": "role:target#0", "to": "role:kf"}]}, "no-conclusion"))
    B("I34_B_one_target_copied_into_all_targets_duplicate_block", lambda: data_branch(
        "i34", {"B": [{"op": "copy", "from": "role:target#0", "to": "role:target"}]}, "no-conclusion",
        lambda s: s["duplicate"] and s["duplicate"]["n_blocked"] == 10 and s["duplicate"]["n_false_removed"] == 9
        and s["duplicate"]["n_correct_removed"] == 1 and s["randomisation"] and s["randomisation"]["p"] in ("1", "1/1")))
    B("I35_B_target_cb_rows_permuted_not_certified", lambda: data_branch(
        "i35", {"B": [{"op": "perm_rows", "reg": "cb", "pubs": "role:target"}]}, "no-conclusion",
        lambda s: s["n_certified_correct"] == 0))

    # -------------------------------------------------------------------- re-blind derivation (fix F2) + run files (F1)
    def i38():
        """An instance whose reblinding block names another derivation rule: preflight refuses (nothing written)."""
        tmp = os.path.join(R.base, "inst_other_rule")
        R.rm(tmp)
        shutil.copytree(R.inst, tmp)
        p = os.path.join(tmp, "public", "campaign_reblinded.json")
        os.chmod(p, 0o644)
        D = jl(p)
        D["reblinding"]["rule_sha256"] = "0" * 64
        with open(p, "w") as fh:
            json.dump(D, fh, indent=1)
        ip = os.path.join(tmp, "INSTANCE.json")
        os.chmod(ip, 0o644)
        inst = jl(ip)
        inst["derived_sha256"] = H.sha256_file(p)
        with open(ip, "w") as fh:
            json.dump(inst, fh, indent=1)
        ws = R.ws("i38")
        R.rm(ws)
        _, out = R.call(None, "s0_preflight.py", "--ws", ws, "--rehearsal", "--instance", tmp, "--campaign-sha256",
                        inst["derived_sha256"], expect=1, tag="instance of an unregistered rule")
        R.rm(tmp)
        return dict(ok="UNREGISTERED derivation rule" in out and not os.path.exists(os.path.join(ws, "run_config.json")),
                    last=out[-200:])
    B("I38_F2_instance_of_unregistered_rule_refused_at_preflight", i38)

    def i39():
        """A re-blind tool whose bytes differ from the registered tool refuses to derive (registered tool only).  The
        changed copy is written to the scratch area; it is executed in process as the tool module with its __file__
        pointing at the changed copy (a copy outside the repository cannot locate research/r6_m4_redesign, which
        would stop it earlier for an unrelated reason)."""
        import importlib.util as _iu
        tool = os.path.join(M.HERE, "chain", "secrets", "reblind_v4x.py")
        tdir = os.path.join(R.base, "tool_copy")
        R.rm(tdir)
        os.makedirs(tdir)
        changed = os.path.join(tdir, "reblind_v4x.py")
        with open(changed, "w") as fh:
            fh.write(open(tool).read() + "\n# changed copy\n")
        spec = _iu.spec_from_file_location("i39_reblind", tool)
        T = _iu.module_from_spec(spec)
        spec.loader.exec_module(T)
        T.__file__ = changed                                   # the bytes whose sha256 the tool checks
        out_dir = os.path.join(R.base, "inst_by_changed_tool")
        R.rm(out_dir)
        msg = ""
        try:
            T.main(["prepare", "--registration", M.DRAFT, "--registration-sha256", M.sha_f(M.DRAFT), "--out", out_dir])
        except SystemExit as exc:
            msg = str(exc)
        ok = "differs from the tool registered" in msg and not os.path.exists(os.path.join(out_dir, "referee_sigma"))
        R.rm(tdir)
        if os.path.exists(out_dir):
            R.rm(out_dir)
        return dict(ok=ok, last=msg[:200])
    B("I39_F2_changed_reblind_tool_refuses", i39)

    def i40():
        """A registration (derived from a changed DRAFT copy in the scratch area) that does not pin one chain file:
        preflight refuses before writing (fix F1)."""
        src = jl(M.DRAFT)
        key = [k for k in src["pins"] if k.endswith("/guide/ref/s5_publish.py")][0]
        del src["pins"][key]
        reg = os.path.join(R.base, "draft_unpinned.json")
        raw = (json.dumps(src, indent=1, ensure_ascii=False) + "\n").encode()
        with open(reg, "wb") as fh:
            fh.write(raw)
        import subprocess
        inst_dir = os.path.join(R.base, "inst_unpinned")
        R.rm(inst_dir)
        r = subprocess.run([M.PY, "-I", "-B", os.path.join(M.HERE, "chain", "secrets", "reblind_v4x.py"), "prepare",
                            "--registration", reg, "--registration-sha256", hashlib.sha256(raw).hexdigest(), "--out",
                            inst_dir], capture_output=True, text=True)
        if r.returncode != 0:
            return dict(ok=False, error="derivation failed: " + (r.stdout + r.stderr)[-200:])
        inst = jl(os.path.join(inst_dir, "INSTANCE.json"))
        ws = R.ws("i40")
        R.rm(ws)
        _, out = R.call(None, "s0_preflight.py", "--ws", ws, "--rehearsal", "--instance", inst_dir, "--campaign-sha256",
                        inst["derived_sha256"], expect=1, tag="chain file not pinned")
        R.rm(inst_dir)
        os.remove(reg)
        return dict(ok="not pinned by the registration" in out and not os.path.exists(os.path.join(ws, "run_config.json")),
                    last=out[-200:])
    B("I40_F1_unpinned_chain_file_refused_at_preflight", i40)

    # -------------------------------------------------------------------- w14 PART integrate round 2 (F7-F13)
    def i41():
        """F9: the SIGMA seal is moved away (unreadable) from the checkpoint after the pre-job until Job B is analysed;
        Job A, the export-fidelity re-fetch, the gate (PSI seal), the order release, the audit of B (PSI seal + label-
        invariant binding), Job B and the analysis all run; the seal is put back only for the final verdict."""
        sig = os.path.join(R.inst, "referee_sigma")
        hid = sig + ".hidden_by_i41"
        os.rename(sig, hid)
        restored = []

        def hook(stage, ws, st):
            if stage == "after_analyst_B" and os.path.exists(hid):
                os.rename(hid, sig)
                restored.append(True)
        try:
            ws, st, summ = R.campaign_from("T2", "i41", tamper_hook=hook)
        finally:
            if os.path.exists(hid):
                os.rename(hid, sig)
        ev = [e["step"] for e in H.events(ws)]
        n_open = ev.count("sigma_seal_opened")
        first_open = ev.index("sigma_seal_opened") if "sigma_seal_opened" in ev else None
        return dict(ok=summ.get("outcome") == "success" and bool(restored) and n_open >= 1 and
                    first_open is not None and first_open > max(i for i, x in enumerate(ev) if x == "gate"),
                    outcome=summ.get("outcome"), sigma_opened_events=n_open)
    B("I41_F9_sigma_seal_absent_until_final_success", i41)

    def i42():
        """F9: final with the decode commitment of B not public (removed from publish/) -> the SIGMA seal is refused,
        no outcome is written."""
        ws, st = R.from_ckpt("T4", "i42")
        os.remove(os.path.join(ws, "publish", "commitments_B.txt"))
        _, out = R.call(st, "s4g_referee.py", "--ws", ws, "final", *R.pubfiles(ws, ["A"]), expect=1,
                        tag="final before commitments_B is public")
        ev = [e["step"] for e in H.events(ws)]
        return dict(ok="SIGMA seal opens only after" in out and "sigma_seal_opened" not in ev and
                    not os.path.exists(os.path.join(ws, "publish", "outcome.json")), last=out.strip()[-160:])
    B("I42_F9_sigma_refused_before_commitments_public", i42)

    def forge_shots(ws, job, roles_to_swap):
        """Operator-side forgery BEFORE publication: swap the cells of two PUBs of the shot file and publish the
        forged file's sha256 (the per-PUB cell hashes are recomputed, so the analyst and C1 accept it)."""
        import base64 as _b64
        sp = os.path.join(ws, "handoff", f"shots_{job}.json")
        d = jl(sp)
        idx = [i for i, p in enumerate(d["pubs"]) if roles_to_swap(p["id"])][:2]
        i, j = idx
        for k in ("cells_b64", "cells_sha256", "n"):
            d["pubs"][i][k], d["pubs"][j][k] = d["pubs"][j][k], d["pubs"][i][k]
        for p in d["pubs"]:
            p["cells_sha256"] = hashlib.sha256(_b64.b64decode(p["cells_b64"])).hexdigest()
        with open(sp, "w") as fh:
            json.dump(d, fh, indent=1)
        sha = H.sha256_file(sp)
        with open(os.path.join(ws, "publish", f"shots_{job}.sha256"), "w") as fh:
            fh.write(f"{sha}  shots_{job}.json\n")
        rp_ = H.record_path(ws, job)
        rec = jl(rp_)
        rec["shots_file_sha256"] = sha
        H.dump_json(rec, rp_)

    def i43():
        roles = {p["id"]: p["role"] for p in H.job_by_name(R.campaign, "B")["pubs"]}

        def hook(stage, ws, st):
            if stage == "after_fetch_B":
                forge_shots(ws, "B", lambda cid: roles[cid] == "target")
        ws, st, summ = R.campaign_from("T2", "i43", tamper_hook=hook)
        o = R.outcome(ws) or {}
        rfB = jl(os.path.join(ws, "publish", "refetch_B.json"))
        c1B = (o.get("c1") or {}).get("B") or {}
        return dict(ok=summ.get("outcome") == "no-conclusion" and "EXPORT_FIDELITY_MISMATCH" in json.dumps(o)
                    and "INVALID" in (o.get("reason") or "") and rfB["match"] is False and
                    int(summ.get("n_false_reported") or 0) == 0,
                    outcome=summ.get("outcome"), reason=(o.get("reason") or "")[:200], refetch_match=rfB["match"],
                    c1_reasons_B=c1B.get("reasons"))
    B("I43_F13_B_shot_file_forged_before_publication_INVALID", i43)

    def i44():
        roles = {p["id"]: p["role"] for p in H.job_by_name(R.campaign, "A")["pubs"]}

        def hook(stage, ws, st):
            if stage == "after_fetch_A":
                forge_shots(ws, "A", lambda cid: roles[cid] == "kat")
        ws, st, summ = R.campaign_from("T2", "i44", tamper_hook=hook)
        g = jl(os.path.join(ws, "publish", "gate_A.json"))
        return dict(ok=g["gate_action"] == "STOP" and "EXPORT_FIDELITY_MISMATCH" in json.dumps(g) and
                    summ.get("outcome") == "no-conclusion" and g.get("export_fidelity_ok") is False,
                    gate=g["gate_action"], reasons=g["gate_reasons"])
    B("I44_F13_A_shot_file_forged_gate_STOP", i44)

    def i45():
        ws, st = R.from_ckpt("T2a", "i45")
        R.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")
        R.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A")
        R.call(st, "s4g_referee.py", "--ws", ws, "gate", *R.pubfiles(ws, ["A"], refetch=False), tag="gate, no refetch")
        g = jl(os.path.join(ws, "publish", "gate_A.json"))
        nx = jl(os.path.join(ws, "operator", "next_cap_B.json"))
        return dict(ok=g["gate_action"] == "STOP" and "EXPORT_FIDELITY_NOT_CHECKED" in g["gate_reasons"] and
                    nx["action"] == "STOP", reasons=g["gate_reasons"])
    B("I45_F13_gate_without_refetch_record_STOP", i45)

    def i46():
        ws = R.ws("happy")
        a = jl(os.path.join(ws, "referee_sealed", "audit_B.json"))
        rc = jl(os.path.join(ws, "operator", "audit_receipt_B.json"))
        roles = {p["id"]: p["role"] for p in H.job_by_name(R.campaign, "B")["pubs"]}
        bad = 0
        for part in ("delivered", "isa"):
            for cid, row in a[part]["rows"].items():
                if roles.get(cid) == "target" and ({"key", "key_nearest"} & set(row)):
                    bad += 1
        kat_keyed = all("key" in row for cid, row in a["delivered"]["rows"].items() if roles.get(cid) == "kat")
        return dict(ok=bad == 0 and kat_keyed and a["target_binding_alarm"] is False and
                    "ok" in rc.get("target_binding", "") and rc["verdict"] == "ALL_CIRCUITS_MATCH_SEALED_KEYS",
                    target_rows_with_key=bad, binding=rc.get("target_binding"))
    B("I46_F9_audit_records_no_target_key", i46)

    def i47():
        """In-process referee on the finished happy workspace: (a) exact computation forced to fail -> outcome,
        statuses and duplicate block unchanged, p NOT COMPUTED; (b) audit binding != SIGMA -> no conclusion."""
        ws = R.ws("happy")
        cfg = H.load_config(ws)
        campaign, csha, _ = H.load_campaign(cfg)
        RV = H.load_module(cfg, campaign, "referee_v42", ws)
        ctx = RV.Ctx42(H.rp(cfg, cfg["campaign"]), cfg["campaign_sha256"], cfg["r6_dir"], H.rp(cfg, cfg["analyst_view"]))
        import importlib.util as _iu
        spec = _iu.spec_from_file_location("s4g_mod", os.path.join(M.REF, "s4g_referee.py"))
        G = _iu.module_from_spec(spec)
        spec.loader.exec_module(G)
        pub = G.public_values([os.path.join(ws, "readback", f) for f in ("commitments_A.txt", "shots_A.sha256",
                                                                          "commitments_B.txt", "shots_B.sha256")], [])
        data = {j: G.local_data(ws, j) for j in ("A", "B")}
        dec = {j: v["decode"] for j, v in data.items()}
        kf = {j: v["kfg"] for j, v in data.items()}
        sh = {j: v["shot_path"] for j, v in data.items()}
        published = {j: dict(decode=pub[j]["decode"], kfg=pub[j]["kfg"]) for j in data}
        pshots = {j: pub[j]["shots"] for j in data}
        rf = {j: G.load_refetch(ws, j) for j in data}
        psi = H.load_psi_checked(cfg, campaign)
        PO = H.load_module(cfg, campaign, "pub_order")
        so = H.load_seed_block(cfg, campaign, PO)
        sub = jl(os.path.join(ws, "publish", "submission_B.json"))
        tids = [str(p["id"]) for p in H.job_by_name(campaign, "B")["pubs"] if p["role"] == "target"]
        binding = H.circuit_bound_keys(cfg, campaign, tids)

        def run(bind, broken=False):
            pre = RV.preseal(ctx, dec, sh, published, pshots, refetch=rf)
            orig = ctx.RX.null_counts
            if broken:
                ctx.RX.null_counts = lambda *x, **k: (_ for _ in ()).throw(ValueError("forced disagreement"))
            try:
                return RV.unseal(ctx, pre, dec, kf, sh, psi, lambda: H.load_sigma_checked(cfg, campaign, ws), so, sub,
                                 published, binding=bind)
            finally:
                ctx.RX.null_counts = orig
        good = run(binding)
        bad = run(binding, broken=True)
        sw = dict(binding)
        sw[tids[0]], sw[tids[1]] = sw[tids[1]], sw[tids[0]]
        mism = run(sw)
        same = good["outcome"] == bad["outcome"] and good["duplicate"] == bad["duplicate"] and \
            {t: r["outcome"] for t, r in good["targets"].items()} == {t: r["outcome"] for t, r in bad["targets"].items()}
        return dict(ok=bool(same and bad["randomisation"]["p"] == "NOT COMPUTED" and good["randomisation"]["computed"]
                            and mism["outcome"] == "no-conclusion" and "AUDIT_BINDING_NOT_SIGMA" in mism["reason"]),
                    outcome=good["outcome"], p=good["randomisation"]["p"], p_forced=bad["randomisation"]["p"],
                    binding_mismatch_outcome=mism["outcome"], psi_phase=good.get("psi_phase"))
    B("I47_F10_F9_referee_not_computed_and_binding_mismatch", i47)

    _ = (datetime, i02)
