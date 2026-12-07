"""t2_tamper.py -- fix_integrity tamper tests of the v4.3 bytecode / load-time integrity fix (H-D8 item 2).

All tampering happens in a SCRATCH MIRROR (argument 1, outside the repository): research/r6_m4_redesign is mirrored
with one symlink per file, except the fixed package (w15_campaign_v4_3/fix_integrity/work/chain), which is a REAL byte
copy (the integrity scan refuses links inside the package).  The repository is never written.  Entry points are run the
way the guide runs them (`$PY -I <script>`, no -B: the script re-executes itself through verified_run.py).

Groups
  S  setup: throw-away re-blinded instance of the TEST registration (in scratch), preflight of a rehearsal workspace,
     recheck, derive_check -- all must pass (baseline).
  A  planted bytecode: for EVERY pinned .py of the package (24 modules) a forged __pycache__/<m>.cpython-311.pyc, both
     as a timestamp pyc (header = source mtime / size, as Python's own cache) and as an unchecked-hash pyc; payload
     writes a marker file.  Run the entry point that loads the module (else s0_preflight --recheck): must be REFUSED
     (integrity) with the marker absent.
  B  modified file: every pinned file of the package + 1 byte, one at a time -> refused (pin difference).
  C  symbolic links: a pinned module / the entry script replaced by a link to identical bytes, an extra link, a
     __pycache__ link -> refused.
  D  extra files in code directories (json.py, qiskit.py, native module, package directory hwlib/, sitecustomize.py,
     .pth, notes.txt, .DS_Store, empty __pycache__/, sourceless HWLIB.PYC, FIFO, files in secrets / protocol42 /
     probe_circuits) -> refused.
  E  workspace / analyst / instance trees: bytecode in $WS/analyst_A/__pycache__, $WS/operator/x.pyc, instance
     __pycache__ -> refused (launcher and load_config); a fresh preflight with such an instance -> refused, nothing written.
  F  launcher conditions: no -I, stage 2 started directly (no / non-empty prefix), TMPDIR inside the repository.
  G  layers without the scan (in-process unit tests of verified_run.Guard): forged pyc next to hwlib is NOT executed
     through the guard (and not with an empty pycache_prefix alone); a file changed after the guard was installed is
     refused at import (TOCTOU); an unpinned module inside the package is refused; CONTROL: plain `-I -B` import of
     hwlib DOES execute the forged pyc (the attack is real on this interpreter).
  H  positive control on the v4.2 pinned chain (mirror of w14 integrate/chain): forged hwlib pyc is executed by
     `python -I -B s0_preflight.py` (H2-c2 reproduced); the same forged pyc next to the v4.3 hwlib is refused.
Output: out/t2_tamper.json (counts, per-case verdicts; no ID, no key).
"""
import hashlib
import importlib._bootstrap_external as BE
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import time

PY = sys.executable
HERE = os.path.dirname(os.path.abspath(__file__))
FI = os.path.dirname(HERE)
R6 = os.path.dirname(os.path.dirname(FI))
PKG_REL = "w15_campaign_v4_3/fix_integrity/work/chain"
REG_REL = "w15_campaign_v4_3/fix_integrity/test_reg/campaign_v4_3_fixintegrity_TEST.json"
OLD_PKG_REL = "w14_campaign_v4_2/integrate/chain"
SCR = os.path.abspath(sys.argv[1])
MROOT = os.path.join(SCR, "mirror")
MR6 = os.path.join(MROOT, "research", "r6_m4_redesign")
MPKG = os.path.join(MR6, PKG_REL)
MREF = os.path.join(MPKG, "guide", "ref")
MARK = os.path.join(SCR, "markers")
TMP = os.path.join(SCR, "tmp")
ENV = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "TMPDIR": TMP, "OMP_NUM_THREADS": "1"}


