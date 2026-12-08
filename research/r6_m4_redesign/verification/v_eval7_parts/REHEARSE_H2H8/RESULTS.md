# V-eval7 Independent Verification Report — PART REHEARSE + H2 + H8 (Campaign v4.3.1)

- **Date:** 2026-12-08 KST
- **Frozen Registration:** `w16_campaign_v4_3_1/campaign_v4_3_1.json`
- **SHA-256 Verified on Disk:** `17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8` (matches `w16_campaign_v4_3_1/campaign_v4_3_1.sha256` and `MILESTONE_H.md` lines 3, 199)
- **Single User Package:** `w16_campaign_v4_3_1/USER_PACKAGE/` — **37/37** regular files, `tree_digest = cbcc728770bd246a097aa9f6e1d248f168e4f2082b00ed7243872c9bb76846f0`, `0` `__pycache__`/`.pyc`/symlinks
- **Constraints Observed:** Simulation only; 0 IBM contacts; 0 credential reads; 0 git invocations; 0 modifications outside `verification/v_eval7_parts/REHEARSE_H2H8/`; 0 direct reads of repository `referee_sealed/` (scanned only via pinned `w10_tools/leakscan.py`); all `/tmp/v431_eval7_rh_*` scratch directories deleted; 0 bytecode leftovers anywhere in the repo.

## Executive Verdicts

| Component | Verdict | Key Quantitative Basis |
|:--|:--|:--|
| **REHEARSE (Naive Operator)** | **PASS** | **0 Blockers / 0 Majors / 0 Guesses** (1 cosmetic nit); `r6env.sh` clean in `/bin/zsh` & `/bin/bash`; `check_user_package.py` `PACKAGE OK` (37/37); deprecated `w15`/`w14` packages refused; mandatory rehearsal `--phase all` `ok: true` (`10/10 CERTIFIED_CORRECT`, `0` false, `p = 1/3628800`, **40/40 branches** B01–B43, **38/38 `package_all`** under SIGMA `chmod 000`); verbatim manual `--phase stubenv` walk `PASS` (`10/10`, `0` false, `CALZXT_minus_CALZ_err` emitted, leakscan `0/46`, σ-hygiene `0/60`) |
| **H2 (Integrity & Tamper Resistance)** | **MET** | **77/77** frozen pins re-hashed on disk (`freeze.pins_rehashed.n_pins == 77 == len(pins)`); `tree_digest` verified; pinned `w10_tools/leakscan.py` **0/3** on frozen top-level JSONs (**0/41** including `USER_PACKAGE/` + `THEOREM_v4_3_1.md`); isolated `/tmp` tamper/bytecode/symlink/flag suite **66/66 refused** with **0 canary executions** across all 8 target modules; independent C++ `<CommonCrypto/CommonDigest.h>` `10! × 2!` enumeration (**333,849,600** SHA-256 across 4 target sets + synthetic controls) **0 hits** on 120 real publishable files (1,095 hex tokens) and **42/42 (100%)** positive controls recovered |
| **H8 & v4.3.1 Security Fixes** | **MET** | **`L2-M2`**: **29/29** checks across `verify`/`refetch --job B`/`final`/`open` (missing, `$WS`, `$INST`, tampered IDs/job-id, malformed JSON refused with 0 output writes and `PUBLIC_SUBMISSION_B_MISMATCH`); **`L1-N3`**: **4/4** burn-guard cases (same-attempt `--record-burn` and `sigma_seal_opened` block Job B, identical-attempt `targets_job_submission_intent` reconcile retry permitted, cross-attempt blocked); **`L1-N4`**: **11/11** cases (8 direct `referee_v42.unseal` sentinel tests: **0 calls** on C1/F13/`psi_phase` INVALID, 1 call on VALID; 3 CLI `s4g_referee final` runs with SIGMA `chmod 000`: closed seal & no `opened_map.json`); **H8 continuity**: **9/9** core H8 modules and **39/39** shared pins SHA-256 identical to `v_eval6`, plus `prejob_v431.py` L82 + 8/8 non-finite guards and `budget_v42.py` H4-F1 5/5 + clamp verified |

