"""h2_tamper.py -- H2: does the decision code read constants from the registration and verify hashes at load?
Also H4 (cut job -> "no conclusion").

Method (own code; producer modules are only the OBJECT under test):
  * build a temp dir that contains exactly the analyst allow-list (analyst.py, rule_s_v3.py, prereg_rule_s_v3.json,
    analyst_view.json) + campaign_v4.json (copies; the originals are never modified);
  * write own synthetic shot files (format of API.md section 3) for jobs A and B.  Keys used for the synthetic data are
    FAKE keys drawn at random in memory (not the sealed keys; no sealed file is opened); KF data = product law;
  * baseline run, then one fresh copy per tamper case; record ACCEPTED / REFUSED (+ the error text) and whether the
    registered constant changed the output;
  * referee.py (pinned) is called with the in-memory fake sealed dict (no file) on decode dicts / campaign dicts,
    tampered or not, to see which hashes it checks.
Output: out/h2_tamper.json (case table, no ID -> key data).  Temp dirs are deleted at the end.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I h2_tamper.py
"""
import base64
import copy
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import traceback

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h24lib as L  # noqa: E402

R6 = L.R6
W11 = os.path.join(R6, "w11_campaign_v4")
SRC = {"analyst.py": "w10_tools/analyst/analyst.py", "rule_s_v3.py": "w10_tools/analyst/rule_s_v3.py",
       "prereg_rule_s_v3.json": "w10_tools/analyst/prereg_rule_s_v3.json",
       "analyst_view.json": "w11_campaign_v4/analyst_view.json", "campaign_v4.json": "w11_campaign_v4/campaign_v4.json"}
PUBLISHED = open(os.path.join(W11, "campaign_v4.sha256")).read().split()[0]
RNG = np.random.default_rng(20261207)


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


REF = load_module(os.path.join(R6, "w10_tools", "referee", "referee.py"), "referee_under_test")


def fresh_dir(root):
    d = tempfile.mkdtemp(prefix="case_", dir=root)
    for f, s in SRC.items():
        shutil.copyfile(os.path.join(R6, s), os.path.join(d, f))
    return d


def pattern_cell(s):
    b = [int(c) for c in s]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def make_shots(campaign, job, fake_keys, d, csha=None, n_override=None, flip_sha=False):
    """Own shot-file writer (API.md section 3 format).  i.i.d. rows."""
    jb = [j for j in campaign["jobs"] if j["name"] == job][0]
    pats = campaign["calibration"]["patterns"]
    pubs = []
    marg = L.ideal_law(1)
    pa, pb = marg.sum(1), marg.sum(0)
    for i, p in enumerate(jb["pubs"]):
        n = int(p["shots"]) if not (n_override and p["id"] in n_override) else n_override[p["id"]]
        if p["role"] == "cal":
            x = np.full(n, pattern_cell(pats[p["id"]]), dtype=np.int64)
            flip = RNG.random(n) < 0.02
            x[flip] = RNG.integers(0, 256, flip.sum())
        elif p["role"] == "kf":
            u = RNG.choice(16, size=n, p=pa)
            v = RNG.choice(16, size=n, p=pb)
            x = 16 * u + v
        else:
            P = L.ideal_law(fake_keys[p["id"]]).ravel()
            P = 0.6 * P + 0.4 / 256                     # some depolarising background
            x = RNG.choice(256, size=n, p=P / P.sum())
        raw = x.astype(np.uint8).tobytes()
        sha = L.sha256_bytes(raw)
        if flip_sha and i == 0:
            raw = bytes([raw[0] ^ 1]) + raw[1:]
        pubs.append(dict(index=i, id=p["id"], n=int(n), cells_b64=base64.b64encode(raw).decode("ascii"),
                         cells_sha256=sha, metadata_id_checked=True, shots_registered=int(p["shots"])))
    out = dict(format="r6-campaign-v4-shots/1", job=job, campaign_sha256=csha, ma=4, mb=4,
               registers=dict(a="ca", b="cb"), row_order="synthetic i.i.d.", exporter_sha256=None, pubs=pubs)
    path = os.path.join(d, f"shots_{job}.json")
    with open(path, "w") as fh:
        json.dump(out, fh)
    return path


