"""i7_rule_fragment.py -- w14 PART integrate, fixes F10-F12 on the PART rule fragment (orchestrator items 3 and 4;
THEOREM_v4_2 sections 0.1, 0.3, B0, B1, B2, B3): rewrite integrate/rule/campaign_v4_2_rule_fragment.json from the
ORIGINAL fragment (w14_campaign_v4_2/rule/campaign_v4_2_rule_fragment.json, read only) so that it matches the theory
and the v2 module of integrate/rule/.

  $PY -I -B i7_rule_fragment.py         # deterministic: same inputs -> same bytes

Changes (each also listed in out/i2_fixes.json):
  * code paths / module sha256 / pins_add -> the integrate copies (module v2, NOTE copy);
  * null_hypothesis -> (H_sigma) on the PROJECTED decision inputs Z_dec (registration reblinding block and
    registration-derived digests replaced by placeholders; submission record = IDs + IBM job id);
  * design_assumption -> (U_sigma) and (FIX) with the two-seal implementation (PSI / SIGMA);
  * computation -> a disagreement of the two exact methods records p = "NOT COMPUTED" AFTER the statuses, the
    duplicate block and the outcome were computed (it never aborts the verdict);
  * outcome_table -> campaign outcome 'partial (DUPLICATE_KEY)';
  * pre_registered_reading -> J and DUPLICATE_KEY together (Corollary B2.2): report the removed false certification;
  * theory_note -> NOTE copy sha256, THEOREM_v4_2 governs; design_screens -> r1 v2 self-test and the J-and-DUP count.
No ID, no key, no sealed file is read or written.
"""
import copy
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W14 = os.path.dirname(HERE)
R6 = os.path.dirname(W14)
ORIG = os.path.join(W14, "rule", "campaign_v4_2_rule_fragment.json")
OUT = os.path.join(HERE, "rule", "campaign_v4_2_rule_fragment.json")
MOD = "w14_campaign_v4_2/integrate/rule/rule_v42_extras.py"
NOTE = "w14_campaign_v4_2/integrate/rule/RULE_V42_NOTE.md"
THEORY = "w14_campaign_v4_2/theory/THEOREM_v4_2.md"


