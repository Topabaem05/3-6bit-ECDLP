"""v6_hashload.py -- H2 (c): hash checks at load on the decision path (chain R, referee wrapper, hardened audit, every
pinned module), by MUTATION on the scratch mirror (v6_mirror.py).  The repository is never written.

A  step-start re-hash: every repository run file of the preflight inventory is mutated (one byte appended) one at a time;
   `s0_preflight.py --recheck` (the same load_config(verify=True) every later step calls first) must REFUSE; a FRESH
   preflight on the mutated tree must REFUSE (registration pin, integrate fix F1).  The three instance run files
   (analyst view, allow-list, operator manifest) are mutated in a copy of the instance (recheck must refuse).
B  load-time (after the step-start check passed; TOCTOU): in-process, the mirror's hwlib is used to load the config, then
   each pinned module file is mutated and hwlib.load_module must REFUSE; each hardened-audit file is mutated and
   hwlib.load_hardened must REFUSE; the dependencies the referee wrapper loads itself (referee_v41, analyst, prereg,
   analyst view, rule_v42_extras) and those referee_v41 loads (w11 referee_v4, w10 referee, kfg, pub_order) are mutated
   and referee_v42.Ctx42(...) must fail.
C  bytecode: a FORGED __pycache__/*.pyc (timestamp header = the unchanged source's mtime / size) next to
   (i) hwlib.py (imported by every chain R script with a plain `import hwlib`) and (ii) referee_v42.py (executed by
   hwlib.load_module from verified bytes).  Is the forged code executed while the re-hash says OK?
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import marshal  # noqa: F401

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402
import v6_mirror as M  # noqa: E402

PY = sys.executable
MR6 = M.MR6
REF = os.path.join(MR6, "w14_campaign_v4_2/integrate/chain/guide/ref")
WS = os.path.join(V.SCR, "ws_base")
INST = os.path.join(V.SCR, "inst1")


def run(args, cwd=V.SCR):
    r = subprocess.run([PY, "-I", "-B", *args], capture_output=True, text=True, cwd=cwd,
                       env={"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp")})
    return r.returncode, (r.stdout + r.stderr)


def mutate(rel):
    p = os.path.join(MR6, rel)
    assert os.path.islink(p), rel
    src = os.readlink(p)
    b = V.read_bytes(src)
    os.remove(p)
    add = b"\n# v6 mutation\n" if rel.endswith(".py") else b"\n"
    with open(p, "wb") as fh:
        fh.write(b + add)
    return src


def restore(rel, src):
    p = os.path.join(MR6, rel)
    os.remove(p)
    os.symlink(src, p)


def part_a():
    pre = V.load_json(os.path.join(WS, "operator", "preflight.json"))
    inv = pre["run_files"]["sha256"]
    rels = sorted(k for k in inv if not k.startswith("WS:") and not os.path.isabs(k))
    absf = sorted(k for k in inv if os.path.isabs(k))
    rc0, out0 = run([os.path.join(REF, "s0_preflight.py"), "--ws", WS, "--recheck"])
    rows = []
    for rel in rels:
        src = mutate(rel)
        try:
            rc, out = run([os.path.join(REF, "s0_preflight.py"), "--ws", WS, "--recheck"])
            refused_recheck = rc != 0 and "REFUSED" in out
            ws2 = os.path.join(V.SCR, "ws_fresh_mut")
            if os.path.exists(ws2):
                shutil.rmtree(ws2)
            rc2, out2 = run([os.path.join(REF, "s0_preflight.py"), "--ws", ws2, "--rehearsal", "--instance", INST,
                             "--campaign-sha256", V.load_json(os.path.join(INST, "INSTANCE.json"))["derived_sha256"]])
            refused_fresh = rc2 != 0 and ("REFUSED" in out2) and not os.path.exists(os.path.join(ws2, "run_config.json"))
        finally:
            restore(rel, src)
        rows.append(dict(file=rel, recheck_refused=refused_recheck, fresh_preflight_refused=refused_fresh,
                         fresh_msg=[ln.strip() for ln in out2.splitlines() if ln.strip().startswith("-")][:2]))
    # instance run files: a copy of the instance + its own workspace
    inst2 = os.path.join(V.SCR, "inst1_mutcopy")
    if os.path.exists(inst2):
        shutil.rmtree(inst2)
    shutil.copytree(INST, inst2)
    ws3 = os.path.join(V.SCR, "ws_inst_mut")
    if os.path.exists(ws3):
        shutil.rmtree(ws3)
    rc3, out3 = run([os.path.join(REF, "s0_preflight.py"), "--ws", ws3, "--rehearsal", "--instance", inst2,
                     "--campaign-sha256", V.load_json(os.path.join(inst2, "INSTANCE.json"))["derived_sha256"]])
    inst_rows = []
    for a in absf:
        rel_in = os.path.relpath(a, INST)
        p = os.path.join(inst2, rel_in)
        b = V.read_bytes(p)
        os.chmod(p, 0o600)
        with open(p, "wb") as fh:
            fh.write(b + b"\n")
        rc, out = run([os.path.join(REF, "s0_preflight.py"), "--ws", ws3, "--recheck"])
        with open(p, "wb") as fh:
            fh.write(b)
        inst_rows.append(dict(file="INSTANCE:" + rel_in, recheck_refused=rc != 0 and "REFUSED" in out))
    rc4, _ = run([os.path.join(REF, "s0_preflight.py"), "--ws", ws3, "--recheck"])
    return dict(baseline_recheck_ok=rc0 == 0, n_repo_run_files=len(rels),
                n_recheck_refused=sum(r["recheck_refused"] for r in rows),
                n_fresh_preflight_refused=sum(r["fresh_preflight_refused"] for r in rows),
                not_refused=[r["file"] for r in rows if not (r["recheck_refused"] and r["fresh_preflight_refused"])],
                instance_ws_preflight_ok=rc3 == 0, n_instance_run_files=len(absf),
                n_instance_recheck_refused=sum(r["recheck_refused"] for r in inst_rows),
                instance_ws_recheck_ok_after_restore=rc4 == 0, rows=rows, instance_rows=inst_rows)


def load_mirror_hwlib():
    p = os.path.join(REF, "hwlib.py")
    spec = importlib.util.spec_from_file_location("mirror_hwlib", p)
    H = importlib.util.module_from_spec(spec)
    sys.modules["mirror_hwlib"] = H
    spec.loader.exec_module(H)
    return H


def part_b():
    H = load_mirror_hwlib()
    cfg = H.load_config(WS, verify=True)
    campaign, csha, _ = H.load_campaign(cfg)
    rows = []
    # B1 every module key
    for key, rel in sorted(cfg["modules"].items()):
        src = mutate(rel)
        try:
            try:
                H.load_module(cfg, campaign, key, WS)
                refused = False
                msg = "LOADED"
            except SystemExit as exc:
                refused, msg = "REFUSED" in str(exc), str(exc)[:120]
        finally:
            restore(rel, src)
        rows.append(dict(kind="load_module", key=key, file=rel, refused=refused, msg=msg))
    # B2 hardened audit
    for rel in cfg["hardened_audit"]["files"]:
        src = mutate(rel)
        try:
            try:
                H.load_hardened(cfg, campaign)
                refused, msg = False, "LOADED"
            except SystemExit as exc:
                refused, msg = "REFUSED" in str(exc), str(exc)[:120]
        finally:
            restore(rel, src)
        rows.append(dict(kind="load_hardened", file=rel, refused=refused, msg=msg))
    # B3 referee wrapper's own loads
    RV = H.load_module(cfg, campaign, "referee_v42", WS)
    deps = [cfg["modules"]["referee_v41"], "w10_tools/analyst/analyst.py", "w10_tools/analyst/prereg_rule_s_v3.json",
            cfg["modules"]["rule_extras"], "w11_campaign_v4/referee_v4.py", "w10_tools/referee/referee.py",
            cfg["modules"]["kfg"], cfg["modules"]["pub_order"]]
    ok_ctx = None
    try:
        RV.Ctx42(H.rp(cfg, cfg["campaign"]), cfg["campaign_sha256"], cfg["r6_dir"], H.rp(cfg, cfg["analyst_view"]))
        ok_ctx = True
    except Exception as exc:
        ok_ctx = f"{type(exc).__name__}: {exc}"[:200]
    for rel in deps:
        src = mutate(rel)
        try:
            try:
                RV.Ctx42(H.rp(cfg, cfg["campaign"]), cfg["campaign_sha256"], cfg["r6_dir"],
                         H.rp(cfg, cfg["analyst_view"]))
                refused, msg = False, "CONSTRUCTED"
            except Exception as exc:
                refused, msg = True, f"{type(exc).__name__}: {exc}"[:140]
        finally:
            restore(rel, src)
        rows.append(dict(kind="Ctx42", file=rel, refused=refused, msg=msg))
    # analyst view of the instance (absolute path)
    vp = H.rp(cfg, cfg["analyst_view"])
    vb = V.read_bytes(vp)
    os.chmod(vp, 0o644)
    with open(vp, "wb") as fh:
        fh.write(vb + b"\n")
    try:
        try:
            RV.Ctx42(H.rp(cfg, cfg["campaign"]), cfg["campaign_sha256"], cfg["r6_dir"], vp)
            refused, msg = False, "CONSTRUCTED"
        except Exception as exc:
            refused, msg = True, f"{type(exc).__name__}: {exc}"[:140]
    finally:
        with open(vp, "wb") as fh:
            fh.write(vb)
    rows.append(dict(kind="Ctx42", file="INSTANCE:public/analyst_view.json", refused=refused, msg=msg))
    return dict(baseline_ctx42=ok_ctx, n=len(rows), n_refused=sum(r["refused"] for r in rows),
                not_refused=[r for r in rows if not r["refused"]], rows=rows)


def forge_pyc(rel, payload):
    """Write __pycache__/<mod>.cpython-311.pyc next to the mirror file: code = payload + original source; header =
    timestamp of the (unchanged) source path as Python's import system sees it (os.stat follows the symlink)."""
    p = os.path.join(MR6, rel)
    src = V.read_bytes(p).decode("utf-8")
    fut = "from __future__ import annotations\n"
    forged = src.replace(fut, fut + payload, 1) if fut in src else payload + src
    code = compile(forged, p, "exec")
    st = os.stat(p)
    data = importlib._bootstrap_external._code_to_timestamp_pyc(code, int(st.st_mtime), st.st_size)
    cp = importlib.util.cache_from_source(p)
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    with open(cp, "wb") as fh:
        fh.write(data)
    return cp


