# Campaign v4.3.2 Surgical Patch & DRAFT Verification Report (`w17_campaign_v4_3_2/integrate/`, Decision H-D8b)

- **Date:** 2026-12-08
- **Decision:** `MILESTONE_H.md` Decision **H-D8b** (surgical patch of frozen Campaign v4.3.1)
- **Status:** **`DRAFT_VERIFIED_READY_FOR_THEORY_AND_FREEZE`** (Simulation only; NOT frozen; NOT for hardware)
- **Provenance & Disclosure:** Derived from immutable frozen `w16_campaign_v4_3_1/campaign_v4_3_1.json` (`17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8`) and `w16_campaign_v4_3_1/USER_PACKAGE/` (37 files, `tree_digest = cbcc728770bd246a097aa9f6e1d248f168e4f2082b00ed7243872c9bb76846f0`). Built and verified by Antigravity (Gemini 4) after the 2026-12-08 03:03 KST Claude Opus 5.5 weekly-limit handoff; no Fable 5.2 Max re-review on v4.3/v4.3.1/v4.3.2; no human review; zero IBM contact, zero credential reads, zero `git` executions, zero direct reads of repository `referee_sealed/`.
- **Pending Main-Session Steps:** Creation of `w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md` (closing `V7-L3-M1`, `V7-L1-N1`, `V7-L3-N1`) and Freeze re-hashing (`campaign_v4_3_2.json` + `analyst_allowlist_v4_3_2.json` as 78th pin). Until then, `campaign_v4_3_2_DRAFT.json` keeps `theory.supplement` pointing to `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` (`29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043`).

---

## 1. Key Cryptographic Digests

| Artifact | Path | SHA-256 |
|:--|:--|:--|
| **DRAFT Registration** | `w17_campaign_v4_3_2/campaign_v4_3_2_DRAFT.json` | `434186d1c669f492e8a084c38848569d1370c4ab53c807ca2c77730ae6fce2fb` |
| **Package `tree_digest` (37 files)** | `w17_campaign_v4_3_2/USER_PACKAGE/` | `a40e48ce20ebb116efd63205b6d12f8a732178423c59142d5f1a4d5a848d6265` |
| **Temporary `theory.supplement`** | `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` | `29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043` |
| **Unpinned Verification Tool** | `w17_campaign_v4_3_2/integrate/tools/t_sigma_leak_enum.py` | `9365b96a3a7899fed4379e321ce67101138057a00e6a8085962cef624af39075` |
| **Frozen Base v4.3.1 (untouched)** | `w16_campaign_v4_3_1/campaign_v4_3_1.json` | `17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8` |
| **Frozen Base v4.3 (untouched)** | `w15_campaign_v4_3/campaign_v4_3.json` | `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` |

- **Pins in DRAFT:** **77/77** verified on disk (37 `w16` `USER_PACKAGE` pins replaced by 37 `w17` `USER_PACKAGE` pins; `w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json` retained until Freeze adds `analyst_allowlist_v4_3_2.json` as 78th pin). **0** stale active tokens.
- **Delta vs `w16` `USER_PACKAGE`:** **15** files modified, **22** files byte-identical (including `budget_v42.py`, `prejob_v431.py`, `rule_v42_extras.py`, `derive_check.py`, `probe_circuits/*`, `api_smoke.py`, `s2_backend.py`, `s3_probe.py`, `s3c_calib.py`, `s4a_layout.py`–`s4f_analyst.py`, `s6_package.py`, `stub_runtime_src.py`).

---

## 2. V-eval7 Finding Closure Matrix (Code / Package / Registration)

