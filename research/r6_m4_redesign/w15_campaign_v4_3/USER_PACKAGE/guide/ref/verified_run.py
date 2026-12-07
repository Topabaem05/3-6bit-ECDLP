"""verified_run.py -- campaign v4.3 integrity launcher of chain R (decision H-D8 item 2; V-eval5 H2-c2, H6 probe K27).

Every chain R entry point runs ONLY bytes whose sha256 equals the registration pin:

  $PY -I -B $G/verified_run.py <script.py> [script arguments]
  (a reference script started directly -- `$PY -I $G/s4c_audit.py ...` -- re-executes itself through this file first)

Stage 1 (started by the user or by a reference script's first lines; must be isolated, -I): creates a FRESH EMPTY
directory (mode 0700, outside the research repository), starts stage 2 as
    $PY -I -B -X pycache_prefix=<that directory> verified_run.py --r6-stage2 <that directory> ...
waits for it, removes the directory and exits with stage 2's exit code.  -I: no PYTHON* variable, no script directory
and no user site on sys.path; -B: no bytecode is written; pycache_prefix: no cached bytecode next to ANY source
(package, venv, standard library) is read -- every imported pure-Python module is compiled from its source.
Stage 2:
  1. refuses unless isolated, dont_write_bytecode and pycache_prefix = an empty 0700 directory of this user;
  2. finds the registration (path, sha256) from the arguments, first match:
       launcher --registration F --registration-sha256 HEX (written before the script; s6_package's leak scan);
       script --registration F --registration-sha256 HEX (rehearsal_v42, reblind_v4x prepare);
       script --campaign-sha256 HEX with --instance DIR (its derived registration) or --campaign F (s0_preflight);
       script --ws DIR holding run_config.json (every later step: campaign and campaign_sha256 of the workspace);
       script --instance DIR or --out DIR holding INSTANCE.json (derive_check, reblind_v4x verify-public: the BASE
         registration file and sha256 recorded by the instance -- compare the sha256 this prints with the public value);
     reads it and refuses unless its sha256 equals that value;
  3. requires the registration's operator_chain.package = this package (relative to research/r6_m4_redesign);
  4. installs an import guard first on sys.meta_path: a top-level module whose name is a pinned .py file of the package
     (hwlib, s4b_prepare, stub_runtime_src, reblind_v4x, ...) is executed from exactly the bytes whose sha256 equals its
     pin (read once, hashed, compiled, executed); any other top-level module found inside the package is refused;
  5. loads hwlib through that guard and refuses on any hwlib.boot_problems(): in the package no symbolic link, special
     file, __pycache__, .pyc / .pyo, native module or .pth; in a code directory (one holding a pinned .py file) no
     file or directory that is not pinned; every pinned file of the package present and equal to its pin; no
     __pycache__ / .pyc / .pyo in the workspace (--ws, with its analyst directories) or the instance;
  6. executes the script from exactly the bytes whose sha256 equals its pin (a pinned .py file; read once, hashed,
     compiled) as __main__, with __r6_verified__ = {registration sha256, package, files verified, flags} in its
     globals.
Any failure prints "REFUSED (integrity): ..." and exits 1 before any byte of the script runs.  Standard library only;
nothing is written except the empty temporary directory, which is removed.  No credential, no network.
Root of trust: this file.  Before the first use compare `shasum -a 256 $G/verified_run.py` with its pin in the public
registration (pins[<package>/guide/ref/verified_run.py]).
"""
import os
import sys

if __name__ != "__main__" or (len(sys.argv) > 1 and sys.argv[1] == "--r6-stage2"):
    import hashlib                                       # loaded before the import guard is installed (the guard
    import importlib.machinery                           # itself must never trigger an import)
    import json

STAGE2 = "--r6-stage2"
FORMAT = "r6-verified-run/1"


def _refuse(msg):
    sys.stderr.write(f"REFUSED (integrity): {msg}\n")
    sys.stderr.flush()
    os._exit(1)


