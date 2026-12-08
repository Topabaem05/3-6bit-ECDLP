"""flib.py -- helpers of the v4.4 freeze scripts (standard library only; paths derived from this file's location).
Nothing here connects to IBM, reads credentials or runs git."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
W18 = os.path.dirname(HERE)
R6 = os.path.dirname(W18)
OUT = os.path.join(HERE, "out")
DRAFT = os.path.join(W18, "campaign_v4_4_2_conf_DRAFT.json")
FROZEN = os.path.join(W18, "campaign_v4_4_2_conf.json")
BUILDER = os.path.join(W18, "integrate", "build_draft_registration.py")
CHECKER = os.path.join(W18, "USER_PACKAGE", "tools", "check_user_package.py")
PKG_REL = "w23_campaign_v4_4_2_conf/USER_PACKAGE"
FREEZE_DATE_ENV = "R6_FREEZE_DATE"


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    with open(p, "rb") as fh:
        return sha_bytes(fh.read())


def load_json(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(obj, p, **kw):
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False, **kw)
        fh.write("\n")


def load_pinned_module(campaign, rel, name):
    """execute a module from exactly the bytes whose sha256 the registration pins."""
    import importlib.util
    path = os.path.join(R6, rel)
    with open(path, "rb") as fh:
        raw = fh.read()
    if sha_bytes(raw) != campaign["pins"][rel]:
        raise SystemExit(f"REFUSED: {rel} differs from its pin")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def verified_pins(campaign):
    bad = [k for k, v in campaign["pins"].items() if not os.path.isfile(os.path.join(R6, k)) or sha_file(os.path.join(R6, k)) != v]
    return bad


def run_checker(registration, sha):
    """check_user_package.py through an isolated interpreter with an empty pycache prefix; returns (ok, output)."""
    pyc = tempfile.mkdtemp(prefix="r6freeze_pyc_")
    os.chmod(pyc, 0o700)
    try:
        r = subprocess.run([sys.executable, "-I", "-B", "-X", f"pycache_prefix={pyc}", CHECKER, "--registration", registration,
                            "--registration-sha256", sha], capture_output=True, text=True)
        leftover = os.listdir(pyc)
        return r.returncode == 0 and "PACKAGE OK" in r.stdout and not leftover, r.stdout + r.stderr
    finally:
        import shutil
        shutil.rmtree(pyc, ignore_errors=True)
