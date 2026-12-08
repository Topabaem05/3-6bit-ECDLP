"""rehearsal_v44.py -- MANDATORY dry run of the whole guide before any QPU job: every reference script, in guide order,
against the STUB IBM runtime (stub_runtime_src.py; qiskit-aer underneath) on a REHEARSAL registration or a re-blinded
rehearsal instance, plus every failure branch of guide section 4.11.  Nothing is submitted to IBM; no credential.

Usage:
  $PY -I -B rehearsal_v44.py --base <scratch dir OUTSIDE every git tree> --registration <file> --registration-sha256 HEX
         (--instance <reblind_v4x instance of that registration> | --seed-file <sealed rehearsal seed>)
         [--phase happy|branches|package|all] [--only B12,B19] --out <json>
  $PY -I -B rehearsal_v44.py --base <scratch dir> --registration <file> --registration-sha256 HEX --phase stubenv
For the FROZEN registration use a throw-away re-blinded instance (its own seed): reblind_v4x.py prepare --out $RH/inst.
The base directory holds the workspaces, stub copies and checkpoints.  Deletion guard: a directory is only removed if it
lies inside --base, is not inside the research repository, and holds no non-rehearsal run configuration and no job
record whose IBM job id is not a stub / offline id (never point --base at a real run).
Output JSON: per step script, arguments (paths masked), exit code, expected exit, ok; per branch the checks; no ID, no
key.  The JSON is written even when a step raises (then "ok": false with the error; V-eval5 REHEARSE B4).
v4.3 integrated fixes (M4H decision H-D8 items 1-5; V-eval5 P3, H2-c2, H2-f, REHEARSE B1-B4 / m5 / M1 / M4):
  * every child runs through guide/ref/verified_run.py (`python -I -B -X pycache_prefix=<fresh empty 0700 dir>`,
    verified bytes; stub directory passed via `--stub-path`; no runpy runner).
  * the usage branches B10, B15, B25 re-read the usage up to the REGISTERED bound operator_chain.settings.usage.max_reads
    (30 in v4.2 / v4.3), as the guide tells the operator.
  * the happy path checks the gate's decision (SUBMIT) instead of only its exit code, and stops with a clear message.
  * phase "package" (part of "all") closes out and packages EVERY branch workspace with the SIGMA seal files made
    UNREADABLE (mode 000): verifies SIGMA stays closed unless verdict_due and sigma-hygiene scan reports 0 findings.
  * B34 tests burned-instance refusal + fresh instance; B39-B41 test refetch ordering & gate STOP close-out; B42 tests
    the instance reuse / burn rule (stopped attempt -> SIGMA closed -> reusable; --record-burn -> refused); B43
    (v4.3.1, H-D8a / L2-M2) tests missing and tampered downloaded public submission_B.json refusal across verify,
    refetch, final and open; B44 (v4.3.2, H-D8b / V7-L2-M1, V7-L2-N1) tests forged ibm_job_id mismatch -> failed
    refetch -> final no-conclusion with SIGMA closed (chmod 000), post-refetch submission_B.json swap -> final
    no-conclusion with SIGMA closed, and path/hardlink refusal across refetch/verify/readback (41 failure branches
    total; 39 workspaces in package_all).
  * --phase stubenv prepares a stub runtime for a manual step-by-step walk and prints the `r6stub` shell function
    running through verified_run.py --stub-path (using distinct $RH/inst_manual and $RH/manual_rb).
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hwlib as H  # noqa: E402
import stub_runtime_src as STUB  # noqa: E402

# v4.3 (H-D8 item 2): every step runs through the verified launcher, exactly as the operator's commands do (the stub
# runtime directory goes on sys.path through the launcher option --stub-path; the old runpy runner is gone).
DEFAULT_CONTROL = {"version": "0.52.0", "pending_reads": {"P1": 1, "A": 1}, "usage_pending_reads": {"P1": 1, "PRE": 1}}


def safe_to_delete(path, base):
    """Deletion guard (Fable hardware review Major 9)."""
    p = os.path.realpath(path)
    if not H.inside(p, base) or p == os.path.realpath(base):
        return False, "not strictly inside --base"
    if H.inside(p, H.REPO_DEFAULT):
        return False, "inside the research repository"
    for dp, _dn, fs in os.walk(p):
        for f in fs:
            fp = os.path.join(dp, f)
            if f == "run_config.json":
                try:
                    if not H.load_json(fp).get("rehearsal"):
                        return False, "holds a NON-rehearsal run configuration"
                except Exception:
                    return False, "holds an unreadable run configuration"
            if re.match(r"job_[A-Za-z0-9]+\.json$", f) and os.path.basename(dp) == "operator":
                try:
                    jid = str(H.load_json(fp).get("job_id"))
                except Exception:
                    return False, "holds an unreadable job record"
                if not jid.startswith(("stub-", "offline-")):
                    return False, "holds a job record of a REAL IBM job"
    return True, "ok"


class Rehearsal:
    def __init__(self, a):
        self.a = a
        self.base = os.path.abspath(os.path.expanduser(a.base))
        self.py = sys.executable
        self.steps = []
        self.branches = {}
        os.makedirs(self.base, exist_ok=True)
        if self.a.phase == "stubenv":
            return
        self.reg = os.path.abspath(a.registration)
        self.reg_sha = a.registration_sha256
        self.inst = os.path.abspath(a.instance) if a.instance else None
        if self.inst:
            self.reg_sha = H.load_json(os.path.join(self.inst, "INSTANCE.json"))["derived_sha256"]
        self.campaign = H.load_json(os.path.join(self.inst, "public/campaign_reblinded.json") if self.inst else self.reg)

    # ------------------------------------------------------------------------------------------ plumbing
    def rm(self, path):
        if os.path.exists(path):
            ok, why = safe_to_delete(path, self.base)
            if not ok:
                raise SystemExit(f"REFUSED to delete {path}: {why}")
            shutil.rmtree(path)

    def stub(self, name, control=None):
        d = os.path.join(self.base, "stubs", name)
        self.rm(d)
        os.makedirs(d)
        ctl = json.loads(json.dumps(DEFAULT_CONTROL))
        ctl.update(control or {})
        STUB.write(d, ctl)
        return d

    def set_control(self, stub, **kw):
        p = os.path.join(stub, "control.json")
        c = H.load_json(p)
        c.update(kw)
        with open(p, "w") as fh:
            json.dump(c, fh, indent=1)

    def call(self, stub, script, *args, expect=0, tag=None, log=True):
        t0 = time.time()
        r = subprocess.run([self.py, "-I", "-B", H.LAUNCHER, *(["--stub-path", stub] if stub else []),
                            os.path.join(HERE, script), *args],
                           capture_output=True, text=True, cwd=self.base,
                           env={"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1",
                                "HOME": os.environ.get("HOME", "/tmp"), "PYTHONDONTWRITEBYTECODE": "1"})
        ok = (r.returncode == expect) if expect is not None else True
        out = (r.stdout + "\n" + r.stderr).strip()
        rec = dict(tag=tag, script=script, args=[("<path>" if x.startswith("/") else x) for x in args], exit=r.returncode,
                   expected=expect, ok=ok, seconds=round(time.time() - t0, 1),
                   last=(out.splitlines() or [""])[-1][:400])
        if log:
            self.steps.append(rec)
        if not ok:
            print(f"!! {tag or ''} {script} {' '.join(rec['args'])} exit {r.returncode} expected {expect}\n"
                  + out[-1500:], flush=True)
        return rec, out

    def max_reads(self):
        """The REGISTERED bound of usage re-reads (operator_chain.settings.usage.max_reads)."""
        return int(H.settings(self.campaign)["usage"]["max_reads"])

    def reread(self, stub, script, args, tag, done):
        """Re-run a usage read as the guide tells the operator (every read_interval_s; the rehearsal does not sleep)
        until done(exit code) is true, at most max_reads + 1 times.  Returns (number of calls, last exit code)."""
        n, last = 0, None
        while n < self.max_reads() + 1:
            rec, _ = self.call(stub, script, *args, expect=None, tag=f"{tag} #{n + 1}")
            n, last = n + 1, rec["exit"]
            if done(last):
                break
        return n, last

    def ws(self, name):
        return os.path.join(self.base, "ws", name)

    def rb_dir(self, ws):
        """Rehearsal readback directory strictly OUTSIDE $WS and $INST (v4.3.1 L2-M2)."""
        return os.path.join(self.base, "readback", os.path.basename(ws))

    def preflight(self, stub, ws, extra=(), expect=0, tag="preflight"):
        if self.inst:
            args = ["--ws", ws, "--rehearsal", "--instance", self.inst, "--campaign-sha256", self.reg_sha]
        else:
            args = ["--ws", ws, "--rehearsal", "--campaign", self.reg, "--campaign-sha256", self.reg_sha,
                    "--seed-file", self.a.seed_file]
        return self.call(stub, "s0_preflight.py", *args, *extra, expect=expect, tag=tag)

    def readback(self, stub, ws, name, tag=None):
        """Rehearsal stand-in for 'download the public copy': copy publish/<name> to $RB/<name> (outside $WS/$INST)."""
        rb = self.rb_dir(ws)
        os.makedirs(rb, exist_ok=True)
        dst = os.path.join(rb, name)
        shutil.copyfile(os.path.join(ws, "publish", name), dst)
        self.call(stub, "s5_publish.py", "--ws", ws, "readback", "--downloaded", dst,
                  tag=tag or f"readback {name}")
        return dst

    def rf(self, ws):
        return H.sha256_file(os.path.join(ws, "publish", "RUN_FILES.sha256"))

    def ckpt(self, name, ws, stub):
        d = os.path.join(self.base, "ckpt", name)
        self.rm(d)
        shutil.copytree(ws, os.path.join(d, "ws"), symlinks=False)
        shutil.copytree(stub, os.path.join(d, "stub"), symlinks=False)
        if self.inst:
            lp = os.path.join(self.inst, "USE_LEDGER.jsonl")
            if os.path.exists(lp):
                shutil.copyfile(lp, os.path.join(d, "USE_LEDGER.jsonl"))

    @contextlib.contextmanager
    def ckpt_ledger(self, name):
        """Temporarily restore self.inst/USE_LEDGER.jsonl to its snapshot at checkpoint `name` while replaying a
        pre-Job-B branch (e.g. B29, B30 from T3), then restore the current ledger so later burn checks stay intact."""
        if not self.inst:
            yield
            return
        lp = os.path.join(self.inst, "USE_LEDGER.jsonl")
        snap = os.path.join(self.base, "ckpt", name, "USE_LEDGER.jsonl")
        saved = open(lp, "rb").read() if os.path.exists(lp) else None
        try:
            if os.path.exists(snap):
                shutil.copyfile(snap, lp)
                os.chmod(lp, 0o600)
            elif os.path.exists(lp):
                os.remove(lp)
            yield
        finally:
            if saved is not None:
                with open(lp, "wb") as fh:
                    fh.write(saved)
                os.chmod(lp, 0o600)
            elif os.path.exists(lp):
                os.remove(lp)

    def from_ckpt(self, name, new, control_update=None):
        d = os.path.join(self.base, "ckpt", name)
        ws, stub = self.ws(new), os.path.join(self.base, "stubs", new)
        self.rm(ws)
        self.rm(stub)
        self.rm(self.rb_dir(ws))
        shutil.copytree(os.path.join(d, "ws"), ws)
        shutil.copytree(os.path.join(d, "stub"), stub)
        if control_update:
            self.set_control(stub, **control_update)
        return ws, stub

    def outcome(self, ws):
        p = os.path.join(ws, "publish", "outcome.json")
        return H.load_json(p) if os.path.exists(p) else None

    def fresh_instance(self, name):
        """A new throw-away re-blinded instance of the BASE registration (registered tool) inside --base."""
        d = os.path.join(self.base, name)
        self.rm(d)
        tool = os.path.join(H.PKG_DEFAULT, "secrets", "reblind_v4x.py")
        r = subprocess.run([self.py, "-I", "-B", H.LAUNCHER, tool, "prepare", "--registration", self.reg,
                            "--registration-sha256", self.a.registration_sha256, "--out", d],
                           capture_output=True, text=True, cwd=self.base,
                           env={"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1",
                                "HOME": os.environ.get("HOME", "/tmp"), "PYTHONDONTWRITEBYTECODE": "1"})
        if r.returncode != 0:
            raise SystemExit(f"fresh instance {name} not made: {(r.stdout + r.stderr)[-400:]}")
        return d

    # ------------------------------------------------------------------------------------------ package every branch
    def package_all(self):
        """w15 FIXER sigma: close out and package EVERY branch workspace (SIGMA seal files of the rehearsal instance
        and any throw-away branch instances unreadable for the whole phase)."""
        out = {}
        wsd = os.path.join(self.base, "ws")
        if not os.path.isdir(wsd):
            return out
        sig_dirs = []
        if self.inst and os.path.isdir(os.path.join(self.inst, "referee_sigma")):
            sig_dirs.append(os.path.join(self.inst, "referee_sigma"))
        for entry in sorted(os.listdir(self.base)):
            sd = os.path.join(self.base, entry, "referee_sigma")
            if entry.startswith("inst_") and os.path.isdir(sd) and sd not in sig_dirs:
                sig_dirs.append(sd)
        sig = [os.path.join(sd, f) for sd in sig_dirs for f in sorted(os.listdir(sd))]
        modes = {f: os.stat(f).st_mode & 0o777 for f in sig}
        try:
            for f in sig:
                os.chmod(f, 0)
            for name in sorted(os.listdir(wsd)):
                ws = os.path.join(wsd, name)
                if not os.path.exists(os.path.join(ws, "run_config.json")):
                    continue
                stub = os.path.join(self.base, "stubs", name)
                stub = stub if os.path.isdir(stub) else None
                row = dict(had_outcome=self.outcome(ws) is not None, had_return=os.path.exists(os.path.join(ws, "return")))
                cfg = H.load_json(os.path.join(ws, "run_config.json"))
                tampered = False
                try:
                    H.load_config(ws, verify=True)
                except SystemExit as exc:
                    tampered = True
                    row["config_refused"] = str(exc)[:160]
                if not row["had_outcome"]:
                    jobs = [j for j in ("A", "B") if os.path.exists(os.path.join(ws, "handoff", f"decode_{j}.json"))
                            and os.path.exists(os.path.join(ws, "publish", f"commitments_{j}.txt"))]
                    pf = self.pubfiles(ws, jobs) if jobs and not tampered else []
                    rec, _o = self.call(stub, "s4g_referee.py", "--ws", ws, "final", *pf, expect=1 if tampered else 0,
                                        tag=f"package phase: close-out {name}")
                    row["final_exit"] = rec["exit"]
                if not row["had_return"]:
                    rec, _o = self.call(stub, "s6_package.py", "--ws", ws, expect=1 if tampered else 0,
                                        tag=f"package phase: s6 {name}")
                    row["package_exit"] = rec["exit"]
                o = self.outcome(ws)
                ev = [e["step"] for e in H.events(ws)]
                due = H.verdict_due(H.load_json(H.rp(cfg, cfg["campaign"])), ws)
                hp = os.path.join(ws, "return", "sigma_hygiene.json")
                hy = H.load_json(hp) if os.path.exists(hp) else None
                rfp = os.path.join(ws, "referee_sealed", "referee_final.json")
                rf_res = H.load_json(rfp).get("result") if os.path.exists(rfp) else None
                expect_sigma = bool(due and ((rf_res or {}).get("psi_phase") or {}).get("sigma_opened_after"))
                sigma_note_ok = (not o) or (str(o.get("sigma_seal", "")).startswith("opened") == expect_sigma)
                row.update(outcome=(o or {}).get("outcome"), verdict_due=due,
                           expect_sigma_opened=expect_sigma,
                           sigma_opened="sigma_seal_opened" in ev,
                           opened_map=os.path.exists(os.path.join(ws, "referee_sealed", "opened_map.json")),
                           hygiene_findings=None if hy is None else hy["hygiene"]["n_findings"],
                           leakscan_exit=None if hy is None else hy["leakscan_exit"],
                           packaged=hy is not None, tampered_config=tampered)
                row["ok"] = (tampered and not row["packaged"]) or (
                    row["packaged"] and row["hygiene_findings"] == 0 and row["leakscan_exit"] == 0 and
                    row["sigma_opened"] == expect_sigma and row["opened_map"] == expect_sigma and
                    sigma_note_ok and (not row["sigma_opened"] or due))
                out[name] = row
        finally:
            for f, m in modes.items():
                os.chmod(f, m)
        return out

    def stopped(self, ws):
        return [e for e in H.events(ws) if e["step"] == "attempt_stop"]

    def pubfiles(self, ws, jobs, refetch=True):
        """Downloaded public copies of the commitments, shot hashes and (for Job B) submission_B.json (outside $WS
        and $INST; v4.3.1 L2-M2).  refetch=True also runs the referee's EXPORT-FIDELITY step (s4g_referee.py refetch,
        F13) for every job that has no re-fetch record yet."""
        out = []
        order_job = self.campaign["job_b_pub_order"]["job"]
        for j in jobs:
            files = [f"commitments_{j}.txt", f"shots_{j}.sha256"]
            if j == order_job and os.path.exists(os.path.join(ws, "publish", f"submission_{j}.json")):
                files.append(f"submission_{j}.json")
            for f in files:
                out += ["--public-file", self.readback(None, ws, f)]
            if refetch and not os.path.exists(os.path.join(ws, "publish", f"refetch_{j}.json")) and \
                    os.path.exists(os.path.join(ws, "operator", f"job_{j}.json")):
                stub = os.path.join(self.base, "stubs", os.path.basename(ws))
                rf_args = ["--public-file", os.path.join(self.rb_dir(ws), f"shots_{j}.sha256")]
                if j == order_job and os.path.exists(os.path.join(self.rb_dir(ws), f"submission_{j}.json")):
                    rf_args += ["--public-file", os.path.join(self.rb_dir(ws), f"submission_{j}.json")]
                self.call(stub if os.path.isdir(stub) else None, "s4g_referee.py", "--ws", ws, "refetch", "--job", j,
                          *rf_args, expect=None, tag=f"refetch {j} (export fidelity, F13)")
        return out

    # ------------------------------------------------------------------------------------------ happy path
    def happy(self):
        st = self.stub("happy")
        ws = self.ws("happy")
        self.rm(ws)
        self.preflight(st, ws)
        rfh = self.readback(st, ws, "RUN_FILES.sha256") and self.rf(ws)
        self.call(st, "api_smoke.py", "--ws", ws, "offline", tag="api_smoke offline")
        self.call(st, "api_smoke.py", "--ws", ws, "account", tag="api_smoke account")
        self.call(st, "s2_backend.py", "--ws", ws, "--list")
        self.call(st, "s2_backend.py", "--ws", ws, "--backend", "ibm_kingston")
        snap = sorted(f for f in os.listdir(os.path.join(ws, "operator")) if f.startswith("calib_ibm_kingston"))[-1]
        self.call(st, "s4a_layout.py", "--ws", ws, "--snapshot", os.path.join(ws, "operator", snap))
        self.call(st, "s4b_prepare.py", "--ws", ws, "--backend", "ibm_kingston")
        self.call(st, "s4c_audit.py", "--ws", ws, "--job", "A")
        self.call(st, "s4c_audit.py", "--ws", ws, "--job", "B")
        self.call(st, "s4p_order.py", "--ws", ws, "check")
        self.call(st, "s3_probe.py", "--ws", ws, "declare", "--set", "P1,P1b,P2")
        self.ckpt("T1", ws, st)
        for j in ("P1", "P1b", "P2"):
            self.call(st, "s3_probe.py", "--ws", ws, "build", "--job", j, "--backend", "ibm_kingston")
        self.ckpt("T1b", ws, st)
        self.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston", "--confirm", "P1",
                  "--public-run-files", rfh)
        self.call(st, "s3_probe.py", "--ws", ws, "fetch", "--job", "P1", expect=3, tag="P1 queued -> wait")
        self.call(st, "s3_probe.py", "--ws", ws, "fetch", "--job", "P1", expect=4, tag="P1 usage pending -> wait")
        self.call(st, "s3_probe.py", "--ws", ws, "usage", "--job", "P1", tag="P1 usage complete -> PASS")
        for j in ("P1b", "P2"):
            self.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", j, "--backend", "ibm_kingston", "--confirm", j,
                      "--public-run-files", rfh)
            self.call(st, "s3_probe.py", "--ws", ws, "fetch", "--job", j, tag=f"{j} fetch")
        self.ckpt("T1p", ws, st)
        self.call(st, "s3c_calib.py", "--ws", ws, "build", "--backend", "ibm_kingston")
        self.call(st, "s4c_audit.py", "--ws", ws, "--job", "PRE")
        self.ckpt("T1q", ws, st)
        self.call(st, "s3c_calib.py", "--ws", ws, "submit", "--backend", "ibm_kingston", "--confirm", "PRE",
                  "--public-run-files", rfh)
        self.call(st, "s3c_calib.py", "--ws", ws, "fetch", expect=4, tag="PRE usage pending")
        self.call(st, "s3c_calib.py", "--ws", ws, "evaluate", expect=1, tag="PRE evaluate refused while usage pending")
        self.call(st, "s3c_calib.py", "--ws", ws, "usage")
        self.call(st, "s3c_calib.py", "--ws", ws, "evaluate", tag="PRE evaluate -> START")
        self.ckpt("T2", ws, st)
        self.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A")
        self.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rfh)
        self.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", expect=3, tag="A queued -> wait")
        self.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A")
        self.ckpt("T2a", ws, st)
        self.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")
        self.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A")
        self.call(st, "s4g_referee.py", "--ws", ws, "gate", expect=1, tag="gate without public values refused")
        self.call(st, "s4g_referee.py", "--ws", ws, "gate", *self.pubfiles(ws, ["A"]))
        nx_p = os.path.join(ws, "operator", "next_cap_B.json")
        nx = H.load_json(nx_p) if os.path.exists(nx_p) else {}
        if nx.get("action") != "SUBMIT":                   # V-eval5 REHEARSE m5: a STOP is a failed happy path
            self.steps.append(dict(tag="gate decision must be SUBMIT", script="s4g_referee.py", args=["gate"],
                                   exit=None, expected="SUBMIT", ok=False, seconds=0.0,
                                   last=str(nx.get("reason") or "no next_cap_B.json")[:400]))
            raise RuntimeError(f"happy path: gate A did not allow Job B ({nx.get('reason') or 'no decision'}); see the "
                               "guide's gate STOP table (section 6.4)")
        self.call(st, "s4p_order.py", "--ws", ws, "release")
        self.ckpt("T3", ws, st)
        self.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "B", "--confirm", "B", "--public-run-files", rfh)
        self.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "B")
        self.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "B")
        self.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "B")
        self.ckpt("T4", ws, st)
        sub_b = self.readback(None, ws, "submission_B.json")
        self.call(st, "s4p_order.py", "--ws", ws, "verify", "--public-file", sub_b)
        self.call(st, "s4g_referee.py", "--ws", ws, "final", *self.pubfiles(ws, ["A", "B"]))
        self.call(st, "s4p_order.py", "--ws", ws, "open", "--public-file", sub_b)
        bad = os.path.join(ws, "operator", "note_token.json")
        with open(bad, "w") as fh:
            fh.write('{"token": "not-a-real-key"}\n')
        self.call(st, "s6_package.py", "--ws", ws, expect=1, tag="s6 refuses a credential-like file")
        os.remove(bad)
        self.call(st, "s6_package.py", "--ws", ws)
        self.call(st, "s5_publish.py", "--ws", ws, "list")
        self.call(st, "s0_preflight.py", "--ws", ws, "--recheck", tag="recheck at the end")
        o = self.outcome(ws)
        self.happy_result = dict(outcome=o["outcome"] if o else None, n_certified_correct=(o or {}).get("n_certified_correct"),
                                 n_false_reported=(o or {}).get("n_false_reported"),
                                 randomisation=(o or {}).get("randomisation"), duplicate=(o or {}).get("duplicate"),
                                 c1=(o or {}).get("c1"), ledger=H.ledger(ws), leakscan=os.path.exists(
                                     os.path.join(ws, "return", "leakscan_public.json")))
        return ws, st, rfh

    # ------------------------------------------------------------------------------------------ branches
    def B(self, name, fn):
        if self.a.only and name.split("_")[0] not in self.a.only:
            return
        t0 = time.time()
        n0 = len(self.steps)
        try:
            res = fn()
            ok = bool(res.pop("ok"))
        except SystemExit as exc:
            res, ok = dict(error=str(exc)[:400]), False
        except Exception as exc:
            res, ok = dict(error=f"{type(exc).__name__}: {exc}"[:400]), False
        steps_ok = all(s["ok"] for s in self.steps[n0:])
        self.branches[name] = dict(ok=ok and steps_ok, checks_ok=ok, steps_ok=steps_ok, seconds=round(time.time() - t0, 1),
                                   **res)
        print(f"[{'ok' if ok and steps_ok else 'FAIL'}] {name} ({self.branches[name]['seconds']} s)", flush=True)

    def branches_all(self, happy_ws, rfh):
        R = self

        def b01():
            ws = os.path.join(H.PKG_DEFAULT, "_rehearsal_ws_must_not_exist")       # inside the repository
            r, _ = R.preflight(None, ws, expect=1, tag="preflight inside repo")
            return dict(ok=not os.path.exists(ws))
        R.B("B01_preflight_inside_repo_refused", b01)

        def b02():
            ws = R.ws("b02")
            R.rm(ws)
            args = ["--ws", ws, "--rehearsal", "--campaign", R.reg, "--campaign-sha256", "0" * 64, "--seed-file",
                    R.a.seed_file] if not R.inst else ["--ws", ws, "--rehearsal", "--instance", R.inst,
                                                         "--campaign-sha256", "0" * 64]
            R.call(None, "s0_preflight.py", *args, expect=1, tag="wrong registration sha")
            return dict(ok=not os.path.exists(os.path.join(ws, "run_config.json")))
        R.B("B02_preflight_wrong_sha_nothing_written", b02)

        def b03():
            ws, st = R.from_ckpt("T1", "b03")
            R.preflight(st, ws, extra=("--account-name", "other"), expect=1, tag="different configuration")
            return dict(ok=True)
        R.B("B03_preflight_changed_config_refused", b03)

        def b04():
            ws, st = R.from_ckpt("T1", "b04")
            p = os.path.join(ws, "run_config.json")
            c = H.load_json(p)
            c["account_name"] = "edited"
            H.dump_json(c, p)
            _, out = R.call(st, "s4p_order.py", "--ws", ws, "check", expect=1, tag="edited run_config refused")
            return dict(ok="differ" in out)
        R.B("B04_run_config_edit_detected", b04)

        def b05():
            import copy as _c
            ws = os.path.join(R.base, "ckpt", "T1", "ws")
            cfg = H.load_json(os.path.join(ws, "run_config.json"))
            camp = H.load_json(H.rp(cfg, cfg["campaign"]))
            rel = [f for f in cfg["hardened_audit"]["files"] if f.endswith("isa_audit.py")][0]
            tmp = os.path.join(R.base, "c2_tamper_isa_audit.py")
            src = open(H.rp(cfg, rel)).read()
            with open(tmp, "w") as fh:
                fh.write(src.replace("def audit_job(", "def audit_job_(").replace("def audit_job_(", "def audit_job(", 1)
                         + "\n# tampered\n")
            cfg2 = _c.deepcopy(cfg)
            cfg2["hardened_audit"]["files"] = [tmp if f == rel else f for f in cfg["hardened_audit"]["files"]]
            camp2 = _c.deepcopy(camp)
            camp2["pins"][tmp] = camp["pins"][rel]
            try:
                H.load_hardened(cfg2, camp2)
                refused = False
            except SystemExit:
                refused = True
            ok_clean = H.load_hardened(cfg, camp) is not None
            return dict(ok=refused and ok_clean, tampered_refused=refused, clean_loads=ok_clean)
        R.B("B05_C2_hardened_audit_hash_at_load", b05)

        def b06():
            ws, st = R.from_ckpt("T1", "b06", dict(version="0.52.1", version_052=True,
                                                   sampler_module="qiskit_ibm_runtime.executor_sampler"))
            _, out = R.call(st, "api_smoke.py", "--ws", ws, "offline", expect=1, tag="0.52-like runtime with a moved sampler -> FAIL")
            sm = H.load_json(os.path.join(ws, "operator", "api_smoke_offline.json"))
            ch = sm["checks"]
            # v4.4: every registered job has ONE shot count, so the registered shot lists are accepted by a 0.52-like
            # runtime; the smoke test still fails because the sampler is no longer the server-side module.
            return dict(ok=sm["verdict"] == "FAIL" and ch["registered_shot_lists_local"]["ok"]
                        and not ch["sampler_is_server_side"]["ok"],
                        failed=[k for k, v in ch.items() if isinstance(v, dict) and not v.get("ok", True)])
        R.B("B06_api_smoke_detects_052", b06)

        def b07():
            ws, st = R.from_ckpt("T1b", "b07", dict(is_stub_flag=False))
            _, out = R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston",
                            "--confirm", "P1", "--public-run-files", R.rf(ws), expect=1, tag="rehearsal ws, real-looking runtime")
            return dict(ok="REHEARSAL" in out and not os.path.exists(H.record_path(ws, "P1")))
        R.B("B07_rehearsal_cannot_submit_to_real_runtime", b07)

        def b08():
            ws, st = R.from_ckpt("T1b", "b08")
            _, out = R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston",
                            "--confirm", "P1", "--public-run-files", "f" * 64, expect=1, tag="wrong public RUN_FILES")
            return dict(ok="differs" in out)
        R.B("B08_wrong_public_run_files_refused", b08)

        def b09():
            ws, st = R.from_ckpt("T1b", "b09", dict(drop_metadata=["P1"], pending_reads={}, usage_pending_reads={}))
            R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston", "--confirm", "P1",
                   "--public-run-files", R.rf(ws))
            R.call(st, "s3_probe.py", "--ws", ws, "fetch", "--job", "P1", expect=1, tag="P1 metadata missing -> DNS")
            R.call(st, "s3c_calib.py", "--ws", ws, "build", "--backend", "ibm_kingston")
            R.call(st, "s4c_audit.py", "--ws", ws, "--job", "PRE")
            _, out = R.call(st, "s3c_calib.py", "--ws", ws, "submit", "--backend", "ibm_kingston", "--confirm", "PRE",
                            "--public-run-files", R.rf(ws), expect=1, tag="PRE refused after stop")
            R.call(st, "s4g_referee.py", "--ws", ws, "final", tag="close-out without commitments")
            R.call(st, "s6_package.py", "--ws", ws, tag="package of a closed-out attempt")
            o = R.outcome(ws)
            rep = H.load_json(os.path.join(ws, "operator", "probe", "P1_report.json"))["report"]
            return dict(ok=o["outcome"] == "no-conclusion" and "stopped" in out and
                        {"F3_metadata_echo", "F4_pinned_export"} <= set(rep["failed"]),
                        outcome=o["outcome"], reason=o["reason"][:160], failed=rep["failed"])
        R.B("B09_probe_fail_closeout", b09)

        def b10():
            ws, st = R.from_ckpt("T1b", "b10", dict(usage_never=["P1"], pending_reads={}, usage_pending_reads={}))
            R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston", "--confirm", "P1",
                   "--public-run-files", R.rf(ws))
            R.call(st, "s3_probe.py", "--ws", ws, "fetch", "--job", "P1", expect=4, tag="P1 usage pending (read 1)")
            n, last = R.reread(st, "s3_probe.py", ["--ws", ws, "usage", "--job", "P1"], "P1 usage re-read",
                               lambda x: x != 4)
            s = R.stopped(ws)
            reads = H.load_json(H.record_path(ws, "P1")).get("usage_reads")
            return dict(ok=last == 1 and bool(s) and "P1_USAGE_NOT_REPORTED" in s[-1]["reason"]
                        and reads == R.max_reads(), usage_reads=reads, max_reads=R.max_reads(),
                        stop=s[-1]["reason"][:160] if s else None)
        R.B("B10_P1_usage_never_reported", b10)

        def b11():
            ws, st = R.from_ckpt("T1b", "b11", dict(p2_not_cut=["P2"], usage={"P2": 6.0}, pending_reads={},
                                                    usage_pending_reads={}))
            for j in ("P1", "P1b", "P2"):
                R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", j, "--backend", "ibm_kingston", "--confirm", j,
                       "--public-run-files", R.rf(ws))
                R.call(st, "s3_probe.py", "--ws", ws, "fetch", "--job", j, expect=1 if j == "P2" else 0, tag=f"{j}")
            s = R.stopped(ws)
            return dict(ok=bool(s) and "P2_F12" in s[-1]["reason"], stop=s[-1]["reason"][:160] if s else None)
        R.B("B11_P2_cap_not_honoured", b11)

        def b12():
            ws, st = R.from_ckpt("T1b", "b12", dict(min_cap=5, pending_reads={}, usage_pending_reads={}))
            for j in ("P1", "P1b"):
                R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", j, "--backend", "ibm_kingston", "--confirm", j,
                       "--public-run-files", R.rf(ws))
                R.call(st, "s3_probe.py", "--ws", ws, "fetch", "--job", j)
            _, o1 = R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P2", "--backend", "ibm_kingston",
                           "--confirm", "P2", "--public-run-files", R.rf(ws), expect=1, tag="P2 refused (cap minimum)")
            R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P2", "--backend", "ibm_kingston", "--confirm", "P2",
                   "--public-run-files", R.rf(ws), expect=1, tag="second submit refused (intent)")
            R.call(st, "s3_probe.py", "--ws", ws, "reconcile", "--job", "P2", expect=2, tag="reconcile: none, dashboard?")
            R.call(st, "s3_probe.py", "--ws", ws, "reconcile", "--job", "P2", "--dashboard-shows-none", tag="void")
            R.call(st, "s3_probe.py", "--ws", ws, "skip", "--job", "P2", tag="skip optional P2")
            R.call(st, "s3c_calib.py", "--ws", ws, "build", "--backend", "ibm_kingston")
            R.call(st, "s4c_audit.py", "--ws", ws, "--job", "PRE")
            R.call(st, "s3c_calib.py", "--ws", ws, "submit", "--backend", "ibm_kingston", "--confirm", "PRE",
                   "--public-run-files", R.rf(ws), tag="PRE allowed after skip")
            return dict(ok="AMBIGUOUS" in o1, ledger=[(e["job"], e["usage_s"]) for e in H.ledger(ws)["entries"]])
        R.B("B12_optional_probe_refused_reconcile_skip", b12)

        def b13():
            ws, st = R.from_ckpt("T1b", "b13", dict(usage_no_seconds=True, pending_reads={}, usage_pending_reads={}))
            _, o = R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston",
                          "--confirm", "P1", "--public-run-files", R.rf(ws), expect=1, tag="no time field, no dashboard")
            R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston", "--confirm", "P1",
                   "--public-run-files", R.rf(ws), "--remaining-s", "600", tag="dashboard value given")
            return dict(ok="REMAINING_NOT_GIVEN" in o and H.ledger(ws)["R_start"] == 600.0)
        R.B("B13_remaining_by_name_and_dashboard", b13)

        def prejob_branch(name, ctl, expect_reason, reread_usage=False):
            ws, st = R.from_ckpt("T1q", name, ctl)
            R.call(st, "s3c_calib.py", "--ws", ws, "submit", "--backend", "ibm_kingston", "--confirm", "PRE",
                   "--public-run-files", R.rf(ws))
            rec_f, _ = R.call(st, "s3c_calib.py", "--ws", ws, "fetch", expect=None, tag="PRE fetch")
            if reread_usage and rec_f["exit"] == 4:          # registered bound: re-read until no longer pending
                R.call(st, "s3c_calib.py", "--ws", ws, "evaluate", expect=1, tag="evaluate refused while pending")
                R.reread(st, "s3c_calib.py", ["--ws", ws, "usage"], "PRE usage re-read", lambda x: x != 4)
            R.call(st, "s3c_calib.py", "--ws", ws, "evaluate", expect=1, tag="PRE -> DNS")
            rep = H.load_json(os.path.join(ws, "publish", "calib_report.json"))
            _, out = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1, tag="A refused after DNS")
            R.call(st, "s4g_referee.py", "--ws", ws, "final", tag="close-out")
            reads = H.load_json(H.record_path(ws, "PRE")).get("usage_reads")
            return dict(ok=rep["verdict"] == "DO_NOT_START" and any(expect_reason in r for r in rep["reasons"])
                        and R.outcome(ws)["outcome"] == "no-conclusion"
                        and (not reread_usage or reads == R.max_reads()), reasons=rep["reasons"],
                        evaluators_agree=rep["evaluators_agree"], usage_reads=reads)

        kf0 = 255
        R.B("B14_prejob_leakage_DNS", lambda: prejob_branch(
            "b14", dict(inject={"PRE": [{"pub": "KF0", "cell": kf0, "frac": 0.08}]}, usage_pending_reads={}),
            "P2_LEAKAGE"))
        R.B("B15_prejob_usage_never_DNS", lambda: prejob_branch(
            "b15", dict(usage_never=["PRE"], usage_pending_reads={}), "P5_USAGE_NOT_REPORTED", reread_usage=True))
        R.B("B16_prejob_usage_nan_DNS", lambda: prejob_branch(
            "b16", dict(usage={"PRE": "nan"}, usage_pending_reads={}), "P5_USAGE"))

        def b17():
            ws, st = R.from_ckpt("T2", "b17")
            p = os.path.join(ws, "operator", "calib", "calib_report.json")
            rep = H.load_json(p)
            import datetime as _d
            rep["time_utc"] = (H.parse_utc(rep["time_utc"]) - _d.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
            H.dump_json(rep, p)
            _, out = R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A",
                            "--public-run-files", R.rf(ws), expect=1, tag="expired pre-job verdict")
            return dict(ok="h old" in out and bool(R.stopped(ws)))
        R.B("B17_prejob_verdict_expired", b17)

        def b18():
            ws, st = R.from_ckpt("T1", "b18")
            import qiskit.qasm3 as Q3
            from qiskit import qpy
            man_p = os.path.join(ws, "operator", "isa", "isa_manifest.json")
            man = H.load_json(man_p)
            kf = [p["id"] for p in H.job_by_name(R.campaign, "A")["pubs"] if p["role"] == "kf"][0]
            qp = os.path.join(ws, "operator", "isa", f"{kf}.qasm")
            txt = open(qp).read()
            lines = txt.splitlines()
            ix = next(i for i, l in enumerate(lines) if l.strip().startswith("cz "))
            new = "\n".join(lines[:ix] + lines[ix + 1:]) + "\n"
            c = Q3.loads(new)
            new = Q3.dumps(c)
            open(qp, "w").write(new)
            with open(os.path.join(ws, "operator", "isa", f"{kf}.qpy"), "wb") as fh:
                qpy.dump(c, fh)
            man["circuits"][kf]["isa_qasm_sha256"] = H.sha256_text(new)
            man["circuits"][kf]["qpy_sha256"] = H.sha256_file(os.path.join(ws, "operator", "isa", f"{kf}.qpy"))
            H.dump_json(man, man_p)
            _, out = R.call(st, "s4c_audit.py", "--ws", ws, "--job", "A", expect=1, tag="KF CZ removed -> audit alarm")
            _, out2 = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1, tag="A refused")
            return dict(ok="CIRCUIT_KEY_MISMATCH" in out and "REFUSED" in out2)
        R.B("B18_audit_alarm_blocks_submission", b18)

        def b19():
            ws, st = R.from_ckpt("T2", "b19", dict(raise_after_accept=["A"], pending_reads={}))
            _, o1 = R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A",
                           "--public-run-files", R.rf(ws), expect=1, tag="A ambiguous")
            R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files",
                   R.rf(ws), expect=1, tag="resubmit refused")
            R.call(st, "s4d_submit.py", "--ws", ws, "reconcile", "--job", "A", tag="reconcile -> adopt")
            R.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", tag="fetch adopted job")
            rec = H.load_json(H.record_path(ws, "A"))
            n_jobs = len([f for f in os.listdir(os.path.join(st, "_jobs")) if f.startswith("stub-A") and f.endswith(".json")])
            return dict(ok="AMBIGUOUS" in o1 and rec.get("adopted") and n_jobs == 1, n_ibm_jobs_A=n_jobs)
        R.B("B19_ambiguous_after_accept_adopted", b19)

        def b20():
            ws, st = R.from_ckpt("T2", "b20", dict(raise_before_accept=["A"], pending_reads={}))
            R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files",
                   R.rf(ws), expect=1, tag="A not accepted")
            R.call(st, "s4d_submit.py", "--ws", ws, "reconcile", "--job", "A", expect=2, tag="none found")
            R.call(st, "s4d_submit.py", "--ws", ws, "reconcile", "--job", "A", "--dashboard-shows-none", tag="void")
            R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files",
                   R.rf(ws), tag="retry allowed")
            n_jobs = len([f for f in os.listdir(os.path.join(st, "_jobs")) if f.startswith("stub-A") and f.endswith(".json")])
            return dict(ok=n_jobs == 1, n_ibm_jobs_A=n_jobs)
        R.B("B20_not_accepted_void_retry", b20)

        def b21():
            ws, st = R.from_ckpt("T2", "b21", dict(duplicate_on_submit=["A"], pending_reads={}))
            R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files",
                   R.rf(ws), expect=1, tag="A duplicated + error")
            R.call(st, "s4d_submit.py", "--ws", ws, "reconcile", "--job", "A", "--cancel-duplicates", tag="adopt earliest")
            out = H.load_json(os.path.join(ws, "operator", "reconcile_A.json"))
            led = H.ledger(ws)["entries"]
            return dict(ok=out["decision"] == "ADOPTED_EARLIEST_DUPLICATES_PRESENT" and len(out["cancelled"]) == 1
                        and any(e["duplicate"] for e in led), decision=out["decision"])
        R.B("B21_duplicate_submission_earliest_adopted", b21)

        def b23():
            ws, st = R.from_ckpt("T2", "b23", dict(cut=["A"], pending_reads={}))
            R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files",
                   R.rf(ws))
            R.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", expect=1, tag="A cut by the cap")
            R.call(st, "s4g_referee.py", "--ws", ws, "final", tag="close-out")
            o = R.outcome(ws)
            return dict(ok=o["outcome"] == "no-conclusion" and "CUT_BY_CAP" in o["reason"], reason=o["reason"][:160])
        R.B("B23_job_cut_by_cap_closeout", b23)

        def gate_branch(name, ctl, reread_usage=False):
            ws, st = R.from_ckpt("T2", name, ctl)
            R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files",
                   R.rf(ws))
            R.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A")
            if reread_usage:                                 # until the record says final (registered bound)
                R.reread(st, "s4e_fetch.py", ["--ws", ws, "usage", "--job", "A"], "A usage re-read",
                         lambda _x: bool(H.load_json(H.record_path(ws, "A")).get("usage_final")))
            R.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")
            R.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A")
            R.call(st, "s4g_referee.py", "--ws", ws, "gate", *R.pubfiles(ws, ["A"]))
            return ws, H.load_json(os.path.join(ws, "operator", "next_cap_B.json"))

        def b24():
            ws, nx = gate_branch("b24", dict(usage={"A": 120.0}, pending_reads={}))
            return dict(ok=nx["action"] == "STOP" and "U2" in nx["reason"], reason=nx["reason"][:160])
        R.B("B24_UA_above_cap_B_not_submitted", b24)

        def b25():
            ws, nx = gate_branch("b25", dict(usage_never=["A"], pending_reads={}), reread_usage=True)
            rec = H.load_json(H.record_path(ws, "A"))
            ja = [j for j in R.campaign["jobs"] if j["name"] == "A"][0]     # rule U1: cap + tolerance (registration)
            want = float(ja["max_execution_time_s"]) + float(R.campaign["budget"]["tolerance_s"])
            return dict(ok=nx["action"] == "SUBMIT" and rec.get("usage_counted_s") == want
                        and rec.get("usage_reads") == R.max_reads(),
                        cap_B=nx.get("cap_s"), counted_A=rec.get("usage_counted_s"), usage_reads=rec.get("usage_reads"))
        R.B("B25_UA_unreported_counted_cap_plus_tol", b25)

        def b26():
            ws, st = R.from_ckpt("T2a", "b26")
            R.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")
            d = os.path.join(ws, "analyst_A")
            os.makedirs(os.path.join(d, "__pycache__"))
            open(os.path.join(d, "__pycache__", "analyst.cpython-311.pyc"), "wb").write(b"\x00")
            _, o1 = R.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A", expect=1, tag="planted .pyc refused")
            shutil.rmtree(os.path.join(d, "__pycache__"))
            open(os.path.join(d, "extra.json"), "w").write("{}")
            _, o2 = R.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A", expect=1, tag="extra file refused")
            os.remove(os.path.join(d, "extra.json"))
            with open(os.path.join(d, "kfg_v44.py"), "a") as fh:
                fh.write("\n# changed\n")
            _, o3 = R.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A", expect=1, tag="changed member refused")
            return dict(ok="bytecode" in o1 and "unexpected file" in o2 and "differs" in o3)
        R.B("B26_C3_analyst_directory", b26)

        def final_branch(name, mutate, expect_outcome, ckpt="T4", pubjobs=("A", "B"), hex_override=None):
            ws, st = R.from_ckpt(ckpt, name)
            mutate(ws, st)
            pf = R.pubfiles(ws, list(pubjobs))
            if hex_override:
                pf = [x for x in pf]
                pf += ["--public-hex", hex_override]
            R.call(st, "s4g_referee.py", "--ws", ws, "final", *pf, tag=f"final {name}")
            o = R.outcome(ws)
            return ws, o

        def mut_decode(ws, st):
            p = os.path.join(ws, "handoff", "decode_B.json")
            d = H.load_json(p)
            tid = [p_["id"] for p_ in H.job_by_name(R.campaign, "B")["pubs"] if p_["role"] == "target"][0]
            t = d["tables"][tid]
            t["cert_key"] = (int(t["cert_key"]) % 10) + 1
            H.dump_json(d, p)

        def b27():
            ws, o = final_branch("b27", mut_decode, "no-conclusion")
            sig_closed = "sigma_seal_opened" not in [e["step"] for e in H.events(ws)] and \
                not os.path.exists(os.path.join(ws, "referee_sealed", "opened_map.json"))
            return dict(ok=o["outcome"] == "no-conclusion" and "C1" in o["reason"] and sig_closed,
                        c1=o.get("c1"), sigma_closed=sig_closed, reason=o["reason"][:200])
        R.B("B27_C1_decode_changed_after_publication", b27)

        def b27b():
            ws, st = R.from_ckpt("T4", "b27b")
            R.pubfiles(ws, ["B"])                  # v4.3+: refetch B precedes final + downloads submission_B.json
            sub_b = os.path.join(R.rb_dir(ws), "submission_B.json")
            pf = R.pubfiles(ws, ["A"]) + ["--public-file", sub_b,
                                          "--public-hex", "shots_B=" + open(os.path.join(ws, "publish", "shots_B.sha256")).read().split()[0],
                                          "--public-hex", "decode_B=" + "a" * 64, "--public-hex", "kfg_B=" + "b" * 64]
            R.call(st, "s4g_referee.py", "--ws", ws, "final", *pf, tag="final with a wrong public commitment")
            o = R.outcome(ws)
            sig_closed = "sigma_seal_opened" not in [e["step"] for e in H.events(ws)] and \
                not os.path.exists(os.path.join(ws, "referee_sealed", "opened_map.json"))
            return dict(ok=o["outcome"] == "no-conclusion" and "C1" in o["reason"] and sig_closed,
                        sigma_closed=sig_closed, reason=o["reason"][:200])
        R.B("B27b_C1_wrong_public_commitment", b27b)

        def b28():
            ws, st = R.from_ckpt("T4", "b28")
            cfg = H.load_json(os.path.join(ws, "run_config.json"))
            seed = H.rp(cfg, cfg["pub_order_seed"])
            hidden = seed + ".hidden_by_rehearsal"
            os.rename(seed, hidden)
            try:
                R.call(st, "s4g_referee.py", "--ws", ws, "final", *R.pubfiles(ws, ["A", "B"]), tag="final, seed missing")
            finally:
                os.rename(hidden, seed)
            o = R.outcome(ws)
            sig_closed = "sigma_seal_opened" not in [e["step"] for e in H.events(ws)] and \
                not os.path.exists(os.path.join(ws, "referee_sealed", "opened_map.json"))
            return dict(ok=o["outcome"] == "no-conclusion" and "PUB_ORDER_SEAL_MISSING" in json.dumps(o["trail"])
                        and sig_closed, sigma_closed=sig_closed, reason=o["reason"][:200])
        R.B("B28_seed_missing_invalidates_B", b28)

        def b29():
            ws, st = R.from_ckpt("T3", "b29")
            p = os.path.join(ws, "operator", "pub_order_B.json")
            od = H.load_json(p)
            od["order"][0], od["order"][1] = od["order"][1], od["order"][0]
            H.dump_json(od, p)
            with R.ckpt_ledger("T3"):
                for cmd in (("s4d_submit.py", "submit", "--job", "B", "--confirm", "B", "--public-run-files", R.rf(ws)),
                            ("s4e_fetch.py", "fetch", "--job", "B"), ("s4f_analyst.py", "prepare", "--job", "B"),
                            ("s4f_analyst.py", "run", "--job", "B")):
                    R.call(st, cmd[0], "--ws", ws, *cmd[1:])
                sub_b = R.readback(None, ws, "submission_B.json")
                R.call(st, "s4p_order.py", "--ws", ws, "verify", "--public-file", sub_b, expect=1, tag="order verify fails")
                R.call(st, "s4g_referee.py", "--ws", ws, "final", *R.pubfiles(ws, ["A", "B"]))
            o = R.outcome(ws)
            sig_closed = "sigma_seal_opened" not in [e["step"] for e in H.events(ws)] and \
                not os.path.exists(os.path.join(ws, "referee_sealed", "opened_map.json"))
            return dict(ok=o["outcome"] == "no-conclusion" and "PUB_ORDER" in json.dumps(o["trail"]) and sig_closed,
                        sigma_closed=sig_closed, reason=o["reason"][:200])
        R.B("B29_wrong_submission_order_invalidates_B", b29)

        def b30():
            tids = [p["id"] for p in H.job_by_name(R.campaign, "B")["pubs"] if p["role"] == "target"]
            ws, st = R.from_ckpt("T3", "b30", dict(copy_pub={"B": {"from": tids[0], "to": tids[1]}}))
            with R.ckpt_ledger("T3"):
                for cmd in (("s4d_submit.py", "submit", "--job", "B", "--confirm", "B", "--public-run-files", R.rf(ws)),
                            ("s4e_fetch.py", "fetch", "--job", "B"), ("s4f_analyst.py", "prepare", "--job", "B"),
                            ("s4f_analyst.py", "run", "--job", "B")):
                    R.call(st, cmd[0], "--ws", ws, *cmd[1:])
                R.call(st, "s4g_referee.py", "--ws", ws, "final", *R.pubfiles(ws, ["A", "B"]))
            o = R.outcome(ws)
            dup = H.load_json(os.path.join(ws, "publish", "dupblock_B.json"))
            # the duplicated key value is NOT recorded here: with the known copy direction it would link an ID to a key
            return dict(ok=o["duplicate"]["n_blocked"] == 2 and o["n_false_reported"] == 0 and
                        o["outcome"] == "partial (DUPLICATE_KEY)" and o["outcome_base"] == "partial" and
                        o["randomisation"] is not None,
                        outcome=o["outcome"], n_correct=o["n_certified_correct"],
                        duplicate={k: o["duplicate"][k] for k in ("flag", "n_blocked", "n_false_removed",
                                                                  "n_correct_removed")},
                        randomisation={k: o["randomisation"][k] for k in ("M_obs", "r_certified", "p", "p_float")},
                        dupblock_written_before_unseal=dup["n_blocked"] == 2)
        R.B("B30_duplicate_key_block_and_randomisation", b30)

        def b31():
            ws, st = R.from_ckpt("T3", "b31")
            p = os.path.join(ws, "operator", "next_cap_B.json")
            g = H.load_json(p)
            import datetime as _d
            g["results_time_utc"] = (H.parse_utc(g["results_time_utc"]) - _d.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
            H.dump_json(g, p)
            _, out = R.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "B", "--confirm", "B",
                            "--public-run-files", R.rf(ws), expect=1, tag="B after the window")
            return dict(ok="window" in out and bool(R.stopped(ws)))
        R.B("B31_job_B_window_expired", b31)

        def b32():
            ws, st = R.from_ckpt("T2", "b32")
            fake = os.path.join(R.base, "ws", "b32_realrun")
            os.makedirs(os.path.join(fake, "operator"), exist_ok=True)
            H.dump_json(dict(job_id="d4abc123realjob"), os.path.join(fake, "operator", "job_A.json"))
            ok1, why1 = safe_to_delete(fake, R.base)
            cfgp = os.path.join(R.base, "ws", "b32_cfg")
            os.makedirs(cfgp, exist_ok=True)
            H.dump_json(dict(rehearsal=False), os.path.join(cfgp, "run_config.json"))
            ok2, why2 = safe_to_delete(cfgp, R.base)
            ok3, _ = safe_to_delete(ws, R.base)
            ok4, why4 = safe_to_delete(H.R6_DEFAULT, R.base)
            for d in (fake, cfgp):
                for dp, dn, fs in os.walk(d, topdown=False):
                    for f in fs:
                        os.remove(os.path.join(dp, f))
                    os.rmdir(dp)
            return dict(ok=(not ok1) and (not ok2) and ok3 and (not ok4), real_job=why1, non_rehearsal=why2, repo=why4)
        R.B("B32_rehearsal_ws_deletion_guard", b32)

        def b34():
            prior = R.ws("b14")
            ws = R.ws("b34")
            R.rm(ws)
            st = R.stub("b34", dict(pending_reads={}, usage_pending_reads={}))
            burned_refused = None
            if R.inst:                       # w15 FIXER sigma S4: the rehearsal instance is BURNED by the happy path
                _, o0 = R.preflight(st, ws, extra=("--prior-attempt-ws", prior), expect=1,
                                    tag="same burned instance refused (reuse rule)")
                burned_refused = "BURNED" in o0 and not os.path.exists(os.path.join(ws, "run_config.json"))
                R.rm(ws)
                inst2 = R.fresh_instance("inst_b34")
                R.call(st, "s0_preflight.py", "--ws", ws, "--rehearsal", "--instance", inst2, "--campaign-sha256",
                       H.load_json(os.path.join(inst2, "INSTANCE.json"))["derived_sha256"], "--prior-attempt-ws", prior,
                       tag="preflight on a fresh instance with the prior attempt")
            else:
                R.preflight(st, ws, extra=("--prior-attempt-ws", prior))
            pre = H.load_json(os.path.join(ws, "operator", "preflight.json"))
            R.call(st, "s3_probe.py", "--ws", ws, "declare", "--set", "P1,P1b,P2")
            snapdir = os.path.join(R.base, "ckpt", "T1", "ws", "operator")
            shutil.copyfile(os.path.join(snapdir, "layout_choice.json"), os.path.join(ws, "operator", "layout_choice.json"))
            R.call(st, "s3_probe.py", "--ws", ws, "build", "--job", "P1", "--backend", "ibm_kingston")
            _, out = R.call(st, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston",
                            "--confirm", "P1", "--public-run-files", R.rf(ws), expect=1, tag="same-window repeat refused")
            return dict(ok="HARD_BUDGET" in out and pre["prior_window_counted_s"] > 0 and burned_refused is not False,
                        prior_counted_s=pre["prior_window_counted_s"], burned_instance_refused=burned_refused)
        R.B("B34_same_window_retry_refused_by_rule_H", b34)

        def b39():
            ws, st = R.from_ckpt("T2a", "b39")
            R.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A")
            R.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A")
            pf = R.pubfiles(ws, ["A"], refetch=False)
            _, o1 = R.call(st, "s4g_referee.py", "--ws", ws, "gate", *pf, expect=1, tag="gate before refetch refused")
            nothing = not os.path.exists(os.path.join(ws, "publish", "gate_A.json")) and not R.stopped(ws)
            R.pubfiles(ws, ["A"])                                   # refetch A (export fidelity)
            R.call(st, "s4g_referee.py", "--ws", ws, "gate", *pf, tag="gate after refetch")
            nx = H.load_json(os.path.join(ws, "operator", "next_cap_B.json"))
            return dict(ok="refetch" in o1 and "REFUSED" in o1 and nothing and nx["action"] == "SUBMIT",
                        refused_wrote_nothing=nothing, then=nx["action"])
        R.B("B39_gate_before_refetch_refused_attempt_continues", b39)

        def b40():
            ws, st = R.from_ckpt("T4", "b40")
            pf = R.pubfiles(ws, ["A", "B"], refetch=False)
            have_A = os.path.exists(os.path.join(ws, "publish", "refetch_A.json"))
            _, o1 = R.call(st, "s4g_referee.py", "--ws", ws, "final", *pf, expect=1, tag="final before refetch B refused")
            nothing = R.outcome(ws) is None and not os.path.exists(os.path.join(ws, "publish", "dupblock_B.json"))
            R.pubfiles(ws, ["B"])                                   # refetch B (export fidelity)
            R.call(st, "s4g_referee.py", "--ws", ws, "final", *pf, tag="final after refetch")
            o = R.outcome(ws)
            return dict(ok=have_A and "refetch" in o1 and nothing and o is not None and o["outcome"] == "success",
                        refused_wrote_nothing=nothing, then=(o or {}).get("outcome"))
        R.B("B40_final_before_refetch_refused_then_success", b40)

        def b41():
            ws, nx = gate_branch("b41", dict(usage={"A": 120.0}, pending_reads={}))      # gate -> B STOP (rule U2)
            st = os.path.join(R.base, "stubs", "b41")
            _, ob = R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "B", expect=1, tag="B refused after STOP")
            R.call(st, "s4g_referee.py", "--ws", ws, "final", *R.pubfiles(ws, ["A"]), tag="close-out with A data")
            o = R.outcome(ws)
            R.call(st, "s6_package.py", "--ws", ws, tag="package of a stopped attempt with A data")
            return dict(ok=nx["action"] == "STOP" and "REFUSED" in ob and o is not None and o["outcome"] == "no-conclusion"
                        and os.path.exists(os.path.join(ws, "return", "SHA256SUMS")),
                        gate_next=nx["action"], outcome=(o or {}).get("outcome"), reason=str((o or {}).get("reason"))[:160])
        R.B("B41_gate_stop_closeout_with_A_data_and_package", b41)

        def b42():
            """w15 FIXER sigma S3 / S4: instance reuse rule on a FRESH instance.  Attempt 1 stops before any QPU job and
            is closed out and packaged with the SIGMA seal files UNREADABLE -> no-conclusion, SIGMA not opened, package
            clean, instance not burned; attempt 2 on the SAME instance -> preflight accepted (reuse allowed); a recorded
            release of private material (s6 --record-burn) burns it -> attempt 3 refused."""
            if not R.inst:
                return dict(ok=True, skipped="no instance in this run")
            inst = R.fresh_instance("inst_b42")
            dsha = H.load_json(os.path.join(inst, "INSTANCE.json"))["derived_sha256"]
            st = R.stub("b42", dict(pending_reads={}, usage_pending_reads={}))
            w1, w2, w3 = R.ws("b42_a1"), R.ws("b42_a2"), R.ws("b42_a3")
            for w in (w1, w2, w3):
                R.rm(w)
            pf = lambda w, *x, **k: R.call(st, "s0_preflight.py", "--ws", w, "--rehearsal", "--instance", inst,  # noqa
                                           "--campaign-sha256", dsha, *x, **k)
            pf(w1, tag="attempt 1 preflight (fresh instance)")
            sig = [os.path.join(inst, "referee_sigma", f) for f in os.listdir(os.path.join(inst, "referee_sigma"))]
            modes = {f: os.stat(f).st_mode & 0o777 for f in sig}
            try:
                for f in sig:
                    os.chmod(f, 0)
                R.call(st, "s4g_referee.py", "--ws", w1, "final", tag="attempt 1 close-out, SIGMA unreadable")
                _, o6 = R.call(st, "s6_package.py", "--ws", w1, tag="attempt 1 package, SIGMA unreadable")
            finally:
                for f, m in modes.items():
                    os.chmod(f, m)
            hy = H.load_json(os.path.join(w1, "return", "sigma_hygiene.json"))
            ev1 = [e["step"] for e in H.events(w1)]
            _, o2 = pf(w2, "--prior-attempt-ws", w1, tag="attempt 2 on the SAME unburned instance accepted")
            R.call(st, "s6_package.py", "--ws", w2, "--record-burn", "rehearsal: operator_side published",
                   tag="record a release of private material (burns the instance)")
            _, o3 = pf(w3, "--prior-attempt-ws", w1, "--prior-attempt-ws", w2, expect=1,
                       tag="attempt 3 on the burned instance refused")
            o = R.outcome(w1)
            return dict(ok=o["outcome"] == "no-conclusion" and "sigma_seal_opened" not in ev1 and
                        not hy["sigma_seal_opened"] and hy["hygiene"]["n_findings"] == 0 and hy["leakscan_exit"] == 0 and
                        hy["instance"]["reusable_for_a_new_attempt"] and "PREFLIGHT OK" in o2 and "BURNED" in o3 and
                        not os.path.exists(os.path.join(w3, "run_config.json")),
                        attempt1_outcome=o["outcome"], attempt1_sigma_opened="sigma_seal_opened" in ev1,
                        attempt1_hygiene_findings=hy["hygiene"]["n_findings"], attempt2_accepted="PREFLIGHT OK" in o2,
                        attempt3_refused_burned="BURNED" in o3)
        R.B("B42_instance_reuse_rule_sigma_closed_closeout", b42)

        def b43():
            """v4.3.1 (H-D8a, V-eval6 AUDIT L2-M2): missing or tampered downloaded public submission_B.json (or a path
            inside $WS) is refused fail-closed without writing anything in verify, refetch --job B, final and open;
            providing the verified public copy outside $WS/$INST succeeds."""
            ws, st = R.from_ckpt("T4", "b43")
            shots_b = R.readback(None, ws, "shots_B.sha256")
            local_sub = os.path.join(ws, "publish", "submission_B.json")
            bad_dir = os.path.join(R.base, "readback", "b43_tampered")
            R.rm(bad_dir)
            os.makedirs(bad_dir, exist_ok=True)
            bad_sub = os.path.join(bad_dir, "submission_B.json")
            trec = H.load_json(local_sub)
            trec["submitted_ids"][0], trec["submitted_ids"][1] = trec["submitted_ids"][1], trec["submitted_ids"][0]
            H.dump_json(trec, bad_sub)
            # 1. s4p_order verify: missing, inside $WS, tampered -> all refused
            _, ov1 = R.call(st, "s4p_order.py", "--ws", ws, "verify", expect=1, tag="verify without public submission_B")
            _, ov2 = R.call(st, "s4p_order.py", "--ws", ws, "verify", "--public-file", local_sub, expect=1,
                            tag="verify with local publish/submission_B refused")
            _, ov3 = R.call(st, "s4p_order.py", "--ws", ws, "verify", "--public-file", bad_sub, expect=1,
                            tag="verify with tampered public submission_B refused")
            # 2. s4g_referee refetch --job B: missing, tampered -> both refused without writing refetch_B.json
            _, or1 = R.call(st, "s4g_referee.py", "--ws", ws, "refetch", "--job", "B", "--public-file", shots_b,
                            expect=1, tag="refetch B without public submission_B refused")
            _, or2 = R.call(st, "s4g_referee.py", "--ws", ws, "refetch", "--job", "B", "--public-file", shots_b,
                            "--public-file", bad_sub, expect=1, tag="refetch B with tampered public submission_B refused")
            no_refetch = not os.path.exists(os.path.join(ws, "publish", "refetch_B.json"))
            # 3. Clean refetch B + test s4g_referee final missing & tampered -> both refused without writing or opening SIGMA
            pf_clean = R.pubfiles(ws, ["A", "B"])
            pf_no_sub = []
            for i in range(0, len(pf_clean), 2):
                if os.path.basename(pf_clean[i + 1]) != "submission_B.json":
                    pf_no_sub += pf_clean[i:i + 2]
            _, of1 = R.call(st, "s4g_referee.py", "--ws", ws, "final", *pf_no_sub, expect=1,
                            tag="final without public submission_B refused")
            _, of2 = R.call(st, "s4g_referee.py", "--ws", ws, "final", *pf_no_sub, "--public-file", bad_sub, expect=1,
                            tag="final with tampered public submission_B refused")
            no_final_yet = R.outcome(ws) is None and not os.path.exists(os.path.join(ws, "publish", "dupblock_B.json")) \
                and "sigma_seal_opened" not in [e["step"] for e in H.events(ws)]
            # 4. Clean final succeeds; s4p_order open also enforces public submission_B.json
            R.call(st, "s4g_referee.py", "--ws", ws, "final", *pf_clean, tag="final with clean public submission_B")
            o = R.outcome(ws)
            _, oo1 = R.call(st, "s4p_order.py", "--ws", ws, "open", expect=1, tag="open without public submission_B refused")
            _, oo2 = R.call(st, "s4p_order.py", "--ws", ws, "open", "--public-file", bad_sub, expect=1,
                            tag="open with tampered public submission_B refused")
            no_open_yet = not os.path.exists(os.path.join(ws, "publish", "PUB_ORDER_B.opening.json"))
            clean_sub = os.path.join(R.rb_dir(ws), "submission_B.json")
            R.call(st, "s4p_order.py", "--ws", ws, "open", "--public-file", clean_sub, tag="open with clean public submission_B")
            R.rm(bad_dir)
            ok = ("REFUSED" in ov1 and "outside $WS" in ov2 and "PUBLIC_SUBMISSION_B_MISMATCH" in ov3 and
                  "REFUSED" in or1 and "PUBLIC_SUBMISSION_B_MISMATCH" in or2 and no_refetch and
                  "REFUSED" in of1 and "PUBLIC_SUBMISSION_B_MISMATCH" in of2 and no_final_yet and
                  o is not None and o["outcome"] == "success" and
                  "REFUSED" in oo1 and "PUBLIC_SUBMISSION_B_MISMATCH" in oo2 and no_open_yet)
            return dict(ok=ok, refetch_refused_wrote_nothing=no_refetch, final_refused_wrote_nothing=no_final_yet,
                        open_refused_wrote_nothing=no_open_yet, then_outcome=(o or {}).get("outcome"))
        R.B("B43_public_submission_B_mismatch_refused", b43)

        def b44():
            """v4.3.2 (H-D8b, V-eval7 AUDIT V7-L2-M1 & V7-L2-N1):
            (1) Forged ibm_job_id in both local and public submission_B.json -> verify refused, refetch exits 1
                (match=False), subsequent final under SIGMA chmod 000 -> no-conclusion, export.B.ok=False
                (EXPORT_FIDELITY_MATCH_FALSE + EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH), SIGMA stays closed;
                ws/b44 remains for package_all (39th workspace).
            (2) Clean refetch --job B (match=True), then post-refetch submission_B.json swap (both local and $RB)
                -> final under SIGMA chmod 000 -> no-conclusion, export.B.ok=False
                (EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH), SIGMA stays closed.
            (3) Path & hardlink enforcement (V7-L2-N1): refetch --job A with $WS/publish/shots_A.sha256 refused,
                and hardlinked $RB_HL/submission_B.json refused by verify, refetch --job B, and readback."""
            @contextlib.contextmanager
            def sigma_locked():
                sd = os.path.join(R.inst, "referee_sigma") if R.inst else None
                sig = [os.path.join(sd, f) for f in sorted(os.listdir(sd))] if (sd and os.path.isdir(sd)) else []
                modes = {f: os.stat(f).st_mode & 0o777 for f in sig}
                try:
                    for f in sig:
                        os.chmod(f, 0)
                    yield
                finally:
                    for f, m in modes.items():
                        os.chmod(f, m)

            # --- Scenario 1: forged ibm_job_id in both local & public submission_B.json (kept for package_all) ---
            ws, st = R.from_ckpt("T4", "b44")
            local_sub = os.path.join(ws, "publish", "submission_B.json")
            frec = H.load_json(local_sub)
            frec["ibm_job_id"] = "FORGED_IBM_JOB_999"
            H.dump_json(frec, local_sub)
            sub_b = R.readback(None, ws, "submission_B.json")
            shots_b = R.readback(None, ws, "shots_B.sha256")
            comm_b = R.readback(None, ws, "commitments_B.txt")
            pf_a = R.pubfiles(ws, ["A"], refetch=False)
            _, ov = R.call(st, "s4p_order.py", "--ws", ws, "verify", "--public-file", sub_b, expect=1,
                           tag="B44-1: verify with forged submission_B ibm_job_id refused")
            _, _orf = R.call(st, "s4g_referee.py", "--ws", ws, "refetch", "--job", "B",
                             "--public-file", shots_b, "--public-file", sub_b, expect=1,
                             tag="B44-1: refetch B with forged ibm_job_id -> match=False")
            rf_b = H.load_json(os.path.join(ws, "publish", "refetch_B.json"))
            pf_b44 = pf_a + ["--public-file", comm_b, "--public-file", shots_b, "--public-file", sub_b]
            with sigma_locked():
                R.call(st, "s4g_referee.py", "--ws", ws, "final", *pf_b44,
                       tag="B44-1: final after failed refetch B -> no-conclusion, SIGMA closed")
            o1 = R.outcome(ws)
            exp1 = (o1 or {}).get("export", {}).get("B") or {}
            sig1_closed = (
                "sigma_seal_opened" not in [e["step"] for e in H.events(ws)] and
                not os.path.exists(os.path.join(ws, "referee_sealed", "opened_map.json")) and
                str((o1 or {}).get("sigma_seal", "")).startswith("closed")
            )
            s1_ok = (
                "PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH" in ov and
                rf_b.get("match") is False and
                o1 is not None and o1.get("outcome") == "no-conclusion" and
                exp1.get("ok") is False and
                "EXPORT_FIDELITY_MATCH_FALSE" in exp1.get("reasons", []) and
                "EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH" in exp1.get("reasons", []) and
                sig1_closed
            )

            # --- Scenario 2: clean refetch --job B, then post-refetch submission_B.json swap ---
            ws2, st2 = R.from_ckpt("T4", "b44_swap")
            try:
                pf2 = R.pubfiles(ws2, ["A", "B"])
                rf_b2 = H.load_json(os.path.join(ws2, "publish", "refetch_B.json"))
                local_sub2 = os.path.join(ws2, "publish", "submission_B.json")
                srec2 = H.load_json(local_sub2)
                srec2["ibm_job_id"] = "POST_REFETCH_SWAP_888"
                H.dump_json(srec2, local_sub2)
                shutil.copyfile(local_sub2, os.path.join(R.rb_dir(ws2), "submission_B.json"))
                with sigma_locked():
                    R.call(st2, "s4g_referee.py", "--ws", ws2, "final", *pf2,
                           tag="B44-2: final after post-refetch submission_B swap -> no-conclusion, SIGMA closed")
                o2 = R.outcome(ws2)
                exp2 = (o2 or {}).get("export", {}).get("B") or {}
                sig2_closed = (
                    "sigma_seal_opened" not in [e["step"] for e in H.events(ws2)] and
                    not os.path.exists(os.path.join(ws2, "referee_sealed", "opened_map.json")) and
                    str((o2 or {}).get("sigma_seal", "")).startswith("closed")
                )
                s2_ok = (
                    rf_b2.get("match") is True and
                    o2 is not None and o2.get("outcome") == "no-conclusion" and
                    exp2.get("ok") is False and
                    "EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH" in exp2.get("reasons", []) and
                    sig2_closed
                )
            finally:
                R.rm(ws2)
                R.rm(st2)
                R.rm(R.rb_dir(ws2))

            # --- Scenario 3: path confinement on shots_A & hardlink refusal (V7-L2-N1) ---
            ws3, st3 = R.from_ckpt("T4", "b44_path")
            rb_hl = os.path.join(R.base, "readback", "b44_hl")
            R.rm(rb_hl)
            try:
                os.makedirs(rb_hl, exist_ok=True)
                local_shots_a = os.path.join(ws3, "publish", "shots_A.sha256")
                _, op1 = R.call(st3, "s4g_referee.py", "--ws", ws3, "refetch", "--job", "A",
                                "--public-file", local_shots_a, expect=1,
                                tag="B44-3: refetch A with $WS/publish/shots_A.sha256 refused")
                shots_b3 = R.readback(None, ws3, "shots_B.sha256")
                hl_sub = os.path.join(rb_hl, "submission_B.json")
                os.link(os.path.join(ws3, "publish", "submission_B.json"), hl_sub)
                _, op2 = R.call(st3, "s4p_order.py", "--ws", ws3, "verify", "--public-file", hl_sub, expect=1,
                                tag="B44-3: verify with hardlinked submission_B refused")
                _, op3 = R.call(st3, "s4g_referee.py", "--ws", ws3, "refetch", "--job", "B",
                                "--public-file", shots_b3, "--public-file", hl_sub, expect=1,
                                tag="B44-3: refetch B with hardlinked submission_B refused")
                _, op4 = R.call(st3, "s5_publish.py", "--ws", ws3, "readback", "--downloaded", hl_sub, expect=1,
                                tag="B44-3: readback with hardlinked submission_B refused")
                no_rf3 = not os.path.exists(os.path.join(ws3, "publish", "refetch_B.json"))
                s3_ok = ("outside $WS" in op1 and "hardlink" in op2 and "hardlink" in op3 and
                         "hardlink" in op4 and no_rf3)
            finally:
                R.rm(rb_hl)
                R.rm(ws3)
                R.rm(st3)
                R.rm(R.rb_dir(ws3))

            return dict(ok=s1_ok and s2_ok and s3_ok,
                        forged_id_closed_sigma=s1_ok,
                        forged_export_reasons=exp1.get("reasons"),
                        post_refetch_swap_closed_sigma=s2_ok,
                        swap_export_reasons=exp2.get("reasons"),
                        path_and_hardlink_refused=s3_ok)
        R.B("B44_refetch_mismatch_and_submission_swap_refused", b44)

        def b37():
            ws, st = R.from_ckpt("T2", "b37")
            R.call(st, "s4b_prepare.py", "--ws", ws, "--backend", "ibm_kingston", "--force", "--level", "0",
                   tag="re-prepare at level 0 before A")
            R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=1, tag="old receipt no longer covers")
            R.call(st, "s4c_audit.py", "--ws", ws, "--job", "A", tag="audit again")
            R.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", tag="plan ok")
            return dict(ok=True)
        R.B("B37_prepare_retry_level0_needs_new_audit", b37)

        def b38():
            if not R.inst:
                return dict(ok=True, skipped="no instance in this run")
            tmp = os.path.join(R.base, "inst_tampered")
            R.rm(tmp)
            shutil.copytree(R.inst, tmp)
            p = os.path.join(tmp, "public", "campaign_reblinded.json")
            D = H.load_json(p)
            D["jobs"][1]["max_execution_time_s"] = 300
            with open(p, "w") as fh:
                json.dump(D, fh, indent=1)
            inst = H.load_json(os.path.join(tmp, "INSTANCE.json"))
            inst["derived_sha256"] = H.sha256_file(p)
            with open(os.path.join(tmp, "INSTANCE.json"), "w") as fh:
                json.dump(inst, fh, indent=1)
            dc = os.path.join(H.PKG_DEFAULT, "secrets", "derive_check.py")
            d_env = {"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1",
                     "HOME": os.environ.get("HOME", "/tmp"), "PYTHONDONTWRITEBYTECODE": "1"}
            r1 = subprocess.run([R.py, "-I", "-B", dc, "--instance", tmp], capture_output=True, text=True, env=d_env)
            tmp2 = os.path.join(R.base, "inst_tampered2")
            R.rm(tmp2)
            shutil.copytree(R.inst, tmp2)
            cdir = os.path.join(tmp2, "operator", "circuits")
            f = sorted(os.listdir(cdir))[0]
            os.chmod(os.path.join(cdir, f), 0o600)
            with open(os.path.join(cdir, f), "a") as fh:
                fh.write("// tampered\n")
            r2 = subprocess.run([R.py, "-I", "-B", dc, "--instance", tmp2, "--referee"], capture_output=True, text=True, env=d_env)
            r3 = subprocess.run([R.py, "-I", "-B", dc, "--instance", R.inst, "--referee"], capture_output=True, text=True, env=d_env)
            for d in (tmp, tmp2):
                R.rm(d)
            return dict(ok=r1.returncode == 1 and "only_allowed_differences: False" in r1.stdout and r2.returncode == 1
                        and r3.returncode == 0, cap_change_detected=r1.returncode == 1, circuit_change_detected=r2.returncode == 1,
                        clean_instance_passes=r3.returncode == 0)
        R.B("B38_derive_check_negative_controls", b38)


def stubenv(a):
    """--phase stubenv (guide 1.2 (d), V-eval5 REHEARSE M1 / G3 / G4 + H-D8 item 2): a stub runtime for a MANUAL walk
    through the guide.  Nothing is submitted to IBM.  The printed shell function `r6stub` runs one reference script
    through verified_run.py --stub-path (verified bytes + fresh empty 0700 pycache_prefix); a workspace made with it
    must be a REHEARSAL workspace (s0_preflight.py --rehearsal)."""
    base = os.path.abspath(os.path.expanduser(a.base))
    R = Rehearsal(a)
    st = R.stub("manual", dict(pending_reads={}, usage_pending_reads={}))
    H.say(f"STUB ENV READY in {base} (stub runtime {STUB.__name__}, version {DEFAULT_CONTROL['version']} reported as STUB)")
    H.say("define this shell function (bash and zsh), then call every guide command with r6stub instead of r6py:")
    H.say(f"  r6stub() {{ \"$PY\" -I -B {H.LAUNCHER} --stub-path {st} \"$@\"; }}")
    H.say("prepare a fresh manual instance (distinct from $RH/inst):  r6py $PKG/secrets/reblind_v4x.py prepare "
          "--registration $REG --registration-sha256 $REG_SHA --out $RH/inst_manual")
    H.say("first step:  r6stub $G/s0_preflight.py --ws $RH/manual_ws --rehearsal --instance $RH/inst_manual "
          "--campaign-sha256 <derived sha256 of $RH/inst_manual>")
    H.say("use $RH/manual_rb (outside $RH/manual_ws and $RH/inst_manual) for readback copies; delete $RH when done (guide 10.3)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--registration", default=None)
    ap.add_argument("--registration-sha256", default=None)
    ap.add_argument("--seed-file", default=None, help="sealed rehearsal seed (only without --instance)")
    ap.add_argument("--instance", default=None)
    ap.add_argument("--phase", default="all", choices=["happy", "branches", "package", "all", "stubenv"])
    ap.add_argument("--only", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    a.only = set(a.only.split(",")) if a.only else None
    base = os.path.abspath(os.path.expanduser(a.base))
    probs = H.outside_repo_problems(base, H.REPO_DEFAULT)
    if probs:
        raise SystemExit("REFUSED: --base " + "; ".join(probs))
    if a.phase == "stubenv":
        for k in ("registration", "registration_sha256"):
            if not getattr(a, k):
                raise SystemExit(f"REFUSED: --{k.replace('_', '-')} is required for --phase stubenv")
        return stubenv(a)
    for k in ("registration", "registration_sha256", "out"):
        if not getattr(a, k):
            raise SystemExit(f"REFUSED: --{k.replace('_', '-')} is required for --phase {a.phase}")
    if not a.instance and not a.seed_file:
        raise SystemExit("REFUSED: --seed-file is required without --instance")
    t0 = time.time()
    R = Rehearsal(a)
    out = dict(format="r6-rehearsal-v42/2", time_utc=H.now_utc(), python=sys.version.split()[0], instance=bool(a.instance),
               registration_sha256=R.reg_sha, phase=a.phase, usage_max_reads=R.max_reads())
    errors = []
    if a.phase in ("happy", "all"):
        try:
            R.happy()
        except (Exception, SystemExit) as exc:          # V-eval5 REHEARSE B4: always write the JSON
            errors.append(f"happy: {type(exc).__name__}: {exc}"[:600])
        res = getattr(R, "happy_result", None) or {}
        out["happy"] = dict(steps_ok=all(s["ok"] for s in R.steps), n_steps=len(R.steps), result=res)
    if a.phase in ("branches", "all"):
        try:
            R.branches_all(R.ws("happy"), None)
        except (Exception, SystemExit) as exc:
            errors.append(f"branches: {type(exc).__name__}: {exc}"[:600])
        out["branches"] = R.branches
    if a.phase in ("package", "all"):
        try:
            out["package_all"] = R.package_all()
        except (Exception, SystemExit) as exc:
            errors.append(f"package: {type(exc).__name__}: {exc}"[:600])
            out.setdefault("package_all", {})
    out["errors"] = errors
    out["steps"] = R.steps
    out["seconds"] = round(time.time() - t0, 1)
    out["n_branches"] = len(R.branches)
    out["n_branches_ok"] = sum(1 for b in R.branches.values() if b["ok"])
    pkg_all = out.get("package_all") or {}
    out["n_package_all"] = len(pkg_all)
    out["n_package_all_ok"] = sum(1 for r in pkg_all.values() if r["ok"])
    out["failed"] = sorted([k for k, b in R.branches.items() if not b["ok"]] +
                           [f"package_all: {k}" for k, r in pkg_all.items() if not r["ok"]] +
                           [f"step: {s.get('tag') or s['script']}" for s in R.steps if not s["ok"]])
    out["ok"] = not errors and all(s["ok"] for s in R.steps) and all(b["ok"] for b in R.branches.values()) and \
        all(r["ok"] for r in pkg_all.values()) and \
        (a.phase in ("branches", "package") or (out.get("happy", {}).get("result", {}).get("outcome") == "success"))
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps(dict(ok=out["ok"], seconds=out["seconds"], happy=out.get("happy", {}).get("result", {}).get("outcome"),
                          n_branches=out["n_branches"], n_branches_ok=out["n_branches_ok"],
                          n_package_all=out["n_package_all"], n_package_all_ok=out["n_package_all_ok"],
                          failed=out["failed"][:20], errors=errors), indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