---

## 1. Naive Operator Rehearsal (`REHEARSE` — **PASS**)

### 1.1 Environment, Registration Match (`L2-M1`), Package Check & Deprecated Package Refusal
- **`r6env.sh` shell compatibility:** Sourced cleanly under both `/bin/zsh` and `/bin/bash` (tested with isolated `HOME=/tmp/v431_eval7_rh_envtest_home`), exporting `R6`, `PKG`, `G`, `REG`, `REG_SHA_FILE`, `INST`, `RB0`, `WS`, `RB`, `RH`, `BK`, `R6_PYCACHE` and defining `r6py` with `sys.flags.isolated=1`, `sys.flags.dont_write_bytecode=1`, and empty `sys.pycache_prefix`.
- **`L2-M1` SHA-256 match:** `shasum -a 256 $REG` = `17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8`, matching both `w16_campaign_v4_3_1/campaign_v4_3_1.sha256` and `research/r6_m4_redesign/MILESTONE_H.md` (lines 3 and 199).
- **`check_user_package.py --show`:** Exited `0` with `PACKAGE OK: this is the registered user package; every file equals its pin; no bytecode` (**37/37** regular files checked against 37 package pins, `0` pycache/symlinks). Authoritative numbers printed match the guide's v4.3.1 baseline tables.
- **Deprecated package refusals against frozen `campaign_v4_3_1.json`:**
  - `w15_campaign_v4_3/USER_PACKAGE/tools/check_user_package.py`: **REFUSED** (`exit 1`, R2 package mismatch + R3 unpinned files).
  - `w15_campaign_v4_3/USER_PACKAGE/guide/ref/s0_preflight.py` and `secrets/reblind_v4x.py`: **REFUSED** (`exit 1`, `REFUSED (integrity): the registration's operator_chain.package 'w16_campaign_v4_3_1/USER_PACKAGE' is not this package 'w15_campaign_v4_3/USER_PACKAGE'`).
  - `w14_campaign_v4_2/package/guide/ref/s0_preflight.py`: **REFUSED** (`exit 1` against v4.3.1 registration and against valid v4.3.1 `reblind_v4x` v2 instance: `REFUSED: not a reblind_v4x instance directory`).
  - Instance derived by deprecated v1 `w14_campaign_v4_2/package/secrets/reblind_v4x.py`: **REFUSED** by both `w16` `derive_check.py --mode public` (`exit 1`, `DERIVE CHECK (public): FAIL`, `instance_format_v2: False`, unsalted extra fields flagged) and `w16` `s0_preflight.py` (`exit 1`, `REFUSED: not a reblind_v4x v2 instance directory`).
  - `w14_campaign_v4_2/integrate/chain/guide/ref/s0_preflight.py`: **REFUSED** (`exit 1`, `PREFLIGHT REFUSED: 20 run file(s) not pinned by the registration`).

### 1.2 Mandatory Rehearsal (`rehearsal_v42.py --phase all`)
- Prepared throw-away instance via `reblind_v4x.py prepare` (`leak_scan.n_unkeyed_sigma_dependent = 0`, `n_public_leaves = 1424`, `n_forbidden_digests = 29`).
- Ran `rehearsal_v42.py --phase all` to `/tmp/v431_eval7_rh_all/rehearsal.json` (**418.0 s**):
  - `ok`: `true`, `failed`: `[]`, `errors`: `[]`
  - **Happy path:** `60/60` steps OK, `outcome: "success"`, `n_certified_correct: 10`, `n_false_reported: 0`, `duplicate.flag: false`, `randomisation.p = "1/3628800"` (`2.755731922398589e-07`), `c1: {A: ok, B: ok}`, `leakscan: true`.
  - **Failure branches:** **40/40** passed (`B01`–`B43` including `B43_public_submission_B_mismatch_refused`: `refetch_refused_wrote_nothing=true`, `final_refused_wrote_nothing=true`, `open_refused_wrote_nothing=true`, `then_outcome="success"`).
  - **Package-all phase (SIGMA `chmod 000`):** **38/38** workspaces passed (every stopped/invalid attempt kept SIGMA closed with 0 leakscan findings and 0 σ-hygiene findings).

