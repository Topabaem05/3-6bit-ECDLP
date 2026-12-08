# Live hardware run — campaign v4.4.2 (Amendment 2), attempt `r6-v442-8806cb305b3a`

- Date (UTC): 2026-12-08 16:46 – 17:04 (KST 2026-12-09 01:46 – 02:04)
- Backend / placement: `ibm_kingston` (156 qubit Heron r2), `(58, 71, 72, 70, 69)`, control 71, inside the simulated region
- Frozen registration: `w21_campaign_v4_4_2/campaign_v4_4_2.json`, sha256 `b8f00e215b333d7e95e80e4992ade7cad3d1fd4f6d70a991a59531326310bb3f` (84 pins, 45/45 package files, 394/394 unit checks, 95/95 guide commands, 41/41 rehearsal branches)
- Re-blinded derived registration: sha256 `71024a65a248527b73eae5a6a342e40c23a8826ae6d1d827093aa53c3e027478`
- Public timestamped records (GitHub Gists, every file downloaded back by raw URL and checked with `s5_publish.py readback`):
  - instance: https://gist.github.com/Topabaem05/db91742ceaea70d3e0a4c213623cc120
  - attempt: https://gist.github.com/Topabaem05/39ff7f5efbad4142b7eb0d4fdc92bc90
- Runtime: qiskit-ibm-runtime 0.52.1, qiskit 2.6.3

## Outcome (`public/outcome.json`)

**`success`: 10 / 10 targets CERTIFIED_CORRECT, 0 false certifications, duplicate-key block 0, randomisation p = 1/3,628,800 (2.76e-7).** Job B valid, SIGMA opened only by the final verdict (instance burned, not reusable).

## QPU jobs (total 76.0 s counted; account consumed 107 s together with v4.4.1 Attempt #1)

| job | IBM job id | PUB x shots | usage (s) | result |
|:--|:--|:--|--:|:--|
| P1 | dcc3b74o4aoc73ff7dsg | 3 x 1,024 | 3.0 | PASS |
| P1b | dcc3bsko4aoc73ff7eh0 | 1 x 2,048 | 3.0 | PASS |
| PRE | dcc3ci7tgevs73f01j0g | 7 x 2,048 | 6.0 | START (R4 1599/635, R5 89/140, R6 106/180, R7 218/305) |
| A | dcc3dmftgevs73f01k4g | 7 x 8,192 | 19.0 | gate RUN_B, refetch MATCH |
| B | dcc3f20290vc7394lksg | 17 x 8,192 | 45.0 | VALID, refetch MATCH, order verified |

## Evidence per table (log e-values of the independence e-value; certification threshold ln(1/9e-7) = 13.92)

- Job A known-answer tests: key 2 log E_I 246.31, key 3 log E_I 264.09; canaries 0.853–0.880; KF-G log E -4.79 (no alarm).
- Job B known-answer tests: key 2 220.41, key 3 239.84; canaries 0.842–0.868; KF-G log E -3.55 (no alarm); KF log E_I -17.34 (not certified).
- Job B targets (certified key: log E_I): 1: 234.84, 2: 232.03, 3: 251.11, 4: 280.97, 5: 249.81, 6: 262.82, 7: 253.71, 8: 259.50, 9: 242.41, 10: 241.64.

## Disclosures (read before citing this result)

1. **Post-hoc amendment.** v4.4.1 Attempt #1 (`../w20_hardware_attempt1_v4_4_1/`) stopped at Gate A with `KF_MARGINAL_COLLAPSE` (KF cb[0] = 0.5604 > 0.5502) and SIGMA unopened. Amendment 2 was frozen after that stop and before any target data existed. Targets and KATs, rule S, KF-G and every other number are byte-identical; only (A) a KF-role-only per-bit envelope `kf_bit_rate_max` (cb[0] <= 0.66) and (B) PRE R5–R7 thresholds (140/180/305) changed.
2. **The amendment was needed again.** In this attempt the KF cb[0] was 0.5504 in Job A and 0.5416 in Job B. Under the old v4.4.1 envelope (0.5502) Job A would have stopped again, by 0.0002. The result is therefore a success under the amended rule, not under the original v4.4.1 rule.
3. **PRE limits.** R6 at 180 has a modelled worst-corner false-stop rate of about 14% and detects a 0.08 rad CZ conditional phase with TPR 0.26 only; R7 at 305 does not detect p_md = 0.05. These only affect whether a run starts; they cannot create a certification.
4. **One run, one operator.** A single operator played operator, analyst and referee roles (procedural separation only). This is one hardware run on one backend on one day; it is not an estimate of a success rate.
5. This is a hardware benchmark, not a cryptanalysis.

## Contents

Only publishable files: `public/` (51 files), `SHA256SUMS`, `leakscan_public.json` (50 files, 0 findings), `sigma_hygiene.json` (0 findings over 60 forbidden values). `operator_side/`, `referee_sealed/`, the instance and workspace directories stay outside the repository.

Verify: `cd w22_hardware_run_v4_4_2 && shasum -a 256 -c SHA256SUMS`
