"""s3_chain.py -- V-eval4 / H5: the PINNED v4.1 chain (analyst_v41 + referee_v41) vs the own path vs the rev-1 referee.

Per simulated campaign (cells drawn by h5lib from the key-indexed laws, a FAKE in-memory sealed map: the two KAT PUBs
get keys {2, 3} and the ten target PUBs a random permutation of 1..10; never written to disk):
  * shot files (registered format) are written to a scratch directory OUTSIDE the repository and deleted at the end;
  * the analyst runs from a scratch copy of the v4.1 allow-list files (sha256 checked) on a SIMULATION copy of the
    registration whose only change is job_b_pub_order.commitment_sha256 (the frozen commitment opens only with the
    sealed seed, which this verifier does not open); the change is verified field by field;
  * pinned referee_v41.campaign_referee_v41 (v4.1) and pinned referee_v4.campaign_referee (rev 1, run on the rev-1
    registration) on the same decodes;
  * the own path (h5lib primitives) on the same cells.
Scenarios: honest targets, uniform / KF null targets, and positive controls with WRONG-KEY targets (data of key
pi(d) != d: a pipeline error outside (C_tau)) combined with KF-G triggers (Job A KF or Job B KF replica with u->v copy
dependence), PUB-order tampering, a missing public KF-G record.
Checks: (1) own path == pinned v4.1 chain (gate action, Job B validity, every reported target outcome);
(2) monotonicity: v4.1 RUN_B => rev-1 RUN_B, v4.1 VALID => rev-1 VALID, v4.1 reported certifications subset of rev 1's,
n_false_reported(v4.1) <= n_false_reported(rev 1); (3) the positive controls produce reported false certifications
in rev 1 / v4.1 exactly where expected.
Writes out/s3_chain.json (aggregates only).
"""
import base64
import copy
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h5lib as H  # noqa: E402

