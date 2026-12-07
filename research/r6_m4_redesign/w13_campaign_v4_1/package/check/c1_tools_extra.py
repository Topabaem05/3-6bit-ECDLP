"""c1_tools_extra.py -- w13 package check (copy of w12 check c1 + w13 fix-1 cases): additional tamper / negative-path
cases for the hardened tools (package tools part).

Run:  python -I -B c1_tools_extra.py <tools_dir> <out_json>
  <tools_dir>: the tools part (or a byte-identical mirror of it; the script records the code digest it ran).

Covers the gap the tools part reported (no unit test of the amendment hook's NEGATIVE paths) and adds cases the
tools part did not try.  Law-level data (W4 dmsim stand-in laws, same as the tools tests).  Synthetic campaigns and
synthetic sealed maps live only in a temporary directory under $TMPDIR (outside the repository) and are deleted at
the end.  Output: aggregates only (no IDs, no keys).  Nothing is submitted to IBM; no credentials.
"""
import copy
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
TOOLS = os.path.abspath(sys.argv[1])
OUT = os.path.abspath(sys.argv[2])
sys.path.insert(0, os.path.join(TOOLS, "tests"))
import numpy as np  # noqa: E402
import hwlib as H  # noqa: E402

t0 = time.time()
tmp = tempfile.mkdtemp(prefix="chk_c1_")
res = {"cases": {}}
AM, RFH, RA, EXH, BUH, P = H.AM, H.RFH, H.RA, H.EXH, H.BUH, H.P


def case(name, ok, **info):
    res["cases"][name] = dict(ok=bool(ok), **info)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {json.dumps(info, sort_keys=True, default=str)[:300]}", flush=True)


def code_digest(root):
    """sha256 over (relative path, sha256) of every .py/.json file except out/, logs/, __pycache__."""
    h = hashlib.sha256()
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d not in ("__pycache__", "out", "logs"))
        for f in sorted(fn):
            if f.endswith((".py", ".json")):
                p = os.path.join(dp, f)
                h.update(os.path.relpath(p, root).encode() + b"\0" + hashlib.sha256(open(p, "rb").read()).digest())
    return h.hexdigest()


res["tools_code_digest"] = code_digest(TOOLS)


def getter(fx, setting, err, seed, override=None):
    """law-level job results; override: {pub id: 256-law} replaces the law of single PUBs."""
    J = H.jobs_of(fx)
    cache = {}

    def g(name):
        if name not in cache:
            prs, ids = H.simulate_job(fx, J[name], setting, err, np.random.default_rng(seed + ord(name[0])))
            if override:
                rng = np.random.default_rng(seed + 1000 + ord(name[0]))
                for k, cid in enumerate(ids):
                    if cid in override:
                        n = int(J[name]["pubs"][k]["shots"])
                        cells = rng.choice(256, size=n, p=override[cid])
                        prs[k] = H.pub_result(cells >> 4, cells & 15, cid)
            cache[name] = (prs, ids)
        return cache[name]
    return g


def rewrite_campaign(fx, mutate):
    """Change the synthetic campaign JSON (e.g. add an amendment block) and re-pin it (new sha256)."""
    c = json.load(open(fx["campaign"]))
    mutate(c)
    with open(fx["campaign"], "w") as fh:
        fh.write(json.dumps(c, indent=1) + "\n")
    fx["sha"] = H.sha(fx["campaign"])
    with open(fx["sha_file"], "w") as fh:
        fh.write(f"{fx['sha']}  campaign_v4.json\n")
    fx["campaign_obj"] = c
    return fx


def sig(v):
    return RFH.decision_signature(v)


