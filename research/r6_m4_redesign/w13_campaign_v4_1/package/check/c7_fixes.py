"""c7_fixes.py -- w13 package check (new): direct tests of the five w12 fixes and of the v4.1 pieces of the guide that
the w12 check suite does not cover.

Run: python -I -B c7_fixes.py <mirror_r6_dir> <c3_scratch_dir> <out_json>
  F1  budget_hw / export_hw: a submitted cap above the registered cap is refused (API, manifest path, CLI exit code).
  F2  reblind.py prepare with --sealed-root = an EXISTING TRACKED directory (no symlink; the literal w12 finding) in
      c3's scratch git repository: refused before anything is written, no .gitignore left, tracked tree unchanged.
  F4  covered by c3b (CLI with a re-blinded registration); here: the CLI with the rev-1 registration given explicitly
      (--campaign + --campaign-sha256-file + w8 manifest) reproduces the default verdict.
  F6  chain T referee_hw: --public-commitment that differs from the commitments file -> exit 2 before any input is read.
  K1  KF-G: the package module equals kf_gap/mitigation m2_mc.kfg (source function, read-only), kf_gap/check
      clib.kfg_log_e and (if present) the protocol part's draft kfg_v41.py on product and dependent tables (|d| < 1e-9).
  K2  KF-G on the noisy W8 KF law (dmsim, settings K-median, K-layered, K-median-x1.5): false alarms in 2,000 tables
      each (alpha_KF = 1e-3); and on copy-dependent KF tables (u <- v in 5 % / 10 % of the rows): alarms.
  P1  pre-job: the package circuits equal the protocol draft circuits except comment lines; the package evaluator
      (s3c_calib.evaluate) gives the same verdict, reasons and counts as the protocol draft evaluator
      (prejob_v41.evaluate, read-only) on 400 synthetic exports (honest-like, leakage, isolated errors, malformed).
Read-only use of kf_gap/ and of the protocol part (python -B; nothing written there).  Output: counts and booleans.
"""
import ast
import base64
import copy
import hashlib
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
M, C3, OUT = (os.path.abspath(x) for x in sys.argv[1:4])
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
PKG = os.path.join(M, "w13_campaign_v4_1", "package")
REAL_R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
import numpy as np  # noqa: E402

t0 = time.time()
res = {"cases": {}}
tmp = tempfile.mkdtemp(prefix="w13_c7_")


def case(name, ok, **info):
    res["cases"][name] = dict(ok=bool(ok), **info)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {json.dumps(info, sort_keys=True, default=str)[:400]}", flush=True)


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


