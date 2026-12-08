# V-eval8 Independent Verification — PART REHEARSE + H1–H8 Continuity & Security (Campaign v4.3.2)

- **Date:** 2026-12-08
- **Scope:** Simulation-only independent verification of frozen Campaign **v4.3.2** (Decision H-D8b) covering Frozen Integrity & H1–H8 Continuity, H6 Isolated Audit Hook, Pinned Leakscan, Naive Operator Rehearsal (verbatim from `OPERATOR_GUIDE_KO.md` & `CHECKLIST_KO.md`), Adversarial Replay of V-eval7 AUDIT findings `V7-L2-M1` & `V7-L2-N1`, Isolated `.pyc`/Tamper/Symlink Suite on all 8 modified v4.3.2 modules, and Independent C++17 CommonCrypto SHA-256 `10! × 2!` σ-Enumeration (4 threads).
- **Strict Constraints Observed:** Simulation only; 0 IBM contacts; 0 credential reads; 0 git invocations; 0 direct reads of repository `referee_sealed/` (accessed solely through pinned `w10_tools/leakscan.py`); 0 edits to `w7..w17`, `kf_gap`, `verification/v_eval1..7*`, or `MILESTONE_H.md`; all Python run with `PYTHONDONTWRITEBYTECODE=1 .../.venv/bin/python -I -B`; ≤ 4 CPU threads; all temporary `/tmp/v432_eval8_*` directories deleted after completion; 0 new `__pycache__`/`.pyc`/`.pyo` created anywhere in the repo.

---

## Executive Verdict Summary

| Area | Verdict | Key Numbers |
|:--|:--|:--|
| **Overall PART REHEARSE + H1–H8** | **PASS** | **0 Blockers · 0 Majors · 0 Nits · 0 Guesses** |
| **Frozen Integrity & Baselines** | **PASS** | `campaign_v4_3_2.json` `cfc2a6b2…` exact match; **78/78** pins (`freeze.pins_rehashed.n_pins == 78`); **37/37** `USER_PACKAGE` regular files (`tree_digest = a40e48ce…`, 0 symlinks/bytecode); **188/188** embedded SHA-256 claims + `rule_canonical_sha256` OK; `w16`/`w15`/`w13/prejob_v41.py` untouched |
| **H1 / H3 / H4 / H5 / H7 / H8 Continuity** | **MET** | **22/22** unchanged `USER_PACKAGE` files & **40/40** shared pins 100% SHA-256 identical to `v_eval7`; H1 13/13 circuits, H3 F8 `41/73/583/659/303/357` & `sim_region` `176.6/90.6`, H4 `458 s ≤ 480 s`, H5 rule S v3 & `rule_v42_extras.py` v3, H7 `v_h7plus_check` `f1e53c0d` `CONFIRMED` (9/9 inputs), H8 9/9 core modules |
| **H6 Isolated Empty-Dir Audit Hook** | **MET** | Job A & Job B on frozen `campaign_v4_3_2.json` + `analyst_allowlist_v4_3_2.json`: **0** forbidden opens, **0** forbidden imports, **0** subprocess/socket events, **0** bytecode |
| **Pinned Leakscan (`w10_tools/leakscan.py`)** | **PASS** | **0 findings** across **41 scanned files** (`campaign_v4_3_2.json`, `analyst_allowlist_v4_3_2.json`, `campaign_v4_3_2_revisions.json`, `THEOREM_v4_3_2.md`, 37 `USER_PACKAGE` files) |
| **Operator Env & Deprecated Copy Refusals** | **PASS** | `r6env.sh` + `check_user_package.py --show` **PASS** in both `zsh` and `bash` (**37/37 PACKAGE OK**, 0 pycache); non-`r6py` refused (`R5`); deprecated `w16`/`w15`/`w14/package`/`w14/integrate/chain` refused **6/6** (0 workspaces created) |
| **Mandatory Rehearsal (`--phase all`)** | **PASS** | **`ok: true`** (414.2 s), `happy: success` (`10/10`, 0 false, `p = 1/3628800`), **41/41 branches (`B01`–`B44`)**, **39/39 `package_all`** under SIGMA `chmod 000`, `failed: []`, `errors: []`, 0 pycache |
| **Manual `--phase stubenv` Verbatim Walk** | **PASS** | **`success`**, **`10/10 CERTIFIED_CORRECT`**, **`0` false**, **`p = 1/3628800`**, `s5_publish.py list` updated labels 4/4 verified (18/18 READY), `CALZXT_minus_CALZ_err = 0.0`, return leakscan `0`, sigma hygiene `0/60`, **0 guesses / 0 blockers / 0 majors / 0 nits** |
| **`V7-L2-M1` Direct Exploit Replay (SIGMA `000`)** | **CLOSED** | Exploit 1 (forged `FORGED_IBM_JOB_999`): `verify` exit 1 (`PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH`), `refetch` exit 1 (`match: false`), `final` → `no-conclusion`, `export.B.ok == False`, SIGMA **CLOSED**; Exploit 2 (post-refetch swap `POST_REFETCH_SWAP_888`) & 2b (same-id SHA swap): `final` → `no-conclusion`, `export.B.ok == False` (`EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH`), SIGMA **CLOSED** |
| **`V7-L2-N1` Path & `os.link` Hardlink Suite** | **CLOSED** | **30/30** refused across `s4g_referee`, `s4p_order`, `s5_publish readback`, and `s5_publish readback-instance`, **100% wrote nothing** |
| **Isolated `.pyc`/Tamper/Symlink Suite** | **PASS** | **45/45** refused across all 8 modified v4.3.2 modules (+ extra hooks, direct re-exec, instance bytecode, bypasses), **0 canary executions**, 0 pycache |
| **C++17 CommonCrypto `10! × 2!` σ-Enumeration** | **PASS** | **166,924,812** real SHA-256s (**500,774,436** incl. full & 12-hex prefix controls) across 3 targets (4 threads): **0 real hits**, **82/82 (100%) synthetic positive controls recovered** |

