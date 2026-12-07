#!/usr/bin/env python3
"""v6_aer_smoke.py -- Real offline Qiskit Aer P1 + circuit smoke check on integrated USER_PACKAGE.

Tests (all scratch in --scratch outside the repository, e.g. /tmp/v43_integrate_aer):
  1. api_smoke.py offline (real Qiskit Aer transpilation + SamplerV2 execution through verified_run.py)
  2. s3_probe.py offline --job P1 (real Qiskit Aer P1 probe execution & v4.3 F8 6-stat analysis)
  3. Real Qiskit Aer execution of PRE + Job A circuits built from a throwaway re-blinded instance
     via integrated USER_PACKAGE (s4a_layout + s4b_prepare + hwlib.make_sampler(..., offline=True))
  4. hwlib.score_layout exact K-median-x1.5 (176.6 / 90.6 us) verification against integrated DRAFT.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time

PY = sys.executable
HERE = os.path.dirname(os.path.abspath(__file__))
INT = os.path.dirname(HERE)
W15 = os.path.dirname(INT)
R6 = os.path.dirname(W15)
PKG = os.path.join(W15, "USER_PACKAGE")
G = os.path.join(PKG, "guide", "ref")
REG = os.path.join(W15, "campaign_v4_3_DRAFT.json")
REG_SHA_FILE = os.path.join(W15, "campaign_v4_3_DRAFT.sha256")


def load_py(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    with open(path, "rb") as fh:
        raw = fh.read()
    exec(compile(raw, path, "exec", dont_inherit=True), mod.__dict__)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()

    scr = os.path.abspath(a.scratch)
    if os.path.exists(scr):
        shutil.rmtree(scr)
    tmp_dir = os.path.join(scr, "tmp")
    pfx = os.path.join(scr, "empty_pycache")
    home_dir = os.path.join(scr, "home")
    for d in (tmp_dir, pfx, home_dir):
        os.makedirs(d, exist_ok=True)
    os.chmod(pfx, 0o700)

    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": home_dir,
        "TMPDIR": tmp_dir,
        "OMP_NUM_THREADS": "2",
        "VECLIB_MAXIMUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "2",
        "PYTHONDONTWRITEBYTECODE": "1",
    }

    def run_cli(script_path: str, *args: str) -> tuple[int, str]:
        cmd = [PY, "-I", "-B", "-X", f"pycache_prefix={pfx}", script_path, *args]
        r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=scr)
        return r.returncode, r.stdout + r.stderr

    reg_sha = open(REG_SHA_FILE).read().split()[0]
    reg = json.load(open(REG))

    # Create throwaway re-blinded instance + rehearsal workspace for verified CLI execution
    inst = os.path.join(scr, "inst")
    rc, out = run_cli(os.path.join(PKG, "secrets", "reblind_v4x.py"), "prepare",
                      "--registration", REG, "--registration-sha256", reg_sha, "--out", inst)
    assert rc == 0, out[-1200:]
    derived_sha = json.load(open(os.path.join(inst, "INSTANCE.json")))["derived_sha256"]

    ws = os.path.join(scr, "ws_aer")
    rc, out = run_cli(os.path.join(G, "s0_preflight.py"), "--ws", ws, "--rehearsal",
                      "--instance", inst, "--campaign-sha256", derived_sha)
    assert rc == 0 and "PREFLIGHT OK" in out, out[-1200:]

    res = {}

    # 1. api_smoke.py offline (real Qiskit Aer via verified_run)
    rc, out = run_cli(os.path.join(G, "api_smoke.py"), "--ws", ws, "offline")
    ok_api = rc == 0 and "OFFLINE SMOKE PASS" in out
    res["api_smoke_offline"] = dict(ok=ok_api, rc=rc, tail=out.strip().splitlines()[-4:])
    print(f"[{'ok' if ok_api else 'FAIL'}] api_smoke offline: rc={rc}")

    # 2. s3_probe.py offline --job P1 (real Qiskit Aer P1 probe via verified_run)
    rc, out = run_cli(os.path.join(G, "s3_probe.py"), "--ws", ws, "offline", "--job", "P1")
    p1_off_path = os.path.join(ws, "operator", "probe", "P1_offline_report.json")
    p1_rep = json.load(open(p1_off_path)) if os.path.exists(p1_off_path) else {}
    f8 = ((p1_rep.get("report") or {}).get("checks") or {}).get("F8_mcm_readout_control") or {}
    ok_p1 = (
        rc == 0
        and (p1_rep.get("report") or {}).get("verdict") == "PASS"
        and f8.get("ok") is True
        and f8.get("other_placement_advised") is False
        and sorted((f8.get("counts") or {}).keys()) == ["first_0", "first_1", "fresh_0", "fresh_1", "pooled_0", "pooled_1"]
        and all(v == 0 for v in (f8.get("counts") or {}).values())
    )
    res["s3_probe_offline_P1"] = dict(
        ok=ok_p1, rc=rc, verdict=(p1_rep.get("report") or {}).get("verdict"),
        f8_counts=f8.get("counts"), f8_do_not_start_counts=f8.get("do_not_start_counts"),
        tail=out.strip().splitlines()[-3:],
    )
    print(f"[{'ok' if ok_p1 else 'FAIL'}] s3_probe offline P1: rc={rc}")

    # 3. Real Qiskit Aer circuit transpilation + execution of Job A (KAT2, KAT3, KF, CALA..CALD) via integrated USER_PACKAGE
    hw = load_py(os.path.join(G, "hwlib.py"), "hwlib")
    s4b = load_py(os.path.join(G, "s4b_prepare.py"), "s4b_prepare")
    cfg = hw.load_config(ws, verify=False)
    camp, _, _ = hw.load_campaign(cfg)
    backend = hw.fake_heavy_hex_backend()
    # Pick a valid 5-qubit T5 layout from the fake heavy-hex backend using hw.find_t5_layouts
    snap = hw.snapshot_backend(backend, "aer_fake_heavy_hex")
    w = hw.edge_weights_from_qasm(os.path.join(inst, "operator", "circuits"),
                                  [p["id"] for j in camp["jobs"] if j["name"] == "A" for p in j["pubs"]])
    layouts = hw.find_t5_layouts(backend, snap, w, hw.settings(camp))
    assert layouts and layouts[0]["ok"], f"no valid T5 layout found: {layouts[:2]}"
    best_emb = tuple(layouts[0]["physical_qubits"])

    # Transpile Job A circuits to ISA and run through Aer SamplerV2 (shots=256 smoke for fast exact check)
    jobA = next(j for j in camp["jobs"] if j["name"] == "A")
    isa_pubs = []
    for pub in jobA["pubs"]:
        qasm_path = os.path.join(inst, "operator", "circuits", f"{pub['id']}.qasm")
        qc = hw.load_qasm_circuit(qasm_path, pub["id"])
        isa_qc = s4b.transpile_circuit(qc, backend, list(best_emb), hw.settings(camp))
        isa_pubs.append((isa_qc, None, 256))
    sampler, opts = hw.make_sampler(backend, camp, 30, {}, offline=True)
    aer_res = sampler.run(isa_pubs).result()
    pub_checks = []
    for pub, pr in zip(jobA["pubs"], aer_res):
        regs = [k for k in ("ca", "cb") if hasattr(pr.data, k)]
        n_sh = pr.data.ca.num_shots if hasattr(pr.data, "ca") else 0
        pub_checks.append(dict(role=pub["role"], regs=regs, shots=n_sh, ok=(regs == ["ca", "cb"] and n_sh == 256)))
    ok_circ = len(pub_checks) == len(jobA["pubs"]) and all(c["ok"] for c in pub_checks)
    res["aer_jobA_circuits_smoke"] = dict(
        ok=ok_circ, n_pubs=len(pub_checks), layout_ok=layouts[0]["ok"],
        layout_inside_sim_region=layouts[0]["inside_simulated_region"],
        all_pubs_have_ca_cb_256=ok_circ,
    )
    print(f"[{'ok' if ok_circ else 'FAIL'}] aer_jobA_circuits_smoke: {len(pub_checks)} pubs")

    # 4. hwlib.score_layout exact K-median-x1.5 (176.6 / 90.6) check on integrated DRAFT
    emb = (2, 3, 4, 16, 23)
    wt = {"2-3": 100.0, "3-4": 100.0, "3-16": 100.0, "16-23": 30.0}
    def mk_snap(t1, t2):
        qs = {str(q): dict(t1_us=t1, t2_us=t2, measure_error=0.0225, sx_error=3.75e-4, x_error=3.75e-4) for q in emb}
        es = {k: dict(error=3.345e-3, duration_s=68e-9) for k in wt}
        return dict(qubits=qs, edges=es)
    r_x15 = hw.score_layout(mk_snap(265.0 / 1.5, 136.0 / 1.5), emb, wt, hw.settings(reg))
    r_edge = hw.score_layout(mk_snap(176.6, 90.6), emb, wt, hw.settings(reg))
    r_below = hw.score_layout(mk_snap(176.59, 90.59), emb, wt, hw.settings(reg))
    ok_lay = (
        r_x15["inside_simulated_region"] is True
        and r_edge["inside_simulated_region"] is True
        and r_below["inside_simulated_region"] is False
        and any("176.6" in m for m in r_below["outside_reasons"])
        and any("90.6" in m for m in r_below["outside_reasons"])
    )
    res["layout_sim_region_floor"] = dict(
        ok=ok_lay,
        x15_inside=r_x15["inside_simulated_region"],
        floor_176_6_90_6_inside=r_edge["inside_simulated_region"],
        below_176_59_90_59_inside=r_below["inside_simulated_region"],
    )
    print(f"[{'ok' if ok_lay else 'FAIL'}] layout_sim_region_floor")

    left_pyc = len(os.listdir(pfx))
    left_tmp = len([d for d in os.listdir(tmp_dir) if d.startswith("r6_pyc_")])
    ok_clean = left_pyc == 0 and left_tmp == 0
    res["pycache_and_tmp_clean"] = dict(ok=ok_clean, left_pyc=left_pyc, left_tmp=left_tmp)

    summary = dict(
        format="v43-integrate-aer-smoke/1",
        draft_sha256=reg_sha,
        ok=all(v["ok"] for v in res.values()),
        seconds=round(time.time() - t0, 1),
        checks=res,
    )
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(summary, fh, indent=1)
    print(json.dumps({"ok": summary["ok"], "seconds": summary["seconds"],
                      "checks": {k: v["ok"] for k, v in res.items()}}, indent=1))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
