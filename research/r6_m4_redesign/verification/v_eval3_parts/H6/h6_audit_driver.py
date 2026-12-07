"""h6_audit_driver.py -- H6 verifier (V-eval3 part H6): in-process audit harness for ONE analyst run.

Own code of the H6 verifier.  It is COPIED into a separate harness directory (outside the analyst directory) and run as
    python -I -B driver.py <mode> <analyst_dir> <log_path> <expected_campaign_sha256 or -> <shot file> [<shot file> ...]
with the working directory = the analyst directory.

Before ANY import beyond what the interpreter pre-loads, it installs sys.addaudithook and a sys.setprofile recorder.
It then loads the allow-listed analyst.py (mode "exec": compile/exec by path, no sys.path change; mode "import":
analyst dir prepended to sys.path and a normal import; mode "cli": analyst.py executed as __main__ with argv) and runs
analyze() on the shot files.  Every audit event (open, import, exec, compile, listdir/scandir, writes, process and
network events, ctypes ...) and every Python function executed is recorded with the phase it happened in.  After the
run (phase "post") json is imported and the log is written to <log_path>.  Exit code 0 = analyze returned, 3 = analyze
raised (the exception type and message are logged), 4 = harness error.
"""
import sys

_PHASE = ["harness"]
_EVENTS = []                 # detailed events (phase, event, a, b, c)
_COUNTS = {}                 # (phase, event) -> count
_CALLS = {}                  # (phase, filename, funcname) -> count   (Python-level 'call' events)
_CCALLS = {}                 # (phase, module, qualname) -> count     (C-level 'c_call' events)
_DETAIL = {"open", "import", "exec", "compile", "os.listdir", "os.scandir", "os.chdir", "os.mkdir", "os.remove",
           "os.rename", "os.rmdir", "os.symlink", "os.link", "os.chmod", "os.chown", "os.utime", "os.truncate",
           "os.chflags", "os.lchflags", "os.lchmod", "os.unlink", "shutil.copyfile", "shutil.copymode",
           "shutil.copystat", "shutil.copytree", "shutil.move", "shutil.rmtree", "shutil.make_archive",
           "shutil.unpack_archive", "glob.glob", "glob.glob/2", "os.walk", "os.fwalk", "pathlib.Path.glob",
           "pathlib.Path.rglob", "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork",
           "os.forkpty", "os.kill", "os.killpg", "pty.spawn", "socket.connect", "socket.bind", "socket.getaddrinfo",
           "socket.gethostbyname", "socket.__new__", "socket.sendto", "urllib.Request", "http.client.connect",
           "ftplib.connect", "smtplib.connect", "ctypes.dlopen", "ctypes.dlsym", "ctypes.cdata", "sys.addaudithook",
           "sys.setprofile", "sys.settrace", "os.putenv", "os.unsetenv", "webbrowser.open", "sqlite3.connect",
           "tempfile.mkstemp", "tempfile.mkdtemp", "os.add_dll_directory", "cpython.run_command",
           "cpython.run_file", "cpython.run_module", "cpython.run_startup", "builtins.input", "code.__new__",
           "function.__new__", "sys._getframe", "object.__setattr__", "object.__delattr__", "marshal.load",
           "zipimport.find_module", "import.find_module", "os.getxattr", "os.listxattr", "os.setxattr",
           "os.removexattr", "fcntl.ioctl", "mmap.__new__", "resource.setrlimit", "signal.pthread_kill",
           "winreg.OpenKey", "msvcrt.open_osfhandle"}


def _s(x):
    if x is None:
        return None
    if isinstance(x, str):
        return x
    if isinstance(x, bytes):
        return x.decode("utf-8", "surrogateescape")
    if isinstance(x, int):
        return "<fd %d>" % x
    try:
        return repr(x)[:300]
    except Exception:
        return "<unrepr>"


_ME = sys._getframe().f_code.co_filename


def _caller():
    """(immediate caller 'file:function', origin 'file:function') -- origin = innermost frame that is neither the
    driver nor frozen import machinery."""
    try:
        f = sys._getframe(2)
    except Exception:
        return None, None
    imm = org = None
    while f is not None:
        fn = f.f_code.co_filename
        if fn != _ME:
            if imm is None:
                imm = fn + ":" + f.f_code.co_name
            if not fn.startswith("<frozen"):
                org = fn + ":" + f.f_code.co_name
                break
        f = f.f_back
    return imm, org


def _hook(event, args):
    ph = _PHASE[0]
    k = (ph, event)
    _COUNTS[k] = _COUNTS.get(k, 0) + 1
    if event not in _DETAIL and not event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn", "ctypes.",
                                                        "shutil.", "urllib.", "http.", "winreg.")):
        return
    try:
        if event in ("marshal.load", "object.__setattr__", "object.__delattr__", "sys._getframe", "code.__new__",
                     "function.__new__"):
            return                                 # counted only (very frequent, no path argument)
        imm, org = _caller() if event != "import" else (None, None)
        if event == "open":
            mode = args[1] if len(args) > 1 else None
            flags = args[2] if len(args) > 2 else None
            _EVENTS.append((ph, event, _s(args[0]), _s(mode), flags if isinstance(flags, int) else _s(flags), imm, org))
        elif event == "import":
            _EVENTS.append((ph, event, _s(args[0]), _s(args[1]) if len(args) > 1 else None, None, None, None))
        elif event == "exec":
            co = args[0]
            _EVENTS.append((ph, event, _s(getattr(co, "co_filename", None)), _s(getattr(co, "co_name", None)), None,
                            imm, org))
        elif event == "compile":
            _EVENTS.append((ph, event, _s(args[1]) if len(args) > 1 else None, None, None, imm, org))
        else:
            a = _s(args[0]) if len(args) > 0 else None
            b = _s(args[1]) if len(args) > 1 else None
            _EVENTS.append((ph, event, a, b, None, imm, org))
    except Exception as e:                         # never raise from the hook
        _EVENTS.append((ph, "HOOK_ERROR", _s(e), event, None, None, None))