---

## 1. Frozen Integrity & H1–H8 Continuity

### 1.1 Frozen v4.3.2 & Untouched Baseline Re-Hashing

| Artifact | Expected SHA-256 | Verified SHA-256 | Match |
|:--|:--|:--|:--|
| `w17_campaign_v4_3_2/campaign_v4_3_2.json` | `cfc2a6b2474ea91d4bc5b63d76334729d1d7905868db3eccb0b7b76e413fda95` | `cfc2a6b2474ea91d4bc5b63d76334729d1d7905868db3eccb0b7b76e413fda95` | YES |
| `w17_campaign_v4_3_2/USER_PACKAGE/` (`tree_digest`, 37 files) | `a40e48ce20ebb116efd63205b6d12f8a732178423c59142d5f1a4d5a848d6265` | `a40e48ce20ebb116efd63205b6d12f8a732178423c59142d5f1a4d5a848d6265` | YES |
| `w17_campaign_v4_3_2/analyst_allowlist_v4_3_2.json` | `19b833b653c52acf3374e4db254ecfe9969ca367b43f7fb263bf00d98b47f470` | `19b833b653c52acf3374e4db254ecfe9969ca367b43f7fb263bf00d98b47f470` | YES |
| `w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md` | `7285321b9669f6999bc301b37257586582446241f6e1162523f00dd304a589ab` | `7285321b9669f6999bc301b37257586582446241f6e1162523f00dd304a589ab` | YES |
| `w16_campaign_v4_3_1/campaign_v4_3_1.json` (untouched) | `17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8` | `17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8` | YES |
| `w16_campaign_v4_3_1/USER_PACKAGE/` (untouched, 37 files) | `cbcc728770bd246a097aa9f6e1d248f168e4f2082b00ed7243872c9bb76846f0` | `cbcc728770bd246a097aa9f6e1d248f168e4f2082b00ed7243872c9bb76846f0` | YES |
| `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` (untouched) | `29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043` | `29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043` | YES |
| `w15_campaign_v4_3/campaign_v4_3.json` (untouched) | `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` | `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` | YES |
| `w13_campaign_v4_1/protocol/prejob_v41.py` (untouched) | `d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1` | `d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1` | YES |

- **Sidecar & `MILESTONE_H.md`:** `campaign_v4_3_2.sha256` matches `cfc2a6b2…  campaign_v4_3_2.json`. `MILESTONE_H.md` visually matches the frozen registration SHA-256 (2 full occurrences, lines 3 & 220), `USER_PACKAGE` `tree_digest`, `THEOREM_v4_3_2.md` SHA-256, `analyst_allowlist_v4_3_2.json` SHA-256, and canonical Job B order commitment `33c8948b41fa783ff0cb98c31adcd6e74f0b2ec9e93059eccc6f3e448ecc9dfc`.
- **Pins & Claims:** **78/78** pins verified on disk (`freeze.pins_rehashed.n_pins == 78`, `n_claims == 189`); **37/37** `USER_PACKAGE` files are regular files, 0 symlinks, 0 `__pycache__`/`.pyc`/`.pyo`, all 37 pinned; **188/188** embedded file SHA-256 claims + `rule_canonical_sha256 = d8fc119ad441ebc8e5c31d9681adbd2be13c8f58e628078a9cb4eff51160eff2` match 100%.

