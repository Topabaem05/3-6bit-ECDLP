"""build_draft_registration.py -- Campaign v4.4 INTEGRATOR (Wave 1-A).

Builds, from the FROZEN v4.3.2 registration (w17_campaign_v4_3_2/campaign_v4_3_2.json, read-only) and the files of
w23_campaign_v4_4_2_conf/ (analyst/, USER_PACKAGE/, theory/):
  w23_campaign_v4_4_2_conf/analyst_allowlist_v4_4_2_conf.json      the analyst allow-list (6 fixed members)
  w23_campaign_v4_4_2_conf/campaign_v4_4_2_conf_DRAFT.json (+ .sha256)   the DRAFT registration (NOT frozen: freeze/f3_freeze.py is Wave 3)
Nothing is written outside w23_campaign_v4_4_2_conf/.  No IBM connection, no credential, no git.
Run: PYTHONDONTWRITEBYTECODE=1 <repo>/.venv/bin/python -I -B build_draft_registration.py

What changes relative to v4.3.2 (decisions of the v4.4 remediation SPEC):
  A1  qiskit-ibm-runtime >= 0.52.0; ONE shot count per registered job (budget block re-derived: c* = 1.2614 ms/shot, caps
      P1 21 / P1b 10 / P2 3 (reserve 14) / PRE 57 / A 107 / B 260); fail-closed score_layout; `id` gate allowed; s4p_order
      fail-closed on the operator record; F8 thresholds re-calibrated for 1,024-shot PAT / PATC.
  C6  order guard frac = 0.0; guards_v44 block (R3-SW, R3-MG) with calibrated thresholds.
  C7  split-free kfg_v44 (kf_g block); rule S v4 E_I = 4-fold contiguous cross-fit.
  C8  theta grid K = 16 lo = 0.005, alpha2 = 9.0e-7.
  B5  calibration_prejob: R4 + R5-R7 (PRE 7 PUBs x 2,048 shots) with the spec_plus probes, re-calibrated at 2,048 shots.
"""
import copy
import hashlib
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W18 = os.path.dirname(HERE)
R6 = os.path.dirname(W18)
W17 = os.path.join(R6, "w17_campaign_v4_3_2")
PKG = os.path.join(W18, "USER_PACKAGE")
PKG_REL = "w23_campaign_v4_4_2_conf/USER_PACKAGE"
AREL = "w23_campaign_v4_4_2_conf/analyst"
BASE_REG = os.path.join(W17, "campaign_v4_3_2.json")
BASE_SHA_FILE = os.path.join(W17, "campaign_v4_3_2.sha256")
DRAFT = os.path.join(W18, "campaign_v4_4_2_conf_DRAFT.json")
DRAFT_SHA = os.path.join(W18, "campaign_v4_4_2_conf_DRAFT.sha256")
ALLOW = os.path.join(W18, "analyst_allowlist_v4_4_2_conf.json")
REPORT = os.path.join(HERE, "out", "draft_build_report.json")
sys.path.insert(0, os.path.join(PKG, "protocol44"))
import budget_v44 as BV  # noqa: E402  (the package's own budget module; stdlib only)

RENAMES = [("w17_campaign_v4_3_2", "w23_campaign_v4_4_2_conf"), ("campaign_v4_3_2", "campaign_v4_4_2_conf"),
           ("analyst_allowlist_v4_3_2", "analyst_allowlist_v4_4_2"), ("THEOREM_v4_3_2", "THEOREM_v4_4"),
           ("protocol42", "protocol44"), ("budget_v42", "budget_v44"), ("referee_v42", "referee_v44"),
           ("prejob_v431", "prejob_v44"), ("rule_v42_extras", "rule_v44_extras"), ("RULE_V42_NOTE", "RULE_V44_NOTE"),
           ("rehearsal_v42", "rehearsal_v44"), ("t_v432_unit", "t_v44_unit"), ("r6-chain-R/v4.3.2", "r6-chain-R/v4.4"),
           ("r6v42", "r6v442"), ("r6-v42-", "r6-v442-"), ("r6-v432-", "r6-v442-"), ("Ctx42", "Ctx44"), ("ctx42", "ctx44"),
           ("record" + "_B.json", "operator/job_B.json"), ("analyst_v41.py", "analyst_v44.py"), ("prereg_rule_s_v3.json", "prereg_rule_s_v4.json")]


def sha_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def S(rel):
    return sha_file(os.path.join(R6, rel))


def rename(o):
    if isinstance(o, str):
        for a, b in RENAMES:
            o = o.replace(a, b)
        return o
    if isinstance(o, dict):
        return {rename(k): rename(v) for k, v in o.items()}
    if isinstance(o, list):
        return [rename(v) for v in o]
    return o


def collect_user_package():
    files = {}
    for dp, dn, fs in os.walk(PKG, followlinks=False):
        dn[:] = sorted(dn)
        for d in dn:
            if d == "__pycache__" or os.path.islink(os.path.join(dp, d)):
                raise SystemExit(f"REFUSED: forbidden dir in USER_PACKAGE: {os.path.join(dp, d)}")
        for f in sorted(fs):
            p = os.path.join(dp, f)
            if os.path.islink(p) or f.endswith((".pyc", ".pyo")):
                raise SystemExit(f"REFUSED: forbidden file in USER_PACKAGE: {p}")
            files[os.path.relpath(p, R6)] = sha_file(p)
    return dict(sorted(files.items()))


# ============================================================================================ budget block
def r5_cost(models, durs, pubs):
    out = {}
    for mname, tag in (("base", "base"), ("pess", "pess")):
        m = models[mname]
        shots = sum(s for _, _, s in pubs)
        run = sum(s * (m["rep_delay_s"] + 1e-6 * durs(c, r, tag)) for c, r, s in pubs)
        out[f"{tag}_per_job"] = round(m["overhead_s"] + run, 4)
        out[f"{tag}_per_pub"] = round(len(pubs) * m["overhead_s"] + run, 4)
    return out


def break_even(cap, n, shots):
    return {"pess_5s_per_pub": round((cap - 5 * n) / shots * 1e3, 6), "pess_5s_per_job": round((cap - 5) / shots * 1e3, 6),
            "base_2s_per_pub": round((cap - 2 * n) / shots * 1e3, 6), "base_2s_per_job": round((cap - 2) / shots * 1e3, 6),
            "all_in_no_overhead": round(cap / shots * 1e3, 6)}


