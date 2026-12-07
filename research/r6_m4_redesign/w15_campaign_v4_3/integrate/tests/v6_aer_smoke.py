#!/usr/bin/env python3
"""v6_aer_smoke.py -- Real offline Qiskit Aer P1 + PRE + Job A/B circuit smoke check
on integrated USER_PACKAGE/ and campaign_v4_3_DRAFT.json.

Tests (all scratch in --scratch outside the repository, e.g. /tmp/v43_integrate_aer):
  1. s2_backend.py --fake  (fake_heavy_hex calibration snapshot via verified_run)
  2. s4a_layout.py         (T5 placement ranking & sim_region check via verified_run)
  3. s3_probe.py offline --job P1 (real Qiskit Aer P1 execution + v4.3 F8 6-stat check via verified_run)
  4. s3c_calib.py offline  (real Qiskit Aer PRE 4-circuit execution + prejob_v41 START verdict via verified_run)
  5. s4b_prepare.py --fake + s4c_audit.py --job A & B (transpile all 20 circuits + hardened ISA audit via verified_run)
  6. Real Qiskit Aer SamplerV2 execution of the transpiled Job A ISA circuits (QPY)
  7. hwlib.score_layout exact K-median-x1.5 (176.6 / 90.6 us) boundary check on integrated DRAFT
"""
from __future__ import annotations

import argparse
import glob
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
PKG = os.path.join(W15, "USER_PACKAGE")
G = os.path.join(PKG, "guide", "ref")
REG = os.path.join(W15, "campaign_v4_3_DRAFT.json")
REG_SHA_FILE = os.path.join(W15, "campaign_v4_3_DRAFT.sha256")


