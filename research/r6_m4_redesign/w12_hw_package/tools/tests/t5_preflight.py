"""t5_preflight.py -- item (5): pre-run allow-list check that hashes every analyst file BEFORE execution.

(a) honest: run_analyst stages the verified bytes, runs the pinned frozen analyst (python -I -B), and its decode
    files are byte-identical to a direct frozen analyst run on the same inputs; commitments published; the audit
    hook shows which staged files were read and no open outside the allowed roots.
(b) refusals BEFORE execution (each with a canary: planted code that would create a marker file if it ever ran):
    planted json.py / numpy.py / sitecustomize.py, analyst.py with appended code, rule_s_v3.py replaced, prereg
    changed, analyst_view changed, allow-list changed, symlink, sub-directory, hidden file, unregistered shot file
    name, shot file changed after the manifest, shot file of another campaign, shot file with unverified metadata
    ids, campaign file changed, missing package file, existing outputs.
    Contrast: importing the tampered analyst.py directly (the frozen self-check route) EXECUTES the planted code
    before the self-check can refuse.
(c) all-or-nothing: if the analyst fails on the second job, no decode of the first job is published (H6 remark 3).
(d) check-only mode works without shot files.
Output: out/t5_preflight.json
"""
import json
import os
import shutil
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import hwlib as H  # noqa: E402