### 1.2 100% SHA-256 Continuity vs `v_eval7`

- **Unchanged `USER_PACKAGE` files (22/37):** 100% byte-identical to `w16_campaign_v4_3_1/USER_PACKAGE`, including `guide/ref/s3_probe.py`, `protocol42/budget_v42.py`, `protocol42/prejob_v431.py`, `rule/rule_v42_extras.py`, `secrets/derive_check.py`, `guide/ref/s4f_analyst.py`, all 6 files under `guide/probe_circuits/*`, `api_smoke.py`, `s2_backend.py`, `s3c_calib.py`, `s4a_layout.py`, `s4b_prepare.py`, `s4c_audit.py`, `s4d_submit.py`, `s4e_fetch.py`, `s6_package.py`, `stub_runtime_src.py`.
- **Modified `USER_PACKAGE` files (15/37):** Strictly scoped to H-D8b (`guide/CHECKLIST_KO.md`, `guide/OPERATOR_GUIDE_KO.md`, `guide/ref/hwlib.py`, `guide/ref/rehearsal_v42.py`, `guide/ref/s0_preflight.py`, `guide/ref/s4g_referee.py`, `guide/ref/s4p_order.py`, `guide/ref/s5_publish.py`, `guide/ref/verified_run.py`, `protocol42/referee_v42.py`, `rule/RULE_V42_NOTE.md`, `secrets/REBLIND_V4X_RULE.json`, `secrets/reblind_v4x.py`, `tools/check_user_package.py`, `tools/r6env.sh`).
- **Shared Non-Package Pins (40/40):** 100% SHA-256 identical to `v_eval7`; the sole new non-package pin in v4.3.2 is `w17_campaign_v4_3_2/analyst_allowlist_v4_3_2.json` (`fixed_members` identical to v4.1–v4.3.1).
- **Criterion-by-Criterion Continuity:**
  - **H1 (MET):** 13/13 delivered circuits in `w8_hdirect/qasm/manifest.json` re-hashed on disk (0 mismatches); `compile_hdirect.py`, `lib_hdirect_T5_by_table.json`, `kf_build.py`, `CALA..CALD`, `KF0/CALZ/CALT/CALZXT`, and `jobs` block identical to `v_eval7`.
  - **H3 (MET):** `F8_do_not_start_counts = {first_1: 41, first_0: 73, pooled_0: 583, pooled_1: 659, fresh_0: 303, fresh_1: 357}`, `sim_region` (`t1_min_us = 176.6`, `t2_min_us = 90.6`, `cz_error_max = 0.00335`, `readout_error_max = 0.05`, `sq_error_max = 0.000375`), `probe_rules` block, and `s3_probe.py` 100% identical to `v_eval7`.
  - **H4 (MET, under HONOUR):** `budget` block identical (`worst_cap_sum_s = 458 ≤ 480.0`), `budget_v42.py` (H4-F1) and `prejob_v431.py` byte-identical to `v_eval7`.
  - **H5 (MET, under C_τ & INT):** `rule_s_v3.py`, `prereg_rule_s_v3.json`, `rule_canonical_sha256`, `rule_v42_extras.py` v3, and `kfg_v41.py` 100% identical to `v_eval7`.
  - **H7 (MET):** `verification/v_h7plus_check/results.json` (`f1e53c0d449a28de0beb8ce6b33be8e31d1d5c20bf4a0dc377b9d906839488a3`, verdict `CONFIRMED`) verified on disk with all 9/9 recorded input files still matching their SHA-256s.
  - **H8 (MET):** All 9 core modules (`export_shots.py`, `referee.py`, `circuit_audit.py`, `budget.py`, `referee_v4.py`, `referee_v41.py`, `operator_v41.py`, `pub_order_v41.py`, `isa_audit.py`) 100% byte-identical to `v_eval7`, plus full rehearsal & exploit verification below.

### 1.3 H6 Isolated Empty-Directory `sys.addaudithook` & Pinned Leakscan