def run_analyst(d, shot_paths, expected=None, tag="x"):
    try:
        A = load_module(os.path.join(d, "analyst.py"), f"analyst_case_{tag}")
        res = A.analyze(shot_paths, os.path.join(d, "analyst_view.json"), os.path.join(d, "campaign_v4.json"),
                        os.path.join(d, "prereg_rule_s_v3.json"), os.path.join(d, "out"), expected_campaign_sha256=expected)
        return "ACCEPTED", res, None
    except Exception as e:                                      # noqa: BLE001
        return "REFUSED", None, f"{type(e).__name__}: {str(e)[:160]}"


def edit_json(path, fn):
    with open(path) as fh:
        obj = json.load(fh)
    fn(obj)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1)
        fh.write("\n")


def append(path, text):
    with open(path, "a") as fh:
        fh.write(text)


def summary(res):
    if res is None:
        return None
    out = {}
    for j, dec in sorted(res.items()):
        t = dec["tables"]
        out[j] = dict(complete=dec["job_flags"]["complete"], canary_ok=dec["job_flags"]["canary_ok"],
                      kf_alarm=dec["job_flags"]["kf_alarm"], n_cert=sum(bool(v.get("certified")) for v in t.values()),
                      n_guard_flags=dec["job_flags"]["n_order_guard_flags"],
                      og_thresholds=sorted({round(v["order_guard"]["x"]["threshold"], 3) for v in t.values()
                                            if "order_guard" in v})[:3],
                      alpha1=dec["rule"]["alpha1"], commitment=dec["commitment_sha256"][:16])
    return out


