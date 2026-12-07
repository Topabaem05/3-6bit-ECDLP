"""r8_fragment.py -- w14 / PART rule: draft registration fragment for campaign v4.2 (decision H-D7 item 3, rule part).

Writes campaign_v4_2_rule_fragment.json (DRAFT for the freeze step; simulation only).  Reads only files of this part
and the v4.1 registration (sha256 checked).  No sealed file is read.
Run: python -I -B r8_fragment.py
"""
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.dirname(os.path.dirname(HERE))
REL = "w14_campaign_v4_2/rule"
REG41 = os.path.join(R6, "w13_campaign_v4_1", "campaign_v4_1.json")
REG41_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main():
    assert sha(REG41) == REG41_SHA
    c41 = json.load(open(REG41))
    mod = os.path.join(HERE, "rule_v42_extras.py")
    note = os.path.join(HERE, "RULE_V42_NOTE.md")
    r1 = json.load(open(os.path.join(HERE, "out", "r1_selftest.json")))
    assert r1["all_ok"] and r1["module_sha256"] == sha(mod), "self-test must pass on the current module"
    screens = ["out/r1_selftest.json", "out/r2_honest.json", "out/r2_stress.json"]
    for s in screens:
        assert os.path.exists(os.path.join(HERE, s)), s
    old_ot = c41["outcome_table"]
    frag = dict(
        format="r6-campaign-v4.2-fragment/1",
        part="rule (H-D7 item 3: duplicate-key block + pre-registered randomisation statistic)",
        status="DRAFT for the freeze step; simulation only; nothing was submitted to IBM; not reviewed by a person",
        created="2026-12-07",
        producer=f"{REL}/r8_fragment.py",
        base_registration=dict(file="w13_campaign_v4_1/campaign_v4_1.json", revision=c41.get("revision"),
                               amendment_revision=c41.get("amendment_revision"), sha256=REG41_SHA),
        decision="MILESTONE_H H-D7 item (3) (auto-approved 2026-12-07)",
        new_blocks=dict(
            duplicate_key_block=dict(
                enabled=True,
                decision="H-D7 item 3",
                applies_to="the TARGET PUBs of Job B, only when job_b_validity (v4.1 rules, unchanged) says VALID",
                input="per target ID: the certified key of the pinned analyst's decode_B.json (status ANALYZED and "
                      "certified = rule S v3 after the order guard and the incomplete-job rule), else not certified "
                      "(rule_v42_extras.certified_keys_from_decode)",
                rule="if two or more target IDs are certified with the same key, NONE of them is certified "
                     "(status BLOCKED_DUPLICATE); every other certification is kept unchanged",
                reason="the sealed assignment sigma (target ID -> key) is a bijection, so two targets certified with "
                       "the same key cannot both be correct: at least g - 1 of a group of g are false",
                uses_sealed_map=False,
                timing="computed by the referee from the published decode_B.json BEFORE the sealed map is opened; the "
                       "blocked target IDs and the duplicate keys are published with the decode commitment (anyone "
                       "can recompute them)",
                reporting="per-target status BLOCKED_DUPLICATE; campaign flag DUPLICATE_KEY with the number of "
                          "blocked targets; after unsealing also the numbers of false and correct certifications "
                          "removed (a duplicate is direct evidence that the v4.1 path produced >= 1 false key decision "
                          "and must be disclosed in every report of the campaign)",
                code=f"{REL}/rule_v42_extras.py: dup_key_block (referee call: target_statuses_v42)",
                module_sha256=sha(mod),
                validity="blocking only: for every target and every outcome, the v4.2 false-certification event is a "
                         "subset of the v4.1 event, so the per-key bound max(alpha2, 9 alpha1) = 9e-7 and the campaign "
                         "bound 9e-6 (THEOREM_v4, under C_tau) are unchanged; the success event (10 correct) is "
                         "identical under v4.1 and v4.2; decisions are identical whenever no duplicate occurs "
                         "(RULE_V42_NOTE.md section 2)",
                stricter_variant_not_registered="'any duplicate -> Job B no-conclusion' was simulated for information "
                                                "only (r2 outputs, key v42_strict_variant_not_registered)"),
            randomisation_statistic=dict(
                enabled=True,
                decision="H-D7 item 3",
                statistic="M = number of target IDs whose certified key (AFTER duplicate_key_block) equals the sealed "
                          "key",
                p_value="p = #{tau in Bij(target IDs -> keys 1..10) : M(tau) >= M_obs} / 10!, the certification held "
                        "fixed; exact integer count",
                computation="rule_v42_extras.perm_pvalue: rook polynomial (r_j = e_j of the key multiplicities, "
                            "inclusion-exclusion) and Ryser permanent of A(x) must agree and sum to 10!, else the "
                            "statistic is reported as NOT COMPUTED (error; no claim); the self-test also checks full "
                            "enumeration of the 10! bijections for all 139 multiplicity classes",
                computed_by="referee, after the sealed map is opened, for EVERY valid Job B (success, partial, "
                            "failure-false-certification, valid with no certification); not computed for gate STOP, "
                            "invalid, cut or refused jobs",
                output="M_obs, number certified r, key multiplicities, null counts N_0..N_10, tail count, p as an "
                       "exact fraction and as a float",
                null_hypothesis="H0: conditional on the non-target sealed information S0, the joint law of ALL "
                                "campaign data does not depend on sigma",
                design_assumption="(R): conditional on S0, sigma is uniform over the 10! bijections (registered "
                                  "derivation rule of the re-blinding tool, H-D7 item 4); (P): the certification is a "
                                  "function of the data and S0 only (pinned analyst, gate, validity and "
                                  "duplicate_key_block never read sigma)",
                guarantee="P(p <= alpha | S0, reported) <= alpha for every alpha (exact at attainable levels); no "
                          "class (i)/(ii) assumption, no noise model; 10/10 correct -> p = 1/10! = 2.7557e-7",
                pre_registered_reading="joint claim at level 1e-6: 'the certified keys depend on the sealed "
                                       "assignment' iff p <= 1e-6; with 10 targets this holds iff no certification is "
                                       "false and at least 8 are certified (a single false certification forces "
                                       "p >= 10/10! = 2.76e-6)",
                decision_use="report only: p does not change the gate, the validity or the outcome table",
                does_not_cover=[
                    "per-key claims: under key-dependent signal plus key-independent dependence H0 is false; p can "
                    "be small while the family's false-certification rate is large; per-key error control remains "
                    "THEOREM_v4 (C_tau) plus duplicate_key_block",
                    "a non-uniform sigma (derivation not as registered, chosen by a person, correlated with ID order) "
                    "or a leaked sigma (anyone who shapes the data or the decision path knows sigma; for r = 11 the "
                    "key is classically computable from each circuit's constants): the null law is then wrong",
                    "rejection of H0 means 'the data depend on sigma', not 'the quantum computation is correct': "
                    "key-dependent classical artefacts (transpilation, depth, noise that differs by circuit) also "
                    "make the data depend on sigma",
                    "more than one analysed Job B under the same sigma: only the single dataset fixed by the "
                    "registered retry rule (H-D7 item 1) may be used, or a new sigma (re-blind) is required",
                    "KAT, KF and canary results (not part of M)"],
                requires_from_other_parts=dict(
                    item_4_reblind="sigma drawn uniformly (OS CSPRNG or registered HMAC derivation with unbiased "
                                   "integers), independently of the KAT key assignment and the Job B order seed; "
                                   "sealed outside the repository; the derivation rule pinned in the registration",
                    item_1_referee="call target_statuses_v42 after job_b_validity_v41 (VALID) and before the outcome; "
                                   "publish the duplicate block before unsealing; never let a rule that reads sigma "
                                   "decide whether a Job B is reported",
                    item_1_retry="state which Job B dataset counts if a job is retried or submitted twice (a rule that "
                                 "does not look at target results)"),
                code=f"{REL}/rule_v42_extras.py: perm_pvalue (referee call: target_statuses_v42)",
                module_sha256=sha(mod))),
        replace_blocks=dict(
            outcome_table=dict(
                per_target=old_ot["per_target"] + [
                    "BLOCKED_DUPLICATE (certified by v4.1 with a key that another target was also certified with; "
                    "no claim; duplicate_key_block)"],
                campaign=dict(
                    success="Job B valid, all 10 targets CERTIFIED_CORRECT after duplicate_key_block, no false "
                            "certification (identical to v4.1 success)",
                    **{"failure-false-certification": "Job B valid and >= 1 FALSE_CERTIFICATION after "
                                                      "duplicate_key_block (also report the others as unconfirmed)"},
                    partial="Job B valid, 1-9 CERTIFIED_CORRECT after duplicate_key_block, none false (per-key "
                            "results only)",
                    **{"no-conclusion": old_ot["campaign"]["no-conclusion"] +
                       ", valid job with no certification left after duplicate_key_block"}),
                flags=dict(DUPLICATE_KEY="set when duplicate_key_block blocked >= 1 target; reported with every "
                                         "outcome, with the number of blocked targets and (after unsealing) the "
                                         "numbers of false / correct certifications removed"),
                randomisation_line="every valid Job B: M, r and the exact randomisation p-value "
                                   "(randomisation_statistic) as a second, design-based line of the claim",
                code=f"{REL}/rule_v42_extras.py: target_statuses_v42 (wrapped by the v4.2 referee of H-D7 item 1)")),
        theory_note=dict(
            per_key_bound=9e-07, campaign_bound=9e-06,
            statement="unchanged by H-D7 item 3: duplicate_key_block only removes certifications; the randomisation "
                      "statistic decides nothing",
            note_file=f"{REL}/RULE_V42_NOTE.md", note_sha256=sha(note),
            scope="the note covers only the blocking lemma and the randomisation p-value of this part; it is not "
                  "the theory document awaited under theory.item_5 of v4.1 and does not restate it"),
        pins_add={f"{REL}/rule_v42_extras.py": sha(mod), f"{REL}/RULE_V42_NOTE.md": sha(note)},
        unchanged=["gate", "job_b_validity", "rule (rule S v3, prereg v3)", "analyst", "jobs", "budget",
                   "kf_g", "job_b_pub_order", "calibration_prejob", "theory per-key bound"],
        not_in_this_fragment=["H-D7 items 1, 2, 4, 5 (other parts)", "theory.item_5 (awaits the user)"],
        freeze_instructions=[
            "merge new_blocks and replace_blocks into the v4.2 registration and add pins_add; re-run r1_selftest.py "
            "on the frozen copy of rule_v42_extras.py (module sha256 must match)",
            "the v4.2 referee (item 1) must call rule_v42_extras.target_statuses_v42 on the certified keys of a VALID "
            "Job B and publish the duplicate block before unsealing",
            "the re-blind tool (item 4) must document that sigma is uniform and independent of S0; otherwise the "
            "randomisation_statistic block must be removed before freezing",
            "re-verify H3 (success unchanged), H5 (blocking lemma) and H8 (duplicate block on the pipeline error "
            "list) on the frozen files"],
        design_screens={f"{REL}/{s}": sha(os.path.join(HERE, s)) for s in screens},
        design_screens_note="simulation evidence of this part (no target data exist): r1 self-test (exact null by "
                            "three methods, rule (a) lemmas), r2 honest OC (same samples as w13 p3) and stress / "
                            "target-only / slot / exact-null families (same samples as w13 p4 where listed)")
    with open(os.path.join(HERE, "campaign_v4_2_rule_fragment.json"), "w") as fh:
        json.dump(frag, fh, indent=1, ensure_ascii=False)
    print("fragment", sha(os.path.join(HERE, "campaign_v4_2_rule_fragment.json")))


if __name__ == "__main__":
    main()