| Finding | Severity | Closure in `w17_campaign_v4_3_2/` | Verification Evidence |
|:--|:--|:--|:--|
| **`V7-L2-M1`** | **Major** | `protocol42/referee_v42.py` `export_check()` enforces `refetch.get("match") is True` (`EXPORT_FIDELITY_MATCH_FALSE`) and binds Job B `public_submission_sha256` (`EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH`) & `sub_ibm_job_id == refetch["ibm_job_id"]` (`EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH`); `s4g_referee.py final` passes `public_submissions` into `RV.preseal()`; `s4p_order.py` `verify`/`open` verify `submission_B.json` `ibm_job_id == record_B.json` `job_id` (`PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH`); new rehearsal branch `B44_refetch_mismatch_and_submission_swap_refused` tests forged `ibm_job_id` and post-refetch swap under SIGMA `chmod 000`. | `t_v432_unit.py` **13/13** `export_check` + `preseal`/`unseal` sentinel checks (`sigma_called == 0` on all attack paths, `1` on positive control) + CLI `s4p_order` `verify`/`open` checks; mandatory rehearsal **`B44`** PASS + `package_all["b44"]` PASS (`sigma_opened: false`, `opened_map: false`, `hygiene_findings: 0`, `leakscan_exit: 0`). |
| **`V7-L2-N1`** | Nit | `s4g_referee.py` `public_values()` enforces outside-`$WS`, outside-`$INST`, regular-file, and `os.path.samefile` hardlink refusal on **ALL** `--public-file` inputs (`commitments_*`, `shots_*`, `submission_*`) before reading; `require_public_submission()`, `s4p_order.load_public_submission()`, and `s5_publish.py` (`readback` & `readback-instance`) all reject hardlinks via `os.path.samefile`. | `t_v432_unit.py` **29/29** checks covering all 3 file types + hardlink/symlink/path refusals; rehearsal **`B44`** Scenario 3 PASS. |
| **`V7-L2-N2`** | Nit | Removed unreachable dead code block in `protocol42/referee_v42.py` `unseal()` after the `L1-N4` early return. | `t_v432_unit.py` AST + source check PASS; full rehearsal 41/41 PASS. |
| **`V7-L1-N2`** | Nit | Aligned `dupblock_B.json` timing text everywhere (`campaign_v4_3_2_DRAFT.json` 5 locations, `referee_v42.py`, `s4g_referee.py`, `REBLIND_V4X_RULE.json`, `reblind_v4x.py`, `RULE_V42_NOTE.md`, `OPERATOR_GUIDE_KO.md`): computed from published `decode_B.json` and written to `publish/dupblock_B.json` by `final` BEFORE SIGMA is opened, then published with `outcome.json`. | `build_draft_registration.py` stale-token audit (`0` hits) + `t_v432_unit.py` PASS. |
| **`V7-L1-N3`** | Nit | Updated `hardware_package.deprecated_copies` (added `w16_campaign_v4_3_1/USER_PACKAGE/` and updated `v4.3` -> `v4.3.2` refusal note), added C1/F13/public `submission_B`/`AUDIT_BINDING_NOT_SIGMA` to `randomisation_statistic.computed_by`, and fixed `reblind_derivation.randomisation_dependency` `(R)` -> `(U_sigma)`. | `build_draft_registration.py` + `t_v432_unit.py` **8/8** DRAFT metadata checks PASS. |
| **`V7-L2-N3`** | Nit | Updated `hwlib.py` (`CHAIN = "r6-chain-R/v4.3.2"`, `w17` probe path), `verified_run.py` L1, `s0_preflight.py` L95/L236, `referee_v42.py` L1–3, `s4g_referee.py` L14, `RULE_V42_NOTE.md` L1–9/L26/L57/L76/L215–231, `REBLIND_V4X_RULE.json`, `r6env.sh`, `check_user_package.py`, `OPERATOR_GUIDE_KO.md` (incl. L520 `"v4.3.2에서는"`, 41분기 B01–B44, `r6_v432_*`), `CHECKLIST_KO.md`. | `t_v432_unit.py` + `t_guide_cli_audit.py` (**0** stale hits, **95/95** CLI commands PASS). |
| **REHEARSE N1** | Cosmetic Nit | Updated `s5_publish.py` `TABLE`: `shots_A.sha256` -> `--public-file (refetch / gate / final)`, `commitments_A.txt` -> `--public-file (gate / final)`, `shots_B.sha256` -> `--public-file (refetch / final)`, `refetch_{A,B}.json` -> `record only (v4.3+)`. | `t_v432_unit.py` `s5.TABLE` assertions PASS. |

*(Theory-only V-eval7 findings `V7-L3-M1`, `V7-L1-N1`, `V7-L3-N1` will be closed by the main session in `w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md` before Freeze.)*

---

## 3. Verification Summary