def _prof(frame, event, arg):
    ph = _PHASE[0]
    if ph == "harness" or ph == "post":
        return
    if event == "call":
        co = frame.f_code
        k = (ph, co.co_filename, co.co_name)
        _CALLS[k] = _CALLS.get(k, 0) + 1
    elif event == "c_call":
        k = (ph, _s(getattr(arg, "__module__", None)), _s(getattr(arg, "__qualname__", getattr(arg, "__name__", None))))
        _CCALLS[k] = _CCALLS.get(k, 0) + 1


sys.addaudithook(_hook)
_PRE = sorted(sys.modules)
sys.setprofile(_prof)


def _main():
    os = sys.modules["os"]                         # pre-loaded by the interpreter (site); no import event needed
    mode, adir, log_path, exp = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    shots = list(sys.argv[5:])
    exp = None if exp == "-" else exp
    info = dict(mode=mode, analyst_dir=adir, executable=sys.executable, prefix=sys.prefix, base_prefix=sys.base_prefix,
                version=sys.version, flags=dict(isolated=sys.flags.isolated, dont_write_bytecode=sys.flags.dont_write_bytecode,
                                                no_user_site=sys.flags.no_user_site, safe_path=sys.flags.safe_path,
                                                ignore_environment=sys.flags.ignore_environment, no_site=sys.flags.no_site),
                sys_path_at_start=list(sys.path), cwd_at_start=os.getcwd())
    os.chdir(adir)
    status, err_type, err_msg, result_summary = "ok", None, None, None
    mod = None
    try:
        if mode == "exec":
            _PHASE[0] = "analyst-load"
            fpath = os.path.join(adir, "analyst.py")
            with open("analyst.py", "rb") as fh:
                src = fh.read()
            mod = type(sys)("analyst")
            mod.__file__ = fpath
            sys.modules["analyst"] = mod
            exec(compile(src, fpath, "exec"), mod.__dict__)
            _PHASE[0] = "analyze"
            res = mod.analyze(shots, "analyst_view.json", "campaign_v4.json", "prereg_rule_s_v3.json", "out",
                              None, exp)
        elif mode == "import":
            _PHASE[0] = "analyst-load"
            sys.path.insert(0, adir)
            mod = __import__("analyst")
            _PHASE[0] = "analyze"
            res = mod.analyze(shots, "analyst_view.json", "campaign_v4.json", "prereg_rule_s_v3.json", "out",
                              None, exp)
        elif mode == "cli":
            _PHASE[0] = "cli"
            fpath = os.path.join(adir, "analyst.py")
            argv = ["analyst.py", "--shots"] + shots + ["--view", "analyst_view.json", "--campaign", "campaign_v4.json",
                                                      "--prereg", "prereg_rule_s_v3.json", "--out", "out"]
            if exp:
                argv += ["--campaign-sha256", exp]
            sys.argv = argv
            with open("analyst.py", "rb") as fh:
                src = fh.read()
            g = {"__name__": "__main__", "__file__": fpath, "__builtins__": __builtins__}
            exec(compile(src, fpath, "exec"), g)
            res = None
        else:
            raise SystemExit("unknown mode")
        if res is not None:
            result_summary = {j: dict(commitment=d["commitment_sha256"], complete=d["job_flags"]["complete"])
                              for j, d in res.items()}
    except SystemExit:
        raise
    except BaseException as e:                     # analyze (or the analyst load) raised
        status, err_type, err_msg = "raised", type(e).__name__, str(e)[:500]
    _PHASE[0] = "post"
    sys.setprofile(None)
    new_mods = {}
    for name in sorted(set(sys.modules) - set(_PRE)):
        m = sys.modules.get(name)
        f = getattr(m, "__file__", None)
        spec = getattr(m, "__spec__", None)
        origin = getattr(spec, "origin", None) if spec is not None else None
        new_mods[name] = dict(file=_s(f), origin=_s(origin))
    pre_mods = {}
    for name in _PRE:
        m = sys.modules.get(name)
        pre_mods[name] = dict(file=_s(getattr(m, "__file__", None)) if m is not None else None)
    import json
    log = dict(info=info, status=status, error_type=err_type, error_message=err_msg, result=result_summary,
               pre_modules=pre_mods, new_modules=new_mods,
               events=[list(e) for e in _EVENTS],
               counts=[[k[0], k[1], v] for k, v in sorted(_COUNTS.items())],
               calls=[[k[0], k[1], k[2], v] for k, v in sorted(_CALLS.items())],
               ccalls=[[k[0], k[1], k[2], v] for k, v in sorted(_CCALLS.items(), key=lambda kv: tuple(map(str, kv[0])))])
    with open(log_path, "w") as fh:
        json.dump(log, fh, indent=0, sort_keys=True)
    return 0 if status == "ok" else 3


if __name__ == "__main__":
    try:
        rc = _main()
    except SystemExit:
        raise
    except BaseException as e:
        sys.stderr.write("HARNESS_ERROR %s: %s\n" % (type(e).__name__, e))
        rc = 4
    sys.exit(rc)