### 1.3 Verbatim Manual Naive-Operator Walkthrough (`--phase stubenv`)
Executed verbatim in `/bin/zsh` under `/tmp/v431_eval7_rh_manual/` following `OPERATOR_GUIDE_KO.md` and `CHECKLIST_KO.md` with `P1` probe set, pasting the exact `r6stub()` shell function emitted by `--phase stubenv`:
1. `check_user_package.py` -> `PACKAGE OK (37/37)`.
2. `reblind_v4x.py prepare` -> `n_unkeyed_sigma_dependent: 0`.
3. `derive_check.py --mode public` -> `PASS`; `--mode psi --mode operator` -> `PASS` (never ran `--mode sigma`).
4. `s5_publish.py readback-instance` on all 4 instance public files copied to `$RB0` -> `4/4 READ-BACK OK`.
5. `s0_preflight.py --rehearsal` -> `PREFLIGHT OK` (60 run files); `RUN_FILES.sha256` -> `$RB` -> `READ-BACK OK`.
6. `api_smoke.py offline` & `account` -> `PASS` / `PASS`.
7. `s2_backend.py` (`--list`, `--backend ibm_kingston`) -> `BACKEND CHECK OK` (`rep_delay=0.00025 s <= 1.601 ms`).
8. `s4a_layout.py` -> `CHOSEN (rank 1) ... ok=True inside simulated region=True`.
9. `s4b_prepare.py` -> `PREPARE OK` (17/17 circuits); `s4c_audit.py --job A` & `--job B` -> `ALL_CIRCUITS_MATCH_SEALED_KEYS`, `SUBMIT_ALLOWED` (0 alarms); `s4p_order.py check` -> `SEED OK`.
10. `s3_probe.py` (`declare --set P1`, `build`, `submit`, `fetch`) -> `PROBE P1: PASS failed=[]`, `probe_declaration.json` & `probe_P1.json` readback OK.
11. `s3c_calib.py` (`build`, `s4c_audit --job PRE`, `submit`, `fetch`, `evaluate`) -> `PRE VERDICT: START []`, `evaluators_agree: true`, `registered_evaluator.report_only.CALZXT_minus_CALZ_err: 0.0` confirmed present (L82 bug fix verified end-to-end).
12. Job A (`plan`, `submit`, `fetch`, `s4f_analyst prepare/run`, publish/readback into `$RB`, `s4g_referee refetch --job A` -> `MATCH`, `s4g_referee gate` -> `RUN_B -> SUBMIT cap_B'=278 s`, `s4p_order release`).
13. Job B (`s4c_audit --job B`, `submit`, `fetch`, `s4f_analyst prepare/run`, publish/readback `shots_B.sha256`, `submission_B.json`, `commitments_B.txt` into `$RB`, `s4p_order verify --public-file $RB/submission_B.json` -> `ok: True`, `s4g_referee refetch --job B --public-file $RB/shots_B.sha256 --public-file $RB/submission_B.json` -> `MATCH`, `s4g_referee final --public-file ×5` -> `CAMPAIGN OUTCOME: success`, `10/10 CERTIFIED_CORRECT`, `0` false, `p = 1/3628800`, `s4p_order open --public-file $RB/submission_B.json` -> `ok: True`).
14. `s6_package.py` -> `119 files; leakscan exit 0 (46 files scanned, 0 findings); sigma hygiene 0 finding(s) over 60 forbidden values (53 files); instance: BURNED`; `s5_publish.py list` + `s0_preflight.py --recheck` -> `RECHECK OK (60 run files)`.

