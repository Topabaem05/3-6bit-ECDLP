# Wave 2-B Cold-Start Audit Report: Defect A2 & Defect B5

**Reviewer:** `teamwork_reviewer` (cold-start Wave 2-B, independent of Codex implementation)
**Date:** 2026-12-08
**Scope:**
- **Defect A2:** `research/r8_followup/reconcile_f1b_geoalpine/` (`reconcile_diff.py`, `run_reconcile.py`, `SOURCE_DIFF.md`, `RECONCILIATION.md`, `results.json`) vs `research/r8_followup/reeval_geoalpine/`, `research/r8_followup/verification_f1b/`, and `track_ab/verify_a2*`
- **Defect B5:** `research/r10_physics_closure/spec_plus/` (`spec_plus_dm.py`, `calibrate_spec_plus.py`, `calibrate_probes.py`, `check_probe_ideals.py`, `qasms/{PRE_Q23,PRE_CPOR,PRE_ZZ}.qasm`, `probe_spec_v44.json`, `probe_calibration_v44.json`, `probe_ideal_validation_v44.json`, `results.json`, `RESULTS.md`) vs `track_ab/verify_b5*` and `research/r6_m4_redesign/w18_campaign_v4_4/` (`campaign_v4_4_DRAFT.json`, `integrate/out/probe_calibration_2048*.json`, `integrate/tools/probe_recalib_2048.py`, `USER_PACKAGE/protocol44/{prejob_v44.py,circuits/make_pre_probes.py,circuits/PRE_ZZ.qasm}`)

---

## Executive Summary & Finding Counts (Updated for Wave 3 Re-Verification)