try:
    # ================================================================== A. amendment hook
    base = json.load(open(H.TEMPLATE_CAMPAIGN))
    noop_blocks = {"absent": "ABSENT", "null": None, "empty": {}, "false": False,
                   "frames_disabled": {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": False, "F": 2}},
                   "frames_empty": {"format": AM.AMENDMENT_FORMAT, "frames": {}},
                   "kf_empty": {"format": AM.AMENDMENT_FORMAT, "kf": {"shots_by_job": {}, "extra_pubs": []}},
                   "note_only": {"format": AM.AMENDMENT_FORMAT, "id": "x", "note": "nothing"}}
    nn = {}
    for k, blk in noop_blocks.items():
        c = copy.deepcopy(base)
        if blk != "ABSENT":
            c["amendment"] = blk
        nn[k] = AM.amendment_config(c) is None
    case("A1_noop_amendment_blocks_are_inactive", all(nn.values()), per_block=nn)

    bad = {"wrong_format": {"format": "x/1", "frames": {"enabled": True, "F": 2, "jobs": ["B"]}},
           "unknown_top_key": {"format": AM.AMENDMENT_FORMAT, "framez": {}},
           "F1": {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": 1, "jobs": ["B"]}},
           "F11": {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": 11, "jobs": ["B"]}},
           "F_float": {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": 2.0, "jobs": ["B"]}},
           "F_bool": {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": True, "jobs": ["B"]}},
           "rule_other": {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": 2, "rule": "F-B",
                                                                     "jobs": ["B"]}},
           "frames_on_gate_job": {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": 2, "jobs": ["A"]}},
           "frames_no_jobs": {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": 2, "jobs": []}},
           "frames_unknown_key": {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": 2, "jobs": ["B"],
                                                                             "seed": 1}},
           "kf_unknown_job": {"format": AM.AMENDMENT_FORMAT, "kf": {"shots_by_job": {"Z": 100}}},
           "kf_negative": {"format": AM.AMENDMENT_FORMAT, "kf": {"shots_by_job": {"A": -5}}},
           "kf_extra_no_id": {"format": AM.AMENDMENT_FORMAT, "kf": {"extra_pubs": [{"job": "A", "shots": 10}]}},
           "budget_factor_lt1": {"format": AM.AMENDMENT_FORMAT, "budget": {"forecast_factor": 0.5}},
           "budget_negative": {"format": AM.AMENDMENT_FORMAT, "budget": {"reserve_s": -1}},
           "budget_bool": {"format": AM.AMENDMENT_FORMAT, "budget": {"reserve_s": True}},
           "not_an_object": ["frames"]}
    br = {}
    for k, blk in bad.items():
        c = copy.deepcopy(base)
        c["amendment"] = blk
        try:
            AM.amendment_config(c)
            br[k] = False
        except AM.AmendmentError:
            br[k] = True
        except Exception as e:                       # any other exception still blocks, but record it
            br[k] = f"other:{type(e).__name__}"
    case("A2_schema_errors_refused", all(v is True for v in br.values()), per_block=br)

    fr_units = {}
    try:
        AM.frame_report([3, 6], [2, 1])
        fr_units["first_mult_not_1_refused"] = False
    except AM.AmendmentError:
        fr_units["first_mult_not_1_refused"] = True
    r = AM.frame_report([4, 8], [1, 2])               # 8 = 2*4
    fr_units["consistent"] = r == dict(reported=4, consistent=True, alarm=False, n_certified=2)
    r = AM.frame_report([4, 9], [1, 2])               # 9 != 8 -> alarm
    fr_units["inconsistent_alarm"] = (r["reported"] == 0 and r["alarm"] and not r["consistent"])
    r = AM.frame_report([4, 0], [1, 2])               # one frame not certified -> no report, no alarm
    fr_units["frame_uncertified"] = (r["reported"] == 0 and not r["alarm"] and not r["consistent"])
    r = AM.frame_report([0, 0, 0], [1, 2, 3])
    fr_units["none_certified"] = (r["reported"] == 0 and not r["alarm"])
    r = AM.frame_report([5, 5], [1, 7])               # key-free label constant: 5 vs 7*5=2 -> alarm
    fr_units["label_constant_alarm"] = (r["alarm"] and r["reported"] == 0)
    # exhaustive: every (l1, lf, c) with l1, lf in 0..10 and c in 2..10: reported != 0 iff l1 != 0 and lf == c*l1
    exh_ok = True
    for l1 in range(11):
        for lf in range(11):
            for cval in range(2, 11):
                r = AM.frame_report([l1, lf], [1, cval])
                want = l1 if (l1 and lf and lf == (cval * l1) % 11) else 0
                want_alarm = bool(l1 and lf and (lf * pow(cval, -1, 11)) % 11 != l1)
                exh_ok &= (r["reported"] == want and r["alarm"] == want_alarm)
    fr_units["exhaustive_F2_990"] = exh_ok
    case("A3_frame_report_units", all(fr_units.values()), **fr_units)

    # apply_amendment on the rev-1 template (draft only; nothing registered)
    ap = {}
    try:
        AM.apply_amendment(base, {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": 2, "jobs": ["B"]}},
                           frame_ids_by_job={"B": ["FX%04d" % i for i in range(9)]})
        ap["wrong_number_of_frame_ids_refused"] = False
    except AM.AmendmentError:
        ap["wrong_number_of_frame_ids_refused"] = True
    tgt = [p["id"] for p in base["jobs"][1]["pubs"] if p["role"] == "target"]
    try:
        AM.apply_amendment(base, {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": 2, "jobs": ["B"]}},
                           frame_ids_by_job={"B": tgt[:1] + ["FX%04d" % i for i in range(9)]})
        ap["colliding_frame_id_refused"] = False
    except AM.AmendmentError:
        ap["colliding_frame_id_refused"] = True
    d2 = AM.apply_amendment(base, {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": 2, "jobs": ["B"]}},
                            frame_ids_by_job={"B": ["FX%04d" % i for i in range(10)]})
    jb = [j for j in d2["campaign"]["jobs"] if j["name"] == "B"][0]
    ap["F2_job_B_pubs"] = len(jb["pubs"])
    ap["F2_caps"] = d2["report"]["caps_after"]
    ap["F2_worst_sum_caps"] = d2["report"]["budget"]["worst_sum_caps_s"]
    ap["F2_budget_ok"] = d2["report"]["budget"]["ok"]
    ap["F2_target_block_sorted"] = [p["id"] for p in jb["pubs"] if p["role"] == "target"] == \
        sorted(p["id"] for p in jb["pubs"] if p["role"] == "target")
    ap["F2_status_is_draft"] = d2["campaign"]["status"].startswith("DRAFT")
    try:
        AM.apply_amendment(base, {"format": AM.AMENDMENT_FORMAT, "frames": {"enabled": True, "F": 10, "jobs": ["B"]}},
                           frame_ids_by_job={"B": ["FX%04d" % i for i in range(90)]})
        ap["F10_budget"] = "accepted"
    except AM.AmendmentError as e:
        ap["F10_budget"] = "refused: " + str(e)[:80]
    d3 = AM.apply_amendment(base, {"format": AM.AMENDMENT_FORMAT,
                                   "kf": {"shots_by_job": {"A": 16384, "B": 16384},
                                          "extra_pubs": [{"id": "KFX001", "job": "B", "shots": 8192}]}})
    ap["kf_changes"] = len(d3["report"]["kf_changes"])
    ap["kf_caps"] = d3["report"]["caps_after"]
    ap["kf_budget_ok"] = d3["report"]["budget"]["ok"]
    ok = (ap["wrong_number_of_frame_ids_refused"] and ap["colliding_frame_id_refused"] and ap["F2_budget_ok"]
          and ap["F2_job_B_pubs"] == 27 and ap["F2_target_block_sorted"] and ap["F2_status_is_draft"]
          and ap["F2_worst_sum_caps"] <= 470 and ap["kf_budget_ok"] and ap["kf_changes"] == 3)
    case("A4_apply_amendment_draft", ok, **ap)

    # A5: no-op amendment block in a (synthetic) registration -> identical decisions to no block
    sigs = {}
    for k, blk in (("absent", "ABSENT"), ("frames_disabled", noop_blocks["frames_disabled"]),
                   ("null", None)):
        fx = H.build_fixture(os.path.join(tmp, f"a5_{k}"), H.seed_of("c1a5"))
        if blk != "ABSENT":
            rewrite_campaign(fx, lambda c, b=blk: c.__setitem__("amendment", b))
        hw = H.run_hardened_chain(fx, getter(fx, "K-median", "none", 501), os.path.join(tmp, f"a5_{k}_run"))
        s = sig(hw["verdict"])
        sigs[k] = json.dumps(s, sort_keys=True)
        res.setdefault("a5_outcomes", {})[k] = hw["verdict"]["outcome"]
    case("A5_noop_block_same_decisions", len(set(sigs.values())) == 1, outcomes=res["a5_outcomes"])

    # A6: F-C rule end to end at law level (frames F = 2)
    fx = H.build_fixture(os.path.join(tmp, "a6"), H.seed_of("c1a6"), frames_F=2)
    frames = fx["frames"]
    tkeys = fx["targets"]
    out6 = {}
    hw = H.run_hardened_chain(fx, getter(fx, "K-median", "none", 601), os.path.join(tmp, "a6_honest"))
    v = hw["verdict"]
    out6["honest"] = dict(outcome=v["outcome"], n_ok=v.get("n_certified_correct"), n_false=v.get("n_false_raw"),
                          alarms=(v.get("frames") or {}).get("n_targets_with_frame_alarm"), refused=hw["refused"])
    honest_ok = (v["outcome"] == "success" and not hw["refused"])
    honest_art = hw
    # (i) key-free label-constant device: every target-role PUB shows label lam -> frames disagree -> FRAME_ALARM
    fxl = dict(fx, **{"lambda": 4})
    hw = H.run_hardened_chain(fxl, getter(fxl, "K-median", "label_constant_device", 602), os.path.join(tmp, "a6_lc"))
    v = hw["verdict"]
    reasons = (v.get("trail") or [{}])[-1].get("reasons", [])
    out6["label_constant"] = dict(outcome=v["outcome"], n_false_reported=v.get("n_false_reported"),
                                  n_false_raw=v.get("n_false_raw"), frame_alarm="FRAME_ALARM" in reasons,
                                  rows_not_analyzed=all(r.get("outcome") == "NOT_ANALYZED"
                                                        for r in (v.get("targets") or {}).values()))
    lc_ok = (v["outcome"] == "no-conclusion" and v.get("n_false_reported") == 0 and "FRAME_ALARM" in reasons)
    # same device WITHOUT the amendment: the frozen and hardened chains certify the label (false certifications)
    fx0 = H.build_fixture(os.path.join(tmp, "a6_noam"), H.seed_of("c1a6"))
    fx0["lambda"] = 4
    hw0 = H.run_hardened_chain(fx0, getter(fx0, "K-median", "label_constant_device", 602), os.path.join(tmp, "a6_n"))
    fz0 = H.run_frozen_chain(fx0, getter(fx0, "K-median", "label_constant_device", 602), os.path.join(tmp, "a6_nf"),
                             require_metadata_id=True)
    out6["label_constant_without_amendment"] = dict(hardened=hw0["verdict"]["outcome"],
                                                    hardened_false=hw0["verdict"].get("n_false_reported"),
                                                    frozen=fz0["verdict"]["outcome"],
                                                    frozen_false=fz0["verdict"].get("n_false_reported"))
    # (ii) one frame of one target carries a WRONG key law -> alarm (that frame certifies a non-matching label)
    f0 = sorted(frames)[0]
    t0id = frames[f0]["target"]
    right = (frames[f0]["c"] * tkeys[t0id]) % 11
    wrong = [k for k in range(1, 11) if k != right][0]
    lawsK = H.laws("K-median")
    hw = H.run_hardened_chain(fx, getter(fx, "K-median", "none", 603, override={f0: lawsK[wrong]}),
                              os.path.join(tmp, "a6_wrongframe"))
    v = hw["verdict"]
    reasons = (v.get("trail") or [{}])[-1].get("reasons", [])
    out6["one_wrong_frame"] = dict(outcome=v["outcome"], frame_alarm="FRAME_ALARM" in reasons,
                                   n_false_reported=v.get("n_false_reported"))
    wf_ok = v["outcome"] == "no-conclusion" and "FRAME_ALARM" in reasons and v.get("n_false_reported") == 0
    # (iii) one frame uninformative (uniform law): that target is NOT_CERTIFIED, no alarm -> partial
    hw = H.run_hardened_chain(fx, getter(fx, "K-median", "none", 604, override={f0: np.full(256, 1 / 256)}),
                              os.path.join(tmp, "a6_uniformframe"))
    v = hw["verdict"]
    out6["one_uniform_frame"] = dict(outcome=v["outcome"], n_ok=v.get("n_certified_correct"),
                                     n_false=v.get("n_false_raw"),
                                     row=(v.get("targets") or {}).get(t0id, {}).get("outcome"))
    uf_ok = (v["outcome"] == "partial" and v.get("n_certified_correct") == 9 and v.get("n_false_raw") == 0
             and out6["one_uniform_frame"]["row"] == "NOT_CERTIFIED")
    out6["label_constant_without_amendment_false_cert"] = (
        out6["label_constant_without_amendment"]["frozen"] == "failure-false-certification")
    case("A6_frame_rule_negative_paths", honest_ok and lc_ok and wf_ok and uf_ok, **out6)

    # A7: sealed frame-map inconsistencies are refused (no verdict), using the honest frame-run artifacts
    man, D, S = honest_art["manifest"], dict(honest_art["decodes"]), dict(honest_art["shots"])
    odirs = {j: os.path.dirname(p) for j, p in D.items()}
    COM = [os.path.join(odirs[j], "commitments.json") for j in sorted(odirs)]
    PRE = [json.load(open(os.path.join(odirs[j], "preflight_record.json"))) for j in sorted(odirs)]
    camp = H.pinned(fx)
    sealed0 = json.load(open(fx["sealed"]))
    sdir = os.path.dirname(fx["sealed"])

    def referee_with(mutate):
        s = copy.deepcopy(sealed0)
        mutate(s["circuits"])
        p = os.path.join(sdir, "sealed_mut.json")
        json.dump(s, open(p, "w"))
        try:
            v = RFH.campaign_referee(D, p, camp, S, man, COM, PRE)
            return dict(refused=False, outcome=v["outcome"])
        except RFH.RefereeInputError as e:
            return dict(refused=True, problems=e.problems)
        except Exception as e:
            return dict(refused="other", error=type(e).__name__, msg=str(e)[:100])

    fids = sorted(frames)
    muts = {
        "frame_key_inconsistent": lambda c: c[fids[0]].__setitem__("key", (c[fids[0]]["key"] % 10) + 1),
        "frame_target_unknown": lambda c: c[fids[0]].__setitem__("target", "ZZZZZZ"),
        "frame_c_out_of_range": lambda c: c[fids[0]].__setitem__("c", 1),
        "frame_c_not_int": lambda c: c[fids[0]].__setitem__("c", "3"),
        "frame_dropped_from_map": lambda c: c.pop(fids[0]),
        "two_frames_same_target": lambda c: c[fids[1]].update(target=c[fids[0]]["target"], c=c[fids[0]]["c"],
                                                               key=c[fids[0]]["key"]),
        "frame_relabelled_target": lambda c: c[fids[0]].update(role="target", key=c[fids[0]]["key"]),
    }
    a7 = {k: referee_with(m) for k, m in muts.items()}
    a7["control_unmodified"] = referee_with(lambda c: None)
    ok7 = all(a7[k]["refused"] is True for k in muts) and a7["control_unmodified"] == dict(refused=False,
                                                                                         outcome="success")
    case("A7_sealed_frame_map_inconsistencies_refused", ok7, **a7)

    # ================================================================== B. referee extras
    fx = H.build_fixture(os.path.join(tmp, "b"), H.seed_of("c1b"))
    camp = H.pinned(fx)
    hw = H.run_hardened_chain(fx, getter(fx, "K-median", "none", 701), os.path.join(tmp, "b_run"))
    man, D, S = hw["manifest"], dict(hw["decodes"]), dict(hw["shots"])
    odirs = {j: os.path.dirname(p) for j, p in D.items()}
    COM = [os.path.join(odirs[j], "commitments.json") for j in sorted(odirs)]
    PRE = [json.load(open(os.path.join(odirs[j], "preflight_record.json"))) for j in sorted(odirs)]
    b = {"honest": hw["verdict"]["outcome"]}

    def hard(**kw):
        a = dict(decodes=D, sealed=fx["sealed"], campaign=camp, shot_files=S, manifest=man,
                 published_commitments=COM, preflight_records=PRE)
        a.update(kw)
        try:
            v = RFH.campaign_referee(**a)
            return dict(refused=False, outcome=v["outcome"], n_false=v.get("n_false_reported"))
        except (RFH.RefereeInputError, P.PinError) as e:
            return dict(refused=True, problems=getattr(e, "problems", [str(e)[:80]]))
        except Exception as e:
            return dict(refused="other", error=type(e).__name__)

    # B1 conflicting published commitments for the same job
    c2 = json.load(open(COM[0]))
    jn = sorted(c2["commitments"])[0]
    c2["commitments"][jn] = "0" * 64
    p2 = os.path.join(tmp, "b_conflict.json")
    json.dump(c2, open(p2, "w"))
    b["B1_conflicting_commitments"] = hard(published_commitments=COM + [p2])
    # B2 shot files of A and B exchanged
    if len(S) == 2:
        b["B2_shot_files_exchanged"] = hard(shot_files={"A": S["B"], "B": S["A"]})
    # B3 consistent forgery by an analyst who also rewrites the commitments.json the referee is given:
    #     flip one target certification, recompute commitment in decode AND in the local commitments file
    dB = json.load(open(D["B"]))
    tid = sorted(t for t, r in dB["tables"].items() if r.get("role") == "target" and r.get("certified"))[0]
    dB["tables"][tid]["cert_key"] = (int(dB["tables"][tid]["cert_key"]) % 10) + 1
    dB["commitment_sha256"] = H.CM.recompute_commitment(dB)
    pB = os.path.join(tmp, "b_forged_decode_B.json")
    json.dump(dB, open(pB, "w"))
    cf = [json.load(open(x)) for x in COM]
    for c in cf:
        if "B" in c["commitments"]:
            c["commitments"]["B"] = dB["commitment_sha256"]
    pcs = []
    for i, c in enumerate(cf):
        pcs.append(os.path.join(tmp, f"b_forged_com_{i}.json"))
        json.dump(c, open(pcs[-1], "w"))
    pre_f = copy.deepcopy(PRE)
    for r in pre_f:
        if "B" in (r.get("commitments") or {}):
            r["commitments"]["B"] = dB["commitment_sha256"]
    b["B3a_forgery_vs_original_published_commitments"] = hard(decodes=dict(D, B=pB))
    b["B3b_forgery_with_rewritten_local_commitments_and_preflight"] = hard(decodes=dict(D, B=pB),
                                                                           published_commitments=pcs,
                                                                           preflight_records=pre_f)
    # B4 shot file passed as dict (docstring says allowed)
    b["B4_shot_file_as_dict"] = hard(shot_files={k: json.load(open(v)) for k, v in S.items()})
    # B5 CLI: --out under ANY directory named referee_sealed is accepted, including one inside a (fake) repository
    fake_repo_out = os.path.join(tmp, "fake_repo", "research", "x", "referee_sealed", "verdict.json")
    os.makedirs(os.path.dirname(fake_repo_out))
    argv = ["--campaign", fx["campaign"], "--campaign-sha256-file", fx["sha_file"], "--sealed", fx["sealed"],
            "--decode", *[D[j] for j in sorted(D)], "--shots", *[S[j] for j in sorted(S)], "--manifest", man,
            "--commitments", *COM, "--out", fake_repo_out]
    try:
        rc = RFH.main(argv)
    except SystemExit as e:
        rc = e.code
    gi = open(os.path.join(H.R6, "..", "..", ".gitignore")).read() if os.path.exists(
        os.path.join(H.R6, "..", "..", ".gitignore")) else ""
    b["B5_cli_out_name_check_only"] = dict(rc=rc, written=os.path.exists(fake_repo_out),
                                           repo_gitignore_has_referee_sealed_rule="referee_sealed" in gi)
    ok_b = (b["honest"] == "success" and b["B1_conflicting_commitments"]["refused"] is True
            and b.get("B2_shot_files_exchanged", {}).get("refused") is True
            and b["B3a_forgery_vs_original_published_commitments"]["refused"] is True)
    case("B_referee_extra_tampers", ok_b, **b)
    res["b_notes"] = dict(
        B3b="accepted => the published commitment must be read from the public record, never from the analyst's "
            "local commitments.json (procedure, not code)" if b["B3b_forgery_with_rewritten_local_commitments_and_preflight"]
        .get("refused") is False else "refused",
        B4="TypeError/no verdict (docstring nit already reported by the tools part)",
        B5="the CLI guard is a path-name check only; it accepts a referee_sealed/ inside a git work tree, and the "
           "repository .gitignore has no referee_sealed rule")

    # ================================================================== C. preflight extras
    c = {}
    jA = "A"
    adir0 = os.path.join(tmp, "c_adir0")
    H.make_analyst_dir(fx, {jA: S[jA]}, adir0)

    def chk(adir, **kw):
        try:
            RA.check(adir, fx["allowlist"], fx["sha"], man, **kw)
            return dict(refused=False)
        except RA.PreflightRefused as e:
            return dict(refused=True, problems=getattr(e, "problems", [str(e)[:80]]))

    c["control"] = chk(adir0)
    adir = os.path.join(tmp, "c_fifo")
    shutil.copytree(adir0, adir)
    os.mkfifo(os.path.join(adir, "zz_fifo"))

    def _alarm(*_):
        raise TimeoutError("hang")
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(20)
    try:
        c["C1_fifo"] = chk(adir)
    except TimeoutError:
        c["C1_fifo"] = dict(refused="HANG")
    signal.alarm(0)
    adir = os.path.join(tmp, "c_homoglyph")
    shutil.copytree(adir0, adir)
    shutil.copy2(os.path.join(adir, "analyst.py"), os.path.join(adir, "аnalyst.py"))   # Cyrillic a
    c["C2_homoglyph_extra_file"] = chk(adir)
    # C3: hostile caller environment (PYTHONPATH / PYTHONSTARTUP / PYTHONHOME-free) must not reach the analyst run
    plant = os.path.join(tmp, "c_plant")
    os.makedirs(plant)
    marker = os.path.join(tmp, "c_marker")
    code = f"open({marker!r}, 'a').write('x')\n"
    for f in ("json.py", "sitecustomize.py", "usercustomize.py", "numpy.py", "startup.py"):
        open(os.path.join(plant, f), "w").write(code + ("from json import *\n" if f == "json.py" else ""))
    old = {k: os.environ.get(k) for k in ("PYTHONPATH", "PYTHONSTARTUP", "PYTHONUSERBASE")}
    os.environ.update(PYTHONPATH=plant, PYTHONSTARTUP=os.path.join(plant, "startup.py"), PYTHONUSERBASE=plant)
    try:
        od = os.path.join(tmp, "c_env_out")
        RA.run(adir0, fx["allowlist"], fx["sha"], man, od)
        same = open(os.path.join(od, f"decode_{jA}.json"), "rb").read() == open(D[jA], "rb").read()
        c["C3_hostile_env"] = dict(ran=True, marker_created=os.path.exists(marker), decode_identical=same)
    except Exception as e:
        c["C3_hostile_env"] = dict(ran=False, error=type(e).__name__, msg=str(e)[:120],
                                   marker_created=os.path.exists(marker))
    finally:
        for k, v0 in old.items():
            if v0 is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v0
    ok_c = (c["control"]["refused"] is False and c["C1_fifo"]["refused"] is True
            and c["C2_homoglyph_extra_file"]["refused"] is True
            and c["C3_hostile_env"].get("ran") and not c["C3_hostile_env"]["marker_created"]
            and c["C3_hostile_env"]["decode_identical"])
    case("C_preflight_extra", ok_c, **c)

    # ================================================================== D. export extras
    d = {}
    J = H.jobs_of(fx)
    prs, ids = H.simulate_job(fx, J["A"], "K-median", "none", np.random.default_rng(9))

    def exp(results, label, idl=None):
        mp = os.path.join(tmp, f"d_{label}_manifest.json")
        sp = os.path.join(tmp, f"d_{label}_shots.json")
        try:
            EXH.export_shots(results, idl or ids, sp, "A", camp, manifest_path=mp)
            return dict(refused=False, shot_written=os.path.exists(sp))
        except (EXH.ExportRefused, P.PinError, ValueError) as e:
            return dict(refused=True, shot_written=os.path.exists(sp), msg=str(e)[:90])
        except Exception as e:
            return dict(refused="other", error=type(e).__name__, msg=str(e)[:90], shot_written=os.path.exists(sp))

    from qiskit.primitives.containers import BitArray, DataBin, SamplerPubResult
    d["control"] = exp(prs, "control")
    p5 = list(prs)
    u = np.zeros(8192, np.uint8)
    p5[0] = SamplerPubResult(DataBin(ca=BitArray(u.reshape(-1, 1), 5), cb=BitArray(u.reshape(-1, 1), 4), shape=()),
                             metadata={"shots": 8192, "circuit_metadata": {"id": ids[0]}})
    d["D1_ca_5_bits"] = exp(p5, "5bits")
    pr = list(prs)
    pr[0] = SamplerPubResult(DataBin(cb=prs[0].data.cb, ca=prs[0].data.ca, shape=()),
                             metadata=prs[0].metadata)
    d["D2_register_declaration_order_swapped(benign)"] = exp(pr, "regorder")
    p3 = list(prs)
    p3[0] = SamplerPubResult(DataBin(ca=prs[0].data.ca, cb=prs[0].data.cb, cc=prs[0].data.ca, shape=()),
                             metadata=prs[0].metadata)
    d["D3_extra_register"] = exp(p3, "extrareg")
    p4 = list(prs)
    p4[0] = H.pub_result(np.zeros(8191, np.uint8), np.zeros(8191, np.uint8), ids[0])
    d["D4_one_pub_short_8191"] = exp(p4, "short")
    p6 = list(prs)
    p6[0] = SamplerPubResult(prs[0].data, metadata={"shots": 8192, "circuit_metadata": {"id": " " + ids[0]}})
    d["D5_metadata_id_whitespace"] = exp(p6, "ws")
    case("D_export_extra", d["control"]["refused"] is False and d["D1_ca_5_bits"]["refused"] is True
         and d["D5_metadata_id_whitespace"]["refused"] is True
         and all(v.get("shot_written") is False for k, v in d.items() if v.get("refused") is True), **d)
    res["d_notes"] = dict(D4="a short PUB is exported (the frozen analyst then marks the job incomplete -> STOP); "
                             "export refusal is not required by the registration")

    # ================================================================== E. budget extras (real rev-1 registration)
    e = {}
    real = P.load_campaign(H.TEMPLATE_CAMPAIGN, open(H.TEMPLATE_SHA_FILE).read().split()[0])
    for lab, val in (("inf", float("inf")), ("string", "21.0"), ("none", None), ("bool", True)):
        try:
            r = BUH.next_job_cap(real, "B", {"A": val})
            e[f"E1_usage_{lab}"] = dict(refused=False, cap=r["cap_s"], stop=r["stop"])
        except (ValueError, TypeError) as ex:
            e[f"E1_usage_{lab}"] = dict(refused=True, msg=str(ex)[:80])
    r = BUH.next_job_cap(real, "B", {"A": 150.0}, submitted_caps={"A": 200})
    e["E2_submitted_cap_above_registered_UA150"] = dict(stop=r["stop"], cap=r["cap_s"], reasons=r["reasons"])
    r = BUH.next_job_cap(real, "B", {"A": 150.0})
    e["E2_control_registered_cap_UA150"] = dict(stop=r["stop"], cap=r["cap_s"], reasons=r["reasons"])
    rf = H.FB.next_job_cap(real, "B", 150.0, 5.0)
    e["E2_frozen_budget_UA150"] = dict(cap=rf.get("cap_s"), stop=rf.get("stop"))
    for lab, val in (("nan", float("nan")), ("negative", -1.0)):
        try:
            BUH.next_job_cap(real, "B", {"A": val})
            e[f"E1_usage_{lab}"] = dict(refused=False)
        except (ValueError, TypeError) as ex:
            e[f"E1_usage_{lab}"] = dict(refused=True, msg=str(ex)[:80])
    case("E1_budget_bad_usage_refused", all(e[f"E1_usage_{k}"]["refused"] for k in ("inf", "none", "nan", "negative")),
         **{k: v for k, v in e.items() if k.startswith("E1_")})
    case("E2_budget_registered_cap_rule_with_operator_cap_above_registration",
         e["E2_control_registered_cap_UA150"]["stop"] and e["E2_submitted_cap_above_registered_UA150"]["stop"],
         **{k: v for k, v in e.items() if k.startswith("E2_")})
    # w13 fix 1: a submitted cap above the registered cap is refused even when U_A is small; record_usage refuses it
    e3 = {}
    for lab, sub, ua in (("above_UA30", 134, 30.0), ("above_UA150", 200, 150.0), ("equal_UA137", 133, 137.0),
                         ("lower_UA106", 100, 106.0), ("lower_UA104", 100, 104.0), ("float_equal_UA30", 133.0, 30.0)):
        r = BUH.next_job_cap(real, "B", {"A": ua}, submitted_caps={"A": sub})
        e3[f"E3_{lab}"] = dict(stop=r["stop"], cap=r["cap_s"], reasons=r["reasons"])
    for lab, sub in (("bool", True), ("string", "133"), ("nan", float("nan")), ("zero", 0)):
        try:
            BUH.next_job_cap(real, "B", {"A": 30.0}, submitted_caps={"A": sub})
            e3[f"E3_bad_{lab}"] = dict(refused=False)
        except (ValueError, TypeError) as ex:
            e3[f"E3_bad_{lab}"] = dict(refused=True, msg=str(ex)[:60])
    ok3 = (e3["E3_above_UA30"]["stop"] and "SUBMITTED_CAP_ABOVE_REGISTERED:A" in e3["E3_above_UA30"]["reasons"]
           and e3["E3_above_UA150"]["stop"] and not e3["E3_equal_UA137"]["stop"] and e3["E3_lower_UA106"]["stop"]
           and not e3["E3_lower_UA104"]["stop"] and not e3["E3_float_equal_UA30"]["stop"]
           and all(e3[f"E3_bad_{k}"]["refused"] for k in ("bool", "string", "nan", "zero")))
    case("E3_w13_fix1_submitted_cap_above_registered_refused", ok3, **e3)
    res["nits"] = dict(E1_bool_or_numeric_string_usage_accepted=not (e["E1_usage_bool"]["refused"]
                                                                       and e["E1_usage_string"]["refused"]))
    res["e_notes"] = dict(E2="FINDING if E2_submitted_cap_above_registered_UA150.stop is False: a job submitted with "
                             "a cap ABOVE the registered cap moves the 'cap not honoured' threshold; the registered "
                             "rule (U_A > cap_A + 5 s -> no B) uses the registered cap_A = 133 s (w12 finding; "
                             "w13 fix 1 makes it STOP with SUBMITTED_CAP_ABOVE_REGISTERED)",
                          E1_string="a numeric string usage is accepted if not refused")

    # ================================================================== F. pinning extras
    f = {}
    bom = os.path.join(tmp, "f_bom.sha256")
    open(bom, "wb").write(b"\xef\xbb\xbf" + open(H.TEMPLATE_SHA_FILE, "rb").read())
    try:
        P.resolve_expected_sha256(None, bom)
        f["F1_bom_sha_file"] = "accepted"
    except P.PinError:
        f["F1_bom_sha_file"] = "refused"
    try:
        P.load_campaign(H.TEMPLATE_CAMPAIGN, "6763d569")
        f["F2_prefix_only"] = "accepted"
    except P.PinError:
        f["F2_prefix_only"] = "refused"
    sym = os.path.join(tmp, "f_sym.json")
    os.symlink(H.TEMPLATE_CAMPAIGN, sym)
    try:
        P.load_campaign(sym, open(H.TEMPLATE_SHA_FILE).read().split()[0])
        f["F3_symlinked_campaign_same_bytes"] = "accepted"
    except P.PinError:
        f["F3_symlinked_campaign_same_bytes"] = "refused"
    fz = os.path.join(tmp, "f_frozen")
    shutil.copytree(os.path.join(TOOLS, "frozen"), fz)
    with open(os.path.join(fz, "w10_tools", "referee", "referee.py"), "a") as fh:
        fh.write("\n# tamper\n")
    try:
        RFH.load_frozen_referee(real, fz)
        f["F4_tampered_frozen_referee"] = "accepted"
    except (P.PinError, RuntimeError):
        f["F4_tampered_frozen_referee"] = "refused"
    case("F_pinning_extra", f["F2_prefix_only"] == "refused" and f["F4_tampered_frozen_referee"] == "refused", **f)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    res["tmp_removed"] = not os.path.exists(tmp)
    res["sec"] = round(time.time() - t0, 1)
    res["all_ok"] = all(v["ok"] for v in res["cases"].values())
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True, default=str)
    print("ALL_OK", res["all_ok"], "sec", res["sec"])
