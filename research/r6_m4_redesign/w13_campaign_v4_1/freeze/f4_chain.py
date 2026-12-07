"""f4_chain.py -- end-to-end simulation through the FROZEN campaign v4.1 registration (w13 PART freeze).

Simulation only (dmsim exact laws, per-shot draws); nothing is submitted to IBM.  For sample campaigns the per-shot
records drawn by the protocol part's vector simulator (protocol/v41sim.py, read-only import) are pushed through the
decision path pinned by campaign_v4_1.json:
  pinned export_shots -> analyst_v41.analyze_v41 in an ISOLATED directory holding only the v4.1 allow-list members ->
  referee_v41 (pinned; it loads the pinned referee_v4 / referee.py / kfg_v41 / pub_order_v41 itself).
Two registrations are exercised on the SAME draws:
  FROZEN    campaign_v4_1.json itself.  The real Job B order cannot be used here (it must stay unknown until RUN_B), so
            Job B is submitted in a throwaway test order: every Job B must come out INVALID with
            PUB_ORDER_COMMITMENT_MISMATCH (negative control: the registered commitment is enforced), while the
            rev-1 rules (frozen_validity) and KF-G must agree with the simulator.
  TESTCOPY  a byte copy of the frozen file with ONLY job_b_pub_order.commitment_sha256 replaced by the throwaway
            seed's commitment (kept in a temporary directory outside the repository, deleted at the end): every
            decision must equal the simulator's v4.1 decision (gate, KF-G log E A/B, validity, outcome, counts).
Also: tamper cases on TESTCOPY, the pre-job evaluator (prejob_v41, pinned) on the FROZEN calibration_prejob block,
and the sealed seed opens the frozen commitment (boolean only; the real order is never derived or written).
Output: freeze/out/f4_chain.json (counts only, no IDs, no keys).
Run: OMP_NUM_THREADS=2 /Users/topamini/code/양자연구/.venv/bin/python -I -B f4_chain.py
"""
import copy
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flib as F  # noqa: E402

PROT = os.path.join(F.W13, "protocol")
sys.path.insert(0, PROT)
import numpy as np  # noqa: E402

import v41lib as V  # noqa: E402  (simulation library of PART protocol; upstream pins checked at import)
import v41sim as S  # noqa: E402

SCEN = [
    ("honest K-median", "K-median", None, 24),
    ("honest K-layered", "K-layered", None, 12),
    ("honest K-median-x1.5", "K-median-x1.5", None, 12),
    ("honest K-median-x2", "K-median-x2", None, 8),
    ("KF-only copy eps=0.30 (KF-G is the only blocker)", "K-median",
     dict(family="map", name="copy_id", eps=0.30, roles=["kf"]), 10),
    ("map:2,8 eps=0.45", "K-median", dict(family="map", name="map:2,8", eps=0.45), 10),
    ("slot copy eps=0.20 on Job B slots 0-9", "K-median",
     dict(family="map", name="copy_id", eps=0.20, roles=["target", "kat", "kf", "cal"], jobs=["B"],
          b_slots=list(range(10))), 10),
]


def load_pinned(reg, rel_path, name):
    sha = reg["pins"][rel_path]
    path = F.ab(rel_path)
    with open(path, "rb") as fh:
        raw = fh.read()
    if F.sha256_bytes(raw) != sha:
        raise SystemExit(f"{rel_path} differs from the frozen pin")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def isolated_dir(reg_path, allow, tag):
    d = tempfile.mkdtemp(prefix=f"w13f_{tag}_")
    src = {"analyst.py": "w10_tools/analyst/analyst.py", "rule_s_v3.py": "w10_tools/analyst/rule_s_v3.py",
           "prereg_rule_s_v3.json": "w10_tools/analyst/prereg_rule_s_v3.json",
           "analyst_view.json": "w11_campaign_v4/analyst_view.json",
           "kfg_v41.py": "w13_campaign_v4_1/protocol/kfg_v41.py",
           "analyst_v41.py": "w13_campaign_v4_1/protocol/analyst_v41.py"}
    for m in allow["fixed_members"]:
        shutil.copyfile(F.ab(src[m["file"]]), os.path.join(d, m["file"]))
        assert F.sha256_file(os.path.join(d, m["file"])) == m["sha256"], m["file"]
    shutil.copyfile(reg_path, os.path.join(d, "campaign_v4_1.json"))
    spec = importlib.util.spec_from_file_location(f"analyst_v41_{tag}", os.path.join(d, "analyst_v41.py"))
    AN = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(AN)
    return d, AN