def sha_f(rel):
    with open(os.path.join(R6, rel), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main():
    with open(ORIG, "rb") as fh:
        raw = fh.read()
    f = json.loads(raw.decode("utf-8"))
    g = copy.deepcopy(f)
    msha, nsha = sha_f(MOD), sha_f(NOTE)
    g["producer"] = ("w14_campaign_v4_2/rule/r8_fragment.py; revised by w14_campaign_v4_2/integrate/i7_rule_fragment.py "
                     "(fixes F10-F12, theory alignment)")
    g["revision_of"] = dict(file="w14_campaign_v4_2/rule/campaign_v4_2_rule_fragment.json",
                            sha256=hashlib.sha256(raw).hexdigest())
    g["theory_alignment"] = ("THEOREM_v4_2.md (" + THEORY + ") sections B0-B3 govern; this fragment follows it: null on "
                             "the projected Z_dec, 'partial (DUPLICATE_KEY)', NOT COMPUTED path, J-and-DUP reporting")
    dk = g["new_blocks"]["duplicate_key_block"]
    dk["code"] = MOD + ": dup_key_block (referee call: target_statuses_v42)"
    dk["module_sha256"] = msha
    dk["reporting"] = ("per-target status BLOCKED_DUPLICATE; campaign flag DUPLICATE_KEY with the number of blocked "
                       "targets; after unsealing also the numbers of false and correct certifications removed (a "
                       "duplicate is direct evidence that the v4.1 path produced >= 1 false key decision and must be "
                       "disclosed in every report of the campaign); a partial result with a duplicate is labelled "
                       "'partial (DUPLICATE_KEY)' and its remaining certifications carry no conditional per-key "
                       "guarantee (THEOREM_v4_2 section B1)")
    dk["validity"] = dk["validity"].replace("(RULE_V42_NOTE.md section 2)",
                                            "(RULE_V42_NOTE.md section 2; THEOREM_v4_2 Lemmas B1.2, B1.3)")
    rs = g["new_blocks"]["randomisation_statistic"]
    rs["code"] = MOD + ": perm_pvalue / perm_pvalue_or_not_computed (referee call: target_statuses_v42)"
    rs["module_sha256"] = msha
    rs["computation"] = ("rule_v42_extras.perm_pvalue: rook polynomial (r_j = e_j of the key multiplicities, inclusion-"
                         "exclusion) and Ryser permanent of A(x) must agree and sum to 10!; otherwise the statistic is "
                         "recorded as p = 'NOT COMPUTED' (no claim).  target_statuses_v42 (module v2) computes the "
                         "per-target statuses, the duplicate block and the campaign outcome FIRST and the p-value LAST, "
                         "so a failure of the p computation never changes or aborts the verdict (THEOREM_v4_2 section "
                         "B3 item 3); the self-test also checks full enumeration of the 10! bijections for all 139 "
                         "multiplicity classes and the NOT COMPUTED path (integrate/out/r1_selftest_v2.json)")
    rs["null_hypothesis"] = (
        "(H_sigma) on the PROJECTED decision inputs Z_dec: for every bijection s, L(Z_dec | sigma = s) = L(Z_dec).  "
        "Z_dec = what the decision functions read before the SIGMA seal is opened (pre-job, Job A and Job B shot "
        "files, submission records restricted to registered / submitted / returned IDs and the IBM job id, audit "
        "verdict bits, public decode / KF-G records, the registration, external randomness, S0), with the "
        "registration's reblinding block and every registration-derived digest (campaign_sha256, commitment strings, "
        "record_sha256) replaced by placeholders (THEOREM_v4_2 (B2.15), section B0 projections 1 and 2).  The "
        "unprojected form 'all campaign data' is false by construction (the derived registration's sha256 depends on "
        "the salted sigma commitment) and is NOT the registered null.  With sigma independent of S0 this equals the "
        "conditional form given S0")
    rs["design_assumption"] = (
        "(U_sigma): sigma is uniform over the 10! bijections and independent of S0 (registered derivation rule of the "
        "re-blinding tool, H-D7 item 4); (FIX): the certification after rule (a) and the reporting bit are registered "
        "deterministic functions of Z_dec that never read sigma (pinned analyst, gate, Job B validity and "
        "duplicate_key_block; digests used in equality checks only).  Implementation (w14 PART integrate fix F9): "
        "two seals -- the PSI seal (KAT keys, KF, Job B order seed = S0) is the only sealed input of the gate, the Job "
        "B validity and the audits; the SIGMA seal is opened only by the referee's final verdict after the decode "
        "commitments and the duplicate block are public, and the reporting bit is fixed from the PSI seal before it "
        "is opened.  (H_sigma) and (FIX) give (H_C): (C', 1_Rep) independent of sigma, which is what Theorem B2 uses")
    rs["guarantee"] = ("under (U_sigma) and (H_C): P(p <= alpha | Rep) <= alpha for every alpha (exact at attainable "
                       "levels); no class (i)/(ii) assumption, no noise model; 10/10 correct -> p = 1/10! = 2.7557e-7; "
                       "P(p <= 1e-6 | Rep) <= 2/10! (THEOREM_v4_2 Theorem B2, Corollary B2.1)")
    rs["pre_registered_reading"] = (
        "joint claim J at level 1e-6 ('the certified keys agree with the sealed assignment beyond chance', i.e. "
        "rejection of (H_C)) iff p <= 1e-6 as an exact fraction; with 10 targets this holds iff no certification "
        "AFTER rule (a) is false and at least 8 remain (a single false certification after rule (a) forces p >= "
        "10/10! = 2.76e-6).  J together with DUPLICATE_KEY happens only with r = 8, one blocked pair, one false and one "
        "correct certification removed and p = 2/10! (THEOREM_v4_2 Corollary B2.2): such a report states J, the "
        "DUPLICATE_KEY flag, the removed false certification (n_false_removed = 1) and the removed correct one, and "
        "that the remaining certifications carry no conditional per-key guarantee")
    rs["does_not_cover"] = [x.replace("H0 is false", "(H_sigma) is false").replace("rejection of H0", "rejection of (H_C)") for x in rs["does_not_cover"]]
    rs["does_not_cover"].append("a 'no visible false certification' reading: in a J-and-DUP campaign the referee "
                                "discloses n_false_removed = 1 after unsealing (15 such campaigns among 2,055 with "
                                "p <= 1e-6 in the PART rule stress families: integrate/out/r3_jdup.json)")
    rs["requires_from_other_parts"]["item_4_reblind"] = (
        "sigma drawn uniformly (OS CSPRNG), independently of the KAT key assignment and the Job B order seed; no "
        "unkeyed function of sigma in any public or analyst file (reblind_v4x v2, REBLIND_V4X_RULE.json v2); sealed "
        "outside the repository in two seals (PSI, SIGMA); the derivation rule pinned in the registration")
    oc = g["replace_blocks"]["outcome_table"]
    oc["campaign"] = {
        "success": oc["campaign"]["success"],
        "failure-false-certification": oc["campaign"]["failure-false-certification"],
        "partial": "Job B valid, 1-9 CERTIFIED_CORRECT after duplicate_key_block, none false, no target blocked "
                   "(per-key results only)",
        "partial (DUPLICATE_KEY)": "Job B valid, 1-9 CERTIFIED_CORRECT after duplicate_key_block, none false, >= 1 "
                                   "target blocked: report the flag, the number blocked and (after unsealing) the "
                                   "false / correct certifications removed; no conditional per-key guarantee for the "
                                   "remaining certifications (THEOREM_v4_2 section B1)",
        "no-conclusion": oc["campaign"]["no-conclusion"] + ", decode integrity (C1) failed, export fidelity (F13) "
                                                           "failed, audit target binding differs from the SIGMA seal"}
    oc["flags"]["DUPLICATE_KEY"] = oc["flags"]["DUPLICATE_KEY"] + "; it labels a partial result 'partial (DUPLICATE_KEY)'"
    oc["randomisation_line"] = ("every valid Job B: M, r and the exact randomisation p-value (randomisation_statistic) "
                                "as a second, design-based line of the claim, or 'NOT COMPUTED' when the exact "
                                "computation fails (the outcome is unaffected); J and DUPLICATE_KEY are reported together "
                                "when both occur")
    oc["code"] = MOD + ": target_statuses_v42 (wrapped by the v4.2 referee of H-D7 item 1)"
    th = g["theory_note"]
    th["note_file"] = NOTE
    th["note_sha256"] = nsha
    th["theory_supplement"] = dict(file=THEORY, sha256=sha_f(THEORY),
                                   relation="THEOREM_v4_2 governs where the NOTE and it differ (its section 0.3)")
    th["scope"] = ("the note covers only the blocking lemma and the randomisation p-value of this part; the theory "
                   "document is THEOREM_v4_2.md (registration theory.supplement)")
    g["pins_add"] = {MOD: msha, NOTE: nsha}
    ds = dict(g["design_screens"])
    for rel in ("w14_campaign_v4_2/integrate/out/r1_selftest_v2.json", "w14_campaign_v4_2/integrate/out/r3_jdup.json"):
        ds[rel] = sha_f(rel)
    g["design_screens"] = dict(sorted(ds.items()))
    g["freeze_instructions"][0] = ("merge new_blocks and replace_blocks into the v4.2 registration and add pins_add; "
                                   "re-run integrate/rule/r1_selftest.py on the frozen copy of rule_v42_extras.py (module "
                                   "sha256 must match)")
    g["not_in_this_fragment"] = ["H-D7 items 1, 2, 4, 5 (other parts)",
                                 "the theory document (THEOREM_v4_2.md, pinned by the registration's theory block)"]
    out = (json.dumps(g, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    with open(OUT, "wb") as fh:
        fh.write(out)
    print(json.dumps(dict(out=os.path.relpath(OUT, R6), sha256=hashlib.sha256(out).hexdigest(), module_sha256=msha,
                          note_sha256=nsha)))


if __name__ == "__main__":
    main()
