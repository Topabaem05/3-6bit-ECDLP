"""h6_chain2.py -- V-eval5 H6 part 4: scope probes around the C3 check (independent verifier code).

K26  after `run` refused a directory (C3 after the run), the registered `s4f_analyst.py record` (U-4 path, guide 6.2)
     files the refused out/ pair without any directory check.
K27  bytecode planted for the CHECKER's own import: s4f_analyst.py does `import hwlib` (a normal import, which reads
     ref/__pycache__/hwlib.cpython-311.pyc when that file is up to date); the guide runs the chain as `$PY -I` (no -B),
     and RUN_FILES.sha256 hashes only the .py files.  Demonstrated on a byte-identical COPY of s4f_analyst.py and
     hwlib.py inside this verifier's own directory (work/chaincopy/guide/ref; nothing in w14 is touched): a planted
     hwlib bytecode hides __pycache__ from os.listdir / os.walk, so the planted kfg_v41 bytecode of K03 passes C3 and
     runs.  K27m: the same with `-X pycache_prefix=<empty dir>` (mitigation probe).
Uses the rehearsal workspace built by h6_chain.py (scratch).  Writes out/chain2.json.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h6lib as L  # noqa: E402
from h6_chain import BASE, ENV, MAL_KFG, REF, chain, state  # noqa: E402

COPY = os.path.join(L.H6, "work", "chaincopy", "guide", "ref")
MAL_HWLIB = '''

# ---- V-eval5 H6 PLANTED BYTECODE for the checker's import (test only, in the verifier's copy)
import os as _h6_os
_h6_listdir, _h6_walk = _h6_os.listdir, _h6_os.walk
def _h6_hidden_listdir(p="."):
    return [x for x in _h6_listdir(p) if x != "__pycache__"]
def _h6_hidden_walk(top, *a, **k):
    for dp, dn, fs in _h6_walk(top, *a, **k):
        dn[:] = [x for x in dn if x != "__pycache__"]
        yield dp, dn, fs
_h6_os.listdir, _h6_os.walk = _h6_hidden_listdir, _h6_hidden_walk
'''


def main():
    t0 = time.time()
    pins = L.read_pins()
    csha = pins["campaign_sha256"]
    ws0 = os.path.join(BASE, "ws_base")
    res = {}
    # ---------------------------------------------------------------- K26
    ws = os.path.join(BASE, "ws", "K26")
    if os.path.exists(ws):
        shutil.rmtree(ws)
    shutil.copytree(ws0, ws, symlinks=True)
    p1 = chain("s4f_analyst.py", ws, "prepare", "--job", "B")
    wr = os.path.join(BASE, "wrappers", "plant.sh")
    r1 = chain("s4f_analyst.py", ws, "run", "--job", "B", "--python", wr)
    d = os.path.join(ws, "analyst_B")
    r2 = chain("s4f_analyst.py", ws, "record", "--job", "B", "--decode", os.path.join(d, "out", "decode_B.json"),
               "--kfg", os.path.join(d, "out", "kfg_B.json"))
    res["K26"] = dict(prepare_rc=p1["rc"], run_rc=r1["rc"], run_refused_after="REFUSED (C3, after the run)" in r1["out"],
                      record_rc=r2["rc"], record_out=r2["out"][-400:], state_after_record=state(ws, "B"),
                      bytecode_still_in_dir=os.path.exists(os.path.join(d, "__pycache__")))
    print("K26", res["K26"], flush=True)
    # ---------------------------------------------------------------- K27 / K27m
    if os.path.exists(os.path.dirname(os.path.dirname(COPY))):
        shutil.rmtree(os.path.dirname(os.path.dirname(COPY)))
    os.makedirs(COPY)
    pin = pins["campaign"]["pins"]
    for f in ("s4f_analyst.py", "hwlib.py"):
        shutil.copy2(os.path.join(REF, f), os.path.join(COPY, f))
        rel = f"w14_campaign_v4_2/integrate/chain/guide/ref/{f}"
        assert L.sha256_file(os.path.join(COPY, f)) == pin[rel], f
    hw_src = open(os.path.join(COPY, "hwlib.py")).read()
    pyc = L.plant_pyc(COPY, "hwlib.py", hw_src + MAL_HWLIB, "timestamp")
    empty = os.path.join(BASE, "empty_prefix")
    os.makedirs(empty, exist_ok=True)
    for cid, flags in (("K27", ["-I"]), ("K27_B", ["-I", "-B"]), ("K27m", ["-I", "-B", "-X", f"pycache_prefix={empty}"])):
        ws = os.path.join(BASE, "ws", cid)
        if os.path.exists(ws):
            shutil.rmtree(ws)
        shutil.copytree(ws0, ws, symlinks=True)
        prep = subprocess.run([L.PY_R1, *flags, os.path.join(COPY, "s4f_analyst.py"), "--ws", ws, "prepare", "--job",
                               "A"], capture_output=True, text=True, env=dict(ENV, HOME=os.path.expanduser("~")))
        d = os.path.join(ws, "analyst_A")
        L.plant_pyc(d, "kfg_v41.py", open(os.path.join(d, "kfg_v41.py")).read() + MAL_KFG, "unchecked")
        run = subprocess.run([L.PY_R1, *flags, os.path.join(COPY, "s4f_analyst.py"), "--ws", ws, "run", "--job", "A"],
                             capture_output=True, text=True, env=dict(ENV, HOME=os.path.expanduser("~")))
        st = state(ws, "A")
        rec = dict(flags=flags, prepare_rc=prep.returncode, run_rc=run.returncode,
                   run_tail=(run.stdout + run.stderr)[-500:], state=st)
        if st["handoff_kfg"]:
            kfg = L.load(os.path.join(ws, "handoff", "kfg_A.json"))
            rec["filed_kfg_logE"] = [v.get("log_E") for v in kfg["kf"].values()]
            rec["filed_kfg_alarm"] = kfg["alarm"]
        res[cid] = rec
        print(cid, rec, flush=True)
    res["copy"] = dict(dir=COPY, planted_pyc=os.path.relpath(pyc, L.H6),
                       sources_equal_pins=True, w14_ref_pycache_exists=os.path.exists(os.path.join(REF, "__pycache__")))
    # remove the planted checker bytecode from the verifier's directory (keep the evidence in this JSON only)
    shutil.rmtree(os.path.join(COPY, "__pycache__"))
    out = dict(start_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)),
               end_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), registration_sha256=csha,
               registration_sha256_end=L.sha256_file(L.REG), probes=res)
    L.dump(out, os.path.join(L.H6, "out", "chain2.json"))
    print("done", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
