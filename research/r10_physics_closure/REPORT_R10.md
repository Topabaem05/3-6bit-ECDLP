# R10 Physics Closure & F1b Reconciliation Report (`A2`, `B3`, `B4`, `B5`)

**Scope & Provenance Notice:** All results in this report are **simulation- and model-derived** under explicitly stated noise, channel, and device-variation assumptions (zero IBM Quantum / hardware shots were executed). Every decision metric is evaluated using the pinned protocol code in `w17_campaign_v4_3_2/` and converged `w18_campaign_v4_4/`.

---

## 1. Executive Summary

1. **A2 (`research/r8_followup/reconcile_f1b_geoalpine/`):** Reconciled the archived `25.5%` (`51/200`) vs `36.5%` (`73/200`) wrong-key certification discrepancy on Aoki `N4` ($\epsilon=0.20, N=512$). The 11.0-percentage-point gap was not a bug or candidate-exclusion mismatch (`d_true=6` is included in both), but finite-sample variation between two short independent 200-replicate Monte Carlo streams (`two-sample SE = 4.59 pp`, `z = 2.40`, `p = 0.0166`). Across **20,000 matched datasets per condition**, Producer (`RuleSGeo`) and Verifier (`vrs.RuleS`) agree at **`30.675%` vs `30.690%`** (`98.805%` paired agreement, McNemar `z = 0.194`, `p = 0.8461`) at `N4, eps=0.20`, and **`0.000%` vs `0.000%`** wrong-key certifications at `N4 eps in {0.05, 0.10}` (`100.000%` agreement) and `N5 eps=0.20` (`98.775%` agreement).
2. **B3 (`research/r10_physics_closure/joint_mc/`):** Built `FastJointDM` / `JointBranchDM` (C99 split-complex B-last kernel + compiled schedule segments, matching all 5 single-axis reference simulators and an unoptimized 4-axis reference to `max|dP| <= 3.331e-16`), and simulated **`1,000` daily device realizations × `10` campaigns × `4` regimes (`4,000` device-days, `40,000` paired campaigns)** against the converged `w18_campaign_v4_4/` protocol (`R4 count_min=635`, `PRE_Q23=54`, `PRE_CPOR=69`, `PRE_ZZ=101` `mask_any`, `role="kf"` `kf_p_v15_max=0.28`):
   - **Localized `e01 >= 0.45` 1-PUB fault closure:** `v4.3.2` leaked `833/10,000` raw and **`31/10,000` (`0.003100 [0.002100, 0.004200]`)** reported false certifications; converged `v4.4` reduced both raw and reported false certifications to **`0/10,000` (`0.000000`, passes `<= 9e-6`)**.
   - **Guard calibration & `PRE` selectivity:** Setting `role="kf"` (`kf_p_v15_max=0.28`) completely eliminated `R3_MG` `KF` false alarms (`A_r3_mg = 0` across all 4 regimes). Because `w18` calibrated `54/69/101` at `K-good` (`alpha_pre <= 0.01`) while `H9s`/`H8` center at `K-median`, `PRE` selectively admits `K-good`-like days (`P(START) = 0.1613` on `Screened_Good_H9s` with **`P(success | START) = 97.27%`** vs `79.43%` in `v4.3.2`) and cuts QPU usage sharply on `Adverse` and sub-`K-good` days.