def _find_r6(start):
    p = os.path.realpath(start)
    while True:
        if os.path.isfile(os.path.join(p, "w11_campaign_v4", "campaign_v4.json")) and \
                os.path.isdir(os.path.join(p, "w10_tools")):
            return p
        q = os.path.dirname(p)
        if q == p:
            _refuse(f"research/r6_m4_redesign not found above {start}")
        p = q


HERE = os.path.dirname(os.path.realpath(__file__))
R6 = _find_r6(HERE)
REPO = os.path.dirname(os.path.dirname(R6))
PKG = os.path.dirname(os.path.dirname(HERE))           # <package>/guide/ref/verified_run.py
PKG_REL = os.path.relpath(PKG, R6)


def _inside(path, root):
    path, root = os.path.realpath(path), os.path.realpath(root)
    return path == root or path.startswith(root + os.sep)


# ============================================================================================ stage 1
def stage1(argv):
    if not sys.flags.isolated:
        _refuse("start chain R with `$PY -I` (isolated mode)")
    import shutil
    import signal
    base = os.path.realpath(os.environ.get("TMPDIR") or "/tmp")
    d = os.path.join(base, "r6_pyc_" + os.urandom(12).hex())
    if _inside(d, REPO):
        _refuse(f"temporary directory {d} would be inside the research repository; set TMPDIR elsewhere")
    os.mkdir(d, 0o700)
    try:
        pid = os.fork()
        if pid == 0:                                     # child: stage 2 in a fresh interpreter
            try:
                os.execv(sys.executable, [sys.executable, "-I", "-B", "-X", "pycache_prefix=" + d,
                                          os.path.realpath(__file__), STAGE2, d] + list(argv))
            finally:
                os._exit(127)
        signal.signal(signal.SIGINT, signal.SIG_IGN)     # Ctrl-C reaches stage 2 (same process group)
        _pid, status = os.waitpid(pid, 0)
        code = os.waitstatus_to_exitcode(status)
    finally:
        left = os.listdir(d) if os.path.isdir(d) else []
        shutil.rmtree(d, ignore_errors=True)
    if left:
        sys.stderr.write(f"WARNING (integrity): the bytecode directory was not empty after the run ({len(left)} "
                         "entries; removed)\n")
    return 128 - code if code < 0 else code


# ============================================================================================ stage 2: registration
def _opt(args, name):
    for i, x in enumerate(args):
        if x == name and i + 1 < len(args):
            return args[i + 1]
        if x.startswith(name + "="):
            return x[len(name) + 1:]
    return None


def _abs(p):
    return os.path.abspath(os.path.expanduser(p))


def _r6_path(p):
    return p if os.path.isabs(p) else os.path.join(R6, p)


def _load_json(path):
    with open(path, "rb") as fh:
        return json.loads(fh.read().decode("utf-8"))


def registration_source(largs, sargs):
    """(path, expected sha256, rule) of the registration that pins this run (first matching rule; see docstring)."""
    f, h = _opt(largs, "--registration"), _opt(largs, "--registration-sha256")
    if f and h:
        return _abs(f), h, "launcher --registration"
    f, h = _opt(sargs, "--registration"), _opt(sargs, "--registration-sha256")
    if f and h:
        return _abs(f), h, "script --registration"
    h = _opt(sargs, "--campaign-sha256")
    if h:
        inst, camp = _opt(sargs, "--instance"), _opt(sargs, "--campaign")
        if inst:
            i = _load_json(os.path.join(_abs(inst), "INSTANCE.json"))
            return os.path.join(_abs(inst), i["derived_registration"]), h, "script --instance + --campaign-sha256"
        if camp:
            return _abs(camp), h, "script --campaign + --campaign-sha256"
    ws = _opt(sargs, "--ws")
    if ws and os.path.isfile(os.path.join(_abs(ws), "run_config.json")):
        cfg = _load_json(os.path.join(_abs(ws), "run_config.json"))
        if os.path.realpath(cfg.get("r6_dir", "")) != R6:
            _refuse("the workspace was configured from another research directory")
        return _r6_path(cfg["campaign"]), cfg["campaign_sha256"], "workspace run_config.json"
    for k in ("--instance", "--out"):
        d = _opt(sargs, k)
        if d and os.path.isfile(os.path.join(_abs(d), "INSTANCE.json")):
            b = _load_json(os.path.join(_abs(d), "INSTANCE.json"))["base_registration"]
            return _r6_path(b["file"]), b["sha256"], f"instance {k} (base registration recorded by the instance)"
    return None, None, None


