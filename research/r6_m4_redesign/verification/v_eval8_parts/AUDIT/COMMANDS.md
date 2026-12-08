# V-eval8 PART AUDIT Commands & Verification Log

- **Date:** 2026-12-08 KST
- **Python invocation:** `PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B`
- **Strict constraints observed:** Read-only across `w7..w17`, `kf_gap`, `verification/v_eval1..7*`, `MILESTONE_H.md`, `REPORT_R9.md`; writes restricted strictly to `research/r6_m4_redesign/verification/v_eval8_parts/AUDIT/`; `0` IBM contacts; `0` credential reads; `0` `git` commands; `0` direct reads of repository `referee_sealed/`; all `/tmp` scratch directories removed; `0` bytecode created in the repository.

## 1. Inventory & Baseline Inspection
```bash
find /Users/topamini/code/양자연구/research/r6_m4_redesign/w17_campaign_v4_3_2 -maxdepth 4 -not -path '*/referee_sealed*' | sort
```
Direct read-only inspection of:
- `verification/v_eval7_parts/AUDIT/RESULTS.md`
- `verification/v_eval7_parts/REHEARSE_H2H8/RESULTS.md`
- `w17_campaign_v4_3_2/campaign_v4_3_2.json`, `campaign_v4_3_2_revisions.json`, `analyst_allowlist_v4_3_2.json`, `freeze/out/f3_freeze.json`, `freeze/out/f1_seed_commitment.json`, `freeze/RESULTS.md`, `integrate/RESULTS.md`
- `w17_campaign_v4_3_2/theory/apply_v432_theory_edits.py`, `theory/provenance.json`, `theory/THEOREM_v4_3_2.md`
- `w17_campaign_v4_3_2/USER_PACKAGE/` modified code/docs (`protocol42/referee_v42.py`, `guide/ref/s4g_referee.py`, `guide/ref/s4p_order.py`, `guide/ref/s5_publish.py`, `guide/ref/hwlib.py`, `guide/ref/verified_run.py`, `guide/ref/s0_preflight.py`, `guide/ref/rehearsal_v42.py`, `rule/RULE_V42_NOTE.md`, `secrets/REBLIND_V4X_RULE.json`, `secrets/reblind_v4x.py`, `tools/check_user_package.py`, `tools/r6env.sh`, `guide/OPERATOR_GUIDE_KO.md`, `guide/CHECKLIST_KO.md`)
- `MILESTONE_H.md`, `research/r9_robustness/REPORT_R9.md`

## 2. Lens 1 — Theory, Proof & Frozen Registration Integrity
Executed in-memory replay & registration integrity checks via:
```bash
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_audit_scratch/lens1_audit.py
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_audit_scratch/lens1_deep.py
```
Verified:
- Exact SHA-256 of frozen `w17` targets and untouched `w13`–`w16` baselines (`campaign_v4_3_2.sha256` match).
- Memory replay of 22 edits (`W01`–`W22`) from `apply_v432_theory_edits.py` onto untouched `THEOREM_v4_3_1.md` (`29dc689a…`) → 100% byte-exact match with `THEOREM_v4_3_2.md` (`7285321b…`).
- All **78/78** pins (`freeze.pins_rehashed.n_pins == 78`), **60/60** `design_screens`, **35/35** inline pairs + `fix_files_sha256`/`documents`/`analyst`/`rule`, `USER_PACKAGE/` **37/37** files (`tree_digest = a40e48ce…`).
- Independent structural diff `campaign_v4_3_2_DRAFT.json` → `campaign_v4_3_2.json`: **44/44** exact match with `freeze.changes_from_draft` (including `"freeze"`).
- `campaign_v4_3_2_revisions.json` 5-step hash chain verified; Job B seed commitments 5/5 distinct across v4.1–v4.3.2.
- All **81/81** shortened SHA-256 tokens in `THEOREM_v4_3_2.md` matched; §A6 rows strictly `[1..18]` (`V7-L1-N1`), `dupblock_B` timing aligned (`V7-L1-N2`), residual `"초안"` / `computed_by` / `deprecated_copies` / `(U_sigma)` verified (`V7-L1-N3`).
- `rule_v42_extras.py` v3 verified across **65/65** reachable `(r, M)` combinations (`p <= 1e-6 <=> F'=0 and r>=8`) and **7/7** injected exceptions (`NOT COMPUTED`); `s3_probe.PROBE_DEFAULTS == registration.operator_chain.probe_rules`.