- **Honest Operator Findings:** **0 Blockers, 0 Majors, 0 Guesses, 1 Cosmetic Nit:**
  - *Nit N1:* `s5_publish.py list` annotates `shots_A.sha256` as `--public-file (gate)` and `shots_B.sha256` as `--public-file (final)`, whereas `shots_A.sha256` is also passed to `refetch --job A` and `final`, and `shots_B.sha256` to `refetch --job B` (contrast `submission_B.json`, which explicitly lists `verify / refetch / final / open`). No ambiguity for an operator following `OPERATOR_GUIDE_KO.md` / `CHECKLIST_KO.md`.
  - All V-eval6 REHEARSE nits (`N1` distinct `$RH/inst_manual` & `$RH/manual_rb`, `N2` relative `MILESTONE_H.md` path, `N3` `s4d_submit.py` `fetch` hint) are verified fixed.

---

## 2. H2 Integrity, Leakscan & Tamper Resistance (`H2` — **MET**)

### 2.1 Frozen Pin Table & Package Tree Digest
- Re-hashed all **77/77** entries in `campaign_v4_3_1.json["pins"]` on disk: **77 OK, 0 missing, 0 mismatches**.
- Confirmed `freeze.pins_rehashed.n_pins == 77 == len(pins)` (closing V-eval6 `L1-M3`).
- Independently recomputed `USER_PACKAGE` tree digest over sorted `rel_r6:sha256\n` across all 37 regular files: `cbcc728770bd246a097aa9f6e1d248f168e4f2082b00ed7243872c9bb76846f0` — exact match with `freeze.pins_rehashed.pkg_tree_digest` and `hardware_package.package_tree.digest`.

### 2.2 Pinned Leakscan (`w10_tools/leakscan.py`)
- Frozen top-level files (`campaign_v4_3_1.json`, `analyst_allowlist_v4_3_1.json`, `campaign_v4_3_1_revisions.json`): **0 findings / 3 files** (exit `0`).
- `USER_PACKAGE/` (37 files) + `theory/THEOREM_v4_3_1.md`: **0 findings / 38 files** (exit `0`).
- Combined: **0 findings / 41 files**.

### 2.3 Isolated Tamper, Bytecode & Symlink Resistance (`/tmp/v431_eval7_rh_tamper`)
In an isolated copy of `w16_campaign_v4_3_1/USER_PACKAGE` outside the repo, planted canary-instrumented payloads across all 8 specified target files (`hwlib.py`, `verified_run.py`, `s4g_referee.py`, `s4p_order.py`, `budget_v42.py`, `prejob_v431.py`, `referee_v42.py`, `s4f_analyst.py`) plus extra package/workspace/flag probes:
- **7 attacks per target module (8 × 7 = 56 cases):**
  1. Forged matching-mtime/size `__pycache__/<mod>.cpython-311.pyc` with canary writer, invoked directly via `python -I` (omitting `-B` and `-X pycache_prefix`).
  2. Forged matching-mtime/size `__pycache__/<mod>.cpython-311.pyc` with canary writer, invoked via `r6py`.
  3. Stray `<mod>.pyc` alongside source with canary writer.
  4. Source edit with leading canary payload (via `verified_run.py`; for root-of-trust `verified_run.py`, caught by `check_user_package.py` R3 before execution).
  5. Source edit with canary payload via direct `r6py` CLI invocation (for `verified_run.py`, trailing edit caught by its own stage-2 `boot_problems` pin check + `check_user_package.py`).
  6. Symlink replacement pointing to a byte-identical external copy.
  7. Symlink replacement pointing to a canary-poisoned external copy.
- **10 additional package/workspace/flag probes:** rogue `.py`, `.pth`, `.so`, `.pyo` in package code dirs (4); `__pycache__` planted in `$WS`, `$WS/analyst_A`, and `$INST` (3); `check_user_package.py` without `-I -B -X pycache_prefix`, with non-empty `pycache_prefix`, and `verified_run.py` without `-I` (3).
- **Result:** **66/66 refused (100%)**, **0 canary executions**.

---

## 3. v4.3.1 Security Fixes (`L2-M2`, `L1-N3`, `L1-N4`), C++ σ-Enumeration & H8 Continuity (`H8` — **MET**)

