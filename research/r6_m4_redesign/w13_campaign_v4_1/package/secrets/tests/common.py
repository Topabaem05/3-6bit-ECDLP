"""common.py -- shared helpers of the w12 secrets tests.

Every test writes sealed material ONLY into a temporary scratch directory outside the repository (checked), and its
outputs under ../out contain counts and verdicts only (no ID, no key, no mapping).  Nothing here contacts IBM.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

def _find_r6(start):
    """research/r6_m4_redesign = the nearest ancestor holding w11_campaign_v4/campaign_v4.json and w10_tools/
    (w13 package layout: three levels above a part; the old w12 layout: two).  Added in w13 PART fixes."""
    p = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(p, "w11_campaign_v4", "campaign_v4.json")) and \
                os.path.isdir(os.path.join(p, "w10_tools")):
            return p
        q = os.path.dirname(p)
        if q == p:
            raise RuntimeError(f"research/r6_m4_redesign not found above {start}")
        p = q


HERE = os.path.dirname(os.path.abspath(__file__))
SECRETS = os.path.dirname(HERE)
R6 = _find_r6(SECRETS)
REPO = os.path.dirname(os.path.dirname(R6))
PY = sys.executable
OUT = os.path.join(SECRETS, "out")
REBLIND = os.path.join(SECRETS, "reblind.py")
PUBLIC_SCAN = os.path.join(SECRETS, "public_scan.py")
CONFIG = os.path.join(SECRETS, "reblind_config.json")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def scratch(prefix):
    base = os.environ.get("W12_SCRATCH") or None
    d = tempfile.mkdtemp(prefix=prefix, dir=base)
    real = os.path.realpath(d)
    if os.path.commonpath([real, os.path.realpath(REPO)]) == os.path.realpath(REPO):
        shutil.rmtree(d)
        raise RuntimeError("scratch directory must be outside the repository")
    return real


def run(cmd, cwd=None, env=None, timeout=900):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)


def prepare(sealed_root, public_root, label, blinding="analyst-blinded", git_check="off", leakscan="auto",
            config=None, r6_dir=None, env=None):
    cmd = [PY, "-I", REBLIND]
    if config:
        cmd += ["--config", config]
    if r6_dir:
        cmd += ["--r6-dir", r6_dir]
    cmd += ["prepare", "--blinding", blinding, "--run-label", label, "--sealed-root", sealed_root, "--public-root",
            public_root, "--git-check", git_check, "--leakscan", leakscan]
    r = run(cmd, env=env)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        out = {"ok": False, "error": "unparsable output", "stderr": r.stderr[-400:]}
    return r.returncode, out


def dumpj(obj, name):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w") as fh:
        json.dump(obj, fh, indent=1)


def tree_files(d):
    out = []
    for root, _dirs, files in os.walk(d):
        for f in files:
            out.append(os.path.join(root, f))
    return sorted(out)
