"""H4 independent recompute (V-eval5 part H4).  Reads ONLY campaign_v4_2.json; exact Fraction arithmetic.

Independent of the producer's code (caps/*.py, protocol42/budget_v42.py are NOT imported here).
Outputs out/h4_recompute.json.

Checks
  S0  registration hash, caps consistency across every block that states a cap
  S1  per-job PUB lists from the PRIMARY blocks (jobs[], calibration_prejob.pubs, operator_chain.settings.probe_jobs)
      vs the budget.jobs summary (n_pubs, shots)
  S2  R5 cost (SPEC section 6 model: usage = sub-jobs x overhead + sum shots x (rep_delay + duration)), base / pess,
      overhead once per job and once per PUB; compared with budget.jobs.*.r5_cost_s
  S3  every allowed path (paths.rule: P1 mandatory, P1b / P2 optional declared, then PRE -> A -> B, every prefix):
      cap sum, reserve sum, continue-bound sum, R5 costs; worst against 480 s
  S4  per-shot break-even (cap - overhead x m) / shots, compared with budget.jobs.*.break_even_ms and the
      1.5 ms selection test and the R5 record 1.03-1.28 ms; also at the minimum rolled B cap capB_min
  S5  worst attempt total with the tolerance (cap + 5 s honour bound) under rule H; against 600 s; rule W table
  S6  derived constants c*, capB_min, caps from the caps_rule text
"""
import hashlib
import itertools
import json
import math
import os
import sys
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REG = os.path.join(ROOT, "w14_campaign_v4_2", "campaign_v4_2.json")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def F(x):
    return Fr(str(x))


