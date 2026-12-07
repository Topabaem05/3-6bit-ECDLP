"""v10_closeout_reuse.py -- the documented STOPPED-ATTEMPT path (guide section 9 'close-out' + section 10.1 return
package; guide section 2: 'a new attempt does not need a new instance unless Job B data was analysed'):

  attempt 1: s0_preflight (re-blinded instance) -> stop before any campaign data -> s4g_referee final (close-out,
             outcome no-conclusion) -> s6_package (return/public is published: 'publish every attempt')
  attacker:  enumerate all 10! x 2! assignments against return/public of attempt 1 (v4_sigma_enum)
  attempt 2: s0_preflight with THE SAME instance in a new workspace (+ --prior-attempt-ws attempt 1) -> accepted?

Chain R = the pinned bytes (scratch mirror), rehearsal flag (stub only; nothing submitted).  Counts only.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402
import v6_mirror as M  # noqa: E402

PY = sys.executable
REF = os.path.join(M.MR6, "w14_campaign_v4_2/integrate/chain/guide/ref")
INST = os.path.join(V.SCR, "inst_reuse")
WS1 = os.path.join(V.SCR, "ws_closeout_1")
WS2 = os.path.join(V.SCR, "ws_closeout_2")


def run(*args):
    r = subprocess.run([PY, "-I", "-B", *args], capture_output=True, text=True, cwd=V.SCR,
                       env={"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp")})
    return r.returncode, r.stdout + r.stderr


def main():
    reg0 = V.sha_f(V.REG)
    for d in (INST, WS1, WS2):
        if os.path.exists(d):
            shutil.rmtree(d)
    shutil.copytree(os.path.join(V.SCR, "inst1"), INST)
    dsha = V.load_json(os.path.join(INST, "INSTANCE.json"))["derived_sha256"]
    res = dict(registration_sha256_start=reg0)
    rc, o = run(os.path.join(REF, "s0_preflight.py"), "--ws", WS1, "--rehearsal", "--instance", INST,
                "--campaign-sha256", dsha)
    res["attempt1_preflight_exit"] = rc
    rc, o = run(os.path.join(REF, "s4g_referee.py"), "--ws", WS1, "final")
    res["attempt1_closeout_exit"] = rc
    res["attempt1_outcome"] = V.load_json(os.path.join(WS1, "publish", "outcome.json")).get("outcome")
    rc, o = run(os.path.join(REF, "s6_package.py"), "--ws", WS1)
    res["attempt1_package_exit"] = rc
    res["attempt1_package_line"] = [ln for ln in o.splitlines() if "package" in ln][-1:]
    pub = os.path.join(WS1, "return", "public")
    res["attempt1_return_public_files"] = sorted(os.listdir(pub))
    rc, o = run(os.path.join(V.HERE, "v4_sigma_enum.py"), "--instance", INST, "--label", "closeout_return_public",
                "--extra-public", pub)
    e = V.load_json(os.path.join(V.OUT, "v4_sigma_enum_closeout_return_public.json"))
    res["attacker_on_attempt1_return_public"] = dict(n_pi=e["n_pi_assignments"], matches=e["public_matches_by_family"],
                                                     total=e["public_matches_total"])
    # which public file carries the matching value (leak-scan code: hash of operator-side bytes, file names only)
    h = V.sha_f(os.path.join(INST, "operator", "manifest.json"))
    res["files_with_plain_operator_manifest_sha256"] = sorted(
        os.path.relpath(os.path.join(dp, f), WS1) for dp, _dn, fs in os.walk(WS1) for f in fs
        if h.encode() in V.read_bytes(os.path.join(dp, f)))
    rc, o = run(os.path.join(REF, "s0_preflight.py"), "--ws", WS2, "--rehearsal", "--instance", INST,
                "--campaign-sha256", dsha, "--prior-attempt-ws", WS1)
    res["attempt2_same_instance_preflight_exit"] = rc
    res["attempt2_preflight_last"] = (o.strip().splitlines() or [""])[-1][:160]
    res["registration_sha256_end"] = V.sha_f(V.REG)
    p, s = V.dump(res, "v10_closeout_reuse.json")
    print(json.dumps(res, indent=1))
    print("->", p, s)


if __name__ == "__main__":
    main()
