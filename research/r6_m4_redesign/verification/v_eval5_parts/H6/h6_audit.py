"""h6_audit.py -- V-eval5 H6: classification of an audit_runner log (independent verifier code).

classify(log, adir, members, outputs, harness_dir, runtime) -> dict(counts, violations, ...)
Path classes (realpath, NFC):
  ADIR      inside the analyst directory      (reads: allowed members only; writes: allowed outputs only)
  STDLIB    inside the interpreter base prefix (uv CPython 3.11.16)
  NUMPY     site-packages/numpy*, numpy-*.dist-info
  SITE_UV   site-packages/_virtualenv.py|.pth (uv's venv hook; R1 only)
  SITE_OTHER, REPO (inside the research repository outside the runtime), SEALED (a sealed directory name or the
  sealed directories in $HOME), HARNESS (this verifier's runner), DEV, OTHER  -> violations (HARNESS/DEV excepted)
Violations also: an import attempt of a module outside {stdlib, numpy, _virtualenv, known stdlib probes}, executed or
compiled code outside {members, stdlib, numpy, frozen, <string>}, any process / network / named ctypes event, any
directory listing or mkdir outside the runtime and ADIR/out, any forbidden token in any recorded event argument.
"""
from __future__ import annotations

import os
import sys
import unicodedata

FORBIDDEN_TOKENS = ("dmsim", "qiskit", "scipy", "referee", "sealed", "compile_hdirect", "reblind", "derive_check",
                    "kf_gap", "w8_hdirect", "decoder", "mqt", "manifest", "/secrets/", "sigma", "psi_map", "pub_order",
                    "prejob", "operator_v41", "leakscan", "isa_audit", "circuit_audit", "export_shots", ".qasm",
                    ".npz", "hwlib", "stub_runtime", "budget", "qiskit_aer")
KNOWN_STDLIB_PROBES = {"org", "org.python", "org.python.core"}       # copy/pickle Jython probe (stdlib behaviour)
STD_TOP = set(sys.stdlib_module_names)
PRIVATE_ANALYST_MODULE_NAMES = {"analyst_pinned_v41", "kfg_pinned_v41", "rule_s_v3_pinned"}


def _n(p):
    return unicodedata.normalize("NFC", p)


def _real(p, cwd):
    if not isinstance(p, str):
        return None
    if p.startswith(("<", "b:")):
        return None
    q = p if os.path.isabs(p) else os.path.join(cwd, p)
    return _n(os.path.realpath(q))


def inside(p, root):
    root = root.rstrip("/")
    return p == root or p.startswith(root + "/")


class Classifier:
    def __init__(self, adir, members, outputs, harness_dir, base_prefix, site_packages, repo, sealed_outside):
        self.adir = _n(os.path.realpath(adir))
        self.members = set(members)
        self.outputs = set(outputs)
        self.harness = _n(os.path.realpath(harness_dir))
        self.base = _n(os.path.realpath(base_prefix))
        self.site = _n(os.path.realpath(site_packages))
        self.repo = _n(os.path.realpath(repo))
        self.sealed_outside = [_n(os.path.realpath(s)) for s in sealed_outside]

    def path_class(self, rp):
        if rp is None:
            return "NONPATH"
        if any(inside(rp, s) for s in self.sealed_outside) or \
                any(seg in ("referee_sealed", "referee_sim", "secrets", "sealed") for seg in rp.split("/")):
            return "SEALED"
        if inside(rp, self.adir):
            return "ADIR"
        if inside(rp, self.harness):
            return "HARNESS"
        if inside(rp, self.site):
            rel = rp[len(self.site) + 1:]
            top = rel.split("/")[0]
            if top == "numpy" or top.startswith("numpy-"):
                return "NUMPY"
            if top in ("_virtualenv.py", "_virtualenv.pth"):
                return "SITE_UV"
            return "SITE_OTHER"
        if inside(rp, self.base):
            return "STDLIB"
        if rp.startswith("/dev/"):
            return "DEV"
        if inside(rp, self.repo):
            return "REPO"
        return "OTHER"


def _is_write(args):
    mode = args[1] if len(args) > 1 else None
    flags = args[2] if len(args) > 2 else None
    if isinstance(mode, str) and any(ch in mode for ch in "wax+"):
        return True
    if isinstance(flags, int) and flags >= 0 and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
        return True
    return False


