# V-eval7 Independent Verification — PART H1, H3, H4, H5, H6, H7

- **Target registration:** `w16_campaign_v4_3_1/campaign_v4_3_1.json` (`sha256: 17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8`)
- **Analyst allow-list:** `w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json` (`sha256: c89d9212a92ab35b22099e33c921f11889f58b58a9cdb83843cc477664154b3d`)
- **Theory supplement:** `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md` (`sha256: 29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043`)
- **Date:** 2026-12-08 (simulation only; 0 IBM submissions; 0 credentials read; 0 git invocations; `referee_sealed/` never read; 0 ID->key mappings written)
- **Overall PART verdict:** **ALL 6 CRITERIA MET (`H1=MET`, `H3=MET`, `H4=MET`, `H5=MET`, `H6=MET`, `H7=MET`)**

---

## Executive Verdict Summary

| Criterion | Verdict | Key Independent Evidence |
|:--|:--|:--|
| **H1** | **MET** | `campaign_v4_3_1.json` (`17bec9b8...`), `analyst_allowlist_v4_3_1.json` (`c89d9212...`), `THEOREM_v4_3_1.md` (`29dc689a...`), and immutable baselines `w15/campaign_v4_3.json` (`668b8444...`) & `w13/prejob_v41.py` (`d015a0e3...`) verified exact. **77/77** registration pins verified on disk; **37/37** `USER_PACKAGE` files match tree digest `cbcc7287...846f0` (0 bytecode/symlinks). **100%** SHA-256 identity with frozen v4.3 across all 13/13 H-direct/KF circuits (`w8_hdirect/qasm/manifest.json` + all 13 `.qasm` files), 4/4 canaries, 4/4 pre-job circuits, 4/4 probe circuits + manifest, and all rule/analyst/KF-G/referee/audit modules. |
| **H3** | **MET** | F8 thresholds (`DNS 41/73/583/659/303/357`, `ADV 28/48/381/442/202/250`), `sim_region` (`T1 >= 176.6 us, T2 >= 90.6 us`), and `s3_probe.py` (`3ad98705...`) match `v_eval6` identically. Independent **30,000-campaign** end-to-end MC (10,000/scenario, genuine per-shot row-order C sampler, 0/200 bit-exact mismatches vs pinned modules, GOF `chi2 = 272.85`, `p = 0.211`): `K-median = 1.0000` (`>= 0.99`), `K-layered = 1.0000` (`>= 0.95`), `K-median-x1.5 = 1.0000` (`>= 0.90`); **0 false certifications** (raw and reported). |
| **H4** | **MET** *(under HONOUR)* | All **18** allowed paths enumerated directly from `campaign_v4_3_1.json`: worst cap sum **458 s <= 480 s** (`PRE=35 s` inside 480 s), worst reserve+safety **479.0 s <= 480 s**, worst R5 pess per-PUB cost **273.128 s <= 480 s**. **50,000-trial** adversarial MC on frozen `w16/budget_v42.py`: **0** hard-budget violations (`> 480 s`, max window `476.426 s`), **0** allowance violations (`> 600 s`), **0/10,000** finite in-cap diffs vs untouched `w15/budget_v42.py`. **`H4-F1` CLOSED**: **86/86** forged/invalid cap attacks refused/fail-closed (`SUBMITTED_CAP_ABOVE_REGISTERED` / `SUBMITTED_CAP_INVALID`), U2 `min(sub, reg) + tol` clamping verified (negative control confirms v4.3 was vulnerable). **`prejob_v431.py` VERIFIED**: exact `CALZXT_minus_CALZ_err` (4/4 synthetic + 10,000/10,000 MC vs 0/10,000 in v4.1), 15/15 non-finite/bool/str/None guards fail-closed (`P5_REMAINING_INVALID` / `P5_USAGE_MALFORMED`, negative control confirms v4.1 bypassed `NaN` `remaining_after_s`), exact boundaries `92/193/192` & `40.0/399.0`, **0/10,000** verdict/reason/statistics diffs vs untouched `w13/prejob_v41.py`. |
| **H5** | **MET** *(under C_tau & INT)* | `rule_v42_extras.py` v3 (`19da1351...`) byte-identical to `v_eval6`. `THEOREM_v4_3_1.md` preserves `9.0e-7/key`, `9.0e-6/campaign`, and `2/10!` randomisation bounds (independently recomputed). `p = NOT COMPUTED` verified **25/25** direct (`perm_pvalue_or_not_computed` + `target_statuses_v42`) and **10/10** end-to-end `referee_v42.unseal` `compute_p=False` fallback under injected `RuntimeError`, `TypeError`, `MemoryError`, `ZeroDivisionError`, `ValueError` with **0** verdict alterations. Independent **40,000-table** sanity null MC (10k × 4 families): **0/40,000** false certifications (CP 95% 1-sided UB `7.49e-5`), **0/10,000** KF-G alarms on noisy KF; full **418,000-table** `v_eval6` null continuity preserved under byte-identical decision-rule pins. |
| **H6** | **MET** | Isolated empty-directory runs of `analyst_v41.py` (Job A & Job B) containing ONLY the 6 allow-list `fixed_members` + `campaign_v4_3_1.json` + `shots_<job>.json` under `python -I -B -X pycache_prefix=<empty>` with `sys.addaudithook`: **0** forbidden opens outside isolated dir / stdlib / numpy, **0** repo/sealed/key/dmsim opens, **0** forbidden imports, **0** subprocess/socket events, **0** bytecode created. Frozen `w16/s4f_analyst.py` `c3_check`: **0** problems on clean pre/post, **26/26** adversarial mutations refused (`100%`). |
| **H7** | **MET** | 100% pin continuity from `v_eval6` (`0a0ec17d...`) and `verification/v_h7plus_check/results.json` (`f1e53c0d...`, verdict `CONFIRMED`, all 9 recorded input files still match disk): 39 configs `max |Δη| = 0.000472 <= 0.005`, 58 steep points `max |ΔP| = 0.01435 <= 0.05`, `N=8192 |ΔP| = 0.0000` (0 false certs), pre-job thresholds exact `92/193/192`, and `prejob_v431.py` 0/10,000 finite diffs vs untouched `w13/prejob_v41.py`. |

