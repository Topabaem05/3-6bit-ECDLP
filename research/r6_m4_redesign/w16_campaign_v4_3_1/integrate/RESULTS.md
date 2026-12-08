# Campaign v4.3.1 Integration Results (Decision H-D8a)

- **Date:** 2026-12-08 (simulation & stubs ONLY; zero IBM contact; zero credentials read; zero `git` commands)
- **Status:** `DRAFT_VERIFIED_READY_FOR_THEORY_AND_FREEZE` (`campaign_v4_3_1_DRAFT.json` + `.sha256` built and verified; `theory.supplement` temporarily points to frozen `w15_campaign_v4_3/theory/THEOREM_v4_3.md` `3763be90…` until main-session `THEOREM_v4_3_1.md` + Freeze)
- **Provenance:** Built from READ-ONLY copies of frozen `w15_campaign_v4_3/USER_PACKAGE/` (36 files) and `w13_campaign_v4_1/protocol/prejob_v41.py` (`d015a0e3…`). Earlier v4.1/v4.2 and initial v4.3 fixers authored by Claude Opus 5.5; v4.3 completion, V-eval6, and this v4.3.1 build performed by Antigravity (Gemini 4) after the 2026-12-08 03:03 KST weekly-limit handoff. Cross-model AI verification only; no Fable 5.2 Max re-review on v4.3/v4.3.1; no human review.

## 1. Registration & Package Digests

| Artifact | Path | SHA-256 |
|:--|:--|:--|
| Base registration (untouched) | `w15_campaign_v4_3/campaign_v4_3.json` | `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` |
| **DRAFT registration** | `w16_campaign_v4_3_1/campaign_v4_3_1_DRAFT.json` | **`e7926956b8a69b4d03cc75af7c8f960d1cf4b68530a457166db06a9979fbea07`** |
| Temporary `theory.supplement` (untouched) | `w15_campaign_v4_3/theory/THEOREM_v4_3.md` | `3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0` |
| `USER_PACKAGE/` tree digest (37 files) | `w16_campaign_v4_3_1/USER_PACKAGE/` | **`cbcc728770bd246a097aa9f6e1d248f168e4f2082b00ed7243872c9bb76846f0`** |
| Unpinned σ-enumeration tool | `w16_campaign_v4_3_1/integrate/tools/t_sigma_leak_enum.py` | `9365b96a3a7899fed4379e321ce67101138057a00e6a8085962cef624af39075` |

- **Total registration pins:** `76` (`37` `w16_campaign_v4_3_1/USER_PACKAGE/` files + `39` shared w7–w15 pins; old `w15/USER_PACKAGE/*` and `w13/prejob_v41.py` removed; `all_pins_verified_on_disk: true`; `stale_active_tokens: 0`).

## 2. Summary of Implemented Fixes (V-eval6 `AUDIT`, `H4-F1`, `REHEARSE N1–N3`)

1. **`L2-M2` (Public `submission_B.json` verification):**
   - `guide/ref/s4g_referee.py`: `public_values()` accepts downloaded `submission_<job>.json` strictly outside `$WS` and `$INST` (symlink-safe via `H.inside` `realpath`) and valid JSON object; `require_public_submission()` is required by `refetch --job B` and `final` (when Job B data exist), compares SHA-256 against local `publish/submission_B.json` (failing closed without writing anything with `PUBLIC_SUBMISSION_B_MISMATCH` on divergence), verifies `ibm_job_id` in `refetch`, and reads strictly from the downloaded public copy.
   - `guide/ref/s4p_order.py`: `verify` and `open` require `--public-file` (or `--public-submission`) outside `$WS`/`$INST`, check SHA-256 against local `publish/submission_B.json`, and run `pub_order_v41.verify` strictly on the downloaded public copy.
   - `guide/ref/s5_publish.py` & `tools/r6env.sh`: attempt readbacks moved to `$RB` (strictly outside `$WS` and `$INST`); `s5_publish.py readback` enforces outside `$WS`/`$INST`.
   - `guide/ref/rehearsal_v42.py`: readbacks moved to `<base>/readback/<ws_name>` outside `$WS`/`$INST`; added 40th branch **`B43_public_submission_B_mismatch_refused`** verifying fail-closed refusal (missing, inside `$WS`, tampered) across `verify`, `refetch --job B`, `final`, and `open`.
