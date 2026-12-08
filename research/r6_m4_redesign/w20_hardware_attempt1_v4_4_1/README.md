# Live Hardware Execution Record — Campaign `v4.4.1` Attempt #1 (`r6-v441-e66238980b20`)

- **Date (UTC):** `2026-12-08T14:58:20Z` – `2026-12-08T16:12:54Z`
- **Backend & Placement:** `ibm_kingston` (156-qubit IBM Heron r2), physical placement `(a, h, b, c, d) = (58, 71, 72, 70, 69)` (`control = 71`, `rank = 1`, `inside_simulated_region = True`, `ro(71) = 0.022583`)
- **Base Frozen Registration:** `w19_campaign_v4_4_1/campaign_v4_4_1.json` (`sha256: 54cd866d924cf294a71a22d49c898cd7696f51978302134ba0167e0a2d40bca2`)
- **Re-Blinded Derived Registration:** `campaign_reblinded.json` (`sha256: a98eabc70bf4f34012575abfb6ace5eed08d9632a3350c13df825d7c3f57cb43`)
- **Public Timestamped Commitments (GitHub Gists, verified via remote `curl` `READ-BACK OK` before each dependent step):**
  - **Public Gist #1 (Re-blinded Instance):** https://gist.github.com/Topabaem05/bf4759b363d6e7c8746db7d1a15816be
  - **Public Gist #2 (Attempt `r6-v441-e66238980b20`):** https://gist.github.com/Topabaem05/c8826c5380f52c79703ef7611b1c8892
- **Runtime Environment:** Python `3.11.16`, `qiskit==2.6.3`, `qiskit-ibm-runtime==0.52.1`, `qiskit-aer==0.18.4`, `qiskit-qasm3-import==0.6.0`, `numpy==2.4.6` (`SamplerV2` = `qiskit_ibm_runtime.executor_sampler.sampler.Sampler`)
- **Total QPU Charge Time Consumed:** **`31.0 s`** out of `600.0 s` Open Plan allowance (**`569.0 s` remaining**)
- **Campaign Verdict (`public/outcome.json`):** **`no-conclusion`** (`reason: "gate STOP: KF_MARGINAL_COLLAPSE"`)
- **Target Seal Hygiene (`sigma_hygiene.json` & `leakscan_public.json`):**
  - **`SIGMA` seal:** **`CLOSED`** (`sigma_seal_opened: false`, `verdict_due: false`, `0` target `Job B` shots submitted)
  - **Leak scan:** `0` findings across `42` scanned files (`leakscan_exit: 0`)
  - **Sigma hygiene:** `0` findings across `46` publishable files against `59` forbidden unsalted $\sigma$-dependent digests
  - **Private directories:** `operator_side/` and `referee_sealed/` are excluded from this repository archive (`instance.burned: false`)

---

## 1. Live QPU Jobs Executed on `ibm_kingston`

| Step / Job | IBM Job ID | PUBs × Shots | Cap (s) | Measured QPU Usage (s) | Verdict / Key Empirical Result |
|:--|:--|--:|--:|--:|:--|
| `P1` | `dcc1o0ck500c73doihc0` | `3 × 1,024 = 3,072` | `21` | `3.0` | **`PASS`** (`failed=[]`; `F5` row alignment `0.9375`; `F7` `PRB_PAT` cell `30` `90.14%`, `PRB_PATC` cell `225` `87.50%`; `F8` MCM readout error `1.07%–2.40%`, `other_placement_advised=False`) |
| `P1b` | `dcc2kd8290vc7394kj2g` | `1 × 2,048 = 2,048` | `10` | `3.0` | **`PASS`** (`failed=[]`; **`F13` empirical acquisition-order proof:** $\pi_1 = 0.3687$, $p_{11,\text{obs}} = 0.0220 < \pi_1^2/3 = 0.0453$, confirming `BitArray` rows are returned in temporal shot acquisition order) |
| `PRE` | `dcc2m4vtgevs73f00mtg` | `7 × 2,048 = 14,336` | `57` | `6.0` | **`START`** (`evaluators_agree=True`; `R4 KF0` cell-0 **`1,504 / 2,048 = 73.44%`** $\ge 635$; `S_leak = 10/92`, `S_q0 = 8/193`, `S_q1 = 163/192`; `R5_Q23 = 120/129`, `R6_CPOR = 140/162`, `R7_ZZ_PMD = 237/237`) |
| `Job A` | `dcc2n87tgevs73f00oj0` | `7 × 8,192 = 57,344` | `107` | `19.0` | **`EXPORTED` & Referee `refetch` `MATCH`** (`0.331 ms/shot`); both blind-to-analyst `KAT`s certified exact ECDLP keys (`key 3: log_EI = 284.33`, `key 2: log_EI = 236.12`), 4/4 `CAL` canaries passed, `KF-G` passed (`log_E = 0.2495`), **Gate A `STOP ['KF_MARGINAL_COLLAPSE']` on `KF` `bit4` (`cb[0] = 0.5604 > 0.5502`)** |
| `Job B` | *(not submitted)* | *(17 × 8,192)* | *(260)* | `0.0` | Blocked cleanly by Gate A `STOP` per registered rule; `SIGMA` unopened |

---

## 2. Detailed `Job A` Blind-Analyst & Referee Breakdown (`public/decode_A.json`, `public/gate_A.json`)