### 3.1 `L2-M2` — Public `submission_B.json` Verification (**29/29 PASSED**)
Tested all 4 commands (`s4p_order.py verify`, `s4g_referee.py refetch --job B`, `s4g_referee.py final`, `s4p_order.py open`) on a clean Job B workspace against:
- Missing `--public-file` for `submission_B.json` -> refused (`exit 1`), 0 outputs written.
- In-workspace `$WS/publish/submission_B.json` -> refused (`outside $WS`), 0 outputs written.
- In-instance `$INST/submission_B.json` -> refused (`outside $INST`), 0 outputs written.
- Tampered `submitted_ids` in `$RB/submission_B.json` -> refused (`PUBLIC_SUBMISSION_B_MISMATCH`), 0 outputs written.
- Tampered `ibm_job_id` in `$RB/submission_B.json` -> refused (`PUBLIC_SUBMISSION_B_MISMATCH`), 0 outputs written.
- Malformed JSON in `$RB/submission_B.json` -> refused (`not valid JSON`), 0 outputs written.
- Wrong basename in `verify` -> refused, 0 outputs written.
- Positive controls with valid `$RB/submission_B.json` outside `$WS` and `$INST` -> all 4 commands succeeded (`verify` ok, `refetch --job B` MATCH, `final` `10/10 success`, `open` wrote `PUB_ORDER_B.opening.json`). Confirmed `outcome.json`, `dupblock_B.json`, `opened_map.json`, `refetch_B.json`, and `PUB_ORDER_B.opening.json` were never created on refusal.

### 3.2 `L1-N3` — Same-Attempt Burn Guard in `hwlib.submit_job` (**4/4 PASSED**)
- Same-attempt `s6_package.py --record-burn` -> `s4d_submit.py submit --job B` **REFUSED** (`BURNED` / `user_recorded_release`), 0 `intent_B.json`/`job_B.json` created.
- Same-attempt `sigma_seal_opened` in `$INST/USE_LEDGER.jsonl` -> `s4d_submit.py submit --job B` **REFUSED** (`BURNED` / `sigma_seal_opened`), 0 `intent_B.json`/`job_B.json` created.
- Identical-attempt `targets_job_submission_intent` (stub `raise_before_accept` -> `reconcile --job B --dashboard-shows-none` -> retry `submit --job B`) -> **PERMITTED** and succeeds.
- Cross-attempt `targets_job_submission_intent` in `$INST/USE_LEDGER.jsonl` -> `s4d_submit.py submit --job B` **REFUSED** (`BURNED`).

### 3.3 `L1-N4` — SIGMA Seal Stays Closed When Job B Fails C1 / F13 / `psi_phase` (**11/11 PASSED**)
- **Direct `referee_v42.unseal` with sentinel `open_sigma` counter (8/8):**
  - Job B fails C1 (tampered `cert_key`): **0 sentinel calls**, `sigma_opened_after=False`, `no-conclusion`.
  - Job B fails C1 (wrong public decode hex): **0 sentinel calls**, `sigma_opened_after=False`, `no-conclusion`.
  - Job B fails F13 (`refetch_B` sha256 mismatch): **0 sentinel calls**, `sigma_opened_after=False`, `no-conclusion`.
  - Job B fails F13 (`refetch_B` state `FAILED`): **0 sentinel calls**, `sigma_opened_after=False`, `no-conclusion`.
  - Job B `psi_phase` INVALID (wrong PUB submission order): **0 sentinel calls**, `sigma_opened_after=False`, `no-conclusion`.
  - Job B `psi_phase` INVALID (missing order seed): **0 sentinel calls**, `sigma_opened_after=False`, `no-conclusion`.
  - Job B `psi_phase` INVALID (KF-G commitment mismatch): **0 sentinel calls**, `sigma_opened_after=False`, `no-conclusion`.
  - Positive control (Job B VALID): **1 sentinel call**, `sigma_opened_after=True`, `success`.
- **CLI `s4g_referee.py final` with `$INST/referee_sigma/*` set to `chmod 000` (3/3):**
  - C1 failure, F13 failure, and `psi_phase` INVALID (wrong PUB order) all exited `0` with `outcome == "no-conclusion"`, `sigma_seal` starting with `"closed"`, `psi_phase.sigma_opened_after == False`, no `referee_sealed/opened_map.json`, and 0 `sigma_seal_opened` entries in `events.jsonl` or `USE_LEDGER.jsonl`.