---

## 1. H1 & H7 Continuity + Immutable Baselines (`v1_h1_h7_continuity.py`)

### 1.1 Frozen Targets & Immutable Baselines
All 9 target and historical baseline files match their exact expected SHA-256 digests on disk at both start and end of verification:
- `w16_campaign_v4_3_1/campaign_v4_3_1.json`: `17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8` (OK)
- `w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json`: `c89d9212a92ab35b22099e33c921f11889f58b58a9cdb83843cc477664154b3d` (OK)
- `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md`: `29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043` (OK)
- `w15_campaign_v4_3/campaign_v4_3.json`: `668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48` (UNTOUCHED)
- `w15_campaign_v4_3/theory/THEOREM_v4_3.md`: `3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0` (UNTOUCHED)
- `w15_campaign_v4_3/analyst_allowlist_v4_3.json`: `d865c36b03d4f004667b4c0f0c72d305f110d71262ddb91c45851c6bab561004` (UNTOUCHED)
- `w14_campaign_v4_2/campaign_v4_2.json`: `6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3` (UNTOUCHED)
- `w13_campaign_v4_1/campaign_v4_1.json`: `ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487` (UNTOUCHED)
- `w13_campaign_v4_1/protocol/prejob_v41.py`: `d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1` (UNTOUCHED)

### 1.2 Pin Table & `USER_PACKAGE` Tree Verification
- **Registration pins:** **77/77** match exact disk SHA-256 (`freeze.pins_rehashed.n_pins == len(pins) == 77`, closing `L1-M1`).
- **`w16_campaign_v4_3_1/USER_PACKAGE/`:** **37/37** regular files, all pinned, 0 bytecode/symlinks, aggregate tree digest `cbcc728770bd246a097aa9f6e1d248f168e4f2082b00ed7243872c9bb76846f0` matches `hardware_package.package_tree.digest`.

