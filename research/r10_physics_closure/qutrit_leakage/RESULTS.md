# Qutrit Leakage and Reset Misclassification (`B4` Exact 48x48 Circuit Closure)

Exact `48 x 48` (`3`-level control qutrit `{|0>,|1>,|2>}` x `16`-state work register) branch density-matrix simulation across all 10 keys (`d=1..10`) of `H-direct` (`w8_hdirect`, plus `KF` and `KF0`) and `L-direct` (`w6_ldirect`) under `K-median` noise (`e01=e10=0.015`, `p21=0.9`, `p_residue=0.01`, `T_L=T1/2=132.5 us`, `leak_cz=phase(pi/2)`).

## 1. Exact Visibility, Class (ii) Margins, & Campaign Outcomes (`1,000` campaigns / `16,000` tables per design per `p_leak`)

| p_leak | H eta (loss) | L eta (loss) | H margin (min/mean) | L margin (min/mean) | H growth v4.3.2 / v4.4 | L growth v4.3.2 / v4.4 | H gated succ (v4.3.2 / v4.4) | L gated succ (v4.3.2 / v4.4) | KF0 det (S_leak / v4.4) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0.1656 (-0.0000) | 0.0871 (-0.0000) | 0.0988 / 0.1171 | 0.0376 / 0.0565 | 0.02332 / 0.02294 | 0.00721 / 0.00723 | 1.000 / 1.000 | 1.000 / 1.000 | 0.000 / 0.000 |
| 0.0005 | 0.1572 (-0.0084) | 0.0799 (-0.0072) | 0.0935 / 0.1117 | 0.0335 / 0.0517 | 0.02131 / 0.02057 | 0.00584 / 0.00583 | 1.000 / 1.000 | 1.000 / 1.000 | 0.000 / 0.000 |
| 0.001 | 0.1490 (-0.0166) | 0.0733 (-0.0137) | 0.0885 / 0.1065 | 0.0292 / 0.0445 | 0.01939 / 0.01892 | 0.00314 / 0.00309 | 1.000 / 1.000 | 0.733 / 0.687 | 0.000 / 0.000 |
| 0.003 | 0.1199 (-0.0457) | 0.0529 (-0.0341) | 0.0706 / 0.0883 | -0.0181 / 0.0084 | 0.01217 / 0.01222 | -0.00107 / -0.00009 | 0.007 / 0.000 | 0.000 / 0.000 | 0.993 / 1.000 |

## 2. Exact $D_k^c$ Unreachable-Domain Occupancy & Control $|2\rangle$ Population (Key-Averaged)

Stage-exit occupancies outside the exact `H-direct` reachable subsets ($D_1=\{0,10\}$ after `a0`, $D_2=\{0,1,6,10\}$ after `a1`, $D_3=\{0,1,2,3,6,8,9,10\}$ after `a2`, $D_4=\{0..10\}$ after `a3` and `b3`). Initial `a0`-entry $D_0^c$ occupancy is `0.0` everywhere.

| p_leak | Design | a0 (D1^c) | a1 (D2^c) | a2 (D3^c) | a3 (a-reg D4^c) | b3 (b-reg D4^c) | final |2> mass |
|---:|:---|---:|---:|---:|---:|---:|---:|
| 0 | H-direct | 0.01196 | 0.05151 | 0.07620 | 0.08094 | 0.21696 | 0.00000 |
| 0 | L-direct | 0.22706 | 0.32675 | 0.24955 | 0.18097 | 0.25416 | 0.00000 |
| 0.0005 | H-direct | 0.01226 | 0.05290 | 0.07818 | 0.08315 | 0.22245 | 0.05267 |
| 0.0005 | L-direct | 0.23499 | 0.33671 | 0.25719 | 0.18718 | 0.25908 | 0.07577 |
| 0.001 | H-direct | 0.01257 | 0.05429 | 0.08016 | 0.08535 | 0.22764 | 0.10229 |
| 0.001 | L-direct | 0.24282 | 0.34642 | 0.26455 | 0.19311 | 0.26359 | 0.14490 |
| 0.003 | H-direct | 0.01380 | 0.05983 | 0.08799 | 0.09392 | 0.24565 | 0.27373 |
| 0.003 | L-direct | 0.27320 | 0.38289 | 0.29141 | 0.21433 | 0.27821 | 0.36639 |

## 3. False-Certification Rates (Table-Level & Campaign-Level with 95% Wilson CIs)

| p_leak | Design | Rule | Table FC (of 10,000) | Raw Campaign FC | Reported Campaign FC |
|---:|:---|:---|---:|---:|---:|
| 0 | H-direct | v4.3.2 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0 | H-direct | v4.4 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0 | L-direct | v4.3.2 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0 | L-direct | v4.4 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.0005 | H-direct | v4.3.2 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.0005 | H-direct | v4.4 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.0005 | L-direct | v4.3.2 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.0005 | L-direct | v4.4 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.001 | H-direct | v4.3.2 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.001 | H-direct | v4.4 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.001 | L-direct | v4.3.2 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.001 | L-direct | v4.4 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.003 | H-direct | v4.3.2 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.003 | H-direct | v4.4 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.003 | L-direct | v4.3.2 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |
| 0.003 | L-direct | v4.4 | 0/10000 (0) | 0/1000 (0) | 0/1000 (0) |

## 4. Worst-Case Persistent Leakage Sensitivity (`p_leak=3e-3`, `T_L=inf`, `leak_cz='dephase'`)

- `H-direct`: mean `eta=0.1193` (loss `-0.0463`), `a3 D4^c=0.09447`, `b3 D4^c=0.24482`, min Class (ii) margin `0.0697`, final `|2>` `0.31462`.
- `L-direct`: mean `eta=0.0533` (loss `-0.0338`), `a3 D4^c=0.21356`, `b3 D4^c=0.27774`, min Class (ii) margin `-0.0382`, final `|2>` `0.44972`.

Total runtime: `287.97 s` (`circuit_sims=14.42 s`, `campaign_mc=270.02 s`).