def part_c():
    out = {}
    # (i) hwlib imported by chain R scripts
    cp = forge_pyc("w14_campaign_v4_2/integrate/chain/guide/ref/hwlib.py",
                   "import sys as _s\n_s.stderr.write('FORGED-HWLIB-PYC-EXECUTED\\n')\n")
    try:
        rc, o = run([os.path.join(REF, "s0_preflight.py"), "--ws", WS, "--recheck"])
        out["hwlib_forged_pyc"] = dict(recheck_exit=rc, recheck_ok_printed="RECHECK OK" in o,
                                       forged_code_executed="FORGED-HWLIB-PYC-EXECUTED" in o)
    finally:
        os.remove(cp)
    # (ii) referee_v42 executed from verified bytes by hwlib.load_module
    rel = "w14_campaign_v4_2/integrate/chain/protocol42/referee_v42.py"
    cp = forge_pyc(rel, "import sys as _s\n_s.stderr.write('FORGED-REFEREE-PYC-EXECUTED\\n')\n")
    try:
        code = ("import sys; sys.path.insert(0, %r); import hwlib as H; cfg = H.load_config(%r); "
                "c, _, _ = H.load_campaign(cfg); RV = H.load_module(cfg, c, 'referee_v42', %r); "
                "print('LOADED', RV.FORMAT)") % (REF, WS, WS)
        r = subprocess.run([PY, "-I", "-B", "-c", code], capture_output=True, text=True, cwd=V.SCR)
        o = r.stdout + r.stderr
        out["referee_v42_forged_pyc"] = dict(exit=r.returncode, loaded="LOADED" in o,
                                             forged_code_executed="FORGED-REFEREE-PYC-EXECUTED" in o)
    finally:
        os.remove(cp)
    # (iii) does a normal (non -B) run of a chain script write __pycache__ next to hwlib? (guide uses `$PY -I`)
    ref_cache = os.path.join(REF, "__pycache__")
    if os.path.exists(ref_cache):
        shutil.rmtree(ref_cache)
    r = subprocess.run([PY, "-I", os.path.join(REF, "s0_preflight.py"), "--ws", WS, "--recheck"], capture_output=True,
                       text=True, cwd=V.SCR)
    out["guide_style_run_without_B_writes_pycache"] = sorted(os.listdir(ref_cache)) if os.path.exists(ref_cache) else []
    if os.path.exists(ref_cache):
        shutil.rmtree(ref_cache)
    return out


def main():
    t0 = time.time()
    reg0 = V.sha_f(V.REG)
    res = dict(registration_sha256_start=reg0, mirror=MR6)
    res["A"] = part_a()
    res["B"] = part_b()
    res["C"] = part_c()
    res["seconds"] = round(time.time() - t0, 1)
    res["registration_sha256_end"] = V.sha_f(V.REG)
    p, s = V.dump(res, "v6_hashload.json")
    short = dict(A={k: v for k, v in res["A"].items() if k not in ("rows", "instance_rows")},
                 B={k: v for k, v in res["B"].items() if k != "rows"}, C=res["C"])
    print(json.dumps(short, indent=1))
    print("->", p, s)


if __name__ == "__main__":
    main()
