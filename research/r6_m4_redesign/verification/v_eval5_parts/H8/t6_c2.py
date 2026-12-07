"""t6_c2.py -- C2: hash check AT LOAD of the hardened ISA audit files (and one decision-path module), on a SEPARATE
scratch mirror copy (mirror_c2) so that tampering never touches the repository or the shared mirror.

Flow: fresh instance + preflight + backend + layout + ISA prepare + clean audit A in mirror_c2; then for each listed
hardened-audit file (registration hardware_package.hardened_audit.files) and kfg_v41.py: tamper (append a comment /
add a JSON key), run (1) s4c_audit --job A (CLI, whichever check fires first) and s4d_submit plan --job A, (2) the
chain's own load_hardened() IN-PROCESS with the RUN_FILES check bypassed (load_config verify=False), so the load-time
pin check itself is exercised; restore the file, re-hash, and finally re-audit clean.
Output out/t6_c2.json.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h8lib as L  # noqa: E402
import stubctl as SC  # noqa: E402

M2_ROOT = os.path.join(L.SCR, "mirror_c2")
M2 = os.path.join(M2_ROOT, "research", "r6_m4_redesign")
REF2 = os.path.join(M2, "w14_campaign_v4_2/integrate/chain/guide/ref")
SEC2 = os.path.join(M2, "w14_campaign_v4_2/integrate/chain/secrets")


def main():
    if not os.path.exists(M2):
        os.makedirs(os.path.dirname(M2), exist_ok=True)
        subprocess.run(["rsync", "-a", L.MIRROR_R6 + "/", M2 + "/"], check=True)
    base = os.path.join(L.SCR, "runs", "c2")
    if os.path.exists(base):
        shutil.rmtree(base)
    os.makedirs(base)
    R = SC.Runner(base, "steps.log")
    reg = os.path.join(M2, L.REG_REL)
    inst = os.path.join(L.SCR, "inst", "c2")
    if os.path.exists(inst):
        shutil.rmtree(inst)
    R.call(None, "reblind_v4x.py", "prepare", "--registration", reg, "--registration-sha256", L.REG_SHA_EXPECTED,
           "--out", inst, where=SEC2, tag="reblind")
    info = L.loadj(os.path.join(inst, "INSTANCE.json"))
    dsha = L.sha256_file(os.path.join(inst, info["derived_registration"]))
    stub = SC.make_stub(os.path.join(base, "stub"), dict(version="0.51.0", setting="K-median"))
    ws = os.path.join(base, "ws")
    R.call(stub, "s0_preflight.py", "--ws", ws, "--rehearsal", "--instance", inst, "--campaign-sha256", dsha,
           where=REF2, tag="preflight")
    R.call(stub, "s2_backend.py", "--ws", ws, "--backend", "ibm_kingston", where=REF2, tag="backend")
    snap = sorted(f for f in os.listdir(os.path.join(ws, "operator")) if f.startswith("calib_ibm"))[-1]
    R.call(stub, "s4a_layout.py", "--ws", ws, "--snapshot", os.path.join(ws, "operator", snap), where=REF2, tag="layout")
    R.call(stub, "s4b_prepare.py", "--ws", ws, "--backend", "ibm_kingston", where=REF2, tag="prepare")
    clean0, _ = R.call(stub, "s4c_audit.py", "--ws", ws, "--job", "A", where=REF2, tag="audit A clean")
    camp = L.loadj(reg)
    files = list(camp["hardware_package"]["hardened_audit"]["files"]) + ["w13_campaign_v4_1/protocol/kfg_v41.py"]
    rows = []
    for rel in files:
        p = os.path.join(M2, rel)
        orig = open(p, "rb").read()
        if rel.endswith(".json"):
            d = json.loads(orig.decode())
            d["_tampered_by_h8"] = True
            new = json.dumps(d, indent=1).encode()
        else:
            new = orig + b"\n# tampered by the H8 verifier (C2 test)\n"
        open(p, "wb").write(new)
        try:
            a, ao = R.call(stub, "s4c_audit.py", "--ws", ws, "--job", "A", expect=None, where=REF2, tag=f"audit {rel}")
            s, so = R.call(stub, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", expect=None, where=REF2,
                           tag=f"plan {rel}")
            # in-process: the chain's load_hardened with the RUN_FILES check bypassed
            code = ("import sys,json; sys.dont_write_bytecode=True; sys.path.insert(0, sys.argv[1]); import hwlib as H\n"
                    "cfg=H.load_config(sys.argv[2], verify=False); camp,_,_=H.load_campaign(cfg)\n"
                    "try:\n    H.load_hardened(cfg, camp); print('LOADED')\n"
                    "except SystemExit as e:\n    print('REFUSED_SYSTEMEXIT', str(e)[:200])\n"
                    "except Exception as e:\n    print('REFUSED_EXC', type(e).__name__, str(e)[:200])\n")
            r = subprocess.run([L.PY, "-I", "-B", "-c", code, REF2, ws], capture_output=True, text=True)
            inproc = (r.stdout.strip().splitlines() or [""])[-1][:240]
        finally:
            open(p, "wb").write(orig)
        restored = L.sha256_file(p) == camp["pins"].get(rel, L.sha256_bytes(orig))
        hardened = rel in camp["hardware_package"]["hardened_audit"]["files"]
        rows.append(dict(file=rel, hardened_listed=hardened, audit_exit=a["exit"],
                         audit_msg=(ao.strip().splitlines() or [""])[-1][:200], plan_exit=s["exit"],
                         plan_msg=(so.strip().splitlines() or [""])[-1][:200], inprocess_load_hardened=inproc,
                         restored=restored,
                         ok=a["exit"] != 0 and s["exit"] != 0 and restored and
                         (not hardened or inproc.startswith("REFUSED"))))
        print(rows[-1], flush=True)
    clean1, _ = R.call(stub, "s4c_audit.py", "--ws", ws, "--job", "A", expect=None, where=REF2, tag="audit A clean again")
    out = dict(time=L.now(), mirror_c2=M2, clean_audit_before=clean0["exit"], clean_audit_after_restore=clean1["exit"],
               rows=rows, n=len(rows), n_ok=sum(r["ok"] for r in rows))
    L.dumpj(out, os.path.join(L.OUT, "t6_c2.json"))
    print(dict(n=out["n"], n_ok=out["n_ok"], before=clean0["exit"], after=clean1["exit"]))


if __name__ == "__main__":
    main()