3. **B4 (`research/r10_physics_closure/qutrit_leakage/`):** Built exact `48 x 48` (`3`-level `{|0>,|1>,|2>}` control × `2^4` work register) `QutritLeakageDM` with CPTP `reset()` ops (`reset_ctrl_sop`, `reset_work_sop`; Choi min-eig `>= -1e-13`, trace error `<= 1e-13`). Across `p_leak in {0, 5e-4, 1e-3, 3e-3}` (`1,000` campaigns / `16,000` tables per design per level), `H-direct` preserves Class (ii) margin (`min_margin = 0.0706` at `p_leak = 3e-3`), whereas `L-direct` violates Class (ii) (`min_margin = -0.0181` at `p_leak = 3e-3`). False certifications remain **`0/10,000`** tables and **`0/1,000`** campaigns across all levels and both rule versions, while `KF0` detects `p_leak = 3e-3` at `99.3%` (`S_leak`) / `100.0%` (`v4.4`).
4. **B5 (`research/r10_physics_closure/spec_plus/` & `w18` 2,048-shot calibration):** Quantified exact in-measurement $T_1/T_2$ relaxation (`SpecPlusBranchDM`) across all 9 `SPEC` corners (visibility drops `<= 0.0063`, `K-median` min Class (ii) margin `0.10344 -> 0.10239`), lowered `R4 KF0 P(cell 0)` to `0.31` (`count_min = 635` at `2,048` shots; max in-region `SPEC+` FPR `1.11e-4`), and validated deterministic-zero (`P_ideal(0) = 1.0`) control-only probes `PRE_Q23`, `PRE_CPOR`, and `PRE_ZZ` achieving **`AUC = 1.0`** across all 6 faults (`Q23_RO_0.08`, `coupler_34_e2_0.04`, `CP_phi_0.08`, `OR_eps_sx_0.06`, `ZZ_30kHz`, `p_md_0.05`).

---

## 2. Defect A2 — F1b GeoAlpine `RuleSGeo` vs `vrs.RuleS` Reconciliation

**Source:** `research/r8_followup/reconcile_f1b_geoalpine/{RECONCILIATION.md, results.json}`

- **Archived 200-Rep Discrepancy Root Cause:** Archived runs (`51/200 = 25.5%` Producer vs `73/200 = 36.5%` Verifier on `N4`, $\epsilon=0.20, N=512$) were independent 200-replicate draws, not matched datasets (`Producer SE = 3.08 pp`, `Verifier SE = 3.40 pp`, two-sample `SE = 4.59 pp`, `z = 2.40`, two-sided `p = 0.0166`). Both engines include `d_true = 6` in candidates `{1..6}` and count certifications of keys $\neq 6$; safeguarded Newton (40 iter) vs bisection (80 iter) and independent split RNG streams induce `< 1.2%` per-dataset split-lottery discordance with zero systematic bias.
- **20,000-Replicate Matched-Dataset Verification (`N = 512`):**

| Law | $\epsilon$ | Producer Wrong-Key (95% Wilson) | Verifier Wrong-Key (95% Wilson) | Paired Agreement | McNemar `z` (`p`) |
|---|---:|---:|---:|---:|---:|
| `N4` | `0.05` | `0.000%` `[0.000, 0.019]%` | `0.000%` `[0.000, 0.019]%` | `100.000%` (`20,000/20,000`) | `0.000` (`1.0000`) |
| `N4` | `0.10` | `0.000%` `[0.000, 0.019]%` | `0.000%` `[0.000, 0.019]%` | `100.000%` (`20,000/20,000`) | `0.000` (`1.0000`) |
| `N4` | `0.20` | `30.675%` (`6,135/20,000`) `[30.040, 31.318]%` | `30.690%` (`6,138/20,000`) `[30.055, 31.333]%` | `98.805%` (`19,761/20,000`) | `0.194` (`0.8461`) |
| `N5` | `0.20` | `0.000%` (`0/20,000`) `[0.000, 0.019]%` | `0.000%` (`0/20,000`) `[0.000, 0.019]%` | `98.775%` (`19,755/20,000`) | `0.000` (`1.0000`) |

*(At `N5, eps=0.20`, true key `6` was certified in `5,132` Producer and `5,127` Verifier trials, ~`25.6%`, with `0` wrong-key certifications.)*

---

## 3. Defect B3 — 4-Axis Joint Simultaneous Campaign MC (`v4.3.2` vs Converged `v4.4`)

**Source:** `research/r10_physics_closure/joint_mc/{j0_selftest.py, RESULTS.md, results.json}`