### 1.3 100% Continuity of Delivery / Circuit / Rule / Simulator Pins (v4.3 -> v4.3.1)
- **H-direct / KF delivery (4 pins + 13/13 `.qasm` files):** `w8_hdirect/qasm/manifest.json` (`6071e3fc...`), `compile_hdirect.py` (`cd6daf66...`), `kf_build.py` (`096eb0d7...`), `lib_hdirect_T5_by_table.json` (`0b67e786...`), plus all **13/13** QASM files on disk (`W83CG7..W8Z6UM`) match manifest hashes identically.
- **Canaries (4/4):** `CALA`, `CALB`, `CALC`, `CALD` byte-identical across v4.3, v4.3.1, and disk.
- **Pre-job circuits (4/4):** `KF0`, `CALZ`, `CALT`, `CALZXT` byte-identical across v4.3, v4.3.1, `calibration_prejob.pubs`, and disk.
- **Probe circuits (4/4 + manifest + generator):** `PRB_ALIGN`, `PRB_MEMORY`, `PRB_PAT`, `PRB_PATC`, `probe_manifest.json`, `make_probe_qasm.py` byte-identical between `w15/USER_PACKAGE` and `w16/USER_PACKAGE`.
- **Core decision / analyst / audit modules (18/18):** `rule_s_v3.py` (`b1f699dd...`), `prereg_rule_s_v3.json` (`f579e5e8...`), `analyst.py` (`08e870bb...`), `analyst_view.json` (`b9c31ea2...`), `analyst_v41.py` (`071ae9f7...`), `kfg_v41.py` (`e4ecfae1...`), `rule_v42_extras.py` (`19da1351...`), `s3_probe.py` (`3ad98705...`), `export_shots.py`, `referee.py`, `referee_v4.py`, `referee_v41.py`, `pub_order_v41.py`, `operator_v41.py`, `circuit_audit.py`, `isa_audit.py` — all **100% SHA-256 identical** between frozen v4.3 and frozen v4.3.1.
- **Cross-references:**
  - `verification/v_eval6/results.json` (`0a0ec17d...`, matches `design_screens` pin): `REACHED (in-model, conditionally)`, `H1=MET`, `H7=MET`.
  - `verification/v_h7plus_check/results.json` (`f1e53c0d...`, matches `v_eval6` input hash, all **9/9** recorded inputs still match disk): `verdict = CONFIRMED`, 39 configs `max |Δη| = 0.000472 <= 0.005`, 58 steep points `max |ΔP| = 0.01435 <= 0.05`, `N=8192 |ΔP| = 0.0000` (`0` false certifications), pre-job exact thresholds `92 / 193 / 192`.

---

## 2. H3 End-to-End OC Verification on Frozen `campaign_v4_3_1.json` (`v2_h3_oc.py`)

### 2.1 Pin & Law-Table Verification
- **F8 thresholds:** `F8_do_not_start_counts = {first_1: 41, first_0: 73, pooled_0: 583, pooled_1: 659, fresh_0: 303, fresh_1: 357}` and `F8_other_placement_counts = {first_1: 28, first_0: 48, pooled_0: 381, pooled_1: 442, fresh_0: 202, fresh_1: 250}` — exact match to `v_eval6` and verified via `s3_probe.probe_constants(c431)`.
- **`sim_region`:** `t1_min_us = 176.6`, `t2_min_us = 90.6`, `cz_error_max = 0.00335`, `readout_error_max = 0.05`, `sq_error_max = 0.000375` — exact match to `v_eval6`.
- **`s3_probe.py` SHA-256:** `3ad98705d469bfffbfc2c581aeb3a9ee12f62dc64ddaab3398424de7c91f1188` — exact match to `v_eval6`.
- **Law cross-check:** Precomputed exact law tables (`laws_independent.npz`) cross-checked against `w8_hdirect/out/laws_dmsim.npz`, `w8_hdirect/out/kf0_laws_dmsim.npz`, and `w11_campaign_v4/out/cal_laws_x4.npz` (label-invariant multiset bijection for targets, no ID->key mapping recorded): max abs diff `<= 2.16e-14` across all 3 scenarios.
- **Row-order sampler validation:** Temporary C alias-table sampler (`xoshiro256**`, independent seed `20261208431000`, deleted after run):
  - 1,000,000-shot chi-squared GOF on `K-median-x1.5` key 1: `chi2 = 272.85`, `df = 255`, `p = 0.2112`.
  - Bit-exact cross-check vs pinned `analyst.order_guard`, `rule_s_v3.counts_from_cells`, `kfg_v41.split_counts`, `s3_probe.f8_counts` (200 draws) and `prejob_v431.evaluate` (50 full PRE exports): **0 mismatches across all checks**.
  - `pub_order_v41` `new_seed -> commitment -> derive_order -> verify` on frozen v4.3.1 Job B ID list: **200/200 PASS**.

