"""selftest_offline.py -- OFFLINE rehearsal of every guide command (no IBM, no credentials, no qiskit-ibm-runtime).
w13 package version: also the published run-file list (--public-run-files), the mandatory hardened ISA audit (KF CZ
deletion that the registered audit misses; a qubit outside the placement), public commitments read back by the
referee (--public-commitment), and with --config-template ../v41_rehearsal_config.json the v4.1 features:
calibration pre-job (GO on noiseless Aer; DO_NOT_START on injected sticky 1s / high base error / missing metadata),
sealed + committed Job B PUB order (submitted shuffled, exported in registered order, opened after the verdict) and
KF-G (record map u <- (7v + 3) mod 16 in 10 % of the Job A KF rows: the frozen KF rule passes, KF-G alarms -> gate STOP).

Usage:
  $PY -I selftest_offline.py --ws <scratch dir OUTSIDE the repository> [--out <json>]

Runs the reference scripts as subprocesses exactly as the guide prints them, with an offline heavy-hex stand-in
backend (qiskit GenericBackendV2, control flow) and the qiskit-aer SamplerV2 (noiseless):
  s0 preflight -> s2 backend (--fake) -> s4a layout -> s3 probe P1 (offline) -> s4b prepare (--fake)
  -> s4c audit A -> s4d submit A (--offline) -> s4e fetch A -> s4f analyst A -> s4g gate
  -> s4c audit B -> s4d submit B (--offline) -> s4e fetch B -> s4f analyst B -> s4g final -> s6 package
plus negative cases: workspace inside the repository refused; placement outside the simulated noise region refused
without the explicit operator flag (the fake backend's T1 values are below the K-median x1.5 bound); probe detectors on misaligned / grouped / metadata-free
/ register-swapped results; acquisition-order detector on synthetic sequences; tampered ISA file refused; ISA circuit
with one CZ removed -> audit alarm -> submission refused; second submission of a job refused.
What this CANNOT show (needs the real service): IBM row order, circuit_metadata echo, usage reporting, sub-jobs,
max_execution_time enforcement, real noise.  The summary written to --out holds no ID and no key.
"""
import argparse
import json
import os
import pickle
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hwlib as H  # noqa: E402


