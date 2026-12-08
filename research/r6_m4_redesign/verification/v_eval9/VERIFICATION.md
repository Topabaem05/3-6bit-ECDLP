# V-eval9 & 8/8 Defect Closure Review

Date: 2026-12-08  
Verdict: **AUDIT SOUND (in-model, simulation-only; 0 Blocker / 0 Major)**

## Scope and method

This consolidation covers the four Wave 3 cross-verification reports listed below and their named evidence artifacts. It is an in-model review of simulation, code, statistical checks, package validation, and documentation. **No IBM Quantum shots were run.** There was no claimed or fabricated human review. A successful self-test or simulation establishes only the checked model and inputs, not hardware performance or external reproducibility.

The review checked the current Wave 3 dispositions. Historical findings in the source reports are not silently erased: their disposition is recorded in the reports, and remaining minor/nit notes are retained. Across the four reviews, the current blocker/major tally is **0 Blocker / 0 Major**. Non-major observations remain (including A2/B5 minor/nit notes and Track AC's historical-lineage nit).

## Cross-verifier attribution

- `track_ac/REPORT_THEORY_3LENS.md`: reviewer `nonclaude-challenger` (Gemini), explicitly identified there as distinct from the Claude Sonnet 5.5 author.
- `track_ac/REPORT_PKG_STAT.md`: independent Track AC Wave 3 re-verification; the report does not give a model name.
- `track_ab/REPORT_A2_B5.md`: `teamwork_reviewer`, cold-start and independent of the Codex implementation; model name is not recorded.
- `track_ab/REPORT_B3_B4.md`: independent cross-verification; reviewer model identity is not recorded.

The recorded provenance supports independent cross-verification and reports no same-model self-verification. Where model identities are absent, this report leaves them unspecified rather than inferring them.

## 8/8 defect matrix

| Defect | Wave 3 disposition and check | Evidence paths (repository-relative) | Cross-verifier provenance |
|---|---|---|---|
| **A1** | Closed: 60 adversarial malformed-input cases failed closed with zero exceptions; corrupt/missing cell data returned `DO_NOT_START`. | `research/r6_m4_redesign/verification/v_eval9/track_ac/REPORT_PKG_STAT.md`; `research/r6_m4_redesign/verification/v_eval9/track_ac/results.json`; `research/r6_m4_redesign/w18_campaign_v4_4/integrate/out/unit_test_report.json` | Track AC independent re-verification; model unspecified. |
| **A2** | Reconciled: matched 20,000-replicate producer/verifier trials agree at 30.675%/30.690% for N4, ε=0.20; archived 51/200 vs 73/200 difference is consistent with independent short Monte Carlo streams. | `research/r8_followup/reconcile_f1b_geoalpine/RECONCILIATION.md`; `research/r8_followup/reconcile_f1b_geoalpine/results.json`; `research/r6_m4_redesign/verification/v_eval9/track_ab/verify_a2_results.json`; `research/r6_m4_redesign/verification/v_eval9/track_ab/REPORT_A2_B5.md` | `teamwork_reviewer`, cold-start, independent of Codex implementation; model unspecified. |
| **B3** | Major closed: converged four-regime run has `A_r3_mg=0` in every regime; localized-fault false certifications are 0/10,000 vs 31/10,000 in v4.3.2. Joint simulator self-test passed at <=1e-12 tolerance. | `research/r10_physics_closure/joint_mc/RESULTS.md`; `research/r10_physics_closure/joint_mc/results.json`; `research/r10_physics_closure/joint_mc/run_joint_mc.py`; `research/r10_physics_closure/joint_mc/j0_selftest.py`; `research/r6_m4_redesign/verification/v_eval9/track_ab/REPORT_B3_B4.md` | Independent Track AB cross-verification; model unspecified. |
| **B4** | Major closed: independent reset-map checks and qutrit leakage results are recorded in the Wave 3 B4 disposition; the campaign's audited circuits avoid the defective explicit reset opcode. | `research/r10_physics_closure/qutrit_leakage/RESULTS.md`; `research/r10_physics_closure/qutrit_leakage/results.json`; `research/r6_m4_redesign/verification/v_eval9/track_ab/REPORT_B3_B4.md` | Independent Track AB cross-verification; model unspecified. |
| **B5** | Blocking probe/calibration issues closed: R4 count minimum 635; PRE thresholds 54/69/101; ZZ 30 kHz and p_md 0.05 at 2,048 shots each report AUC/TPR 1.0/1.0. The separate source reports retain nonblocking minor/nit notes. | `research/r10_physics_closure/spec_plus/RESULTS.md`; `research/r10_physics_closure/spec_plus/probe_spec_v44.json`; `research/r6_m4_redesign/w18_campaign_v4_4/integrate/out/probe_calibration_2048.json`; `research/r6_m4_redesign/w18_campaign_v4_4/integrate/out/guards_calibration_v44.json`; `research/r6_m4_redesign/verification/v_eval9/track_ab/REPORT_A2_B5.md`; `research/r6_m4_redesign/verification/v_eval9/track_ac/REPORT_PKG_STAT.md` | Independent Track AB cold-start plus Track AC re-verification; model names unspecified. |
| **C6** | Closed: order/homogeneity/marginal guards and their stress/null checks are covered by the Wave 3 checks; no false certification was observed in the stated 200,000 null trials. | `research/r6_m4_redesign/w18_campaign_v4_4/integrate/out/guards_calibration_v44.json`; `research/r6_m4_redesign/w18_campaign_v4_4/integrate/out/rules_null_50k.json`; `research/r6_m4_redesign/w18_campaign_v4_4/integrate/out/unit_test_report.json`; `research/r6_m4_redesign/verification/v_eval9/track_ac/REPORT_THEORY_3LENS.md`; `research/r6_m4_redesign/verification/v_eval9/track_ac/results.json` | Gemini `nonclaude-challenger`, explicitly distinct from Claude Sonnet 5.5 author; Track AC re-verification model unspecified. |
| **C7** | Closed: split-free exchangeable KF-G and contiguous four-fold cross-fit are included in the current statistical checks; null certifications remained zero in 200,000 trials and a fresh 40,000 trials. | `research/r6_m4_redesign/w18_campaign_v4_4/campaign_v4_4_DRAFT.json`; `research/r6_m4_redesign/w18_campaign_v4_4/integrate/out/rules_null_50k.json`; `research/r6_m4_redesign/w18_campaign_v4_4/integrate/out/unit_test_report.json`; `research/r6_m4_redesign/verification/v_eval9/track_ac/REPORT_THEORY_3LENS.md`; `research/r6_m4_redesign/verification/v_eval9/track_ac/results.json` | Gemini `nonclaude-challenger`, explicitly distinct from Claude Sonnet 5.5 author; Track AC re-verification model unspecified. |
| **C8** | Closed with limitation disclosed: the weakest L-direct x2.5 key remains negative (about -1.74e-5); the report does not claim positive weakest-key performance. | `research/r6_m4_redesign/w18_campaign_v4_4/campaign_v4_4_DRAFT.json`; `research/r6_m4_redesign/verification/v_eval9/track_ac/REPORT_THEORY_3LENS.md`; `research/r6_m4_redesign/verification/v_eval9/track_ac/results.json` | Gemini `nonclaude-challenger`, explicitly distinct from Claude Sonnet 5.5 author; Track AC re-verification model unspecified. |

## Cross-report disposition

- `track_ac/REPORT_PKG_STAT.md`: 15/15 checks passed; 0 Blocker / 0 Major / 0 Minor / 1 Nit.
- `track_ac/REPORT_THEORY_3LENS.md`: Wave 3 post-repair tally is 0 Blocker / 0 Major / 0 Minor / 3 Nits; the historical findings are listed with repaired dispositions.
- `track_ab/REPORT_A2_B5.md`: Wave 3 has 0 Blocker / 0 Major, with 3 Minors and 4 Nits retained.
- `track_ab/REPORT_B3_B4.md`: Wave 3 B3/B4 tally is 0 Blocker / 0 Major / 0 Minor / 0 Nit.

B3 campaign values and estimated QPU savings are simulation outputs only. For Screened_Good_H9s, v4.4 gives `P(START)=0.1613`, `P(success)=0.1569`, and `P(success|START)=97.27%`; estimated QPU savings are 60.12 base / 135.17 pessimistic seconds per campaign. These are not IBM measurements.

## Live freeze verification

Post-Wave 3 live freeze artifacts in `research/r6_m4_redesign/w18_campaign_v4_4/` were independently verified on disk (superseding the pre-freeze DRAFT status cited in the earlier Track AC reports):

- **Frozen registration (`campaign_v4_4.json`):** SHA-256 `333e16d5eb666a7042bc30c26be0f70ad5ce52eef85198f0f2877575bc083a80`, matching `research/r6_m4_redesign/w18_campaign_v4_4/campaign_v4_4.sha256` and `research/r6_m4_redesign/w18_campaign_v4_4/freeze/out/f3_freeze.json`.
- **Freeze report (`freeze/out/f3_freeze.json`):** `dry_run: false`, `n_pins: 84`, `check_user_package_ok: true`.
- **User package (`USER_PACKAGE`):** `check_user_package.py --show` (run with `-I -B -X pycache_prefix=<empty dir>`) returned `PACKAGE OK` with `45/45` regular files verified against their registered pins and zero bytecode.
- **Theory pin (`theory/THEOREM_v4_4.md`):** SHA-256 `a19aee5b9e53a596dc04dadfab36420a5e91c1e5358a58d19af9b699f12d861f`, matching `campaign_v4_4.json`.

All live freeze checks remain simulation-only with zero IBM Quantum shots and no human review.