- **Simulator Exactness (`j0_selftest.py`):** `JointBranchDM` matches `dmsim.BranchDM` (`2.220e-16`), `HBranchDM` (`1.665e-16`), `CohBranchDM` (`2.220e-16`), `XtBranchDM` (`3.331e-16`), `DriftDM` (`1.665e-16`), and unoptimized 4-axis reference (`1.665e-16`), with CPTP trace error `3.331e-16`, min eigenvalue `1.011e-08`, and `d1` (`tol=1e-3`) runtime `0.5476 s`.
- **Campaign MC Setup (`4,000` Device-Days, `40,000` Paired Campaigns, `1,600`-Replicate Device-Cluster 95% CIs, `runtime = 877.73 s`):**
  - Converged `w18` configuration: `R4 count_min = 635` (`0.31`), `PRE_Q23 = 54` (`mask=16`), `PRE_CPOR = 69` (`mask=16`), `PRE_ZZ = 101` (`mask=48` `ca[0]|ca[1]`), and `rule_v44_guards.all_guards(..., role="kf")` (`kf_p_v15_max = 0.28`, strict `p_v15_max = 0.1129` on targets/KATs).

| Regime | Protocol | `P(START)` (95% CI) | `P(success)` (95% CI) | `P(success \| START)` | Raw FC | Reported FC (95% CI) | QPU s/camp (base / pess) |
|---|---|---:|---:|---:|---:|---:|---:|
| `Screened_Good_H9s` | `v4.3.2` | `0.9873` `[0.9800, 0.9940]` | `0.7842` `[0.7582, 0.8087]` | `79.43%` | `0.000000` | `0.000000` `[0, 0]` | `94.35 / 214.64` |
| `Screened_Good_H9s` | `v4.4` | `0.1613` `[0.1426, 0.1814]` | `0.1569` `[0.1384, 0.1768]` | **`97.27%`** | `0.000000` | `0.000000` `[0, 0]` | `34.23 / 79.47` (`+60.12 / +135.17` saved) |
| `Typical_H8` | `v4.3.2` | `0.5070` `[0.4760, 0.5370]` | `0.3553` `[0.3250, 0.3829]` | `70.08%` | `0.000000` | `0.000000` `[0, 0]` | `50.90 / 115.74` |
| `Typical_H8` | `v4.4` | `0.0298` `[0.0220, 0.0376]` | `0.0277` `[0.0201, 0.0350]` | **`92.95%`** | `0.000000` | `0.000000` `[0, 0]` | `20.49 / 48.67` (`+30.41 / +67.07` saved) |
| `Adverse` | `v4.3.2` | `0.6540` `[0.6250, 0.6850]` | `0.0424` `[0.0311, 0.0539]` | `6.48%` | `0.000000` | `0.000000` `[0, 0]` | `32.01 / 73.42` |
| `Adverse` | `v4.4` | `0.0000` `[0.0000, 0.0000]` | `0.0000` `[0.0000, 0.0000]` | `—` | `0.000000` | `0.000000` `[0, 0]` | `11.12 / 26.70` (`+20.88 / +46.72` saved) |
| `Localized_e01_ge_045` | `v4.3.2` | `0.9780` `[0.9690, 0.9860]` | `0.0457` `[0.0410, 0.0506]` | `4.67%` | `0.083300` (`833/10k`) | **`0.003100`** (`31/10k`) `[0.002100, 0.004200]` | `94.24 / 214.38` |
| `Localized_e01_ge_045` | `v4.4` | `0.1549` `[0.1367, 0.1738]` | `0.0043` `[0.0031, 0.0057]` | `2.78%` | **`0.000000`** (`0/10k`) | **`0.000000`** (`0/10k`) `[0, 0]` | `33.37 / 77.52` (`+60.87 / +136.86` saved) |