2. **`H4-F1` (`protocol42/budget_v42.py` direct post-hoc defense-in-depth):**
   - `counted_usage()`, `honoured()`, `after()`, and `before()` reject non-finite / `NaN` / `inf` / bool / negative / non-numeric `submitted_cap` (`SUBMITTED_CAP_INVALID` / `False` / `BudgetError`) and non-finite `S_L`.
   - `submitted_cap > registered_cap` fails closed (`honoured=False`, `after="SUBMITTED_CAP_ABOVE_REGISTERED"`, `before` refuses), and the U2 cap-not-honoured threshold is clamped to `min(submitted_cap, registered_cap) + tol`.
   - 100% identical to v4.3 on all finite `submitted_cap <= registered_cap` (verified across 10,000 + 1,000 random parity trials with 0 diffs).
3. **`protocol42/prejob_v431.py` (L82 key bug + `NaN` guard):**
   - Copied from untouched `w13_campaign_v4_1/protocol/prejob_v41.py` (`d015a0e3…`) into `w16_campaign_v4_3_1/USER_PACKAGE/protocol42/prejob_v431.py` (37th pinned file).
   - Fixed L82 in `report()` (`"CALZ_err_rate"` and `"CALZXT_err_rate"`) so `CALZXT_minus_CALZ_err` is emitted accurately.
   - Added `math.isfinite` / non-bool validation on `remaining_after_s` (`DO_NOT_START`, `P5_REMAINING_INVALID`) and `usage_s` (`P5_USAGE_MALFORMED`); aligned `s3c_calib.py:independent_evaluate`, `hwlib.py`, and `check_user_package.py`.
   - 10,000-draw random finite parity with `w13/prejob_v41.evaluate()` == **0 diffs** (thresholds `92/193/192` unchanged).
4. **`L1-N3`, `L1-N4`, `L2-N3`, `L2-N5`, `REHEARSE N3`:**
   - `hwlib.py`: `submit_job()` refuses Job B if ANY burn record exists in `USE_LEDGER.jsonl` except an identical-attempt `targets_job_submission_intent` (`L1-N3`); updated `CHAIN` and `DEFAULT_SETTINGS["probe_circuits"]["dir"]` to `w16_campaign_v4_3_1` (`L2-N3`).
   - `referee_v42.py:unseal()` & `s4g_referee.py:final`: do NOT call `open_sigma()` (SIGMA stays closed, no `opened_map.json` written) whenever Gate A stops, Job B fails C1/F13, or `psi_phase` marks Job B `INVALID` (`L1-N4`).
   - `s4d_submit.py` stdout hint fixed to `next: s4e_fetch.py --ws $WS fetch --job <J>` (`REHEARSE N3`); `verified_run.py`, `api_smoke.py`, `s4a_layout.py` docstrings aligned (`L2-N5`); `tools/r6env.sh` default `REG` points to `campaign_v4_3_1.json`.
5. **Documentation & Metadata Cleanups (`L2-N1`, `L2-N2`, `L2-N4`, `L3-M1`, `L3-M3`, `REHEARSE N1–N2`):**
   - `OPERATOR_GUIDE_KO.md` & `CHECKLIST_KO.md`: fixed L580 Korean mistranslation (`L2-N1`), added §0.0 R9 Out-of-Model Risk Summary Box (`L3-M1`), added Claude Opus 5.5 → Antigravity (Gemini 4) provenance & no-human-review / no-Fable-v4.3+ notice (`L3-M3`), updated paths to `w16_campaign_v4_3_1`, replaced `"v4.2 값"` with `"v4.3.1"` (`L2-N4`), added `--public-file $RB/submission_B.json` to all `s4p_order`/`s4g_referee` commands (`L2-M2`), updated §1.2(d) to `$RH/inst_manual` (`REHEARSE N1`), used relative `research/r6_m4_redesign/MILESTONE_H.md` (`REHEARSE N2`), updated counts to 37 files and 40 branches (`B01–B43`).
   - `rule/RULE_V42_NOTE.md` & `secrets/REBLIND_V4X_RULE.json`: updated to frozen v4.3.1 status, `THEOREM_v4_3_1.md`, provenance notice, and `w16_campaign_v4_3_1/integrate/tools/t_sigma_leak_enum.py`.

## 3. Verification Results (All Run on DRAFT `e7926956b8a6…`)