### 2.2 Independent 10,000-Campaign/Scenario End-to-End MC Results

| Scenario | Layout & `sim_region` | Target | `P(all 10 correct, 0 false, valid)` | Wilson 95% CI | CP 95% 2-sided CI | P1 DNS / ADV | PRE DNS | Gate A STOP | Job B INVALID | Partial | False (Raw / Rep) | Min True Pair Margin | Max Wrong Pair `log E` | Max KF-G `log E` | Verdict |
|:--|:--|--:|--:|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|
| `K-median` | PASS / PASS | >= 0.99 | **1.0000** (10,000/10,000) | `[0.9996, 1.0000]` | `[0.9996, 1.0000]` | 0 / 0 | 0 | 0 | 0 | 0 | **0 / 0** | `+121.28` | `-29.20` | `-18.88` | **MET** |
| `K-layered` | PASS / PASS | >= 0.95 | **1.0000** (10,000/10,000) | `[0.9996, 1.0000]` | `[0.9996, 1.0000]` | 0 / 0 | 0 | 0 | 0 | 0 | **0 / 0** | `+35.01` | `-18.80` | `-19.85` | **MET** |
| `K-median-x1.5` | PASS / PASS | >= 0.90 | **1.0000** (10,000/10,000) | `[0.9996, 1.0000]` | `[0.9996, 1.0000]` | 0 / 0 | 0 | 0 | 0 | 0 | **0 / 0** | `+1.93` | `-12.10` | `-18.51` | **MET** |

- **Totals:** **30,000** full end-to-end campaigns (**300,000** raw target tables), **0** false certifications (raw and reported; Clopper-Pearson 95% 1-sided UB `9.99e-5`), **0** false KAT certifications, **0** KF certifications.

---

## 3. H4 Hard Budget + `H4-F1` Closure + `prejob_v431.py` (`v3_h4_budget_prejob.py`)

### 3.1 All 18 Allowed Paths & Registration Consistency
Enumerated all **18** allowed paths (16 prefixes of the 4 declared probe sets `P1 [+P1b] [+P2] -> PRE -> A -> B` plus campaign job-graph paths `A`, `A->B`) directly from `campaign_v4_3_1.json`:
- **Worst path:** `P1->P1b->P2->PRE->A->B`
  - Cap sum: **458 s <= 480 s** (`21 + 10 + 3 + 35 + 111 + 278`; `PRE = 35 s` inside 480 s, `outside_campaign = false`, `counted_in_480 = true` for all 6 jobs).
  - Reserve sum: **469 s** (`P2 reserve = 14 s`); **Reserve + Safety (`10 s`) = 479.0 s <= 480 s**.
  - Independently recomputed R5 pessimistic per-PUB expected cost: **273.128051 s <= 480 s** (matches `budget.paths` and `budget.jobs` across all 18 paths).
- `budget.jobs`, `jobs`, `calibration_prejob.budget`, `operator_chain.settings.probe_jobs`, and `budget.minimum_remaining_allowance_s` (`P1`: 465/480/484/499 s, `PRE`: 439 s, `A`: 399 s, `B`: 283 s) are 100% consistent.