- **Key Diagnostic Takeaways (`w18` Integration Context):**
  1. `role="kf"` (`kf_p_v15_max = 0.28`) completely resolved the prior Wave 2 `KF_MARGINAL_COLLAPSE` false alarms under 4-axis `ZZ + phi_cz + Z-detuning` (`A_r3_mg = 0` across all 4 regimes), while `w18` `guards_calibration_v44.json` and `rules_null_50k.json` independently confirm `0` residual false certifications across iid/window `e01 >= 0.45` stress (`wrong_v4_all = 0` everywhere) and `0 / 50,000` (`95% Wilson <= 7.68e-5`) on `marginal_skewed_product` and `noisy_kf` nulls.
  2. Why `v4.4 P(START)` is selective on `H9s` (`0.1613`) and `H8` (`0.0298`): `w18/integrate/out/probe_calibration_2048.json` calibrated `54 / 69 / 101` against `K-good` (`alpha_pre <= 0.01`, `36.7 / 50.1 / 79.3` mean hits), whereas `K-median` (`H9s`/`H8` baseline) already averages `55.4 / 77.4 / 116.2` probe hits. Consequently, `PRE` acts as a strict quality filter passing `K-good`-grade realizations (achieving `97.3%` post-start campaign success on `H9s` and `93.0%` on `Typical_H8`) while saving `+20.9` to `+60.9` base QPU s (`+46.7` to `+136.9` pess QPU s) per campaign on degraded/adverse days.

---

## 4. Defect B4 — Qutrit `|2>` Leakage & Conditional-Reset Misclassification

**Source:** `research/r10_physics_closure/qutrit_leakage/{qutrit_dm.py, q0_selftest.py, RESULTS.md, results.json}`

- **CPTP `reset()` & Simulator Validation:** `QutritLeakageDM` models the exact `48 x 48` Hilbert space (`3`-level control `{|0>,|1>,|2>}` × `16`-state work register) under `K-median` noise (`p21=0.9`, `p_residue=0.01`, `T_L=T1/2=132.5 us`, `leak_cz=phase(pi/2)`). Both `reset_ctrl_sop(p_residue)` and `reset_work_sop(p_residue)` are verified CPTP via Choi PSD (`min_eig >= -1e-13`), circuit trace error `<= 1e-13`, and reduction to `dmsim.BranchDM` (`p_leak=0`).
- **8-Round `H-direct` vs `L-direct` Sweep (`1,000` campaigns / `16,000` tables per design per `p_leak`):**

| `p_leak` | `H` $\eta$ (loss) | `L` $\eta$ (loss) | `H` Margin (min / mean) | `L` Margin (min / mean) | `H` `b3` $D_4^c$ | `L` `b3` $D_4^c$ | `H` / `L` Final `|2>` | `H` / `L` Gated Succ (`v4.4`) | `KF0` Det (`S_leak` / `v4.4`) | Table & Camp FC |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `0` | `0.1656` (`0.0000`) | `0.0871` (`0.0000`) | `0.0988 / 0.1171` | `0.0376 / 0.0565` | `0.21696` | `0.25416` | `0.00000 / 0.00000` | `1.000 / 1.000` | `0.000 / 0.000` | `0/10k` / `0/1k` |
| `5e-4` | `0.1572` (`-0.0084`) | `0.0799` (`-0.0072`) | `0.0935 / 0.1117` | `0.0335 / 0.0517` | `0.22245` | `0.25908` | `0.05267 / 0.07577` | `1.000 / 1.000` | `0.000 / 0.000` | `0/10k` / `0/1k` |
| `1e-3` | `0.1490` (`-0.0166`) | `0.0733` (`-0.0137`) | `0.0885 / 0.1065` | `0.0292 / 0.0445` | `0.22764` | `0.26359` | `0.10229 / 0.14490` | `1.000 / 0.687` | `0.000 / 0.000` | `0/10k` / `0/1k` |
| `3e-3` | `0.1199` (`-0.0457`) | `0.0529` (`-0.0341`) | **`0.0706`** `/ 0.0883` | **`-0.0181`** `/ 0.0084` | `0.24565` | `0.27821` | `0.27373 / 0.36639` | `0.000 / 0.000` | `0.993 / 1.000` | `0/10k` / `0/1k` |

*(Persistent sensitivity `p_leak = 3e-3, T_L = inf, leak_cz = dephase`: `H-direct` min margin `0.0697` vs `L-direct` `-0.0382`. `L-direct` enters Class (ii) violation at `p_leak = 3e-3`, while `H-direct` retains margin `0.0706` (`>= 0.0697`), and `KF0` blocks `p_leak = 3e-3` at `99.3%–100.0%`.)*

---