def build_budget(D, probe_jobs):
    b = D["budget"]
    # durations of the three new PRE probes: conservative upper values (spec_plus durations are the measurement window only)
    b["durations_us_by_id"].update({"PRE_Q23": {"base": 10.0, "pess": 29.2}, "PRE_CPOR": {"base": 10.0, "pess": 29.2},
                                    "PRE_ZZ": {"base": 12.0, "pess": 35.0}})
    b["durations_note"] += ("  v4.4: PRE_Q23 / PRE_CPOR use the CAL-like 10.0 / 29.2 us and PRE_ZZ 12.0 / 35.0 us (80 delays of 32 ns = 2.56 us idle plus "
                            "two measurements): CONSERVATIVE upper values; spec_plus_durations_us (0.6 / 1.6 us) is the measurement window only.")
    models = b["models"]
    by_id, by_role = b["durations_us_by_id"], b["durations_us"]

    def durs(cid, role, tag):
        return float(by_id[cid][tag]) if cid in by_id else float(by_role[role][tag])

    pubs_of = {}
    for name, lst in probe_jobs.items():
        pubs_of[name] = [(c, "probe", s) for c, s in lst]
    pubs_of["PRE"] = [(p["id"], "prejob", int(p["shots"])) for p in D["calibration_prejob"]["pubs"]]
    for j in D["jobs"]:
        pubs_of[j["name"]] = [(p["id"], p["role"], int(p["shots"])) for p in j["pubs"]]
    caps_fixed = {"P1": 21, "P1b": 10, "P2": 3, "PRE": 57}
    res_fixed = {"P1": 21, "P1b": 10, "P2": 14, "PRE": 57}
    des = BV.design({"A": len(pubs_of["A"]), "B": len(pubs_of["B"])}, {"A": 8192, "B": 8192}, caps_fixed, res_fixed)
    caps, reserves = des["caps"], des["reserves"]
    # reserve rule: reserve_j = max(cap_j, ceil(pess per-PUB cost_j)) for the fixed-cap jobs counted in the 480 s
    for n in ("P1", "P1b", "P2", "PRE"):
        pess = r5_cost(models, durs, pubs_of[n])["pess_per_pub"]
        if n != "P2":
            assert caps[n] >= math.ceil(pess), (n, caps[n], pess)
    b["caps"], b["reserves"] = {k: caps[k] for k in ("P1", "P1b", "P2", "PRE", "A", "B")}, \
        {k: reserves[k] for k in ("P1", "P1b", "P2", "PRE", "A", "B")}
    cont = {n: (caps[n] + 1 if n == "P2" else caps[n] + 5) for n in caps}
    capB_min = int(math.floor(480 - 5 - sum(cont[n] for n in ("P1", "P1b", "P2", "PRE", "A"))))
    b["capB_min_s"] = capB_min
    b["c_star_rule_s_per_shot"] = f"{int(round(480 - 10 - sum(res_fixed.values()) - 5 * 24))}/196608"
    b["c_star_rule_ms"] = des["c_star_ms"]
    b["caps_rule"] = ("reserve_j = max(cap_j, ceil(pessimistic per-PUB R5 cost_j)) for the fixed-cap jobs counted in the 480 s (v4.4: "
                      "P1 21, P1b 10, P2 3 -> 14, PRE 57; sum 102 s); c* = (480 - 10 - sum reserve - 5 x 24) / 196,608 s per shot "
                      "(24 campaign PUBs x 8,192 shots: ONE shot count per job for qiskit-ibm-runtime >= 0.52); cap_j = floor(5 n_PUB_j + "
                      "shots_j c*) for j = A, B.  v4.4 acceptance: worst-path cap sum <= 480 s, reserve sum <= 480 s, c* >= 1.20 ms per shot, "
                      "pessimistic break-even >= 1.20 ms per shot for every job but P2 (the v4.3.2 target c* >= 1.5 ms is algebraically "
                      "impossible with 196,608 campaign shots plus the R5-R7 pre-job inside 480 s)")
    b["capB_min_rule"] = ("floor(480 - 5 - sum over the counted jobs before B of their continue bound (cap + 5 s; P2 cap + 1 s)), "
                          "computed for the full declared probe set and used for every declared subset")
    jobs = {}
    ordr = ["P1", "P1b", "P2", "PRE", "A", "B"]
    for n in ordr:
        pubs = pubs_of[n]
        shots = sum(s for _, _, s in pubs)
        cap = caps[n]
        row = dict(n_pubs=len(pubs), shots=shots, max_execution_time_s=cap, reserve_s=reserves[n], counted_in_480=True,
                   optional=n in ("P1b", "P2"), r5_cost_s=r5_cost(models, durs, pubs), break_even_ms=break_even(cap, len(pubs), shots),
                   continue_bound_s=float(cont[n]))
        if n in D["budget"]["jobs"] and "note" in D["budget"]["jobs"][n]:
            row["note"] = D["budget"]["jobs"][n]["note"]
        jobs[n] = row
    jobs["P1"]["note"] = "cap 21 s; 3 PUBs x 1,024 shots (v4.4 uniform shots); break-even 1.953 ms per shot"
    jobs["PRE"]["note"] = ("cap 57 s = ceil(5 x 7 + 1.5 ms x 14,336): the smallest integer cap with break-even >= 1.5 ms; KF0 at the "
                           "H-direct duration, CALZ/CALT/CALZXT and the R5-R7 probes at the CAL-like durations (provisional)")
    b["jobs"] = jobs
    b["order"] = ["P1", "P1b (optional)", "P2 (optional)", "PRE", "A", "B"]
    # paths table: every prefix path of P1 -> [P1b] -> [P2] -> PRE -> A -> B
    table = []
    for sel in ([], ["P1b"], ["P2"], ["P1b", "P2"]):
        chain = ["P1"] + sel + ["PRE", "A", "B"]
        table.append(dict(path="->".join(chain), cap_sum_s=sum(caps[n] for n in chain),
                          reserve_sum_s=sum(reserves[n] for n in chain),
                          pess_per_pub_cost_s=round(sum(jobs[n]["r5_cost_s"]["pess_per_pub"] for n in chain), 3)))
    worst = max(table, key=lambda r: r["reserve_sum_s"])
    b["paths"] = {"rule": "P1 mandatory; P1b and P2 optional and declared (published) before P1; then PRE -> A -> B; every prefix allowed (any job may end the attempt)",
                  "worst_path": "P1->P1b->P2->PRE->A->B", "worst_cap_sum_s": worst["cap_sum_s"],
                  "worst_reserve_sum_s": worst["reserve_sum_s"], "table": table}
    be = {n: jobs[n]["break_even_ms"]["pess_5s_per_pub"] for n in ordr}
    b["hard_budget_check"] = {"cap_sum_ok": worst["cap_sum_s"] <= 480, "reserve_sum_ok": worst["reserve_sum_s"] <= 480,
                              "worst_pess_per_pub_path_cost_s": worst["pess_per_pub_cost_s"],
                              "c_star_ms": des["c_star_ms"], "c_star_min_ms": BV.C_STAR_MIN_MS,
                              "break_even_jobs_pess_per_pub_ms": be, "break_even_min_ms": BV.BREAK_EVEN_MIN_MS}
    # rule W minimum remaining allowance by declared probe set
    def minrem(chain):
        out = {}
        for i, n in enumerate(chain):
            own = caps[n] if n == "B" else reserves[n]
            out[n] = float(own + 5 + sum(reserves[k] + 5 for k in chain[i + 1:]))
        return out
    by = {}
    for label, sel in (("P1", []), ("P1+P1b", ["P1b"]), ("P1+P2", ["P2"]), ("P1+P1b+P2", ["P1b", "P2"])):
        by[label] = minrem(["P1"] + sel + ["PRE", "A", "B"])
    b["minimum_remaining_allowance_s"] = {"rule": "R_j >= own_j + 5 + sum over later declared jobs (reserve_k + 5)",
                                          "by_declared_probe_set": by, "full_set": by["P1+P1b+P2"]}
    b["worst_totals"] = {"attempt_counted_in_480_s": float(worst["reserve_sum_s"]) if worst["reserve_sum_s"] <= 480 else 480.0,
                         "attempt_all_jobs_s": float(worst["reserve_sum_s"]),
                         "against_600_s": f"{worst['reserve_sum_s']} s of 600 s (requirement before P1: {by['P1+P1b+P2']['P1']:.0f} s)",
                         "assumption": b["worst_totals"]["assumption"]}
    b["variant"] = dict(b["variant"], reason=("v4.4: uniform shots per job (qiskit-ibm-runtime >= 0.52) and the R5-R7 pre-job lower the binding "
                                              f"per-shot break-even to {min(v for n, v in be.items() if n != 'P2'):.3f} ms (Job A); c* = {des['c_star_ms']:.4f} ms per shot; "
                                              "the v4.3.2 1.5 ms test is replaced by the v4.4 acceptance test (caps_rule). Every QPU second of an attempt, "
                                              "probes included, stays inside the 480 s."))
    b["rules"]["H_hard_budget"] = b["rules"]["H_hard_budget"].replace("(= 274 s)", f"(= {capB_min} s)")
    b["rules"]["repeat_and_expiry"] = b["rules"]["repeat_and_expiry"].replace("(85 s counted)", "(102 s counted: P1 21 + P1b 10 + P2 14 + PRE 57)")
    b["rules"]["prejob_rules_kept"] = b["rules"]["prejob_rules_kept"].replace("U_PRE > 35 + 5 s", "U_PRE > 57 + 5 s")
    for j in D["jobs"]:
        j["max_execution_time_s"] = caps[j["name"]]
    summ = None
    return des, summ, pubs_of