def main():
    root = tempfile.mkdtemp(prefix="h2_tamper_")
    cases = []
    with open(os.path.join(W11, "campaign_v4.json")) as fh:
        C = json.load(fh)
    ids_keyed = sorted({p["id"] for j in C["jobs"] for p in j["pubs"] if p["role"] in ("target", "kat")})
    kat_ids = sorted({p["id"] for j in C["jobs"] for p in j["pubs"] if p["role"] == "kat"})
    # FAKE keys (random, in memory only): KATs get 2 and 3 in random order, targets random keys
    fake = {c: int(RNG.integers(1, 11)) for c in ids_keyed}
    kk = [2, 3]
    RNG.shuffle(kk)
    for c, k in zip(kat_ids, kk):
        fake[c] = int(k)

    def case(name, setup, expected=None, expect="REFUSED", jobs=("A", "B"), shot_kw=None, note=""):
        d = fresh_dir(root)
        setup(d)
        with open(os.path.join(d, "campaign_v4.json")) as fh:
            Cd = json.load(fh)
        csha = L.sha256_file(os.path.join(d, "campaign_v4.json"))
        kw = shot_kw or {}
        sp = [make_shots(C, j, fake, d, csha=kw.get("csha", csha), n_override=kw.get("n_override"),
                         flip_sha=kw.get("flip_sha", False)) for j in jobs]
        st, res, err = run_analyst(d, sp, expected, tag=name)
        cases.append(dict(case=name, note=note, expected_campaign_sha256_passed=expected is not None, outcome=st,
                          as_expected=(st == expect), expect=expect, error=err, summary=summary(res)))
        return res, Cd

    nop = lambda d: None                                                              # noqa: E731
    base_res, _ = case("T00_baseline_no_expected_sha", nop, expect="ACCEPTED")
    case("T01_baseline_with_published_sha", nop, expected=PUBLISHED, expect="ACCEPTED")
    case("T02_view_role_swapped", lambda d: edit_json(os.path.join(d, "analyst_view.json"),
         lambda o: o.update(target_ids=o["target_ids"][1:], kat_ids=o["kat_ids"] + o["target_ids"][:1])))
    case("T03_view_whitespace_only", lambda d: append(os.path.join(d, "analyst_view.json"), "\n"))
    case("T04_analyst_py_comment_appended", lambda d: append(os.path.join(d, "analyst.py"), "\n# tamper\n"))
    case("T05_rule_s_v3_comment_appended", lambda d: append(os.path.join(d, "rule_s_v3.py"), "\n# tamper\n"))
    case("T06_prereg_alpha1_1e-3", lambda d: edit_json(os.path.join(d, "prereg_rule_s_v3.json"),
         lambda o: o["rule"].update(alpha1=1e-3)))

    def t07(d):                    # prereg changed AND the embedded constant of rule_s_v3.py updated consistently
        p = os.path.join(d, "prereg_rule_s_v3.json")
        edit_json(p, lambda o: o["rule"].update(alpha1=1e-3))
        nsha = L.sha256_file(p)
        rp = os.path.join(d, "rule_s_v3.py")
        src = open(rp).read().replace("f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d", nsha)
        open(rp, "w").write(src)
    case("T07_prereg_and_rule_embedded_sha_consistent", t07)

    def og0(o):
        o["order_guard"]["z"] = 0.0
        o["order_guard"]["frac"] = 0.0
    case("T08_campaign_order_guard_constant_changed", lambda d: edit_json(os.path.join(d, "campaign_v4.json"), og0),
         expect="ACCEPTED", note="no expected sha: shows the constant is READ from the registration, and that the "
                                 "campaign file itself is not hash-checked unless the caller passes its sha256")
    case("T09_same_with_published_sha", lambda d: edit_json(os.path.join(d, "campaign_v4.json"), og0), expected=PUBLISHED)
    case("T10_campaign_whitespace_only", lambda d: append(os.path.join(d, "campaign_v4.json"), "\n"), expect="ACCEPTED")
    case("T11_campaign_whitespace_with_published_sha", lambda d: append(os.path.join(d, "campaign_v4.json"), "\n"),
         expected=PUBLISHED)
    case("T12_campaign_analyst_pin_changed", lambda d: edit_json(os.path.join(d, "campaign_v4.json"),
         lambda o: o["analyst"].update(module_sha256="0" * 64)))
    case("T13_campaign_view_pin_changed", lambda d: edit_json(os.path.join(d, "campaign_v4.json"),
         lambda o: o["analyst"].update(analyst_view_sha256="0" * 64)))
    case("T14_campaign_rule_pin_changed", lambda d: edit_json(os.path.join(d, "campaign_v4.json"),
         lambda o: o["rule"].update(module_sha256="0" * 64)))

    def t15(d):                    # analyst.py changed AND its pin in the campaign updated consistently
        ap = os.path.join(d, "analyst.py")
        append(ap, "\n# tamper\n")
        nsha = L.sha256_file(ap)
        edit_json(os.path.join(d, "campaign_v4.json"), lambda o: o["analyst"].update(module_sha256=nsha))
    case("T15_analyst_and_campaign_pin_consistent", t15, expect="ACCEPTED",
         note="root of trust = the published campaign sha256; without it a consistent re-pin is accepted")
    case("T16_same_with_published_sha", t15, expected=PUBLISHED)

    def shots_half(o):
        for j in o["jobs"]:
            if j["name"] == "A":
                for p in j["pubs"]:
                    if p["role"] == "kat":
                        p["shots"] = 4096
    case("T17_campaign_shots_constant_changed", lambda d: edit_json(os.path.join(d, "campaign_v4.json"), shots_half),
         expect="ACCEPTED", note="data still have 8,192 rows: analyst must mark job A INCOMPLETE (shots read from the "
                                 "registration)", shot_kw=dict(n_override=None))

    def pat(o):
        o["calibration"]["patterns"]["CALC"] = "11111111"
    case("T18_campaign_pattern_constant_changed", lambda d: edit_json(os.path.join(d, "campaign_v4.json"), pat),
         expect="ACCEPTED", note="data follow the ORIGINAL patterns: the canary must fail if the analyst reads the pattern "
                                 "table from the registration (the view's cal_patterns are not cross-checked)")
    case("T19_shot_cells_tampered", nop, shot_kw=dict(flip_sha=True))
    case("T20_shot_file_for_other_campaign", nop, shot_kw=dict(csha="1" * 64))
    case("T21_job_A_cut_short", nop, expect="ACCEPTED", jobs=("A",),
         shot_kw=dict(n_override={kat_ids[0]: 3000}), note="cut job: analyst INCOMPLETE -> referee STOP")
    # ------------------------------------------------------------------ referee behaviour (in-memory fake sealed dict)
    fake_sealed = {"circuits": {c: dict(role=("kat" if c in kat_ids else "target"), key=fake[c]) for c in ids_keyed}}
    for p in C["jobs"][0]["pubs"]:
        if p["role"] == "kf":
            fake_sealed["circuits"][p["id"]] = dict(role="kf", key=None)
    ref = {}
    r0 = REF.campaign_referee(base_res, fake_sealed, C)
    ref["R0_baseline"] = dict(outcome=r0["outcome"], reason=r0["reason"][:80],
                              n_correct=r0.get("n_certified_correct"), n_false=r0.get("n_false_raw"))
    # R1: decode claims a different campaign sha / analyst module sha -> does the referee notice?
    dec_bad = copy.deepcopy(base_res)
    for dct in dec_bad.values():
        dct["inputs"]["campaign_sha256"] = "2" * 64
        dct["inputs"]["analyst_module_sha256"] = "3" * 64
        dct["inputs"]["prereg_sha256"] = "4" * 64
    r1 = REF.campaign_referee(dec_bad, fake_sealed, C)
    ref["R1_decode_inputs_hashes_wrong"] = dict(outcome=r1["outcome"], detected=r1["outcome"] != r0["outcome"])
    # R2: tampered campaign dict (require_kf False + KF PUB removed from job A)
    C2 = copy.deepcopy(C)
    C2["gate"]["require_kf"] = False
    r2 = REF.campaign_referee(base_res, fake_sealed, C2)
    ref["R2_campaign_dict_tampered_require_kf"] = dict(outcome=r2["outcome"], detected=False,
                                                       note="no hash check of the campaign in referee.py")
    # R3: constants read from the campaign: rename the B job's 'after' decision -> referee finds no next job
    C3 = copy.deepcopy(C)
    C3["jobs"][1]["after"]["decision"] = "RUN_X"
    r3 = REF.campaign_referee(base_res, fake_sealed, C3)
    ref["R3_campaign_graph_changed"] = dict(outcome=r3["outcome"], reason=r3["reason"][:80],
                                            constant_read_from_campaign=r3["outcome"] != r0["outcome"])
    # R4: cut job A (decode of T21) -> STOP -> no-conclusion; R5: job B missing (cut/not returned) -> no-conclusion
    d21 = [c for c in cases if c["case"] == "T21_job_A_cut_short"]
    res21 = None
    dtmp = fresh_dir(root)
    sp = [make_shots(C, "A", fake, dtmp, csha=PUBLISHED, n_override={kat_ids[0]: 3000})]
    st, res21, err = run_analyst(dtmp, sp, PUBLISHED, tag="cutA")
    r4 = REF.campaign_referee(res21, fake_sealed, C)
    ref["R4_job_A_cut"] = dict(outcome=r4["outcome"], reason=r4["reason"][:80], analyst=st)
    r5 = REF.campaign_referee({"A": base_res["A"]}, fake_sealed, C)
    ref["R5_job_B_missing"] = dict(outcome=r5["outcome"], reason=r5["reason"][:80])
    dtmp = fresh_dir(root)
    tgt0 = sorted(p["id"] for p in C["jobs"][1]["pubs"] if p["role"] == "target")[0]
    sp = [make_shots(C, "A", fake, dtmp, csha=PUBLISHED), make_shots(C, "B", fake, dtmp, csha=PUBLISHED,
                                                                     n_override={tgt0: 5000})]
    st, res22, err = run_analyst(dtmp, sp, PUBLISHED, tag="cutB")
    r6 = REF.campaign_referee(res22, fake_sealed, C)
    ref["R6_job_B_cut_one_target_short"] = dict(outcome=r6["outcome"], reason=r6["reason"][:80],
                                                n_false_reported=r6.get("n_false_reported"))
    # ------------------------------------------------------------------ referee_v4 (campaign rev 1 wrapper)
    rv4p = os.path.join(W11, "referee_v4.py")
    if os.path.exists(rv4p) and "w11_campaign_v4/referee_v4.py" in C.get("pins", {}):
        RV4 = load_module(rv4p, "referee_v4_under_test")
        ref["R7_v4_pin_of_referee_v4_matches"] = dict(ok=L.sha256_file(rv4p) == C["pins"]["w11_campaign_v4/referee_v4.py"])
        r7 = RV4.campaign_referee(base_res, fake_sealed, C)
        ref["R7_v4_baseline"] = dict(outcome=r7["outcome"], n_correct=r7.get("n_certified_correct"))
        tmp_r6 = tempfile.mkdtemp(prefix="r6copy_", dir=root)
        os.makedirs(os.path.join(tmp_r6, "w10_tools", "referee"))
        tp = os.path.join(tmp_r6, "w10_tools", "referee", "referee.py")
        shutil.copyfile(os.path.join(R6, "w10_tools", "referee", "referee.py"), tp)
        try:
            RV4.load_x3(C, r6_dir=tmp_r6)
            ok_copy = "ACCEPTED"
        except Exception as e:                                  # noqa: BLE001
            ok_copy = "REFUSED " + str(e)[:80]
        append(tp, "\n# tamper\n")
        try:
            RV4.load_x3(C, r6_dir=tmp_r6)
            st8 = "ACCEPTED"
        except Exception as e:                                  # noqa: BLE001
            st8 = "REFUSED: " + str(e)[:90]
        ref["R8_v4_untampered_copy_of_referee_py"] = ok_copy
        ref["R8_v4_tampered_referee_py"] = st8
        r9 = RV4.campaign_referee(base_res, fake_sealed, C2)
        ref["R9_v4_campaign_dict_tampered_require_kf"] = dict(outcome=r9["outcome"], detected=False)
        r10 = RV4.campaign_referee(dec_bad, fake_sealed, C)
        ref["R10_v4_decode_inputs_hashes_wrong"] = dict(outcome=r10["outcome"], detected=r10["outcome"] != r7["outcome"])
        C4 = copy.deepcopy(C)
        C4["pins"]["w10_tools/referee/referee.py"] = "0" * 64
        try:
            RV4._X3.clear()
            RV4.campaign_referee(base_res, fake_sealed, C4)
            st11 = "ACCEPTED"
        except Exception as e:                                  # noqa: BLE001
            st11 = "REFUSED: " + str(e)[:90]
        ref["R11_v4_campaign_pin_of_referee_changed"] = st11
        # strict replica rule reads the registration: a decode whose replica KAT is not certified
        dec_nc = copy.deepcopy(base_res)
        for c in kat_ids:
            dec_nc["B"]["tables"][c]["certified"] = False
            dec_nc["B"]["tables"][c]["cert_key"] = 0
        r12 = RV4.campaign_referee(dec_nc, fake_sealed, C)
        C5 = copy.deepcopy(C)
        C5["job_b_validity"]["strict_replica"] = False
        r12b = RV4.campaign_referee(dec_nc, fake_sealed, C5)
        ref["R12_v4_strict_replica_read_from_registration"] = dict(strict_true=r12["outcome"], strict_false=r12b["outcome"])
    shutil.rmtree(root)
    out = dict(published_campaign_sha256=PUBLISHED, n_cases=len(cases),
               n_as_expected=sum(c["as_expected"] for c in cases), cases=cases, referee=ref,
               note="fake keys only (random, in memory); no sealed file opened; temp dirs removed")
    L.dumpj(out, os.path.join(HERE, "out", "h2_tamper.json"))
    for c in cases:
        print(f"{c['case']:48s} {c['outcome']:8s} expect {c['expect']:8s} {'ok' if c['as_expected'] else 'UNEXPECTED'}"
              f"  {(c['error'] or '')[:90]}")
        if c["summary"] and c["case"] in ("T00_baseline_no_expected_sha", "T08_campaign_order_guard_constant_changed",
                                          "T17_campaign_shots_constant_changed", "T21_job_A_cut_short"):
            print("      ", json.dumps(c["summary"]))
    for k, v in ref.items():
        print(k, json.dumps(v))


if __name__ == "__main__":
    main()
