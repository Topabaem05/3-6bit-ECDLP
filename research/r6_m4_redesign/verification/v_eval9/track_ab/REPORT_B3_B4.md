# B3/B4 Independent Cross-Verification

Scope: B3/B4 verification artifacts in this directory. Target implementation files were read-only.

## Reproduction commands

```sh
cd /Users/topamini/code/양자연구
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B research/r6_m4_redesign/verification/v_eval9/track_ab/verify_b4.py analyze
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B research/r6_m4_redesign/verification/v_eval9/track_ab/verify_b3.py 10 d3,KF,CALB
```

B4 analyzed all 88 `b4_laws/*.npz` files. B3 used 10 sampled days in each regime and circuits `d3`, `KF`, `CALB`. `FastJointDM` ran with its C99 kernel active.

## B3 parity

| Regime | hetero | coherent | drift | XT-only | 4-axis vs naive | C99 vs NumPy | sum error | negative mass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Screened_Good_H9s | 2.11e-15 | 6.55e-15 | 6.74e-15 | 1.99e-15 | 6.19e-15 | 1.44e-15 | 2.98e-13 | 0.00e+00 |
| Typical_H8 | 2.00e-15 | 4.33e-15 | 5.08e-15 | 1.29e-15 | 3.89e-15 | 6.11e-16 | 3.85e-13 | 0.00e+00 |
| Adverse | 1.30e-15 | 7.19e-15 | 4.86e-15 | 8.92e-16 | 6.36e-15 | 7.49e-16 | 1.74e-13 | 0.00e+00 |
| Localized_e01_ge_045 | 1.03e-15 | 5.11e-15 | 7.05e-15 | 1.69e-15 | 6.94e-15 | 1.19e-15 | 3.08e-13 | 0.00e+00 |

Maximum reference deviation was 7.19e-15. The 4-axis vs naive and C99 vs NumPy checks cover the first three days per regime; hetero, coherent, drift, and XT comparisons cover all 10. There was no negative probability mass; maximum normalization error was 3.85e-13.

`verify_b3_kf_results.json` reports joint four-axis `p(v=15)` above the single-axis cutoff `0.1129` in 16.7% / 18.3% / 35.0% / 18.3% of draws for Screened Good H9s / Typical H8 / Adverse / localized fault. The recalibrated KF counterfactual raises Screened Good H9s `P(success)` from 0.4643 to 0.6466 at `P(START)=0.7109`, with zero observed localized false certifications. For localized fault, v4.3.2 reports 31 / 10,000 false certifications; v4.4 and v4.4_kf_v15_recal report 0 / 10,000. The recalibrated result is diagnostic, not a replacement calibration.

## B4 independent law comparison

The 48×48 independent simulator matches producer aggregates for leak levels 0, 0.0005, 0.001, and 0.003: maximum absolute `eta_mean` delta 2.43e-12, maximum absolute class-II margin min/mean delta 7.22e-14, across H-direct and L-direct. Across all 88 laws, parity maxima were `uv/probs` 1.41e-13, reduced work density matrix 2.29e-13, control populations 9.34e-13, stage occupancy 7.05e-13, trace error 9.53e-13; minimum eigenvalue -1.74e-17.

| Leak p | H eta mean | L eta mean | H margins min/mean | L margins min/mean | H FC v4.3.2/v4.4 | L FC v4.3.2/v4.4 |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0.165644 | 0.087078 | 0.098774 / 0.117070 | 0.037629 / 0.056467 | 0/0 | 0/0 |
| 0.0005 | 0.157196 | 0.079918 | 0.093548 / 0.111662 | 0.033504 / 0.051734 | 0/0 | 0/0 |
| 0.001 | 0.149031 | 0.073343 | 0.088550 / 0.106512 | 0.029212 / 0.044550 | 0/0 | 0/0 |
| 0.003 | 0.119930 | 0.052930 | 0.070617 / 0.088256 | -0.018074 / 0.008405 | 0/0 | 0/0 |

Independent 10,000-table checks recorded zero false certifications for both versions at every leak level. L-direct certified counts fall at higher leak: 9,753/9,701 at p=0.001 and 2,456/2,454 at p=0.003 (v4.3.2/v4.4).

The independent control-relaxation map agrees with the producer within 1.67e-16. Checked Choi eigenvalues were at numerical zero; TP error was at most 2.22e-16.

## Findings

### Blocker

- None.

### Major

