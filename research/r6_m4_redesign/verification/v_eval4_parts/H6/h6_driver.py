"""h6_driver.py -- audit driver of the H6 verifier (campaign v4.1 analyst isolation).  Written for this check.

Run (by h6_run.py, from a harness directory OUTSIDE the analyst directory):
    python -I -B h6_driver.py LOG MODE ANALYST_DIR OUT_DIR CAMPAIGN_SHA256 SHOT_FILE [SHOT_FILE ...]
MODE: exec   -- read analyst_v41.py, compile + exec it as a module (no sys.path change), call analyze_v41()
      import -- put ANALYST_DIR first on sys.path and `import analyst_v41`, call analyze_v41()
      cli    -- run analyst_v41.py as __main__ with argv (relative paths; the caller sets cwd = ANALYST_DIR)
      bad    -- like exec, but the entry file is a deliberately misbehaving test analyst (detector self-test)
Before anything else is imported, the driver installs sys.addaudithook (every audit event, with the calling Python
frames) and, for the load/run phases, sys.setprofile (every executed Python function).  Only `sys` and `os` are used
before the hook is installed (both are already loaded by the interpreter at start-up).  Recording stops before the log
is written.  Nothing here imports any project module.
"""
import sys
import os

_STARTUP_MODULES = sorted(sys.modules)
_EV = []
_STATE = {"rec": True, "busy": False, "phase": "setup"}
_SKIP = {"sys._getframe", "object.__getattr__", "object.__setattr__", "object.__delattr__"}


def _short(a):
    try:
        if isinstance(a, (bytes, bytearray, memoryview)) and len(a) > 300:
            return "<bytes len=%d>" % len(a)
        if isinstance(a, (str, bytes, int, float, bool)) or a is None:
            r = a if not isinstance(a, bytes) else a.decode("utf-8", "replace")
            if isinstance(r, str) and len(r) > 400:
                r = r[:400] + "...<cut>"
            return r
        co = getattr(a, "co_filename", None)
        if co is not None:
            return "<code %s:%s>" % (co, getattr(a, "co_name", "?"))
        r = repr(a)
        return r[:200]
    except Exception as e:  # pragma: no cover
        return "<unrepr %s>" % type(e).__name__


def _hook(name, args):
    if not _STATE["rec"] or _STATE["busy"] or name in _SKIP:
        return
    _STATE["busy"] = True
    try:
        frames = []
        f = sys._getframe(1)
        while f is not None and len(frames) < 6:
            co = f.f_code
            frames.append("%s:%s" % (co.co_filename, co.co_name))
            f = f.f_back
        rec = {"ev": name, "phase": _STATE["phase"], "frames": frames}
        if name == "open":
            p = args[0] if args else None
            rec["path"] = _short(p)
            rec["mode"] = _short(args[1]) if len(args) > 1 else None
            rec["flags"] = args[2] if len(args) > 2 and isinstance(args[2], int) else None
            if isinstance(p, (str, bytes)):
                try:
                    rec["exists"] = os.path.exists(p)
                    rec["islink"] = os.path.islink(p)
                except Exception:
                    rec["exists"] = None
        elif name == "import":
            rec["module"] = _short(args[0]) if args else None
            rec["filename"] = _short(args[1]) if len(args) > 1 else None
        elif name == "exec":
            rec["code"] = _short(args[0]) if args else None
        elif name == "compile":
            rec["filename"] = _short(args[1]) if len(args) > 1 else None
        else:
            rec["args"] = [_short(a) for a in args][:6]
        _EV.append(rec)
    finally:
        _STATE["busy"] = False


sys.addaudithook(_hook)

_CALLS = {}


def _prof(frame, event, arg):
    if event == "call":
        co = frame.f_code
        k = (co.co_filename, co.co_name)
        _CALLS[k] = _CALLS.get(k, 0) + 1


def main():
    argv = sys.argv[1:]
    log_path, mode, adir, out_dir, csha = argv[:5]
    shots = argv[5:]
    entry = os.path.join(adir, "analyst_v41.py") if mode != "bad" else os.path.join(adir, "bad_analyst.py")
    status = {"mode": mode, "rc": 0, "exception": None}
    res = None
    _STATE["phase"] = "load"
    sys.setprofile(_prof)
    try:
        if mode in ("exec", "bad"):
            with open(entry, "rb") as fh:
                src = fh.read()
            mod = type(sys)("analyst_v41_exec")
            mod.__file__ = entry
            code = compile(src, entry, "exec")
            exec(code, mod.__dict__)
            _STATE["phase"] = "run"
            res = mod.analyze_v41(shots, os.path.join(adir, "analyst_view.json"),
                                  os.path.join(adir, "campaign_v4_1.json"),
                                  os.path.join(adir, "prereg_rule_s_v3.json"), out_dir,
                                  None if csha == "NONE" else csha)
        elif mode == "import":
            sys.path.insert(0, adir)
            mod = __import__("analyst_v41")
            _STATE["phase"] = "run"
            res = mod.analyze_v41(shots, os.path.join(adir, "analyst_view.json"),
                                  os.path.join(adir, "campaign_v4_1.json"),
                                  os.path.join(adir, "prereg_rule_s_v3.json"), out_dir,
                                  None if csha == "NONE" else csha)
        elif mode == "cli":
            with open(entry, "rb") as fh:
                src = fh.read()
            sys.argv = [entry, "--shots"] + shots + ["--view", "analyst_view.json", "--campaign", "campaign_v4_1.json",
                                                    "--campaign-sha256", csha, "--prereg", "prereg_rule_s_v3.json",
                                                    "--out", out_dir]
            g = {"__name__": "__main__", "__file__": entry, "__builtins__": __builtins__}
            code = compile(src, entry, "exec")
            _STATE["phase"] = "run"
            exec(code, g)
        else:
            raise SystemExit("unknown mode")
    except SystemExit as e:
        status["rc"] = 2
        status["exception"] = ["SystemExit", str(e)[:400]]
    except BaseException as e:
        status["rc"] = 3
        status["exception"] = [type(e).__name__, str(e)[:400]]
    sys.setprofile(None)
    _STATE["phase"] = "post"
    _STATE["rec"] = False
    # ---------------------------------------------------------------- write the log (recording is off)
    import json
    mods = {}
    for name, m in list(sys.modules.items()):
        spec = getattr(m, "__spec__", None)
        mods[name] = {"file": getattr(m, "__file__", None),
                      "origin": getattr(spec, "origin", None) if spec is not None else None}
    commit = None
    if isinstance(res, dict):
        commit = {j: {"decode": d["decode"]["commitment_sha256"], "kfg": d["kfg"]["commitment_sha256"]}
                  for j, d in res.items()}
    log = {"status": status, "argv": argv, "startup_modules": _STARTUP_MODULES, "modules_end": mods,
           "events": _EV, "calls": [[k[0], k[1], v] for k, v in sorted(_CALLS.items())],
           "sys": {"executable": sys.executable, "prefix": sys.prefix, "base_prefix": sys.base_prefix,
                   "path": list(sys.path), "version": sys.version,
                   "flags": {"isolated": sys.flags.isolated, "dont_write_bytecode": sys.flags.dont_write_bytecode,
                             "ignore_environment": sys.flags.ignore_environment, "no_user_site": sys.flags.no_user_site,
                             "safe_path": getattr(sys.flags, "safe_path", None)}},
           "commitments_returned": commit}
    with open(log_path, "w") as fh:
        json.dump(log, fh)
    sys.stdout.flush()
    os._exit(status["rc"])


main()