def read_registration(path, sha):
    with open(path, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != str(sha).strip().lower():
        _refuse(f"registration sha256 {got} != expected {sha}")
    return json.loads(raw.decode("utf-8")), got


# ============================================================================================ stage 2: import guard
class VerifiedLoader:
    """Executes a module from exactly the bytes whose sha256 is its registration pin (no bytecode cache)."""

    def __init__(self, path, sha):
        self.path, self.sha = path, sha

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        with open(self.path, "rb") as fh:
            raw = fh.read()
        if hashlib.sha256(raw).hexdigest() != self.sha:
            raise ImportError(f"REFUSED (integrity): {os.path.relpath(self.path, R6)} differs from its registration "
                              "pin")
        exec(compile(raw, self.path, "exec", dont_inherit=True), module.__dict__)


class Guard:
    """First meta-path finder: package modules only from verified bytes; nothing else from inside the package."""

    def __init__(self, verified, protected):
        self.verified, self.protected = verified, protected

    def find_spec(self, name, path=None, target=None):
        if path is not None or "." in name:
            return None                                  # submodules follow their (checked) parent
        if name in self.verified:
            p, sha = self.verified[name]
            spec = importlib.machinery.ModuleSpec(name, VerifiedLoader(p, sha), origin=p)
            spec.has_location = True
            return spec
        for f in sys.meta_path:
            if f is self or not hasattr(f, "find_spec"):
                continue
            spec = f.find_spec(name, path, target)
            if spec is None:
                continue
            locs = [spec.origin] if isinstance(spec.origin, str) else []
            locs += [x for x in (spec.submodule_search_locations or []) if isinstance(x, str)]
            if any(os.path.isabs(x) and any(_inside(x, r) for r in self.protected) for x in locs):
                raise ImportError(f"REFUSED (integrity): module {name!r} would be loaded from inside the package "
                                  "without a registration pin")
            return spec
        return None


def verified_modules(pins):
    """{top-level module name: (absolute path, pin)} for every pinned .py file of this package."""
    pre = PKG_REL.rstrip("/") + "/"
    out = {}
    for rel, sha in pins.items():
        if rel.startswith(pre) and rel.endswith(".py"):
            name = os.path.basename(rel)[:-3]
            if name in out:
                _refuse(f"two pinned package modules are named {name!r}")
            out[name] = (os.path.join(R6, rel), sha)
    return out


# ============================================================================================ stage 2
def stage2(argv):
    import builtins
    import stat
    import types
    if len(argv) < 2:
        _refuse("internal: stage 2 without its bytecode directory")
    d, args = argv[0], argv[1:]
    pfx = sys.pycache_prefix
    try:
        st = os.lstat(d)
    except OSError:
        _refuse("the bytecode directory does not exist")
    if not (sys.flags.isolated and sys.flags.dont_write_bytecode and pfx and os.path.realpath(pfx) ==
            os.path.realpath(d) and stat.S_ISDIR(st.st_mode) and not (st.st_mode & 0o077) and
            st.st_uid == os.getuid() and not os.listdir(d)):
        _refuse("stage 2 needs python -I -B -X pycache_prefix=<fresh empty 0700 directory> (start verified_run.py "
                "without --r6-stage2)")
    largs = []                                           # launcher options before the script
    while args and args[0].startswith("--") and not args[0].endswith(".py"):
        if args[0] in ("--registration", "--registration-sha256", "--stub-path") and len(args) >= 2:
            largs += args[:2]
            args = args[2:]
        else:
            _refuse(f"unknown launcher option {args[0]}")
    if not args:
        _refuse("no script given")
    script, sargs = args[0], args[1:]
    if not os.path.isabs(script) and os.sep not in script:
        script = os.path.join(HERE, script)
    script = os.path.realpath(_abs(script))
    reg_path, reg_sha, rule = registration_source(largs, sargs)
    if reg_path is None:
        if "-h" in sargs or "--help" in sargs:          # help without a registration: docstring only, no execution
            import ast
            with open(script, "rb") as fh:
                doc = ast.get_docstring(ast.parse(fh.read())) or ""
            sys.stdout.write(doc + "\n\n(verified_run.py: usage text read from the source; nothing executed. Give "
                                   "the registration to run the script.)\n")
            sys.stdout.flush()
            os._exit(0)
        _refuse("cannot tell which registration pins this run: give --ws <configured workspace>, --campaign-sha256, "
                "--registration/--registration-sha256 or --instance, or put `--registration F --registration-sha256 "
                "HEX` before the script")
    campaign, csha = read_registration(reg_path, reg_sha)
    oc = campaign.get("operator_chain") or {}
    if oc.get("package") != PKG_REL:
        _refuse(f"the registration's operator_chain.package {oc.get('package')!r} is not this package {PKG_REL!r}")
    pins = campaign.get("pins") or {}
    stub = _opt(largs, "--stub-path")
    if stub and _inside(_abs(stub), REPO):
        _refuse("--stub-path inside the research repository")
    verified = verified_modules(pins)
    if "hwlib" not in verified:
        _refuse("the registration pins no hwlib.py of this package")
    guard = Guard(verified, [PKG])
    sys.meta_path.insert(0, guard)
    import hwlib as H                                    # served by the guard from verified bytes
    if os.path.realpath(H.__file__) != os.path.realpath(verified["hwlib"][0]):
        _refuse("hwlib was not loaded from the pinned file")
    ws = _opt(sargs, "--ws")
    inst = _opt(sargs, "--instance")
    if ws and os.path.isfile(os.path.join(_abs(ws), "run_config.json")):
        inst = inst or (_load_json(os.path.join(_abs(ws), "run_config.json")).get("instance"))
    probs = H.boot_problems(R6, PKG_REL, pins, ws=_abs(ws) if ws else None, instance=_abs(inst) if inst else None)
    srel = os.path.relpath(script, R6)
    if srel not in pins or not srel.endswith(".py"):
        probs.append(f"script {srel} is not a .py file pinned by the registration")
    if probs:
        _refuse(f"{len(probs)} problem(s): " + "; ".join(probs[:8]) + (" ..." if len(probs) > 8 else ""))
    with open(script, "rb") as fh:
        raw = fh.read()
    if hashlib.sha256(raw).hexdigest() != pins[srel]:
        _refuse(f"{srel} differs from its registration pin")
    if stub:
        sys.path.insert(0, _abs(stub))
    info = dict(format=FORMAT, registration_sha256=csha, registration_rule=rule, package=PKG_REL, script=srel,
                script_sha256=pins[srel], n_package_modules=len(verified),
                flags=dict(isolated=sys.flags.isolated, dont_write_bytecode=sys.flags.dont_write_bytecode,
                           pycache_prefix_empty_at_start=True), stub=bool(stub))
    main = types.ModuleType("__main__")
    main.__dict__.update(__file__=script, __builtins__=builtins, __r6_verified__=info, __spec__=None,
                         __loader__=None)
    sys.modules["__main__"] = main
    sys.argv = [script] + list(sargs)
    code = compile(raw, script, "exec", dont_inherit=True)
    del raw
    exec(code, main.__dict__)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == STAGE2:
        stage2(sys.argv[2:])
    else:
        sys.exit(stage1(sys.argv[1:]))