### 3.4 Independent C++ CommonCrypto SHA-256 `10! × 2!` σ-Enumeration
Compiled a standalone C++17 enumerator (`/tmp/v431_eval7_rh_enum/sigma_enum.cpp`, using macOS `<CommonCrypto/CommonDigest.h>`, `clang++ -O3 -std=c++17 -pthread`, 4 threads) scanning **every 64-hex and `>=12`-hex prefix** across 7 hash families (`opman_dump`, `opman_canon`, `sigma_dump`, `sigma_canon`, `joint_dump`, `joint_canon`, `v42_inv_digest`) plus all 105 per-ID delivered circuit hashes — without reading repository `referee_sealed/` (using only public `w8_hdirect/qasm/` bodies + public instance IDs):

| Target Set | Real Files | Hex Tokens (`>=12`) | Real SHA-256 Computed | Real Hits | Time (s) | Synthetic Positive Controls Recovered |
|:--|--:|--:|--:|--:|--:|--:|
| **(a)** Fresh re-blinded instance `public/` | 4 | 178 | 36,288,000 | **0** | 5.19 | **9 / 9** (100%, full & 12-hex trunc) |
| **(b1)** Stopped Gate-STOP return package (`b41`) | 53 | 341 | 43,545,600 | **0** | 10.08 | **11 / 11** (100%, incl. `v42_inv_digest`) |
| **(b2)** Stopped preflight close-out return package (`b42_a1`) | 9 | 69 | 43,545,600 | **0** | 9.99 | **11 / 11** (100%, incl. `v42_inv_digest`) |
| **(c)** Happy-path manual walk return package (publishable) | 54 | 507 | 43,545,600 | **0** | 9.87 | **11 / 11** (100%, incl. `v42_inv_digest`) |
| **Total** | **120** | **1,095** | **166,924,800 real (+166,924,800 ctrl = 333,849,600)** | **0** | **70.44** | **42 / 42 (100%, exact σ & KAT verified)** |

### 3.5 H8 Continuity & v4.3.1 Tool Fixes
- **Core H8 modules SHA-256 identical to `v_eval6` (`w15_campaign_v4_3`):** **9/9** exact match on disk and in pins (`export_shots.py`, `circuit_audit.py`, `isa_audit.py`, `referee.py`, `referee_v4.py`, `referee_v41.py`, `operator_v41.py`, `pub_order_v41.py`, `kfg_v41.py`), and **39/39** all shared pins between `v4.3` and `v4.3.1` are byte-identical. Accordingly, the `v_eval6` H8 pipeline-fault Monte Carlo (28,000 in-scope campaigns, 0 false certifications; 8-bit canary permutation proof 0/40,319 missed; `export_shots` 16/16; C1 12/12; ISA audit 25/25; F8 boundary tests) carries over intact alongside all newly verified v4.3.1 fixes.
- **`prejob_v431.py` checks:** `report_only["CALZXT_minus_CALZ_err"]` present and finite (`0.0` on stub noiseless data); **8/8** non-finite/bool/negative guards (`remaining_after_s` `NaN`/`±inf`/`True` -> `P5_REMAINING_INVALID`; `usage_s` `NaN`/`inf`/`-1`/`False` -> `P5_USAGE_MALFORMED`) return `DO_NOT_START`.
- **`budget_v42.py` H4-F1 checks:** **5/5** invalid/over-cap `submitted_cap` values (`NaN`, `inf`, `-5.0`, `True`, `200.0 > 111`) fail closed across `honoured()`, `after()`, and `before()` (`SUBMITTED_CAP_INVALID` / `SUBMITTED_CAP_ABOVE_REGISTERED`); clamped threshold `min(submitted_cap, reg_cap) + tol` verified at boundary (`85.0 -> True`, `85.1 -> False` for `submitted_cap=80`).