| Suite | Result | Details |
|:--|:--|:--|
| **(a) Package & Shell** | **PASS** | `check_user_package.py --show`: `37/37` `PACKAGE OK`; `bash -n` & `zsh -n` on `r6env.sh` exit `0`; `0` files in `$R6_PYCACHE` |
| **(b) Unit & Parity (`t_v431_unit.py`)** | **PASS** | `L2-M2` (`16/16`), `H4-F1` (`10,000 + 1,000` parity trials, `0` diffs), `prejob_v431` (`10,000` finite draws vs `prejob_v41` + `200` `s3c_calib` parity draws, `0` diffs, exact `CALZXT_minus_CALZ_err`, `NaN`/`inf`/bool -> `P5_REMAINING_INVALID`), `L1-N3` (`4/4` burn cases), `L1-N4` (`5/5` cases, `0` sentinel calls), `docs_and_nits` (`14/14`) |
| **(c) Mandatory Rehearsal (`rehearsal_v42.py --phase all` + `stubenv`)** | **PASS** | `reblind_v4x prepare` + `derive_check --mode public --mode psi --mode operator` PASS; `rehearsal_v42.py --phase all`: `ok: true` (`389.5 s`), happy `10/10` certified / `0` false (`p = 1/3628800`), **40/40** branches (`B01–B43`) PASS (incl. `B27/B27b/B28/B29` `sigma_closed: true`, `B30` `partial (DUPLICATE_KEY)`, `B43` `public_submission_B_mismatch_refused`), **38/38** `package_all` PASS with SIGMA `chmod 000`, `stubenv` PASS, `0` files in `$R6_PYCACHE` |
| **(d) Guide CLI `argparse` Audit (`t_guide_cli_audit.py`)** | **PASS** | `37/37` regular files, `18/18` CLI scripts have `verified_run.py` bootstrap, **`95/95`** `OPERATOR_GUIDE_KO.md` CLI commands pass `argparse`, **`8/8`** `L2-M2` commands pass `--public-file $RB/submission_B.json`, `0` stale hits |
| **Hygiene & Untouched Baselines** | **PASS** | `0` `/tmp/v431_build_*` leftovers; `0` `__pycache__`/`.pyc`/symlinks in `w16_campaign_v4_3_1/`; `w15/campaign_v4_3.json`, `w15/USER_PACKAGE/` (36/36), `w15/theory/THEOREM_v4_3.md`, and `w13/protocol/prejob_v41.py` 100% byte-identical |

## 4. All 37 Pinned `w16_campaign_v4_3_1/USER_PACKAGE/` Files

