"""selftest_stub_runtime.py -- exercises the IBM-facing code paths of the reference scripts against a FAKE
qiskit_ibm_runtime package (written into a scratch directory; never installed, never on the real import path).

Why: qiskit-ibm-runtime is not installed in the research venv (and must not be installed here).  The offline rehearsal
(selftest_offline.py) uses --offline / --fake switches and therefore never runs the code that talks to IBM.  This test
runs exactly those branches (s2 --list / --backend, s3 build/submit/fetch, s4b --backend, s4d --submit, s4e real
fetch, s6 secret scan) with a stub that mimics the shape of the API: QiskitRuntimeService(name=...).backends(),
.backend(name), .usage(), .job(id); SamplerV2(mode=backend).options.{max_execution_time, dynamical_decoupling.enable,
twirling.enable_gates, twirling.enable_measure, execution.init_qubits, execution.rep_delay, environment.job_tags};
job.job_id(), status(), result(timeout=), metrics(), usage_estimation, usage(), error_message(); RuntimeEncoder.
The stub runs circuits with qiskit-aer and stores results on disk so submit and fetch can be separate processes.
It CANNOT show that the real API has these names or behaves this way (guide: [미확인-IBM]).

Usage: $PY -I selftest_stub_runtime.py --ws <scratch dir outside the repo> --stub <scratch dir> [--out json]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hwlib as H  # noqa: E402

STUB = r'''
"""FAKE qiskit_ibm_runtime for the guide's stub test.  NOT the real package."""
import itertools, json, os, pickle, types
STUB_DIR = os.path.dirname(os.path.abspath(__file__))
JOBS = os.path.join(STUB_DIR, "_jobs")
os.makedirs(JOBS, exist_ok=True)
USAGE = {"P1": 4, "P1b": 3, "P2": 3, "A": 21, "B": 47}
MIN_CAP = 5

_BACKEND = None
def _backend():
    global _BACKEND
    if _BACKEND is None:
        from qiskit.providers.fake_provider import GenericBackendV2
        from qiskit.transpiler import CouplingMap
        cm = CouplingMap.from_heavy_hex(5)
        _BACKEND = GenericBackendV2(cm.size(), basis_gates=["cz", "rz", "sx", "x", "id"], coupling_map=cm,
                                    control_flow=True, seed=5)
    return _BACKEND

class RuntimeEncoder(json.JSONEncoder):
    def default(self, o):
        return str(o)

class _Status:
    operational = True
    pending_jobs = 3
    status_msg = "active"

class _Job:
    def __init__(self, jid):
        self._id = jid
        with open(os.path.join(JOBS, jid + ".json")) as fh:
            self._meta = json.load(fh)
    def job_id(self):
        return self._id
    def status(self):
        return "DONE"
    def result(self, timeout=None):
        with open(os.path.join(JOBS, self._id + ".pkl"), "rb") as fh:
            return pickle.load(fh)
    def metrics(self):
        u = USAGE.get(self._meta["tag"], 1)
        return {"usage": {"quantum_seconds": u, "seconds": u}, "timestamps": {"created": "stub"}}
    @property
    def usage_estimation(self):
        return {"quantum_seconds": 1.5}
    def usage(self):
        return float(USAGE.get(self._meta["tag"], 1))
    def error_message(self):
        return None

class SamplerV2:
    def __init__(self, mode=None):
        self._backend = mode
        ns = types.SimpleNamespace
        self.options = ns(max_execution_time=None, dynamical_decoupling=ns(enable=None),
                          twirling=ns(enable_gates=None, enable_measure=None),
                          execution=ns(init_qubits=None, rep_delay=None), environment=ns(job_tags=[]))
    def run(self, pubs):
        if self.options.max_execution_time is not None and self.options.max_execution_time < MIN_CAP:
            raise ValueError(f"max_execution_time must be at least {MIN_CAP} s (STUB server rule)")
        assert self.options.dynamical_decoupling.enable is False and self.options.twirling.enable_gates is False
        from qiskit_aer.primitives import SamplerV2 as Aer
        res = Aer(options=dict(run_options=dict(seed_simulator=11))).run(pubs).result()
        tag = [t for t in self.options.environment.job_tags if t not in ("r6-probe", "r6-campaign-v4")]
        tag = tag[0] if tag else "?"
        jid = "stub-" + tag + "-" + str(len(os.listdir(JOBS)))
        with open(os.path.join(JOBS, jid + ".pkl"), "wb") as fh:
            pickle.dump(res, fh)
        with open(os.path.join(JOBS, jid + ".json"), "w") as fh:
            json.dump(dict(tag=tag, cap=self.options.max_execution_time,
                           init_qubits=self.options.execution.init_qubits), fh)
        return _Job(jid)