def main():
    t0 = time.time()
    reg_raw = open(F.REG_PATH, "rb").read()
    fsha = F.sha256_bytes(reg_raw)
    assert fsha == open(F.SHA_PATH).read().split()[0], "campaign_v4_1.sha256 does not match the file"
    reg = json.loads(reg_raw)
    allow = F.loadj(F.ALLOW_PATH)
    assert F.sha256_file(F.ALLOW_PATH) == reg["analyst"]["allowlist_sha256"] == reg["pins"][F.ALLOW_REL]
    pins_bad = sorted(p for p, s in reg["pins"].items() if F.sha256_file(F.ab(p)) != s)
    assert not pins_bad, pins_bad
    RF41 = load_pinned(reg, "w13_campaign_v4_1/protocol/referee_v41.py", "referee_v41_f4")
    OP = load_pinned(reg, reg["job_b_pub_order"]["operator_module_file"], "operator_v41_f4")
    PO = load_pinned(reg, reg["job_b_pub_order"]["module_file"], "pub_order_v41_f4")
    PJ = load_pinned(reg, reg["calibration_prejob"]["module_file"], "prejob_v41_f4")
    EX = load_pinned(reg, "w10_tools/operator/export_shots.py", "export_shots_f4")
    W10L = V.WL.load_mod(os.path.join(V.W10, "w10lib.py"), "w10lib_f4", V.UPSTREAM_PINS["w10_tools/w10lib.py"])
    sealed_keys = F.ab(F.SEALED_KEYS_REL)
    J = {j["name"]: j for j in reg["jobs"]}
    regA = [p["id"] for p in J["A"]["pubs"]]
    regB = [p["id"] for p in J["B"]["pubs"]]
    # sealed seed opens the frozen commitment (boolean only)
    seal = F.loadj(F.SEED_FILE)["pub_order"]
    seed_opens = bool(PO.commitment(seal["seed"], regB) == reg["job_b_pub_order"]["commitment_sha256"])
    del seal
    # throwaway TEST seed (public, deterministic) and its order; TESTCOPY registration in a temp dir
    tseed = hashlib.sha256(b"w13 freeze f4 throwaway test seed (simulation only)").hexdigest()
    torder = PO.derive_order(tseed, regB)
    tcom = PO.commitment(tseed, regB)
    assert tcom != reg["job_b_pub_order"]["commitment_sha256"]
    tmp = tempfile.mkdtemp(prefix="w13f_chain_")
    treg = copy.deepcopy(reg)
    treg["job_b_pub_order"]["commitment_sha256"] = tcom
    treg["status"] = "TESTCOPY (simulation only, f4_chain.py): frozen v4.1 with a throwaway Job B order commitment"
    tpath = os.path.join(tmp, "campaign_v4_1_TESTCOPY_SIMULATION_ONLY.json")
    with open(tpath, "w") as fh:
        fh.write(json.dumps(treg, indent=1) + "\n")
    tsha = F.sha256_file(tpath)
    diff_keys = sorted(k for k in reg if reg[k] != treg[k])
    assert diff_keys == ["job_b_pub_order", "status"], diff_keys
    variants = {}
    for tag, path, sha in (("FROZEN", F.REG_PATH, fsha), ("TESTCOPY", tpath, tsha)):
        iso, AN = isolated_dir(path, allow, tag.lower())
        variants[tag] = dict(path=os.path.join(iso, "campaign_v4_1.json"), sha=sha, iso=iso, AN=AN,
                             ctx=RF41.Ctx(path, sha, F.R6))
    so_test = dict(seed=tseed, commitment_sha256=tcom)
    c, _ = V.WS.load_campaign()                     # rev 1 (same jobs / PUBs) for the per-shot draws
    rs = V.WL.rule()[1]
    truth = V.Truth()
    slot_of = np.array([torder.index(i) for i in regB])
    work = os.path.join(tmp, "work")
    os.makedirs(work)

    def export(var, jn, cells_by_id, ids_reg, row, order=None):
        v = variants[var]
        if order is None:
            prs = [W10L.pub_result(np.asarray(cells_by_id[i][row], np.int64) >> 4,
                                   np.asarray(cells_by_id[i][row], np.int64) & 15, i) for i in ids_reg]
            sub, ret = ids_reg, ids_reg
        else:
            prs_sub = [W10L.pub_result(np.asarray(cells_by_id[i][row], np.int64) >> 4,
                                       np.asarray(cells_by_id[i][row], np.int64) & 15, i) for i in order]
            prs, ret = OP.reorder_to_registered(prs_sub, order, ids_reg)
            sub = order
        sp = os.path.join(work, f"shots_{var}_{jn}.json")
        if os.path.exists(sp):
            os.remove(sp)
        EX.export_shots(prs, ids_reg, sp, jn, campaign_path=v["path"], require_metadata_id=True)
        rec = OP.submission_record(jn, v["sha"], ids_reg, sub, ret)
        return sp, rec

    def analyse(var, sp):
        v = variants[var]
        od = os.path.join(work, f"dec_{var}")
        shutil.rmtree(od, ignore_errors=True)
        os.makedirs(od)
        r = v["AN"].analyze_v41([sp], os.path.join(v["iso"], "analyst_view.json"), v["path"],
                                os.path.join(v["iso"], "prereg_rule_s_v3.json"), od, v["sha"])
        (jn, d), = r.items()
        return d["decode"], d["kfg"]

    mism = {var: dict(kfgA_logE=0, kfgB_logE=0, gate_v41=0, gate_frozen_rules=0, outcome=0, n_ok=0, n_false=0,
                      validity=0, frozen_rules_validity=0, order_check=0) for var in variants}
    counts = {var: {} for var in variants}
    frozen_reasons = {}
    n_trials = n_b = 0
    max_dle = 0.0
    example = {}
    for name, setting, spec_, T in SCEN:
        src = V.LawSource(setting, spec_, truth)
        b = S.run_batch(c, src, T, f"f4|{name}", rs, keep=True, slots41_all=np.tile(slot_of, (T, 1)))
        bpos = {int(t): i for i, t in enumerate(b["b_idx"])}
        slot_dep = spec_ is not None and spec_.get("b_slots") is not None
        for t in range(T):
            n_trials += 1
            n_b += int(t in bpos)
            for var in variants:
                ctx = variants[var]["ctx"]
                spA, _ = export(var, "A", b["cellsA"], regA, t)
                decA, kfgA = analyse(var, spA)
                leA = list(kfgA["kf"].values())[0]["log_E"]
                dle = abs(leA - float(b["kfgA_logE"][t]))
                max_dle = max(max_dle, dle)
                mism[var]["kfgA_logE"] += int(dle > 1e-9)
                pubA = dict(decode=decA["commitment_sha256"], kfg=kfgA["commitment_sha256"])
                g = RF41.gate_decision_v41(ctx, decA, sealed_keys, spA, kfgA, pubA)
                mism[var]["gate_frozen_rules"] += int((g["frozen_action"] == "RUN_B") != bool(b["run_b_v4"][t]))
                mism[var]["gate_v41"] += int((g["action"] == "RUN_B") != bool(b["run_b_v41"][t]))
                decodes, kfgs, shots, pub = {"A": decA}, {"A": kfgA}, {"A": spA}, {"A": pubA}
                recB = None
                if t in bpos:
                    spB, recB = export(var, "B", b["cellsB"], regB, bpos[t], order=torder)
                    decB, kfgB = analyse(var, spB)
                    leB = list(kfgB["kf"].values())[0]["log_E"]
                    dB = abs(leB - float(b["per"]["v41"]["kfgB_logE"][t]))
                    max_dle = max(max_dle, dB)
                    mism[var]["kfgB_logE"] += int(dB > 1e-9)
                    decodes["B"], kfgs["B"], shots["B"] = decB, kfgB, spB
                    pub["B"] = dict(decode=decB["commitment_sha256"], kfg=kfgB["commitment_sha256"])
                    oc = RF41.order_check(ctx, recB, so_test)
                    if var == "TESTCOPY":
                        mism[var]["order_check"] += int(not oc["ok"])
                    else:
                        mism[var]["order_check"] += int(oc["ok"] or "PUB_ORDER_COMMITMENT_MISMATCH" not in oc["reasons"])
                    if var == "TESTCOPY" and "ex" not in example and name == "honest K-median":
                        d = tempfile.mkdtemp(prefix="w13f_ex_", dir=tmp)
                        e = {}
                        for k, p in (("spA", spA), ("spB", spB)):
                            e[k] = os.path.join(d, os.path.basename(p))
                            shutil.copyfile(p, e[k])
                        example["ex"] = dict(e, decA=decA, kfgA=kfgA, decB=decB, kfgB=kfgB, recB=recB)
                res = RF41.campaign_referee_v41(ctx, decodes, kfgs, sealed_keys, shots, recB, so_test, pub)
                key = res["outcome"]
                counts[var].setdefault(name, {})
                counts[var][name][key] = counts[var][name].get(key, 0) + 1
                if t in bpos and b["run_b_v41"][t]:
                    last = res["trail"][-1]
                    inv = last.get("validity") == "INVALID"
                    if var == "TESTCOPY":
                        mism[var]["outcome"] += int(res["outcome"] != b["per"]["v41"]["outcome"][t])
                        mism[var]["n_ok"] += int(int(res.get("n_certified_correct", 0)) != int(b["per"]["v41"]["n_ok"][t]))
                        mism[var]["n_false"] += int(int(res.get("n_false_raw", 0)) != int(b["per"]["v41"]["n_false"][t]))
                        mism[var]["validity"] += int(inv != (not bool(b["per"]["v41"]["valid"][t])))
                    else:
                        mism[var]["validity"] += int(not inv or res["outcome"] != "no-conclusion")
                        for r in last.get("reasons", []):
                            frozen_reasons[r] = frozen_reasons.get(r, 0) + 1
                        if not slot_dep:
                            fr_valid = last.get("frozen_validity") == "VALID"
                            kfg_inv = bool(b["per"]["v41"]["kfgB"][t])
                            want = bool(b["per"]["v41"]["valid"][t]) or kfg_inv
                            mism[var]["frozen_rules_validity"] += int(fr_valid != want)
                elif var == "TESTCOPY":
                    mism[var]["outcome"] += int(res["outcome"] != b["per"]["v41"]["outcome"][t])
        print(name, {v: counts[v][name] for v in variants}, {v: {k: x for k, x in m.items() if x} for v, m in mism.items()},
              round(time.time() - t0, 1), "s", flush=True)
    # ------------------------------------------------------------------ tamper cases on TESTCOPY
    ex = example["ex"]
    ctx = variants["TESTCOPY"]["ctx"]

    def walk(recB=None, so=so_test, kfgA=None, kfgB=None, published="honest"):
        decodes = {"A": ex["decA"], "B": ex["decB"]}
        kf = {"A": ex["kfgA"] if kfgA is None else kfgA, "B": ex["kfgB"] if kfgB is None else kfgB}
        for j in ("A", "B"):
            if kf[j] == "MISSING":
                kf.pop(j)
        if published == "honest":
            published = {j: dict(decode=decodes[j]["commitment_sha256"], kfg=ex[f"kfg{j}"]["commitment_sha256"])
                         for j in ("A", "B")}
        return RF41.campaign_referee_v41(ctx, decodes, kf, sealed_keys, {"A": ex["spA"], "B": ex["spB"]},
                                         None if recB == "MISSING" else recB, so, published)
    tam = {"honest": walk(recB=ex["recB"])}
    r = copy.deepcopy(ex["recB"])
    r["submitted_ids"] = list(regB)
    r["returned_metadata_ids"] = list(regB)
    tam["registered_order_submitted"] = walk(recB=r)
    tam["submission_record_missing"] = walk(recB="MISSING")
    tam["real_frozen_commitment_with_test_seed"] = RF41.campaign_referee_v41(
        variants["FROZEN"]["ctx"], {"A": ex["decA"], "B": ex["decB"]}, {"A": ex["kfgA"], "B": ex["kfgB"]},
        sealed_keys, {"A": ex["spA"], "B": ex["spB"]}, ex["recB"], so_test,
        {j: dict(decode=ex[f"dec{j}"]["commitment_sha256"], kfg=ex[f"kfg{j}"]["commitment_sha256"]) for j in "AB"})
    tam["seal_missing"] = walk(recB=ex["recB"], so={})
    tam["kfg_A_missing"] = walk(recB=ex["recB"], kfgA="MISSING")
    tam["kfg_B_missing"] = walk(recB=ex["recB"], kfgB="MISSING")
    tam["published_record_missing"] = walk(recB=ex["recB"], published={})
    tam_res = {k: dict(outcome=v["outcome"], blocked=v["outcome"] != "success",
                       reasons=(v["trail"][-1].get("reasons", []) if v.get("trail") else [])) for k, v in tam.items()}
    tam_ok = all(tam_res[k]["blocked"] == (k != "honest") for k in tam_res)
    # ------------------------------------------------------------------ pre-job evaluator on the FROZEN block
    pre = prejob_tests(reg, PJ, EX, W10L, work)
    shutil.rmtree(tmp, ignore_errors=True)
    for v in variants.values():
        shutil.rmtree(v["iso"], ignore_errors=True)
    ident = all(m["kfgA_logE"] == m["kfgB_logE"] == m["gate_v41"] == m["gate_frozen_rules"] == 0
                for m in mism.values()) and all(v == 0 for v in mism["TESTCOPY"].values()) and max_dle <= 1e-9
    frozen_ok = mism["FROZEN"]["validity"] == 0 and mism["FROZEN"]["order_check"] == 0 and \
        mism["FROZEN"]["frozen_rules_validity"] == 0
    out = dict(registration_sha256=fsha, testcopy_differs_only_in=diff_keys, sealed_seed_opens_frozen_commitment=seed_opens,
               scenarios=[s[0] for s in SCEN], n_trials=n_trials, n_trials_with_B=n_b, mismatches=mism,
               max_abs_delta_kfg_logE=max_dle, testcopy_identical_to_simulator=ident,
               frozen_job_b_always_invalid_by_commitment=frozen_ok, frozen_invalid_reasons=frozen_reasons,
               outcomes=counts, tamper=tam_res, tamper_all_as_expected=tam_ok, prejob=pre,
               pins_rehashed=len(reg["pins"]), pins_bad=pins_bad, sec=round(time.time() - t0, 1),
               note=("FROZEN: Job B is submitted in a throwaway test order (the real order stays sealed), so every Job B "
                     "is INVALID by design (negative control); TESTCOPY differs from the frozen file only in the order "
                     "commitment and the status text"))
    F.dumpj(out, os.path.join(F.OUT, "f4_chain.json"))
    print(json.dumps({k: out[k] for k in ("sealed_seed_opens_frozen_commitment", "n_trials", "n_trials_with_B",
                                          "testcopy_identical_to_simulator", "frozen_job_b_always_invalid_by_commitment",
                                          "tamper_all_as_expected", "max_abs_delta_kfg_logE", "sec")}, default=F._jd))
    print(json.dumps(pre["summary"], default=F._jd), pre["all_as_expected"])