1. **Known-Answer Test 1 (`ARPMJVTD`, sealed `PSI` key $d = 3$):**
   - **Rule S v4:** **`certified = True`, `cert_key = 3` (`100%` exact match)**
   - **Cross-fit evidence:** $\log E_I = +284.33$ ($E_I \approx 3.05 \times 10^{123}$ vs threshold $\ln(1/\alpha_2) = 13.9209$; 4-fold $\log E_I = [285.72, 240.58, 219.46, 218.25]$; `pair_margin = +286.51`, `indep_margin = +270.41`)
   - **Guards:** `order_guard = False`, `R3-SW = False`, `R3-MG = False` (`bit_rates = [0.4955, 0.5038, 0.4969, 0.4680, 0.4982, 0.5034, 0.4935, 0.4841]`, `p_u15 = 0.0518`, `p_v15 = 0.0632`)
2. **Known-Answer Test 2 (`QGKDZBKX`, sealed `PSI` key $d = 2$):**
   - **Rule S v4:** **`certified = True`, `cert_key = 2` (`100%` exact match)**
   - **Cross-fit evidence:** $\log E_I = +236.12$ ($E_I \approx 3.51 \times 10^{102}$ vs threshold `13.9209`; 4-fold $\log E_I = [219.26, 211.28, 215.61, 237.50]$; `pair_margin = +225.96`, `indep_margin = +222.20`)
   - **Guards:** `order_guard = False`, `R3-SW = False`, `R3-MG = False` (`bit_rates = [0.5088, 0.5138, 0.5046, 0.4688, 0.5175, 0.4949, 0.4961, 0.4849]`, `p_u15 = 0.0521`, `p_v15 = 0.0651`)
3. **Dynamic Calibration Canaries (`CALA`, `CALB`, `CALC`, `CALD`, `4 × 8,192 = 32,768` shots):**
   - All 4 passed `canary_ok = True` (`frac_expected = 88.57%, 86.83%, 88.87%, 88.37%`; `order_guard = False` on all 4).
4. **Key-Free Control (`QZTENNUR`, `role = "kf"`, `8,192` shots):**
   - **Rule S v4 & `KF-G`:** `certified = False` ($\log E_I = -3.52$, `indep_margin = -17.44`), `KF-G` split-free joint-independence $\log E = 0.2495 \ll \ln(10^3) = 6.9078$ (`kfg_alarm = False`), `order_guard = False`, `R3-SW = False`.
   - **`R3-MG` (`marginal_collapse_guard`):**
     - `ca[0..3] = [0.0365, 0.0537, 0.0701, 0.0800]` ($P(u = 0) = 87.38\%$)
     - `cb[0..3] = [0.5604, 0.2297, 0.2095, 0.2117]` ($P(v = 0) = 31.81\%$, $P(v = 1) = 34.14\%$, $P(v = 15) = 9.36\% \le \text{kf\_p\_v15\_max } 0.28$)
     - `mean_rate = 0.1814 <= 0.548`, `p_u15 = 0.0137 <= 0.1038`, **`bit4` (`cb[0] = 0.5604 > 0.5502`, excess `+0.0102`) -> `KF_MARGINAL_COLLAPSE`**.

---

## 3. Physics Root-Cause Diagnosis of `KF` `bit4` (`cb[0] = 0.5604`)

Cross-checking `QZTENNUR`'s empirical `v`-marginal against the frozen R10 physics-closure suites (`research/r10_physics_closure/` and `verification/v_eval9/track_ab/b4_laws/`) identifies an exact model-calibration omission in `w18`/`w19` `c6_guards.py`:

1. In `w18` (`c6_guards.py`), `R3_MG.bit_rate_max[4] = 0.5502` (`0.5002 + 0.05`) was calibrated exclusively from **2-level qubit-only** laws (`laws_dmsim.npz` + `c6_laws.npz`), where `KF` `cb[0]` is pinned near `0.4999`. During `v_eval9` Wave 3 (`B3`), `role == "kf"` received a dedicated override only for `kf_p_v15_max = 0.28` (4-axis coherent $P(v=15)$), while `bit_rate_max[4]` (`cb[0]`) received no `role == "kf"` override.
2. In the frozen **3-level qutrit leakage** model (`b4_laws/KF_0_0.001.npz`, `KF_0_0.003.npz`), `|2>` leakage on the recycled control qubit is classified as `1` at `cb[0]` and left in `|2>` by the conditional qubit reset `if (cb[0] == true) x $3`, creating sticky `v = 15 (1111)` shots (`cb[0] = 1`) on top of `KF`'s concentrated `{v = 0 (0000), v = 1 (0001)}` baseline (`65.95%` on `ibm_kingston`):
   - `b4_laws/H_2_0.001.npz` predicts `KAT` `cb[0] = 0.5170` (live `ibm_kingston` `KAT` `QGKDZBKX`: **`0.5175`**).
   - `b4_laws/KF_0_0.001.npz` / `KF_0_0.003.npz` already predict `KF` `cb[0] = 0.5241` ($p_L = 0.001$, $P(v=15) = 0.1047$) up to **`cb[0] = 0.5681 > 0.5502`** ($p_L = 0.003$), and combining `p_L ~ 0.001` (`pv15 - pv14 = 0.0936 - 0.0223 = +0.0713` on `ibm_kingston`) with `+0.0233` Ramsey asymmetry (`pv1 - pv0 = 0.3414 - 0.3181`) reproduces the exact observed **`cb[0] = 0.5604`**.

## 4. Verification Command

```bash
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w20_hardware_attempt1_v4_4_1
shasum -a 256 -c SHA256SUMS
```
