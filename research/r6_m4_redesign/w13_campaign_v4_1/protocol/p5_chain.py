"""p5_chain.py -- identity of the vectorised v4.1 simulator (v41sim) with the PINNED rev-1 tools + the v4.1 wrappers,
tamper tests of the new rules, pre-job evaluator tests and an import/open closure audit of the v4.1 analyst.

Simulation only.  For sample campaigns the SAME per-shot records that v41sim drew are pushed through:
  qiskit SamplerPubResult (BitArray ca / cb, circuit metadata id)          [w10_tools/w10lib.pub_result, pinned]
  Job A: pinned export_shots(..., campaign_path, require_metadata_id=True)  [w10_tools/operator/export_shots.py]
  Job B: PUB results in the COMMITTED submission order (pub_order_v41.derive_order(draft seed)) -> operator_v41.
         reorder_to_registered (by metadata id) -> pinned export_shots in the registered order -> submission record
  analyst_v41.analyze_v41 in an ISOLATED directory holding only the v4.1 allow-list files (pinned analyst.py inside)
  referee_v41: gate_decision_v41, campaign_referee_v41 (pinned referee_v4.py / referee.py inside); and the frozen
  rev-1 referee_v4.campaign_referee on the same decodes.
Compared with v41sim: KF-G log E (A, B), gate action (rev 1 and v4.1), campaign outcome (rev 1 and v4.1), certified-
correct / false counts, Job B validity.  Registration: out/test_campaign_v4_1_SIMULATION_ONLY.json (p8_fragment.py).
Output: out/p5_chain.json (counts only, no IDs, no keys).  Run: OMP_NUM_THREADS=2 python -I -B p5_chain.py
"""
import copy
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import v41lib as V  # noqa: E402
import v41sim as S  # noqa: E402
import pub_order_v41 as PO  # noqa: E402
import operator_v41 as OP  # noqa: E402
import prejob_v41 as PJ  # noqa: E402
import referee_v41 as RF41  # noqa: E402

TMP = os.environ.get("TMPDIR", "/tmp")
TEST_CAMPAIGN = os.path.join(V.OUT, "test_campaign_v4_1_SIMULATION_ONLY.json")
SEALED_KEYS = os.path.join(V.W8, "referee_sealed", "sealed_manifest.json")
SEED_FILE = os.path.join(HERE, "referee_sealed", "pub_order_seed_DRAFT.json")
SCEN = [
    ("honest K-median", "K-median", None, 30),
    ("honest K-layered", "K-layered", None, 20),
    ("honest K-median-x1.5", "K-median-x1.5", None, 20),
    ("honest K-median-x2", "K-median-x2", None, 20),
    ("KF-only copy eps=0.30 (KF-G is the only blocker)", "K-median",
     dict(family="map", name="copy_id", eps=0.30, roles=["kf"]), 20),
    ("copy eps=0.20 all PUBs", "K-median", dict(family="map", name="copy_id", eps=0.20), 15),
    ("map:2,8 eps=0.45", "K-median", dict(family="map", name="map:2,8", eps=0.45), 15),
    ("slot copy eps=0.20 on Job B slots 0-9", "K-median",
     dict(family="map", name="copy_id", eps=0.20, roles=["target", "kat", "kf", "cal"], jobs=["B"],
          b_slots=list(range(10))), 20),
]


def load(path, name, sha):
    return V.WL.load_mod(path, name, sha)


