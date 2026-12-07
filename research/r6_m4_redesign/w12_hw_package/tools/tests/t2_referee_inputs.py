"""t2_referee_inputs.py -- item (2): the referee compares the decode's input hashes (shot files, campaign, prereg,
analyst package) with the registration and the operator manifest BEFORE it opens the sealed map.

(a) honest hardened chain (law-level K-median data) -> accepted, decisions = frozen referee_v4.
(b) 25 tamper cases R01..R25, each on a copy of the honest artifacts: the hardened referee must raise
    RefereeInputError with the expected problem code; the frozen referee_v4's verdict on the same inputs is recorded
    (where it can run) to show what was previously accepted.
(c) order: with a NON-EXISTENT sealed-map path, every tamper case still ends in RefereeInputError (the sealed map was
    never opened), while the honest inputs reach the sealed map (FileNotFoundError after verification).
(d) registered outcome table: an INVALID job B (canary failure in B / strict replica rule) is reported with every
    target row NOT_ANALYZED (raw value kept in raw_outcome); decisions identical to the frozen referee.
Output: out/t2_referee_inputs.json (aggregates only)
"""
import base64
import copy
import hashlib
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
tmp = tempfile.mkdtemp(prefix="w12_t2_")
res = {}


def law_getter(fx, setting, err, seed):
    J = H.jobs_of(fx)
    cache = {}

    def g(name):
        if name not in cache:
            cache[name] = H.simulate_job(fx, J[name], setting, err, np.random.default_rng(seed + ord(name[0])))
        return cache[name]
    return g