def main():
    out = {"registration": REG, "sha256_start": sha256(REG), "checks": {}, "fails": []}
    reg = json.load(open(REG))
    b = reg["budget"]
    LIMIT, ALLOW, TOL, P2TOL = F(b["limit_s"]), F(b["allowance_s"]), F(b["tolerance_s"]), F(b["p2_tolerance_s"])
    SAFETY = F(b["safety_s"])

    def fail(msg):
        out["fails"].append(msg)

    # ------------------------------------------------------------------ S1 PUB lists from primary blocks
    pubs = {}
    for j in reg["jobs"]:
        pubs[j["name"]] = [(p["id"], p["role"], int(p["shots"])) for p in j["pubs"]]
    pubs["PRE"] = [(p["id"], "prejob", int(p["shots"])) for p in reg["calibration_prejob"]["pubs"]]
    for name, lst in reg["operator_chain"]["settings"]["probe_jobs"].items():
        pubs[name] = [(cid, "probe", int(s)) for cid, s in lst]
    names = ["P1", "P1b", "P2", "PRE", "A", "B"]
    s1 = {}
    for n in names:
        nb = b["jobs"][n]
        mine = dict(n_pubs=len(pubs[n]), shots=sum(s for _, _, s in pubs[n]))
        ok = mine["n_pubs"] == nb["n_pubs"] and mine["shots"] == nb["shots"]
        s1[n] = dict(mine=mine, registered=dict(n_pubs=nb["n_pubs"], shots=nb["shots"]), ok=ok,
                     pubs=[[c, r, s] for c, r, s in pubs[n]])
        if not ok:
            fail(f"S1 {n} PUB list != budget.jobs summary")
    # probe manifest ids exist
    man_path = os.path.join(ROOT, reg["operator_chain"]["settings"]["probe_circuits"]["dir"],
                            reg["operator_chain"]["settings"]["probe_circuits"]["manifest"])
    man_sha = sha256(man_path)
    man = json.load(open(man_path))
    man_ids = {c["id"] for c in man["circuits"]}
    s1["probe_manifest"] = dict(sha256=man_sha, pinned=reg["operator_chain"]["settings"]["probe_circuits"]["manifest_sha256"],
                                ids=sorted(man_ids),
                                all_probe_ids_in_manifest=all(c in man_ids for n in ("P1", "P1b", "P2") for c, _, _ in pubs[n]))
    if man_sha != s1["probe_manifest"]["pinned"]:
        fail("S1 probe manifest sha256 != pinned")
    out["checks"]["S1_pub_lists"] = s1

    # ------------------------------------------------------------------ S0 caps consistency
    caps = {n: int(b["caps"][n]) for n in names}
    sources = {
        "budget.caps": {n: b["caps"][n] for n in names},
        "budget.jobs.*.max_execution_time_s": {n: b["jobs"][n]["max_execution_time_s"] for n in names},
        "jobs[].max_execution_time_s": {j["name"]: j["max_execution_time_s"] for j in reg["jobs"]},
        "calibration_prejob.budget.cap_s": {"PRE": reg["calibration_prejob"]["budget"]["cap_s"]},
        "constants.v4_2.caps_s": reg["constants"]["v4_2"]["caps_s"],
        "constants.v4_2.prejob_cap_s": {"PRE": reg["constants"]["v4_2"]["prejob_cap_s"]},
        "constants.v4_1.prejob_cap_s": {"PRE": reg["constants"]["v4_1"]["prejob_cap_s"]},
        "operator_chain.settings.probe_caps_v41": reg["operator_chain"]["settings"].get("probe_caps_v41", {}),
    }
    incons = []
    for src, d in sources.items():
        for n, v in d.items():
            if n in caps and int(v) != caps[n]:
                incons.append(dict(source=src, job=n, value=v, budget_caps=caps[n]))
    # reserves / continue bounds
    reserves = {n: F(b["reserves"][n]) for n in names}
    for n in names:
        if F(b["jobs"][n]["reserve_s"]) != reserves[n]:
            incons.append(dict(source="budget.jobs.reserve_s", job=n, value=b["jobs"][n]["reserve_s"]))
    cont = {n: F(caps[n]) + (P2TOL if n == "P2" else TOL) for n in names}
    for n in names:
        if F(b["jobs"][n]["continue_bound_s"]) != cont[n]:
            incons.append(dict(source="budget.jobs.continue_bound_s", job=n, value=b["jobs"][n]["continue_bound_s"],
                               mine=float(cont[n])))
    out["checks"]["S0_caps"] = dict(caps=caps, reserves={k: float(v) for k, v in reserves.items()},
                                    continue_bounds={k: float(v) for k, v in cont.items()},
                                    inconsistencies=incons, sources=sources)

    # ------------------------------------------------------------------ S2 R5 costs
    models = {m: dict(ov=F(b["models"][m]["overhead_s"]), rd=F(b["models"][m]["rep_delay_s"])) for m in ("base", "pess")}

    def dur_us(cid, role, m):
        if cid in b["durations_us_by_id"]:
            return F(b["durations_us_by_id"][cid][m])
        return F(b["durations_us"][role][m])

    cost = {}
    s2 = {}
    for n in names:
        cost[n] = {}
        for m in ("base", "pess"):
            shot_part = sum(s * (models[m]["rd"] + dur_us(c, r, m) / 10**6) for c, r, s in pubs[n])
            cost[n][f"{m}_per_job"] = models[m]["ov"] * 1 + shot_part
            cost[n][f"{m}_per_pub"] = models[m]["ov"] * len(pubs[n]) + shot_part
        reg_c = b["jobs"][n]["r5_cost_s"]
        diffs = {k: float(cost[n][k]) - reg_c[k] for k in reg_c}
        ok = all(abs(v) < 1e-4 + 1e-12 for v in diffs.values())
        s2[n] = dict(mine={k: float(v) for k, v in cost[n].items()}, registered=reg_c,
                     max_abs_diff=max(abs(v) for v in diffs.values()), ok=ok,
                     pess_per_pub_le_cap=cost[n]["pess_per_pub"] <= caps[n],
                     pess_per_pub_le_reserve=cost[n]["pess_per_pub"] <= reserves[n])
        if not ok:
            fail(f"S2 {n} R5 cost mismatch {diffs}")
    # prejob block cost cross-check
    pre_b = reg["calibration_prejob"]["budget"]["cost_s"]
    s2["PRE_block_crosscheck"] = dict(base_per_pub_total=pre_b["base"]["per_pub_total"], pess_per_pub_total=pre_b["pess"]["per_pub_total"],
                                      base_per_job_total=pre_b["base"]["per_job_total"], pess_per_job_total=pre_b["pess"]["per_job_total"],
                                      ok=abs(pre_b["pess"]["per_pub_total"] - float(cost["PRE"]["pess_per_pub"])) < 1e-6
                                      and abs(pre_b["base"]["per_job_total"] - float(cost["PRE"]["base_per_job"])) < 1e-6)
    if not s2["PRE_block_crosscheck"]["ok"]:
        fail("S2 calibration_prejob.budget.cost_s != my PRE cost")
    out["checks"]["S2_r5_costs"] = s2

    # ------------------------------------------------------------------ S3 paths
    optional = [n for n in names if b["jobs"][n]["optional"]]
    mandatory_probes = [n for n in ("P1", "P1b", "P2") if not b["jobs"][n]["optional"]]
    declared_sets = []
    for k in range(len(optional) + 1):
        for comb in itertools.combinations(optional, k):
            declared_sets.append(tuple(mandatory_probes) + comb)
    seqs = []
    for d in declared_sets:
        seq = [n for n in names if n in d or n in ("PRE", "A", "B")]
        seqs.append(seq)
    paths = []
    seen = set()
    for seq in seqs:
        for L in range(1, len(seq) + 1):
            p = tuple(seq[:L])
            if p in seen:
                continue
            seen.add(p)
            row = dict(path="->".join(p), complete=(p[-1] == "B"),
                       cap_sum=sum(caps[n] for n in p), reserve_sum=float(sum(reserves[n] for n in p)),
                       cont_sum=float(sum(cont[n] for n in p)))
            for key in ("base_per_job", "base_per_pub", "pess_per_job", "pess_per_pub"):
                row[key] = float(sum(cost[n][key] for n in p))
            paths.append(row)
    worst_cap = max(paths, key=lambda r: r["cap_sum"])
    worst_cost = {k: max(r[k] for r in paths) for k in ("base_per_job", "base_per_pub", "pess_per_job", "pess_per_pub")}
    # hypothetical path without probes (mentioned in budget.rules.repeat_and_expiry)
    noprobe = ("PRE", "A", "B")
    hyp = dict(path="PRE->A->B (no probes; only in repeat_and_expiry text)", cap_sum=sum(caps[n] for n in noprobe),
               pess_per_pub=float(sum(cost[n]["pess_per_pub"] for n in noprobe)))
    reg_table = {r["path"]: r for r in b["paths"]["table"]}
    cmp = []
    for r in paths:
        if r["path"] in reg_table:
            t = reg_table[r["path"]]
            cmp.append(dict(path=r["path"], cap_sum_mine=r["cap_sum"], cap_sum_reg=t["cap_sum_s"],
                            reserve_mine=r["reserve_sum"], reserve_reg=t["reserve_sum_s"],
                            pess_pub_mine=round(r["pess_per_pub"], 3), pess_pub_reg=t["pess_per_pub_cost_s"],
                            ok=(r["cap_sum"] == t["cap_sum_s"] and abs(r["reserve_sum"] - t["reserve_sum_s"]) < 1e-9
                                and abs(r["pess_per_pub"] - t["pess_per_pub_cost_s"]) < 1e-3)))
    for c in cmp:
        if not c["ok"]:
            fail(f"S3 path table mismatch {c}")
    s3 = dict(n_paths=len(paths), n_complete=sum(r["complete"] for r in paths), declared_sets=[list(d) for d in declared_sets],
              paths=paths, worst_cap_path=worst_cap["path"], worst_cap_sum=worst_cap["cap_sum"],
              worst_reserve_sum=max(r["reserve_sum"] for r in paths), worst_cont_sum=max(r["cont_sum"] for r in paths),
              worst_costs=worst_cost, cap_sum_le_480=all(r["cap_sum"] <= LIMIT for r in paths),
              all_costs_le_480=all(r[k] <= LIMIT for r in paths for k in worst_cost),
              hypothetical_no_probe_path=hyp, registry_table_compare=cmp,
              registered=dict(worst_cap_sum_s=b["paths"]["worst_cap_sum_s"], worst_reserve_sum_s=b["paths"]["worst_reserve_sum_s"],
                              pinned_worst_sum_caps_s=b["hard_budget_check"]["pinned_hard_cap_table"]["worst_sum_caps_s"],
                              path_cost_worst_s=b["hard_budget_check"]["pinned_hard_cap_table"]["path_cost_worst_s"]))
    for k, v in worst_cost.items():
        rv = b["hard_budget_check"]["pinned_hard_cap_table"]["path_cost_worst_s"][k]
        if abs(v - rv) > 1e-3:
            fail(f"S3 worst path cost {k}: mine {v} reg {rv}")
    if worst_cap["cap_sum"] != b["paths"]["worst_cap_sum_s"]:
        fail("S3 worst cap sum mismatch")
    out["checks"]["S3_paths"] = s3

    # ------------------------------------------------------------------ S4 break-even
    R5_LO, R5_HI = Fr(103, 100000), Fr(128, 100000)    # 1.03 / 1.28 ms per shot (all-in, R5 record)
    TEST = Fr(15, 10000)                                # 1.5 ms selection test
    be = {}
    for n in names:
        sh = sum(s for _, _, s in pubs[n])
        npub = len(pubs[n])
        row = {
            "pess_5s_per_pub": (caps[n] - models["pess"]["ov"] * npub) / sh * 1000,
            "pess_5s_per_job": (caps[n] - models["pess"]["ov"]) / sh * 1000,
            "base_2s_per_pub": (caps[n] - models["base"]["ov"] * npub) / sh * 1000,
            "base_2s_per_job": (caps[n] - models["base"]["ov"]) / sh * 1000,
            "all_in_no_overhead": Fr(caps[n]) / sh * 1000,
        }
        # model per-shot cost (rep_delay + duration), shot-weighted mean
        for m in ("base", "pess"):
            row[f"model_per_shot_ms_{m}"] = sum(s * (models[m]["rd"] + dur_us(c, r, m) / 10**6) for c, r, s in pubs[n]) / sh * 1000
        reg_be = b["jobs"][n]["break_even_ms"]
        diffs = {k: float(row[k]) - reg_be[k] for k in reg_be}
        be[n] = dict(mine={k: float(v) for k, v in row.items()}, registered=reg_be,
                     max_abs_diff=max(abs(v) for v in diffs.values()))
        if be[n]["max_abs_diff"] > 1e-5:
            fail(f"S4 break-even {n} mismatch {diffs}")
    capB_min = int(b["capB_min_s"])
    shB, npB = sum(s for _, _, s in pubs["B"]), len(pubs["B"])
    be_B_min = (capB_min - models["pess"]["ov"] * npB) / Fr(shB) * 1000
    camp = {n: Fr(str(be[n]["mine"]["pess_5s_per_pub"])) for n in ("PRE", "A", "B")}
    binding_camp = min(camp, key=camp.get)
    mand = {n: Fr(str(be[n]["mine"]["pess_5s_per_pub"])) for n in ("P1", "PRE", "A", "B")}
    binding_mand = min(mand, key=mand.get)
    be_summary = dict(
        binding_over_PRE_A_B=dict(job=binding_camp, ms=float(camp[binding_camp])),
        binding_over_mandatory_chain_P1_PRE_A_B=dict(job=binding_mand, ms=float(mand[binding_mand])),
        B_at_capB_min=dict(capB_min=capB_min, ms=float(be_B_min)),
        min_with_rolled_B=float(min(min(camp.values()), be_B_min)),
        ratio_to_R5_record_top_1_28=float(min(min(camp.values()), be_B_min) / (R5_HI * 1000)),
        meets_1_5_ms_test=bool(min(min(camp.values()), be_B_min) >= TEST * 1000),
        above_R5_record_top=bool(min(min(camp.values()), be_B_min) > R5_HI * 1000),
        P1_above_R5_record_top=bool(mand["P1"] > R5_HI * 1000),
        v4_1_PRE_reference=dict(note="v4.1: PRE cap 30, 4 PUBs, 8192 shots -> (30-20)/8192",
                                ms=float((30 - 20) / Fr(8192) * 1000)),
        registered_variant=b["variant"]["reason"])
    # R5-record what-if: cost = shots x rate (+ 5 s per PUB), per job against cap
    whatif = {}
    for rate_name, rate in (("1.03ms", R5_LO), ("1.28ms", R5_HI)):
        rows = {}
        for n in names:
            sh = sum(s for _, _, s in pubs[n])
            c_all = sh * rate
            c_ov = c_all + models["pess"]["ov"] * len(pubs[n])
            rows[n] = dict(all_in=float(c_all), plus_5s_per_pub=float(c_ov), cap=caps[n],
                           fits_all_in=bool(c_all <= caps[n]), fits_plus_ov=bool(c_ov <= caps[n]))
        whatif[rate_name] = rows
    be_summary["R5_record_whatif"] = whatif
    out["checks"]["S4_break_even"] = dict(per_job=be, summary=be_summary)

    # ------------------------------------------------------------------ S6 derived constants from caps_rule
    fixed = ["P1", "P1b", "P2", "PRE"]
    res_fixed = {n: max(Fr(caps[n]), Fr(math.ceil(cost[n]["pess_per_pub"]))) for n in fixed}
    shotsAB = sum(s for _, _, s in pubs["A"]) + sum(s for _, _, s in pubs["B"])
    npubAB = len(pubs["A"]) + len(pubs["B"])
    c_star = (LIMIT - SAFETY - sum(res_fixed.values()) - models["pess"]["ov"] * npubAB) / shotsAB
    capA = math.floor(models["pess"]["ov"] * len(pubs["A"]) + sum(s for _, _, s in pubs["A"]) * c_star)
    capB = math.floor(models["pess"]["ov"] * len(pubs["B"]) + sum(s for _, _, s in pubs["B"]) * c_star)
    capBmin_mine = math.floor(LIMIT - TOL - sum(cont[n] for n in ("P1", "P1b", "P2", "PRE", "A")))
    s6 = dict(reserves_fixed={k: float(v) for k, v in res_fixed.items()}, sum_reserves_fixed=float(sum(res_fixed.values())),
              shots_AB=shotsAB, npub_AB=npubAB, c_star=str(c_star), c_star_ms=float(c_star * 1000),
              c_star_registered=b["c_star_rule_s_per_shot"], capA=capA, capB=capB, capB_min=capBmin_mine,
              ok=(str(c_star) == b["c_star_rule_s_per_shot"] and capA == caps["A"] and capB == caps["B"]
                  and capBmin_mine == capB_min and all(res_fixed[n] == reserves[n] for n in fixed)))
    if not s6["ok"]:
        fail(f"S6 derived constants mismatch {s6}")
    out["checks"]["S6_caps_rule"] = s6

    # ------------------------------------------------------------------ S5 worst totals with tolerance, 480 / 600
    # Rule H (budget.rules.H_hard_budget): before j != B need S_L + cont_j + sum cont_k (later, != B) + capB_min + 5 <= 480;
    # before B: cap_B' = min(cap_B, floor(480 - S_L - 5)) >= capB_min.  Worst attempt usage with every job at its
    # honour bound cap + 5 (P2 continue bound cap + 1; a P2 above it stops).
    s5 = {}
    for d in declared_sets:
        seq = [n for n in names if n in d or n in ("PRE", "A", "B")]
        start_need = sum(cont[n] for n in seq if n != "B") + capB_min + TOL
        # all-at-cont adversary (continue-maximal usage)
        S = Fr(0)
        for n in seq[:-1]:
            S += cont[n]
        capBp = min(caps["B"], math.floor(LIMIT - S - TOL))
        worst_all = S + capBp + TOL
        # all-at-cap adversary (cut exactly at cap)
        S2 = sum(Fr(caps[n]) for n in seq[:-1])
        capBp2 = min(caps["B"], math.floor(LIMIT - S2 - TOL))
        worst_cut = S2 + capBp2 + TOL
        # rule W minimum remaining before each job
        wtab = {}
        for i, n in enumerate(seq):
            own = (Fr(capBp) if n == "B" else reserves[n])
            if n == "B":
                own = Fr(caps["B"])  # full cap at plan time (table convention)
            wtab[n] = float(own + TOL + sum(reserves[k] + TOL for k in seq[i + 1:]))
        reg_w = b["minimum_remaining_allowance_s"]["by_declared_probe_set"]["+".join(d)]
        s5["+".join(d)] = dict(sequence=seq, rule_H_need_at_start=float(start_need),
                               S_L_max_allowed_at_start=float(LIMIT - start_need),
                               all_jobs_at_cap_plus_tol=dict(S_before_B=float(S), capB_rolled=capBp,
                                                            B_submitted=capBp >= capB_min, worst_total=float(worst_all)),
                               all_jobs_cut_at_cap=dict(S_before_B=float(S2), capB_rolled=capBp2, worst_total=float(worst_cut)),
                               rule_W_min_remaining=wtab, rule_W_registered=reg_w,
                               rule_W_ok=all(abs(wtab[k] - reg_w[k]) < 1e-9 for k in reg_w))
        if not s5["+".join(d)]["rule_W_ok"]:
            fail(f"S5 rule W table mismatch for {d}")
        if worst_all > LIMIT:
            fail(f"S5 worst total {worst_all} > 480 for {d}")
    worst_attempt = max(v["all_jobs_at_cap_plus_tol"]["worst_total"] for v in s5.values())
    req_before_P1_full = s5["P1+P1b+P2"]["rule_W_min_remaining"]["P1"]
    s5_summary = dict(worst_attempt_counted_usage=worst_attempt, against_480=worst_attempt <= float(LIMIT),
                      against_600=worst_attempt <= float(ALLOW), requirement_before_P1_full_set=req_before_P1_full,
                      requirement_le_600=req_before_P1_full <= float(ALLOW),
                      registered=b["worst_totals"],
                      repeat_noprobe_S_L_max=float(LIMIT - (cont["PRE"] + cont["A"] + capB_min + TOL)),
                      v4_1_reference=dict(note="v4.1 with PRE counted: 30 + 469 (V-eval4 record)", value=499))
    out["checks"]["S5_worst_totals"] = dict(per_declared_set=s5, summary=s5_summary)

    # ------------------------------------------------------------------ negative controls (should exceed 480)
    nc = {}
    # N1: unreported usage counted as the literal cap (not cap + 5) for P1, P1b, PRE, A; P2 reported at its bound 4
    seq = ["P1", "P1b", "P2", "PRE", "A"]
    true_use = sum(cont[n] for n in seq)
    counted = sum(Fr(caps[n]) if n != "P2" else cont["P2"] for n in seq)
    capBp = min(caps["B"], math.floor(LIMIT - counted - TOL))
    nc["N1_literal_cap_for_unreported"] = dict(true_total=float(true_use + capBp + TOL), counted_before_B=float(counted),
                                               capB_rolled=capBp, exceeds_480=bool(true_use + capBp + TOL > LIMIT))
    # N2: PRE not counted in the 480 s (v4.1 accounting) with v4.2 caps: B rolled without PRE
    seq2 = ["P1", "P1b", "P2", "A"]
    S = sum(cont[n] for n in seq2)
    capBp = min(caps["B"], math.floor(LIMIT - S - TOL))
    nc["N2_PRE_outside_480"] = dict(true_total=float(S + cont["PRE"] + capBp + TOL), exceeds_480=bool(S + cont["PRE"] + capBp + TOL > LIMIT))
    # N3: B submitted with its full cap 278 regardless of S_L (no rolling)
    S = sum(cont[n] for n in ["P1", "P1b", "P2", "PRE", "A"])
    nc["N3_no_B_rolling"] = dict(true_total=float(S + caps["B"] + TOL), exceeds_480=bool(S + caps["B"] + TOL > LIMIT))
    out["checks"]["negative_controls"] = nc
    for k, v in nc.items():
        if not v["exceeds_480"]:
            fail(f"negative control {k} did not exceed 480 (control has no power)")

    out["sha256_end"] = sha256(REG)
    out["registration_unchanged"] = out["sha256_start"] == out["sha256_end"]
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "h4_recompute.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False, default=str)
    # brief print
    print("sha256", out["sha256_start"], "unchanged", out["registration_unchanged"])
    print("caps", caps, "inconsistencies", incons)
    print("paths", s3["n_paths"], "worst cap", s3["worst_cap_path"], s3["worst_cap_sum"], "reserve", s3["worst_reserve_sum"],
          "cont", s3["worst_cont_sum"])
    print("worst costs", {k: round(v, 4) for k, v in worst_cost.items()})
    print("hyp no-probe", hyp)
    print("break-even summary", json.dumps({k: v for k, v in be_summary.items() if k not in ("R5_record_whatif", "registered_variant")}))
    print("whatif 1.28", {n: (round(v["plus_5s_per_pub"], 2), v["cap"]) for n, v in whatif["1.28ms"].items()})
    print("S5", json.dumps(s5_summary))
    for d, v in s5.items():
        print("  ", d, "start need", v["rule_H_need_at_start"], "S_L max", v["S_L_max_allowed_at_start"],
              "all@cont", v["all_jobs_at_cap_plus_tol"], "cut", v["all_jobs_cut_at_cap"])
    print("S6", {k: s6[k] for k in ("c_star", "c_star_ms", "capA", "capB", "capB_min", "ok")})
    print("NC", json.dumps({k: (v["true_total"], v["exceeds_480"]) for k, v in nc.items()}))
    print("FAILS", out["fails"])


if __name__ == "__main__":
    main()
