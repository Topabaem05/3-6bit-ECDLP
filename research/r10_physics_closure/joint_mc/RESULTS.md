# Defect B3 — 4-Axis Joint Simultaneous Quantum-Channel Campaign MC (`v4.3.2` vs `v4.4`)

Full circuit-level `JointBranchDM` campaign Monte Carlo across **1,000 daily device realizations per regime** (**10,000 campaigns/regime**, **4,000 device-days total**, `1,600`-replicate device-cluster 95% CIs; runtime `877.7 s` on `14` workers).

Pinned converged `w18` rules: `R4 KF0 count_min=635` (`0.31`), `PRE_Q23=54` (`mask=16`), `PRE_CPOR=69` (`mask=16`), `PRE_ZZ=101` (`mask=48` `ca[0]|ca[1]`), and `R3_MG` `role="kf"` `kf_p_v15_max=0.28`.

## End-to-End Campaign Comparison (`v4.3.2` vs `v4.4`)

| Regime | Protocol | `P(START)` (95% CI) | `P(success)` (95% CI) | `P(no-conc)` | Raw FC Rate | Reported FC Rate (95% CI) | QPU s / camp (base / pess) |
|---|---|---:|---:|---:|---:|---:|---:|
| `Screened_Good_H9s` | `v4.3.2` | 0.9873 [0.9800, 0.9940] | 0.7842 [0.7582, 0.8087] | 0.2158 | 0.000000 | 0.000000 [0.000000, 0.000000] | 94.35 / 214.64 |
| `Screened_Good_H9s` | `v4.4` | 0.1613 [0.1426, 0.1814] | 0.1569 [0.1384, 0.1768] | 0.8431 | 0.000000 | 0.000000 [0.000000, 0.000000] | 34.23 / 79.47 |
| `Typical_H8` | `v4.3.2` | 0.5070 [0.4760, 0.5370] | 0.3553 [0.3250, 0.3829] | 0.6447 | 0.000000 | 0.000000 [0.000000, 0.000000] | 50.90 / 115.74 |
| `Typical_H8` | `v4.4` | 0.0298 [0.0220, 0.0376] | 0.0277 [0.0201, 0.0350] | 0.9723 | 0.000000 | 0.000000 [0.000000, 0.000000] | 20.49 / 48.67 |
| `Adverse` | `v4.3.2` | 0.6540 [0.6250, 0.6850] | 0.0424 [0.0311, 0.0539] | 0.9576 | 0.000000 | 0.000000 [0.000000, 0.000000] | 32.01 / 73.42 |
| `Adverse` | `v4.4` | 0.0000 [0.0000, 0.0000] | 0.0000 [0.0000, 0.0000] | 1.0000 | 0.000000 | 0.000000 [0.000000, 0.000000] | 11.12 / 26.70 |
| `Localized_e01_ge_045` | `v4.3.2` | 0.9780 [0.9690, 0.9860] | 0.0457 [0.0410, 0.0506] | 0.9512 | 0.083300 | 0.003100 [0.002100, 0.004200] | 94.24 / 214.38 |
| `Localized_e01_ge_045` | `v4.4` | 0.1549 [0.1367, 0.1738] | 0.0043 [0.0031, 0.0057] | 0.9957 | 0.000000 | 0.000000 [0.000000, 0.000000] | 33.37 / 77.52 |

## `v4.4` Minus `v4.3.2` Paired Deltas & QPU Budget Savings