try:
    fx = H.build_fixture(os.path.join(tmp, "fx"), H.seed_of("t2"))
    campaign = H.pinned(fx)
    g = law_getter(fx, "K-median", "none", 11)
    hw = H.run_hardened_chain(fx, g, os.path.join(tmp, "hard"))
    fz = H.run_frozen_chain(fx, g, os.path.join(tmp, "frozen"), require_metadata_id=True)
    same, _, _ = H.same_decisions(fz["verdict"], hw["verdict"])
    res["a_honest"] = dict(hardened_outcome=hw["verdict"]["outcome"], frozen_outcome=fz["verdict"]["outcome"],
                           identical_decisions=bool(same), refused=hw["refused"])
    man, D, S = hw["manifest"], dict(hw["decodes"]), dict(hw["shots"])
    odirs = {j: os.path.dirname(p) for j, p in D.items()}
    COM = [os.path.join(odirs[j], "commitments.json") for j in sorted(odirs)]
    PRE = [json.load(open(os.path.join(odirs[j], "preflight_record.json"))) for j in sorted(odirs)]
    work = os.path.join(tmp, "cases")
    os.makedirs(work)

    def jl(p):
        return json.load(open(p))

    def wj(obj, name):
        p = os.path.join(work, name)
        H.dumpj(obj, p)
        return p

    def hard(decs=None, shots=None, manifest=None, coms=None, pre=None, camp=None, sealed=None):
        try:
            v = H.RFH.campaign_referee(decs or D, sealed or fx["sealed"], camp or campaign, shots or S,
                                       manifest or man, coms or COM, PRE if pre is None else pre)
            return dict(refused=False, outcome=v["outcome"], problems=[])
        except H.RFH.RefereeInputError as e:
            return dict(refused=True, problems=e.problems)
        except FileNotFoundError:
            return dict(refused=False, outcome="SEALED_MAP_OPENED", problems=[])

    def frozen(decs=None, shots=None):
        try:
            v = H.FRV4.campaign_referee({j: jl(p) for j, p in (decs or D).items()}, fx["sealed"], fx["campaign_obj"],
                                        shot_files={j: jl(p) for j, p in (shots or S).items()})
            return dict(outcome=v["outcome"], n_false_reported=v.get("n_false_reported"))
        except Exception as e:                                   # noqa: BLE001
            return dict(outcome=f"EXCEPTION:{type(e).__name__}")

    def dmod(job, fn, recompute=False):
        d = jl(D[job])
        fn(d)
        if recompute:
            d["commitment_sha256"] = H.CM.recompute_commitment(d)
        return dict(D, **{job: wj(d, f"dec_{job}_{len(os.listdir(work))}.json")})

    def smod(job, fn):
        s = jl(S[job])
        fn(s)
        return dict(S, **{job: wj(s, f"shots_{job}_{len(os.listdir(work))}.json")})

    def mmod(fn):
        m = jl(man)
        fn(m)
        return wj(m, f"man_{len(os.listdir(work))}.json")

    def flip_cell(s, fix_sha=True):
        p = s["pubs"][0]
        raw = bytearray(base64.b64decode(p["cells_b64"]))
        raw[3] ^= 0x22
        p["cells_b64"] = base64.b64encode(bytes(raw)).decode()
        if fix_sha:
            p["cells_sha256"] = hashlib.sha256(bytes(raw)).hexdigest()

    def setin(field, val):
        return lambda d: d["inputs"].__setitem__(field, val)

    def alter_target(d):
        t = sorted(c for c, x in d["tables"].items() if x["role"] == "target" and x["certified"])[0]
        d["tables"][t]["cert_key"] = (d["tables"][t]["cert_key"] % 10) + 1

    z = "a" * 64
    cases = {}
    cases["R01_decode_campaign_sha256"] = (dict(decs=dmod("B", setin("campaign_sha256", z))), "DECODE_CAMPAIGN_SHA256:B")
    cases["R02_decode_prereg_sha256"] = (dict(decs=dmod("A", setin("prereg_sha256", z))), "DECODE_PREREG_SHA256:A")
    cases["R03_decode_rule_module_sha256"] = (dict(decs=dmod("A", setin("rule_module_sha256", z))),
                                              "DECODE_RULE_MODULE_SHA256:A")
    cases["R04_decode_analyst_module_sha256"] = (dict(decs=dmod("B", setin("analyst_module_sha256", z))),
                                                 "DECODE_ANALYST_MODULE_SHA256:B")
    cases["R05_decode_analyst_view_sha256"] = (dict(decs=dmod("B", setin("analyst_view_sha256", z))),
                                               "DECODE_ANALYST_VIEW_SHA256:B")
    cases["R06_decode_shot_file_sha256"] = (dict(decs=dmod("B", lambda d: d["inputs"]["shot_file"].__setitem__(
        "sha256", z))), "DECODE_SHOT_FILE_SHA256:B")
    cases["R07_shot_file_cell_changed_sha_fixed"] = (dict(shots=smod("B", flip_cell)), "MANIFEST_SHOT_FILE_SHA256:B")
    cases["R08_shot_file_cell_changed_sha_stale"] = (dict(shots=smod("B", lambda s: flip_cell(s, False))),
                                                     "SHOT_CELLS_SHA256:B")
    cases["R09_manifest_shot_sha256"] = (dict(manifest=mmod(lambda m: m["jobs"]["A"].__setitem__(
        "shot_file_sha256", z))), "MANIFEST_SHOT_FILE_SHA256:A")
    cases["R10_manifest_campaign_sha256"] = (dict(manifest=mmod(lambda m: m.__setitem__("campaign_sha256", z))),
                                             "MANIFEST_CAMPAIGN_SHA256")
    cases["R11_manifest_format"] = (dict(manifest=mmod(lambda m: m.__setitem__("format", "x"))), "MANIFEST_FORMAT")
    cases["R12_manifest_missing_job"] = (dict(manifest=mmod(lambda m: m["jobs"].pop("B"))),
                                         "DECODED_JOBS_DIFFER_FROM_EXPORTED_JOBS")
    cases["R13_decode_withheld"] = (dict(decs={"A": D["A"]}, shots={"A": S["A"]}),
                                    "DECODED_JOBS_DIFFER_FROM_EXPORTED_JOBS")
    cases["R14_decode_table_changed"] = (dict(decs=dmod("B", alter_target)), "DECODE_COMMITMENT_RECOMPUTE:B")
    cases["R15_decode_changed_commitment_recomputed"] = (dict(decs=dmod("B", alter_target, recompute=True)),
                                                         "PUBLISHED_COMMITMENT_MISMATCH:B")
    c16 = jl(COM[0])
    c16["campaign_sha256"] = z
    cases["R16_commitments_other_campaign"] = (dict(coms=[wj(c16, "c16.json")] + COM[1:]),
                                               "PUBLISHED_COMMITMENTS_FORMAT_OR_CAMPAIGN")
    c17 = jl(COM[0])
    c17["commitments"]["A"] = z
    cases["R17_conflicting_commitments"] = (dict(coms=COM + [wj(c17, "c17.json")]), "PUBLISHED_COMMITMENTS_CONFLICT")
    cases["R18_shot_metadata_not_verified"] = (dict(shots=smod("A", lambda s: s["pubs"][2].__setitem__(
        "metadata_id_checked", False))), "SHOT_FILE_METADATA_ID_NOT_VERIFIED:A")
    cases["R19_shot_campaign_sha256_missing"] = (dict(shots=smod("A", lambda s: s.__setitem__("campaign_sha256", None))),
                                                 "SHOT_FILE_CAMPAIGN_SHA256:A")
    cases["R20_shot_exporter_not_pinned"] = (dict(shots=smod("B", lambda s: s.__setitem__("exporter_sha256", z))),
                                             "SHOT_FILE_EXPORTER_NOT_PINNED:B")
    cases["R21_shot_pub_order_changed"] = (dict(shots=smod("B", lambda s: s.__setitem__("pubs", s["pubs"][::-1]))),
                                           "SHOT_FILE_PUB_ORDER_NOT_REGISTERED:B")
    cases["R22_decode_of_other_job"] = (dict(decs=dict(D, B=D["A"])), "DECODE_FORMAT_OR_JOB:B")
    p23 = copy.deepcopy(PRE)
    p23[0]["package_sha256"]["analyst"] = z
    cases["R23_preflight_package_sha256"] = (dict(pre=p23), "PREFLIGHT_PACKAGE_ANALYST:0")
    # R24: a registration whose analyst pin disagrees with analyst.module_sha256 (loaded with its own sha256)
    c24 = json.load(open(fx["campaign"]))
    c24["pins"]["w10_tools/analyst/analyst.py"] = z
    p24 = os.path.join(work, "campaign_r24.json")
    open(p24, "w").write(json.dumps(c24, indent=1) + "\n")
    camp24 = H.P.load_campaign(p24, H.sha(p24))
    cases["R24_registration_inconsistent_pin"] = (dict(camp=camp24), "REGISTRATION_INCONSISTENT_ANALYST_PIN")
    # R25: decodes of a campaign copy with a changed constant (frozen analyst, no sha, shot files without campaign sha)
    c25 = json.load(open(fx["campaign"]))
    c25["order_guard"]["z"] = 80.0
    p25 = os.path.join(work, "campaign_r25.json")
    open(p25, "w").write(json.dumps(c25, indent=1) + "\n")
    d25, s25 = {}, {}
    for j in D:
        prs, ids = g(j)
        s25[j] = os.path.join(work, f"shots_{j}_r25.json")
        H.FEX.export_shots(prs, ids, s25[j], j, require_metadata_id=True)
        d = H.FA.analyze([s25[j]], fx["view"], p25, fx["prereg"], os.path.join(work, "r25"))[j]
        d25[j] = wj(d, f"dec_{j}_r25.json")
    c25p = wj(dict(format="r6-campaign-v4-commitments/1", campaign_sha256=fx["sha"],
                   commitments={j: jl(p)["commitment_sha256"] for j, p in d25.items()}), "c25.json")
    cases["R25_decode_from_changed_campaign"] = (dict(decs=d25, shots=s25, coms=[c25p], pre=[]),
                                                 "DECODE_CAMPAIGN_SHA256:A")
    rows, ok_all = {}, True
    for name, (kw, code) in cases.items():
        h = hard(**kw)
        h_nosealed = hard(sealed=os.path.join(tmp, "no_such_dir", "sealed.json"), **kw)
        fr = frozen(kw.get("decs"), kw.get("shots")) if ("decs" in kw or "shots" in kw) else None
        ok = bool(h["refused"] and code in h["problems"] and h_nosealed["refused"])
        ok_all &= ok
        rows[name] = dict(expected_problem=code, hardened_refused=h["refused"], problems=h["problems"],
                          refused_before_sealed_map=h_nosealed["refused"], frozen_referee=fr, ok=ok)
    res["b_tamper_cases"] = rows
    res["b_all_refused"] = bool(ok_all)
    res["b_frozen_accepted_count"] = sum(1 for r in rows.values() if r["frozen_referee"] and
                                         r["frozen_referee"]["outcome"] in ("success", "partial",
                                                                             "failure-false-certification"))
    res["c_order"] = dict(honest_with_missing_sealed_map=hard(sealed=os.path.join(tmp, "nope", "s.json"))["outcome"])

    # ---------------------------------------------------------------- (d) invalid job B: NOT_ANALYZED rows
    dres = {}
    for err in ("huge_readout_Bonly", "kat_uniform_Bonly"):
        gd = law_getter(fx, "K-median", err, 23)
        hwd = H.run_hardened_chain(fx, gd, os.path.join(tmp, f"hard_{err}"))
        fzd = H.run_frozen_chain(fx, gd, os.path.join(tmp, f"frozen_{err}"), require_metadata_id=True)
        same_d, _, _ = H.same_decisions(fzd["verdict"], hwd["verdict"])
        hv, fv = hwd["verdict"], fzd["verdict"]
        dres[err] = dict(identical_decisions=bool(same_d), outcome=hv["outcome"],
                         validity=hv["trail"][-1].get("validity"), reasons=hv["trail"][-1].get("reasons"),
                         hardened_rows=sorted({r["outcome"] for r in hv.get("targets", {}).values()}),
                         frozen_rows=sorted({r["outcome"] for r in fv.get("targets", {}).values()}),
                         raw_equals_frozen=all(hv["targets"][c]["raw_outcome"] == fv["targets"][c]["outcome"]
                                               for c in fv.get("targets", {})),
                         n_false_reported=hv["n_false_reported"])
    res["d_invalid_job_rows"] = dres
finally:
    shutil.rmtree(tmp, ignore_errors=True)

res["all_ok"] = bool(res["a_honest"]["identical_decisions"] and not res["a_honest"]["refused"] and
                     res["a_honest"]["hardened_outcome"] == "success" and res["b_all_refused"] and
                     res["c_order"]["honest_with_missing_sealed_map"] == "SEALED_MAP_OPENED" and
                     all(v["identical_decisions"] and v["validity"] == "INVALID" and
                         v["hardened_rows"] == ["NOT_ANALYZED"] and v["raw_equals_frozen"]
                         for v in res["d_invalid_job_rows"].values()))
res["sec"] = round(time.time() - t0, 1)
H.dumpj(res, os.path.join(H.OUT, "t2_referee_inputs.json"))
for k, v in res["b_tamper_cases"].items():
    print(f"{k:45s} refused={v['hardened_refused']!s:5s} before_sealed={v['refused_before_sealed_map']!s:5s} "
          f"frozen={v['frozen_referee']}")
print(json.dumps(dict(a=res["a_honest"], c=res["c_order"], d=res["d_invalid_job_rows"]), indent=1))
print("ALL_OK", res["all_ok"], "sec", res["sec"])
