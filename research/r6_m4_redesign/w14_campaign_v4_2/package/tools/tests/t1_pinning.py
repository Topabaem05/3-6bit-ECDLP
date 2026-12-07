"""t1_pinning.py -- item (1): the campaign sha256 check is MANDATORY at every hardened entry point.

(a) pinning primitives: missing / malformed / wrong sha refused; pinned file (shasum format) accepted; explicit and
    file disagreeing refused; tampered file refused; a plain dict refused; an in-memory edit after loading refused.
(b) every entry point (export_hw.prepare_pubs / export_shots, run_analyst check/run + CLI, referee_hw API + CLI,
    budget_hw API + CLI) refuses without the sha256, with a wrong one, and with a campaign file changed on disk.
(c) the REAL frozen registration (w11_campaign_v4/campaign_v4.json rev 1, read only) is accepted with its published
    pinned file campaign_v4.sha256, refused with any other sha; budget tables equal the frozen budget.py; the frozen
    analyst package (byte-identical copies) + the real analyst view + the real allow-list pass the pre-run allow-list
    check (run_analyst --check-only) -- i.e. the hardened tools work under rev 1 without changing the analyst pins.
(d) contrast: the frozen analyst without the sha256 accepts a campaign whose order-guard constant was changed.
Output: out/t1_pinning.json (aggregates only)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import hwlib as H  # noqa: E402

t0 = time.time()
tmp = tempfile.mkdtemp(prefix="w12_t1_")
res = {}
P = H.P


def cli(script, args):
    p = subprocess.run([H.PY, "-I", "-B", os.path.join(H.TOOLS, script)] + args, capture_output=True, text=True,
                       env={"OMP_NUM_THREADS": "1", "PATH": "/usr/bin:/bin"})
    return p.returncode


try:
    fx = H.build_fixture(os.path.join(tmp, "fx"), H.seed_of("t1"))
    wrong = "f" * 64
    # ---------------------------------------------------------------- (a) primitives
    c = H.pinned(fx)
    sf_bad = os.path.join(tmp, "bad.sha256")
    open(sf_bad, "w").write("not-a-hash  campaign_v4.json\n")
    sf_empty = os.path.join(tmp, "empty.sha256")
    open(sf_empty, "w").write("\n")
    tampered = os.path.join(tmp, "campaign_tampered.json")
    shutil.copy2(fx["campaign"], tampered)
    with open(tampered, "a") as fh:
        fh.write(" ")
    c_mut = H.pinned(fx)
    c_mut["order_guard"]["z"] = 0.0
    a = dict(
        none_refused=H.refused(lambda: P.load_campaign(fx["campaign"], None), P.PinError),
        malformed_refused=H.refused(lambda: P.load_campaign(fx["campaign"], "abc"), P.PinError),
        uppercase_accepted=not H.refused(lambda: P.load_campaign(fx["campaign"], fx["sha"].upper())),
        wrong_refused=H.refused(lambda: P.load_campaign(fx["campaign"], wrong), P.PinError),
        whitespace_tamper_refused=H.refused(lambda: P.load_campaign(tampered, fx["sha"]), P.PinError),
        sha_file_accepted=P.resolve_expected_sha256(None, fx["sha_file"]) == fx["sha"],
        sha_file_malformed_refused=H.refused(lambda: P.resolve_expected_sha256(None, sf_bad), P.PinError),
        sha_file_empty_refused=H.refused(lambda: P.resolve_expected_sha256(None, sf_empty), P.PinError),
        explicit_and_file_disagree_refused=H.refused(lambda: P.resolve_expected_sha256(wrong, fx["sha_file"]),
                                                     P.PinError),
        explicit_and_file_agree_accepted=P.resolve_expected_sha256(fx["sha"], fx["sha_file"]) == fx["sha"],
        neither_refused=H.refused(lambda: P.resolve_expected_sha256(None, None), P.PinError),
        plain_dict_refused=H.refused(lambda: P.require_pinned(json.load(open(fx["campaign"]))), P.PinError),
        in_memory_edit_refused=H.refused(lambda: P.require_pinned(c_mut), P.PinError),
        pinned_ok=P.require_pinned(c) is c)
    res["a_primitives"] = a

    # ---------------------------------------------------------------- (b) entry points
    J = H.jobs_of(fx)
    rng = np.random.default_rng(1)
    prs, ids = H.simulate_job(fx, J["A"], "K-median", "none", rng)
    plain = json.load(open(fx["campaign"]))
    man = os.path.join(tmp, "m.json")
    b = {}
    b["export_shots_plain_dict"] = H.refused(lambda: H.EXH.export_shots(prs, ids, os.path.join(tmp, "s0.json"), "A",
                                                                        plain, man), P.PinError)
    b["export_shots_mutated_pinned"] = H.refused(lambda: H.EXH.export_shots(prs, ids, os.path.join(tmp, "s1.json"),
                                                                            "A", c_mut, man), P.PinError)
    b["prepare_pubs_plain_dict"] = H.refused(lambda: H.EXH.prepare_pubs(plain, "A", {}), P.PinError)
    b["export_left_no_file"] = not any(f.startswith("s0") or f.startswith("s1") for f in os.listdir(tmp))
    # campaign changed on disk between load and export: the frozen exporter re-reads it -> refused, no shot file
    fx2dir = os.path.join(tmp, "fx2")
    shutil.copytree(os.path.dirname(fx["campaign"]), fx2dir)
    c2 = P.load_campaign(os.path.join(fx2dir, "campaign_v4.json"), fx["sha"])
    with open(c2.path, "a") as fh:
        fh.write("\n")
    b["export_campaign_changed_on_disk_refused"] = H.refused(
        lambda: H.EXH.export_shots(prs, ids, os.path.join(tmp, "s2.json"), "A", c2, os.path.join(tmp, "m2.json")),
        (H.EXH.ExportRefused, P.PinError))
    b["export_campaign_changed_no_file"] = not os.path.exists(os.path.join(tmp, "s2.json"))
    # honest export for the later checks
    ex = H.EXH.export_shots(prs, ids, os.path.join(tmp, "shots_A.json"), "A", c, man)
    adir = H.make_analyst_dir(fx, {"A": os.path.join(tmp, "shots_A.json")}, os.path.join(tmp, "adir"))
    b["run_analyst_wrong_sha"] = H.refused(lambda: H.RA.run(adir, fx["allowlist"], wrong, man,
                                                            os.path.join(tmp, "o1")), (H.RA.PreflightRefused,))
    b["run_analyst_none_sha"] = H.refused(lambda: H.RA.run(adir, fx["allowlist"], None, man, os.path.join(tmp, "o2")),
                                          P.PinError)
    b["run_analyst_no_output_after_refusal"] = not os.path.exists(os.path.join(tmp, "o1", "decode_A.json"))
    rec = H.RA.run(adir, fx["allowlist"], fx["sha"], man, os.path.join(tmp, "o3"))
    b["run_analyst_correct_sha_ok"] = os.path.exists(os.path.join(tmp, "o3", "decode_A.json"))
    b["cli_run_analyst_rc"] = dict(
        none=cli("preflight/run_analyst.py", ["--analyst-dir", adir, "--allowlist", fx["allowlist"], "--manifest", man,
                                              "--out", os.path.join(tmp, "o4")]),
        wrong=cli("preflight/run_analyst.py", ["--analyst-dir", adir, "--allowlist", fx["allowlist"], "--manifest", man,
                                               "--campaign-sha256", wrong, "--out", os.path.join(tmp, "o5")]),
        sha_file=cli("preflight/run_analyst.py", ["--analyst-dir", adir, "--allowlist", fx["allowlist"], "--manifest",
                                                  man, "--campaign-sha256-file", fx["sha_file"], "--out",
                                                  os.path.join(tmp, "o6")]))
    dec = os.path.join(tmp, "o3", "decode_A.json")
    com = os.path.join(tmp, "o3", "commitments.json")
    rs = os.path.join(tmp, "referee_sealed", "v.json")
    base_ref = ["--sealed", fx["sealed"], "--decode", dec, "--shots", os.path.join(tmp, "shots_A.json"),
                "--manifest", man, "--commitments", com, "--out", rs]
    b["cli_referee_rc"] = dict(
        none=cli("referee/referee_hw.py", ["--campaign", fx["campaign"]] + base_ref),
        wrong=cli("referee/referee_hw.py", ["--campaign", fx["campaign"], "--campaign-sha256", wrong] + base_ref),
        tampered_file=cli("referee/referee_hw.py", ["--campaign", tampered, "--campaign-sha256", fx["sha"]] + base_ref),
        sha_file=cli("referee/referee_hw.py", ["--campaign", fx["campaign"], "--campaign-sha256-file",
                                               fx["sha_file"]] + base_ref),
        out_outside_referee_sealed=cli("referee/referee_hw.py", ["--campaign", fx["campaign"], "--campaign-sha256",
                                                                 fx["sha"]] + base_ref[:-1] + [os.path.join(tmp, "v.json")]))
    b["referee_api_plain_dict"] = H.refused(lambda: H.RFH.campaign_referee({"A": dec}, fx["sealed"], plain,
                                                                           {"A": os.path.join(tmp, "shots_A.json")},
                                                                           man, com), P.PinError)
    b["budget_api_plain_dict"] = H.refused(lambda: H.BUH.next_job_cap(plain, "B", {"A": 20.0}), P.PinError)
    b["budget_api_tables_plain_dict"] = H.refused(lambda: H.BUH.tables(plain), P.PinError)
    b["cli_budget_rc"] = dict(none=cli("budget/budget_hw.py", [fx["campaign"]]),
                              wrong=cli("budget/budget_hw.py", [fx["campaign"], "--campaign-sha256", wrong]),
                              tampered_file=cli("budget/budget_hw.py", [tampered, "--campaign-sha256", fx["sha"]]),
                              sha_file=cli("budget/budget_hw.py", [fx["campaign"], "--campaign-sha256-file",
                                                                   fx["sha_file"]]))
    res["b_entry_points"] = b

    # ---------------------------------------------------------------- (c) the real rev-1 registration (read only)
    real_sha = P.read_sha256_file(H.TEMPLATE_SHA_FILE)
    creal = P.load_campaign(H.TEMPLATE_CAMPAIGN, real_sha)
    tb = H.BUH.tables(creal)
    fb = dict(hard_cap=H.FB.hard_cap_table(H.TEMPLATE_CAMPAIGN), expected=H.FB.expected_costs(H.TEMPLATE_CAMPAIGN),
              paths=H.FB.path_costs(H.TEMPLATE_CAMPAIGN), break_even=H.FB.break_even(H.TEMPLATE_CAMPAIGN))
    real_pkg = os.path.join(tmp, "real_pkg")
    os.makedirs(real_pkg)
    for f in ("analyst.py", "rule_s_v3.py", "prereg_rule_s_v3.json"):
        shutil.copy2(os.path.join(H.FROZEN, "w10_tools", "analyst", f), os.path.join(real_pkg, f))
    shutil.copy2(os.path.join(H.R6, "w11_campaign_v4", "analyst_view.json"), os.path.join(real_pkg, "analyst_view.json"))
    shutil.copy2(H.TEMPLATE_CAMPAIGN, os.path.join(real_pkg, "campaign_v4.json"))
    plan = H.RA.check(real_pkg, H.TEMPLATE_ALLOWLIST, real_sha, None, require_shots=False)
    real_pkg_extra = os.path.join(tmp, "real_pkg_extra")
    shutil.copytree(real_pkg, real_pkg_extra)
    open(os.path.join(real_pkg_extra, "notes.txt"), "w").write("x")
    res["c_real_rev1"] = dict(
        published_sha256=real_sha, accepted=bool(creal.sha256 == real_sha),
        refused_with_other_sha=H.refused(lambda: P.load_campaign(H.TEMPLATE_CAMPAIGN, wrong), P.PinError),
        budget_tables_equal_frozen=bool(json.dumps({k: tb[k] for k in fb}, sort_keys=True) ==
                                        json.dumps(fb, sort_keys=True)),
        worst_sum_caps_s=tb["hard_cap"]["worst_sum_caps_s"],
        cli_budget_rc_sha_file=cli("budget/budget_hw.py", [H.TEMPLATE_CAMPAIGN, "--campaign-sha256-file",
                                                            H.TEMPLATE_SHA_FILE]),
        cli_budget_rc_no_sha=cli("budget/budget_hw.py", [H.TEMPLATE_CAMPAIGN]),
        frozen_package_check_only_ok=True, package_sha256=plan["package"],
        allowlist_sha256_registered=plan["allowlist_sha256"] == creal["analyst"]["allowlist_sha256"],
        extra_file_refused=H.refused(lambda: H.RA.check(real_pkg_extra, H.TEMPLATE_ALLOWLIST, real_sha, None,
                                                        require_shots=False), H.RA.PreflightRefused),
        cli_check_only_rc=cli("preflight/run_analyst.py", ["--analyst-dir", real_pkg, "--allowlist",
                                                           H.TEMPLATE_ALLOWLIST, "--campaign-sha256-file",
                                                           H.TEMPLATE_SHA_FILE, "--check-only"]))

    # ---------------------------------------------------------------- (d) contrast: frozen analyst without sha
    cz = json.load(open(fx["campaign"]))
    cz["order_guard"]["z"] = 80.0
    pz = os.path.join(tmp, "campaign_z80.json")
    open(pz, "w").write(json.dumps(cz, indent=1))
    sp_nocamp = os.path.join(tmp, "shots_A_nocamp.json")
    H.FEX.export_shots(prs, ids, sp_nocamp, "A", require_metadata_id=True)
    fro = not H.refused(lambda: H.FA.analyze([sp_nocamp], fx["view"], pz, fx["prereg"], os.path.join(tmp, "fz")))
    res["d_contrast_frozen"] = dict(frozen_analyst_without_sha_accepts_changed_constant=fro,
                                    frozen_analyst_with_sha_refuses=H.refused(
                                        lambda: H.FA.analyze([sp_nocamp], fx["view"], pz, fx["prereg"],
                                                             os.path.join(tmp, "fz2"),
                                                             expected_campaign_sha256=fx["sha"])))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

b = res["b_entry_points"]
res["all_ok"] = bool(
    all(res["a_primitives"].values()) and
    all(v for k, v in b.items() if not isinstance(v, dict)) and
    b["cli_run_analyst_rc"] == dict(none=2, wrong=2, sha_file=0) and
    b["cli_referee_rc"] == dict(none=2, wrong=2, tampered_file=2, sha_file=0, out_outside_referee_sealed=3) and
    b["cli_budget_rc"] == dict(none=2, wrong=2, tampered_file=2, sha_file=0) and
    res["c_real_rev1"]["accepted"] and res["c_real_rev1"]["refused_with_other_sha"] and
    res["c_real_rev1"]["budget_tables_equal_frozen"] and res["c_real_rev1"]["cli_budget_rc_sha_file"] == 0 and
    res["c_real_rev1"]["cli_budget_rc_no_sha"] == 2 and res["c_real_rev1"]["allowlist_sha256_registered"] and
    res["c_real_rev1"]["extra_file_refused"] and res["c_real_rev1"]["cli_check_only_rc"] == 0 and
    res["d_contrast_frozen"]["frozen_analyst_without_sha_accepts_changed_constant"] and
    res["d_contrast_frozen"]["frozen_analyst_with_sha_refuses"])
res["sec"] = round(time.time() - t0, 1)
H.dumpj(res, os.path.join(H.OUT, "t1_pinning.json"))
print(json.dumps({k: v for k, v in res.items() if k != "c_real_rev1"}, indent=1, default=str)[:3000])
print("ALL_OK", res["all_ok"], "sec", res["sec"])