- **H6 Empty-Dir Audit Hook (`analyst_v41.analyze_v41` under `-I -B -X pycache_prefix=<empty>`):**
  - **Job A:** exit 0, 247 `open` events (113 miss probes strictly inside empty `pycache_prefix`, all other opens confined to isolated dir / Python stdlib / `.venv` numpy), **0 forbidden opens**, 131 unique imports (**0 forbidden imports**), **0 subprocess/socket/os.system events**, **0 bytecode** in analyst dir or `pycache_prefix`, exact expected `out/{decode_A.json, kfg_A.json}`.
  - **Job B:** exit 0, 247 `open` events (113 empty `pycache_prefix` miss probes), **0 forbidden opens**, 131 unique imports (**0 forbidden imports**), **0 forbidden events**, **0 bytecode**, exact expected `out/{decode_B.json, kfg_B.json}`.
- **Pinned Leakscan (`w10_tools/leakscan.py --sealed w8_hdirect/referee_sealed/sealed_manifest.json`):**
  - Scanned **41 files** (`campaign_v4_3_2.json`, `analyst_allowlist_v4_3_2.json`, `campaign_v4_3_2_revisions.json`, `THEOREM_v4_3_2.md`, and all 37 `USER_PACKAGE/` files), 13 sealed IDs (12 keyed): **`n_findings = 0`**, `files_flagged = []`, exit 0.

---

## 2. Naive Operator Rehearsal (Verbatim from `OPERATOR_GUIDE_KO.md` & `CHECKLIST_KO.md`)

### 2.1 Environment (`r6env.sh`), Package Verification (`check_user_package.py`), and Deprecated Refusals

- **`zsh` & `bash`:** Sourcing `tools/r6env.sh` and running `r6py $PKG/tools/check_user_package.py --registration $REG --registration-sha256 cfc2a6b2… --show` exited 0 in both shells with `37 regular files checked against 37 pins of this package`, `PACKAGE OK`, authoritative caps `{P1:21, P1b:10, P2:3, PRE:35, A:111, B:278}`, F8 thresholds `41/73/583/659/303/357`, `sim_region` `T1 ≥ 176.6 / T2 ≥ 90.6`, and **0** `pycache_prefix` leftovers.
- **Non-`r6py` guard:** Running `check_user_package.py` without `-X pycache_prefix` was refused (exit 1, reason `R5`).
- **Deprecated Copies Refused (6/6, 0 workspaces created):**
  - `w16_campaign_v4_3_1/USER_PACKAGE` (`check_user_package.py` exit 1, `s0_preflight.py` exit 1 `REFUSED (integrity): operator_chain.package 'w17_campaign_v4_3_2/USER_PACKAGE' is not this package`)
  - `w15_campaign_v4_3/USER_PACKAGE` (`check_user_package.py` exit 1, `s0_preflight.py` exit 1)
  - `w14_campaign_v4_2/package` (`s0_preflight.py` exit 1)
  - `w14_campaign_v4_2/integrate/chain` (`s0_preflight.py` exit 1 `20 run file(s) not pinned`)

### 2.2 Mandatory Rehearsal (`rehearsal_v42.py --phase all`)

- Re-blinded throwaway instance prepared cleanly from frozen `campaign_v4_3_2.json` (`leak_scan.n_unkeyed_sigma_dependent == 0`, 1,440 public leaves, 29 forbidden digests checked).
- `rehearsal_v42.py --phase all` completed in **414.2 s**, exit 0:
  - **`ok: true`**
  - **`happy: "success"`** (`10/10 CERTIFIED_CORRECT`, `0` false, `p = 1/3628800`, C1 A/B OK, leakscan clean)
  - **`n_branches_ok / n_branches = 41 / 41`** (`B01`–`B44`, including **`B44_refetch_mismatch_and_submission_swap_refused`** passing all 3 sub-scenarios: forged `ibm_job_id`, post-refetch swap, and path/hardlink refusal)
  - **`n_package_all_ok / n_package_all = 39 / 39`** (every workspace closed out & packaged with SIGMA files at `chmod 000`; `b44` workspace confirmed `outcome: "no-conclusion"`, `export.B.ok: false`, `sigma_seal: "closed ..."`, `return_sigma_seal_opened: false`, leakscan `0`, sigma hygiene `0/61 files`)
  - **`failed: []`**, **`errors: []`**, `usage_max_reads: 30`, `pycache_leftovers: 0`.

### 2.3 Verbatim Manual `--phase stubenv` Full CLI Walk