| Regime | `ΔP(success)` (95% CI) | `ΔFC` (95% CI) | QPU s Saved / Camp (base) | QPU s Saved / Camp (pess) | Total QPU s Saved (base / pess) |
|---|---:|---:|---:|---:|---:|
| `Screened_Good_H9s` | -0.6273 [-0.6555, -0.6003] | +0.000000 [+0.000000, +0.000000] | +60.12 [+58.07, +62.28] | +135.17 [+130.57, +140.03] | +601,190.6 / +1,351,693.7 |
| `Typical_H8` | -0.3276 [-0.3553, -0.2988] | +0.000000 [+0.000000, +0.000000] | +30.41 [+27.11, +33.59] | +67.07 [+59.57, +74.30] | +304,107.1 / +670,672.4 |
| `Adverse` | -0.0424 [-0.0550, -0.0317] | +0.000000 [+0.000000, +0.000000] | +20.88 [+19.34, +22.46] | +46.72 [+43.26, +50.28] | +208,830.7 / +467,239.1 |
| `Localized_e01_ge_045` | -0.0414 [-0.0467, -0.0360] | -0.003100 [-0.004202, -0.002100] | +60.87 [+58.77, +63.01] | +136.86 [+132.14, +141.66] | +608,703.2 / +1,368,625.0 |

## Blocking-Gate Breakdown (Event Counts Across Campaigns)

| Regime | Protocol | R2 Layout | PRE (`S_leak/q0/q1/mod`) | PRE (`R4 / R5 / R6 / R7`) | Job A (`KAT / KF / OG / SW / MG`) | Job B Inv (`KAT / KF / OG / SW / MG`) | B Target (`OG / SW / MG / DupBlk`) |
|---|---|---:|---:|---:|---:|---:|---:|
| `Screened_Good_H9s` | `v4.3.2` | 120 | 0/0/7/0 | 0/0/0/0 | 1241/0/0/0/0 | 526/0/0/0/0 | 0/0/0/0 |
| `Screened_Good_H9s` | `v4.4` | 130 | 0/0/7/0 | 921/3899/6648/6756 | 2/0/0/0/0 | 28/0/0/0/0 | 0/1/0/0 |
| `Typical_H8` | `v4.3.2` | 4930 | 0/0/0/0 | 0/0/0/0 | 273/0/0/0/0 | 983/0/0/0/0 | 0/0/0/0 |
| `Typical_H8` | `v4.4` | 220 | 0/0/0/0 | 77/4460/7709/9182 | 0/0/0/0/0 | 14/0/0/0/0 | 0/1/0/0 |
| `Adverse` | `v4.3.2` | 3460 | 0/0/0/0 | 0/0/0/0 | 5352/0/0/0/0 | 655/0/0/0/0 | 0/0/0/0 |
| `Adverse` | `v4.4` | 3750 | 0/0/0/65 | 318/5060/6012/6250 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0 |
| `Localized_e01_ge_045` | `v4.3.2` | 220 | 0/0/0/0 | 0/0/0/0 | 1112/0/0/0/0 | 1994/1006/1761/0/0 | 2874/0/0/1604 |
| `Localized_e01_ge_045` | `v4.4` | 240 | 0/0/0/0 | 953/3960/6630/6764 | 2/0/0/0/0 | 250/174/362/506/454 | 802/1323/1222/0 |

## Localized `e01 >= 0.45` Stress Closure

- `v4.4` reported false certifications on `10,000` stressed campaigns (`1,000` device-days): **`0 / 10,000`** (rate `0.000000`, passes `<= 9e-6`: `True`).
- `v4.3.2` reported false certifications: `31 / 10,000` (rate `0.003100`).

## Converged `w18` Protocol Behavior Under 4-Axis Joint Physics

- **`R3_MG` `role="kf"` (`kf_p_v15_max = 0.28`):** Completely resolves the prior Wave 2 `KF_MARGINAL_COLLAPSE` mismatch on honest 4-axis `KF` (`A_r3_mg = 0` across all 4 regimes), while preserving strict `p_v15_max = 0.1129` on targets/KATs and `0` localized false certifications.
- **`PRE` `R5-R7` thresholds (`54/69/101`):** Pinned from `w18` `probe_recalib_2048.py` at `K-good` (`alpha_pre <= 0.01`); because `K-median` (`H9s`/`H8` baseline) has `SPEC+` means `55.4 / 77.4 / 116.2` above `54 / 69 / 101`, `PRE` passes only `K-good`-like device realizations (`P(START)` drops sharply on `H9s`/`H8`/`Adverse`, yielding large QPU time savings on sub-`K-good` days).