def run(py, script, *args, expect=0):
    t0 = time.time()
    r = subprocess.run([py, "-I", os.path.join(HERE, script), *args], capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1", "HOME": os.environ.get("HOME", "/tmp")})
    ok = (r.returncode == expect) if expect is not None else True
    tail = (r.stdout.strip().splitlines() or [""])[-1][:300]
    return dict(script=script, args=[x if not x.startswith("/") else "<path>" for x in args], exit=r.returncode,
                expected_exit=expect, ok=ok, seconds=round(time.time() - t0, 1), last_line=tail,
                stderr_tail=r.stderr.strip()[-400:] if r.returncode != expect else "")


def probe_adversarial(ws):
    """Probe analysis on modified copies of the honest offline P1 result (in-process)."""
    import numpy as np
    from qiskit.primitives.containers import BitArray, DataBin, PrimitiveResult, SamplerPubResult
    import s3_probe as S3
    cfg = H.load_config(ws)
    campaign, _, _ = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    plan = H.load_json(os.path.join(P["probe"], "P1_plan.json"))
    with open(os.path.join(P["probe"], "P1_result_offline.pkl"), "rb") as fh:
        res = pickle.load(fh)
    rng = np.random.default_rng(7)

    def rebuild(fn_ca, fn_cb, keep_md=True, swap=False):
        out = []
        for pr in res:
            A, B = np.asarray(pr.data.ca.array), np.asarray(pr.data.cb.array)
            A2, B2 = fn_ca(A, B), fn_cb(A, B)
            if swap:
                A2, B2 = B2, A2
            db = DataBin(ca=BitArray(A2, 4), cb=BitArray(B2, 4), shape=())
            md = dict(pr.metadata) if keep_md else {"shots": pr.metadata.get("shots")}
            out.append(SamplerPubResult(db, metadata=md))
        return PrimitiveResult(out, metadata={})

    def grouped(A, B):
        idx = np.lexsort((B[:, 0], A[:, 0]))
        return idx

    cases = {
        "honest": (res, "PASS", []),
        "cb_rows_permuted": (rebuild(lambda A, B: A, lambda A, B: B[rng.permutation(len(B))]), "FAIL",
                             ["F5_row_alignment"]),
        "rows_grouped_by_outcome": (rebuild(lambda A, B: A[grouped(A, B)], lambda A, B: B[grouped(A, B)]), "FAIL",
                                    ["F6_order_guard_ALIGN"]),
        "no_circuit_metadata": (rebuild(lambda A, B: A, lambda A, B: B, keep_md=False), "FAIL",
                                ["F3_metadata_echo", "F4_pinned_export"]),
        "registers_swapped": (rebuild(lambda A, B: A, lambda A, B: B, swap=True), "FAIL", ["F7_bit_convention"]),
    }
    rows = {}
    for name, (r, want, must_fail) in cases.items():
        rec = dict(ws=ws, job="P1", offline=True, submitted=True, metrics={}, spans=dict(available=False))
        rep = S3.analyse(cfg, campaign, "P1", plan, r, rec)
        failed = [k for k, v in rep["checks"].items() if isinstance(v, dict) and v.get("ok") is False]
        rows[name] = dict(verdict=rep["verdict"], expected=want, failed_checks=failed,
                          ok=rep["verdict"] == want and all(m in failed for m in must_fail),
                          diagnosis=rep["checks"].get("F7_bit_convention", {}).get("per_pub", {}).get("PRB_PAT", {})
                          .get("diagnosis"))
    # acquisition-order fingerprint (P1b) on synthetic shot-to-shot memory sequences
    n, q = 2048, 0.39
    s = np.zeros(n, dtype=np.uint8)
    for t in range(1, n):
        s[t] = 0 if s[t - 1] == 1 else int(rng.random() < q)
    flip = rng.random(n) < 0.015
    s = s ^ flip
    mem_plan = dict(pubs=[dict(id="PRB_MEMORY", shots=n)], cap_s=10, predicted_usage_s=H.probe_prediction([n]))
    for name, seq, want in (("memory_acquisition_order", s, True), ("memory_shuffled", s[rng.permutation(n)], False)):
        A = (seq.astype(np.uint8)).reshape(-1, 1)
        db = DataBin(ca=BitArray(A, 4), cb=BitArray(np.zeros_like(A), 4), shape=())
        r = PrimitiveResult([SamplerPubResult(db, metadata={"circuit_metadata": {"id": "PRB_MEMORY"}})], metadata={})
        rec = dict(ws=ws, job="P1b", offline=True, submitted=True, metrics={}, spans=dict(available=False))
        rep = S3.analyse(cfg, campaign, "P1b", mem_plan, r, rec)
        f13 = rep["checks"]["F13_acquisition_order"]
        rows[name] = dict(f13_ok=f13["ok"], expected=want, ok=f13["ok"] is want, pi1=round(f13["pi1"], 3),
                          p11=round(f13["p11_observed"], 4))
    return rows


def pub_val(ws, name):
    """What the operator / referee would read back from the PUBLIC record (here: the local publish/ file)."""
    P = H.ws_paths(ws)
    try:
        if name == "RUN_FILES":
            return H.sha256_file(os.path.join(P["publish"], "RUN_FILES.sha256"))
        if name.startswith("ORDER_"):
            return open(os.path.join(P["publish"], f"PUB_ORDER_{name[6:]}.commitment")).read().split()[0]
        return open(os.path.join(P["publish"], f"commitment_{name}.txt")).read().split()[3]
    except FileNotFoundError:
        return "f" * 64             # the step that should have written it failed; later steps then fail visibly


def tamper_tests(py, ws):
    """Copies of the workspace after the audits: (1) edit one ISA file -> audit refuses; (2) remove one CZ from a KAT
    ISA circuit (manifest updated consistently) -> both audits alarm, submission refused; (3) remove one CZ from the KF
    ISA circuit -> the REGISTERED audit stays clean (product law kept) but the mandatory HARDENED audit alarms ->
    submission refused; (4) a law-invariant x;x pair on a qubit OUTSIDE the placement in a CAL circuit -> hardened
    audit placement alarm (E1) -> submission refused."""
    import qiskit.qasm3 as Q3
    from qiskit import qpy
    out = {}
    cfg = H.load_config(ws)
    campaign, _, _ = H.load_campaign(cfg)
    jA = H.job_by_name(campaign, H.first_job(campaign))
    kid = [str(p["id"]) for p in jA["pubs"] if p["role"] == "kat"][0]
    fid = [str(p["id"]) for p in jA["pubs"] if p["role"] == "kf"][0]
    cid_cal = [str(p["id"]) for p in jA["pubs"] if p["role"] == "cal"][0]
    pr = H.sha256_file(os.path.join(H.ws_paths(ws)["publish"], "RUN_FILES.sha256"))
    for case in ("edit_file", "drop_cz_kat", "drop_cz_kf", "outside_qubit_cal"):
        w2 = ws + "_" + case
        if os.path.exists(w2):
            shutil.rmtree(w2)
        shutil.copytree(ws, w2, ignore=shutil.ignore_patterns("analyst_*", "return"))
        P2 = H.ws_paths(w2)
        for f in ("job_A.json", "audit_receipt_A.json", "audit_receipt_B.json", "job_B.json", "next_cap_B.json"):
            p = os.path.join(P2["operator"], f)
            if os.path.exists(p):
                os.remove(p)
        tid = {"edit_file": kid, "drop_cz_kat": kid, "drop_cz_kf": fid, "outside_qubit_cal": cid_cal}[case]
        qa = os.path.join(P2["isa"], f"{tid}.qasm")
        if case == "edit_file":
            with open(qa, "a") as fh:
                fh.write("// edited\n")
            out[case] = run(py, "s4c_audit.py", "--ws", w2, "--job", "A", expect=1)
            shutil.rmtree(w2)
            continue
        with open(os.path.join(P2["isa"], f"{tid}.qpy"), "rb") as fh:
            c = qpy.load(fh)[0]
        m = c.copy_empty_like()
        if case == "outside_qubit_cal":
            emb = set(H.load_json(os.path.join(P2["isa"], "isa_manifest.json"))["placement"])
            q_out = next(q for q in range(c.num_qubits) if q not in emb)
            m.x(q_out)
            m.x(q_out)
            for ci in c.data:
                m.append(ci.operation, ci.qubits, ci.clbits)
        else:
            done = False
            for ci in c.data:
                if not done and ci.operation.name == "cz":
                    done = True
                    continue
                m.append(ci.operation, ci.qubits, ci.clbits)
        txt = Q3.dumps(m)
        with open(qa, "w") as fh:
            fh.write(txt)
        with open(os.path.join(P2["isa"], f"{tid}.qpy"), "wb") as fh:
            qpy.dump(m, fh)
        man_p = os.path.join(P2["isa"], "isa_manifest.json")
        man = H.load_json(man_p)
        man["circuits"][tid]["isa_qasm_sha256"] = H.sha256_text(txt)
        man["circuits"][tid]["qpy_sha256"] = H.sha256_file(os.path.join(P2["isa"], f"{tid}.qpy"))
        H.dump_json(man, man_p)
        out[case] = run(py, "s4c_audit.py", "--ws", w2, "--job", "A", expect=1)
        rc = H.load_json(os.path.join(P2["operator"], "audit_receipt_A.json"))
        out[case]["registered_ok"] = rc["registered"]["ok"]
        out[case]["hardened_verdict"] = rc["hardened"]["verdict"]
        out[case]["hardened_failed_checks"] = sorted(rc["hardened"]["failed_checks"])
        out[case + "_then_submit"] = run(py, "s4d_submit.py", "--ws", w2, "--job", "A", "--offline",
                                         "--accept-outside-sim-region", "--public-run-files", pr, expect=1)
        shutil.rmtree(w2)
    out["drop_cz_kf"]["ok"] = out["drop_cz_kf"]["ok"] and out["drop_cz_kf"]["registered_ok"] is True and \
        out["drop_cz_kf"]["hardened_verdict"] == "DO_NOT_SUBMIT"
    out["outside_qubit_cal"]["ok"] = out["outside_qubit_cal"]["ok"] and \
        "E1_qubits" in out["outside_qubit_cal"]["hardened_failed_checks"]
    return out


def decode_tamper_tests(py, ws):
    """After the final verdict: copies of the workspace with (1) a decode whose input campaign hash was edited,
    (2) a decode whose certification field was edited (commitment no longer recomputes), (3) the honest decodes but a
    public commitment value that differs from the local copy -> the referee refuses every time."""
    out = {}
    pub = ["--public-commitment", f"A={pub_val(ws, 'A')}", "--public-commitment", f"B={pub_val(ws, 'B')}"]
    for case in ("decode_inputs_edited", "decode_table_edited", "public_commitment_differs"):
        w2 = ws + "_" + case
        if os.path.exists(w2):
            shutil.rmtree(w2)
        shutil.copytree(ws, w2, ignore=shutil.ignore_patterns("return"))
        P2 = H.ws_paths(w2)
        p = os.path.join(P2["handoff"], "decode_A.json")
        d = H.load_json(p)
        args = list(pub)
        if case == "decode_inputs_edited":
            d["inputs"]["campaign_sha256"] = "0" * 64
        elif case == "decode_table_edited":
            t = next(v for v in d["tables"].values() if v.get("role") == "kat")
            t["certified"] = not t["certified"]
        else:
            args = ["--public-commitment", "A=" + "1" * 64, "--public-commitment", f"B={pub_val(ws, 'B')}"]
        with open(p, "w") as fh:
            json.dump(d, fh, indent=1, sort_keys=True)
        out[case] = run(py, "s4g_referee.py", "--ws", w2, "final", *args, expect=1)
        shutil.rmtree(w2)
    return out


def kfg_gate_test(py, ws):
    """v4.1 KF-G end to end on a copy after Job A: the KF PUB of shots_A gets a key-free record map dependence
    u <- (7 v + 3) mod 16 in 10 % of the rows (on the noiseless KF the FROZEN KF rule does not alarm -- 0 of 40 seeds,
    KF-G log E 354..569 -- so the stop is KF-G's), the shot-file hash is re-published, the analyst re-runs (honest
    commitment of the new data), and the gate must STOP because of KF-G.  (A u <- v copy in 5 % of the rows is too
    close to the threshold on the noiseless KF: log E -11 .. 71 depending on the seed.)"""
    import base64
    import numpy as np
    w2 = ws + "_kfg"
    if os.path.exists(w2):
        shutil.rmtree(w2)
    shutil.copytree(ws, w2, ignore=shutil.ignore_patterns("analyst_*", "return"))
    P2 = H.ws_paths(w2)
    cfg = H.load_config(w2)
    campaign, _, _ = H.load_campaign(cfg)
    for f in (os.path.join(P2["handoff"], "decode_A.json"), os.path.join(P2["publish"], "commitment_A.txt"),
              os.path.join(P2["operator"], "next_cap_B.json")):
        if os.path.exists(f):
            os.remove(f)
    sp = os.path.join(P2["handoff"], "shots_A.json")
    so = H.load_json(sp)
    kf_id = [str(p["id"]) for p in H.job_by_name(campaign, "A")["pubs"] if p["role"] == "kf"][0]
    rng = np.random.default_rng(20261207)
    for p in so["pubs"]:
        if p["id"] == kf_id:
            cells = np.frombuffer(base64.b64decode(p["cells_b64"]), dtype=np.uint8).astype(np.int64)
            u, v = cells >> 4, cells & 15
            m = rng.random(len(cells)) < 0.10
            u = np.where(m, (7 * v + 3) % 16, u)
            raw = ((u << 4) | v).astype(np.uint8).tobytes()
            p["cells_b64"] = base64.b64encode(raw).decode("ascii")
            p["cells_sha256"] = H.sha256_bytes(raw)
    with open(sp, "w") as fh:
        json.dump(so, fh, indent=1)
    with open(os.path.join(P2["publish"], "shots_A.sha256"), "w") as fh:
        fh.write(f"{H.sha256_file(sp)}  shots_A.json\n")
    out = dict(analyst_prepare=run(py, "s4f_analyst.py", "--ws", w2, "prepare", "--job", "A"),
               analyst_run=run(py, "s4f_analyst.py", "--ws", w2, "run", "--job", "A"))
    out["gate"] = run(py, "s4g_referee.py", "--ws", w2, "gate", "--public-commitment", f"A={pub_val(w2, 'A')}")
    g = H.load_json(os.path.join(P2["publish"], "gate_A.json"))
    nxt = H.load_json(os.path.join(P2["operator"], "next_cap_B.json"))
    out["kfg_alarm"] = bool((g.get("kfg") or {}).get("alarm"))
    out["kfg_log_e"] = (g.get("kfg") or {}).get("log_e")
    out["frozen_gate_action_reasons"] = g.get("gate_reasons")
    out["next"] = nxt["action"]
    out["gate_action"] = g.get("gate_action")
    out["stopped_by_kfg_only"] = any("KFG_ALARM" in str(r) for r in (g.get("gate_reasons") or [])) and \
        g.get("gate_action") == "STOP"
    out["ok"] = out["kfg_alarm"] and nxt["action"] == "STOP" and out["stopped_by_kfg_only"] and \
        all(v["ok"] for k, v in out.items() if isinstance(v, dict))
    shutil.rmtree(w2)
    return out


def calib_adversarial(ws):
    """Pre-job verdict on modified copies of the honest offline export shots_PRE.json (in-process; rules P0-P5 of the
    pre-job block): sticky 1s in KF0 (P2), isolated errors in CALZ (P3) and at the 0-positions of CALT (P4), a PUB
    without verified metadata (P0), CALT modal cell moved (P1), usage above cap + 5 s and too little allowance (P5)."""
    import base64
    import copy
    import numpy as np
    import s3c_calib as S3C
    cfg = H.load_config(ws)
    campaign, _, _ = H.load_campaign(cfg)
    blk, _, _ = S3C.block(cfg, campaign)
    ex0 = H.load_json(os.path.join(H.ws_paths(ws)["handoff"], f"shots_{blk['job_name']}.json"))
    rng = np.random.default_rng(11)

    def modified(cid, fn=None, md_false=False):
        ex = copy.deepcopy(ex0)
        for p in ex["pubs"]:
            if p["id"] != cid:
                continue
            if fn is not None:
                x = np.frombuffer(base64.b64decode(p["cells_b64"]), np.uint8).astype(np.int64)
                raw = fn(x.copy()).astype(np.uint8).tobytes()
                p["cells_b64"] = base64.b64encode(raw).decode("ascii")
                p["cells_sha256"] = H.sha256_bytes(raw)
            if md_false:
                p["metadata_id_checked"] = False
        return ex

    def sticky(x):
        m = rng.random(len(x)) < 0.05
        x[m] = 16 * 8 + 15
        return x

    def flip(positions, p):
        def f(x):
            u, v = x >> 4, x & 15
            for i in positions:
                m = rng.random(len(x)) < p
                if i < 4:
                    u = np.where(m, u ^ (1 << i), u)
                else:
                    v = np.where(m, v ^ (1 << (i - 4)), v)
            return (u << 4) | v
        return f

    cases = {"honest": (ex0, 0.0, 600.0, "START", None),
             "KF0_sticky_ones": (modified("KF0", sticky), 0.0, 600.0, "DO_NOT_START", "P2_LEAKAGE"),
             "CALZ_isolated_errors": (modified("CALZ", flip(range(1, 7), 0.02)), 0.0, 600.0, "DO_NOT_START",
                                      "P3_NONQND_Q0"),
             "CALT_isolated_errors_0pos": (modified("CALT", flip((1, 3, 5), 0.04)), 0.0, 600.0, "DO_NOT_START",
                                           "P4_NONQND_Q1"),
             "CALZ_metadata_not_verified": (modified("CALZ", md_false=True), 0.0, 600.0, "DO_NOT_START",
                                            "P0_METADATA_ID_NOT_VERIFIED"),
             "CALT_modal_cell_moved": (modified("CALT", lambda x: np.zeros_like(x)), 0.0, 600.0, "DO_NOT_START",
                                       "P1_MODAL_CELL_MISMATCH"),
             "usage_above_cap_plus_margin": (ex0, 35.5, 600.0, "DO_NOT_START", "P5_CAP_NOT_HONOURED"),
             "usage_not_reported": (ex0, None, 600.0, "DO_NOT_START", "P5_USAGE_NOT_REPORTED"),
             "allowance_after_below_479": (ex0, 10.0, 478.0, "DO_NOT_START", "P5_USAGE_WINDOW")}
    rows = {}
    for name, (ex, us, rem, want, reason) in cases.items():
        rep = S3C.evaluate(ex, blk, us, rem)
        rows[name] = dict(verdict=rep["verdict"], expected=want, reasons=rep["reasons"],
                          ok=rep["verdict"] == want and (reason is None or reason in rep["reasons"]),
                          counts={k: v["count"] for k, v in rep["statistics"].items() if "count" in v})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--config-template", default=None, help="amended run configuration (guide 0.4)")
    a = ap.parse_args(argv)
    py = sys.executable
    ws = os.path.abspath(a.ws)
    tpl = ["--config-template", os.path.abspath(a.config_template)] if a.config_template else []
    if os.path.exists(ws):
        shutil.rmtree(ws)
    T0 = time.time()
    steps = []
    inside_repo = os.path.join(H.PKG_DEFAULT, "guide", "out", "_ws_must_not_be_created")
    r = run(py, "s0_preflight.py", "--ws", inside_repo, expect=1)
    r["dir_not_created"] = not os.path.exists(inside_repo)
    r["ok"] = r["ok"] and r["dir_not_created"]
    steps.append(dict(name="workspace_inside_repo_refused", **r))
    steps.append(dict(name="preflight", **run(py, "s0_preflight.py", "--ws", ws, *tpl)))
    cfg = H.load_config(ws)
    v41 = bool(cfg.get("v41"))
    rf = pub_val(ws, "RUN_FILES")
    steps.append(dict(name="backend_fake", **run(py, "s2_backend.py", "--ws", ws, "--fake")))
    snap = sorted(f for f in os.listdir(os.path.join(ws, "operator")) if f.startswith("calib_"))[-1]
    steps.append(dict(name="layout", **run(py, "s4a_layout.py", "--ws", ws, "--snapshot",
                                           os.path.join(ws, "operator", snap))))
    steps.append(dict(name="probe_P1_offline", **run(py, "s3_probe.py", "--ws", ws, "offline", "--job", "P1")))
    adv = probe_adversarial(ws)
    cadv = {}
    if v41:
        steps.append(dict(name="calib_prejob_offline_without_public_run_files_refused",
                          **run(py, "s3c_calib.py", "--ws", ws, "offline", expect=1)))
        steps.append(dict(name="calib_prejob_offline", **run(py, "s3c_calib.py", "--ws", ws, "offline",
                                                             "--public-run-files", rf)))
        steps.append(dict(name="calib_prejob_second_build_refused",
                          **run(py, "s3c_calib.py", "--ws", ws, "offline", "--public-run-files", rf, expect=1)))
        cadv = calib_adversarial(ws)
    steps.append(dict(name="prepare_isa_fake", **run(py, "s4b_prepare.py", "--ws", ws, "--fake")))
    steps.append(dict(name="prepare_twice_refused", **run(py, "s4b_prepare.py", "--ws", ws, "--fake", expect=1)))
    if v41:
        steps.append(dict(name="pub_order_draw_B", **run(py, "s4p_order.py", "--ws", ws, "draw", "--job", "B")))
        steps.append(dict(name="pub_order_draw_again_refused",
                          **run(py, "s4p_order.py", "--ws", ws, "draw", "--job", "B", expect=1)))
    steps.append(dict(name="submit_A_without_audit_refused",
                      **run(py, "s4d_submit.py", "--ws", ws, "--job", "A", "--offline", "--accept-outside-sim-region",
                            "--public-run-files", rf, expect=1)))
    steps.append(dict(name="audit_A", **run(py, "s4c_audit.py", "--ws", ws, "--job", "A")))
    tam = tamper_tests(py, ws)
    steps.append(dict(name="submit_A_dry_run", **run(py, "s4d_submit.py", "--ws", ws, "--job", "A")))
    steps.append(dict(name="submit_B_before_gate_refused",
                      **run(py, "s4d_submit.py", "--ws", ws, "--job", "B", "--offline", "--accept-outside-sim-region",
                            "--public-run-files", rf, expect=1)))
    steps.append(dict(name="submit_A_outside_sim_region_refused",
                      **run(py, "s4d_submit.py", "--ws", ws, "--job", "A", "--offline", "--public-run-files", rf,
                            expect=1)))
    steps.append(dict(name="submit_A_without_public_run_files_refused",
                      **run(py, "s4d_submit.py", "--ws", ws, "--job", "A", "--offline", "--accept-outside-sim-region",
                            expect=1)))
    steps.append(dict(name="submit_A_wrong_public_run_files_refused",
                      **run(py, "s4d_submit.py", "--ws", ws, "--job", "A", "--offline", "--accept-outside-sim-region",
                            "--public-run-files", "0" * 64, expect=1)))
    steps.append(dict(name="submit_A_offline", **run(py, "s4d_submit.py", "--ws", ws, "--job", "A", "--offline",
                                                     "--accept-outside-sim-region", "--public-run-files", rf)))
    steps.append(dict(name="submit_A_again_refused",
                      **run(py, "s4d_submit.py", "--ws", ws, "--job", "A", "--offline", "--accept-outside-sim-region",
                            "--public-run-files", rf, expect=1)))
    steps.append(dict(name="fetch_export_A", **run(py, "s4e_fetch.py", "--ws", ws, "--job", "A")))
    steps.append(dict(name="analyst_prepare_A", **run(py, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")))
    steps.append(dict(name="analyst_run_A", **run(py, "s4f_analyst.py", "--ws", ws, "run", "--job", "A")))
    steps.append(dict(name="gate_without_public_commitment_refused",
                      **run(py, "s4g_referee.py", "--ws", ws, "gate", "--i-published-the-commitments", expect=1)))
    steps.append(dict(name="gate_wrong_public_commitment_refused",
                      **run(py, "s4g_referee.py", "--ws", ws, "gate", "--public-commitment", "A=" + "2" * 64,
                            expect=1)))
    steps.append(dict(name="gate", **run(py, "s4g_referee.py", "--ws", ws, "gate", "--public-commitment",
                                         f"A={pub_val(ws, 'A')}")))
    kfg = kfg_gate_test(py, ws) if v41 else {}
    steps.append(dict(name="audit_B", **run(py, "s4c_audit.py", "--ws", ws, "--job", "B")))
    if v41:
        steps.append(dict(name="submit_B_before_order_release_refused",
                          **run(py, "s4d_submit.py", "--ws", ws, "--job", "B", "--offline", "--accept-outside-sim-region",
                                "--public-run-files", rf, "--public-order-commitment", pub_val(ws, "ORDER_B"),
                                expect=1)))
        steps.append(dict(name="pub_order_release_B", **run(py, "s4p_order.py", "--ws", ws, "release", "--job", "B")))
    ob = ["--public-order-commitment", pub_val(ws, "ORDER_B")] if v41 else []
    if v41:
        steps.append(dict(name="submit_B_without_public_order_commitment_refused",
                          **run(py, "s4d_submit.py", "--ws", ws, "--job", "B", "--offline", "--accept-outside-sim-region",
                                "--public-run-files", rf, expect=1)))
    steps.append(dict(name="submit_B_offline", **run(py, "s4d_submit.py", "--ws", ws, "--job", "B", "--offline",
                                                     "--accept-outside-sim-region", "--public-run-files", rf, *ob)))
    steps.append(dict(name="fetch_export_B", **run(py, "s4e_fetch.py", "--ws", ws, "--job", "B")))
    steps.append(dict(name="analyst_prepare_B", **run(py, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "B")))
    steps.append(dict(name="analyst_run_B", **run(py, "s4f_analyst.py", "--ws", ws, "run", "--job", "B")))
    steps.append(dict(name="final", **run(py, "s4g_referee.py", "--ws", ws, "final", "--public-commitment",
                                          f"A={pub_val(ws, 'A')}", "--public-commitment", f"B={pub_val(ws, 'B')}")))
    if v41:
        steps.append(dict(name="pub_order_open_B", **run(py, "s4p_order.py", "--ws", ws, "open", "--job", "B")))
    dtam = decode_tamper_tests(py, ws)
    tam.update(dtam)
    steps.append(dict(name="package", **run(py, "s6_package.py", "--ws", ws)))
    steps.append(dict(name="package_twice_refused", **run(py, "s6_package.py", "--ws", ws, expect=1)))
    P = H.ws_paths(ws)
    outcome = H.load_json(os.path.join(P["publish"], "outcome.json"))
    gate = H.load_json(os.path.join(P["operator"], "next_cap_B.json"))
    receipts = {j: H.load_json(os.path.join(P["operator"], f"audit_receipt_{j}.json")) for j in ("A", "B")}
    isa = H.load_json(os.path.join(P["isa"], "isa_manifest.json"))
    probe = H.load_json(os.path.join(P["probe"], "P1_report_offline.json"))["report"]
    jobB = H.load_json(os.path.join(P["operator"], "job_B.json"))
    calib = H.load_json(os.path.join(P["operator"], "calib", "calib_report.json")) if v41 else None
    summary = dict(
        title="guide reference scripts (w13 package): offline rehearsal (fake heavy-hex backend + qiskit-aer, noiseless)",
        time_utc=H.now_utc(), seconds=round(time.time() - T0, 1), python=sys.version.split()[0],
        protocol=cfg.get("protocol"), v41=v41,
        script_sha256={f: H.sha256_file(os.path.join(HERE, f)) for f in sorted(os.listdir(HERE)) if f.endswith(".py")},
        run_files_digest=H.load_json(os.path.join(P["operator"], "preflight.json"))["run_files"]["digest"],
        steps=steps, all_steps_ok=all(s["ok"] for s in steps),
        probe_P1_offline=dict(verdict=probe["verdict"], checks={k: v.get("ok") for k, v in probe["checks"].items()
                                                                  if isinstance(v, dict) and "ok" in v}),
        probe_adversarial=adv, probe_adversarial_ok=all(v["ok"] for v in adv.values()),
        calib_prejob=None if not v41 else dict(verdict=calib["verdict"], reasons=calib["reasons"],
                                               statistics=calib["statistics"], report_only=calib["report_only"]),
        calib_adversarial=cadv, calib_adversarial_ok=all(v["ok"] for v in cadv.values()),
        kfg_gate_test=kfg, kfg_gate_test_ok=(not v41) or kfg.get("ok", False),
        pub_order=None if not v41 else dict(submitted_in_random_order=jobB.get("ids_submission_order") !=
                                            jobB.get("ids_registered_order"),
                                            reordered_for_export=bool(jobB.get("reordered_to_registered_order")),
                                            opening_published=os.path.exists(os.path.join(P["publish"],
                                                                                          "PUB_ORDER_B.opening.json"))),
        tamper=tam, tamper_ok=all(v["ok"] for v in tam.values()),
        isa=dict(n=isa["n"], n_bad=isa["n_bad"], optimization_level=isa["optimization_level"],
                 cz_unchanged=sum(r["cz_unchanged"] for r in isa["circuits"].values()),
                 qpy_roundtrip=sum(r["qpy_roundtrip_same_qasm"] for r in isa["circuits"].values()),
                 ops_native=sum(r["ops_native"] for r in isa["circuits"].values()),
                 cz_on_placed_edges=sum(r["cz_on_placed_edges"] for r in isa["circuits"].values()),
                 measure_on_control_only=sum(r["measure_on_control_only"] for r in isa["circuits"].values())),
        audit={j: dict(verdict=r["verdict"], n_keyed=r["n_keyed"], n_cal=r["n_cal"],
                       max_tvd=r["max_tvd_by_kind_and_role"], hardened=dict(verdict=r["hardened"]["verdict"],
                                                                            n=r["hardened"]["n"],
                                                                            n_alarm=r["hardened"]["n_alarm"],
                                                                            by_role=r["hardened"]["by_role"]))
               for j, r in receipts.items()},
        gate=dict(action=gate["action"], cap_B=gate.get("cap_s"), usage_assumed=gate.get("usage_assumed_s"),
                  reason=gate.get("reason")),
        outcome=dict(outcome=outcome["outcome"], n_certified_correct=outcome["n_certified_correct"],
                     n_targets=outcome["n_targets"], n_false_reported=outcome["n_false_reported"],
                     v41=outcome.get("v41")),
        not_shown=["IBM row order", "circuit_metadata echo by IBM Runtime", "usage reporting and granularity",
                   "sub-job count", "max_execution_time minimum/rounding/enforcement", "real-device noise",
                   "qiskit-ibm-runtime option names (lazy import never executed offline)",
                   "hardware values of the calibration pre-job statistics (noiseless Aer gives the ideal pattern)"])
    summary["ok"] = summary["all_steps_ok"] and summary["probe_adversarial_ok"] and summary["tamper_ok"] and \
        summary["calib_adversarial_ok"] and summary["kfg_gate_test_ok"] and outcome["outcome"] == "success" and \
        all(r["hardened"]["verdict"] == "SUBMIT_ALLOWED" for r in receipts.values()) and \
        ((not v41) or (calib["verdict"] == "START" and summary["pub_order"]["opening_published"]))
    if a.out:
        H.dump_json(summary, a.out)
    H.say(json.dumps(dict(ok=summary["ok"], all_steps_ok=summary["all_steps_ok"], v41=v41,
                          probe_adversarial_ok=summary["probe_adversarial_ok"], tamper_ok=summary["tamper_ok"],
                          calib_adversarial_ok=summary["calib_adversarial_ok"],
                          kfg_gate_test_ok=summary["kfg_gate_test_ok"],
                          outcome=summary["outcome"]["outcome"], seconds=summary["seconds"]), indent=1))
    for s_ in steps:
        if not s_["ok"]:
            H.say(f"STEP FAILED: {s_['name']}: exit {s_['exit']} (expected {s_['expected_exit']}) {s_['last_line']} "
                  f"{s_['stderr_tail']}")
    for k, v in list(tam.items()) + [("kfg", kfg)] + list(cadv.items()):
        if isinstance(v, dict) and v and not v.get("ok", True):
            H.say(f"CHECK FAILED: {k}: {json.dumps(v, default=str)[:600]}")
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