| Suite | Verdict | Quantitative Results |
|:--|:--|:--|
| **(a) Package & Shell** | **PASS** | `check_user_package.py --show` via `r6env.sh` + `r6py`: **`PACKAGE OK` (37/37)**, `bash -n` exit `0`, `zsh -n` exit `0`, default `REG` = `campaign_v4_3_2.json`, `pycache_files = 0` |
| **(b) Unit Regression (`t_v432_unit.py`)** | **PASS** | **`67/67`** checks passed (`13` `V7-L2-M1` `export_check` + `preseal`/`unseal` sentinel, `29` `V7-L2-N1` + `s4p_order` + `s5_publish`, `25` `V7-L2-N2`/`N3`/`L1-N2`/`N3` + AST across `27` `.py` files) |
| **(c) Mandatory Rehearsal (`rehearsal_v42.py --phase all`)** | **PASS** | **`ok: true`** (`389.1 s`), `happy: "success"` (`60/60` steps, `10/10` certified, `0` false, `p = 1/3628800`, `leakscan: true`), **`41/41` branches (`B01`–`B44`)**, **`39/39` `package_all`** (SIGMA `chmod 000`, incl. `b44`), `derive_check (public+psi+operator)` PASS, `--phase stubenv` PASS, `pycache_files = 0` |
| **(d) Guide CLI Audit (`t_guide_cli_audit.py`)** | **PASS** | **`37/37`** files, **`18/18`** `verified_run.py` bootstraps, **`95/95`** guide CLI commands PASS (`0` failed), **`8/8`** Job B `submission_B.json` CLI checks PASS, **`0`** stale hits |
| **(e) Hygiene & Immutability** | **PASS** | `/tmp/v432_build_*` = `0`; `w17`/`w16`/`w15` `__pycache__`/`.pyc`/`.pyo`/symlinks = `0`; `w17/theory/THEOREM_v4_3_2.md` not created; `w16` (`17bec9b8…`, `cbcc7287…`, `29dc689a…`), `w15` (`668b8444…`, `3763be90…`), and `w13/prejob_v41.py` (`d015a0e3…`) 100% untouched |

---

## 4. Complete SHA-256 Map of `w17_campaign_v4_3_2/USER_PACKAGE/` (37 Files)