t0 = time.time()
tmp = tempfile.mkdtemp(prefix="w12_t5_")
res = {}
RA = H.RA
try:
    fx = H.build_fixture(os.path.join(tmp, "fx"), H.seed_of("t5"))
    c = H.pinned(fx)
    J = H.jobs_of(fx)
    man = os.path.join(tmp, "manifest.json")
    shots = {}
    for j in ("A", "B"):
        prs, ids = H.simulate_job(fx, J[j], "K-median", "none", np.random.default_rng(50 + ord(j)))
        shots[j] = os.path.join(tmp, f"shots_{j}.json")
        H.EXH.export_shots(prs, ids, shots[j], j, c, man)
    # ---------------------------------------------------------------- (a) honest
    adir = H.make_analyst_dir(fx, shots, os.path.join(tmp, "adir"))
    rec = RA.run(adir, fx["allowlist"], fx["sha"], man, os.path.join(tmp, "out"))
    direct = H.FA.analyze([shots["A"], shots["B"]], fx["view"], fx["campaign"], fx["prereg"],
                          os.path.join(tmp, "direct"), expected_campaign_sha256=fx["sha"])
    res["a_honest"] = dict(
        decodes_byte_identical_to_direct_frozen_run={j: H.sha(os.path.join(tmp, "out", f"decode_{j}.json")) ==
                                                     H.sha(os.path.join(tmp, "direct", f"decode_{j}.json"))
                                                     for j in ("A", "B")},
        commitments_published=sorted(json.load(open(os.path.join(tmp, "out", "commitments.json")))["commitments"]),
        audit=rec["audit"], package_sha256=rec["package_sha256"], runtime=rec["runtime"],
        outputs=sorted(os.listdir(os.path.join(tmp, "out"))))

    # ---------------------------------------------------------------- (b) refusals before execution
    def variant(tag, fn):
        d = os.path.join(tmp, "v_" + tag)
        shutil.copytree(adir, d, symlinks=True)
        marker = os.path.join(tmp, f"MARKER_{tag}")
        fn(d, marker)
        out = os.path.join(tmp, "o_" + tag)
        try:
            RA.run(d, fx["allowlist"], fx["sha"], man, out)
            r = dict(refused=False, problems=[])
        except RA.PreflightRefused as e:
            r = dict(refused=True, problems=e.problems)
        r["planted_code_executed"] = os.path.exists(marker)
        r["outputs_written"] = os.path.exists(out) and bool(os.listdir(out))
        return r

    def code(marker):
        return f"open({marker!r}, 'w').write('executed')\n"

    def write(name, text):
        return lambda d, m: open(os.path.join(d, name), "w").write(text.replace("@M@", code(m)))

    def append(name):
        return lambda d, m: open(os.path.join(d, name), "a").write("\n" + code(m))

    def jedit(name, fn):
        def f(d, m):
            p = os.path.join(d, name)
            obj = json.load(open(p))
            fn(obj)
            open(p, "w").write(json.dumps(obj, indent=1))
        return f

    def shot_meta(o):
        o["pubs"][0]["metadata_id_checked"] = False

    alt = H.build_fixture(os.path.join(tmp, "fx_other"), H.seed_of("t5-other"))
    cases = dict(
        planted_json_py=(write("json.py", "@M@from _json import *\n"), "FILE_NOT_ON_ALLOWLIST"),
        planted_numpy_py=(write("numpy.py", "@M@"), "FILE_NOT_ON_ALLOWLIST"),
        planted_sitecustomize=(write("sitecustomize.py", "@M@"), "FILE_NOT_ON_ALLOWLIST"),
        analyst_py_appended_code=(append("analyst.py"), "PACKAGE_SHA256_NOT_REGISTERED:analyst"),
        rule_module_replaced=(write("rule_s_v3.py", "@M@RULE_VERSION = 3\n"), "PACKAGE_SHA256_NOT_REGISTERED:rule"),
        prereg_changed=(jedit("prereg_rule_s_v3.json", lambda o: o.__setitem__("note_added", 1)),
                        "PACKAGE_SHA256_NOT_REGISTERED:prereg"),
        analyst_view_changed=(jedit("analyst_view.json", lambda o: o.__setitem__("note", "x")),
                              "PACKAGE_SHA256_NOT_REGISTERED:view"),
        symlink_entry=(lambda d, m: os.symlink(fx["sealed"], os.path.join(d, "extra.json")), "SYMLINK_IN_ANALYST_DIR"),
        subdirectory=(lambda d, m: os.mkdir(os.path.join(d, "__pycache__")), "NON_REGULAR_ENTRY_IN_ANALYST_DIR"),
        hidden_file=(write(".pth", "@M@"), "HIDDEN_FILE_IN_ANALYST_DIR"),
        unregistered_shot_name=(lambda d, m: shutil.copy2(shots["A"], os.path.join(d, "shots_Z.json")),
                                "SHOT_FILE_FOR_UNREGISTERED_JOB"),
        shot_changed_after_manifest=(jedit("shots_B.json", lambda o: o.__setitem__("row_order", "sorted")),
                                     "SHOT_FILE_NOT_IN_OPERATOR_MANIFEST:B"),
        shot_of_other_campaign=(jedit("shots_A.json", lambda o: o.__setitem__("campaign_sha256", alt["sha"])),
                                "SHOT_FILE_CAMPAIGN_SHA256:A"),
        shot_metadata_unverified=(jedit("shots_A.json", shot_meta), "SHOT_FILE_METADATA_ID_NOT_VERIFIED:A"),
        campaign_file_changed=(lambda d, m: open(os.path.join(d, "campaign_v4.json"), "a").write(" "),
                               "CAMPAIGN_SHA256_MISMATCH"),
        package_file_missing=(lambda d, m: os.remove(os.path.join(d, "prereg_rule_s_v3.json")),
                              "PACKAGE_FILE_MISSING:prereg"))
    rows, ok = {}, True
    for name, (fn, codeword) in cases.items():
        r = variant(name, fn)
        r["expected"] = codeword
        r["ok"] = bool(r["refused"] and codeword in r["problems"] and not r["planted_code_executed"] and
                       not r["outputs_written"])
        ok &= r["ok"]
        rows[name] = r
    out_exist = os.path.join(tmp, "out")
    rows["existing_outputs"] = dict(refused=H.refused(lambda: RA.run(adir, fx["allowlist"], fx["sha"], man, out_exist),
                                                      RA.PreflightRefused))
    ok &= rows["existing_outputs"]["refused"]
    al2 = os.path.join(tmp, "allow_changed.json")
    a = json.load(open(fx["allowlist"]))
    a["title"] += " (changed)"
    open(al2, "w").write(json.dumps(a, indent=1))
    try:
        RA.run(adir, al2, fx["sha"], man, os.path.join(tmp, "o_al"))
        rows["allowlist_changed"] = dict(refused=False)
    except RA.PreflightRefused as e:
        rows["allowlist_changed"] = dict(refused=True, problems=e.problems)
    ok &= rows["allowlist_changed"]["refused"] and "ALLOWLIST_SHA256_NOT_REGISTERED" in rows["allowlist_changed"][
        "problems"]
    res["b_refusals"] = rows
    res["b_all_ok"] = bool(ok)
    # contrast: the frozen self-check route executes the tampered module before it can refuse
    td = os.path.join(tmp, "contrast")
    os.makedirs(td)
    shutil.copy2(os.path.join(adir, "analyst.py"), os.path.join(td, "analyst.py"))
    mk = os.path.join(tmp, "MARKER_contrast")
    open(os.path.join(td, "analyst.py"), "a").write("\n" + code(mk))
    try:
        mod = H.load(os.path.join(td, "analyst.py"), "tampered_analyst_contrast")
        mod.verify_inputs(fx["view"], fx["campaign"], fx["prereg"])
        self_check = "accepted"
    except RuntimeError:
        self_check = "refused"
    res["b_contrast_self_check"] = dict(self_check=self_check, planted_code_executed_before_refusal=os.path.exists(mk))

    # ---------------------------------------------------------------- (c) all-or-nothing
    cd_ = os.path.join(tmp, "c")
    os.makedirs(cd_)
    bad = json.load(open(shots["B"]))
    bad["pubs"][3]["cells_sha256"] = "0" * 64              # the frozen analyst raises on job B
    bp = os.path.join(cd_, "shots_B.json")
    open(bp, "w").write(json.dumps(bad, indent=1))
    m2 = json.load(open(man))
    m2["jobs"]["B"]["shot_file_sha256"] = H.sha(bp)          # operator manifest made consistent on purpose
    mp = os.path.join(cd_, "manifest.json")
    open(mp, "w").write(json.dumps(m2, indent=1))
    ad2 = H.make_analyst_dir(fx, {"A": shots["A"], "B": bp}, os.path.join(cd_, "adir"))
    o2 = os.path.join(cd_, "out")
    try:
        RA.run(ad2, fx["allowlist"], fx["sha"], mp, o2)
        cres = dict(refused=False)
    except RA.PreflightRefused as e:
        cres = dict(refused=True, problems=[p[:60] for p in e.problems])
    cres["decode_A_published"] = os.path.exists(os.path.join(o2, "decode_A.json"))
    res["c_all_or_nothing"] = cres
    # ---------------------------------------------------------------- (d) check-only
    pk = os.path.join(tmp, "pk")
    os.makedirs(pk)
    for f in os.listdir(fx["pkg"]):
        shutil.copy2(os.path.join(fx["pkg"], f), os.path.join(pk, f))
    shutil.copy2(fx["campaign"], os.path.join(pk, "campaign_v4.json"))
    plan = RA.check(pk, fx["allowlist"], fx["sha"], None, require_shots=False)
    res["d_check_only"] = dict(ok=True, roles=sorted(plan["roles"]), shot_jobs=plan["job_order"],
                               refused_when_shots_required=H.refused(lambda: RA.check(pk, fx["allowlist"], fx["sha"],
                                                                                      None, require_shots=True),
                                                                     RA.PreflightRefused))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

a = res["a_honest"]
res["all_ok"] = bool(all(a["decodes_byte_identical_to_direct_frozen_run"].values()) and
                     a["audit"]["n_outside_allowed_roots"] == 0 and
                     a["commitments_published"] == ["A", "B"] and res["b_all_ok"] and
                     res["b_contrast_self_check"]["planted_code_executed_before_refusal"] and
                     res["c_all_or_nothing"]["refused"] and not res["c_all_or_nothing"]["decode_A_published"] and
                     res["d_check_only"]["refused_when_shots_required"])
res["sec"] = round(time.time() - t0, 1)
H.dumpj(res, os.path.join(H.OUT, "t5_preflight.json"))
for k, v in res["b_refusals"].items():
    print(f"{k:32s} refused={v['refused']!s:5s} executed={v.get('planted_code_executed')!s:5s} {v.get('problems')}")
print(json.dumps(dict(a=res["a_honest"], contrast=res["b_contrast_self_check"], c=res["c_all_or_nothing"],
                      d=res["d_check_only"]), indent=1))
print("ALL_OK", res["all_ok"], "sec", res["sec"])