## 3. Lens 2 — Hardware Package, Adversarial Exploits & Operator Readiness
Executed static, package, shell, AST, unit, and end-to-end CLI exploit suites via:
```bash
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_audit_scratch/lens2_static_and_unit.py
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_audit_scratch/lens2_cli_exploits.py
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/audit_v432_bf42_work/lens2_cli_part2.py
```
Verified:
- `w16` vs `w17` `USER_PACKAGE/` full line-by-line `difflib` inspection (`15` modified, `22` byte-identical, `0` added/removed).
- `check_user_package.py --show` → exit `0` (`PACKAGE OK`, `37/37`, `pycache_files = 0`); deprecated `w16` package refused (`exit 1`).
- `r6env.sh` syntax (`-n`) and live sourcing in `/bin/bash` and `/bin/zsh` (`exit 0`, `r6py` isolated/no-bytecode/pycache_prefix).
- **18/18** CLI `verified_run.py` bootstraps; **27/27** `.py` AST scan (`0` syntax errors, `0` dead code, `V7-L2-N2` closed); **41** rehearsal branches (`B01`–`B44`); `MILESTONE_H.md` **17/17** 64-hex hashes matched; `budget_v42.py` H4-F1 & `prejob_v431.py` L82/NaN checks PASS.
- Direct unit attack suite on `referee_v42.export_check()` (**17/17** real attacks blocked) + full end-to-end CLI exploits via `verified_run.py` + `stubenv` + SIGMA `chmod 000`:
  - Exploit 1 (`wrong_submission_B_ibm_job_id_bypass`), Exploit 1b (restore after failed `refetch`), Exploit 2 (`post_refetch_submission_B_swap_unchecked`), Exploit 2b (post-refetch cosmetic JSON tweak), Exploit 3 (`s4p_order open` forged ID & `verify` empty ID) → **100% blocked with SIGMA closed** (`no-conclusion`, `sigma_opened_after: false`, no `opened_map.json`, no `dupblock_B.json`).
  - `V7-L2-N1` path/symlink/hardlink/symlink-to-hardlink suite across `s4g_referee`, `s4p_order`, `s5_publish` (`readback` & `readback-instance`) → **19/19 refused (`exit 1`)**.
  - Live `s5_publish.py list` verified (`REHEARSE N1` closed); positive control clean run → `success` (`10/10`, `p = 1/3628800`), `s4p_order open` exit `0`.
  - Edge probe on `s4p_order verify` with deleted `operator/job_B.json` (`V8-L2-N2` documented).
- Independent AST CLI flag audit of `OPERATOR_GUIDE_KO.md` → **93/93** valid (`0` unknown flags), **8/8** Job B `submission_B.json` checks pass.

## 4. Lens 3 — Scope, Claims & Honesty
```bash
PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B /tmp/v432_eval8_audit_scratch/lens2_guide_cli_and_lens3.py
```
Verified:
- **0** premature past-tense V-eval8 claims across all 9 v4.3.2 documents (`10/10` mentions of `V-eval8` strictly prospective/pending/in-progress; `V7-L3-M1` closed).
- `THEOREM_v4_3_2.md` §B3 L1287 cross-model reporting template verified (`V7-L3-N1` closed).
- Full honesty disclosure matrix verified across all 5 core v4.3.2 documents (`REPORT_R9.md`, R9 ranges, `e01 >= 0.45` + `0.20-0.80%`, Claude Opus 5.5 → Antigravity Gemini 4 handoff, no Fable v4.3+ re-review, no human review, benchmark not cryptanalysis, H-D1–H-D8b unconfirmed, frozen hash `cfc2a6b2…` in `MILESTONE_H.md` & `freeze/RESULTS.md`).
- `research/r9_robustness/REPORT_R9.md` **14/14** raw JSON SHA-256 hashes verified on disk.

## 5. Cleanup & Post-Audit Immutability Verification
```bash
rm -rf /tmp/audit_v432_bf42_work /tmp/audit_v432_bf42_cli2
```
Post-audit Python check confirmed:
- All frozen `w17` artifacts and `w13`–`w16` baselines 100% hash-unchanged.
- `0` leftover `/tmp/v432_eval8_audit_*` or `/tmp/audit_v432_bf42_*` directories.
- `0` `__pycache__`/`.pyc`/`.pyo` created anywhere in `w15`–`w17` or `verification/v_eval8_parts/AUDIT/`.