### 3.2 50,000-Trial Adversarial Monte Carlo & 10,000-Input v4.3 Parity
- **50,000 adversarial trials** directly calling frozen `w16/USER_PACKAGE/protocol42/budget_v42.py` (`b0df4561...`):
  - Included 12,500 two-attempt rolling-window trials, 10,000 duplicate-job prior usage trials, 10,847 unreported/NaN/±inf/negative/bool/string usage injections, lagging dashboard allowance readings, and adversarial cap overruns (`8,522` stopped by U2, `3,351` stopped by U1 PRE/P2, `45,294` stopped by `before()`, `6,266` reached Job B).
  - **Hard-budget violations (`> 480 s` under HONOUR):** **0 / 50,000** (max observed rolling-window actual usage: **476.426 s**).
  - **Allowance violations (`> 600 s` under HONOUR):** **0 / 50,000**.
- **Behavioral parity vs untouched `w15/USER_PACKAGE/protocol42/budget_v42.py` (`a4d6b47e...`):** **0 / 10,000 diffs** across `counted_usage`, `honoured`, `after`, `before`, `rep_delay_max_s`, and `f9_ratio_max` on finite in-cap inputs.

### 3.3 `H4-F1` Independent Attack & Closure
- Attacked frozen `w16/budget_v42.py` across **86** adversarial cases:
  - **Forged `submitted_cap > registered_cap`** (`reg+0.001`, `reg+1`, `500`, `1e9` across all 6 jobs `P1..B` and valid/overrun/None usages, plus `before()` executed history): **100% refused** (`honoured -> False`, `after -> "SUBMITTED_CAP_ABOVE_REGISTERED"`, `before -> submit=False, reason="SUBMITTED_CAP_ABOVE_REGISTERED"`).
  - **Invalid `submitted_cap`** (`NaN`, `+inf`, `-inf`, `-1`, `-100.0`, `True`, `False`, `None`, `"111"`): **100% fail-closed** (`counted_usage` raises `BudgetError`, `honoured -> False`, `after -> "SUBMITTED_CAP_INVALID"`, `before -> submit=False, reason="SUBMITTED_CAP_INVALID"`).
  - **U2 threshold clamping (`min(submitted_cap, registered_cap) + tol`):** verified exact at boundary (`<=` passes, `+1e-6` fails) across `A (100)`, `B (274)`, `PRE (20)`, `P1 (15)`, `P2 (2)`.
  - **Negative control:** Confirmed untouched `w15/budget_v42.py` was vulnerable (`honoured(A, 200, 150.0) == True`, `after(R43, "A", 200, 150.0) == "continue"`). **`H4-F1` is cleanly CLOSED.**

### 3.4 `prejob_v431.py` Independent Verification (`09578b65...`)
- **Synthetic `report()` `CALZXT_minus_CALZ_err` exactness (4/4 cases):**
  - `(CALZ 1%, CALZXT 3%) -> 0.02` (`|err| < 1e-15`), `(2.5%, 0.5%) -> -0.02`, `(0%, 4%) -> 0.04`, `(1.5%, 1.5%) -> 0.0`; absent in untouched `w13/prejob_v41.py` (0/4).
- **Non-finite / malformed guards (15/15 fail-closed):**
  - `remaining_after_s` in `{NaN, +inf, -inf, True, False, "450"}` -> `DO_NOT_START` with `P5_REMAINING_INVALID` (`None` -> `P5_REMAINING_NOT_GIVEN`).
  - `usage_s` in `{NaN, +inf, -inf, -1.0, True, False, "10"}` -> `DO_NOT_START` with `P5_USAGE_MALFORMED` (`None` -> `P5_USAGE_NOT_REPORTED`).
  - **Negative control:** Confirmed untouched `w13/prejob_v41.py` bypassed `remaining_after_s = NaN` and returned `START`!