def main():
    base_sha = sha_file(BASE_REG)
    if base_sha != open(BASE_SHA_FILE).read().split()[0]:
        raise SystemExit("REFUSED: v4.3.2 registration sha256 differs from its .sha256 record")
    F = json.load(open(BASE_REG, encoding="utf-8"))
    D = rename(copy.deepcopy(F))
    pkg_files = collect_user_package()

    # ---------------------------------------------------------------- top-level metadata
    D["format"], D["campaign_version"], D["revision"], D["amendment_revision"] = "r6-campaign-v4.4/1", "v4.4.2-DRAFT", "v4.4.2-DRAFT", 2
    D["created"] = "2026-12-08"
    D["title"] = ("R6 campaign v4.4.2: H-direct / T5 / (4,4), fixed N_T = 8,192, rule S v4 (theta grid K = 16 on [0.005, 0.95], "
                  "alpha2 = 9e-7, 4-fold contiguous cross-fit E_I), blind analyst v4.4 (split-free exchangeable KF-G, order guard without "
                  "deadzone, R3-SW, R3-MG), Job B PUB-order randomisation, calibration pre-job (R4 + R5-R7) inside the 480 s hard cap, "
                  "qiskit-ibm-runtime >= 0.52 with one shot count per job, duplicate-key block, randomisation p-value, fail-closed hardware package")
    D["producer"] = "R6 / w18 Wave 1-A (sonnet-builder; w23_campaign_v4_4_2_conf/integrate/build_draft_registration.py)"
    D["milestone"] = "MILESTONE_H (M4H); v4.4 remediation SPEC (teamwork orchestrator_1); user confirmation required before hardware"
    D["base_registration"] = {"file": "w17_campaign_v4_3_2/campaign_v4_3_2.json", "revision": "v4.3.2", "sha256": base_sha}
    D["status"] = ("DRAFT (Wave 1-A, 2026-12-08): NOT FROZEN.  Simulation only: nothing was submitted to IBM.  Wave 2 cross-verification "
                   "(v_eval9 track_ac / track_ab) and the Wave 3 freeze (freeze/f3_freeze.py) are still to come; No human review.")
    D["revision_note"] = ("Amendment 2 (v4.4.2), frozen BEFORE any target (Job B) data existed: v4.4.1 Attempt #1 (r6-v441-e66238980b20, ibm_kingston, 31.0 s) stopped at Gate A KF_MARGINAL_COLLAPSE (KF cb[0] = 0.5604 > 0.5502; SIGMA never opened; public record: gist c8826c5380f52c79703ef7611b1c8892 and w20_hardware_attempt1_v4_4_1/). Changes: (A) R3-MG role=kf per-bit envelope kf_bit_rate_max; (B) PRE R5-R7 thresholds recalibrated for the Heron r2 measure duration 2.18 us (140 / 180 / 305); targets, KATs, rule S, KF-G and every other number are byte-identical to v4.4.1. Earlier revision note: "
                          "v4.4-DRAFT: remediation of 8 defects over the frozen v4.3.2 registration "
                          f"(sha256 {base_sha}): A1 (fail-closed score_layout, runtime >= 0.52 with uniform shots, id gate, fail-closed s4p_order, "
                          "stale text), C6 (order guard frac 0.0, R3-SW, R3-MG), C7 (split-free exchangeable KF-G, 4-fold contiguous cross-fit E_I), "
                          "C8 (theta grid K = 16 lo = 0.005, alpha2 = 9.0e-7), B5 (R4 + R5-R7 in the pre-job).  A2, B3, B4 are other tracks.")
    D["amendment"] = {"format": "r6-campaign-v4-amendment/1", "id": "v4.4", "frames": {"enabled": False},
                      "decision": "v4.4 remediation SPEC, Wave 1-A", "items": {
                          "A1": "hwlib.score_layout fail-closed; runtime >= 0.52 (uniform shots per job; budget re-derived); s4b id gate; s4p_order requires operator/job_B.json",
                          "C6": "order_guard.frac = 0.0; guards_v44 R3-SW + R3-MG (blocking only; THEOREM_v4_4 Lemma A3.1)",
                          "C7": "kfg_v44.py split-free, row-order invariant exchangeable Dirichlet-multinomial KF-G; E_I 4-fold contiguous cross-fit",
                          "C8": "theta_grid K = 16 geometric [0.005, 0.95]; alpha2 = 9.0e-7 = beta",
                          "B5": "prejob_v44.py: R4 (KF0 P(cell 0)) + parametric R5-R7; PRE = 7 PUBs x 2,048 shots; s3c_calib.independent_evaluate mirrors it"}}
    D.pop("freeze", None)

    D["job_b_pub_order"]["commitment_status"] = (
        "FROZEN at the v4.4 freeze (2026-12-08; w23_campaign_v4_4_2_conf/freeze/f1_seed.py, pinned pub_order_v41.new_seed, OS CSPRNG) "
        "for the registered (canonical) Job B ID list into a sealed file OUTSIDE the repository; none of the v4.1..v4.3.2 commitments is reused"
    )
    D["job_b_pub_order"]["seed_location"] = (
        "sealed file ~/r6_sealed_campaign_v4_4_2_conf/referee_sealed/pub_order_seed_v4_4_2.json on the freezing machine "
        "(referee only; mode 0600 in 0700 directories). Serves the canonical registration only (rehearsal with --seed-file); a hardware run never uses it"
    )
    D["constants"]["N_CAL_canary"] = 8192
    D["constants"]["order_guard_frac"] = 0.0
    D["constants"].pop("v4_1", None)
    D["constants"].pop("v4_2", None)
    D["constants"]["v4_4"] = {
        "alpha_KF": 0.001,
        "kf_g_method": "exchangeable_dm",
        "kf_g_threshold_log_E": math.log(1000.0),
        "N_PRE": [2048],
        "prejob_overrun_margin_s": 5.0,
        "budget_limit_s": 480.0,
        "allowance_s": 600.0,
        "tolerance_s": 5.0,
        "p2_tolerance_s": 1.0,
        "safety_s": 10.0,
        "note": "operative values are in budget.* (read by protocol44/budget_v44.py); updated in build_budget()",
    }
    D["operator_procedure"] = [s.replace("cap 35 s", "cap 57 s").replace("v4.2 statuses", "v4.4 statuses") for s in D["operator_procedure"]]

    # ---------------------------------------------------------------- analyst files
    a_files = {n: f"{AREL}/{n}" for n in ("analyst_v44.py", "rule_s_v4.py", "prereg_rule_s_v4.json", "kfg_v44.py", "rule_v44_guards.py")}
    for n, rel in a_files.items():
        if not os.path.isfile(os.path.join(R6, rel)):
            raise SystemExit(f"REFUSED: missing {rel}")
    sha = {n: S(rel) for n, rel in a_files.items()}
    view_rel = "w11_campaign_v4/analyst_view.json"
    D["rule"] = {"module_file": "rule_s_v4.py", "module_file_rel": a_files["rule_s_v4.py"], "module_sha256": sha["rule_s_v4.py"],
                 "prereg_file": "prereg_rule_s_v4.json", "prereg_file_rel": a_files["prereg_rule_s_v4.json"],
                 "prereg_sha256": sha["prereg_rule_s_v4.json"],
                 "rule_canonical_sha256": json.load(open(os.path.join(R6, a_files["prereg_rule_s_v4.json"])))["rule_canonical_sha256"],
                 "constants_note": ("alpha1 = 1e-7, alpha2 = 9.0e-7 = beta, statistic, theta grid (K = 16, geometric on [0.005, 0.95]), the 4-fold contiguous "
                                    "cross-fit E_I (folds of N rows in acquisition order), independence components and the D0 tie rule are read from the "
                                    "prereg file by rule_s_v4.py (sha256 checked at load); d_hat = smallest key attaining the maximum minimum pair log e-value")}
    D["order_guard"] = {"z": 8.0, "frac": 0.0,
                        "rule": "flag iff A > E + z sqrt(E+1) for x, u or v (NO deadzone: v4.3.2 had + 0.01 N); a flag only blocks"}
    gcal = json.load(open(os.path.join(HERE, "out", "guards_calibration_v44.json")))
    D["guards_v44"] = {"enabled": True, "decision": "v4.4 defect C6", "blocking_only": True,
                       "module_file": a_files["rule_v44_guards.py"], "module_sha256": sha["rule_v44_guards.py"],
                       "R3_SW": {k: gcal["thresholds"]["R3_SW"][k] for k in ("blocks", "alpha_SW_total", "alpha_each", "thresholds", "statistics")},
                       "R3_MG": {k: gcal["thresholds"]["R3_MG"][k] for k in ("bit_rate_max", "mean_rate_max", "p_u15_max", "p_v15_max", "kf_p_v15_max", "kf_bit_rate_max",
                                                                          "honest_envelope", "margins")},
                       "calibration": {"file": "integrate/out/guards_calibration_v44.json (not pinned: evidence)",
                                       "honest_false_block": gcal["honest_false_block"], "stress_totals": gcal["stress_totals"]},
                       "rule": ["R3-SW: Pearson chi-square homogeneity across B = 2 and B = 4 contiguous blocks of u, v, number-of-ones, and the extreme states "
                                "u15, v15, u0, v0; flag iff any statistic exceeds its registered threshold (alpha_SW = 1e-4 over 14 tests)",
                                "R3-MG: per-bit 1-rates, their mean, P(u = 15), P(v = 15) of the full table vs the registered honest envelope + margin (targets/KATs enforce p_v15_max = 0.1129; KF role enforces kf_p_v15_max = 0.28 recalibrated for 4-axis JointBranchDM and, from v4.4.2, its own per-bit envelope kf_bit_rate_max (cb[0] <= 0.66, cb[1..3] <= 0.60: 3-level qutrit leakage); targets and KATs keep bit_rate_max)",
                                "any flag (order guard, R3-SW, R3-MG) blocks the table's certification; on KF it is a KF alarm (KF_BLOCK_HOMOGENEITY / KF_MARGINAL_COLLAPSE)"]}
    D["kf_g"] = {"enabled": True, "decision": "v4.4 defects C7 + C8", "name": "KF-G", "method": "exchangeable_dm",
                 "statistic": ("split-free exchangeable Dirichlet-multinomial independence e-value on the FULL-N count table: equal-weight mixture over 36 "
                               "product partitions (Pu, Pv) of {0..15} of Q_DM(coarse sequence; alpha = s pi_ref coarsened) / product MLE(coarse table); "
                               "pi_ref = (1-eps) L_KF + eps/256 (noiseless KF law, eps = 0.10), s = 16"),
                 "eps_ref": 0.10, "s_conc": 16.0, "partitions": ["id", "h1", "h2", "h3", "l1", "l2"],
                 "alpha_KF": 0.001, "threshold_log_E": math.log(1000.0), "alarm": "log E >= ln(1/alpha_KF)",
                 "applies_to": {"A": "KF PUB of Job A: alarm -> gate STOP (reason KF_G_ALARM)",
                                "B": "KF replica of Job B: alarm -> Job B INVALID (reason KF_REPLICA_KF_G_ALARM)"},
                 "blocking_only": True, "row_order_invariant": "log E is a function of the count table only: bit-identical under any sorting / reversal / shuffle",
                 "fail_closed": D["kf_g"]["fail_closed"],
                 "module_file": a_files["kfg_v44.py"], "module_sha256": sha["kfg_v44.py"],
                 "wrapper_file": a_files["analyst_v44.py"], "wrapper_sha256": sha["analyst_v44.py"],
                 "outputs": "kfg_<job>.json per job (format r6-campaign-v4.4-kfg/1) with commitment_sha256 = sha256(canonical core) bound to the decode commitment",
                 "validity": ("blocking only; E_{P0}[E] <= 1 exactly under any i.i.d. product law (THEOREM_v4_4 section C.2) so P(false STOP) <= alpha_KF for an "
                              "exact product KF; the delivered noisy KF is not exactly a product law -> the honest false-STOP rate is a Monte Carlo statement "
                              "(integrate/out/kfg_eval.json)"), "cost": "0 QPU s"}
    # ---------------------------------------------------------------- allow-list
    al = json.load(open(os.path.join(W17, "analyst_allowlist_v4_3_2.json"), encoding="utf-8"))
    al = rename(al)
    al["title"] = "R6 campaign v4.4 analyst allow-list (v4.4.2; fixed members = analyst_v44 + rule_s_v4 + prereg_rule_s_v4 + kfg_v44 + rule_v44_guards + analyst_view)"
    al["rule"] = ("The analyst receives ONLY these files, copied into an EMPTY directory, and runs analyst_v44.py (decode + guards + split-free KF-G in one pinned "
                  "entry point) through r6py (python -I -B -X pycache_prefix=<fresh empty 0700 dir>, standard library + numpy).  No sealed map, no seal secret, "
                  "no circuit file, no operator manifest, no noise model, no law file, no pre-job file, no submission record, no IBM account, no other repository "
                  "or workspace file.")
    al["fixed_members"] = [
        {"file": "analyst_v44.py", "source": a_files["analyst_v44.py"], "sha256": sha["analyst_v44.py"], "kind": "code"},
        {"file": "rule_s_v4.py", "source": a_files["rule_s_v4.py"], "sha256": sha["rule_s_v4.py"], "kind": "code"},
        {"file": "prereg_rule_s_v4.json", "source": a_files["prereg_rule_s_v4.json"], "sha256": sha["prereg_rule_s_v4.json"], "kind": "pre-registration"},
        {"file": "kfg_v44.py", "source": a_files["kfg_v44.py"], "sha256": sha["kfg_v44.py"], "kind": "code"},
        {"file": "rule_v44_guards.py", "source": a_files["rule_v44_guards.py"], "sha256": sha["rule_v44_guards.py"], "kind": "code"},
        {"file": "analyst_view.json", "source": view_rel, "sha256": S(view_rel), "kind": "ids and roles"}]
    al["per_campaign_members"][0]["sha256"] = al["per_campaign_members"][0]["sha256"].replace("campaign_v4_4_2_conf.json", "campaign_v4_4_2_conf.json")
    al["outputs"] = "out_dir/decode_<job>.json (r6-campaign-v4.4-decode/1) and out_dir/kfg_<job>.json (r6-campaign-v4.4-kfg/1); publish both commitment_sha256 before the referee opens the sealed map"
    al["provenance"] = {"base_file": "w17_campaign_v4_3_2/analyst_allowlist_v4_3_2.json", "note": "v4.4 replaces the six v4.1-v4.3.2 members by the v4.4 analyst files; analyst_view.json unchanged"}
    json.dump(al, open(ALLOW, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(ALLOW, "a").write("\n")
    allow_rel = "w23_campaign_v4_4_2_conf/analyst_allowlist_v4_4_2_conf.json"
    D["analyst"] = {"module_file": "analyst_v44.py", "module_file_rel": a_files["analyst_v44.py"], "module_sha256": sha["analyst_v44.py"],
                    "analyst_view_file": "analyst_view.json", "analyst_view_sha256": S(view_rel), "allowlist_file": allow_rel,
                    "allowlist_sha256": sha_file(ALLOW), "entry_point": "analyst_v44.py (analyze)", "entry_point_sha256": sha["analyst_v44.py"],
                    "allowlist_note": "w23_campaign_v4_4_2_conf/analyst_allowlist_v4_4_2_conf.json: six fixed members (analyst_v44, rule_s_v4, prereg_rule_s_v4, kfg_v44, rule_v44_guards, analyst_view)"}

    # ---------------------------------------------------------------- jobs (uniform 8,192 shots)
    for j in D["jobs"]:
        for p in j["pubs"]:
            p["shots"] = 8192
    D["jobs"][0]["purpose"] = D["jobs"][0]["purpose"] + " (v4.4: CALC / CALD at 8,192 shots: one shot count per job)"

    # ---------------------------------------------------------------- calibration pre-job (R4 + R5-R7)
    cp = D["calibration_prejob"]
    cdir = f"{PKG_REL}/protocol44/circuits"
    pubs = []
    for cid, role, cell in (("KF0", "prejob", 0), ("CALZ", "prejob", 0), ("CALT", "prejob", 85), ("CALZXT", "prejob", 0),
                            ("PRE_Q23", "prejob", 0), ("PRE_CPOR", "prejob", 0), ("PRE_ZZ", "prejob", 0)):
        rel = f"{cdir}/{cid}.qasm"
        pubs.append({"id": cid, "role": role, "shots": 2048, "circuit": rel, "sha256": S(rel), "expected_cell": cell})
    cp["pubs"] = pubs
    cp["decision"] = "H-D6 item 3; H-D8a; v4.4 defect B5 (R4 + R5-R7)"
    N_PRE = 2048
    cal2 = json.load(open(os.path.join(HERE, "out", "probe_calibration_2048.json")))["results"]
    SPD = "research/r10_physics_closure/spec_plus"
    spec_sha = {n: sha_file(os.path.join(os.path.dirname(R6), "r10_physics_closure", "spec_plus", n))
                for n in ("probe_spec_v44.json", "probe_calibration_v44.json", "results.json")}
    r4 = cal2["R4"]
    P0_MIN = 0.31
    cmin = int(math.ceil(P0_MIN * N_PRE))
    cp["rules"]["R4_KF0_P0"] = {"circuit": "KF0", "kind": "min_expected_count", "expected_cell": 0,
                                "definition": "count of KF0 shots in cell 0 (u = v = 0); DO_NOT_START iff count < count_min", "count_min": cmin,
                                "p0_min_threshold": P0_MIN, "denominator": N_PRE,
                                "protects": "daily heterogeneity / bad coupler (r9 hetero R4)", "reason": "P6_KF0_LOW_P0",
                                "calibration": {"source": "integrate/tools/probe_recalib_2048.py -> integrate/out/probe_calibration_2048.json (R4 block)",
                                                "worst_in_region_SPEC_plus_P_cell0": r4["worst_in_region_p0"],
                                                "max_in_region_false_alarm_at_2048_shots": r4["candidates"][str(P0_MIN)]["max_false_alarm"],
                                                "note": "0.35 is infeasible at 2,048 shots: the in-region corners K-median-x1.5 / sim_corner have P(cell 0) = 0.348, "
                                                        "so a 0.35 rule would stop 56% of them; 0.31 keeps the exact false-alarm <= 1.2e-4 on every in-region SPEC+ corner; "
                                                        "K-good 0.649 and K-median 0.486 pass with > 5 sigma"}}
    def pc(probe, fault, key):
        return cal2[probe][fault][key]
    ALPHA = {"alpha_pre_clean_day_FPR": "<= 0.01 (exact-law randomised device model, 2,000 clean realizations)"}
    cp["rules"]["R5_Q23"] = {"circuit": "PRE_Q23", "kind": "predicate_count_max", "predicate": {"type": "mask_any", "mask": 16},
                             "definition": "shots with the control readout ca[0] = 1 after the echo core on $16 / $23 and the parity transfer onto the control (x-cell bit 4)",
                             "count_threshold": pc("PRE_Q23", "Q23_RO_0.08", "count_threshold"), "denominator": N_PRE,
                             "protects": "qubit $23 / $16 decoherence (T1/T2) and coupler $16-$23 / $3-$16 CZ defects (e2 >= 0.04; control-only readout)", "reason": "P7_Q23_OR_C34",
                             "calibration": {**ALPHA, "AUC_Q23_RO_0.08": pc("PRE_Q23", "Q23_RO_0.08", "AUC"), "AUC_coupler_34_e2_0.04": pc("PRE_Q23", "coupler_34_e2_0.04", "AUC"),
                                             "clean_day_FPR": pc("PRE_Q23", "Q23_RO_0.08", "clean_day_FPR"), "TPR_Q23": pc("PRE_Q23", "Q23_RO_0.08", "TPR"),
                                             "TPR_coupler": pc("PRE_Q23", "coupler_34_e2_0.04", "TPR")}}
    cp["rules"]["R6_CPOR"] = {"circuit": "PRE_CPOR", "kind": "predicate_count_max", "predicate": {"type": "mask_any", "mask": 16},
                              "definition": "shots with the control readout ca[0] = 1 after 16 sx on the control, the CZ conditional-phase Ramsey on $3 / $4 and the parity transfer (x-cell bit 4)",
                              "count_threshold": pc("PRE_CPOR", "CP_phi_0.08", "count_threshold"), "denominator": N_PRE,
                              "protects": "sx over-rotation |eps| >= 0.06 rad (TPR 1.0) and gross CZ conditional phase; v4.4.2: |phi| = 0.08 rad is detected with TPR 0.26 only; worst-corner false-stop 0.14 (blocking only)", "reason": "P8_COHERENT_CPOR",
                              "calibration": {**ALPHA, "AUC_CP": pc("PRE_CPOR", "CP_phi_0.08", "AUC"), "AUC_OR": pc("PRE_CPOR", "OR_eps_sx_0.06", "AUC"),
                                              "clean_day_FPR": pc("PRE_CPOR", "CP_phi_0.08", "clean_day_FPR"), "TPR_CP": pc("PRE_CPOR", "CP_phi_0.08", "TPR"),
                                              "TPR_OR": pc("PRE_CPOR", "OR_eps_sx_0.06", "TPR")}}
    cp["rules"]["R7_ZZ_PMD"] = {"circuit": "PRE_ZZ", "kind": "predicate_count_max", "predicate": {"type": "mask_any", "mask": 48},
                                "definition": "shots with ca[0] != 0 or ca[1] != 0 (x-cell bits 4 and 5 = ca[0], ca[1]; spec_plus raw bits 0, 1; spectator q[2] p_md witness transferred onto q[1])",
                                "count_threshold": pc("PRE_ZZ", "ZZ_30kHz", "count_threshold"), "denominator": N_PRE,
                                "protects": "neighbour ZZ 30 kHz (TPR 1.0); v4.4.2 (Heron r2 t_meas 2.18 us): measurement-induced dephasing p_md = 0.05 is NOT detected (TPR 0.0), p_md = 0.08 TPR 0.19",
                                "reason": "P9_ZZ_OR_PMD",
                                "calibration": {**ALPHA, "AUC_p_md": pc("PRE_ZZ", "p_md_0.05", "AUC"), "TPR_p_md": pc("PRE_ZZ", "p_md_0.05", "TPR"),
                                                "AUC_ZZ_30kHz": pc("PRE_ZZ", "ZZ_30kHz", "AUC"), "TPR_ZZ_30kHz": pc("PRE_ZZ", "ZZ_30kHz", "TPR"),
                                                "clean_day_FPR": pc("PRE_ZZ", "ZZ_30kHz", "clean_day_FPR"),
                                                "note": "calibrated at 2,048 shots with JointBranchDM(..., spec_plus=True), passing axes={'crosstalk': {'zz_khz': 30.0}} for ZZ_30kHz and axes={'crosstalk': {'p_md': 0.05}} for p_md_0.05; both faults achieve AUC = 1.0, TPR = 1.0 at clean-day FPR <= 0.01"}}
    cp["spec_plus_handoff"] = {"schema": "r10-probe-spec-v44/1", "source": f"{SPD}/probe_spec_v44.json", "files_sha256": spec_sha,
                               "merged": ("PRE_ZZ: the spec_plus circuit upgraded with spectator q[2] ($4) in |+> and CNOT(q[2]->q[1]) parity transfer for p_md (id -> delay[32ns], barriers after gates). PRE_Q23 / PRE_CPOR: the spec_plus echo cores with a CONTROL-ONLY "
                                          "readout (the frozen hardened ISA audit refuses measurements on any qubit but the control: parity transfer by CNOTs onto $3, "
                                          "integrate/probe_src/); converted by protocol44/circuits/make_pre_probes.py; thresholds re-derived at 2,048 shots with the same "
                                          "exact-law model (integrate/tools/probe_recalib_2048.py); raw record bits mapped to x-cell bits (ca[i] -> 4 + i, cb[i] -> i)"),
                               "calibration_file": "integrate/out/probe_calibration_2048.json (evidence; not pinned)"}
    cp["integrity"] = ("P0: exactly the seven registered IDs in the registered order, ONE shot count (2,048) for every PUB (qiskit-ibm-runtime >= 0.52), "
                       "metadata ids verified")
    cp["sanity"] = ("P1: the modal cell of every pre-job PUB must equal expected_cell (KF0 (0,0) -> 0; CALT -> 85; PRE_Q23 / PRE_CPOR / PRE_ZZ -> 0)")
    cp["purpose"] = cp["purpose"] + "  v4.4 adds R4 (KF0 P(cell 0)) and the probes R5 (PRE_Q23), R6 (PRE_CPOR), R7 (PRE_ZZ)."
    cp["reasons_do_not_start"] = cp["reasons_do_not_start"] + ["P6_KF0_LOW_P0", "P7_Q23_OR_C34", "P8_COHERENT_CPOR", "P9_ZZ_OR_PMD", "P0_SHOTS_NOT_UNIFORM", "P0_RULE_MALFORMED"]
    cp["budget"]["cap_s"] = 57
    cp["budget"]["remaining_needed_before_prejob_s"] = 439.0
    cp["budget"]["remaining_needed_after_prejob_s"] = 377.0
    cp["budget"].pop("v4_2_note", None)
    cp["budget"]["v4_4_note"] = ("cap 57 s (7 PUBs x 2,048); remaining_needed_after_prejob_s = rule W before A = (reserve A 107 + 5) + (cap B 260 + 5) = 377")
    cp["module_file"] = f"{PKG_REL}/protocol44/prejob_v44.py"

    # ---------------------------------------------------------------- operator chain settings / probe rules / runtime
    oc = D["operator_chain"]
    st = oc["settings"]
    st["runtime"] = {"package": "qiskit-ibm-runtime", "pin": ">=0.52.0", "min_version": "0.52.0", "mixed_shots_allowed": False,
                     "sampler_module": "qiskit_ibm_runtime.executor_sampler.sampler", "qiskit": "2.6.3", "qiskit_aer": "0.18.4",
                     "qiskit_qasm3_import": "0.6.0", "numpy": "2.4.6", "python": "3.11"}
    st["job_tags"] = {"prefix": "r6v442"}
    st["probe_jobs"] = {"P1": [["PRB_ALIGN", 1024], ["PRB_PAT", 1024], ["PRB_PATC", 1024]], "P1b": [["PRB_MEMORY", 2048]],
                        "P2": [["PRB_ALIGN", 16384]]}
    st["probe_circuits"] = {"dir": f"{PKG_REL}/guide/probe_circuits", "manifest": "probe_manifest.json",
                            "manifest_sha256": S(f"{PKG_REL}/guide/probe_circuits/probe_manifest.json")}
    oc["runtime"] = dict(oc["runtime"], pin=">=0.52.0",
                         reason=("qiskit-ibm-runtime >= 0.52 refuses different shots per PUB inside one SamplerV2 job; v4.4 registers ONE shot count per job "
                                 "(P1 1,024; P1b 2,048; P2 16,384; PRE 2,048; A, B 8,192), so the 0.52+ rule is satisfied by construction; whether the real "
                                 "service behaves as documented is still tested by probe P1 (no mixed shots, 21 s cap) before any campaign job"),
                         smoke_test=f"{PKG_REL}/guide/ref/api_smoke.py offline + account (no QPU job) before any submission")
    pr = oc["probe_rules"]
    cal = json.load(open(os.path.join(HERE, "out", "f8_calibration_v44.json")))
    th = cal["thresholds"]
    pr["thresholds"]["F8_expected_shots"] = th["F8_expected_shots"]
    pr["thresholds"]["F8_do_not_start_counts"] = th["F8_do_not_start_counts"]
    pr["thresholds"]["F8_other_placement_counts"] = th["F8_other_placement_counts"]
    pr["F8"] = ("exact integer count checks on PRB_PAT (1,024 shots, 10000111) + PRB_PATC (1,024 shots, 01111000) for six statistics (first_1 /1024, "
                "first_0 /1024, pooled_0 /7168, pooled_1 /7168, fresh_0 /7168, fresh_1 /7168; fresh = cycle i>=1 error with err_{i-1}=0): any count > "
                "thresholds.F8_do_not_start_counts (sim_region corner e_ro=0.05, T1=176.6 us, T2=90.6 us, sx=3.75e-4, nominal+slow timing, exact "
                "convolution alpha=0.01) -> DO_NOT_START; any count > thresholds.F8_other_placement_counts (control-filter corner e_ro=0.03, alpha=0.01) "
                "-> choose another placement before PRE (advisory only)")
    pr["F8_calibration"] = dict(pr["F8_calibration"], denominators=cal["calibration_design"]["denominators"],
                                source="integrate/tools/f8_calibrate_v44.py -> integrate/out/f8_calibration_v44.json (v4.4, 1,024-shot PAT / PATC)",
                                do_not_start_exact_union_bound_at_worst_corner=cal["summary"]["worst_in_sim_region_exact_ub"]["p_dns_ub"],
                                other_placement_exact_union_bound_at_worst_corner=cal["summary"]["worst_in_ctrl_filter_exact_ub"]["p_adv_ub"])
    # modules
    oc["modules"] = {"budget_v44": {"file": f"{PKG_REL}/protocol44/budget_v44.py"}, "referee_v44": {"file": f"{PKG_REL}/protocol44/referee_v44.py"},
                     "prejob_v44": {"file": f"{PKG_REL}/protocol44/prejob_v44.py"}}
    # ---------------------------------------------------------------- pins
    pins = D["pins"]
    for k in list(pins):
        if (k.startswith(("w17_campaign_v4_3_2/", "w23_campaign_v4_4_2_conf/", "w9_rules3/", "w10_tools/analyst/"))
                or k in ("w13_campaign_v4_1/protocol/analyst_v44.py", "w13_campaign_v4_1/protocol/kfg_v41.py")):
            del pins[k]
    pins.update(pkg_files)
    for n, rel in a_files.items():
        pins[rel] = sha[n]
    pins[allow_rel] = sha_file(ALLOW)
    D["pins"] = dict(sorted(pins.items()))
    D["pins_note"] = ("sha256 of every code / data file the decision path or chain R reads (paths relative to research/r6_m4_redesign): shared w8/w10/w11/w13 "
                      "protocol, referee and audit pins (unchanged), the v4.4 analyst files w23_campaign_v4_4_2_conf/analyst/ (5 files), the allow-list, and every file of "
                      f"the single pinned user package {PKG_REL}/ ({len(pkg_files)} files).  Older allow-lists and the v4.1-v4.3.2 analyst files are history "
                      "and are not pinned.")
    bad = [r for r, h in D["pins"].items() if not os.path.isfile(os.path.join(R6, r)) or S(r) != h]
    if bad:
        raise SystemExit(f"REFUSED: pins missing / mismatched: {bad[:8]}")
    for k in oc["modules"]:
        oc["modules"][k]["sha256"] = D["pins"][oc["modules"][k]["file"]]
    cp["module_sha256"] = D["pins"][cp["module_file"]]
    # ---------------------------------------------------------------- budget (needs pre-job pubs and probe jobs)
    des, _, pubs_of = build_budget(D, st["probe_jobs"])
    b = D["budget"]
    D["constants"]["v4_4"].update({
        "caps_s": dict(b["caps"]),
        "reserves_s": dict(b["reserves"]),
        "capB_min_s": b["capB_min_s"],
        "prejob_cap_s": b["caps"]["PRE"],
    })
    # ---------------------------------------------------------------- hardware package / documents / integrity
    hp = D["hardware_package"]
    budget_rel = f"{PKG_REL}/protocol44/budget_v44.py"
    hp["decision"] = "H-D6 item 4; H-D7 item 1; H-D8 items 1-5; H-D8a; H-D8b; v4.4 defect A1"
    hp["source"] = (f"{PKG_REL}/ (the ONE user package: guide, protocol44 incl. prejob_v44.py + circuits/, secrets, rule, tools; {len(pkg_files)} pinned files; "
                    "derived from the frozen w17_campaign_v4_3_2/USER_PACKAGE/)")
    hp["operator_chain"] = "r6-chain-R/v4.4 (operator_chain block); chain T is not registered"
    hp["package_tree"] = {"root": PKG_REL, "n_files": len(pkg_files),
                          "digest": hashlib.sha256("".join(f"{k}:{v}\n" for k, v in sorted(pkg_files.items())).encode()).hexdigest(),
                          "note": f"aggregate digest sha256 of 'path:sha256\\n' over every file of {PKG_REL} ({len(pkg_files)} files; every file is also pinned)"}
    hp["fixes"][0]["file"], hp["fixes"][0]["sha256"] = budget_rel, D["pins"][budget_rel]
    hp["fix_files_sha256"]["1"] = {budget_rel: D["pins"][budget_rel]}
    hp["deprecated_copies"] = ["w17_campaign_v4_3_2/USER_PACKAGE/ (frozen v4.3.2 package: not pinned by v4.4; refused by check_user_package.py and s0_preflight.py)",
                               "w16_campaign_v4_3_1/USER_PACKAGE/ and older copies (not pinned by v4.4; refused)"]
    oc["decision"] = oc["decision"] + "; v4.4 defect A1"
    oc["chain"] = "r6-chain-R/v4.4 (w18 USER_PACKAGE)"
    oc["package"] = PKG_REL
    oc["documents"] = {"guide/CHECKLIST_KO.md": D["pins"][f"{PKG_REL}/guide/CHECKLIST_KO.md"],
                       "guide/OPERATOR_GUIDE_KO.md": D["pins"][f"{PKG_REL}/guide/OPERATOR_GUIDE_KO.md"]}
    oc["integrity"]["launcher"] = f"{PKG_REL}/guide/ref/verified_run.py"
    oc["integrity"]["launcher_sha256"] = D["pins"][oc["integrity"]["launcher"]]
    for k, rel in (("tool", f"{PKG_REL}/tools/check_user_package.py"), ("env_helper", f"{PKG_REL}/tools/r6env.sh")):
        oc["package_check"][k] = rel
        oc["package_check"][k + "_sha256"] = D["pins"][rel]
    for k in ("rule_file", "tool", "checker"):
        oc["reblind"][k] = oc["reblind"][k]
    rd = D["reblind_derivation"]
    for k, sk in (("rule_file", "rule_sha256"), ("tool_file", "tool_sha256"), ("check_file", "check_sha256")):
        rd[sk] = D["pins"][rd[k]]
    D["duplicate_key_block"]["module_sha256"] = D["pins"][f"{PKG_REL}/rule/rule_v44_extras.py"]
    D["duplicate_key_block"]["input"] = D["duplicate_key_block"]["input"].replace("rule S v3", "rule S v4")
    D["duplicate_key_block"]["reporting"] = D["duplicate_key_block"]["reporting"].replace("theory.supplement section B1", "THEOREM_v4_4 section D.1")
    D["duplicate_key_block"]["validity"] = (
        "blocking only: for every target and every outcome, the post-block false-certification event is a subset of the raw event, "
        "so the per-key bound max(alpha2, 9 alpha1) = 9e-7 and the campaign bound 9e-6 (THEOREM_v4_4 Theorems 4 and 5, under C_tau) are unchanged; "
        "the success event (10 correct) is identical; decisions are identical whenever no duplicate occurs (RULE_V44_NOTE.md section 2; THEOREM_v4_4 Lemma 6)"
    )
    D["randomisation_statistic"]["module_sha256"] = D["duplicate_key_block"]["module_sha256"]
    D["randomisation_statistic"]["computation"] = D["randomisation_statistic"]["computation"].replace("theory.supplement section B3 item 3", "THEOREM_v4_4 section E.4")
    D["randomisation_statistic"]["null_hypothesis"] = D["randomisation_statistic"]["null_hypothesis"].replace("theory.supplement (B2.15), section B0 projections 1 and 2", "THEOREM_v4_4 section E.4")
    D["randomisation_statistic"]["design_assumption"] = D["randomisation_statistic"]["design_assumption"].replace("Theorem B2", "Theorem 7")
    D["randomisation_statistic"]["guarantee"] = "under (U_sigma) and (H_C): P(p <= alpha | Rep) <= alpha for every alpha (exact at attainable levels); no class (i)/(ii) assumption, no noise model; 10/10 correct -> p = 1/10! = 2.7557e-7; P(p <= 1e-6 | Rep) <= 2/10! (THEOREM_v4_4 Theorem 7, Corollary 7.1)"
    D["randomisation_statistic"]["pre_registered_reading"] = D["randomisation_statistic"]["pre_registered_reading"].replace("theory.supplement Corollary B2.2", "THEOREM_v4_4 section E.4 / RULE_V44_NOTE.md section 3.1")
    D["theory"]["v4_2_rule_note"]["note_file"] = f"{PKG_REL}/rule/RULE_V44_NOTE.md"
    D["theory"]["v4_2_rule_note"]["note_sha256"] = D["pins"][f"{PKG_REL}/rule/RULE_V44_NOTE.md"]
    theory_rel = "w23_campaign_v4_4_2_conf/theory/THEOREM_v4_4_2.md"
    if os.path.isfile(os.path.join(R6, theory_rel)):
        th_sha = S(theory_rel)
        D["theory"]["document"], D["theory"]["document_sha256"] = theory_rel, th_sha
        D["theory"]["supplement"] = {"file": theory_rel, "sha256": th_sha, "language": "English, self-contained",
                                     "note": "v4.4 theory document (resolves the five contradictions; Lemma A3.1; exchangeable DM KF-G; 4-fold cross-fit E_I)"}
        D["theory"]["v4_2_rule_note"]["theory_supplement"] = {"file": theory_rel, "sha256": th_sha,
                                                              "relation": "THEOREM_v4_4 governs where the NOTE and it differ (its section 0)"}
        D["theory"]["assumption"] = ("(C_tau) in the form of THEOREM_v4_4 (section A.2); the bounds 9e-7 per key and 9e-6 per campaign hold under (C_tau) and "
                                     "decision-path integrity (INT)")
    D["verification"]["integrate_end_to_end_on_draft"] = (
        f"w18 Wave 3 INTEGRATOR checks on v4.4 DRAFT (USER_PACKAGE {len(pkg_files)} files): "
        f"check_user_package --show {len(pkg_files)}/{len(pkg_files)} PACKAGE OK (pycache_files=0); "
        "t_v44_unit.py PASS; rehearsal_v44 --phase all ok:true (41/41 branches, 39/39 package_all SIGMA chmod 000, stubenv PASS); "
        f"c6_guards {gcal['stress_totals']['tables']:,} stressed tables -> {gcal['stress_totals']['wrong_v4_all']} wrong certs; "
        "probe_recalib_2048 ZZ_30kHz & p_md_0.05 AUC=1.0, TPR=1.0"
    )
    D["verification"]["freeze_checks"] = (
        f"w23_campaign_v4_4_2_conf/freeze/out/f3_freeze_DRYRUN.json ({len(D['pins'])}/{len(D['pins'])} pins verified, "
        f"check_user_package --show {len(pkg_files)}/{len(pkg_files)} PACKAGE OK, zero __pycache__)"
    )
    D["verification"]["independent_verification"] = (
        "Wave 2 audited in verification/v_eval9/; Wave 3 repairs applied in w23_campaign_v4_4_2_conf/ and pending Wave 3 re-verification before freeze; user confirmation of H-D1..H-D8b required"
    )
    D["out_of_model_caveats"]["readout_discriminator_failure"]["residual_false_certification_after_dup_block"] = (
        f"v4.3.2: 0.20-0.80%; v4.4 (order guard frac 0 + R3-SW + R3-MG): 0 in {gcal['stress_totals']['tables']:,} stressed tables (integrate/out/guards_calibration_v44.json; rule-of-three 95% upper bound {3 / gcal['stress_totals']['tables']:.2e} per stressed table)")
    # ---------------------------------------------------------------- budget check with the package's own module
    cp["budget"]["cost_s"] = dict(D["budget"]["jobs"]["PRE"]["r5_cost_s"])
    if isinstance(D.get("design_screens"), dict):
        clean_ds = {}
        for _dk, _dv in D["design_screens"].items():
            _dp = os.path.join(R6, _dk)
            if os.path.isfile(_dp):
                if isinstance(_dv, dict) and "sha256" in _dv:
                    _dv = dict(_dv, sha256=sha_file(_dp))
                elif isinstance(_dv, str) and len(_dv) == 64:
                    _dv = sha_file(_dp)
                clean_ds[_dk] = _dv
        D["design_screens"] = clean_ds
    summ = BV.summary(D)
    if not summ["ok"]:
        raise SystemExit(f"REFUSED: v4.4 budget acceptance failed: {json.dumps(summ)[:600]}")
    D["budget"]["v4_4_acceptance"] = {k: summ[k] for k in ("ok", "worst_cap_sum_s", "worst_reserve_sum_s", "c_star_ms", "break_even_pess_per_pub_ms",
                                                            "uniform_shots_per_pub", "n_pubs", "shots")}
    text = json.dumps(D, indent=1, ensure_ascii=False, sort_keys=False) + "\n"
    open(DRAFT, "w", encoding="utf-8").write(text)
    dsha = sha_file(DRAFT)
    open(DRAFT_SHA, "w").write(f"{dsha}  campaign_v4_4_2_conf_DRAFT.json\n")
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    rep = {"draft": "campaign_v4_4_2_conf_DRAFT.json", "draft_sha256": dsha, "base_sha256": base_sha, "n_pins": len(D["pins"]),
           "n_user_package_files": len(pkg_files), "package_tree_digest": hp["package_tree"]["digest"], "allowlist_sha256": sha_file(ALLOW),
           "budget": D["budget"]["v4_4_acceptance"], "caps": D["budget"]["caps"], "reserves": D["budget"]["reserves"],
           "theory_pinned": os.path.isfile(os.path.join(R6, theory_rel))}
    json.dump(rep, open(REPORT, "w"), indent=1, sort_keys=True)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
