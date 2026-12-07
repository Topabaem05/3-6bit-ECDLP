"""v8_sealsplit.py -- seal split, DYNAMIC: the gate, the Job B validity phase, the audits and the order tools must run
with the SIGMA seal UNREADABLE; only the final verdict may open it, and only after the decode commitments and the
duplicate-key block are public.

Run: the registered chain R (scratch mirror = the pinned bytes) in the documented rehearsal (rehearsal_v42.py --phase
happy, STUB runtime, nothing submitted to IBM) on a COPY of the throw-away instance whose two SIGMA files
(referee_sigma/sigma_map.json, sigma_secret.json) are chmod 000 (presence and the preflight's mode check still pass;
any open() raises PermissionError).
Expected: preflight, audits A/B, order check / release / verify, gate A (RUN_B), Job B, analyst B all succeed; `final`
fails with PermissionError raised inside open_sigma (hwlib.load_sigma_checked) AFTER publish/dupblock_B.json exists.
Then the SIGMA files are made readable (0600) and `final`, `s4p_order open`, `s6_package` are run again: outcome
success; referee_final.json records psi_phase (gate RUN_B, validity VALID, sigma_opened_after).
Prints / stores no ID -> key pairing.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402
import v6_mirror as M  # noqa: E402

PY = sys.executable
REF = os.path.join(M.MR6, "w14_campaign_v4_2/integrate/chain/guide/ref")
BASE = os.path.join(V.SCR, "reh_seal")
INST = os.path.join(V.SCR, "inst_seal")


def runner(stub, script, *args):
    r = subprocess.run([PY, "-I", "-B", os.path.join(BASE, "_runner.py"), stub, os.path.join(REF, script), *args],
                       capture_output=True, text=True, cwd=BASE,
                       env={"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1", "HOME": os.environ.get("HOME", "/tmp")})
    return r.returncode, r.stdout + "\n" + r.stderr


def main():
    t0 = time.time()
    reg0 = V.sha_f(V.REG)
    for d in (BASE, INST):
        if os.path.exists(d):
            for dp, dn, fs in os.walk(d):
                for f in fs:
                    try:
                        os.chmod(os.path.join(dp, f), 0o600)
                    except OSError:
                        pass
            shutil.rmtree(d)
    shutil.copytree(os.path.join(V.SCR, "inst1"), INST)
    sig = [os.path.join(INST, "referee_sigma", f) for f in ("sigma_map.json", "sigma_secret.json")]
    for p in sig:
        os.chmod(p, 0o000)
    dsha = V.load_json(os.path.join(INST, "INSTANCE.json"))["derived_sha256"]
    r = subprocess.run([PY, "-I", "-B", os.path.join(REF, "rehearsal_v42.py"), "--base", BASE, "--registration",
                        os.path.join(M.MR6, V.REG_REL), "--registration-sha256", reg0, "--instance", INST,
                        "--phase", "happy", "--out", os.path.join(BASE, "rehearsal_sigma_locked.json")],
                       capture_output=True, text=True, cwd=V.SCR)
    with open(os.path.join(V.OUT, "..", "logs", "v8_rehearsal_sigma_locked.log"), "w") as fh:
        fh.write(r.stdout[-20000:] + "\n---stderr---\n" + r.stderr[-20000:])
    reh = V.load_json(os.path.join(BASE, "rehearsal_sigma_locked.json"))
    ws = os.path.join(BASE, "ws", "happy")
    stub = os.path.join(BASE, "stubs", "happy")
    steps = reh["steps"]

    def step(tag_or_script, nth=0):
        hits = [s for s in steps if s.get("tag") == tag_or_script or (s.get("tag") is None and
                                                                       s["script"] == tag_or_script)]
        return hits[nth] if len(hits) > nth else None
    before_final = []
    for s in steps:
        if s["script"] == "s4g_referee.py" and s["args"][:3] == ["--ws", "<path>", "final"]:
            break
        before_final.append(s)
    final_step = next((s for s in steps if s["script"] == "s4g_referee.py" and "final" in s["args"]), None)
    gate = V.load_json(os.path.join(ws, "publish", "gate_A.json")) if os.path.exists(
        os.path.join(ws, "publish", "gate_A.json")) else None
    ev1 = [json.loads(x) for x in open(os.path.join(ws, "operator", "events.jsonl")) if x.strip()]
    res = dict(registration_sha256_start=reg0, derived_sha256=dsha, sigma_files_mode="000 during the run",
               rehearsal_exit=r.returncode, rehearsal_seconds=reh.get("seconds"),
               n_steps_before_final=len(before_final),
               all_steps_before_final_ok=all(s["ok"] for s in before_final),
               failed_steps_before_final=[(s["script"], s.get("tag")) for s in before_final if not s["ok"]],
               gate_A=dict(action=(gate or {}).get("gate_action"), next=(gate or {}).get("next"),
                           c1_ok=(gate or {}).get("c1_ok"), export_fidelity_ok=(gate or {}).get("export_fidelity_ok")),
               audits=[(s["args"][-1], s["exit"]) for s in before_final if s["script"] == "s4c_audit.py"],
               order_steps=[(s["args"][-1], s["exit"]) for s in before_final if s["script"] == "s4p_order.py"],
               final_locked=dict(exit=final_step and final_step["exit"], last=final_step and final_step["last"][:300]),
               dupblock_B_published_before_sigma=os.path.exists(os.path.join(ws, "publish", "dupblock_B.json")),
               commitments_public_before_sigma=all(os.path.exists(os.path.join(ws, "publish", f"commitments_{j}.txt"))
                                                   for j in ("A", "B")),
               outcome_after_locked_final=os.path.exists(os.path.join(ws, "publish", "outcome.json")),
               events_sigma_opened_locked=[e["step"] for e in ev1].count("sigma_seal_opened"))
    # where did the first SIGMA access happen?  (traceback of the locked final, re-run directly to capture it)
    pub = []
    for j in ("A", "B"):
        for f in (f"commitments_{j}.txt", f"shots_{j}.sha256"):
            pub += ["--public-file", os.path.join(ws, "readback", f)]
    rc, out = runner(stub, "s4g_referee.py", "--ws", ws, "final", *pub)
    tb = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("File ") or "Error" in ln]
    res["final_locked_rerun"] = dict(exit=rc, permission_error="PermissionError" in out,
                                     traceback_functions=[ln.split(", in ")[-1] for ln in tb if ", in " in ln][-6:],
                                     error_line=[ln for ln in tb if "Error" in ln][-1:][0][:200] if
                                     [ln for ln in tb if "Error" in ln] else None)
    # unlock and finish
    for p in sig:
        os.chmod(p, 0o600)
    rc2, out2 = runner(stub, "s4g_referee.py", "--ws", ws, "final", *pub)
    rc3, out3 = runner(stub, "s4p_order.py", "--ws", ws, "open")
    rc4, out4 = runner(stub, "s6_package.py", "--ws", ws)
    o = V.load_json(os.path.join(ws, "publish", "outcome.json")) if os.path.exists(
        os.path.join(ws, "publish", "outcome.json")) else {}
    rf = V.load_json(os.path.join(ws, "referee_sealed", "referee_final.json")) if os.path.exists(
        os.path.join(ws, "referee_sealed", "referee_final.json")) else {}
    ps = (rf.get("result") or {}).get("psi_phase")
    ev = [json.loads(x) for x in open(os.path.join(ws, "operator", "events.jsonl")) if x.strip()]
    steps_seq = [e["step"] for e in ev]
    res["unlocked"] = dict(final_exit=rc2, open_exit=rc3, package_exit=rc4, outcome=o.get("outcome"),
                           n_certified_correct=o.get("n_certified_correct"), n_false_reported=o.get("n_false_reported"),
                           randomisation_p=(o.get("randomisation") or {}).get("p"),
                           psi_phase=ps, leakscan_last=[ln for ln in out4.splitlines() if "leakscan" in ln][-1:],
                           sigma_opened_events=steps_seq.count("sigma_seal_opened"),
                           first_sigma_event_index=steps_seq.index("sigma_seal_opened") if "sigma_seal_opened" in steps_seq else None,
                           gate_event_index=steps_seq.index("gate") if "gate" in steps_seq else None,
                           steps_sequence=steps_seq)
    res["ok"] = (res["all_steps_before_final_ok"] and res["gate_A"]["action"] == "RUN_B" and
                 res["final_locked_rerun"]["permission_error"] and res["dupblock_B_published_before_sigma"] and
                 not res["outcome_after_locked_final"] and res["unlocked"]["outcome"] == "success" and
                 bool(ps) and ps.get("gate_action") == "RUN_B" and ps.get("validity") == "VALID" and
                 ps.get("sigma_opened_after") is True)
    res["ws"] = ws
    res["seconds"] = round(time.time() - t0, 1)
    res["registration_sha256_end"] = V.sha_f(V.REG)
    p, s = V.dump(res, "v8_sealsplit.json")
    print(json.dumps({k: v for k, v in res.items() if k != "unlocked"}, indent=1)[:6000])
    print(json.dumps({k: v for k, v in res["unlocked"].items() if k != "steps_sequence"}, indent=1))
    print("->", p, s)


if __name__ == "__main__":
    main()