- **B3: KF marginal cutoff crosses its calibration boundary.** The `p(v=15) <= 0.1129` threshold triggers 1,909 `A_r3_mg` blocks in Screened Good H9s and 3,406 in Typical H8, substantially reducing honest-campaign power. The `v4.4_kf_v15_recal` diagnostic restores power while retaining zero observed localized false certifications.

- **B4: explicit `QutritLeakageDM.reset()` is not CPTP.** Its Kraus completeness error is 0.9949874; trace after reset is 2.0 at zero residue and 1.9949874 at residue 0.01. The control implementation also mishandles the leaked level. Audited H/L/KF/KF0 circuits do not invoke the explicit `reset` opcode; they use conditional `if` + `sx`/`x` reset-like bodies, so this defect does not invalidate reported B4 campaign results.

### Minor

- None.

### Nit

- None.

## Hygiene

Both requested runs used `PYTHONDONTWRITEBYTECODE=1` and `python -B`. A final scan found no `__pycache__` directories or `.pyc` files under `track_ab`. Outputs are confined to this directory. The configured LLM wiki CLI was unavailable at its declared path; no wiki records were written.

## Wave 3 Re-Verification — B4 reset() CPTP Fix

Date: 2026-12-08. Independent checks of the effective `QutritLeakageDM.reset()` maps on work `q=0` and control `q=1`, at `p_residue = 0.0` and `0.01`.

- **Choi positivity and trace preservation:** for all four `(q, p_residue)` combinations, the minimum Choi eigenvalue was `0.0` and maximum trace-preservation error was `0.0` (limits: `min_eig >= -1e-13`, `|Tr - 1| <= 1e-13`). The control map included its composed `DECAY_MEAS`; both its default finite `T_L` map and the `T_L = infinity` map passed for each residue value.
- **State behavior:** resetting `|1>` left the registered residue probability `p_residue`; control `|2>` was preserved exactly at both residue values.
- **Regression self-test:** `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B research/r10_physics_closure/qutrit_leakage/q0_selftest.py` returned `PASS`; full-circuit trace error `1.50e-14`, full-circuit minimum eigenvalue `4.05e-7`, reduced-work trace error `1.52e-14`, and reduced-work minimum eigenvalue `0.0478`.

**B4 `reset()` Major: CLOSED.**

## Wave 3 Re-Verification — B3 Converged Rerun

Date: 2026-12-08. Source and result cross-check against `research/r10_physics_closure/joint_mc/run_joint_mc.py`, `RESULTS.md`, and `results.json`; `j0_selftest.py` executed with the required no-bytecode environment.

- **Self-test:** `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B research/r10_physics_closure/joint_mc/j0_selftest.py` returned `PASS`. Maximum reference deviations were at most `3.331e-16`; trace error `3.331e-16`, minimum eigenvalue `1.0105e-8`, and four-axis trace error `1.332e-15`, all within `1e-12`.
- **Pinned inputs:** `run_joint_mc.py` loads `PRE_Q23`, `PRE_CPOR`, and `PRE_ZZ` from `w18_campaign_v4_4/USER_PACKAGE/protocol44/circuits/`. The converged results record `R4=635`, `R5=54`, `R6=69`, `R7=101` (`mask=48`), and `R3_MG role="kf"` with `kf_p_v15_max=0.28`.
- **Four-regime closure:** `A_r3_mg=0` for Screened_Good_H9s, Typical_H8, Adverse, and Localized_e01_ge_045. At Localized_e01_ge_045, v4.4 reported `0/10,000` false certifications (observed rate `0`, meeting the stated `<=9e-6` criterion) versus v4.3.2 `31/10,000` (`0.0031`).
- **v4.4 campaign outcomes:** Screened_Good_H9s `P(START)=0.1613`, `P(success)=0.1569`, `P(success|START)=97.27%`; Typical_H8 `0.0298 / 0.0277`; Adverse `0.0000 / 0.0000`. QPU-time reductions are simulation estimates: Screened_Good_H9s saves `60.12` base / `135.17` pessimistic seconds per campaign (`601,191 / 1,351,694` seconds over the modeled 10,000 campaigns), not observed hardware savings.
- **B3 Major: CLOSED.** B4 `reset()` CPTP fix remains closed per the earlier Wave 3 section. Current report tally: **0 Blocker / 0 Major / 0 Minor / 0 Nit**. Historical Wave 2 findings above are superseded by these Wave 3 checks.