def isolated_dir(test_c_path, allow):
    d = tempfile.mkdtemp(prefix="w13p_analyst_", dir=TMP)
    src = {"analyst.py": os.path.join(V.W10, "analyst", "analyst.py"),
           "rule_s_v3.py": os.path.join(V.W10, "analyst", "rule_s_v3.py"),
           "prereg_rule_s_v3.json": os.path.join(V.W10, "analyst", "prereg_rule_s_v3.json"),
           "analyst_view.json": os.path.join(V.W11, "analyst_view.json"),
           "kfg_v41.py": os.path.join(HERE, "kfg_v41.py"), "analyst_v41.py": os.path.join(HERE, "analyst_v41.py")}
    for m in allow["fixed_members"]:
        shutil.copyfile(src[m["file"]], os.path.join(d, m["file"]))
        assert V.sha256_file(os.path.join(d, m["file"])) == m["sha256"], m["file"]
    shutil.copyfile(test_c_path, os.path.join(d, "campaign_v4_1.json"))
    return d


def main():
    t0 = time.time()
    c, _ = V.WS.load_campaign()
    tsha = V.sha256_file(TEST_CAMPAIGN)
    tc = V.loadj(TEST_CAMPAIGN)
    allow = V.loadj(os.path.join(HERE, "analyst_allowlist_v4_1_DRAFT.json"))
    W10L = load(os.path.join(V.W10, "w10lib.py"), "w10lib_w13", V.UPSTREAM_PINS["w10_tools/w10lib.py"])
    EX = load(os.path.join(V.W10, "operator", "export_shots.py"), "export_shots_w13",
              tc["pins"]["w10_tools/operator/export_shots.py"])
    iso = isolated_dir(TEST_CAMPAIGN, allow)
    cpath = os.path.join(iso, "campaign_v4_1.json")
    spec = importlib.util.spec_from_file_location("analyst_v41_iso", os.path.join(iso, "analyst_v41.py"))
    AN = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(AN)
    ctx = RF41.Ctx(TEST_CAMPAIGN, tsha, V.R6)
    seal = V.loadj(SEED_FILE)
    sealed_order = dict(seed=seal["seed"], commitment_sha256=seal["commitment_sha256"])
    J = {j["name"]: j for j in tc["jobs"]}
    regA = [p["id"] for p in J["A"]["pubs"]]
    regB = [p["id"] for p in J["B"]["pubs"]]
    orderB = PO.derive_order(seal["seed"], regB)
    slot_of = np.array([orderB.index(i) for i in regB])
    rs = V.WL.rule()[1]
    truth = V.Truth()
    work = tempfile.mkdtemp(prefix="w13p_chain_", dir=TMP)
    mism = dict(kfgA_logE=0, kfgB_logE=0, gate_v4=0, gate_v41=0, outcome_v4=0, outcome_v41=0, n_ok=0, n_false=0,
                validity_v41=0, export_refused=0, order_verify_fail=0)
    max_dle = 0.0
    counts = {}
    n_trials = n_b = 0

    def export(jn, cells_by_id, ids_reg, row, order=None):
        if order is None:
            prs = [W10L.pub_result(np.asarray(cells_by_id[i][row], np.int64) >> 4,
                                   np.asarray(cells_by_id[i][row], np.int64) & 15, i) for i in ids_reg]
            sub, ret = ids_reg, ids_reg
        else:
            prs_sub = [W10L.pub_result(np.asarray(cells_by_id[i][row], np.int64) >> 4,
                                       np.asarray(cells_by_id[i][row], np.int64) & 15, i) for i in order]
            prs, ret = OP.reorder_to_registered(prs_sub, order, ids_reg)
            sub = order
        sp = os.path.join(work, f"shots_{jn}.json")
        if os.path.exists(sp):
            os.remove(sp)
        ex = EX.export_shots(prs, ids_reg, sp, jn, campaign_path=cpath, require_metadata_id=True)
        rec = OP.submission_record(jn, tsha, ids_reg, sub, ret)
        return sp, ex, rec

    def analyse(sp):
        od = os.path.join(work, "dec")
        shutil.rmtree(od, ignore_errors=True)
        r = AN.analyze_v41([sp], os.path.join(iso, "analyst_view.json"), cpath,
                           os.path.join(iso, "prereg_rule_s_v3.json"), od, tsha)
        (jn, v), = r.items()
        return v["decode"], v["kfg"]

    keep_example = {}
    for name, setting, spec_, T in SCEN:
        src = V.LawSource(setting, spec_, truth)
        b = S.run_batch(c, src, T, f"p5|{name}", rs, keep=True, slots41_all=np.tile(slot_of, (T, 1)))
        bpos = {int(t): i for i, t in enumerate(b["b_idx"])}
        oc_counts, oc4_counts = {}, {}
        for t in range(T):
            n_trials += 1
            spA, exA, _ = export("A", b["cellsA"], regA, t)
            decA, kfgA = analyse(spA)
            leA = list(kfgA["kf"].values())[0]["log_E"]
            dle = abs(leA - float(b["kfgA_logE"][t]))
            max_dle = max(max_dle, dle)
            mism["kfgA_logE"] += int(dle > 1e-9)
            g = RF41.gate_decision_v41(ctx, decA, SEALED_KEYS, spA, kfgA,
                                       dict(decode=decA["commitment_sha256"], kfg=kfgA["commitment_sha256"]))
            mism["gate_v4"] += int((g["frozen_action"] == "RUN_B") != bool(b["run_b_v4"][t]))
            mism["gate_v41"] += int((g["action"] == "RUN_B") != bool(b["run_b_v41"][t]))
            decodes, kfgs, shots = {"A": decA}, {"A": kfgA}, {"A": spA}
            recB = None
            if t in bpos:
                n_b += 1
                try:
                    spB, exB, recB = export("B", b["cellsB"], regB, bpos[t], order=orderB)
                except ValueError:
                    mism["export_refused"] += 1
                    continue
                decB, kfgB = analyse(spB)
                leB = list(kfgB["kf"].values())[0]["log_E"]
                dB = abs(leB - float(b["per"]["v41"]["kfgB_logE"][t]))
                max_dle = max(max_dle, dB)
                mism["kfgB_logE"] += int(dB > 1e-9)
                decodes["B"], kfgs["B"], shots["B"] = decB, kfgB, spB
                ocheck = RF41.order_check(ctx, recB, sealed_order)
                mism["order_verify_fail"] += int(not ocheck["ok"])
                if "example" not in keep_example and name.startswith("honest K-median"):
                    keep_example.update(example=dict(t=t, decA=decA, kfgA=kfgA, spA=spA, decB=decB, kfgB=kfgB,
                                                     spB=spB, recB=recB))
                    keep_example["dir"] = tempfile.mkdtemp(prefix="w13p_ex_", dir=TMP)
                    for k in ("spA", "spB"):
                        dst = os.path.join(keep_example["dir"], os.path.basename(keep_example["example"][k]))
                        shutil.copyfile(keep_example["example"][k], dst)
                        keep_example["example"][k] = dst
                if "kfonly" not in keep_example and name.startswith("KF-only"):
                    d = tempfile.mkdtemp(prefix="w13p_kf_", dir=TMP)
                    shutil.copyfile(spA, os.path.join(d, "shots_A.json"))
                    keep_example["kfonly"] = dict(decA=decA, kfgA=kfgA, spA=os.path.join(d, "shots_A.json"))
            pub = {j: dict(decode=decodes[j]["commitment_sha256"], kfg=kfgs[j]["commitment_sha256"]) for j in decodes}
            res41 = RF41.campaign_referee_v41(ctx, decodes, kfgs, SEALED_KEYS, shots, recB, sealed_order, pub)
            mism["outcome_v41"] += int(res41["outcome"] != b["per"]["v41"]["outcome"][t])
            if spec_ is None or spec_.get("b_slots") is None:
                sf = {k: V.loadj(v) for k, v in shots.items()}
                res4 = ctx.RV4.campaign_referee({k: v for k, v in decodes.items()}, SEALED_KEYS, tc, shot_files=sf)
                mism["outcome_v4"] += int(res4["outcome"] != b["per"]["v4"]["outcome"][t])
                oc4_counts[res4["outcome"]] = oc4_counts.get(res4["outcome"], 0) + 1
            if t in bpos and b["run_b_v41"][t]:
                mism["n_ok"] += int(int(res41.get("n_certified_correct", 0)) != int(b["per"]["v41"]["n_ok"][t]))
                mism["n_false"] += int(int(res41.get("n_false_raw", 0)) != int(b["per"]["v41"]["n_false"][t]))
                inv = res41["trail"][-1].get("validity") == "INVALID"
                mism["validity_v41"] += int(inv != (not bool(b["per"]["v41"]["valid"][t])))
            oc_counts[res41["outcome"]] = oc_counts.get(res41["outcome"], 0) + 1
        counts[name] = dict(v41=oc_counts, rev1_frozen_referee=oc4_counts or "not compared (slot-dependent: rev 1 "
                                                                            "uses another Job B draw)")
        print(name, oc_counts, oc4_counts, {k: v for k, v in mism.items() if v}, round(time.time() - t0, 1), flush=True)
    # ------------------------------------------------------------------ tamper tests (v4.1 rules)
    tam = {}
    ex = keep_example["example"]

    def walk(decB=None, kfgB=None, recB=None, so=sealed_order, kfgA=None, decA=None, spA=None, honest_kfgA=None,
             published="honest"):
        decodes = {"A": decA or ex["decA"], "B": decB or ex["decB"]}
        if published == "honest":           # the PUBLIC record holds the honest analyst commitments
            published = {"A": dict(decode=decodes["A"]["commitment_sha256"],
                                   kfg=(honest_kfgA or ex["kfgA"])["commitment_sha256"]),
                         "B": dict(decode=decodes["B"]["commitment_sha256"], kfg=ex["kfgB"]["commitment_sha256"])}
        kf = {"A": ex["kfgA"] if kfgA is None else kfgA, "B": ex["kfgB"] if kfgB is None else kfgB}
        if kfgA == "MISSING":
            kf.pop("A")
        if kfgB == "MISSING":
            kf.pop("B")
        shots = {"A": spA or ex["spA"], "B": ex["spB"]}
        return RF41.campaign_referee_v41(ctx, decodes, kf, SEALED_KEYS, shots, recB if recB != "MISSING" else None,
                                         so, published)
    tam["honest"] = walk(recB=ex["recB"])
    tam["published_record_missing"] = walk(recB=ex["recB"], published={})
    r = copy.deepcopy(ex["recB"])
    r["submitted_ids"] = list(regB)
    r["returned_metadata_ids"] = list(regB)
    tam["registered_order_submitted"] = walk(recB=r)
    r = copy.deepcopy(ex["recB"])
    r["submitted_ids"][0], r["submitted_ids"][1] = r["submitted_ids"][1], r["submitted_ids"][0]
    r["returned_metadata_ids"] = list(r["submitted_ids"])
    tam["two_pubs_swapped"] = walk(recB=r)
    tam["submission_record_missing"] = walk(recB="MISSING")
    tam["wrong_seed_in_seal"] = walk(recB=ex["recB"], so=dict(seed=PO.new_seed()))
    tam["seal_missing"] = walk(recB=ex["recB"], so={})
    tam["kfg_A_missing"] = walk(recB=ex["recB"], kfgA="MISSING")
    tam["kfg_B_missing"] = walk(recB=ex["recB"], kfgB="MISSING")
    tam["kfg_A_file_given_for_B"] = walk(recB=ex["recB"], kfgB=ex["kfgA"])
    k2 = copy.deepcopy(ex["kfgA"])
    cid = list(k2["kf"])[0]
    k2["kf"][cid]["log_E"] += 1.0
    core = {kk: vv for kk, vv in k2.items() if kk != "commitment_sha256"}
    k2["commitment_sha256"] = AN.kfg_commitment(core)
    tam["kfg_A_logE_altered_recommitted"] = walk(recB=ex["recB"], kfgA=k2)
    k3 = copy.deepcopy(ex["kfgA"])
    k3["alarm"] = False
    tam["kfg_A_field_altered_not_recommitted"] = walk(recB=ex["recB"], kfgA=dict(k3, reasons=["x"]))
    ko = keep_example.get("kfonly")
    if ko:
        k4 = copy.deepcopy(ko["kfgA"])
        cid = list(k4["kf"])[0]
        k4["kf"][cid]["alarm"] = False
        k4["alarm"], k4["reasons"] = False, []
        core = {kk: vv for kk, vv in k4.items() if kk != "commitment_sha256"}
        k4["commitment_sha256"] = AN.kfg_commitment(core)
        tam["kf_only_noise_alarm_suppressed_in_file"] = walk(recB=ex["recB"], kfgA=k4, decA=ko["decA"], spA=ko["spA"],
                                                             honest_kfgA=ko["kfgA"])
        tam["kf_only_noise_alarm_suppressed_and_published"] = walk(recB=ex["recB"], kfgA=k4, decA=ko["decA"],
                                                                   spA=ko["spA"], honest_kfgA=k4)
        tam["kf_only_noise_honest_file"] = walk(recB=ex["recB"], kfgA=ko["kfgA"], decA=ko["decA"], spA=ko["spA"],
                                                honest_kfgA=ko["kfgA"])
    expect_stop_or_invalid = {k: k != "honest" for k in tam}
    tam_res = {}
    for k, v in tam.items():
        last = v["trail"][-1] if v.get("trail") else {}
        tam_res[k] = dict(outcome=v["outcome"], reasons=(last.get("reasons", []) if last else []),
                          blocked=v["outcome"] != "success")
    tam_ok = all(tam_res[k]["blocked"] == expect_stop_or_invalid[k] for k in tam_res)
    # operator-side refusals
    op_ref = {}
    rows = {i: np.asarray(V.WS.draw_cells(np.full(256, 1 / 256), 64, 1, np.random.default_rng(1))[0], np.int64)
            for i in regB}
    prs = [W10L.pub_result(rows[i] >> 4, rows[i] & 15, i) for i in orderB]
    try:
        OP.reorder_to_registered(prs[::-1], orderB, regB)
        op_ref["returned_order_differs"] = "accepted"
    except ValueError:
        op_ref["returned_order_differs"] = "refused"
    prs_nomd = [W10L.pub_result(rows[i] >> 4, rows[i] & 15, i, with_metadata=False) for i in orderB]
    try:
        OP.reorder_to_registered(prs_nomd, orderB, regB)
        op_ref["no_metadata"] = "accepted"
    except ValueError:
        op_ref["no_metadata"] = "refused"
    try:
        OP.reorder_to_registered(prs[:-1], orderB[:-1], regB)
        op_ref["missing_pub"] = "accepted"
    except ValueError:
        op_ref["missing_pub"] = "refused"
    op_ok = all(v == "refused" for v in op_ref.values())
    # ------------------------------------------------------------------ pre-job evaluator
    pre = pre_job_tests(W10L, EX, tc, work)
    # ------------------------------------------------------------------ closure audit of analyst_v41
    closure = closure_audit(iso, ex, tsha)
    shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(iso, ignore_errors=True)
    for k in ("dir",):
        if k in keep_example:
            shutil.rmtree(keep_example[k], ignore_errors=True)
    if ko:
        shutil.rmtree(os.path.dirname(ko["spA"]), ignore_errors=True)
    out = dict(test_campaign_sha256=tsha, scenarios=[s[0] for s in SCEN], n_trials=n_trials, n_trials_with_B=n_b,
               mismatches=mism, max_abs_delta_kfg_logE_A_and_B=max_dle,
               identical=bool(all(v == 0 for v in mism.values()) and max_dle <= 1e-9),
               referee_v41_outcomes=counts, tamper=tam_res, tamper_all_blocked_as_expected=tam_ok,
               operator_refusals=op_ref, operator_refusals_ok=op_ok, prejob=pre, closure_audit=closure,
               sec=round(time.time() - t0, 1),
               note="the Job B submission order of every chain trial is the draft-seed order (single registered "
                    "commitment); per-campaign random orders are exercised in p3/p4 (order-invariant analyst path)")
    V.dumpj(out, os.path.join(V.OUT, "p5_chain.json"))
    print(json.dumps({k: out[k] for k in ("identical", "mismatches", "max_abs_delta_kfg_logE_A_and_B",
                                          "tamper_all_blocked_as_expected", "operator_refusals_ok", "sec")},
                     default=V._jd), flush=True)
    print(json.dumps(tam_res, indent=0, default=V._jd))
    print(json.dumps(pre["summary"], default=V._jd), json.dumps(closure, default=V._jd))