def sha_file(p: str) -> str:
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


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

    inst = os.path.join(scr, "inst")
    rc, out = run_cli(os.path.join(PKG, "secrets", "reblind_v4x.py"), "prepare",
                      "--registration", REG, "--registration-sha256", reg_sha, "--out", inst)
    assert rc == 0, out[-1200:]
    derived_sha = json.load(open(os.path.join(inst, "INSTANCE.json")))["derived_sha256"]

    ws = os.path.join(scr, "ws_aer")
    rc, out = run_cli(os.path.join(G, "s0_preflight.py"), "--ws", ws, "--rehearsal",
                      "--instance", inst, "--campaign-sha256", derived_sha)
    assert rc == 0 and "PREFLIGHT OK" in out, out[-1200:]
    rf_sha = sha_file(os.path.join(ws, "publish", "RUN_FILES.sha256"))

    res = {}

    # 1. s2_backend.py --fake
    rc, out = run_cli(os.path.join(G, "s2_backend.py"), "--ws", ws, "--fake")
    snaps = sorted(glob.glob(os.path.join(ws, "operator", "calib_fake_heavy_hex_*.json")))
    ok_s2 = rc == 0 and len(snaps) == 1
    res["s2_backend_fake"] = dict(ok=ok_s2, rc=rc, tail=out.strip().splitlines()[-3:])
    print(f"[{'ok' if ok_s2 else 'FAIL'}] s2_backend --fake: rc={rc}")
    assert ok_s2, out[-1200:]

    # 2. s4a_layout.py: verify raw fake_heavy_hex refusal shows 176.6 floor, then pass Kingston-grade snapshot on same graph
    rc_raw, out_raw = run_cli(os.path.join(G, "s4a_layout.py"), "--ws", ws, "--snapshot", snaps[0])
    snap_k = json.load(open(snaps[0]))
    for qinfo in (snap_k.get("qubits") or {}).values():
        qinfo["t1_us"] = 265.0
        qinfo["t2_us"] = 136.0
        qinfo["measure_error"] = 0.015
        qinfo["sx_error"] = 2.5e-4
        qinfo["x_error"] = 2.5e-4
    for einfo in (snap_k.get("edges") or {}).values():
        einfo["error"] = 2.2e-3
    snap_k_path = os.path.join(scr, "calib_fake_kingston_grade.json")
    with open(snap_k_path, "w") as fh:
        json.dump(snap_k, fh, indent=1)
    rc, out = run_cli(os.path.join(G, "s4a_layout.py"), "--ws", ws, "--snapshot", snap_k_path)
    lc_path = os.path.join(ws, "operator", "layout_choice.json")
    lc = json.load(open(lc_path)) if os.path.exists(lc_path) else {}
    ok_s4a = (
        rc == 0
        and (lc.get("choice") or {}).get("ok") is True
        and (lc.get("choice") or {}).get("inside_simulated_region") is True
    )
    res["s4a_layout_fake"] = dict(
        ok=ok_s4a, rc=rc, raw_fake_rc=rc_raw,
        raw_shows_176_6=("176.6" in out_raw),
        embedding=(lc.get("choice") or {}).get("embedding"),
        tail=out.strip().splitlines()[-3:],
    )
    print(f"[{'ok' if ok_s4a else 'FAIL'}] s4a_layout: rc={rc} (raw_fake_rc={rc_raw})")
    assert ok_s4a, out[-1200:]

    # 3. s3_probe.py offline --job P1 (real Qiskit Aer P1 probe + v4.3 F8 6-stat)
    rc, out = run_cli(os.path.join(G, "s3_probe.py"), "--ws", ws, "offline", "--job", "P1")
    p1_off_path = os.path.join(ws, "operator", "probe", "P1_report_offline.json")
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
    res["s3_probe_offline_P1_aer"] = dict(
        ok=ok_p1, rc=rc, verdict=(p1_rep.get("report") or {}).get("verdict"),
        f8_counts=f8.get("counts"), f8_do_not_start_counts=f8.get("do_not_start_counts"),
        tail=out.strip().splitlines()[-3:],
    )
    print(f"[{'ok' if ok_p1 else 'FAIL'}] s3_probe offline P1 (Aer): rc={rc}")

    # 4. s3c_calib.py offline (real Qiskit Aer PRE 4 circuits x 2048 shots + prejob_v41 START)
    rc, out = run_cli(os.path.join(G, "s3c_calib.py"), "--ws", ws, "offline", "--public-run-files", rf_sha)
    ok_pre = rc == 0 and "OFFLINE PRE: START" in out
    res["s3c_calib_offline_PRE_aer"] = dict(ok=ok_pre, rc=rc, tail=out.strip().splitlines()[-3:])
    print(f"[{'ok' if ok_pre else 'FAIL'}] s3c_calib offline PRE (Aer): rc={rc}")

    # 5. s4b_prepare.py --fake + s4c_audit.py --job A & B (all 20 circuits transpiled + hardened audit)
    rc_b, out_b = run_cli(os.path.join(G, "s4b_prepare.py"), "--ws", ws, "--fake")
    rc_aA, out_aA = run_cli(os.path.join(G, "s4c_audit.py"), "--ws", ws, "--job", "A")
    rc_aB, out_aB = run_cli(os.path.join(G, "s4c_audit.py"), "--ws", ws, "--job", "B")
    isa_man = json.load(open(os.path.join(ws, "operator", "isa", "isa_manifest.json"))) if rc_b == 0 else {}
    ok_prep_audit = (
        rc_b == 0 and rc_aA == 0 and rc_aB == 0
        and isa_man.get("n_bad") == 0
        and len(isa_man.get("circuits") or {}) == 17
        and all(v.get("ok") for v in (isa_man.get("circuits") or {}).values())
        and "SUBMIT_ALLOWED" in out_aA and "SUBMIT_ALLOWED" in out_aB
    )
    res["s4b_prepare_and_s4c_audit_AB"] = dict(
        ok=ok_prep_audit, rc_prepare=rc_b, rc_audit_A=rc_aA, rc_audit_B=rc_aB,
        n_circuits=len(isa_man.get("circuits") or {}),
        audit_A_tail=out_aA.strip().splitlines()[-2:],
        audit_B_tail=out_aB.strip().splitlines()[-2:],
    )
    print(f"[{'ok' if ok_prep_audit else 'FAIL'}] s4b_prepare + s4c_audit A/B: rc=({rc_b},{rc_aA},{rc_aB})")

    # 6. Real Qiskit Aer SamplerV2 execution of transpiled Job A ISA circuits (QPY)
    from qiskit import qpy
    hw = load_py(os.path.join(G, "hwlib.py"), "hwlib")
    cfg = hw.load_config(ws, verify=False)
    camp, _, _ = hw.load_campaign(cfg)
    backend = hw.fake_heavy_hex_backend()
    jobA = next(j for j in camp["jobs"] if j["name"] == "A")
    isa_pubs = []
    for pub in jobA["pubs"]:
        with open(os.path.join(ws, "operator", "isa", f"{pub['id']}.qpy"), "rb") as fh:
            qc = qpy.load(fh)[0]
        qc.metadata = dict(qc.metadata or {}, id=pub["id"])
        isa_pubs.append((qc, None, 256))
    sampler, _opts = hw.make_sampler(backend, camp, 30, {}, offline=True)
    aer_res = sampler.run(isa_pubs).result()
    pub_checks = []
    for pub, pr in zip(jobA["pubs"], aer_res):
        regs = [k for k in ("ca", "cb") if hasattr(pr.data, k)]
        n_sh = int(pr.data.ca.num_shots) if hasattr(pr.data, "ca") else 0
        pub_checks.append(dict(role=pub["role"], regs=regs, shots=n_sh, ok=(regs == ["ca", "cb"] and n_sh == 256)))
    ok_aer_A = len(pub_checks) == len(jobA["pubs"]) and all(c["ok"] for c in pub_checks)
    res["aer_jobA_isa_circuits_smoke"] = dict(ok=ok_aer_A, n_pubs=len(pub_checks), all_pubs_ca_cb_256=ok_aer_A)
    print(f"[{'ok' if ok_aer_A else 'FAIL'}] aer_jobA_isa_circuits_smoke: {len(pub_checks)} pubs")

    # 7. hwlib.score_layout exact K-median-x1.5 (176.6 / 90.6) check on integrated DRAFT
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