def sha_f(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def build_mirror():
    if os.path.exists(MROOT):
        shutil.rmtree(MROOT)
    n = 0
    for dp, dn, fs in os.walk(R6, followlinks=False):
        rel = os.path.relpath(dp, R6)
        dn[:] = [d for d in dn if d != "__pycache__" and not (rel == "." and d == "verification")
                 and os.path.join(rel, d).replace("./", "") != PKG_REL]
        os.makedirs(os.path.join(MR6, rel), exist_ok=True)
        for f in fs:
            if not f.endswith((".pyc", ".pyo")):
                os.symlink(os.path.join(dp, f), os.path.join(MR6, rel, f))
                n += 1
    shutil.copytree(os.path.join(R6, PKG_REL), MPKG, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    os.makedirs(os.path.join(MROOT, "research"), exist_ok=True)
    return n


def run(cmd, timeout=600, env=None):
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=SCR, env=env or ENV, timeout=timeout)
    return r.returncode, r.stdout + r.stderr, round(time.time() - t0, 2)


def entry(script_path, *args, flags=("-I",)):
    return run([PY, *flags, script_path, *args])


def payload(marker):
    return (f"import sys as _fz\nopen({marker!r}, 'w').write('forged')\n"
            "_fz.stderr.write('FORGED-PYC-EXECUTED\\n')\n")


def forge_pyc(src_path, marker, kind="timestamp"):
    """__pycache__/<m>.cpython-311.pyc next to src_path that Python's import system accepts for the UNCHANGED source."""
    with open(src_path, "rb") as fh:
        raw = fh.read()
    src = raw.decode("utf-8")
    fut = "from __future__ import annotations\n"
    forged = src.replace(fut, fut + payload(marker), 1) if fut in src else payload(marker) + src
    code = compile(forged, src_path, "exec", dont_inherit=True)
    if kind == "timestamp":
        st = os.stat(src_path)
        data = BE._code_to_timestamp_pyc(code, int(st.st_mtime), st.st_size)
    else:
        data = BE._code_to_hash_pyc(code, importlib.util.source_hash(raw), checked=False)
    cp = os.path.join(os.path.dirname(src_path), "__pycache__",
                      os.path.basename(src_path)[:-3] + "." + sys.implementation.cache_tag + ".pyc")
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    with open(cp, "wb") as fh:
        fh.write(data)
    return cp


def clear_pycache(d):
    for dp, dn, _fs in os.walk(d):
        for x in list(dn):
            if x == "__pycache__":
                shutil.rmtree(os.path.join(dp, x))


def refused(rc, out, marker=None):
    return rc != 0 and "REFUSED (integrity)" in out and (marker is None or not os.path.exists(marker))


# ============================================================================================ S setup
def setup():
    reg = os.path.join(MR6, REG_REL)
    rsha = sha_f(reg)
    inst = os.path.join(SCR, "inst")
    rc, out, _ = entry(os.path.join(MPKG, "secrets", "reblind_v4x.py"), "prepare", "--registration", reg,
                       "--registration-sha256", rsha, "--out", inst)
    assert rc == 0, out[-2000:]
    dsha = json.load(open(os.path.join(inst, "INSTANCE.json")))["derived_sha256"]
    ws0 = os.path.join(SCR, "ws0")
    rc1, out1, t1 = entry(os.path.join(MREF, "s0_preflight.py"), "--ws", ws0, "--rehearsal", "--instance", inst,
                          "--campaign-sha256", dsha)
    rc2, out2, t2 = entry(os.path.join(MREF, "s0_preflight.py"), "--ws", ws0, "--recheck")
    rc3, out3, t3 = entry(os.path.join(MPKG, "secrets", "derive_check.py"), "--instance", inst)
    pre = json.load(open(os.path.join(ws0, "operator", "preflight.json"))) if rc1 == 0 else {}
    res = dict(registration_sha256=rsha, preflight_ok=rc1 == 0 and "PREFLIGHT OK" in out1, preflight_s=t1,
               recheck_ok=rc2 == 0 and "RECHECK OK" in out2, recheck_s=t2,
               derive_check_pass=rc3 == 0 and "PASS" in out3,
               verified_boot_recorded=bool(pre.get("verified_boot")),
               verified_boot=pre.get("verified_boot"),
               n_run_files=len((pre.get("run_files") or {}).get("sha256", {})),
               launcher_in_inventory=any(k.endswith("guide/ref/verified_run.py") for k in
                                         (pre.get("run_files") or {}).get("sha256", {})))
    if not res["preflight_ok"]:
        res["preflight_out"] = out1[-1500:]
    return res, inst, dsha, ws0


def baseline_ok(ws0):
    rc, out, _ = entry(os.path.join(MREF, "s0_preflight.py"), "--ws", ws0, "--recheck")
    return rc == 0 and "RECHECK OK" in out


# ============================================================================================ A planted bytecode
def natural_entry(mod, ws0, inst):
    """The entry point that imports / executes this module in a real run (boot refuses before any of it)."""
    s0 = (os.path.join(MREF, "s0_preflight.py"), ["--ws", ws0, "--recheck"])
    return {"s4b_prepare": (os.path.join(MREF, "s3c_calib.py"), ["--ws", ws0, "build"]),
            "reblind_v4x": (os.path.join(MPKG, "secrets", "derive_check.py"), ["--instance", inst]),
            "derive_check": (os.path.join(MPKG, "secrets", "derive_check.py"), ["--instance", inst]),
            "stub_runtime_src": (os.path.join(MREF, "rehearsal_v42.py"),
                                 ["--base", os.path.join(SCR, "rh_unused"), "--registration",
                                  os.path.join(MR6, REG_REL), "--registration-sha256",
                                  sha_f(os.path.join(MR6, REG_REL)), "--instance", inst, "--out",
                                  os.path.join(SCR, "rh_unused.json")]),
            "s4g_referee": (os.path.join(MREF, "s4g_referee.py"), ["--ws", ws0, "final"]),
            "referee_v42": (os.path.join(MREF, "s4g_referee.py"), ["--ws", ws0, "final"]),
            "budget_v42": (os.path.join(MREF, "s4d_submit.py"), ["--ws", ws0, "plan"]),
            }.get(mod, s0)


def group_a(ws0, inst):
    mods = sorted(os.path.relpath(os.path.join(dp, f), MPKG) for dp, _dn, fs in os.walk(MPKG) for f in fs
                  if f.endswith(".py") and not os.path.relpath(dp, MPKG).startswith("draft"))
    rows = []
    for rel in mods:
        for kind in ("timestamp", "unchecked-hash"):
            m = os.path.join(MARK, f"A_{rel.replace('/', '_')}_{kind}")
            cp = forge_pyc(os.path.join(MPKG, rel), m, kind)
            mod = os.path.basename(rel)[:-3]
            script, args = natural_entry(mod, ws0, inst)
            try:
                rc, out, sec = entry(script, *args)
            finally:
                shutil.rmtree(os.path.dirname(cp))
            rows.append(dict(module=rel, kind=kind, entry=os.path.basename(script), exit=rc,
                             refused=refused(rc, out, m), forged_executed=os.path.exists(m),
                             reason=next((ln for ln in out.splitlines() if "REFUSED" in ln), "")[:160], sec=sec))
    return dict(n=len(rows), n_refused=sum(r["refused"] for r in rows),
                n_forged_executed=sum(r["forged_executed"] for r in rows), baseline_after=baseline_ok(ws0),
                rows=rows)


# ============================================================================================ B modified files
def group_b(ws0, inst):
    files = sorted(os.path.relpath(os.path.join(dp, f), MPKG) for dp, _dn, fs in os.walk(MPKG) for f in fs
                   if not os.path.relpath(dp, MPKG).startswith("draft"))
    reg = os.path.join(MR6, REG_REL)
    rsha = sha_f(reg)
    direct_entries = {
        "guide/ref/api_smoke.py": ("--ws", ws0),
        "guide/ref/rehearsal_v42.py": ("--registration", reg, "--registration-sha256", rsha),
        "guide/ref/s0_preflight.py": ("--ws", ws0, "--recheck"),
        "guide/ref/s2_backend.py": ("--ws", ws0),
        "guide/ref/s3_probe.py": ("--ws", ws0),
        "guide/ref/s3c_calib.py": ("--ws", ws0),
        "guide/ref/s4a_layout.py": ("--ws", ws0),
        "guide/ref/s4b_prepare.py": ("--ws", ws0),
        "guide/ref/s4c_audit.py": ("--ws", ws0),
        "guide/ref/s4d_submit.py": ("--ws", ws0),
        "guide/ref/s4e_fetch.py": ("--ws", ws0),
        "guide/ref/s4f_analyst.py": ("--ws", ws0),
        "guide/ref/s4g_referee.py": ("--ws", ws0),
        "guide/ref/s4p_order.py": ("--ws", ws0),
        "guide/ref/s5_publish.py": ("--ws", ws0),
        "guide/ref/s6_package.py": ("--ws", ws0),
        "secrets/derive_check.py": ("--instance", inst),
        "secrets/reblind_v4x.py": ("--instance", inst),
    }
    rows = []
    for rel in files:
        p = os.path.join(MPKG, rel)
        raw = open(p, "rb").read()
        st = os.stat(p)
        with open(p, "ab") as fh:
            fh.write(b"\n# tamper\n" if rel.endswith(".py") else b"\n")
        try:
            rc, out, _ = entry(os.path.join(MREF, "s0_preflight.py"), "--ws", ws0, "--recheck")
            if rel in direct_entries:                                        # the modified entry script itself, run directly
                direct_rc, dout, _ = entry(p, *direct_entries[rel]) if rel != "guide/ref/s0_preflight.py" else (rc, out, 0)
                direct_ok = refused(direct_rc, dout)
            else:
                direct_ok = None
        finally:
            with open(p, "wb") as fh:
                fh.write(raw)
            os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        rows.append(dict(file=rel, refused=refused(rc, out), pin_reason="differs from its registration pin" in out,
                         modified_script_run_directly_refused=direct_ok))
    return dict(n=len(rows), n_refused=sum(r["refused"] for r in rows),
                n_direct=sum(1 for r in rows if r["modified_script_run_directly_refused"] is not None),
                n_direct_refused=sum(1 for r in rows if r["modified_script_run_directly_refused"]),
                baseline_after=baseline_ok(ws0), rows=rows)


# ============================================================================================ C symlinks
def group_c(ws0):
    rows = []
    elsewhere = os.path.join(SCR, "elsewhere")
    os.makedirs(elsewhere, exist_ok=True)

    def case(name, do, undo):
        do()
        try:
            rc, out, _ = entry(os.path.join(MREF, "s0_preflight.py"), "--ws", ws0, "--recheck")
            rc2, out2, _ = entry(os.path.join(MREF, "s5_publish.py"), "--ws", ws0, "list")
        finally:
            undo()
        rows.append(dict(case=name, refused=refused(rc, out) and refused(rc2, out2),
                         reason=next((ln for ln in out.splitlines() if "REFUSED" in ln), "")[:200]))

    for rel in ("guide/ref/hwlib.py", "guide/ref/s0_preflight.py", "protocol42/referee_v42.py",
                "secrets/reblind_v4x.py", "guide/ref/verified_run.py"):
        p = os.path.join(MPKG, rel)
        q = os.path.join(elsewhere, rel.replace("/", "_"))

        def do(p=p, q=q):
            shutil.copy2(p, q)
            os.rename(p, p + ".orig")
            os.symlink(q, p)

        def undo(p=p):
            os.remove(p)
            os.rename(p + ".orig", p)
        case(f"pinned file replaced by a link to identical bytes: {rel}", do, undo)
    x = os.path.join(MREF, "extra_link.py")
    case("extra link in guide/ref", lambda: os.symlink(os.path.join(MREF, "hwlib.py"), x), lambda: os.remove(x))
    pc = os.path.join(MREF, "__pycache__")
    tgt = os.path.join(elsewhere, "pyc_dir")
    os.makedirs(tgt, exist_ok=True)
    case("__pycache__ as a link to a directory elsewhere", lambda: os.symlink(tgt, pc), lambda: os.remove(pc))
    return dict(n=len(rows), n_refused=sum(r["refused"] for r in rows), baseline_after=baseline_ok(ws0), rows=rows)


# ============================================================================================ D extra files
def group_d(ws0):
    rows = []

    def case(name, path, kind="file", content=b"x = 1\n"):
        if kind == "dir":
            os.makedirs(path)
        elif kind == "pkgdir":
            os.makedirs(path)
            with open(os.path.join(path, "__init__.py"), "wb") as fh:
                fh.write(content)
        elif kind == "fifo":
            os.mkfifo(path)
        else:
            with open(path, "wb") as fh:
                fh.write(content)
        try:
            rc, out, _ = entry(os.path.join(MREF, "s0_preflight.py"), "--ws", ws0, "--recheck")
        finally:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
        rows.append(dict(case=name, refused=refused(rc, out),
                         reason=next((ln for ln in out.splitlines() if "REFUSED" in ln), "")[:200]))

    S, P42, PC = os.path.join(MPKG, "secrets"), os.path.join(MPKG, "protocol42"), \
        os.path.join(MPKG, "guide", "probe_circuits")
    case("guide/ref/json.py (stdlib shadow)", os.path.join(MREF, "json.py"))
    case("guide/ref/qiskit.py (library shadow)", os.path.join(MREF, "qiskit.py"))
    case("guide/ref/hwlib.cpython-311-darwin.so (native module first in the finder order)",
         os.path.join(MREF, "hwlib.cpython-311-darwin.so"), content=b"\x00not-a-real-so")
    case("guide/ref/hwlib/ package directory (found before hwlib.py)", os.path.join(MREF, "hwlib"), kind="pkgdir")
    case("guide/ref/sitecustomize.py", os.path.join(MREF, "sitecustomize.py"))
    case("guide/ref/evil.pth", os.path.join(MREF, "evil.pth"), content=b"import os\n")
    case("guide/ref/notes.txt", os.path.join(MREF, "notes.txt"))
    case("guide/ref/.DS_Store", os.path.join(MREF, ".DS_Store"))
    case("guide/ref/__pycache__/ (empty)", os.path.join(MREF, "__pycache__"), kind="dir")
    case("guide/ref/HWLIB.PYC (sourceless, upper case)", os.path.join(MREF, "HWLIB.PYC"))
    case("guide/ref/fifo (special file)", os.path.join(MREF, "fifo_x"), kind="fifo")
    case("secrets/json.py", os.path.join(S, "json.py"))
    case("secrets/reblind_v4x.pyc (legacy sourceless)", os.path.join(S, "reblind_v4x.pyc"))
    case("protocol42/x.py", os.path.join(P42, "x.py"))
    case("protocol42/__pycache__/ (empty, as left in w14)", os.path.join(P42, "__pycache__"), kind="dir")
    case("guide/probe_circuits/extra.qasm", os.path.join(PC, "extra.qasm"))
    case("draft/__pycache__/x.pyc (non-code directory: bytecode refused anywhere)",
         os.path.join(MPKG, "draft", "__pycache__"), kind="dir")
    return dict(n=len(rows), n_refused=sum(r["refused"] for r in rows), baseline_after=baseline_ok(ws0), rows=rows)


# ============================================================================================ E workspace / instance
def group_e(ws0, inst, dsha):
    rows = []

    def case(name, path, kind="file", rm_tree=None):
        if kind == "dir":
            os.makedirs(path)
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(b"\x00")
        try:
            rc, out, _ = entry(os.path.join(MREF, "s0_preflight.py"), "--ws", ws0, "--recheck")
            # load_config alone (no launcher scan): in-process hwlib of the mirror
            code = ("import sys; sys.path.insert(0, %r); import hwlib as H\ntry:\n H.load_config(%r)\n print('LOADED')\n"
                    "except SystemExit as e:\n print(e)") % (MREF, ws0)
            r = subprocess.run([PY, "-I", "-B", "-c", code], capture_output=True, text=True, env=ENV, cwd=SCR)
            lc_ref = "REFUSED (integrity)" in r.stdout
        finally:
            target = rm_tree or path
            if os.path.isdir(target):
                shutil.rmtree(target)
            elif os.path.lexists(target):
                os.remove(target)
        rows.append(dict(case=name, launcher_refused=refused(rc, out), load_config_refused=lc_ref,
                         reason=next((ln for ln in out.splitlines() if "REFUSED" in ln), "")[:200]))
    case("$WS/analyst_A/__pycache__/kfg_v41.cpython-311.pyc",
         os.path.join(ws0, "analyst_A", "__pycache__", "kfg_v41.cpython-311.pyc"),
         rm_tree=os.path.join(ws0, "analyst_A"))
    case("$WS/operator/x.pyc", os.path.join(ws0, "operator", "x.pyc"))
    case("$WS/__pycache__/ (empty)", os.path.join(ws0, "__pycache__"), kind="dir")
    case("instance operator/__pycache__/", os.path.join(inst, "operator", "__pycache__"), kind="dir")
    # fresh preflight with an instance that holds bytecode: refused, nothing written
    pc = os.path.join(inst, "public", "__pycache__")
    os.makedirs(pc)
    ws1 = os.path.join(SCR, "ws_fresh_e")
    try:
        rc, out, _ = entry(os.path.join(MREF, "s0_preflight.py"), "--ws", ws1, "--rehearsal", "--instance", inst,
                           "--campaign-sha256", dsha)
    finally:
        shutil.rmtree(pc)
    rows.append(dict(case="fresh preflight, instance public/__pycache__", launcher_refused=refused(rc, out),
                     nothing_written=not os.path.exists(os.path.join(ws1, "run_config.json"))))
    return dict(n=len(rows), n_refused=sum(r["launcher_refused"] for r in rows),
                n_load_config_refused=sum(1 for r in rows if r.get("load_config_refused")),
                baseline_after=baseline_ok(ws0), rows=rows)


# ============================================================================================ F launcher conditions
def group_f(ws0):
    L = os.path.join(MREF, "verified_run.py")
    rows = []
    rc, out, _ = run([PY, L, "s0_preflight.py", "--ws", ws0, "--recheck"])
    rows.append(dict(case="launcher without -I", refused=refused(rc, out)))
    rc, out, _ = run([PY, "-I", "-B", L, "--r6-stage2", os.path.join(SCR, "nope"), "s0_preflight.py", "--ws", ws0,
                      "--recheck"])
    rows.append(dict(case="stage 2 started directly, no pycache_prefix", refused=refused(rc, out)))
    full = os.path.join(SCR, "pfx_full")
    os.makedirs(full, exist_ok=True)
    os.chmod(full, 0o700)
    open(os.path.join(full, "planted.pyc"), "wb").write(b"\x00")
    rc, out, _ = run([PY, "-I", "-B", "-X", "pycache_prefix=" + full, L, "--r6-stage2", full, "s0_preflight.py",
                      "--ws", ws0, "--recheck"])
    rows.append(dict(case="stage 2 with a NON-EMPTY pycache_prefix", refused=refused(rc, out)))
    rc, out, _ = run([PY, "-I", "s0_preflight.py"], env=dict(ENV))
    rows.append(dict(case="(sanity) relative script path outside ref", refused=rc != 0))
    env = dict(ENV, TMPDIR=os.path.join(MR6, "tmp_inside"))
    rc, out, _ = run([PY, "-I", L, "s0_preflight.py", "--ws", ws0, "--recheck"], env=env)
    rows.append(dict(case="TMPDIR inside the research repository", refused=refused(rc, out)))
    rc, out, _ = run([PY, "-I", L, "--registration", os.path.join(MR6, REG_REL), "--registration-sha256", "0" * 64,
                      "s0_preflight.py", "--ws", ws0, "--recheck"])
    rows.append(dict(case="wrong registration sha256", refused=refused(rc, out)))
    reg2 = os.path.join(SCR, "reg_other_package.json")
    c = json.load(open(os.path.join(MR6, REG_REL)))
    c["operator_chain"]["package"] = OLD_PKG_REL
    open(reg2, "w").write(json.dumps(c))
    rc, out, _ = run([PY, "-I", L, "--registration", reg2, "--registration-sha256", sha_f(reg2), "s0_preflight.py",
                      "--ws", ws0, "--recheck"])
    rows.append(dict(case="registration of another package", refused=refused(rc, out)))
    rc, out, _ = run([PY, "-I", L, "--registration", os.path.join(MR6, REG_REL), "--registration-sha256",
                      sha_f(os.path.join(MR6, REG_REL)), os.path.join(MPKG, "draft", "c8_chain_fragment.py")])
    rows.append(dict(case="unpinned script (draft/)", refused=refused(rc, out)))
    rc, out, _ = entry(os.path.join(MREF, "s0_preflight.py"), "--ws", ws0, "--recheck")
    rows.append(dict(case="(control) guide-style `$PY -I s0_preflight.py --recheck` passes", refused=False,
                     ok=rc == 0 and "RECHECK OK" in out))
    left = [d for d in os.listdir(TMP) if d.startswith("r6_pyc_")]
    return dict(n=len(rows), n_refused=sum(r["refused"] for r in rows), rows=rows,
                temp_dirs_left=len(left))


# ============================================================================================ G guard layers
G_CODE = r'''
import importlib.util, json, os, sys, hashlib
MREF, MARKER, mode = sys.argv[1], sys.argv[2], sys.argv[3]
out = {}
if mode in ("guard", "toctou", "unpinned"):
    raw = open(os.path.join(MREF, "verified_run.py"), "rb").read()
    spec = importlib.util.spec_from_file_location("vr_unit", os.path.join(MREF, "verified_run.py"))
    VR = importlib.util.module_from_spec(spec)
    exec(compile(raw, spec.origin, "exec"), VR.__dict__)
    hp = os.path.join(MREF, "hwlib.py")
    pin = hashlib.sha256(open(hp, "rb").read()).hexdigest()
    sys.meta_path.insert(0, VR.Guard({"hwlib": (hp, pin)}, [os.path.dirname(os.path.dirname(MREF))]))
    if mode == "toctou":
        open(hp, "ab").write(b"\n# changed after the guard was installed\n")
sys.path.insert(0, MREF)
try:
    if mode == "unpinned":
        import extra_mod
        out["imported"] = True
    else:
        import hwlib
        out["imported"] = True
        out["file"] = hwlib.__file__
except ImportError as e:
    out["imported"] = False
    out["error"] = str(e)[:200]
out["forged_executed"] = os.path.exists(MARKER)
out["flags"] = dict(isolated=sys.flags.isolated, B=sys.flags.dont_write_bytecode, prefix=sys.pycache_prefix)
print(json.dumps(out))
'''


def group_g():
    rows = []
    gpy = os.path.join(SCR, "g_unit.py")
    open(gpy, "w").write(G_CODE)
    hp = os.path.join(MREF, "hwlib.py")
    hraw = open(hp, "rb").read()
    hst = os.stat(hp)

    def one(name, mode, flags, expect_exec, expect_import):
        m = os.path.join(MARK, f"G_{name}")
        cp = forge_pyc(hp, m) if mode != "unpinned" else None
        if mode == "unpinned":
            open(os.path.join(MREF, "extra_mod.py"), "w").write("X = 1\n")
        pfx = None
        if "prefix" in flags:
            pfx = os.path.join(SCR, f"pfx_{name}")
            os.makedirs(pfx)
        fl = ["-I", "-B"] + (["-X", "pycache_prefix=" + pfx] if pfx else [])
        try:
            r = subprocess.run([PY, *fl, gpy, MREF, m, mode], capture_output=True, text=True, env=ENV, cwd=SCR)
            try:
                res = json.loads(r.stdout.strip().splitlines()[-1])
            except Exception:
                res = dict(error=(r.stdout + r.stderr)[-400:])
        finally:
            if cp:
                shutil.rmtree(os.path.dirname(cp))
            if mode == "unpinned":
                os.remove(os.path.join(MREF, "extra_mod.py"))
            if mode == "toctou":
                open(hp, "wb").write(hraw)
                os.utime(hp, ns=(hst.st_atime_ns, hst.st_mtime_ns))
            if pfx:
                shutil.rmtree(pfx)
        ok = res.get("forged_executed") == expect_exec and res.get("imported") == expect_import
        rows.append(dict(case=name, mode=mode, flags=fl[:2] + (["-X pycache_prefix=<empty>"] if pfx else []),
                         expected_forged_executed=expect_exec, expected_imported=expect_import, result=res, ok=ok))
    one("CONTROL_plain_import_executes_forged_pyc", "plain", (), True, True)
    one("prefix_only_ignores_forged_pyc", "plain", ("prefix",), False, True)
    one("guard_ignores_forged_pyc", "guard", (), False, True)
    one("guard_and_prefix_ignore_forged_pyc", "guard", ("prefix",), False, True)
    one("guard_refuses_file_changed_after_install", "toctou", ("prefix",), False, False)
    one("guard_refuses_unpinned_module_inside_package", "unpinned", ("prefix",), False, False)
    return dict(n=len(rows), n_ok=sum(r["ok"] for r in rows), rows=rows)


# ============================================================================================ H positive control (v4.2)
def group_h():
    old_ref = os.path.join(MR6, OLD_PKG_REL, "guide", "ref")
    rows = []
    for label, ref in (("v4.2 pinned chain (w14 integrate)", old_ref), ("v4.3 fix (this work copy)", MREF)):
        m = os.path.join(MARK, "H_" + label.split()[0])
        cp = forge_pyc(os.path.join(ref, "hwlib.py"), m)
        try:
            rc, out, _ = run([PY, "-I", "-B", os.path.join(ref, "s0_preflight.py"), "--ws",
                              os.path.join(SCR, "nonexistent_ws"), "--recheck"])
        finally:
            shutil.rmtree(os.path.dirname(cp))
        rows.append(dict(chain=label, flags="-I -B", forged_hwlib_pyc_executed=os.path.exists(m),
                         refused_integrity="REFUSED (integrity)" in out, exit=rc))
    return dict(rows=rows, reproduces_H2_c2=rows[0]["forged_hwlib_pyc_executed"],
                fixed=not rows[1]["forged_hwlib_pyc_executed"] and rows[1]["refused_integrity"])


# ============================================================================================ I load-time & C3 extras
def group_i(ws0):
    rows = []
    # 1. protocol42 modules (budget_v42, referee_v42) hash-checked AT LOAD (TOCTOU + forged pyc ignored)
    for key, rel in (("budget_v42", "protocol42/budget_v42.py"), ("referee_v42", "protocol42/referee_v42.py")):
        p = os.path.join(MPKG, rel)
        raw = open(p, "rb").read()
        st = os.stat(p)
        m = os.path.join(MARK, f"I_pyc_{key}")
        cp = forge_pyc(p, m)
        try:
            code = ("import sys; sys.path.insert(0, %r); import hwlib as H\n"
                    "cfg = H.load_config(%r, verify=False); camp, _, _ = H.load_campaign(cfg)\n"
                    "mod = H.load_module(cfg, camp, %r, %r)\nprint('OK', mod.FORMAT)\n") % (MREF, ws0, key, ws0)
            r = subprocess.run([PY, "-I", "-B", "-c", code], capture_output=True, text=True, env=ENV, cwd=SCR)
            ok_pyc = r.returncode == 0 and "OK " in r.stdout and not os.path.exists(m)
        finally:
            shutil.rmtree(os.path.dirname(cp))
        with open(p, "ab") as fh:
            fh.write(b"\n# toctou\n")
        try:
            r2 = subprocess.run([PY, "-I", "-B", "-c", code], capture_output=True, text=True, env=ENV, cwd=SCR)
            ok_tamper = r2.returncode != 0 and "REFUSED" in (r2.stdout + r2.stderr)
        finally:
            with open(p, "wb") as fh:
                fh.write(raw)
            os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        rows.append(dict(case=f"protocol42/{key} at-load verify (forged pyc ignored + TOCTOU refused)",
                         ok=ok_pyc and ok_tamper, pyc_ignored=ok_pyc, toctou_refused=ok_tamper))
    # 2. hwlib.circuit_bound_keys checks REBLIND_V4X_RULE.json pin at use (H1H2 finding 5)
    rp = os.path.join(MPKG, "secrets", "REBLIND_V4X_RULE.json")
    rraw = open(rp, "rb").read()
    rst = os.stat(rp)
    with open(rp, "ab") as fh:
        fh.write(b"\n")
    try:
        code = ("import sys; sys.path.insert(0, %r); import hwlib as H\n"
                "cfg = H.load_config(%r, verify=False); camp, _, _ = H.load_campaign(cfg)\n"
                "H.circuit_bound_keys(cfg, camp, [])\n") % (MREF, ws0)
        r = subprocess.run([PY, "-I", "-B", "-c", code], capture_output=True, text=True, env=ENV, cwd=SCR)
        ok_rule = r.returncode != 0 and "REFUSED (integrity)" in (r.stdout + r.stderr)
    finally:
        with open(rp, "wb") as fh:
            fh.write(rraw)
        os.utime(rp, ns=(rst.st_atime_ns, rst.st_mtime_ns))
    rows.append(dict(case="circuit_bound_keys refuses tampered REBLIND_V4X_RULE.json at use (H1H2-5)", ok=ok_rule))
    # 3. s4f_analyst K25 (tampered prepared command refused by run & pack) and K26 (record refuses failing analyst_A/)
    shots_p = os.path.join(ws0, "handoff", "shots_A.json")
    shots_sha_p = os.path.join(ws0, "publish", "shots_A.sha256")
    prep_p = os.path.join(ws0, "operator", "analyst_A_prepared.json")
    adir = os.path.join(ws0, "analyst_A")
    os.makedirs(os.path.dirname(shots_p), exist_ok=True)
    os.makedirs(os.path.dirname(shots_sha_p), exist_ok=True)
    open(shots_p, "wb").write(b"{}\n")
    open(shots_sha_p, "w").write(f"{sha_f(shots_p)}  shots_A.json\n")
    fake_dec = os.path.join(SCR, "fake_dec_A.json")
    fake_kfg = os.path.join(SCR, "fake_kfg_A.json")
    open(fake_dec, "w").write(json.dumps(dict(job="A", commitment_sha256="1" * 64)))
    open(fake_kfg, "w").write(json.dumps(dict(job="A", decode_commitment_sha256="1" * 64, commitment_sha256="2" * 64)))
    try:
        rc_p, out_p, _ = entry(os.path.join(MREF, "s4f_analyst.py"), "--ws", ws0, "prepare", "--job", "A")
        assert rc_p == 0, out_p[-400:]
        # K25: tamper prepared command -> run and pack both refuse
        pj = json.load(open(prep_p))
        orig_cmd = list(pj["command"])
        pj["command"] = ["python", "-I", "-B", "/tmp/evil.py"]
        open(prep_p, "w").write(json.dumps(pj))
        rc_r, out_r, _ = entry(os.path.join(MREF, "s4f_analyst.py"), "--ws", ws0, "run", "--job", "A")
        rc_k, out_k, _ = entry(os.path.join(MREF, "s4f_analyst.py"), "--ws", ws0, "pack", "--job", "A")
        pj["command"] = orig_cmd
        open(prep_p, "w").write(json.dumps(pj))
        rows.append(dict(case="s4f_analyst K25: tampered prepared command refused by run & pack",
                         ok=(rc_r != 0 and "REFUSED" in out_r and rc_k != 0 and "REFUSED" in out_k)))
        # K26: plant extra file in analyst_A/out -> record refuses
        os.makedirs(os.path.join(adir, "out"), exist_ok=True)
        open(os.path.join(adir, "out", "extra.txt"), "w").write("x")
        rc_rec, out_rec, _ = entry(os.path.join(MREF, "s4f_analyst.py"), "--ws", ws0, "record", "--job", "A",
                                   "--decode", fake_dec, "--kfg", fake_kfg)
        rows.append(dict(case="s4f_analyst K26: record refuses when analyst_A fails C3",
                         ok=(rc_rec != 0 and "REFUSED (C3, before record)" in out_rec)))
    finally:
        for fp in (shots_p, shots_sha_p, prep_p, fake_dec, fake_kfg):
            if os.path.exists(fp):
                os.remove(fp)
        if os.path.isdir(adir):
            shutil.rmtree(adir)
    return dict(n=len(rows), n_ok=sum(r["ok"] for r in rows), baseline_after=baseline_ok(ws0), rows=rows)


def main():
    t0 = time.time()
    for d in (MARK, TMP):
        os.makedirs(d, exist_ok=True)
    reg_sha0 = sha_f(os.path.join(R6, "w14_campaign_v4_2", "campaign_v4_2.json"))
    n_links = build_mirror()
    pkg_sha0 = {os.path.relpath(os.path.join(dp, f), MPKG): sha_f(os.path.join(dp, f))
                for dp, _dn, fs in os.walk(MPKG) for f in fs}
    res = dict(format="fix-integrity-t2/1", mirror_links=n_links, frozen_v4_2_sha256_start=reg_sha0)
    res["S_setup"], inst, dsha, ws0 = setup()
    assert res["S_setup"]["preflight_ok"] and res["S_setup"]["recheck_ok"], res["S_setup"]
    res["A_planted_bytecode"] = group_a(ws0, inst)
    res["B_modified_files"] = group_b(ws0, inst)
    res["C_symlinks"] = group_c(ws0)
    res["D_extra_files"] = group_d(ws0)
    res["E_workspace_instance"] = group_e(ws0, inst, dsha)
    res["F_launcher_conditions"] = group_f(ws0)
    res["G_guard_layers"] = group_g()
    res["H_positive_control"] = group_h()
    res["I_load_and_c3_extras"] = group_i(ws0)
    pkg_sha1 = {os.path.relpath(os.path.join(dp, f), MPKG): sha_f(os.path.join(dp, f))
                for dp, _dn, fs in os.walk(MPKG) for f in fs}
    res["mirror_package_restored"] = pkg_sha0 == pkg_sha1
    res["repository_package_untouched"] = all(
        sha_f(os.path.join(R6, PKG_REL, k)) == v for k, v in pkg_sha0.items())
    res["frozen_v4_2_sha256_end"] = sha_f(os.path.join(R6, "w14_campaign_v4_2", "campaign_v4_2.json"))
    res["pycache_in_repo_package"] = [os.path.relpath(os.path.join(dp, d), R6) for dp, dn, _ in
                                      os.walk(os.path.join(R6, "w15_campaign_v4_3", "fix_integrity")) for d in dn
                                      if d == "__pycache__"]
    A, B, C, D, E, F, G, I = (res[k] for k in ("A_planted_bytecode", "B_modified_files", "C_symlinks", "D_extra_files",
                                                "E_workspace_instance", "F_launcher_conditions", "G_guard_layers",
                                                "I_load_and_c3_extras"))
    res["summary"] = dict(
        A=f"{A['n_refused']}/{A['n']} refused, forged executed {A['n_forged_executed']}",
        B=f"{B['n_refused']}/{B['n']} refused; modified script run directly {B['n_direct_refused']}/{B['n_direct']}",
        C=f"{C['n_refused']}/{C['n']} refused", D=f"{D['n_refused']}/{D['n']} refused",
        E=f"{E['n_refused']}/{E['n']} refused (launcher), load_config {E['n_load_config_refused']}/{E['n'] - 1}",
        F=f"{F['n_refused']}/{F['n'] - 1} refused + control ok {F['rows'][-1].get('ok')}; temp dirs left "
          f"{F['temp_dirs_left']}",
        G=f"{G['n_ok']}/{G['n']} as expected", H=res["H_positive_control"],
        I=f"{I['n_ok']}/{I['n']} as expected")
    res["all_ok"] = bool(
        A["n_refused"] == A["n"] and A["n_forged_executed"] == 0 and A["baseline_after"] and
        B["n_refused"] == B["n"] and B["n_direct_refused"] == B["n_direct"] and B["baseline_after"] and
        C["n_refused"] == C["n"] and C["baseline_after"] and D["n_refused"] == D["n"] and D["baseline_after"] and
        E["n_refused"] == E["n"] and E["n_load_config_refused"] == E["n"] - 1 and E["baseline_after"] and
        F["n_refused"] == F["n"] - 1 and F["rows"][-1].get("ok") and F["temp_dirs_left"] == 0 and
        G["n_ok"] == G["n"] and res["H_positive_control"]["reproduces_H2_c2"] and res["H_positive_control"]["fixed"]
        and I["n_ok"] == I["n"] and I["baseline_after"]
        and res["mirror_package_restored"] and res["repository_package_untouched"] and
        res["frozen_v4_2_sha256_end"] == reg_sha0 and not res["pycache_in_repo_package"])
    res["seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(FI, "out", "t2_tamper.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(dict(summary=res["summary"], all_ok=res["all_ok"], seconds=res["seconds"]), indent=1))
    return 0 if res["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