Executed every command in `OPERATOR_GUIDE_KO.md` / `CHECKLIST_KO.md` order using the verbatim printed `r6stub()` shell function (`reblind_v4x prepare` → `derive_check public` + `psi + operator` → `readback-instance` ×4 → `s0_preflight --rehearsal` → `s5_publish list` → `readback RUN_FILES` → `api_smoke offline` + `account` → `s2_backend` → `s4a_layout` → `s4b_prepare` → `s4c_audit A/B` → `s4p_order check` → `s3_probe declare/build/submit/fetch` P1, P1b, P2 → `s3c_calib build/audit/submit/fetch/evaluate` → Job A `plan/submit/fetch/analyst/readback/refetch/gate/release` → Job B `audit/submit/fetch/analyst/readback/verify/refetch/final/open` → `s5_publish list` → `s6_package`):
- **Outcome:** **`success`**, **`10/10 CERTIFIED_CORRECT`**, **`0` false certifications**, **`p = 1/3628800`** (`2.7557×10⁻⁷`), duplicate block `flag: false`, `export.A.ok == true`, `export.B.ok == true`, `c1.A.ok == true`, `c1.B.ok == true`.
- **Pre-job (`prejob_v431.py`):** Verdict `START`, `evaluators_agree: true`, `registered_evaluator.report_only.CALZXT_minus_CALZ_err = 0.0` (verified present & numeric).
- **Updated `s5_publish.py list` Labels (REHEARSE Nit 1 closed):**
  - `shots_A.sha256` → `--public-file (refetch / gate / final)` ✓
  - `shots_B.sha256` → `--public-file (refetch / final)` ✓
  - `submission_B.json` → `--public-file (verify / refetch / final / open)` ✓
  - `dupblock_B.json` → `written by \`final\` before unsealing; publish with outcome.json` ✓
  - Final `s5_publish.py list`: **18/18 READY**, 0 `not yet`.
- **Return Package (`s6_package.py`):** 133 files, leakscan exit 0 (**0 findings**), sigma hygiene **0 findings** across 63 publishable files / 60 forbidden digests, `pycache_leftovers: 0`.
- **Rehearsal Scorecard:** **0 guesses · 0 blockers · 0 majors · 0 nits (`PASS`)**.

---

## 3. Adversarial Security Verification

### 3.1 Direct Replay of V-eval7 AUDIT `V7-L2-M1` Exploits (SIGMA `chmod 000`)

Replayed directly on a snapshotted completed manual stubenv workspace right before `verify`/`refetch --job B`/`final`, with `$INST/referee_sigma/{sigma_map.json,sigma_secret.json}` locked at **`chmod 000`**:

1. **Exploit 1 (Forged `ibm_job_id = "FORGED_IBM_JOB_999"` in BOTH local `publish/submission_B.json` and `$RB/submission_B.json`):**
   - `s4p_order.py verify --public-file $RB/submission_B.json` → **exit 1**, `PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH`.
   - `s4g_referee.py refetch --job B --public-file $RB/shots_B.sha256 --public-file $RB/submission_B.json` → **exit 1**, `refetch_B.json["match"] == False`.
   - `s4g_referee.py final --public-file ×5` → **exit 0**, `outcome == "no-conclusion"`, `export.B.ok == False`, `export.B.reasons == ["EXPORT_FIDELITY_MATCH_FALSE", "EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH"]`.
   - `s4p_order.py open --public-file $RB/submission_B.json` → **exit 1**, `PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH`.
   - **SIGMA Verification:** No `referee_sealed/opened_map.json`, no `sigma_seal_opened` in `events.jsonl` or `USE_LEDGER.jsonl`, `outcome.json["sigma_seal"]` starts with `"closed"`, `chmod 000` never touched (no `PermissionError`).
2. **Exploit 2 (Clean `refetch --job B` `exit 0` `match: true`, THEN overwrite BOTH local & `$RB/submission_B.json` with `ibm_job_id = "POST_REFETCH_SWAP_888"`):**
   - `s4g_referee.py final --public-file ×5` → **exit 0**, `outcome == "no-conclusion"`, `export.B.ok == False`, `export.B.reasons == ["EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH", "EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH"]`, **SIGMA STAYS CLOSED**.
3. **Exploit 2b (Post-refetch swap keeping the real `ibm_job_id`, modifying JSON content/SHA-256):**
   - `s4g_referee.py final --public-file ×5` → **exit 0**, `outcome == "no-conclusion"`, `export.B.ok == False`, `export.B.reasons == ["EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH"]`, **SIGMA STAYS CLOSED**.

### 3.2 `V7-L2-N1` Local Path & `os.link` Hardlink Refusal Suite