def prejob_tests(reg, PJ, EX, W10L, work):
    sp = importlib.util.spec_from_file_location("physlib_f4", os.path.join(V.VENDOR, "physics_physlib.py"))
    P = importlib.util.module_from_spec(sp)
    sys.modules["physlib_f4"] = P
    sp.loader.exec_module(P)
    import p1_prejob as P1
    ops = P1.circuit_ops()
    blk = reg["calibration_prejob"]
    ids = [p["id"] for p in blk["pubs"]]
    assert sorted(ops) == sorted(ids)
    rng = np.random.default_rng(V.seed_of("f4|prejob"))

    def laws_for(setting, kw):
        return {cid: V.norm(P.law(o, setting, P.PhysExtra(**kw)).ravel()) for cid, o in ops.items()}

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
            v = PJ.evaluate(ex, reg, usage_s=usage, remaining_after_s=remaining)
            key = v["verdict"] + ":" + ",".join(v["reasons"])
            verdicts[key] = verdicts.get(key, 0) + 1
        return verdicts
    rev8 = np.array([V.WL.bits_cell(V.WL.cell_bits(np.array([x]))[0][::-1]) for x in range(256)])
    L_nom = laws_for("K-median", {})
    cases = {
        "nominal K-median": (L_nom, 20, {}),
        "corner C* K-median": (laws_for("K-median", dict(pL_cz=1e-3, q0=0.01, q1=0.02)), 20, {}),
        "leak_cz 1e-2": (laws_for("K-median", dict(pL_cz=1e-2)), 10, {}),
        "nonQND 3.3%/6.3%": (laws_for("K-median", dict(q0=0.033, q1=0.063)), 10, {}),
        "record bits reversed": (L_nom, 3, dict(mutate=lambda x: rev8[x])),
        "one PUB missing": (L_nom, 3, dict(drop="CALT")),
        "usage 40 s > cap 30 + 5": (L_nom, 3, dict(usage=40.0)),
        "remaining after pre-job 470 s < 479": (L_nom, 3, dict(remaining=470.0)),
    }
    res = {k: run(L, n, **kw) for k, (L, n, kw) in cases.items()}
    expect_start = {"nominal K-median", "corner C* K-median"}
    summ = {}
    for k, v in res.items():
        n_start = sum(c for kk, c in v.items() if kk.startswith("START"))
        summ[k] = dict(n=sum(v.values()), start=n_start, expected="START" if k in expect_start else "DO_NOT_START")
    ok = all((s["start"] == s["n"]) if s["expected"] == "START" else (s["start"] == 0) for s in summ.values())
    return dict(cases=res, summary=summ, all_as_expected=ok, block="calibration_prejob of the FROZEN registration")


if __name__ == "__main__":
    main()