| Severity | Wave 2-B | Wave 3 Current | Summary |
|---|---:|---:|---|
| **Blocker** | **2** | **0** | `B5-1` **CLOSED** (`JointBranchDM(..., axes=..., spec_plus=True)`, `AUC = 1.0` on all 6 faults incl. `ZZ_30kHz` & `p_md_0.05`); `B5-2` **CLOSED** (`R4 = 0.31`, `count_min = 635`) |
| **Major** | **2** | **0** | `B5-3` **CLOSED** (control-only readouts on all 3 QASMs, `delay[32ns]` in `PRE_ZZ.qasm`, `P_ideal(0) = 1.0`); `B5-4` **PARTIALLY CLOSED -> Minor `B5-4a`** (Bonferroni `alpha_sub=0.0025` & R5–R7 FPR/TPR fixed; `operating_point` `>=` vs `"`operator": ">"` mismatch remains as Minor) |
| **Minor** | **1** | **3** | `B5-5` **CLOSED** (`r10-probe-spec-v44/1`); remaining Minors: `B5-4a` (`calibrate_probes.py:72` `>=` vs `>`), `B5-7` (stale `spec_plus_handoff.files_sha256` in un-frozen `campaign_v4_4_DRAFT.json` built before `16:23` `spec_plus` rerun; `f3_freeze.py` rebuilds at freeze), `B5-8` (`spec_plus/RESULTS.md:100` prose still says `1,024 shots` above 2,048-shot table) |
| **Nit** | **3** | **4** | `A2-1`, `A2-2`, `B5-6` (Wave 2-B), plus `B5-9` (`check_probe_ideals.py` un-deduplicated `measured` list `[1,1,1]` -> mask `6`, unused `qops=ops` & un-cached `clean` draw in `calibrate_probes.py`) |

- **Defect A2 Verdict:** **PASS (Reconciled; 0 Blockers, 0 Majors, 0 Minors, 2 Nits).**
- **Defect B5 Wave 3 Verdict:** **PASS (0 Blockers, 0 Majors, 3 Minors, 2 Nits).** All blocking physics, calibration, and ISA-readout defects (`B5-1`–`B5-3`, `B5-5`) are closed.

---

## Part 1: Defect A2 Audit (`reconcile_f1b_geoalpine/`)

### 1.1 Verification of Historical Discrepancy & Matched-Trial Reconciliation

1. **Archived discrepancy verified:**
   - `reeval_geoalpine/results.json` (`null_passrates.rule_s_index.N4_N512_eps0.2.certified_other`): `51/200 = 25.5%` (binomial SE `3.08 pp`).
   - `verification_f1b/results.json` (`RE-GEO.null_pass_rates.rule_s_B.N4_N512_eps0.2.cert_other`): `73/200 = 36.5%` (binomial SE `3.40 pp`, all 73 certifying key `1`).
   - Two-sample SE = `4.59 pp`, `z = 2.40`, two-sided normal `p = 0.0166`.
2. **Source & law equivalence verified:**
   - All SHA-256 hashes in `reconcile_f1b_geoalpine/results.json` (`sha256_scripts` and `legacy.source_sha256`) match the repository files bit-for-bit, and `reconcile_diff.compare()` reproduces `results.json["legacy"]` identically (`True`).
   - `RuleSGeo` (`geo_lib.py`) and `vrs.RuleS` (`vrs.py`) both include `d_true = 6` in candidate keys `1..6`, both use `alpha1 = alpha2 = 5e-8` for `n=7` index geometry, and both push forward the exact full-width law (`G.exact_law_uv(n, t, d)` vs `VG.exact_law_uvr(n, d, t)`). `verify_a2_results.json` independently verifies against a clean FFT implementation that `prod_vs_mine = 5.55e-17`, `ver_vs_mine = 8.33e-17`, and `prod_vs_ver = 5.55e-17`.
3. **Why the archived 200-trial runs differed & why matched 20,000-trial runs agree:**
   - `g5_null_passrate.py` and `v5_geo_nulls.py` did **not** run on matched datasets: even though both initialize `default_rng(777)`, `g5` runs `C_succ` and extra scenarios (`N1`x3, `N2`, `N3`, `N4_N294`, etc.) and uses `rng.permuted` + separate `decide(cells, 50000+q)`, whereas `v5` runs `N1`x2 + `np.argsort(rng.random(...))` + shared `rng` for `split_counts_random`. Thus the 200-replicate runs are independent Monte Carlo streams.
   - `run_reconcile.py` (`seed = 12082026`, `reps = 20,000`, matched datasets, independent D0/D1 splits): at `N4, eps=0.20`, producer wrong-key rate = `30.675%` (`6135/20000`, 95% Wilson `[30.040, 31.318]%`), verifier = `30.690%` (`6138/20000`, `[30.055, 31.333]%`), paired agreement = `98.805%`, McNemar `z = 0.194` (`p = 0.846`). Both give `0.000%` wrong-key certification at `N4 eps=0.05`, `N4 eps=0.10`, and `N5 eps=0.20`.
   - `track_ab/verify_a2_results.json` (`seed = 777001`, `reps = 20,000`, independent FFT law): at `N4, eps=0.20` with independent splits, producer = `30.085%` (`6017/20000`), verifier = `30.240%` (`6048/20000`), agreement = `98.675%`. The `0.52 pp` difference from `30.68%` (`1.13` two-sample SE of two independent 20k runs, `p ≈ 0.26`) is pure Monte Carlo sampling variance. Crucially, under **`N4_0.20_sharedsplit`**, `verify_a2.py` achieves **`100.000%` exact agreement (`20,000/20,000`, `pw = vw = 6017`)**, proving Newton vs bisection profile fitting causes zero divergence.
   - `RECONCILIATION.md` accurately explains the `25.5%` vs `36.5%` discrepancy with no remaining unexplained gap.

### 1.2 Findings in A2

- **[Nit] A2-1 — Unused symbols and hardcoded summary numbers in `run_reconcile.py`:**
  - `research/r8_followup/reconcile_f1b_geoalpine/run_reconcile.py:14,51,78`: `load_producer()` and `pairs = []` are unused; line 78 hardcodes `p≈0.974`, `z=0.194`, `p≈0.846`, and `25.6%` in the generated `RECONCILIATION.md` prose rather than reading them dynamically from `out['conditions']` (accurate for the default `20,000`-rep run with `seed=12082026`, stale if invoked with another `reps` argument). Also `RECONCILIATION.md:18` was lightly hand-edited (`epsilon 0.20` -> `ε=0.20`).
- **[Nit] A2-2 — Ineffective `swapped_arg_order_dev` check in `verify_a2.py`:**
  - `research/r6_m4_redesign/verification/v_eval9/track_ab/verify_a2.py:22-25` tests `G.exact_law_uv(n, d, t)` with `t<->d` swapped only for `d = 6`, where `t == d == 6`, producing `2.78e-17` instead of demonstrating argument-order sensitivity (testing `d != 6`, e.g. `d = 1..5`, yields `M = 2^d != 64` and fails shape equality as intended).

---

## Part 2: Defect B5 Audit (`spec_plus/` + `w18` + `verify_b5*`)

### 2.1 Verified Components (`check_probe_ideals.py` & 9-corner `SPEC+`)

1. **`PRE_*` ideal checks (`check_probe_ideals.py`):**
   - Executed `check_probe_ideals.py` with `PYTHONDONTWRITEBYTECODE=1 ... python -B`: SHA-256 of `probe_ideal_validation_v44.json` unchanged (`39fc62fcdb3c23f731f7bc3b220ff2fe6c4c87ebd95aea93c2a97f054e9881aa`), confirming `P_ideal(cell 0) = 1.0` for `PRE_Q23.qasm`, `PRE_CPOR.qasm`, and `PRE_ZZ.qasm`, with only allowed operations (`rz, sx, x, cz, id, measure, barrier, if_else`).
   - Matches `verify_b5_results.json["ideal"]` across Qiskit `Statevector`, `dmsim.run_statevector_branches`, and noiseless `JointBranchDM.campaign_law256`.
2. **9-corner `SPEC` vs `SPEC+` calibration (`calibrate_spec_plus.py` & `results.json`):**
   - Cross-checked `SpecPlusBranchDM` and `results.json` against `JointBranchDM(..., spec_plus=True)` across all 9 corners (`K-good`, `K-median`, `K-layered`, `K-slow`, `K-median-x1.5`, `K-mcm3`, `K-mcm5`, `sim_corner`, `sim_corner_slow`):
     - Max probability-vector difference across `{KF0, KF, d1, d6, d10}` x 9 corners: **`4.55e-15`**.
     - Max `SPEC_plus_P_cell0` difference vs `results.json`: **`4.55e-15`**.
     - Spot-check of `SPEC+` visibilities and `RuleS` margins (`d in {1, 6, 7}` x 9 corners): `max |dV_a| = 3.76e-14`, `max |dV_b| = 4.86e-15`, `max |d_margin| = 3.25e-15`.
     - All 90 corner-key rows in `RESULTS.md` match `results.json` with 0 mismatches.

### 2.2 Detailed Root-Cause Analysis & Findings in B5

#### **[Blocker] B5-1 — `calibrate_probes.py` is non-reproducible and silently disables both `ZZ_30kHz` phase and SPEC+ readout relaxation, causing a false negative in `w18` R7**
- **Root cause (verified directly):**
  1. `spec_plus/calibrate_probes.py:21-30` attempts to enable SPEC+ readout relaxation inside `JointBranchDM` via monkeypatches (`joint_dm.dmsim.BranchDM = SpecPlusBranchDM` and `cohlib.CohBranchDM.measure = _coh_measure_plus`), and `law()` (`line 59`) calls `joint_dm.JointBranchDM(nz, axes=axes).probs256(ops)` **without `spec_plus=True`**.
  2. For `ZZ_30kHz`, `calibrate_probes.py:45,64,107` encodes `zz_hz = 30e3` inside a 4th tuple element `('id', q, 32e-9, 2*pi*zz_hz*32e-9)` intended for `SpecPlusBranchDM.run_ops`, **without** passing `axes={'crosstalk': {'zz_khz': 30.0}}` to `JointBranchDM`.
  3. At `2026-12-08 14:36:08` (7 minutes *after* `probe_calibration_v44.json` was written at `14:29:07`), `research/r10_physics_closure/joint_mc/joint_dm.py` was refactored to route **all** `JointBranchDM` calls unconditionally through `FastJointDM`. `FastJointDM` never touches `dmsim.BranchDM` or `cohlib.CohBranchDM`, and `FastJointDM.compile_circuit` (`joint_dm.py:1338-1340`) parses `('id', q, dur, ...)` into `(OP_ID, q, dur)`, **silently discarding `op[3]` (`zz_phase`)**.
  4. Re-running `calibrate_probes.py`'s `cp.law()` today yields `max |p_clean - p_30k| = 0.0` (both give `repeat_err = 0.0172501`), i.e. `AUC ≈ 0.50` — directly contradicting `probe_calibration_v44.json` (`AUC = 1.0000000`, `count_threshold = 26`, `TPR = 1.0`). Moreover, all probes in `calibrate_probes.py` now silently run SPEC (`spec_plus=False`) rather than SPEC+.
- **Cross-module propagation into `w18_campaign_v4_4`:**
  - `w18_campaign_v4_4/integrate/tools/probe_recalib_2048.py` copied `calibrate_probes.py`'s exact broken monkeypatches and 4-tuple `'id'` pattern (`lines 29-37, 52, 66, 71, 116-117`), producing `AUC = 0.5036` (`probe_calibration_2048_specplus_circuits.json`) and `AUC = 0.5049`, `TPR = 0.004` (`probe_calibration_2048.json`).
  - Consequently, `w18_campaign_v4_4/campaign_v4_4_DRAFT.json:329-339` falsely concluded that `PRE_ZZ` cannot detect `ZZ_30kHz` (`"JointBranchDM ignores the idle ZZ phase: |dP| = 0 between clean and 30 kHz laws; only the p_md / readout part of R7 is calibrated"`).
  - **Verification with proper `axes` + `spec_plus=True`:** Calling `JointBranchDM(nz_good, axes={'crosstalk': {'zz_khz': 30.0}}, spec_plus=True).probs256(ops_zz)` genuinely yields `repeat_err = 0.072126` (vs clean `0.017255`), and a 200-realization Monte Carlo check gives **`AUC = 1.0`, `TPR = 1.0`** at both 1,024 shots (clean mean `18.06` vs 30 kHz `73.48`, threshold `27`) and 2,048 shots (clean mean `35.64` vs 30 kHz `147.58`, threshold `47`). Thus `PRE_ZZ` **does** physically detect 30 kHz ZZ under `JointBranchDM`; the failure was purely in `calibrate_probes.py` / `probe_recalib_2048.py` failing to pass `axes={'crosstalk': {'zz_khz': 30.0}}` and `spec_plus=True`.

#### **[Blocker] B5-2 — `R4` `p0_min_threshold = 0.35` in `probe_spec_v44.json` rejects 55.7% of honest in-region `K-median-x1.5` / `sim_corner` runs**
- `spec_plus/probe_spec_v44.json:16` specifies `"p0_min_threshold": 0.35` (`count_min = ceil(0.35 * 2048) = 717`, or `359` at 1,024 shots).
- Exact `SPEC+` `KF0 P(cell 0)` values (`results.json`, verified in `verify_b5_results.json` and `probe_calibration_2048.json`) are below or right at `0.35` on in-region corners:
  - `K-median-x1.5` & `sim_corner`: `P0 = 0.348364` -> honest rejection **`55.71%`** at 2,048 shots (`54.76%` at 1,024 shots).
  - `sim_corner_slow`: `P0 = 0.350347` -> honest rejection **`48.23%`** at 2,048 shots (`49.46%` at 1,024 shots).
  - `K-mcm5`: `P0 = 0.366587` -> honest rejection **`5.77%`** at 2,048 shots (`13.66%` at 1,024 shots).
  - `K-layered`: `P0 = 0.375999` -> honest rejection **`0.71%`** at 2,048 shots (`4.30%` at 1,024 shots).
- `w18_campaign_v4_4/campaign_v4_4_DRAFT.json:262-272` caught this infeasibility and overrode `p0_min_threshold` to **`0.31`** (`count_min = 635`, max in-region false alarm `1.11e-4`), leaving `probe_spec_v44.json` out of sync and unusable at `0.35`.
- Additionally, `probe_spec_v44.json:18-27` embeds a `"roc"` block for `"1024 minus count(cell 0)"` with `count_threshold = 386` (`P0 <= 0.623`, calibrated on `K-good` vs `e_ro = 0.08`), which does not correspond to `p0_min_threshold = 0.35` (`665/1024`).

#### **[Major] B5-3 — `PRE_ZZ` `'id'` gate and `PRE_Q23`/`PRE_CPOR` non-control readouts fail cross-module simulator and hardened ISA-audit compatibility**
- `xtlib.schedule()` (`research/r9_robustness/crosstalk/xtlib.py:232`) only accepts `rz, sx, x, cz, measure, if`, so `xtlib.insert_xt` / `xtlib.law256` raises `ValueError(('id', 1))` on `spec_plus/qasms/PRE_ZZ.qasm` (confirmed by `verify_b5_zz_results.json`).
- Per `w18` (`make_pre_probes.py:6-8`, `integrate/RESULTS.md:32`), Qiskit's QASM 3 importer lowers `id` to `u(0,0,0)`, which `optimization_level=1` deletes and the referee circuit audit rejects (`w18` had to rewrite `id q[1]` -> `delay[32ns] $3;` + per-gate `barrier`s). Note `t_id = 32 ns` (`80 * 32 ns = 2.56 us`) is consistent across `PRE_ZZ.qasm`, `spec_plus_dm.py`, `joint_dm.py`, and `w18` `protocol44/circuits/PRE_ZZ.qasm`.
- `spec_plus/qasms/PRE_Q23.qasm` (measures `q[3], q[4]`) and `PRE_CPOR.qasm` (measures `q[0], q[1], q[2]`) violate `w18`'s frozen hardened ISA audit (`isa_audit.PinnedRef`), which rejects measurements on any qubit other than the control (`$3`), forcing `w18` to re-author both circuits with CNOT parity transfer onto `$3` in `integrate/probe_src/`.

#### **[Major] B5-4 — `probe_spec_v44.json` threshold-operator mismatch (`>=` vs `>`), un-Bonferronized `PRE_Q23` dual thresholds, and missing R5–R7 ROC fields**
- **Operator mismatch:** `probe_spec_v44.json` does not state whether `count_threshold_by_fault` triggers on `>=` or `>`. `calibrate_probes.py:86` optimizes `np.mean(control >= threshold)`, whereas `w18` (`prejob_v44.py:133`, `probe_recalib_2048.py:94`) enforces `count > count_threshold` (1-count off-by-one ambiguity).
- **`PRE_Q23` dual-statistic / un-Bonferronized FPR:** `probe_spec_v44.json:31-45` declares `"statistic": "max q23/c34 error count"` yet provides two distinct thresholds (`"Q23_RO_0.08": 22`, `"coupler_34_e2_0.04": 36`) calibrated on two distinct observables (`(j>>4)&1` vs `j&17`), each individually at `FPR <= 0.05` (`0.037` and `0.048`). A single `max` scalar cannot be compared against two thresholds, and taking the logical OR of two tests calibrated at `<= 0.05` each allows combined clean-day FPR `> 0.05` without Bonferroni adjustment.
- **Missing ROC fields:** `probe_spec_v44.json` `probes[]` (`PRE_Q23`, `PRE_CPOR`, `PRE_ZZ`) include `auc_by_fault` and `count_threshold_by_fault` but omit `clean_day_FPR` and `TPR_at_FPR_le_0.05` (which exist in `r4_kf0_p0.roc` and `probe_calibration_v44.json`).

#### **[Minor] B5-5 — Format-tag typo `v45` instead of `v44`**
- `spec_plus/calibrate_probes.py:122,124` writes `"format": "r10-probe-calibration-v45/1"` in `probe_calibration_v44.json:2` and `"format": "r10-probe-spec-v45/1"` in `probe_spec_v44.json:2` (`v45` instead of `v44`). `campaign_v4_4_DRAFT.json:415` inherited `"schema": "r10-probe-spec-v45/1"`.

#### **[Nit] B5-6 — Minor code & verification-script hygiene items**
- `spec_plus/calibrate_probes.py:112`: dead line `clean=score_samples(rng,[],GOOD,None,'kf0') if False else None`.
- `spec_plus/calibrate_spec_plus.py:72-73`: calls `rule.margins(q_uv, d)` twice identically under `theta_min_0.05` and `theta_min_0.005` (noted in `results.json`).
- `track_ab/verify_b5.py:55-56`: empty `for ...: pass` loop and covers 7 of 9 corners (`sim_corner`, `sim_corner_slow` omitted in `verify_b5_results.json`; both verified here to `4.55e-15`).
- `track_ab/verify_b5_zz.py:12`: defines `repeat_err` as `(r & 3) != 0` rather than `((r >> 0) ^ (r >> 1)) & 1` (`ca[0] ^ ca[1]`), which additionally counts `ca[0]=1, ca[1]=1` outcomes; valid as a ZZ witness check (`0.0401 -> 0.0943`) but differs slightly from the registered R7 XOR statistic.

---

## Hygiene & Repository State Confirmation

- All Python commands were executed with `PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -B`.
- Verified **zero** `__pycache__` directories or `.pyc` files exist in `reconcile_f1b_geoalpine/`, `spec_plus/`, `track_ab/`, or `w18_campaign_v4_4/`.
- No files outside `research/r6_m4_redesign/verification/v_eval9/track_ab/REPORT_A2_B5.md` were created or modified (`probe_ideal_validation_v44.json` SHA-256 confirmed identical before and after running `check_probe_ideals.py`).

---

## Part 3: Wave 3 Re-Verification (Defect B5 & `w18` Consistency)

### 3.1 Prior Wave 2-B Findings Disposition

1. **`B5-1` (was Blocker) -> CLOSED:**
   - `spec_plus/calibrate_probes.py:48,85-86` removed the dead `dmsim.BranchDM` / `cohlib.CohBranchDM` monkeypatches, calls `JointBranchDM(nz, axes=axes, spec_plus=True).probs256(ops)`, and passes `axes={'crosstalk': {'zz_khz': 30.0}}` (`ZZ_30kHz`) and `axes={'crosstalk': {'p_md': 0.05}}` (`p_md_0.05`).
   - `w18_campaign_v4_4/integrate/tools/probe_recalib_2048.py:72,112-113` likewise passes `spec_plus=True` and explicit `crosstalk` `axes`.
   - Independent exact-channel & Monte Carlo checks confirm:
     - `spec_plus/qasms/PRE_ZZ.qasm`: clean `P(ca[0]|ca[1] != 0) = 0.029383` vs `ZZ_30kHz` `0.083826` vs `p_md_0.05` `0.077604`.
     - `w18/integrate/probe_src/PRE_ZZ.qasm`: clean `0.038790` vs `ZZ_30kHz` `0.181575` vs `p_md_0.05` `0.085672`.
     - All 6 faults (`Q23_RO_0.08`, `coupler_34_e2_0.04`, `CP_phi_0.08`, `OR_eps_sx_0.06`, `ZZ_30kHz`, `p_md_0.05`) achieve **`AUC = 1.0 >= 0.99`, `TPR = 1.0`** in both `spec_plus/probe_calibration_v44.json` and `w18/integrate/out/probe_calibration_2048.json`.
     - Bit-for-bit reproducibility verified at exact seeds (`SEED=440512`): `spec_plus` `PRE_Q23/Q23_RO_0.08/1024` reproduces `AUC=1.0, count_threshold=36, clean_day_FPR=0.002, TPR=1.0` identically; `w18` `PRE_Q23/Q23_RO_0.08` reproduces `AUC=1.0, count_threshold=54, clean_day_FPR=0.0065, TPR=1.0` identically.
2. **`B5-2` (was Blocker) -> CLOSED:**
   - `spec_plus/probe_spec_v44.json:17,21-24` sets `p0_min_threshold = 0.31`, `count_min = 635` (at 2,048 shots), `max_in_region_false_alarm = 0.00011067876092462244`, matching `w18_campaign_v4_4/campaign_v4_4_DRAFT.json:262-270` and `probe_calibration_2048.json`.
3. **`B5-3` (was Major) -> CLOSED:**
   - Re-ran `spec_plus/check_probe_ideals.py` (`P_ideal(0) = 0.9999999999999998` / `0.9999999999999996`, `only_allowed_ops = True`), and independently verified `P_ideal(0) = 1.0` via both `JointBranchDM(dmsim.Noise(), spec_plus=True).probs256` (`1.0000000000000000`) and `dmsim.run_statevector_branches` (`0.9999999999999998`) on all 3 QASMs in both `spec_plus/qasms/` and `w18/integrate/probe_src/`.
   - All 3 `spec_plus/qasms/*.qasm` files now use **control-only readout (`q[1]`)**: `PRE_Q23` (`CNOT(q4->q3)`, `CNOT(q3->q1)`, `ca[0]`), `PRE_CPOR` (`CNOT(q2->q1)`, `ca[0]`), and `PRE_ZZ` (80 `delay[32ns] q[1]` = `2.56 us`, plus `q[2]` `|+>` spectator `p_md` witness via `cb[0] = measure q[1]`, `CNOT(q2->q1)`, `ca[1] = measure q[1]`, conditional reset, then ZZ Ramsey `ca[0] = measure q[1]`).
   - **Residual circuit-wiring differences between `spec_plus/qasms/` and `w18/integrate/probe_src/`:**
     - `PRE_Q23.qasm` & `PRE_CPOR.qasm`: identical gate sequences; `spec_plus/qasms/` includes per-gate `barrier`s inline, whereas `w18` adds barriers during `make_pre_probes.py` conversion into `protocol44/circuits/`.
     - `PRE_ZZ.qasm`: `spec_plus` runs the spectator `p_md` witness *first* (`cb[0] = measure q[1]`, `CNOT(q2->q1)`, `ca[1] = measure q[1]`, reset) and the 80-`delay[32ns]` ZZ Ramsey *second* (`ca[0]`), using `delay[32ns] q[1]` directly; `w18/integrate/probe_src/PRE_ZZ.qasm` runs the ZZ Ramsey *first* (`ca[0]`) and the `p_md` witness *second* (`ca[1]`), using `id q[1]` (converted to `delay[32ns] $3` + barriers in `protocol44/circuits/PRE_ZZ.qasm`) with no `cb[0]` measurement. Both achieve `P_ideal(0) = 1.0` and `AUC = 1.0` on both `ZZ_30kHz` and `p_md_0.05` (with `w18`'s ordering yielding stronger ZZ separation `0.0388 -> 0.1816` vs `0.0294 -> 0.0838`).
4. **`B5-4` (was Major) -> PARTIALLY CLOSED (downgraded to Minor `B5-4a`):**
   - `PRE_Q23` Bonferroni (`alpha_sub = 0.0025`, single `ca[0]` parity statistic `j & 1`, `clean_day_FPR = 0.002 / 0.001`) and R5–R7 `clean_day_FPR` / `TPR_at_FPR_le_0.05` fields in `probe_spec_v44.json` are **fixed** and match `probe_calibration_v44.json["results"][...]["2048"]` identically across all 6 faults.
   - `results.json` embeds `probe_calibration_v44.json` and `probe_spec_v44.json` identically (`True`, `True`).
5. **`B5-5` (was Minor) -> CLOSED:**
   - `"format": "r10-probe-spec-v44/1"` (`probe_spec_v44.json:2`), `"format": "r10-probe-calibration-v44/1"` (`probe_calibration_v44.json:2`), and `"schema": "r10-probe-spec-v44/1"` (`campaign_v4_4_DRAFT.json:411`).

### 3.2 Remaining Wave 3 Findings (0 Blockers, 0 Majors, 3 Minors, 4 Nits total across A2 + B5)

- **[Minor] `B5-4a` — `calibrate_probes.py:72` uses `>=` while `probe_spec_v44.json` declares `"operator": ">"`:**
  - `spec_plus/calibrate_probes.py:72` (`operating_point`) computes `fpr = np.mean(control >= threshold)` and `tpr = np.mean(fault >= threshold)` while `lines 108, 113` write `"operator": ">"` into `probe_spec_v44.json`. Thus the reported `clean_day_FPR` (`0.047` on `PRE_CPOR/CP_phi_0.08` and `PRE_ZZ/p_md_0.05`; `0.050` on `KF0/1024`) corresponds to `count >= thr`, whereas `count > thr` has strictly lower FPR (`FPR(>) <= FPR(>=) <= alpha`) and still `TPR(>) = 1.0` on all 6 faults (verified on 200-realization sample: `PRE_CPOR 66` `FPR(>=)=0.050 -> FPR(>)=0.030, TPR(>)=1.0`; `PRE_ZZ 74` `FPR(>=)=0.040 -> FPR(>)=0.035/0.030, TPR(>)=1.0`). By contrast, `w18/probe_recalib_2048.py:99` uses `control > t` consistently.
- **[Minor] `B5-7` — Stale `spec_plus_handoff.files_sha256` in un-frozen `w18_campaign_v4_4/campaign_v4_4_DRAFT.json`:**
  - `campaign_v4_4_DRAFT.json:413-416` (`16:09:16`) records earlier hashes (`8c663c9f...`, `58871569...`, `88aa4fbd...`) than the final Wave 3 `spec_plus/` files written at `16:26–16:27` (`probe_spec_v44.json = a0693286...`, `probe_calibration_v44.json = eb6d84c1...`, `results.json = 0ba78837...`). Because `freeze/f3_freeze.py:31` re-runs `build_draft_registration.py` before freezing (and `prejob_v44.py` does not read `spec_plus_handoff`), this is non-blocking draft provenance staleness.
- **[Minor] `B5-8` — Stale `"1,024 shots"` prose in `spec_plus/RESULTS.md:100`:**
  - `spec_plus/RESULTS.md:100` (from `calibrate_spec_plus.py:84`) still reads `"with 1,024 shots sampled from each realization's exact JointBranchDM.probs256() law"` directly above the ROC/AUC table (`lines 104-111`), which reports the **2,048-shot** thresholds (`57, 60, 65, 64, 75, 74, 757`) alongside `KF0: 1024` (`387`).
- **[Nit] `B5-9` — Minor script hygiene in `check_probe_ideals.py` and `calibrate_probes.py`:**
  - `spec_plus/check_probe_ideals.py:24`: `measured=[int(q) for q in re.findall(...)]` does not deduplicate repeated measurements of `q[1]` (`[1, 1, 1]`), so `sum(1<<q for q in measured) == 6` (`q[1]` and `q[2]`) rather than `2` (`q[1]`); harmless here because `q[2]` also returns to `|0>`.
  - `spec_plus/calibrate_probes.py:52,99`: unused `qops=ops`; re-samples clean realizations per fault (`line 99`) instead of caching `clean` per probe (yielding `57` vs `60` on the same `PRE_Q23` `ca[0]` observable, `65` vs `64` on `PRE_CPOR`, `75` vs `74` on `PRE_ZZ`).

### Wave 3 Hygiene Confirmation
- All Wave 3 Python runs used `PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -B`.
- Zero `__pycache__` directories or `.pyc` files exist in `reconcile_f1b_geoalpine/`, `spec_plus/`, `track_ab/`, or `w18_campaign_v4_4/`.
- Only `research/r6_m4_redesign/verification/v_eval9/track_ab/REPORT_A2_B5.md` was updated by the reviewer (`check_probe_ideals.py` also refreshed `spec_plus/probe_ideal_validation_v44.json` identically during direct re-execution).
