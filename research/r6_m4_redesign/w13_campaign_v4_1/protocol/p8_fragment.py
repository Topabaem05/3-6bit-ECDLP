"""p8_fragment.py -- draft campaign_v4_1 FRAGMENT (protocol part) for the freeze step (simulation only).

Writes
  campaign_v4_1_protocol_fragment.json   the protocol part of v4.1 (H-D6 items 1-3 + caps / budget): new blocks, blocks
                                          to replace, pins to add.  Items (4) hardware-package fixes / hardened ISA
                                          audit and (5) THEOREM_v4 corrections are OTHER parts (listed, not filled).
  analyst_allowlist_v4_1_DRAFT.json      the v4.1 analyst allow-list (rev-1 members + kfg_v41.py + analyst_v41.py)
  referee_sealed/pub_order_seed_DRAFT.json  draft secret seed for the Job B order (SIMULATION ONLY; directory is
                                          git-ignored; the freeze step must draw a new seed into the real sealed map)
  out/test_campaign_v4_1_SIMULATION_ONLY.json  rev 1 merged with the fragment, used ONLY by p5_chain.py
Run: python -I -B p8_fragment.py [--with-screens]
"""
import copy
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v41lib as V  # noqa: E402
import kfg_v41 as KG  # noqa: E402
import pub_order_v41 as PO  # noqa: E402

REL = "w13_campaign_v4_1/protocol"
SEALED = os.path.join(HERE, "referee_sealed")
SEED_FILE = os.path.join(SEALED, "pub_order_seed_DRAFT.json")
CODE = ["kfg_v41.py", "analyst_v41.py", "pub_order_v41.py", "operator_v41.py", "referee_v41.py", "prejob_v41.py"]
SCREENS = ["out/p0_selftest.json", "out/p1_prejob.json", "out/p2_kfg_honest.json", "out/p3_oc.json",
           "out/p4_stress.json", "out/p5_chain.json", "out/p6_budget.json"]


def sha(rel):
    return V.sha256_file(os.path.join(HERE, rel))


def draft_seed(regB):
    os.makedirs(SEALED, exist_ok=True)
    gi = os.path.join(SEALED, ".gitignore")
    if not os.path.exists(gi) or open(gi).read().strip() != "*":
        with open(gi, "w") as fh:
            fh.write("*\n")
    if os.path.exists(SEED_FILE):
        s = V.loadj(SEED_FILE)
        if s["registered_ids_sha256"] != PO.ids_digest(regB):
            raise RuntimeError("draft seed was drawn for another Job B list")
        return s
    seed = PO.new_seed()
    s = dict(format=PO.FORMAT, status="DRAFT, SIMULATION ONLY -- never use for hardware; the freeze step draws a new "
                                      "seed into the real sealed map (outside the repository)",
             job="B", seed=seed, commitment_sha256=PO.commitment(seed, regB), registered_ids_sha256=PO.ids_digest(regB))
    V.dumpj(s, SEED_FILE)
    os.chmod(SEED_FILE, 0o600)
    return s