def pre_job_tests(W10L, EX, tc, work):
    sp = importlib.util.spec_from_file_location("physlib_p5", os.path.join(V.VENDOR, "physics_physlib.py"))
    P = importlib.util.module_from_spec(sp)
    sys.modules["physlib_p5"] = P
    sp.loader.exec_module(P)
    import p1_prejob as P1
    E = P.PhysExtra
    ops = P1.circuit_ops()
    blk = tc["calibration_prejob"]
    ids = [p["id"] for p in blk["pubs"]]
    rng = np.random.default_rng(V.seed_of("p5|prejob"))
    # definition identity: prejob_v41 per-shot functions == p1_prejob per-shot functions
    ident = all(int(PJ.h_leak_vec()[x]) == P1.h_leak(x) for x in range(256)) and \
        all(int(PJ.h_iso_vec("00000000", range(1, 7))[x]) == P1.H["S_q0"][1](x) for x in range(256)) and \
        all(int(PJ.h_iso_vec("10101010", (1, 3, 5))[x]) == P1.H["S_q1"][1](x) for x in range(256))

    def laws_for(setting, kw):
        return {cid: V.norm(P.law(o, setting, E(**kw)).ravel()) for cid, o in ops.items()}

    def run(laws, n, mutate=None, usage=12.0, remaining=500.0, drop=None, reorder=False):
        verdicts = {}
        for _ in range(n):
            cells = {cid: V.WS.draw_cells(laws[cid], 2048, 1, rng)[0].astype(np.int64) for cid in ids}
            if mutate:
                cells = {k: mutate(v) for k, v in cells.items()}
            use = [i for i in ids if i != drop]
            if reorder:
                use = use[::-1]
            prs = [W10L.pub_result(cells[i] >> 4, cells[i] & 15, i) for i in use]
            p = os.path.join(work, "shots_PRE.json")
            if os.path.exists(p):
                os.remove(p)
            ex = EX.export_shots(prs, use, p, "PRE", campaign_path=None, require_metadata_id=True)
            v = PJ.evaluate(ex, tc, usage_s=usage, remaining_after_s=remaining)
            key = v["verdict"] + ":" + ",".join(v["reasons"])
            verdicts[key] = verdicts.get(key, 0) + 1
        return verdicts
    rev8 = np.array([V.WL.bits_cell(V.WL.cell_bits(np.array([x]))[0][::-1]) for x in range(256)])
    L_nom = laws_for("K-median", {})
    cases = {
        "nominal K-median": (L_nom, 40, {}),
        "nominal K-mcm5": (laws_for("K-mcm5", {}), 20, {}),
        "corner C* K-median": (laws_for("K-median", dict(pL_cz=1e-3, q0=0.01, q1=0.02)), 40, {}),
        "leak_cz 1e-2": (laws_for("K-median", dict(pL_cz=1e-2)), 20, {}),
        "leak_cz 3e-3": (laws_for("K-median", dict(pL_cz=3e-3)), 20, {}),
        "nonQND 3.3%/6.3%": (laws_for("K-median", dict(q0=0.033, q1=0.063)), 20, {}),
        "record bits reversed (export / bit-order error)": (L_nom, 5, dict(mutate=lambda x: rev8[x])),
        "one PUB missing": (L_nom, 3, dict(drop="CALT")),
        "PUB order reversed": (L_nom, 3, dict(reorder=True)),
        "usage 40 s > cap 30 + 5": (L_nom, 3, dict(usage=40.0)),
        "usage not reported": (L_nom, 3, dict(usage=None)),
        "remaining after pre-job 470 s < 479": (L_nom, 3, dict(remaining=470.0)),
    }
    res = {}
    for k, (L, n, kw) in cases.items():
        res[k] = run(L, n, **kw)
    expect_start = {"nominal K-median", "nominal K-mcm5", "corner C* K-median"}
    summ = {}
    for k, v in res.items():
        n_start = sum(c for kk, c in v.items() if kk.startswith("START"))
        summ[k] = dict(n=sum(v.values()), start=n_start, expected="START" if k in expect_start else "DO_NOT_START")
    ok = all((s["start"] == s["n"]) if s["expected"] == "START" else (s["start"] == 0) for s in summ.values())
    return dict(per_shot_definitions_identical_to_p1=ident, cases=res, summary=summ, all_as_expected=ok)


