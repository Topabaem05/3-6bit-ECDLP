"""selftest_offline.py -- OFFLINE rehearsal of every guide command (no IBM, no credentials, no qiskit-ibm-runtime).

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


def tamper_tests(py, ws):
    """Copy the workspace; (1) edit one ISA file -> audit refuses; (2) remove one CZ from a key-bearing ISA circuit and
    update the manifest consistently -> audit alarm (exit 1) and submission refused."""
    import qiskit.qasm3 as Q3
    from qiskit import qpy
    out = {}
    cfg = H.load_config(ws)
    campaign, _, _ = H.load_campaign(cfg)
    jA = H.job_by_name(campaign, H.first_job(campaign))
    kid = [str(p["id"]) for p in jA["pubs"] if p["role"] == "kat"][0]
    for case in ("edit_file", "drop_cz"):
        w2 = ws + "_" + case
        if os.path.exists(w2):
            shutil.rmtree(w2)
        shutil.copytree(ws, w2, ignore=shutil.ignore_patterns("analyst_*", "return"))
        P2 = H.ws_paths(w2)
        for f in ("job_A.json", "audit_receipt_A.json", "audit_receipt_B.json", "job_B.json", "next_cap_B.json"):
            p = os.path.join(P2["operator"], f)
            if os.path.exists(p):
                os.remove(p)
        qa = os.path.join(P2["isa"], f"{kid}.qasm")
        if case == "edit_file":
            with open(qa, "a") as fh:
                fh.write("// edited\n")
            out[case] = run(py, "s4c_audit.py", "--ws", w2, "--job", "A", expect=1)
        else:
            with open(os.path.join(P2["isa"], f"{kid}.qpy"), "rb") as fh:
                c = qpy.load(fh)[0]
            m = c.copy_empty_like()
            done = False
            for ci in c.data:
                if not done and ci.operation.name == "cz":
                    done = True
                    continue
                m.append(ci.operation, ci.qubits, ci.clbits)
            txt = Q3.dumps(m)
            with open(qa, "w") as fh:
                fh.write(txt)
            with open(os.path.join(P2["isa"], f"{kid}.qpy"), "wb") as fh:
                qpy.dump(m, fh)
            man_p = os.path.join(P2["isa"], "isa_manifest.json")
            man = H.load_json(man_p)
            man["circuits"][kid]["isa_qasm_sha256"] = H.sha256_text(txt)
            man["circuits"][kid]["qpy_sha256"] = H.sha256_file(os.path.join(P2["isa"], f"{kid}.qpy"))
            H.dump_json(man, man_p)
            out[case] = run(py, "s4c_audit.py", "--ws", w2, "--job", "A", expect=1)
            out[case + "_then_submit"] = run(py, "s4d_submit.py", "--ws", w2, "--job", "A", "--offline", expect=1)
        shutil.rmtree(w2)
    return out


def decode_tamper_tests(py, ws):
    """After the final verdict: copies of the workspace with (1) a decode whose input campaign hash was edited and
    (2) a decode whose certification field was edited (commitment no longer recomputes) -> the referee refuses."""
    out = {}
    for case in ("decode_inputs_edited", "decode_table_edited"):
        w2 = ws + "_" + case
        if os.path.exists(w2):
            shutil.rmtree(w2)
        shutil.copytree(ws, w2, ignore=shutil.ignore_patterns("return"))
        P2 = H.ws_paths(w2)
        p = os.path.join(P2["handoff"], "decode_A.json")
        d = H.load_json(p)
        if case == "decode_inputs_edited":
            d["inputs"]["campaign_sha256"] = "0" * 64
        else:
            t = next(v for v in d["tables"].values() if v.get("role") == "kat")
            t["certified"] = not t["certified"]
        with open(p, "w") as fh:
            json.dump(d, fh, indent=1, sort_keys=True)
        out[case] = run(py, "s4g_referee.py", "--ws", w2, "final", "--i-published-the-commitments", expect=1)
        shutil.rmtree(w2)
    return out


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
    inside_repo = os.path.join(H.R6_DEFAULT, "w12_hw_package", "guide", "out", "_ws_must_not_be_created")
    r = run(py, "s0_preflight.py", "--ws", inside_repo, expect=1)
    r["dir_not_created"] = not os.path.exists(inside_repo)
    r["ok"] = r["ok"] and r["dir_not_created"]
    steps.append(dict(name="workspace_inside_repo_refused", **r))
    steps.append(dict(name="preflight", **run(py, "s0_preflight.py", "--ws", ws, *tpl)))
    steps.append(dict(name="backend_fake", **run(py, "s2_backend.py", "--ws", ws, "--fake")))
    snap = sorted(f for f in os.listdir(os.path.join(ws, "operator")) if f.startswith("calib_"))[-1]
    steps.append(dict(name="layout", **run(py, "s4a_layout.py", "--ws", ws, "--snapshot",
                                           os.path.join(ws, "operator", snap))))
    steps.append(dict(name="probe_P1_offline", **run(py, "s3_probe.py", "--ws", ws, "offline", "--job", "P1")))
    adv = probe_adversarial(ws)
    steps.append(dict(name="prepare_isa_fake", **run(py, "s4b_prepare.py", "--ws", ws, "--fake")))
    steps.append(dict(name="prepare_twice_refused", **run(py, "s4b_prepare.py", "--ws", ws, "--fake", expect=1)))
    steps.append(dict(name="submit_A_without_audit_refused",
                      **run(py, "s4d_submit.py", "--ws", ws, "--job", "A", "--offline", expect=1)))
    steps.append(dict(name="audit_A", **run(py, "s4c_audit.py", "--ws", ws, "--job", "A")))
    tam = tamper_tests(py, ws)
    steps.append(dict(name="submit_A_dry_run", **run(py, "s4d_submit.py", "--ws", ws, "--job", "A")))
    steps.append(dict(name="submit_B_before_gate_refused",
                      **run(py, "s4d_submit.py", "--ws", ws, "--job", "B", "--offline", expect=1)))
    steps.append(dict(name="submit_A_outside_sim_region_refused",
                      **run(py, "s4d_submit.py", "--ws", ws, "--job", "A", "--offline", expect=1)))
    steps.append(dict(name="submit_A_offline", **run(py, "s4d_submit.py", "--ws", ws, "--job", "A", "--offline",
                                                     "--accept-outside-sim-region")))
    steps.append(dict(name="submit_A_again_refused",
                      **run(py, "s4d_submit.py", "--ws", ws, "--job", "A", "--offline", expect=1)))
    steps.append(dict(name="fetch_export_A", **run(py, "s4e_fetch.py", "--ws", ws, "--job", "A")))
    steps.append(dict(name="analyst_prepare_A", **run(py, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")))
    steps.append(dict(name="analyst_run_A", **run(py, "s4f_analyst.py", "--ws", ws, "run", "--job", "A")))
    steps.append(dict(name="gate_without_publication_flag_refused",
                      **run(py, "s4g_referee.py", "--ws", ws, "gate", expect=1)))
    steps.append(dict(name="gate", **run(py, "s4g_referee.py", "--ws", ws, "gate", "--i-published-the-commitments")))
    steps.append(dict(name="audit_B", **run(py, "s4c_audit.py", "--ws", ws, "--job", "B")))
    steps.append(dict(name="submit_B_offline", **run(py, "s4d_submit.py", "--ws", ws, "--job", "B", "--offline",
                                                     "--accept-outside-sim-region")))
    steps.append(dict(name="fetch_export_B", **run(py, "s4e_fetch.py", "--ws", ws, "--job", "B")))
    steps.append(dict(name="analyst_prepare_B", **run(py, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "B")))
    steps.append(dict(name="analyst_run_B", **run(py, "s4f_analyst.py", "--ws", ws, "run", "--job", "B")))
    steps.append(dict(name="final", **run(py, "s4g_referee.py", "--ws", ws, "final", "--i-published-the-commitments")))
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
    summary = dict(
        title="guide reference scripts: offline rehearsal (fake heavy-hex backend + qiskit-aer, noiseless)",
        time_utc=H.now_utc(), seconds=round(time.time() - T0, 1), python=sys.version.split()[0],
        script_sha256={f: H.sha256_file(os.path.join(HERE, f)) for f in sorted(os.listdir(HERE)) if f.endswith(".py")},
        steps=steps, all_steps_ok=all(s["ok"] for s in steps),
        probe_P1_offline=dict(verdict=probe["verdict"], checks={k: v.get("ok") for k, v in probe["checks"].items()
                                                                  if isinstance(v, dict) and "ok" in v}),
        probe_adversarial=adv, probe_adversarial_ok=all(v["ok"] for v in adv.values()),
        tamper=tam, tamper_ok=all(v["ok"] for v in tam.values()),
        isa=dict(n=isa["n"], n_bad=isa["n_bad"], optimization_level=isa["optimization_level"],
                 cz_unchanged=sum(r["cz_unchanged"] for r in isa["circuits"].values()),
                 qpy_roundtrip=sum(r["qpy_roundtrip_same_qasm"] for r in isa["circuits"].values()),
                 ops_native=sum(r["ops_native"] for r in isa["circuits"].values()),
                 cz_on_placed_edges=sum(r["cz_on_placed_edges"] for r in isa["circuits"].values()),
                 measure_on_control_only=sum(r["measure_on_control_only"] for r in isa["circuits"].values())),
        audit={j: dict(verdict=r["verdict"], n_keyed=r["n_keyed"], n_cal=r["n_cal"],
                       max_tvd=r["max_tvd_by_kind_and_role"]) for j, r in receipts.items()},
        gate=dict(action=gate["action"], cap_B=gate.get("cap_s"), usage_assumed=gate.get("usage_assumed_s"),
                  reason=gate.get("reason")),
        outcome=dict(outcome=outcome["outcome"], n_certified_correct=outcome["n_certified_correct"],
                     n_targets=outcome["n_targets"], n_false_reported=outcome["n_false_reported"]),
        not_shown=["IBM row order", "circuit_metadata echo by IBM Runtime", "usage reporting and granularity",
                   "sub-job count", "max_execution_time minimum/rounding/enforcement", "real-device noise",
                   "qiskit-ibm-runtime option names (lazy import never executed offline)"])
    summary["ok"] = summary["all_steps_ok"] and summary["probe_adversarial_ok"] and summary["tamper_ok"] and \
        outcome["outcome"] == "success"
    if a.out:
        H.dump_json(summary, a.out)
    H.say(json.dumps(dict(ok=summary["ok"], all_steps_ok=summary["all_steps_ok"],
                          probe_adversarial_ok=summary["probe_adversarial_ok"], tamper_ok=summary["tamper_ok"],
                          outcome=summary["outcome"], seconds=summary["seconds"]), indent=1))
    for s in steps:
        if not s["ok"]:
            H.say(f"STEP FAILED: {s['name']}: exit {s['exit']} (expected {s['expected_exit']}) {s['last_line']} "
                  f"{s['stderr_tail']}")
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
