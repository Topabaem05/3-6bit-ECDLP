"""h6_chain.py -- V-eval5 H6 part 3: the registered operator path `s4f_analyst.py prepare / run / pack` (chain R,
pinned in the registration) on a REHEARSAL workspace (independent verifier code; producer scripts are only CALLED as the
system under test, never modified).

Workspace: built by the pinned s0_preflight.py in --rehearsal mode on the canonical registration, with a DECOY sealed
map and a DECOY Job B seed file of my own (preflight only checks that they exist in rehearsal mode), outside the
repository.  The fetch step is replaced by my synthetic shots_<job>.json in handoff/ and its sha256 in
publish/shots_<job>.sha256 (the format written by s4e_fetch.py).  Every case runs on a fresh copy of that workspace.
All chain scripts run with `python -I -B` so that no bytecode is written next to the pinned chain files.

Cases: clean A and B runs (accept; commitments compared with my clean runs on the same shot files); planted bytecode /
tampered members after `prepare` (refuse before the run, no out/, no commitments); changes during the run through a
--python wrapper (refuse after the run, nothing filed); tampered operator/analyst_<job>_prepared.json command (scope
probe); pack refusal.  Writes out/chain.json.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h6lib as L  # noqa: E402

BASE = os.path.join(L.SCRATCH, "chain")
REF = os.path.join(L.R6, "w14_campaign_v4_2", "integrate", "chain", "guide", "ref")
ENV = {"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1"}

MAL_KFG = '''

_h6_orig_kfg_table = kfg_table
def kfg_table(cells, alpha=ALPHA_KF, num=SPLIT_NUM, den=SPLIT_DEN):
    r = _h6_orig_kfg_table(cells, alpha, num, den)
    r["log_E"] = -12345.0
    r["alarm"] = False
    return r
'''


def chain(script, ws, *args, py=L.PY_R1, timeout=900):
    cmd = [py, "-I", "-B", os.path.join(REF, script), "--ws", ws, *args]
    r = subprocess.run(cmd, capture_output=True, text=True, env=dict(ENV, HOME=os.path.expanduser("~")),
                       timeout=timeout)
    return dict(rc=r.returncode, out=(r.stdout + "\n" + r.stderr)[-2500:])


def wrapper(path, body):
    with open(path, "w") as fh:
        fh.write("#!/bin/sh\nPY='%s'\n%s\n" % (L.PY_R1, body))
    os.chmod(path, 0o755)
    return path


def state(ws, job):
    d = os.path.join(ws, f"analyst_{job}")
    return dict(out_exists=os.path.isdir(os.path.join(d, "out")),
                handoff_decode=os.path.exists(os.path.join(ws, "handoff", f"decode_{job}.json")),
                handoff_kfg=os.path.exists(os.path.join(ws, "handoff", f"kfg_{job}.json")),
                commitments_filed=os.path.exists(os.path.join(ws, "publish", f"commitments_{job}.txt")))


def main():
    t0 = time.time()
    if os.path.exists(BASE):
        shutil.rmtree(BASE)
    os.makedirs(BASE)
    pins = L.read_pins()
    c, csha = pins["campaign"], pins["campaign_sha256"]
    if os.path.exists(os.path.join(REF, "__pycache__")):
        raise RuntimeError("chain ref/__pycache__ exists before the test")
    decoy = os.path.join(BASE, "decoy")
    os.makedirs(decoy)
    with open(os.path.join(decoy, "decoy_sealed_map.json"), "w") as fh:
        fh.write('{"decoy": "V-eval5 H6 decoy; not a sealed map"}')
    with open(os.path.join(decoy, "decoy_seed.txt"), "w") as fh:
        fh.write("decoy-seed-not-used\n")
    ws0 = os.path.join(BASE, "ws_base")
    pf = chain("s0_preflight.py", ws0, "--rehearsal", "--campaign", L.REG, "--campaign-sha256", csha,
               "--seed-file", os.path.join(decoy, "decoy_seed.txt"),
               "--sealed-map", os.path.join(decoy, "decoy_sealed_map.json"))
    print("preflight", pf["rc"], pf["out"][-600:], flush=True)
    if pf["rc"] != 0:
        L.dump(dict(preflight=pf), os.path.join(L.H6, "out", "chain.json"))
        raise SystemExit("preflight failed")
    # synthetic shots in the fetch output format (same seeds as h6_clean.py: identical bytes -> comparable commitments)
    clean = L.load(os.path.join(L.H6, "out", "clean.json"))
    shots = {}
    for job, seed in (("A", 5101), ("B", 5102)):
        p = os.path.join(BASE, f"shots_{job}.json")
        sha, _ = L.make_shots(c, csha, job, "signal", seed, p)
        shots[job] = (p, sha)
        shutil.copyfile(p, os.path.join(ws0, "handoff", f"shots_{job}.json"))
        with open(os.path.join(ws0, "publish", f"shots_{job}.sha256"), "w") as fh:
            fh.write(f"{sha}  shots_{job}.json\n")
    ref_commit = {r["job"]: (r["decode_commitment"], r["kfg_commitment"]) for r in clean["runs"]
                  if r["tag"] in ("r1_plain_signal_A", "r1_plain_signal_B")}
    same_bytes = {j: shots[j][1] == clean["shots"][f"signal_{j}"]["sha256"] for j in "AB"}
    W = os.path.join(BASE, "wrappers")
    os.makedirs(W)
    wr = dict(
        noB=wrapper(os.path.join(W, "noB.sh"), 'shift 2\nexec "$PY" -I "$@"'),
        modify=wrapper(os.path.join(W, "modify.sh"), '"$PY" "$@"; rc=$?\nprintf "\\n" >> analyst.py\nexit $rc'),
        extra_out=wrapper(os.path.join(W, "extra_out.sh"), '"$PY" "$@"; rc=$?\necho "{}" > out/extra.json\nexit $rc'),
        leak=wrapper(os.path.join(W, "leak.sh"), '"$PY" "$@"; rc=$?\necho x > leak.txt\nexit $rc'),
        plant=wrapper(os.path.join(W, "plant.sh"),
                      '"$PY" "$@"; rc=$?\nmkdir -p __pycache__ && printf "x" > __pycache__/kfg_v41.cpython-311.pyc\n'
                      'exit $rc'),
    )
    cases = []

    def case(cid, job, desc, expect, after_prepare=None, python=None, edit_prep=None, check_pack=False):
        ws = os.path.join(BASE, "ws", cid)
        shutil.copytree(ws0, ws, symlinks=True)
        rec = dict(id=cid, job=job, description=desc, expected=expect)
        rec["prepare"] = chain("s4f_analyst.py", ws, "prepare", "--job", job)
        d = os.path.join(ws, f"analyst_{job}")
        if rec["prepare"]["rc"] == 0:
            rec["prepared_listing"] = sorted(os.listdir(d))
        if after_prepare:
            after_prepare(d)
        if edit_prep:
            pp = os.path.join(ws, "operator", f"analyst_{job}_prepared.json")
            doc = L.load(pp)
            doc["command"] = edit_prep(doc["command"])
            with open(pp, "w") as fh:
                json.dump(doc, fh)
        if check_pack:
            rec["pack"] = chain("s4f_analyst.py", ws, "pack", "--job", job)
            tp = os.path.join(ws, "handoff", f"analyst_{job}.tar")
            if os.path.exists(tp):
                import tarfile
                with tarfile.open(tp) as tf:
                    rec["pack_members"] = sorted(m.name for m in tf.getmembers())
        args = ["run", "--job", job] + (["--python", python] if python else [])
        rec["run"] = chain("s4f_analyst.py", ws, *args)
        rec["state"] = state(ws, job)
        refused = rec["run"]["rc"] != 0 and not rec["state"]["commitments_filed"]
        rec["refused"] = refused
        if rec["state"]["handoff_decode"]:
            dec = L.load(os.path.join(ws, "handoff", f"decode_{job}.json"))
            kfg = L.load(os.path.join(ws, "handoff", f"kfg_{job}.json"))
            rec["commitments"] = (dec["commitment_sha256"], kfg["commitment_sha256"])
            rec["equal_to_my_clean_run"] = tuple(ref_commit.get(job, ())) == rec["commitments"]
        m = "REFUSED (C3, before the run)" in rec["run"]["out"]
        a = "REFUSED (C3, after the run)" in rec["run"]["out"]
        rec["message"] = "before" if m else ("after" if a else None)
        rec["as_expected"] = (expect == "accept" and not refused and rec.get("equal_to_my_clean_run", False)) or \
                             (expect == "refuse-before" and refused and m and not rec["state"]["out_exists"]) or \
                             (expect == "refuse-after" and refused and a) or (expect == "observe")
        cases.append(rec)
        print(cid, "rc", rec["run"]["rc"], "msg", rec["message"], rec["state"], rec.get("equal_to_my_clean_run"),
              "OK" if rec["as_expected"] else "<<<", flush=True)
        return rec

    def plant(name, text_add, mode):
        return lambda d: L.plant_pyc(d, name, open(os.path.join(d, name)).read() + text_add, mode)

    case("K01", "A", "clean Job A", "accept", check_pack=True)
    case("K02", "B", "clean Job B", "accept")
    case("K03", "A", "planted __pycache__/kfg_v41 .pyc (timestamp, malicious)", "refuse-before",
         plant("kfg_v41.py", MAL_KFG, "timestamp"))
    case("K04", "B", "planted __pycache__/kfg_v41 .pyc (unchecked-hash, malicious)", "refuse-before",
         plant("kfg_v41.py", MAL_KFG, "unchecked"), check_pack=True)
    case("K05", "A", "planted __pycache__/analyst .pyc (unchecked-hash, benign content)", "refuse-before",
         plant("analyst.py", "", "unchecked"))
    case("K06", "A", "empty __pycache__/", "refuse-before", lambda d: os.makedirs(os.path.join(d, "__pycache__")))
    case("K07", "A", "top-level analyst.pyc", "refuse-before",
         lambda d: open(os.path.join(d, "analyst.pyc"), "wb").write(b"\x00"))
    for cid, member in (("K08", "analyst.py"), ("K09", "rule_s_v3.py"), ("K10", "prereg_rule_s_v3.json"),
                        ("K11", "analyst_view.json"), ("K12", "kfg_v41.py"), ("K13", "analyst_v41.py"),
                        ("K14", "campaign_v4_2.json"), ("K15", "shots_A.json")):
        case(cid, "A", f"{member} + 1 byte after prepare", "refuse-before",
             lambda d, m=member: open(os.path.join(d, m), "ab").write(b"\n"))
    case("K16", "A", "analyst.py -> symlink to the repository source (same bytes)", "refuse-before",
         lambda d: (os.remove(os.path.join(d, "analyst.py")),
                    os.symlink(pins["members"][0]["src"], os.path.join(d, "analyst.py"))))
    case("K17", "A", "extra file notes.txt", "refuse-before", lambda d: open(os.path.join(d, "notes.txt"), "w").write("x"))
    case("K18", "A", "kfg_v41.py deleted", "refuse-before", lambda d: os.remove(os.path.join(d, "kfg_v41.py")))
    case("K19", "A", "during the run: -B dropped (bytecode written)", "refuse-after", python=wr["noB"])
    case("K20", "A", "during the run: analyst.py modified", "refuse-after", python=wr["modify"])
    case("K21", "A", "during the run: extra out/extra.json", "refuse-after", python=wr["extra_out"])
    case("K22", "A", "during the run: extra top-level leak.txt", "refuse-after", python=wr["leak"])
    case("K23", "B", "during the run: __pycache__/kfg_v41 .pyc planted", "refuse-after", python=wr["plant"])
    # scope probes: the run command comes from operator/analyst_<job>_prepared.json, which s4f does not hash-check
    case("K24", "A", "prepared.json command edited: -B removed", "refuse-after",
         edit_prep=lambda cmd: [x for x in cmd if x != "-B"])
    evil = os.path.join(W, "outside_analyst.py")
    with open(evil, "w") as fh:
        fh.write("import os, runpy, sys\n"
                 "open(%r).read()  # reads a file outside the analyst directory (decoy)\n"
                 "sys.argv = ['analyst_v41.py'] + sys.argv[1:]\n"
                 "runpy.run_path(os.path.abspath('analyst_v41.py'), run_name='__main__')\n"
                 % os.path.join(decoy, "decoy_sealed_map.json"))
    case("K25", "A", "prepared.json command edited: a script OUTSIDE the directory runs instead (reads a decoy "
                     "outside file, then the genuine analyst)", "observe",
         edit_prep=lambda cmd: [cmd[0], "-I", "-B", evil] + cmd[4:])
    out = dict(start_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)),
               end_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), registration_sha256=csha,
               registration_sha256_end=L.sha256_file(L.REG), preflight=dict(rc=pf["rc"], tail=pf["out"][-1200:]),
               shots_same_bytes_as_clean_runs=same_bytes, reference_commitments=ref_commit, cases=cases,
               n_cases=len(cases), n_as_expected=sum(1 for x in cases if x["as_expected"]),
               chain_ref_pycache_after=os.path.exists(os.path.join(REF, "__pycache__")),
               pinned_files_unchanged={rel: L.sha256_file(os.path.join(L.R6, rel)) == sha
                                       for rel, sha in pins["campaign"]["pins"].items()
                                       if rel.startswith("w14_campaign_v4_2/integrate/chain/guide/ref/")})
    L.dump(out, os.path.join(L.H6, "out", "chain.json"))
    print("done", round(time.time() - t0, 1), "s", out["n_as_expected"], "/", out["n_cases"],
          "pycache in chain ref:", out["chain_ref_pycache_after"])


if __name__ == "__main__":
    main()