def closure_audit(iso, ex, tsha):
    shutil.copyfile(ex["spA"], os.path.join(iso, "shots_A.json"))
    runner = (
        "import sys, os, json\n"
        "log = []\n"
        "def hook(ev, args):\n"
        "    if ev == 'open': log.append(('open', str(args[0])))\n"
        "    elif ev == 'import': log.append(('import', str(args[0])))\n"
        "sys.addaudithook(hook)\n"
        "import importlib.util\n"
        "spec = importlib.util.spec_from_file_location('analyst_v41', 'analyst_v41.py')\n"
        "A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)\n"
        f"A.analyze_v41(['shots_A.json'], 'analyst_view.json', 'campaign_v4_1.json', 'prereg_rule_s_v3.json', 'dec', '{tsha}')\n"
        "json.dump(log, open('audit_log.json', 'w'))\n")
    with open(os.path.join(iso, "run_audit.py"), "w") as fh:
        fh.write(runner)
    pr = subprocess.run([V.PY, "-I", "-B", "run_audit.py"], cwd=iso, capture_output=True, text=True)
    log = json.load(open(os.path.join(iso, "audit_log.json"))) if pr.returncode == 0 else []
    stdlib = os.path.realpath(os.path.dirname(os.__file__))
    npdir = os.path.realpath(os.path.dirname(np.__file__))
    isor = os.path.realpath(iso)
    bad = sorted({p for ev, p in log if ev == "open" and os.path.isabs(p) and not (
        os.path.realpath(p).startswith(isor) or os.path.realpath(p).startswith(stdlib)
        or os.path.realpath(p).startswith(npdir))})
    rel = sorted({os.path.basename(p) for ev, p in log if ev == "open" and (not os.path.isabs(p) or
                                                                             os.path.realpath(p).startswith(isor))})
    imports = sorted({p.split(".")[0] for ev, p in log if ev == "import"})
    forbidden = [m for m in imports if m in ("qiskit", "qiskit_aer", "scipy", "dmsim", "w8lib", "w10lib", "w11lib",
                                             "v41lib", "v41sim", "referee", "referee_v41", "physlib")]
    return dict(returncode=pr.returncode, files_opened_in_isolated_dir=rel, opened_outside_dir_not_stdlib_numpy=bad,
                top_level_imports=imports, forbidden_imports=forbidden, stderr_tail=pr.stderr[-300:],
                ok=pr.returncode == 0 and not bad and not forbidden)


if __name__ == "__main__":
    main()