- **Exact threshold boundaries:** `S_leak` (92 START / 93 `P2_LEAKAGE`), `S_q0` (193 START / 194 `P3_NONQND_Q0`), `S_q1` (192 START / 193 `P4_NONQND_Q1`), `P5` (`40.0 / 399.0` START; `40.0001` `P5_CAP_NOT_HONOURED`; `398.9999` `P5_USAGE_WINDOW`).
- **10,000-draw multinomial parity vs untouched `w13/prejob_v41.py`:** **0 / 10,000 diffs** in `verdict`, `reasons`, `statistics`, and all other `report_only` fields (`START = 6,552`, `DO_NOT_START = 3,448` covering P2/P3/P4/P5); `CALZXT_minus_CALZ_err` present in **10,000/10,000** v4.3.1 runs (`max_err = 0.0`) and **0/10,000** v4.1 runs.

---

## 4. H5 False-Certification Control & `p = NOT COMPUTED` (`v4_h5_false_cert.py`)

### 4.1 Pin Identity & Analytic Bounds
- `w16/USER_PACKAGE/rule/rule_v42_extras.py` v3 (`19da13511ead6372fcafe1a03b83e8bff73157850c3a72e854d74e4520c173f5`) is byte-identical to `w15/USER_PACKAGE/rule/rule_v42_extras.py` and `v_eval6`.
- `THEOREM_v4_3_1.md` (`29dc689a...`) preserves per-key `9.0 × 10⁻⁷`, campaign `9.0 × 10⁻⁶`, randomisation `2/10!`, and `NOT COMPUTED` fallback.
- Independently recomputed from pinned `rule_s_v3.py` & `rule_v42_extras.py`: `alpha1 = alpha2 = 1e-7`, `max(alpha2, 9*alpha1) = 9.0e-7`, `10 * 9.0e-7 = 9.0e-6`; exact rook/permanent `p(10/10, 0 false) = 1/3628800`, `p(9/10, 0 false) = 1/3628800`, `p(8/10, 0 false) = 1/1814400 = 2/10! <= 1e-6`, `p(8/10, 1 false) = 1/362880 = 10/10! > 1e-6`.

### 4.2 `p = NOT COMPUTED` Fault Injection
Tested all 5 required exception classes (`RuntimeError`, `TypeError`, `MemoryError`, `ZeroDivisionError`, `ValueError`):
- **Direct injection (`perm_pvalue_or_not_computed` & `target_statuses_v42` across 5 outcome shapes):** **25/25 PASS** (`computed = False`, `p = "NOT COMPUTED"`, `error_type` recorded, per-target statuses & campaign outcome 100% unchanged).
- **End-to-end `referee_v42.unseal` `compute_p=False` fallback (synthetic valid Job A + Job B on `success` and `partial (DUPLICATE_KEY)`):** **10/10 PASS** (`reason = "P_COMPUTATION_RAISED_IN_target_statuses_v42"`, `p = "NOT COMPUTED"`, per-target statuses, `n_certified_correct`, `n_false_reported`, `flags`, and `outcome` 100% unchanged).

### 4.3 40,000-Table Independent Sanity Null Check (+ 418,000-Table `v_eval6` Continuity)

| Null Family | Tables | False Certs | Indep Rejects | KF-G Alarms | Max `log E_I` | Max Pair `min log E` | Max KF-G `log E` |
|:--|--:|--:|--:|--:|--:|--:|--:|
| 1. Uniform (`U(0..255)`) | 10,000 | **0** | 0 | 0 | `-3.29` | `+1.55` | `-17.39` |
| 2. Marginal product (`p_a ⊗ p_b`) | 10,000 | **0** | 0 | 0 | `-19.75` | `+1.56` | — |
| 3. Wrong-key noisy (`K-med/lay/x1.5`) | 10,000 | **0** | — | — | — | `-12.55` (wrong keys) | — |
| 4. Noisy KF (`K-med/lay/x1.5`) | 10,000 | **0** | 0 | **0** | `-19.02` | `+6.60` | `-20.85` |
| **Total (V-eval7 sanity)** | **40,000** | **0** | — | **0** | — | — | — |

