"""audit_runner.py -- V-eval5 H6 audit harness (independent verifier code).

Usage (cwd = the analyst directory; the harness file itself lives OUTSIDE that directory):
    python -I -B <path>/audit_runner.py <log.json> analyst_v41.py <analyst arguments ...>

Installs a PEP 578 audit hook before anything of the analyst runs, then executes analyst_v41.py exactly as
`python -I -B analyst_v41.py ...` would (runpy.run_path, run_name '__main__', sys.argv rewritten, sys.path untouched:
-I implies safe_path, so no script directory is put on sys.path).  Records every audit event: details for file,
import, exec/compile, directory, process, network, ctypes, environment and marshal events; counts for the rest.
At exit: sys.modules (name -> __file__ / origin), sys.flags, sys.path, the exit status.  The log is written only after
the hook is switched off, to a path outside the analyst directory.
"""
import sys

_LOG = sys.argv[1]
_SCRIPT = sys.argv[2]
_ARGS = sys.argv[3:]
_ON = [True]
_EVENTS = []
_COUNTS = {}
_PRE_MODULES = sorted(sys.modules)
_DETAIL_PREFIX = ("open", "import", "exec", "compile", "os.", "shutil.", "subprocess.", "socket.", "ctypes.",
                  "urllib.", "glob.", "pathlib.", "marshal.", "sqlite3.", "webbrowser.", "ftplib.", "http.",
                  "smtplib.", "poplib.", "imaplib.", "telnetlib.", "pty.", "winreg.", "msvcrt.", "tempfile.",
                  "cpython.run_", "sys.addaudithook", "sys.settrace", "sys.setprofile", "builtins.input",
                  "pickle.find_class", "mmap.", "fcntl.", "resource.", "syslog.", "time.sleep")


def _safe(x, depth=0):
    try:
        if isinstance(x, (str, int, float, bool)) or x is None:
            return x if not isinstance(x, str) else x[:4000]
        if isinstance(x, bytes):
            return "b:" + x[:200].decode("utf-8", "replace")
        if isinstance(x, (list, tuple)) and depth < 1:
            return [_safe(y, depth + 1) for y in x[:8]]
        co = getattr(x, "co_filename", None)
        if co is not None:
            return "code:" + str(co)
        return "<" + type(x).__name__ + ">"
    except Exception:
        return "<unrepr>"


def _hook(ev, args):
    if not _ON[0]:
        return
    _COUNTS[ev] = _COUNTS.get(ev, 0) + 1
    if ev.startswith(_DETAIL_PREFIX):
        if ev == "import":
            _EVENTS.append((ev, [_safe(args[0]), _safe(args[1])]))
        elif ev == "marshal.loads" or ev == "marshal.dumps":
            _EVENTS.append((ev, []))
        else:
            _EVENTS.append((ev, [_safe(a) for a in args]))


sys.addaudithook(_hook)

import runpy  # noqa: E402  (after the hook: its import is recorded too)

_status = {"exit": 0, "exc": None}
sys.argv = [_SCRIPT] + _ARGS
try:
    runpy.run_path(_SCRIPT, run_name="__main__")
except SystemExit as e:
    _status["exit"] = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    _status["exc"] = None if e.code in (None, 0) else ("SystemExit: " + str(e.code))[:2000]
except BaseException as e:  # noqa: BLE001
    _status["exit"] = 1
    _status["exc"] = (type(e).__name__ + ": " + str(e))[:2000]
_ON[0] = False

mods = {}
for name, m in list(sys.modules.items()):
    f = getattr(m, "__file__", None)
    spec = getattr(m, "__spec__", None)
    origin = getattr(spec, "origin", None) if spec is not None else None
    mods[name] = dict(file=f if isinstance(f, str) else None, origin=origin if isinstance(origin, str) else None)

import json  # noqa: E402

doc = dict(status=_status, events=_EVENTS, counts=_COUNTS, modules=mods, pre_modules=_PRE_MODULES,
           flags=dict(isolated=sys.flags.isolated, dont_write_bytecode=sys.flags.dont_write_bytecode,
                      safe_path=getattr(sys.flags, "safe_path", None), ignore_environment=sys.flags.ignore_environment,
                      no_user_site=sys.flags.no_user_site),
           sys_path=list(sys.path), executable=sys.executable, prefix=sys.prefix, base_prefix=sys.base_prefix,
           version=sys.version)
with open(_LOG, "w") as fh:
    json.dump(doc, fh)
sys.exit(_status["exit"])
