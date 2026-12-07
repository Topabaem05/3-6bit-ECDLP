"""stubctl.py -- OWN harness plumbing: stub instantiation, the subprocess runner, workspace checkpoints.

The chain scripts run from the scratch MIRROR (identical bytes; t1_mirror.py) as `python -I -B _runner.py <stub> <script>
args...`; the runner only prepends the stub directory to sys.path (the way chain R's own rehearsal does it) so that
`import qiskit_ibm_runtime` resolves to the verifier's stub.  Nothing is written into the repository.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h8lib as L  # noqa: E402

CHAIN = os.path.join(L.MIRROR_R6, "w14_campaign_v4_2/integrate/chain")
REF = os.path.join(CHAIN, "guide", "ref")
SECRETS = os.path.join(CHAIN, "secrets")
RUNNER_SRC = r'''
import runpy, sys
stub, script = sys.argv[1], sys.argv[2]
if stub != "-":
    sys.path.insert(0, stub)
sys.argv = [script] + sys.argv[3:]
runpy.run_path(script, run_name="__main__")
'''
LAWS = os.path.join(L.SCR, "stub_laws.npz")


def build_laws():
    import numpy as np
    if os.path.exists(LAWS):
        return LAWS
    out = {}
    fams = ("n3_all", "n3_cross", "n2f_all", "n2f_cross")
    for fam in fams:
        z = np.load(os.path.join(L.R6, f"kf_gap/stress/out/exact_laws_{fam}.npz"))
        for k in z.files:
            cls, setting, eps = k.split("|")
            P = np.clip(z[k], 0, None)
            P = P / P.sum()
            out[f"{fam}|{cls}|{setting}|{eps}"] = P
            if fam == "n3_all" and eps == "0.0000":
                out[f"base|{cls}|{setting}"] = P
    np.savez_compressed(LAWS, **out)
    return LAWS


def runner():
    p = os.path.join(L.SCR, "_runner.py")
    if not os.path.exists(p):
        with open(p, "w") as fh:
            fh.write(RUNNER_SRC)
    return p


def make_stub(path, control):
    if os.path.exists(path):
        shutil.rmtree(path)
    os.makedirs(path)
    shutil.copytree(os.path.join(HERE, "stub_pkg", "qiskit_ibm_runtime"), os.path.join(path, "qiskit_ibm_runtime"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copyfile(os.path.join(HERE, "ownsim.py"), os.path.join(path, "qiskit_ibm_runtime", "_ownsim.py"))
    shutil.copyfile(os.path.join(HERE, "faults.py"), os.path.join(path, "qiskit_ibm_runtime", "_faults.py"))
    shutil.copyfile(build_laws(), os.path.join(path, "laws.npz"))
    with open(os.path.join(path, "control.json"), "w") as fh:
        json.dump(control, fh, indent=1)
    return path


def set_control(stub, **kw):
    p = os.path.join(stub, "control.json")
    c = json.load(open(p))
    c.update(kw)
    with open(p, "w") as fh:
        json.dump(c, fh, indent=1)


class Runner:
    """Runs chain scripts; keeps an ID-free step log (paths masked)."""

    def __init__(self, base, log_name):
        self.base = base
        os.makedirs(base, exist_ok=True)
        self.steps = []
        self.log_path = os.path.join(base, log_name)

    def call(self, stub, script, *args, expect=0, tag=None, cwd=None, timeout=1800, where=REF):
        t0 = time.time()
        env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "OMP_NUM_THREADS": "2",
               "PYTHONDONTWRITEBYTECODE": "1"}
        r = subprocess.run([L.PY, "-I", "-B", runner(), stub or "-", os.path.join(where, script), *args],
                           capture_output=True, text=True, cwd=cwd or self.base, env=env, timeout=timeout)
        out = (r.stdout + "\n" + r.stderr).strip()
        ok = (r.returncode == expect) if expect is not None else True
        rec = dict(tag=tag, script=script, args=[("<path>" if str(x).startswith("/") else str(x)) for x in args],
                   exit=r.returncode, expected=expect, ok=ok, seconds=round(time.time() - t0, 1),
                   last=(out.splitlines() or [""])[-1][:300])
        self.steps.append(rec)
        with open(self.log_path, "a") as fh:
            fh.write(f"\n### {tag or ''} {script} {' '.join(rec['args'])} -> exit {r.returncode} "
                     f"(expected {expect}) {rec['seconds']} s\n{out[-4000:]}\n")
        if not ok:
            print(f"!! {tag} {script} exit {r.returncode} expected {expect}: {out[-800:]}", flush=True)
        return rec, out


def copy_ckpt(src_ws, src_stub, dst_ws, dst_stub):
    for d in (dst_ws, dst_stub):
        if os.path.exists(d):
            shutil.rmtree(d)
    shutil.copytree(src_ws, dst_ws, symlinks=False)
    shutil.copytree(src_stub, dst_stub, symlinks=False)
    return dst_ws, dst_stub