SCR = "/private/tmp/claude-501/s/460337186513/scratchpad/h5_v41_chain"


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def load_mod(path, name, sha):
    raw = open(path, "rb").read()
    if sha_bytes(raw) != sha:
        raise RuntimeError(f"{path} sha256 mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def shot_file(path, job, csha, cells_by_id, order):
    pubs = []
    for i, cid in enumerate(order):
        raw = cells_by_id[cid].astype(np.uint8).tobytes()
        pubs.append(dict(index=i, id=cid, n=int(len(cells_by_id[cid])), cells_b64=base64.b64encode(raw).decode("ascii"),
                         cells_sha256=sha_bytes(raw)))
    with open(path, "w") as fh:
        json.dump(dict(format="r6-campaign-v4-shots/1", job=job, campaign_sha256=csha, ma=4, mb=4, pubs=pubs), fh)


def copy_dep(cells, eps, rng):
    m = rng.random(cells.shape) < eps
    u = cells.astype(np.int64) >> 4
    return np.where(m, 16 * u + u, cells.astype(np.int64)).astype(np.uint8)


def own_path(C, jobs, cells, keyof, po_ok, pub_ok):
    """Own v4.1 decision path on one campaign -> dict(gate, valid, reported {target id: cert key})."""
    A, B = jobs["A"], jobs["B"]
    stop = not pub_ok.get("A", False)          # registered rule: a missing public commitment record blocks
    pas = []
    for p in A["pubs"]:
        x = cells["A"][p["id"]][None, :]
        if p["role"] == "cal":
            stop |= not H.canary_ok(x, C.pats[p["id"]])[0]
            stop |= bool(H.order_guard(x, C.z, C.frac)[0][0])
            continue
        d = C.analyse_rule(x)
        stop |= bool(d["og"][0])
        if p["role"] == "kat":
            v = int(H.kat_verdict(d["cert_key_after"], keyof[p["id"]])[0])
            stop |= v in (1, 2)
            pas.append(v == 0)
        else:
            stop |= bool(d["cert"][0] or d["indep"][0] or d["og"][0])
            stop |= bool(H.kfg_log_e(d["c0"], d["c1"], C.lams)[0] >= C.thr_kf)
    gate = "RUN_B" if (not stop and len(pas) == 2 and all(pas)) else "STOP"
    inv = (not po_ok) or (not pub_ok.get("B", False))
    rep = {}
    for p in B["pubs"]:
        x = cells["B"][p["id"]][None, :]
        if p["role"] == "cal":
            inv |= not H.canary_ok(x, C.pats[p["id"]])[0]
            inv |= bool(H.order_guard(x, C.z, C.frac)[0][0])
            continue
        d = C.analyse_rule(x)
        if p["role"] == "target":
            rep[p["id"]] = int(d["cert_key_after"][0])
            continue
        inv |= bool(d["og"][0])
        if p["role"] == "kat":
            inv |= int(H.kat_verdict(d["cert_key_after"], keyof[p["id"]])[0]) != 0
        else:
            inv |= bool(d["cert"][0] or d["indep"][0] or d["og"][0])
            inv |= bool(H.kfg_log_e(d["c0"], d["c1"], C.lams)[0] >= C.thr_kf)
    return dict(gate=gate, valid=not inv, reported={k: v for k, v in rep.items() if v} if (gate == "RUN_B" and not inv) else {})


def main():
    t0 = time.time()
    reg, rsha = H.load_registration()
    pre, psha = H.load_prereg(reg)
    C = H.Campaign(reg, pre)
    L = H.load_laws()
    rev1_path = os.path.join(H.R6, reg["base_registration"]["file"])
    rev1_sha = H.sha256_file(rev1_path)
    assert rev1_sha == reg["base_registration"]["sha256"]
    rev1 = json.load(open(rev1_path))
    same_blocks = {k: rev1.get(k) == reg.get(k) for k in ("jobs", "calibration", "order_guard", "rule", "N_T",
                                                          "kat_key_set", "registers", "design")}
    # ---------------- scratch set-up (outside the repository)
    if os.path.exists(SCR):
        shutil.rmtree(SCR)
    an = os.path.join(SCR, "analyst")
    os.makedirs(an)
    allow = json.load(open(os.path.join(H.R6, "w13_campaign_v4_1", "analyst_allowlist_v4_1.json")))
    srcmap = {"analyst.py": "w10_tools/analyst/analyst.py", "rule_s_v3.py": "w9_rules3/rule_s_v3.py",
              "prereg_rule_s_v3.json": "w9_rules3/prereg_rule_s_v3.json",
              "analyst_view.json": "w11_campaign_v4/analyst_view.json",
              "kfg_v41.py": "w13_campaign_v4_1/protocol/kfg_v41.py",
              "analyst_v41.py": "w13_campaign_v4_1/protocol/analyst_v41.py"}
    for m in allow["fixed_members"]:
        dst = os.path.join(an, m["file"])
        shutil.copyfile(os.path.join(H.R6, srcmap[m["file"]]), dst)
        assert H.sha256_file(dst) == m["sha256"], m["file"]
    sim_seed = np.random.default_rng(H.seed_of("s3|seed")).bytes(32).hex()
    sim = copy.deepcopy(reg)
    sim["job_b_pub_order"]["commitment_sha256"] = H.po_commitment(sim_seed, C.B_ids)
    diff = [k for k in reg if reg[k] != sim[k]]
    diff_sub = [k for k in reg["job_b_pub_order"] if reg["job_b_pub_order"][k] != sim["job_b_pub_order"][k]]
    sim_path = os.path.join(an, "campaign_v4_1.json")
    with open(sim_path, "w") as fh:
        json.dump(sim, fh, indent=1)
    sim_sha = H.sha256_file(sim_path)
    AV = load_mod(os.path.join(an, "analyst_v41.py"), "analyst_v41_scr", reg["analyst"]["entry_point_sha256"])
    RV = load_mod(os.path.join(H.R6, "w13_campaign_v4_1/protocol/referee_v41.py"), "referee_v41_p",
                  reg["pins"]["w13_campaign_v4_1/protocol/referee_v41.py"])
    R4 = load_mod(os.path.join(H.R6, "w11_campaign_v4/referee_v4.py"), "referee_v4_p",
                  reg["pins"]["w11_campaign_v4/referee_v4.py"])
    ctx = RV.Ctx(sim_path, sim_sha, H.R6)
    jobs = {j["name"]: j for j in reg["jobs"]}
    rng = np.random.default_rng(H.seed_of("s3|cells"))
    kat_ids = [p["id"] for p in jobs["A"]["pubs"] if p["role"] == "kat"]
    tgt_ids = [p["id"] for p in jobs["B"]["pubs"] if p["role"] == "target"]
    kf_id = [p["id"] for p in jobs["A"]["pubs"] if p["role"] == "kf"][0]

    scen = []
    for s in ("K-median", "K-layered", "K-median-x1.5", "K-median-x2"):
        scen += [(s, "honest", {})] * 6 + [(s, "null_U", {})] * 3 + [(s, "null_KF", {})] * 3
    for s in ("K-median", "K-layered"):
        scen += [(s, "swap", {})] * 6
        scen += [(s, "swap+kfgA", dict(kfgA=0.2))] * 6
        scen += [(s, "swap+kfgB", dict(kfgB=0.2))] * 6
        scen += [(s, "swap+order_tamper", dict(tamper=True))] * 6
        scen += [(s, "swap+no_public_kfg", dict(nopub=True))] * 4
        scen += [(s, "honest+kfgA_weak", dict(kfgA=0.08))] * 4
    agg = dict(n_campaigns=len(scen), own_vs_v41_gate_mismatch=0, own_vs_v41_valid_mismatch=0,
               own_vs_v41_reported_mismatch=0, mono_gate_violation=0, mono_valid_violation=0,
               mono_reported_subset_violation=0, mono_nfalse_violation=0, by_scenario={})
    for idx, (s, kind, opt) in enumerate(scen):
        keyof = dict(zip(kat_ids, list(rng.permutation(C.kat_keys))))
        keyof.update(dict(zip(tgt_ids, [int(k) for k in rng.permutation(10) + 1])))
        cdf = {k.split("|")[0]: H.cdf_of(v) for k, v in L.items() if k.endswith("|" + s)}
        cells = {"A": {}, "B": {}}
        for jn in ("A", "B"):
            for p in jobs[jn]["pubs"]:
                n = int(p["shots"])
                if p["role"] == "cal":
                    law = p["id"]
                elif p["role"] == "kf":
                    law = "KF"
                elif p["role"] == "kat":
                    law = f"key{keyof[p['id']]}"
                else:
                    d = keyof[p["id"]]
                    if kind.startswith("swap"):
                        d = d % 10 + 1                       # wrong-key data (pipeline error, outside C_tau)
                    law = "uniform" if kind == "null_U" else "KF" if kind == "null_KF" else f"key{d}"
                c = H.cdf_of(np.full(256, 1 / 256)) if law == "uniform" else cdf[law]
                x = H.draw(c, 1, n, rng)[0]
                if p["role"] == "kf" and jn == "A" and opt.get("kfgA"):
                    x = copy_dep(x[None, :], opt["kfgA"], rng)[0]
                if p["role"] == "kf" and jn == "B" and opt.get("kfgB"):
                    x = copy_dep(x[None, :], opt["kfgB"], rng)[0]
                cells[jn][p["id"]] = x
        wd = os.path.join(SCR, f"c{idx:03d}")
        os.makedirs(wd)
        shots = {}
        for jn in ("A", "B"):
            shots[jn] = os.path.join(wd, f"shots_{jn}.json")
            shot_file(shots[jn], jn, sim_sha, cells[jn], [p["id"] for p in jobs[jn]["pubs"]])
        res = AV.analyze_v41([shots["A"], shots["B"]], os.path.join(an, "analyst_view.json"), sim_path,
                             os.path.join(an, "prereg_rule_s_v3.json"), wd, sim_sha)
        decodes = {j: r["decode"] for j, r in res.items()}
        kfgs = {j: r["kfg"] for j, r in res.items()}
        published = {j: dict(decode=r["decode"]["commitment_sha256"], kfg=r["kfg"]["commitment_sha256"])
                     for j, r in res.items()}
        if opt.get("nopub"):
            published.pop("A")
        sub = H.po_derive(sim_seed, C.B_ids)
        if opt.get("tamper"):
            sub = list(C.B_ids)                              # submitted in the registered order, not the drawn one
        rec = dict(format="r6-campaign-v4.1-submission-record/1", job="B", campaign_sha256=sim_sha,
                   registered_ids=list(C.B_ids), submitted_ids=sub, returned_metadata_ids=list(sub))
        sealed = {"circuits": {cid: dict(role=None, key=k) for cid, k in keyof.items()},
                  "pub_order": dict(seed=sim_seed, commitment_sha256=sim["job_b_pub_order"]["commitment_sha256"])}
        v41 = RV.campaign_referee_v41(ctx, decodes, kfgs, sealed, shots, submission_record_B=rec, published=published)
        r1 = R4.campaign_referee(decodes, sealed, rev1, shot_files=shots)
        po_ok = H.po_verify(sim_seed, sim["job_b_pub_order"]["commitment_sha256"], C.B_ids, sub, list(sub))
        own = own_path(C, jobs, cells, keyof, po_ok, {j: j in published for j in ("A", "B")})
        # ---- v4.1 chain summary
        g41 = v41["trail"][0]["action"]
        val41 = v41["trail"][1]["validity"] if len(v41["trail"]) > 1 else None
        rep41 = {}
        if g41 == "RUN_B" and val41 != "INVALID":
            rep41 = {c: r["cert_key"] for c, r in v41["targets"].items() if r["outcome"] in
                     ("CERTIFIED_CORRECT", "FALSE_CERTIFICATION")}
        g1 = r1["trail"][0]["action"]
        val1 = r1["trail"][1]["validity"] if len(r1["trail"]) > 1 else None
        rep1 = {}
        if g1 == "RUN_B" and val1 != "INVALID":
            rep1 = {c: r["cert_key"] for c, r in r1["targets"].items() if r["outcome"] in
                    ("CERTIFIED_CORRECT", "FALSE_CERTIFICATION")}
        # own path vs v4.1 (Job B validity compared only when the gate ran B; own computes it counterfactually)
        agg["own_vs_v41_gate_mismatch"] += int(own["gate"] != g41)
        if g41 == "RUN_B":
            agg["own_vs_v41_valid_mismatch"] += int(own["valid"] != (val41 != "INVALID"))
        agg["own_vs_v41_reported_mismatch"] += int(own["reported"] != rep41)
        # monotonicity
        agg["mono_gate_violation"] += int(g41 == "RUN_B" and g1 != "RUN_B")
        agg["mono_valid_violation"] += int(val41 not in (None, "INVALID") and val1 in (None, "INVALID"))
        agg["mono_reported_subset_violation"] += int(any(rep1.get(c) != k for c, k in rep41.items()))
        agg["mono_nfalse_violation"] += int(v41["n_false_reported"] > r1["n_false_reported"])
        b = agg["by_scenario"].setdefault(kind, dict(n=0, v41_run_b=0, rev1_run_b=0, v41_valid=0, rev1_valid=0,
                                                    v41_false_reported=0, rev1_false_reported=0,
                                                    v41_correct_reported=0, rev1_correct_reported=0,
                                                    v41_reasons={}, rev1_reasons={}))
        b["n"] += 1
        b["v41_run_b"] += int(g41 == "RUN_B")
        b["rev1_run_b"] += int(g1 == "RUN_B")
        b["v41_valid"] += int(val41 not in (None, "INVALID"))
        b["rev1_valid"] += int(val1 not in (None, "INVALID"))
        b["v41_false_reported"] += int(v41["n_false_reported"])
        b["rev1_false_reported"] += int(r1["n_false_reported"])
        b["v41_correct_reported"] += int(v41.get("n_certified_correct", 0)) if val41 not in (None, "INVALID") else 0
        b["rev1_correct_reported"] += int(r1.get("n_certified_correct", 0)) if val1 not in (None, "INVALID") else 0
        for tr, dst in ((v41["trail"], b["v41_reasons"]), (r1["trail"], b["rev1_reasons"])):
            for t in tr:
                for rr in t.get("reasons", []):
                    dst[rr] = dst.get(rr, 0) + 1
        shutil.rmtree(wd)
        print(idx, s, kind, g41, val41, v41["n_false_reported"], "| rev1", g1, val1, r1["n_false_reported"],
              "| own", own["gate"], own["valid"], len(own["reported"]), flush=True)
    shutil.rmtree(SCR)
    out = dict(task="V-eval4 H5 s3_chain", registration_sha256=rsha, rev1_registration_sha256=rev1_sha,
               rev1_vs_v41_blocks_equal=same_blocks, sim_registration=dict(
                   note="scratch copy of the v4.1 registration; only job_b_pub_order.commitment_sha256 differs "
                        "(own simulation seed); deleted after the run",
                   top_level_keys_differing=diff, pub_order_fields_differing=diff_sub),
               scratch_dir_deleted=not os.path.exists(SCR), checks=agg, seconds=round(time.time() - t0, 1))
    with open(os.path.join(H.OUT, "s3_chain.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: v for k, v in agg.items() if k != "by_scenario"}), out["seconds"])


if __name__ == "__main__":
    main()