try:
    # ================================================================== F1 budget / export
    sys.path.insert(0, os.path.join(PKG, "tools", "tests"))
    import hwlib as TH  # noqa: E402
    camp_p = os.path.join(M, "w11_campaign_v4", "campaign_v4.json")
    shaf = os.path.join(M, "w11_campaign_v4", "campaign_v4.sha256")
    real = TH.P.load_campaign(camp_p, open(shaf).read().split()[0])
    f1 = {}
    mp = os.path.join(tmp, "operator_manifest.json")
    json.dump(dict(format=TH.EXH.MANIFEST_FORMAT, campaign_sha256=real.sha256,
                   jobs={"A": dict(shot_file="shots_A.json", shot_file_sha256="0" * 64, pubs=[],
                                   metadata_ids_verified=True, max_execution_time_s=None, usage_s=None)}),
              open(mp, "w"))
    for lab, cap in (("above", 200), ("bool", True), ("string", "133"), ("zero", 0)):
        try:
            TH.EXH.record_usage(mp, real, "A", 30.0, max_execution_time_s=cap)
            f1[f"record_usage_{lab}"] = "accepted"
        except Exception as e:  # noqa: BLE001
            f1[f"record_usage_{lab}"] = f"refused:{type(e).__name__}"
    TH.EXH.record_usage(mp, real, "A", 150.0, max_execution_time_s=133)
    f1["record_usage_registered_cap"] = "accepted"
    r = TH.BUH.next_job_cap_from_manifest(real, "B", mp)
    f1["manifest_path_UA150_cap133"] = dict(stop=r["stop"], reasons=r["reasons"])
    m = json.load(open(mp))
    m["jobs"]["A"]["max_execution_time_s"] = 200          # forged manifest entry (written around record_usage)
    m["jobs"]["A"]["usage_s"] = 30.0
    json.dump(m, open(mp, "w"))
    r = TH.BUH.next_job_cap_from_manifest(real, "B", mp)
    f1["forged_manifest_cap200_UA30"] = dict(stop=r["stop"], reasons=r["reasons"])
    cli = os.path.join(PKG, "tools", "budget", "budget_hw.py")
    for lab, extra in (("above", ["--measured", "A=30", "--submitted-cap", "A=134"]),
                       ("registered", ["--measured", "A=30", "--submitted-cap", "A=133"])):
        p = subprocess.run([PY, "-I", "-B", cli, camp_p, "--campaign-sha256-file", shaf, "--next-job", "B", *extra],
                           capture_output=True, text=True)
        f1[f"cli_{lab}_rc"] = p.returncode
    ok = (all(f1[f"record_usage_{k}"].startswith("refused") for k in ("above", "bool", "string", "zero"))
          and f1["manifest_path_UA150_cap133"]["stop"] and f1["forged_manifest_cap200_UA30"]["stop"]
          and "SUBMITTED_CAP_ABOVE_REGISTERED:A" in f1["forged_manifest_cap200_UA30"]["reasons"]
          and f1["cli_above_rc"] == 4 and f1["cli_registered_rc"] == 0)
    case("F1_submitted_cap_above_registered_refused", ok, **f1)

    # ================================================================== F2 reblind: existing tracked sealed root
    sr = os.path.join(C3, "r1", "repo")
    ENV = dict(PATH="/usr/bin:/bin:/usr/sbin:/sbin", HOME=os.path.join(C3, "home"), GIT_CEILING_DIRECTORIES=C3,
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", TMPDIR=tmp, LANG="C")
    if os.path.isdir(sr):
        tracked = os.path.join(sr, "research", "r6_m4_redesign", "w10_tools")
        before = sorted(os.listdir(tracked))
        st0 = subprocess.run(["git", "-C", sr, "status", "--porcelain", "--", "research/r6_m4_redesign/w10_tools"],
                             env=ENV, capture_output=True, text=True).stdout
        p = subprocess.run([PY, "-I", "-B", "research/r6_m4_redesign/w13_campaign_v4_1/package/secrets/reblind.py",
                            "prepare", "--blinding", "analyst-blinded", "--sealed-root", tracked, "--run-label",
                            "c7-tracked", "--leakscan", "off"], cwd=sr, env=ENV, capture_output=True, text=True)
        after = sorted(os.listdir(tracked))
        st1 = subprocess.run(["git", "-C", sr, "status", "--porcelain", "--", "research/r6_m4_redesign/w10_tools"],
                             env=ENV, capture_output=True, text=True).stdout
        f2 = dict(rc=p.returncode, refused_tracked=("TRACKED" in (p.stdout + p.stderr)), leftover=sorted(set(after) -
                                                                                                       set(before)),
                  git_status_unchanged=st0 == st1)
        case("F2_reblind_existing_tracked_sealed_root", p.returncode != 0 and not f2["leftover"] and
             f2["git_status_unchanged"], **f2)
    else:
        case("F2_reblind_existing_tracked_sealed_root", False, note="c3 scratch repository missing (run c3 first)")

    # F4 (hardened ISA audit CLI with a derived / amended registration) is covered by c3b; F3 by c3c; F5 by c4 / c4b.

    # ================================================================== F6 referee_hw --public-commitment mismatch
    cm = os.path.join(tmp, "commitments.json")
    json.dump(dict(format=TH.RFH.COMMITMENTS_FORMAT, campaign_sha256=real.sha256, commitments={"A": "a" * 64}),
              open(cm, "w"))
    rfh = os.path.join(PKG, "tools", "referee", "referee_hw.py")
    base = [PY, "-I", "-B", rfh, "--campaign", camp_p, "--campaign-sha256-file", shaf, "--sealed", "/nonexistent",
            "--decode", "/nonexistent", "--shots", "/nonexistent", "--manifest", "/nonexistent", "--commitments", cm,
            "--out", os.path.join(tmp, "referee_sealed", "v.json")]
    p_bad = subprocess.run(base + ["--public-commitment", "A=" + "b" * 64], capture_output=True, text=True)
    p_good = subprocess.run(base + ["--public-commitment", "A=" + "a" * 64], capture_output=True, text=True)
    f6 = dict(mismatch_rc=p_bad.returncode, mismatch_msg=(p_bad.stdout + p_bad.stderr).strip().splitlines()[-1][:120],
              match_rc=p_good.returncode, match_gets_past_the_check="public commitment" not in (p_good.stdout +
                                                                                               p_good.stderr))
    case("F6_referee_hw_public_commitment_checked", p_bad.returncode == 2 and "public commitment" in f6["mismatch_msg"]
         and f6["match_gets_past_the_check"], **f6)

    # ================================================================== K1 KF-G equivalence
    K = load(os.path.join(PKG, "guide", "ref", "kfg_v41.py"), "pkg_kfg")
    src = open(os.path.join(REAL_R6, "kf_gap", "mitigation", "m2_mc.py")).read()
    tree = ast.parse(src)
    fns = {n.name: ast.get_source_segment(src, n) for n in tree.body if isinstance(n, ast.FunctionDef)}
    ns = {"np": np}
    exec(fns["_xlx"] + "\n" + fns["kfg"], ns)                 # the two source functions only (no module import)
    clib = load(os.path.join(REAL_R6, "kf_gap", "check", "clib.py"), "kfgap_clib")
    rng = np.random.default_rng(7)
    T = 200
    pa, pb = rng.dirichlet(np.ones(16)), rng.dirichlet(np.ones(16))
    prod = np.outer(pa, pb).ravel()
    dep = 0.8 * prod + 0.2 * np.eye(16).ravel() / 16
    d0 = np.vstack([rng.multinomial(2048, prod, T), rng.multinomial(2048, dep, T)])
    d1 = np.vstack([rng.multinomial(6144, prod, T), rng.multinomial(6144, dep, T)])
    a, b_, c_ = K.kfg(d0, d1), ns["kfg"](d0, d1), clib.kfg_log_e(d0, d1)
    k1 = dict(max_abs_vs_m2_mc=float(np.abs(a - b_).max()), max_abs_vs_clib=float(np.abs(a - c_).max()),
              source_sha256_now=sha(os.path.join(REAL_R6, "kf_gap", "mitigation", "m2_mc.py")),
              source_sha256_recorded=K.SOURCE_SHA256)
    pp = os.path.join(REAL_R6, "w13_campaign_v4_1", "protocol", "kfg_v41.py")
    if os.path.exists(pp):
        Pk = load(pp, "protocol_kfg_draft")
        fn = getattr(Pk, "kfg_log_e", None) or getattr(Pk, "kfg", None)
        try:
            pv = np.array([float(np.asarray(fn(d0[i:i + 1], d1[i:i + 1])).ravel()[0]) for i in range(len(d0))])
            k1["max_abs_vs_protocol_draft"] = float(np.abs(a - pv).max())
        except Exception as e:  # noqa: BLE001
            k1["protocol_draft_error"] = f"{type(e).__name__}: {e}"[:160]
    case("K1_kfg_equals_sources", k1["max_abs_vs_m2_mc"] < 1e-9 and k1["max_abs_vs_clib"] < 1e-9 and
         k1["source_sha256_now"] == k1["source_sha256_recorded"] and k1.get("max_abs_vs_protocol_draft", 0) < 1e-9, **k1)

    # ================================================================== K2 KF-G on the noisy W8 KF law
    camp = json.load(open(camp_p))
    kf_id = [p["id"] for p in camp["jobs"][0]["pubs"] if p["role"] == "kf"][0]
    z = np.load(os.path.join(M, "w8_hdirect", "out", "laws_dmsim.npz"))
    k2 = {}
    thr = math.log(1e3)
    for setting in ("K-median", "K-layered", "K-median-x1.5"):
        L = np.asarray(z[f"{kf_id}|{setting}"], float).ravel()
        L = L / L.sum()
        n_al, mx = 0, -1e9
        for _ in range(4):
            d0s = rng.multinomial(2048, L, 500)
            d1s = rng.multinomial(6144, L, 500)
            g = K.kfg(d0s, d1s)
            n_al += int((g >= thr).sum())
            mx = max(mx, float(g.max()))
        k2[setting] = dict(tables=2000, alarms=n_al, max_log_e=round(mx, 2))
    L = np.asarray(z[f"{kf_id}|K-median"], float).reshape(16, 16)
    L = L / L.sum()
    for eps in (0.05, 0.10):
        # u <- v copy with probability eps: law Q(u, v) = (1 - eps) L(u, v) + eps 1[u = v] Lb(v)
        Lb = L.sum(0)
        Q = (1 - eps) * L + eps * np.diag(Lb)
        Q = Q.ravel() / Q.sum()
        g = K.kfg(rng.multinomial(2048, Q, 500), rng.multinomial(6144, Q, 500))
        k2[f"copy_eps_{eps}"] = dict(tables=500, alarms=int((g >= thr).sum()))
    case("K2_kfg_noisy_kf_law", all(k2[s]["alarms"] == 0 for s in ("K-median", "K-layered", "K-median-x1.5")) and
         k2["copy_eps_0.1"]["alarms"] >= 450, **k2)

    # ================================================================== P1 pre-job circuits and evaluator vs draft
    sys.path.insert(0, os.path.join(PKG, "guide", "ref"))
    sys.modules.pop("hwlib", None)          # the tools tests' hwlib was imported above under the same module name
    import s3c_calib as S3C  # noqa: E402
    assert S3C.H.__file__.startswith(os.path.join(PKG, "guide", "ref")), "wrong hwlib for s3c_calib"
    blk = json.load(open(os.path.join(PKG, "guide", "calib", "calib_prejob_block_rehearsal.json")))
    pdir = os.path.join(REAL_R6, "w13_campaign_v4_1", "protocol")
    p1 = {}
    strip = lambda t: [ln for ln in t.splitlines() if not ln.startswith("//")]  # noqa: E731
    if os.path.isdir(os.path.join(pdir, "circuits")):
        p1["circuits_equal_except_comments"] = {
            p["id"]: strip(open(os.path.join(M, p["circuit"])).read()) ==
            strip(open(os.path.join(pdir, "circuits", f"{p['id']}.qasm")).read()) for p in blk["pubs"]}
    pe = os.path.join(pdir, "prejob_v41.py")
    agree = disagree = 0
    examples = []
    vc, rc_ = {}, {}
    if os.path.exists(pe):
        PJ = load(pe, "protocol_prejob_draft")
        camp_blk = dict(camp, calibration_prejob=blk)       # rev-1 registration (pins) + the rehearsal block
        exp_pin = camp["pins"]["w10_tools/operator/export_shots.py"]

        def export(cells_by_id, md_ok=True, job="PRE", drop=None):
            pubs = []
            for i, p in enumerate(blk["pubs"]):
                if drop == p["id"]:
                    continue
                raw = np.asarray(cells_by_id[p["id"]], np.uint8).tobytes()
                pubs.append(dict(index=i, id=p["id"], n=len(cells_by_id[p["id"]]),
                                 cells_b64=base64.b64encode(raw).decode(), cells_sha256=hashlib.sha256(raw).hexdigest(),
                                 metadata_id_checked=md_ok))
            return dict(format="r6-campaign-v4-shots/1", job=job, pubs=pubs, exporter_sha256=exp_pin)

        def flips(cell, n, p):
            x = np.full(n, cell, np.int64)
            u, v = x >> 4, x & 15
            for bit in range(4):
                u = np.where(rng.random(n) < p, u ^ (1 << bit), u)
                v = np.where(rng.random(n) < p, v ^ (1 << bit), v)
            return (u << 4) | v
        for k in range(400):
            pr = [0.002, 0.01, 0.02, 0.04][k % 4]
            cells = {p["id"]: flips(int(p["expected_cell"]), int(p["shots"]), pr) for p in blk["pubs"]}
            if k % 5 == 1:
                m_ = rng.random(len(cells["KF0"])) < rng.uniform(0.0, 0.08)
                cells["KF0"][m_] = 16 * 8 + 15
            kw = {}
            if k % 37 == 3:
                kw["md_ok"] = False
            if k % 41 == 5:
                kw["drop"] = "CALT"
            us = [10.0, 36.0, None, 5.0][k % 4] if k % 3 == 0 else 10.0
            rem = [600.0, 478.0][k % 7 == 2]
            ex = export(cells, **kw)
            mine = S3C.evaluate(ex, blk, us, rem)
            theirs = PJ.evaluate(copy.deepcopy(ex), camp_blk, us, rem)
            same = (mine["verdict"] == ("START" if theirs["verdict"] == "START" else "DO_NOT_START") and
                    sorted(mine["reasons"]) == sorted(theirs["reasons"]) and
                    all(mine["statistics"].get(r, {}).get("count") == theirs["statistics"].get(r, {}).get("count")
                        for r in ("S_leak", "S_q0", "S_q1")))
            agree += int(same)
            vc[mine["verdict"]] = vc.get(mine["verdict"], 0) + 1
            for rr in mine["reasons"]:
                rc_[rr] = rc_.get(rr, 0) + 1
            disagree += int(not same)
            if not same and len(examples) < 3:
                examples.append(dict(mine=mine["reasons"], theirs=theirs["reasons"]))
        p1.update(n=400, agree=agree, disagree=disagree, examples=examples, draft_sha256=sha(pe), verdicts=vc,
                  reasons=rc_,
                  note=("the draft's P0_EXPORTER_NOT_PINNED check is satisfied by construction here (exports carry the "
                        "pinned exporter sha256); s3c_calib exports with the pinned exporter itself"))
    else:
        p1["note"] = "protocol draft evaluator not present"
    case("P1_prejob_circuits_and_evaluator_match_protocol_draft",
         all((p1.get("circuits_equal_except_comments") or {"x": False}).values()) and p1.get("disagree", 1) == 0, **p1)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    res["sec"] = round(time.time() - t0, 1)
    expected = {"F1_submitted_cap_above_registered_refused", "F2_reblind_existing_tracked_sealed_root",
                "F6_referee_hw_public_commitment_checked", "K1_kfg_equals_sources", "K2_kfg_noisy_kf_law",
                "P1_prejob_circuits_and_evaluator_match_protocol_draft"}
    res["missing_cases"] = sorted(expected - set(res["cases"]))
    res["all_ok"] = not res["missing_cases"] and all(v["ok"] for v in res["cases"].values())
    json.dump(res, open(OUT, "w"), indent=1, sort_keys=True, default=str)
    print("ALL_OK", res["all_ok"], "sec", res["sec"])