def build(with_screens=False):
    c, csha = V.WS.load_campaign()
    regB = [p["id"] for p in c["jobs"][1]["pubs"]]
    seed = draft_seed(regB)
    thr = V.loadj(os.path.join(V.OUT, "p1_prejob_thresholds.json"))
    bud = V.loadj(os.path.join(V.OUT, "p6_budget.json"))
    code_sha = {f: sha(f) for f in CODE}
    circ = thr["circuits"]
    # ------------------------------------------------------------------ analyst allow-list v4.1 (draft)
    al = V.loadj(os.path.join(V.W11, "analyst_allowlist_v4.json"))
    al = copy.deepcopy(al)
    al["title"] = "R6 campaign v4.1 analyst allow-list (DRAFT, w13 PART protocol)"
    al["rule"] = ("The analyst receives ONLY these files, copied into an empty directory, and runs "
                  "analyst_v41.analyze_v41() with python -I -B (standard library + numpy).  analyst_v41 runs the pinned "
                  "rev-1 analyst.analyze() unchanged and adds KF-G on the KF tables.  No sealed map, no circuit file, no "
                  "noise model, no law file, no pre-job file, no submission record, no other repository file.")
    al["fixed_members"] = al["fixed_members"] + [
        dict(file="kfg_v41.py", source=f"{REL}/kfg_v41.py", sha256=code_sha["kfg_v41.py"], kind="code"),
        dict(file="analyst_v41.py", source=f"{REL}/analyst_v41.py", sha256=code_sha["analyst_v41.py"], kind="code")]
    al["per_campaign_members"] = [dict(file="campaign_v4_1.json", sha256="published before any data (freeze step)"),
                                  dict(file="shots_A.json", sha256="per-PUB cells_sha256 inside; file sha256 published "
                                                                   "by the operator"),
                                  dict(file="shots_B.json", sha256="exported in the REGISTERED order after the operator "
                                                                   "re-ordered the results by metadata ID")]
    al["outputs"] = ("out_dir/decode_<job>.json (rev-1 format) and out_dir/kfg_<job>.json; publish both commitment_sha256 "
                     "before the referee opens the sealed map")
    alp = os.path.join(HERE, "analyst_allowlist_v4_1_DRAFT.json")
    V.dumpj(al, alp)
    al_sha = V.sha256_file(alp)
    # ------------------------------------------------------------------ blocks
    kf_g = dict(
        enabled=True, decision="H-D6 item 1", name="KF-G",
        statistic=("universal-inference independence e-value with a general alternative fitted on D0 only: "
                   "Qhat_l = l Emp + (1 - l) Prod, Emp = (c0 + 1/2)/(n0 + 128), Prod = add-1/2 smoothed D0 marginal "
                   "product (+1/2 per cell, n0 + 8); E = mean_l prod_{D1} Qhat_l(x) / prod_{D1} pa_hat(u) pb_hat(v) "
                   "with the D1 marginal MLEs"),
        lambdas=list(KG.LAMBDAS), split=[KG.SPLIT_NUM, KG.SPLIT_DEN],
        split_rule="BitArray row index t, (t mod 8) < 2 -> D0 (identical to rule S v3; checked at run time)",
        alpha_KF=KG.ALPHA_KF, threshold_log_E=KG.threshold(), alarm="log E >= ln(1/alpha_KF)",
        applies_to={"A": "KF PUB of Job A: alarm -> gate STOP (reason KF_G_ALARM)",
                    "B": "KF replica of Job B: alarm -> Job B INVALID (reason KF_REPLICA_KF_G_ALARM)"},
        blocking_only=True,
        fail_closed=["KF table not analysed / job incomplete -> alarm", "KF-G file missing -> STOP / INVALID",
                     "KF-G file commitment, campaign sha256, decode commitment, shot-file sha256 or module sha256 "
                     "inconsistent -> STOP / INVALID",
                     "referee recomputation from the shot file differs (|d log E| > 1e-9 or alarm differs) -> STOP / "
                     "INVALID",
                     "the referee reads the decode and KF-G commitments from the PUBLIC record (not from the analyst's "
                     "files); a missing public record or a different commitment -> STOP / INVALID"],
        module_file=f"{REL}/kfg_v41.py", module_sha256=code_sha["kfg_v41.py"],
        wrapper_file=f"{REL}/analyst_v41.py", wrapper_sha256=code_sha["analyst_v41.py"],
        outputs="kfg_<job>.json per job with commitment_sha256 = sha256(canonical core) bound to the rev-1 decode "
                "commitment; published before the referee opens the sealed map",
        validity=("blocking only: THEOREM_v4 proposition 2 (monotonicity) -> the per-key bound 9e-7 is unchanged.  "
                  "P(false STOP) <= alpha_KF holds exactly only for an i.i.d. product KF law; the delivered noisy KF law "
                  "is not exactly a product law, so the honest false-STOP rate is a Monte Carlo statement "
                  "(out/p2_kfg_honest.json, out/p3_oc.json)"),
        cost="0 QPU s (re-uses the KF tables of Job A and Job B)")
    job_b_pub_order = dict(
        enabled=True, decision="H-D6 item 2", job="B",
        registered_order="the Job B PUB list of this registration, as listed (canonical order; the analyst and the "
                         "pinned exporter keep using it)",
        registered_ids_sha256=PO.ids_digest(regB),
        algorithm=("Fisher-Yates over the registered ID list with unbiased integers from HMAC-SHA256(seed, "
                   "DOMAIN|draw|i|counter) (rejection sampling on 64-bit words); DOMAIN = "
                   + PO.DOMAIN.decode() + "; commitment = sha256(DOMAIN|commit|sha256(json IDs)|seed)"),
        commitment_sha256=seed["commitment_sha256"],
        commitment_status="DRAFT (simulation seed in referee_sealed/, git-ignored): the freeze step MUST draw a new "
                          "256-bit seed with pub_order_v41.new_seed() into the real sealed map (block 'pub_order': "
                          "{seed, commitment_sha256}) outside the repository and write its commitment here",
        seed_location="sealed map, block pub_order (referee only); released to the operator only after the Job A gate "
                      "says RUN_B and before Job B is submitted",
        module_file=f"{REL}/pub_order_v41.py", module_sha256=code_sha["pub_order_v41.py"],
        operator_module_file=f"{REL}/operator_v41.py", operator_module_sha256=code_sha["operator_v41.py"],
        operator_rule=["submit the Job B PUBs in derive_order(seed, registered IDs) (operator_v41.submission_pubs on "
                       "the pinned prepare_pubs; circuit metadata {id} on every PUB)",
                       "re-order the returned results to the registered order BY METADATA ID "
                       "(operator_v41.reorder_to_registered; refuses a missing or mismatched metadata id) and export with "
                       "the pinned export_shots(..., campaign_path=registration, require_metadata_id=True)",
                       "write and publish the submission record (operator_v41.submission_record: submitted order, "
                       "returned metadata order, IBM job id) with the shot files"],
        referee_rule="after the sealed map is opened: pub_order_v41.verify(seed, commitment, registered IDs, submitted, "
                     "returned); any failure, a missing record or a missing seal -> Job B INVALID (blocking only)",
        job_A="unchanged (registered order; Job A has no targets)",
        validity=("blocking only; the order is a uniformly random permutation fixed before any data and independent of "
                  "the keys, so every per-target bound that holds for a fixed order holds conditionally on the drawn "
                  "order and therefore unconditionally"),
        cost="0 QPU s")
    rules = {}
    reason = {"S_leak": "P2_LEAKAGE", "S_q0": "P3_NONQND_Q0", "S_q1": "P4_NONQND_Q1"}
    for r, v in thr["thresholds"].items():
        rules[r] = dict(circuit=v["circuit"], definition=v["definition"], count_threshold=v["count_threshold"],
                        denominator=v["denominator"], rate_threshold=v["rate_threshold"], protects=v["rule"],
                        reason=reason[r])
    calibration_prejob = dict(
        enabled=True, decision="H-D6 item 3", job_name="PRE", outside_campaign=True,
        pubs=[dict(id=k, role="prejob", shots=v["shots"], circuit=f"{REL}/{v['file']}", sha256=v["sha256"],
                   expected_cell=v["expected_cell"]) for k, v in circ.items()],
        purpose=("measure, on the day and on the campaign placement, the key-free mechanisms that the delivered KF "
                 "cannot see (CZ leakage of the control, non-QND flips; crosstalk reported) and do not start when they "
                 "are outside the region where class (ii) was verified in simulation (kf_gap/physics: pL_cz <= 1e-3 "
                 "base leakage model, non-QND q0 <= 1 %, q1 <= 2 %, all nine SPEC settings)"),
        placement=("same backend, same physical qubits as the campaign's T5 placement: KF0 on the five T5 qubits "
                   "(control $3 -> chosen control), CALZ/CALT/CALZXT on the control, CALZXT's x gates on the control's "
                   "three T5 register neighbours; transpile with optimization_level 0 or 1, qubits_initially_zero=False; "
                   "KF0 must keep 330 CZ"),
        sampler_options="as the campaign: no twirling, no dynamical decoupling, no other error mitigation, "
                        "init_qubits=True, default rep_delay recorded, shots exactly 2,048 per PUB, one IBM job",
        timing="same day; after the probes; Job A submitted within 2 h of the pre-job verdict, else the verdict expires "
               "(repeat the pre-job only if the allowance rule below still holds, else no campaign)",
        export="pinned export_shots(result, ids, shots_PRE.json, 'PRE', campaign_path=None, require_metadata_id=True)",
        rules=rules,
        sanity="P1: the modal cell of every pre-job PUB must equal expected_cell (KF0 (0,0) -> 0; CALT -> 85)",
        integrity="P0: exactly the four registered IDs in the registered order, 2,048 shots each, metadata ids verified",
        calibration_point=dict(corner=thr["corner"], alpha_pre_per_rule=thr["alpha_pre"],
                               rule="count_threshold = max over the 9 SPEC settings of the (1 - alpha_pre) quantile of "
                                    "the exact 2,048-shot count distribution at the corner (pL_cz 1e-3 base leakage "
                                    "model, q0 1 %, q1 2 %) on top of the setting's dmsim noise",
                               model_dependence="thresholds are model values (kf_gap/physics PhysBranchDM, assumed "
                                                "magnitudes); hardware baselines can differ"),
        budget=dict(cap_s=thr["budget"]["cap_s"], overrun_margin_s=5.0, cost_s=thr["budget"]["cost_s"],
                    remaining_needed_before_prejob_s=bud["allowance"]["total_without_probes_s"],
                    remaining_needed_after_prejob_s=bud["caps"]["A"] + bud["caps"]["B"] + 10,
                    counted="against the 600 s / 28-day allowance, NOT against the campaign's 480 s hard budget"),
        consequence=("DO_NOT_START (no campaign, no conclusion) on any failed rule; START only permits Job A under the "
                     "registered procedure.  The pre-job never raises a cap, never unblocks a gate and never changes a "
                     "campaign job.  No target data exist when it runs, so validity is unaffected"),
        reasons_do_not_start=["P0_* integrity", "P1_MODAL_CELL_MISMATCH", "P2_LEAKAGE", "P3_NONQND_Q0", "P4_NONQND_Q1",
                              "P5_CAP_NOT_HONOURED", "P5_USAGE_WINDOW", "P5_USAGE_NOT_REPORTED / MALFORMED / "
                              "REMAINING_NOT_GIVEN"],
        report_only=["CALZ / CALT error rate and carry", "CALT isolated errors at the 1-positions (q0 cross-check)",
                     "CALT sticky triples (measurement leakage)", "CALZXT - CALZ error rate (crosstalk kappa)",
                     "KF0 c_ab = P(cb0 = 1 | ca3 = 1)"],
        publication="shots_PRE.json sha256, the verdict file and the report-only values are published before Job A",
        repeat_policy="a DO_NOT_START may be followed by a new pre-job on another day or placement (no target data "
                      "exist, so this is not optional stopping on target data); every attempt is published",
        module_file=f"{REL}/prejob_v41.py", module_sha256=code_sha["prejob_v41.py"],
        audit_hook="item (4), other part: the hardened ISA audit must also cover the pre-job circuits (KF0 as a "
                   "KF-type circuit with ideal point mass at (0,0) and 330 CZ; CALZ/CALT/CALZXT as CAL-type circuits "
                   "with the expected cells above)")
    gate = copy.deepcopy(c["gate"])
    gate["rules"] = gate["rules"] + ["STOP if KF-G alarms on the Job A KF table (log E >= ln 1e3) or the KF-G file is "
                                     "missing / inconsistent / not reproduced by the referee (kf_g block)"]
    gate["code"] = (f"{REL}/referee_v41.py: gate_decision_v41 (wraps the pinned w10_tools/referee/referee.py "
                    "gate_decision; only adds STOP conditions)")
    jbv = copy.deepcopy(c["job_b_validity"])
    jbv["rules"] = jbv["rules"] + ["INVALID if KF-G alarms on the KF replica or its KF-G file is missing / inconsistent "
                                   "/ not reproduced (kf_g block)",
                                   "INVALID if the Job B PUB order does not verify against the sealed seed and the "
                                   "registered commitment, or the submission record / seal is missing "
                                   "(job_b_pub_order block)"]
    jbv["code"] = (f"{REL}/referee_v41.py: job_b_validity_v41 / campaign_referee_v41 (wraps the pinned "
                   "w11_campaign_v4/referee_v4.py; only adds INVALID conditions)")
    oc = copy.deepcopy(c["outcome_table"])
    oc["campaign"]["no-conclusion"] = (oc["campaign"]["no-conclusion"] + ", pre-job DO_NOT_START, KF-G STOP, Job B "
                                       "invalidated by KF-G or by a PUB-order mismatch")
    oc["code"] = f"{REL}/referee_v41.py: campaign_referee_v41"
    budget = copy.deepcopy(c["budget"])
    budget["v4_1_caps"] = dict(rule=budget["caps_rule"], c_star_ms=bud["c_star_ms"], caps=bud["caps"],
                               caps_equal_rev1=bud["caps_equal_rev1"], paths=bud["paths"],
                               hard_budget_ok=bud["hard_budget_ok"],
                               note="v4.1 adds no PUB and no shot to A or B: caps 133 / 336 s (sum 469 s), unchanged")
    budget["allowance_600s"] = dict(bud["allowance"], rules=bud["rules"])
    budget["usage_window"] = ("before the pre-job: the remaining Open Plan usage in the rolling 28-day window must be "
                              f">= {bud['allowance']['total_without_probes_s']:.0f} s (pre-job cap 30 + campaign caps "
                              "469 + 10), else do not start; before A: >= 479 s (rev 1 rule)")
    proc = list(c["operator_procedure"])
    proc[5] = ("Analyst: empty directory with the v4.1 allow-list files only; python -I -B; "
               "analyst_v41.analyze_v41(); publish every decode commitment_sha256 AND every KF-G commitment_sha256 "
               "before the referee opens the sealed map.")
    proc[6] = ("Referee: gate_decision_v41 after A (rev-1 gate + KF-G recheck), job_b_validity_v41 + referee_targets "
               "after B (rev-1 strict validity + KF-G replica + PUB-order verification); never re-analyse target data "
               "outside this registration.")
    proc = ["PRE-JOB (before A, outside the campaign): run the calibration pre-job (calibration_prejob block) on the "
            "campaign placement; evaluate it with prejob_v41.evaluate; DO_NOT_START ends the attempt (no campaign)."] + \
        proc + ["JOB B ORDER: after RUN_B the referee releases the sealed order seed; the operator submits Job B in "
                "pub_order_v41.derive_order(seed, registered IDs), re-orders the results by metadata ID "
                "(operator_v41.reorder_to_registered), exports in the registered order and publishes the submission "
                "record."]
    pins_add = {f"{REL}/{f}": code_sha[f] for f in CODE}
    pins_add.update({f"{REL}/{v['file']}": v["sha256"] for v in circ.values()})
    pins_add[f"{REL}/analyst_allowlist_v4_1_DRAFT.json"] = al_sha
    analyst = copy.deepcopy(c["analyst"])
    analyst.update(entry_point="analyst_v41.py (analyze_v41)", entry_point_sha256=code_sha["analyst_v41.py"],
                   allowlist_file="analyst_allowlist_v4_1.json", allowlist_sha256=al_sha,
                   allowlist_note="draft file analyst_allowlist_v4_1_DRAFT.json; module_sha256 (analyst.py) and "
                                  "analyst_view_sha256 are unchanged from rev 1")
    theory = copy.deepcopy(c["theory"])
    theory["v4_1_protocol_note"] = (
        "KF-G (Job A STOP, Job B INVALID), the PUB-order check (Job B INVALID) and the pre-job (DO_NOT_START before any "
        "target data) only block; by THEOREM_v4 proposition 2 (monotonicity; the pre-job records are part of F_0) the "
        "per-key bound 9e-7 and the campaign bound 9e-6 of rev 1 are unchanged.  The wording fixes of proposition 2 "
        "(delivered KF law delta(u=0) x F16(1/32 - v/16)) are item (5), another part.")
    amendment = dict(format="r6-campaign-v4-amendment/1", id="v4.1",
                     frames=dict(enabled=False),
                     note="frame consistency F-C NOT adopted (H-D6); hook kept, disabled (amendment_config() -> None)")
    frag = dict(
        format="r6-campaign-v4.1-fragment/1", part="protocol (H-D6 items 1-3, caps and hard budget)",
        status="DRAFT for the freeze step; simulation only; nothing was submitted to IBM",
        created="2026-12-07", producer=f"{REL}/p8_fragment.py",
        base_registration=dict(file="w11_campaign_v4/campaign_v4.json", revision=c["revision"], sha256=csha),
        decision="MILESTONE_H H-D6 (auto-approved 2026-12-07)",
        suggested_revision_fields=dict(revision="v4.1", title=c["title"] + " + KF-G, Job B PUB-order randomisation, "
                                                                           "calibration pre-job (v4.1)"),
        new_blocks=dict(kf_g=kf_g, job_b_pub_order=job_b_pub_order, calibration_prejob=calibration_prejob,
                        amendment=amendment),
        replace_blocks=dict(gate=gate, job_b_validity=jbv, outcome_table=oc, budget=budget, operator_procedure=proc,
                            analyst=analyst, theory=theory),
        pins_add=pins_add,
        unchanged=["design", "registers", "rule (rule S v3, prereg v3)", "order_guard", "calibration (CALA..CALD)",
                   "kat_key_set", "N_T", "jobs (PUB lists, shots, caps 133 / 336)", "paths", "second_attempt",
                   "probes", "constants", "analyst.py / analyst_view.json / rule files"],
        not_in_this_fragment={
            "item_4": "five hardware-package fixes (w12_hw_package/check/RESULTS.md section 3) and the hardened ISA audit "
                      "(KF, CAL, placement; w12_hw_package/audit_tests) made mandatory -- other part; the audit must "
                      "also cover the pre-job circuits (calibration_prejob.audit_hook)",
            "item_5": "THEOREM_v4 proposition 2 KF-law wording and the other V-proof2 wording issues -- other part"},
        freeze_instructions=[
            "draw a NEW Job B order seed (pub_order_v41.new_seed) into the real sealed map outside the repository; "
            "write its commitment into job_b_pub_order.commitment_sha256 (the draft commitment here must not be used)",
            "rename analyst_allowlist_v4_1_DRAFT.json -> analyst_allowlist_v4_1.json (sha256 unchanged) or re-pin",
            "merge new_blocks / replace_blocks / pins_add into the registration, add items (4) and (5), recompute the "
            "registration sha256 and publish it before any data",
            "re-run the v4.1 verification (H1-H6, H8) on the frozen file"])
    if with_screens:
        frag["design_screens"] = {f"{REL}/{p}": sha(p) for p in SCREENS if os.path.exists(os.path.join(HERE, p))}
        frag["design_screens_note"] = ("simulation evidence of this part (no target data exist): p0 self-tests, p1 "
                                       "pre-job thresholds and power, p2 KF-G honest false STOP (9 settings), p3 "
                                       "end-to-end OC, p4 stress families, p5 tool-chain identity, p6 budget")
    fp = os.path.join(HERE, "campaign_v4_1_protocol_fragment.json")
    V.dumpj(frag, fp)
    # ------------------------------------------------------------------ simulation-only merged registration
    test = copy.deepcopy(c)
    test.update(frag["new_blocks"])
    test.update(frag["replace_blocks"])
    test["pins"] = dict(c["pins"], **pins_add)
    test["revision_note"] = "SIMULATION-ONLY merge of rev 1 with the w13 protocol fragment (for p5_chain.py); NOT a registration"
    tp = os.path.join(V.OUT, "test_campaign_v4_1_SIMULATION_ONLY.json")
    with open(tp, "w") as fh:
        json.dump(test, fh, indent=1)
    return dict(fragment=fp, fragment_sha256=V.sha256_file(fp), test_campaign=tp, test_campaign_sha256=V.sha256_file(tp),
                code_sha=code_sha, allowlist_sha256=al_sha, commitment=seed["commitment_sha256"])


if __name__ == "__main__":
    r = build("--with-screens" in sys.argv)
    print(json.dumps(r, indent=1))