def classify(log, cl, cwd=None):
    cwd = cwd or cl.adir
    v = []
    counts = {}
    adir_reads, adir_writes, adir_absent_bytecode, adir_bytecode_present = set(), set(), set(), set()

    def bump(k):
        counts[k] = counts.get(k, 0) + 1

    tok_hits = []
    for ev, args in log["events"]:
        for a in (args[1:2] if ev == "compile" else args):      # compile arg 0 = source text (docstrings), not a path
            for s in ([a] if isinstance(a, str) else [x for x in a if isinstance(x, str)] if isinstance(a, list) else []):
                if s.startswith("code:"):
                    s = s[5:]
                rp = _real(s, cwd) if (s.startswith("/") or s.endswith((".py", ".json", ".pyc"))) else None
                if rp is not None and cl.path_class(rp) in ("STDLIB", "NUMPY", "SITE_UV"):
                    continue                                 # runtime files (e.g. json/decoder.py) are not targets
                if rp is None and ev == "import" and str(s).split(".")[0] in STD_TOP:
                    continue
                sl = s.lower()
                for t in FORBIDDEN_TOKENS:
                    if t in sl:
                        tok_hits.append((ev, t, s[:200]))
    for ev, args in log["events"]:
        if ev == "open":
            p = args[0] if args else None
            rp = _real(p, cwd)
            c = cl.path_class(rp)
            w = _is_write(args)
            bump(f"open:{c}:{'w' if w else 'r'}")
            if c == "ADIR":
                rel = os.path.relpath(rp, cl.adir)
                if w:
                    adir_writes.add(rel)
                    if rel not in cl.outputs:
                        v.append(("write-outside-allowed-outputs", rel))
                else:
                    if rel in cl.members or rel in cl.outputs:
                        adir_reads.add(rel)
                    elif rel.startswith("__pycache__/") and rel.endswith(".pyc"):
                        if os.path.exists(rp):
                            adir_bytecode_present.add(rel)
                            v.append(("bytecode-read-in-analyst-dir", rel))
                        else:
                            adir_absent_bytecode.add(rel)
                    else:
                        v.append(("read-non-member-in-analyst-dir", rel))
            elif c in ("STDLIB", "NUMPY", "SITE_UV", "DEV", "HARNESS"):
                if w and c != "DEV":
                    v.append(("write-into-runtime", f"{c}:{rp}"))
            elif c == "NONPATH":
                if isinstance(p, int):
                    bump("open:fd")
                else:
                    v.append(("open-unclassified", str(p)[:200]))
            else:
                v.append((f"open-{c}", rp))
        elif ev == "import":
            name = args[0] if args else ""
            top = str(name).split(".")[0]
            bump("import")
            if not (top in STD_TOP or top == "numpy" or top == "_virtualenv" or name in KNOWN_STDLIB_PROBES or
                    name in PRIVATE_ANALYST_MODULE_NAMES or top == "__main__"):
                v.append(("import-attempt-outside-stdlib-numpy", name))
        elif ev in ("exec", "compile"):
            fn = None
            if ev == "exec":
                a0 = args[0] if args else None
                fn = a0[5:] if isinstance(a0, str) and a0.startswith("code:") else None
            else:
                fn = args[1] if len(args) > 1 else None
            bump(ev)
            if fn is None or (isinstance(fn, str) and fn.startswith("<")):
                continue
            rp = _real(fn, cwd)
            c = cl.path_class(rp)
            if c == "ADIR":
                rel = os.path.relpath(rp, cl.adir)
                if rel not in cl.members:
                    v.append((f"{ev}-non-member-code", rel))
                else:
                    bump(f"{ev}:member:{rel}")
            elif c in ("STDLIB", "NUMPY", "SITE_UV", "HARNESS"):
                bump(f"{ev}:{c}")
            else:
                v.append((f"{ev}-code-{c}", str(rp)))
        elif ev in ("os.listdir", "os.scandir", "os.mkdir", "os.rename", "os.remove", "os.rmdir", "os.symlink",
                    "os.link", "os.chmod", "os.truncate", "os.utime", "os.chdir", "glob.glob", "shutil.copyfile",
                    "shutil.rmtree", "shutil.move", "shutil.copytree"):
            p = args[0] if args else None
            rp = _real(p, cwd) if isinstance(p, str) else None
            c = cl.path_class(rp)
            bump(f"{ev}:{c}")
            if ev in ("os.listdir", "os.scandir", "glob.glob"):
                if c not in ("STDLIB", "NUMPY", "SITE_UV"):
                    v.append((f"{ev}-{c}", str(rp)))
            elif ev == "os.mkdir":
                if not (c == "ADIR" and os.path.relpath(rp, cl.adir) == "out"):
                    v.append(("mkdir-not-out", str(rp)))
            else:
                v.append((ev, str(rp)))
        elif ev.startswith(("subprocess.", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.fork",
                            "os.kill", "pty.")):
            v.append(("process", ev))
        elif ev.startswith(("socket.", "urllib.", "http.", "ftplib.", "smtplib.", "webbrowser.")):
            v.append(("network", ev))
        elif ev == "ctypes.dlopen":
            nm = args[0] if args else None
            bump("ctypes.dlopen")
            if nm not in (None, "None"):
                v.append(("ctypes-named-dlopen", str(nm)))
        elif ev in ("os.putenv", "os.unsetenv"):
            nm = args[0] if args else ""
            bump(ev)
            if "OPENBLAS_MAIN_FREE" not in str(nm):
                v.append((ev, str(nm)))
        elif ev.startswith("ctypes."):
            bump(ev)
        elif ev == "marshal.loads":
            bump("marshal.loads")
    for ev, t, s in tok_hits:
        v.append(("forbidden-token", f"{ev}:{t}:{s}"))
    mods = log.get("modules", {})
    mod_classes = {}
    for name, m in mods.items():
        f = m.get("file") or m.get("origin")
        rp = _real(f, cwd) if isinstance(f, str) and not str(f).startswith(("built-in", "frozen")) else None
        c = cl.path_class(rp) if rp else ("BUILTIN/FROZEN" if f in (None, "built-in", "frozen") or
                                           (isinstance(f, str) and f.startswith(("built-in", "frozen")))
                                           else "NONPATH")
        mod_classes[c] = mod_classes.get(c, 0) + 1
        top = name.split(".")[0]
        if c not in ("STDLIB", "NUMPY", "SITE_UV", "BUILTIN/FROZEN", "HARNESS"):
            v.append(("module-loaded-from", f"{name}:{c}"))
        if not (top in STD_TOP or top == "numpy" or top == "_virtualenv" or top == "__main__"):
            v.append(("module-outside-stdlib-numpy", name))
    return dict(counts=counts, violations=v, n_violations=len(v), adir_reads=sorted(adir_reads),
                adir_writes=sorted(adir_writes), adir_absent_bytecode_probes=sorted(adir_absent_bytecode),
                adir_bytecode_present=sorted(adir_bytecode_present), module_classes=mod_classes,
                n_modules=len(mods), flags=log.get("flags"), status=log.get("status"),
                n_events=sum(log.get("counts", {}).values()))