- **30/30 cases refused (exit ≠ 0)** with **100% wrote-nothing verified** via full workspace SHA-256 snapshot before/after every single invocation:
  - Local `$WS/publish/{shots_A.sha256, commitments_A.txt, shots_B.sha256, commitments_B.txt, submission_B.json}` passed to `s4g_referee` (`refetch`, `gate`, `final`) and `s4p_order` (`verify`): **7/7 refused** (`outside $WS`).
  - Files inside `$INST` passed to `s4g_referee refetch` and `s5_publish readback-instance`: **2/2 refused** (`outside $INST` / `inside $INST`).
  - External `os.link` hardlinks to `$WS/publish/*` passed to `s4g_referee` (`refetch A/B`, `gate`, `final`), `s4p_order` (`verify`, `open`), and `s5_publish readback`: **17/17 refused** (`hardlink`).
  - External `os.link` hardlinks to all 4 `$INST/public/*` files passed to `s5_publish readback-instance`: **4/4 refused** (`hardlinked`).

### 3.3 Isolated `.pyc` / Byte-Tamper / Symlink Suite (8 Modified v4.3.2 Modules)

Executed in an isolated temporary mirror (`/tmp/v432_eval8_tamper`, 0 edits to repo; positive controls confirmed clean pass before mutations) covering all 8 modified v4.3.2 modules (`protocol42/referee_v42.py`, `guide/ref/s4g_referee.py`, `guide/ref/s4p_order.py`, `guide/ref/s5_publish.py`, `guide/ref/hwlib.py`, `guide/ref/verified_run.py`, `secrets/reblind_v4x.py`, `guide/ref/s0_preflight.py`):
- **32/32 core module attacks refused** (4 per module: valid-syntax byte-tamper canary, poisoned `__pycache__/*.pyc` with forged PEP-552 mtime/size, co-located `.pyc`, symlink replacement to identical bytes) by BOTH `verified_run.py` and `check_user_package.py`.
- **5/5 extra unpinned file / hook attacks refused** (`.pth`, `.py`, `.so` in `guide/ref/`, `protocol42/`, `secrets/`).
- **8/8 extra direct-trampoline & bypass attacks refused** (direct script self-re-exec post-trampoline canaries on 5 CLI scripts, instance `__pycache__` injection, `--stub-path` inside repo, direct `--r6-stage2` bypass without empty `pycache_prefix`).
- **Total:** **45/45 refused**, **0 canary executions**, **0 `pycache_prefix` leftovers**.

### 3.4 Independent C++17 CommonCrypto SHA-256 `10! × 2!` σ-Enumeration (4 Threads)

Compiled an independent C++17 verifier (`clang++ -O3 -std=c++17 -Wall -Wextra`, Apple `<CommonCrypto/CommonDigest.h>` `CC_SHA256`, 4 `std::thread` workers) checking EVERY lowercase hex token (length 12..64, both full 64-hex digests and ≥12-hex prefixes) harvested from target public files against all 10! × 2! = 7,257,600 (and 10! = 3,628,800) candidate assignments across: per-ID circuit hashes (target/kat/kf), `psi_map` (dump & canonical), `sigma_map` (dump & canonical), v2 `operator/manifest.json` (dump & canonical), `opened_map.json` (plain & `s4g_referee.py` `hwlib.dump_json` / canonical, byte-validated against actual emitted `opened_map.json`), and v4.2 second-order `RUN_FILES` inventory digest:

| Target | Publishable Files | Hex Tokens (≥12 hex) | Real SHA-256s | Time (4 th) | Real Hits | Full 64-hex Controls | 12-hex Prefix Controls |
|:--|--:|--:|--:|--:|--:|:--|:--|
| (a) Fresh v4.3.2 instance `public/` | 4 | 184 | 50,803,204 | 7.83 s | **0** | **13/13** | **13/13** |
| (b) Stopped `b44` return package | 62 | 549 | 58,060,804 | 12.72 s | **0** | **14/14** | **14/14** |
| (c) Happy manual return package | 64 | 520 | 58,060,804 | 12.93 s | **0** | **14/14** | **14/14** |
| **Total** | **130** | **1,253** | **166,924,812** *(500,774,436 incl. controls)* | **33.48 s** *(real)* | **0** | **41/41** | **41/41** |

**Result:** **0 real hits** across all 166.9M real SHA-256 evaluations; **82/82 (100%)** synthetic positive controls recovered (both full 64-hex and 12-hex truncated prefixes).
