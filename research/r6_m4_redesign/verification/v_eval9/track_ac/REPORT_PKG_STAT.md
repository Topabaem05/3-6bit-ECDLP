# Track AC Wave 3 Re-Verification

Date: 2026-12-08. Independent re-verification of the repaired v4.4 package. All report outputs are confined to `track_ac/`.

## Outcome

**15/15 checks passed; 0 Blocker / 0 Major / 0 Minor / 1 Nit.**

## Measured checks

- A1 fail-closed: 60/60 malformed cases rejected, 0 exceptions. Both corrupt `cells_b64` and missing `cells_sha256` returned `P0_CELLS_CORRUPT` / `DO_NOT_START`.
- B5 PRE_ZZ at 2,048 shots: ZZ 30 kHz AUC/TPR 1.0/1.0; p_md 0.05 AUC/TPR 1.0/1.0; clean-day FPR 0.010; threshold 101.
- Rule-S nulls: recorded 4 x 50,000 (200,000 total) and fresh 4 x 10,000 (40,000 total); post-guard false certifications 0 and 0.
- Guards: KF `kf_p_v15_max=0.28`; 360,000 `e01 >= 0.45` stress tables, 0 wrong certifications.
- Unit suite 386/386; guide audit 95/95 commands, no failures; rehearsal 41/41 branches and 39/39 package cases passed in 712.8s.
- Theory SHA-256 a19aee5b9e53a596dc04dadfab36420a5e91c1e5358a58d19af9b699f12d861f matches all three DRAFT references. `check_user_package --show`: 45/45 package pins, PACKAGE OK; isolated `f3_freeze.py --dry-run`: 84/84 pins, PACKAGE OK, 0 `/Users/topamini` hits.
- C8 documentation states that the weakest L-direct x2.5 key remains negative (about -1.74e-5), while its mean improves; no positive weakest-key claim is made.

## Scope and limitations

- The freeze dry-run ran against a temporary isolated copy because the real command rebuilds the DRAFT and writes under `freeze/out/`, outside the brief’s authorized write scope. No live freeze was made.
- Nit: 2 `rule_s_v3` mentions remain as historical source-lineage text in the implementation header and preregistration note; the active rule and pre-registration labels are v4. The draft points to sealed `pub_order_seed_v4_4.json`; the seed itself is not stored in this checkout.
- Bytecode hygiene: 0 `__pycache__` / `.pyc` under `track_ac`, `track_ab`, `w18_campaign_v4_4`, and `qutrit_leakage`; 0 `/tmp/v44_w3trackac_*` scratch dirs. The workspace has 49 cache directories and 138 `.pyc` files elsewhere; they predate this run and were left untouched outside the authorized write scope.
- No wiki records were written; the configured `llm-wiki` CLI was unavailable.