| # | Path (relative to `research/r6_m4_redesign`) | SHA-256 |
|--:|:--|:--|
| 1 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/CHECKLIST_KO.md` | `3ecc73d563bf8fd129521136258b9c614139835919c0b287144d3c84a3bcb3b4` |
| 2 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md` | `a633f68b8c9c42ec3215d5e4551cb97ad7d951702b38109a86f024898ebc7de0` |
| 3 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/PRB_ALIGN.qasm` | `f3693669f0043dbdbeec9dea57784b8b297c87380ecd418bf167c3a50ef9e2ae` |
| 4 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/PRB_MEMORY.qasm` | `16fb90f7e5fc4fe04adb8cb6c5e8d2c19d7a40563d2f9bc39d821afa373bc8f4` |
| 5 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/PRB_PAT.qasm` | `f48f39d8f692497182f9708d685942556c7395a66a74dba8e950de94e7ffe7a6` |
| 6 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/PRB_PATC.qasm` | `4d37b39eab9cbac0822045b9bb6d3e84c7f2050781a147f2bcf157da039f80f9` |
| 7 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/make_probe_qasm.py` | `9ddfb1e3b270d37ccae57f993df66a9d21295d1643bdcab41aaf7032bb45d13a` |
| 8 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/probe_manifest.json` | `e589f2385dceddd6073f5d8315ff171d15d9eb59c40f6910189b6ebaa49a453b` |
| 9 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/api_smoke.py` | `4034220578ee74810dc61dbdf5c63175b7555adca1f1a27a43d91d222bd73348` |
| 10 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/hwlib.py` | `27d280373d48ad3e82d292f4de4fe83ed809165d01b8171d280750840a9c80de` |
| 11 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/rehearsal_v42.py` | `bd406950667232651453ce9d33058fd65809c1de11467a08fb4ef9d9debcc641` |
| 12 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s0_preflight.py` | `c367979c505a58fdf6dba31d9e45ef9c9d856f2a19695b4e84f63691d250631d` |
| 13 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s2_backend.py` | `b87bc8f031c4f41ed9edd114575e0a45a2ac4237f340b624750d0140c5da9782` |
| 14 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s3_probe.py` | `3ad98705d469bfffbfc2c581aeb3a9ee12f62dc64ddaab3398424de7c91f1188` |
| 15 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s3c_calib.py` | `b5c4d69492965ee11a4de23f37cd774ae718f974a867ecbcd9aadbb38ade9c7c` |
| 16 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4a_layout.py` | `b2dc5216930b486d68880712a65fff2c3f1b78c7e558521fb237c9c9f0e26345` |
| 17 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4b_prepare.py` | `d4d11bb486077d76e32407f87d2fe7512ce229cd934b0b048cdec97af82c4775` |
| 18 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4c_audit.py` | `fb89c8031b6b2d17a6aed6d101493298ca49195b59dd3dba03ce383e2db690a3` |
| 19 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4d_submit.py` | `8b58a5c95c6fa4c4b64ebfddeb9f0457a7f1a77587d8e0584fa5206b8d411f1f` |
| 20 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4e_fetch.py` | `014fdfc090527a4cd77f6ff07cc4cdc1e305725e6ed711895f207491d0884694` |
| 21 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4f_analyst.py` | `2734c17936dbcdc9d79042d2e27e06536598a28fffa0a24d217756bffca821a7` |
| 22 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4g_referee.py` | `9b8427cdae588e1c99f3645e18a052b2c9785fce3e2b62144db084ecd0f8f4e6` |
| 23 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4p_order.py` | `c163771c905b89d57140423cf5335b7ee94bf3f32c6be41b3ab4713d34208cd7` |
| 24 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s5_publish.py` | `ed40d0faf35e8d6e491a71e8f2fcc235ea3a39cf8a3b83a2a174c583bdec9006` |
| 25 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s6_package.py` | `b698d9d23075a70c01cc385a30d856a871836d8d49858715d9f1d600a4e79c38` |
| 26 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/stub_runtime_src.py` | `76aa75cf71399fbfdd0c96e3511e03dd28e424307f4a729b70cdc49e526d1ffa` |
| 27 | `w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/verified_run.py` | `f446d5364eb5e40c998cf3dc4215730f076a93faf92a6259b6680991653416e1` |
| 28 | `w16_campaign_v4_3_1/USER_PACKAGE/protocol42/budget_v42.py` | `b0df45612c378f5ae0b8acdf60c9b721b1116f69db3aa1349e7ea4c056eeea26` |
| 29 | `w16_campaign_v4_3_1/USER_PACKAGE/protocol42/prejob_v431.py` | `09578b656761376cc05ff75a11aaa925e512623a3ec19a6a08d2aced6b26f878` |
| 30 | `w16_campaign_v4_3_1/USER_PACKAGE/protocol42/referee_v42.py` | `40aff31e09d816a163b738a36b12378f41148e8fbb06f74bd41b676e6baf7264` |
| 31 | `w16_campaign_v4_3_1/USER_PACKAGE/rule/RULE_V42_NOTE.md` | `3ce41649dc862ac1f94deef597286869dfa575e7837ee663fe2d864fb6adc005` |
| 32 | `w16_campaign_v4_3_1/USER_PACKAGE/rule/rule_v42_extras.py` | `19da13511ead6372fcafe1a03b83e8bff73157850c3a72e854d74e4520c173f5` |
| 33 | `w16_campaign_v4_3_1/USER_PACKAGE/secrets/REBLIND_V4X_RULE.json` | `bbd6a8fd0f948768bd656daca72d2834f82c1ae23731159c5f259de7fc206053` |
| 34 | `w16_campaign_v4_3_1/USER_PACKAGE/secrets/derive_check.py` | `5ac33980fa81525731595cec304293671473a15e0ed0eedc412cbf384fb10105` |
| 35 | `w16_campaign_v4_3_1/USER_PACKAGE/secrets/reblind_v4x.py` | `b2f49c8c75ac863ea66b01f1717e1ef48f49173cab550a6fb0563b23d1326b84` |
| 36 | `w16_campaign_v4_3_1/USER_PACKAGE/tools/check_user_package.py` | `d04bf169a9aaab06beab916ad74675f9d942794a5cf709314bc5eb9d628a812e` |
| 37 | `w16_campaign_v4_3_1/USER_PACKAGE/tools/r6env.sh` | `fbcea8596a535a3fbcef283614fe8ac4b52731f14c1da6d8955d02acc0ee656d` |