class QiskitRuntimeService:
    def __init__(self, name=None, **kw):
        if kw.get("token"):
            raise RuntimeError("the guide must never pass a token")
    def backends(self, **kw):
        return [_backend()]
    def backend(self, name):
        b = _backend()
        b.status = lambda: _Status()
        return b
    def usage(self):
        return {"usage_remaining_seconds": 600.0, "usage_limit_seconds": 600, "usage_consumed_seconds": 0,
                "instance": "crn:v1:bluemix:public:quantum-computing:us-east:a/FAKE::", "period": "28d"}
    def job(self, jid):
        return _Job(jid)
'''

RUNNER = r'''
import runpy, sys
stub, script = sys.argv[1], sys.argv[2]
sys.path.insert(0, stub)
sys.argv = [script] + sys.argv[3:]
runpy.run_path(script, run_name="__main__")
'''


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("--stub", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--config-template", default=None, help="e.g. ../v41_rehearsal_config.json (v4.1 features)")
    a = ap.parse_args(argv)
    ws, stub = os.path.abspath(a.ws), os.path.abspath(a.stub)
    tpl = ["--config-template", os.path.abspath(a.config_template)] if a.config_template else []
    for d in (ws, stub):
        if os.path.exists(d):
            shutil.rmtree(d)
    os.makedirs(os.path.join(stub, "qiskit_ibm_runtime"))
    with open(os.path.join(stub, "qiskit_ibm_runtime", "__init__.py"), "w") as fh:
        fh.write(STUB)
    runner = os.path.join(stub, "_run.py")
    with open(runner, "w") as fh:
        fh.write(RUNNER)
    py = sys.executable
    T0 = time.time()
    steps = []

    def run(name, script, *args, expect=0):
        t0 = time.time()
        r = subprocess.run([py, "-I", runner, stub, os.path.join(HERE, script), *args], capture_output=True, text=True,
                           env={"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1", "HOME": os.environ.get("HOME", "/tmp")})
        row = dict(name=name, script=script, exit=r.returncode, expected_exit=expect, ok=r.returncode == expect,
                   seconds=round(time.time() - t0, 1),
                   last_line=(r.stdout.strip().splitlines() or [""])[-1][:300],
                   stderr_tail=r.stderr.strip()[-500:] if r.returncode != expect else "")
        steps.append(row)
        return row

    B = "generic"   # any name: the stub returns the same fake backend
    run("preflight", "s0_preflight.py", "--ws", ws, *tpl)
    v41 = bool(H.load_config(ws).get("v41"))

    def pv(name):                  # value the operator / referee reads back from the PUBLIC record (local copy here)
        P_ = H.ws_paths(ws)
        if name == "RUN_FILES":
            return H.sha256_file(os.path.join(P_["publish"], "RUN_FILES.sha256"))
        if name.startswith("ORDER_"):
            return open(os.path.join(P_["publish"], f"PUB_ORDER_{name[6:]}.commitment")).read().split()[0]
        return open(os.path.join(P_["publish"], f"commitment_{name}.txt")).read().split()[3]
    rf = pv("RUN_FILES")
    run("backend_list", "s2_backend.py", "--ws", ws, "--list")
    run("backend_check", "s2_backend.py", "--ws", ws, "--backend", B)
    P = H.ws_paths(ws)
    snap = sorted(f for f in os.listdir(P["operator"]) if f.startswith("calib_"))[-1]
    bk = sorted(f for f in os.listdir(P["operator"]) if f.startswith("backend_") and not f.startswith("backends_"))[-1]
    bcheck = H.load_json(os.path.join(P["operator"], bk))["checks"]
    run("layout", "s4a_layout.py", "--ws", ws, "--snapshot", os.path.join(P["operator"], snap))
    run("probe_build_P1", "s3_probe.py", "--ws", ws, "build", "--job", "P1", "--backend", B)
    run("probe_submit_P1_without_confirm_refused", "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", B,
        expect=1)
    run("probe_submit_P1", "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", B, "--confirm", "P1")
    run("probe_fetch_P1", "s3_probe.py", "--ws", ws, "fetch", "--job", "P1")
    run("probe_build_P2", "s3_probe.py", "--ws", ws, "build", "--job", "P2", "--backend", B)
    run("probe_submit_P2_cap_below_stub_minimum", "s3_probe.py", "--ws", ws, "submit", "--job", "P2", "--backend", B,
        "--confirm", "P2", expect=1)
    if v41:
        run("calib_build", "s3c_calib.py", "--ws", ws, "build", "--backend", B)
        run("calib_submit_without_confirm_refused", "s3c_calib.py", "--ws", ws, "submit", "--backend", B,
            "--public-run-files", rf, expect=1)
        run("calib_submit", "s3c_calib.py", "--ws", ws, "submit", "--backend", B, "--confirm", "PRE",
            "--public-run-files", rf)
        run("calib_fetch", "s3c_calib.py", "--ws", ws, "fetch")
    run("prepare", "s4b_prepare.py", "--ws", ws, "--backend", B)
    if v41:
        run("pub_order_draw_B", "s4p_order.py", "--ws", ws, "draw", "--job", "B")
    run("audit_A", "s4c_audit.py", "--ws", ws, "--job", "A")
    run("audit_B_early", "s4c_audit.py", "--ws", ws, "--job", "B")
    run("submit_A_dry", "s4d_submit.py", "--ws", ws, "--job", "A")
    run("submit_A_without_confirm_refused", "s4d_submit.py", "--ws", ws, "--job", "A", "--submit",
        "--accept-outside-sim-region", expect=1)
    run("submit_A", "s4d_submit.py", "--ws", ws, "--job", "A", "--submit", "--confirm", "A",
        "--accept-outside-sim-region", "--public-run-files", rf)
    run("fetch_A", "s4e_fetch.py", "--ws", ws, "--job", "A")
    run("analyst_prepare_A", "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")
    run("analyst_run_A", "s4f_analyst.py", "--ws", ws, "run", "--job", "A")
    run("gate", "s4g_referee.py", "--ws", ws, "gate", "--public-commitment", f"A={pv('A')}")
    gate = H.load_json(os.path.join(P["operator"], "next_cap_B.json"))
    # registered B-block rule on a copy: usage of A above cap_A + margin -> STOP, and B cannot be submitted
    w2 = ws + "_overrun"
    if os.path.exists(w2):
        shutil.rmtree(w2)
    shutil.copytree(ws, w2, ignore=shutil.ignore_patterns("analyst_*"))
    jr = H.load_json(os.path.join(w2, "operator", "job_A.json"))
    jr["usage_s"] = 140
    H.dump_json(jr, os.path.join(w2, "operator", "job_A.json"))
    run("gate_overrun", "s4g_referee.py", "--ws", w2, "gate", "--public-commitment", f"A={pv('A')}")
    over = H.load_json(os.path.join(w2, "operator", "next_cap_B.json"))
    ob = ["--public-order-commitment", pv("ORDER_B")] if v41 else []
    run("submit_B_after_overrun_refused", "s4d_submit.py", "--ws", w2, "--job", "B", "--submit", "--confirm", "B",
        "--accept-outside-sim-region", "--public-run-files", rf, *ob, expect=1)
    shutil.rmtree(w2)
    if v41:
        run("pub_order_release_B", "s4p_order.py", "--ws", ws, "release", "--job", "B")
    run("submit_B", "s4d_submit.py", "--ws", ws, "--job", "B", "--submit", "--confirm", "B",
        "--accept-outside-sim-region", "--public-run-files", rf, *ob)
    run("fetch_B", "s4e_fetch.py", "--ws", ws, "--job", "B")
    run("analyst_prepare_B", "s4f_analyst.py", "--ws", ws, "prepare", "--job", "B")
    run("analyst_run_B", "s4f_analyst.py", "--ws", ws, "run", "--job", "B")
    run("final", "s4g_referee.py", "--ws", ws, "final", "--public-commitment", f"A={pv('A')}",
        "--public-commitment", f"B={pv('B')}")
    if v41:
        run("pub_order_open_B", "s4p_order.py", "--ws", ws, "open", "--job", "B")
    run("package", "s6_package.py", "--ws", ws)
    probe = H.load_json(os.path.join(P["probe"], "P1_report.json"))["report"]
    p2 = H.load_json(os.path.join(P["probe"], "P2_record.json"))
    outcome = H.load_json(os.path.join(P["publish"], "outcome.json"))
    jobA = H.load_json(os.path.join(P["operator"], "job_A.json"))
    crn_found = []
    for dp, _dn, fs in os.walk(ws):
        for f in fs:
            p = os.path.join(dp, f)
            try:
                if "crn:v1:" in open(p, errors="ignore").read():
                    crn_found.append(os.path.relpath(p, ws))
            except Exception:
                pass
    summary = dict(
        title="guide reference scripts: IBM-facing code paths against a FAKE qiskit_ibm_runtime (stub)",
        time_utc=H.now_utc(), seconds=round(time.time() - T0, 1), steps=steps,
        all_steps_ok=all(s["ok"] for s in steps),
        backend_check=dict(registered_caps_settable=bcheck.get("registered_caps_settable"),
                           client_side=bcheck.get("max_execution_time_client_side")),
        probe_P1=dict(verdict=probe["verdict"], usage=probe["checks"]["F9_usage"]["reported_quantum_seconds"],
                      usage_ok=probe["checks"]["F9_usage"]["ok"], cap_accepted=probe["checks"]["F11_cap_accepted"]["ok"]),
        probe_P2=dict(submitted=p2.get("submitted"), submit_error=p2.get("submit_error")),
        job_A=dict(usage_s=jobA.get("usage_s"), cap_s=jobA.get("cap_s"), status=jobA.get("status_final"),
                   options=jobA.get("options", {}).get("max_execution_time")),
        gate=dict(action=gate["action"], cap_B=gate.get("cap_s"), reason=gate.get("reason")),
        gate_overrun=dict(action=over["action"], reason=over.get("reason")),
        outcome=dict(outcome=outcome["outcome"], n_certified_correct=outcome["n_certified_correct"],
                     n_false_reported=outcome["n_false_reported"]),
        instance_crn_written_anywhere=crn_found, v41=v41,
        calib_prejob=(H.load_json(os.path.join(P["operator"], "calib", "calib_report.json"))["verdict"] if v41 else None),
        cannot_show="that the real qiskit-ibm-runtime has these names/semantics, IBM row order, metadata echo, usage, "
                    "sub-jobs, max_execution_time minimum and enforcement")
    summary["ok"] = summary["all_steps_ok"] and probe["verdict"] == "PASS" and gate["action"] == "SUBMIT" and \
        gate.get("cap_s") == 336 and over["action"] == "STOP" and outcome["outcome"] == "success" and not crn_found \
        and p2.get("submitted") is False
    if a.out:
        H.dump_json(summary, a.out)
    H.say(json.dumps(dict(ok=summary["ok"], all_steps_ok=summary["all_steps_ok"], gate=summary["gate"],
                          gate_overrun=summary["gate_overrun"]["action"], outcome=summary["outcome"],
                          crn=crn_found, seconds=summary["seconds"]), indent=1))
    for s in steps:
        if not s["ok"]:
            H.say(f"STEP FAILED: {s['name']}: exit {s['exit']} (expected {s['expected_exit']}) {s['last_line']} "
                  f"{s['stderr_tail']}")
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