## 5. Defect B5 — `SPEC+` In-Measurement Relaxation & `R4–R7` Probe Calibration

**Source:** `research/r10_physics_closure/spec_plus/{RESULTS.md, results.json, probe_spec_v44.json, probe_calibration_v44.json}` & `research/r6_m4_redesign/w18_campaign_v4_4/integrate/out/probe_calibration_2048.json`

- **`SPEC` vs `SPEC+` (Exact In-Measurement $T_1/T_2$ Relaxation Over `t_meas`):**
  - Across all 9 `SPEC` corners (`K-good`, `K-median`, `K-layered`, `K-slow`, `K-median-x1.5`, `K-mcm3`, `K-mcm5`, `sim_corner`, `sim_corner_slow`), adding `t_meas` relaxation slightly lowers mean $V_a$ by `<= 0.0069` (`0.4969 -> 0.4900` on `K-slow`, `0.3501 -> 0.3438` on `sim_corner_slow`), shifts min `RuleS` Class (ii) margin by `<= 0.0021` (`0.10344 -> 0.10239` on `K-median`; `0.03099 -> 0.02974` on `sim_corner_slow`), and slightly increases `KF0 P(cell 0)` via $|1\rangle \to |0\rangle$ decay during measurement (`0.48522 -> 0.48593` on `K-median`, `0.34724 -> 0.34836` on `K-median-x1.5`).
- **`R4 KF0 P(cell 0)` Threshold Update (`0.35 -> 0.31`, `count_min = 635` at `2,048` shots):**
  - `K-median-x1.5` and `sim_corner` sit at `SPEC+ P(cell 0) = 0.34836 < 0.35`, so a `0.35` rule would reject `~56%` of valid `sim_corner` days. Setting **`R4 = 0.31` (`count_min = 635`)** keeps the worst in-region `SPEC+` false alarm at **`1.11e-4`** (`<= 1.2e-4`) while preserving `AUC = 1.0` (`spec_plus` `1,024` / `2,048` `KF0` ROC `AUC = 1.0`).
- **Control-Only `R5–R7` Probe Calibration (`2,048` shots, `2,000` clean vs `2,000` fault `JointBranchDM(..., spec_plus=True)` realizations in `w18`):**

| Probe (`w18` Rule) | Score Predicate (`expected_cell = 0`) | Fault Stress Condition | `AUC` (`2,048` shots) | `w18` Threshold | Clean-Day FPR (`K-good`) | `TPR` |
|---|---|---|---:|---:|---:|---:|
| `PRE_Q23` (`R5_Q23`) | `mask_any(16)` (`ca[0] == 1`) | `Q23_RO_0.08` | `1.0000` | `54` | `0.0065` | `1.000` |
| `PRE_Q23` (`R5_Q23`) | `mask_any(16)` (`ca[0] == 1`) | `coupler_34_e2_0.04` | `1.0000` | `54` | `0.0065` | `1.000` |
| `PRE_CPOR` (`R6_CPOR`) | `mask_any(16)` (`ca[0] == 1`) | `CP_phi_0.08` | `1.0000` | `69` | `0.0075` | `1.000` |
| `PRE_CPOR` (`R6_CPOR`) | `mask_any(16)` (`ca[0] == 1`) | `OR_eps_sx_0.06` | `1.0000` | `69` | `0.0075` | `1.000` |
| `PRE_ZZ` (`R7_ZZ_PMD`) | `mask_any(48)` (`ca[0] \| ca[1] != 0`) | `ZZ_30kHz` | `1.0000` | `101` | `0.0100` | `1.000` |
| `PRE_ZZ` (`R7_ZZ_PMD`) | `mask_any(48)` (`ca[0] \| ca[1] != 0`) | `p_md_0.05` | `1.0000` | `101` | `0.0100` | `1.000` |

All three `PRE_*.qasm` probe circuits pass ideal computational-basis verification (`P_ideal(0) = 1.0`), use `delay[32ns]` (`80` ops = `2.56 us` Ramsey idle in `PRE_ZZ`), and place all measurements strictly on the control qubit (`$3` / `q[1]`).