| File (relative to `w17_campaign_v4_3_2/USER_PACKAGE/`) | Status vs `w16` | SHA-256 |
|:--|:--|:--|
| `guide/CHECKLIST_KO.md` | **MODIFIED** | `daa43662e806229b69541a45701be29f87b729d2421c833cec0617afbece4f05` |
| `guide/OPERATOR_GUIDE_KO.md` | **MODIFIED** | `c19729d4db56939e9c3ede5288f50a4930dd5e5846aea16ceb8ccfdf123a587f` |
| `guide/probe_circuits/PRB_ALIGN.qasm` | identical | `f3693669f0043dbdbeec9dea57784b8b297c87380ecd418bf167c3a50ef9e2ae` |
| `guide/probe_circuits/PRB_MEMORY.qasm` | identical | `16fb90f7e5fc4fe04adb8cb6c5e8d2c19d7a40563d2f9bc39d821afa373bc8f4` |
| `guide/probe_circuits/PRB_PAT.qasm` | identical | `f48f39d8f692497182f9708d685942556c7395a66a74dba8e950de94e7ffe7a6` |
| `guide/probe_circuits/PRB_PATC.qasm` | identical | `4d37b39eab9cbac0822045b9bb6d3e84c7f2050781a147f2bcf157da039f80f9` |
| `guide/probe_circuits/make_probe_qasm.py` | identical | `9ddfb1e3b270d37ccae57f993df66a9d21295d1643bdcab41aaf7032bb45d13a` |
| `guide/probe_circuits/probe_manifest.json` | identical | `e589f2385dceddd6073f5d8315ff171d15d9eb59c40f6910189b6ebaa49a453b` |
| `guide/ref/api_smoke.py` | identical | `4034220578ee74810dc61dbdf5c63175b7555adca1f1a27a43d91d222bd73348` |
| `guide/ref/hwlib.py` | **MODIFIED** | `ab363989a28841bc6b73d3894213c0b2b7e26c28f07e83a28badcc11cfdb4abb` |
| `guide/ref/rehearsal_v42.py` | **MODIFIED** | `ade7f804e09bb2fe50a20e36120591f21282b50ced2588dcce72b112f945f398` |
| `guide/ref/s0_preflight.py` | **MODIFIED** | `d2819e6cb9ac7e2a87aa7962a484bc129e32e8edf06ec29780b9d7891a89b2b1` |
| `guide/ref/s2_backend.py` | identical | `b87bc8f031c4f41ed9edd114575e0a45a2ac4237f340b624750d0140c5da9782` |
| `guide/ref/s3_probe.py` | identical | `3ad98705d469bfffbfc2c581aeb3a9ee12f62dc64ddaab3398424de7c91f1188` |
| `guide/ref/s3c_calib.py` | identical | `b5c4d69492965ee11a4de23f37cd774ae718f974a867ecbcd9aadbb38ade9c7c` |
| `guide/ref/s4a_layout.py` | identical | `b2dc5216930b486d68880712a65fff2c3f1b78c7e558521fb237c9c9f0e26345` |
| `guide/ref/s4b_prepare.py` | identical | `d4d11bb486077d76e32407f87d2fe7512ce229cd934b0b048cdec97af82c4775` |
| `guide/ref/s4c_audit.py` | identical | `fb89c8031b6b2d17a6aed6d101493298ca49195b59dd3dba03ce383e2db690a3` |
| `guide/ref/s4d_submit.py` | identical | `8b58a5c95c6fa4c4b64ebfddeb9f0457a7f1a77587d8e0584fa5206b8d411f1f` |
| `guide/ref/s4e_fetch.py` | identical | `014fdfc090527a4cd77f6ff07cc4cdc1e305725e6ed711895f207491d0884694` |
| `guide/ref/s4f_analyst.py` | identical | `2734c17936dbcdc9d79042d2e27e06536598a28fffa0a24d217756bffca821a7` |
| `guide/ref/s4g_referee.py` | **MODIFIED** | `e009b1e5a0e7f71bd74133d7f084b6f78dae69897c54142d64215c11590d4d23` |
| `guide/ref/s4p_order.py` | **MODIFIED** | `7623986f2fa292eb559e86be9a14386283cc1433723408edd1471bcde4f4f6e3` |
| `guide/ref/s5_publish.py` | **MODIFIED** | `a7ae7eaa2d002bc21fff760ac00f22c46b60e4392add2d67bccea0ed273cfe83` |
| `guide/ref/s6_package.py` | identical | `b698d9d23075a70c01cc385a30d856a871836d8d49858715d9f1d600a4e79c38` |
| `guide/ref/stub_runtime_src.py` | identical | `76aa75cf71399fbfdd0c96e3511e03dd28e424307f4a729b70cdc49e526d1ffa` |
| `guide/ref/verified_run.py` | **MODIFIED** | `a6689985ffdf634c5ceba3e2e81388a92e277d336c20077cec8340ce28cf42ef` |
| `protocol42/budget_v42.py` | identical | `b0df45612c378f5ae0b8acdf60c9b721b1116f69db3aa1349e7ea4c056eeea26` |
| `protocol42/prejob_v431.py` | identical | `09578b656761376cc05ff75a11aaa925e512623a3ec19a6a08d2aced6b26f878` |
| `protocol42/referee_v42.py` | **MODIFIED** | `8d4777f575195da6141cb54966ff9e82a7cdb260218709b11e19be42ac0f6e4f` |
| `rule/RULE_V42_NOTE.md` | **MODIFIED** | `166cc791b2695a420c2c142447a729a60c3c2d54b81c396d7d6438e2b530c263` |
| `rule/rule_v42_extras.py` | identical | `19da13511ead6372fcafe1a03b83e8bff73157850c3a72e854d74e4520c173f5` |
| `secrets/REBLIND_V4X_RULE.json` | **MODIFIED** | `4ecaa815a149f03f84799000f674f82b254123c3ded2b6f795fd2c4c715c900b` |
| `secrets/derive_check.py` | identical | `5ac33980fa81525731595cec304293671473a15e0ed0eedc412cbf384fb10105` |
| `secrets/reblind_v4x.py` | **MODIFIED** | `19c77e1a8923a8e74900b7ae89ed1a200a8c1d302010919ddb4e23ec188c25da` |
| `tools/check_user_package.py` | **MODIFIED** | `274c4190da3d7a2f4d6683174b5313bc20567639a7b8317609c0883287434416` |
| `tools/r6env.sh` | **MODIFIED** | `334f62f2f733b8a4a20f038881e1ab5a6e47c467e21d80d81ef1079a2308c910` |