- Clopper-Pearson 95% 1-sided upper bound on V-eval7 40,000-table sanity run: `7.49e-5`.
- **Full `v_eval6` continuity:** Because `rule_s_v3.py`, `prereg_rule_s_v3.json`, `kfg_v41.py`, and `rule_v42_extras.py` v3 are 100% byte-identical to frozen v4.3, `v_eval6`'s 418,000-table null verification (`0/418,000` false certifications, CP 95% 1-sided UB `7.17e-6`, `0/278,146` KF-G alarms) carries over intact.

---

## 5. H6 Analyst Isolation & `s4f_analyst.py` `c3_check` (`v5_h6_isolation.py`)

### 5.1 Isolated Empty-Directory Runs under `sys.addaudithook`
Copied ONLY the 6 `fixed_members` from `analyst_allowlist_v4_3_1.json` (`analyst.py`, `rule_s_v3.py`, `prereg_rule_s_v3.json`, `analyst_view.json`, `kfg_v41.py`, `analyst_v41.py`), frozen `campaign_v4_3_1.json`, and synthetic `shots_A.json` / `shots_B.json` into fresh empty directories under `/tmp/v431_eval7_h_iso/` and executed `analyst_v41.py` via `python -I -B -X pycache_prefix=<empty>` with minimal env and a `sys.addaudithook` monitor:

| Job | Return Code | Audit Events (`open` / `import` / `dir`) | Files Opened in Isolated Dir | Forbidden Opens | Forbidden Imports | `subprocess` / `socket` | Bytecode (`iso` / `prefix`) | Output Status |
|:--|--:|:--|:--|--:|--:|:--|:--|:--|
| `A` | 0 | 404 (`255` / `140` / `9`) | Exact 8 inputs + `out/decode_A.json`, `out/kfg_A.json` | **0** | **0** | **0 / 0** | **0 / 0** | `complete=True`, `canary_ok=True`, `kf_alarm=False`, `kfg_alarm=False` |
| `B` | 0 | 404 (`255` / `140` / `9`) | Exact 8 inputs + `out/decode_B.json`, `out/kfg_B.json` | **0** | **0** | **0 / 0** | **0 / 0** | `complete=True`, `canary_ok=True`, `kf_alarm=False`, `kfg_alarm=False` |

### 5.2 `w16/USER_PACKAGE/guide/ref/s4f_analyst.py` `c3_check` Adversarial Suite
- Clean pre-run directory: **0 problems** (PASS).
- Clean post-run directory (`out/decode_A.json`, `out/kfg_A.json`): **0 problems** (PASS).
- Adversarial mutations tested (**26/26 REFUSED, 100%**):
  - Extra files (3): `extra.txt` pre/post, `sealed_map.json` pre.
  - Symlinks (3): extra symlink pre, allowed file replaced by symlink, symlink inside `out/`.
  - Bytecode (5): `__pycache__` top-level & in `out/`, `.pyc` top-level & in `out/`, `.pyo` top-level.
  - Modified files (8): 1-byte tamper on **every single one** of the 8 allowed files (`analyst.py`, `analyst_v41.py`, `analyst_view.json`, `campaign_v4_3_1.json`, `kfg_v41.py`, `prereg_rule_s_v3.json`, `rule_s_v3.py`, `shots_A.json`).
  - Missing files (2): missing `kfg_v41.py`, missing `shots_A.json`.
  - Unexpected directories & special files (3): `out/` pre-run, `other_dir/` post-run, FIFO named pipe (`os.mkfifo`).
  - Post-run `out/` tampering (2): extra `out/leak.json`, missing `out/kfg_A.json`.

---

## 6. Cleanup & Hygiene Confirmation

- All `/tmp/v431_eval7_h_*` scratch directories deleted (`tmp_leftovers = 0`).
- **0** `__pycache__` / `.pyc` / `.pyo` files in `w16_campaign_v4_3_1/`, `w15_campaign_v4_3/`, or `verification/v_eval7_parts/H134567/`, and **0** bytecode files created anywhere in the repository during this session.
- Immutable baselines and all target registration files verified untouched at end of run (`end_hashes_ok = True`).
- No IBM communication, no credentials accessed, no git commands run, `referee_sealed/` never read.
