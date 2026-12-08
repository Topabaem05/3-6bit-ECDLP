# Live hardware confirmatory replication — campaign v4.4.2-conf, attempt `5bb7d00e2989`

- Date (UTC): 2026-12-08 23:04 – 23:09 (KST 2026-12-09 08:04 – 08:09; fresh calibration cycle ~6 h after v4.4.2)
- Pre-run multi-backend layout screening (`0` QPU s): `ibm_fez` (`0` in-region T5 placements) and `ibm_marrakesh` (`0` in-region T5 placements) were screened out by the registered `sim_region` filter; `ibm_kingston` offered `6` in-region placements.
- Backend / placement: `ibm_kingston` (156 qubit Heron r2), `(4, 3, 16, 2, 1)`, control 3 (`ro = 0.0054`), inside the simulated region — **100% physically disjoint** from Runs 1 & 2 `(58, 71, 72, 70, 69)` (control 71, `ro = 0.0226`).
- Frozen confirmatory registration: `w23_campaign_v4_4_2_conf/campaign_v4_4_2_conf.json`, sha256 `8fd1127f1f1981bef7ce648efbec23a0b82553c484068c43fa4fb4a84bda1d3e` (84 pins, 45/45 package files; byte-identical statistical rules, thresholds, circuits, guards, analyst, referee, prejob, budget, and probe code to `w21_campaign_v4_4_2`).
- Re-blinded derived registration: sha256 `bdb14fb818c129a44de67a79ba48fc3a87d9ac19755ea268af56260e52e2bd1c`
- Public timestamped records (GitHub Gists, every file downloaded back by raw URL and checked with `s5_publish.py readback`):
  - instance: https://gist.github.com/Topabaem05/9338a9f6fa977b8c623ba14021f8351f
  - attempt: https://gist.github.com/Topabaem05/e3986988522244b9f4068520be3b489b
- Runtime: qiskit-ibm-runtime 0.52.1, qiskit 2.6.3

## Outcome (`public/outcome.json`)

**`success`: 10 / 10 targets CERTIFIED_CORRECT, 0 false certifications, 0 guard flags, duplicate-key block 0, randomisation p = 1/3,628,800 (2.76e-7).** Job B valid, SIGMA opened only by the final verdict (instance burned, not reusable).

## QPU jobs (total 76.0 s counted; cumulative account usage 183.0 s of 600.0 s Open Plan allowance across all three runs)

| job | IBM job id | PUB x shots | usage (s) | result |
|:--|:--|:--|--:|:--|
| P1 | dcc8pvko4aoc73ffgg6g | 3 x 1,024 | 3.0 | PASS |
| P1b | dcc8qa2hqbjc73abse20 | 1 x 2,048 | 3.0 | PASS (F13 acquisition order confirmed: p11_obs = 0.0064 vs 0.0596 shuffled) |
| PRE | dcc8qko290vc7394uksg | 7 x 2,048 | 6.0 | START (R4 1662/635 [81.15%], R5 21/140, R6 36/180, R7 51/305) |
| A | dcc8r52hqbjc73absfdg | 7 x 8,192 | 19.0 | gate RUN_B, refetch MATCH (KF cb[0] = 0.4408) |
| B | dcc8rhqhqbjc73absg50 | 17 x 8,192 | 45.0 | VALID, refetch MATCH, order verified (KF cb[0] = 0.4482) |

## Evidence per table (log e-values of the independence e-value; certification threshold ln(1/9e-7) = 13.921)

- Job A known-answer tests: key 2 log E_I 216.23, key 3 log E_I 209.97; canaries 0.8843–0.9006; KF-G log E -2.85 (no alarm); KF log E_I -9.70, cb[0] = 0.4408.
- Job B known-answer tests: key 2 217.72, key 3 196.38; canaries 0.8650–0.8890; KF-G log E -10.89 (no alarm); KF log E_I -17.56 (not certified), cb[0] = 0.4482.
- Job B targets (certified key: log E_I / min pair log E): 1: 200.34 / 182.21, 2: 239.44 / 234.96, 3: 190.34 / 202.72, 4: 193.39 / 163.33, 5: 196.65 / 194.65, 6: 237.62 / 241.29, 7: 167.67 / 165.49, 8: 190.73 / 192.46, 9: 177.76 / 181.44, 10: 242.51 / 276.84.

## Disclosures (read before citing this result)

1. **Zero-modification prospective replication.** Every statistical rule, threshold, circuit, guard, analyst, referee, prejob, budget, and probe module in `w23_campaign_v4_4_2_conf` is byte-identical to `w21_campaign_v4_4_2` (Amendment 2). No threshold or rule was changed before or during this run.
2. **Even the unamended v4.4.1 KF envelope was cleared.** On this cleaner disjoint patch (`control = 3`, `ro = 0.0054`), KF `cb[0]` was 0.4408 in Job A and 0.4482 in Job B — both well below even the unamended v4.4.1 qubit-only envelope (`0.5502`, by `-0.1094` in Job A).
3. **Separate confirmatory registration and cumulative FWER.** Because `budget_v44.py` enforces a 480.0 s worst-case cap sum across attempts of the *same* registration within 28 days (`76.0 + 446.0 = 522.0 > 480.0`), the confirmatory replication was frozen as a separate registration (`v4.4.2-conf`) against the actual remaining live allowance (`493.0 s`). Across the two completed certification campaigns (`v4.4.2` + `v4.4.2-conf`), the union-bounded cumulative family-wise error rate under $(C_\tau)$ and (INT) is $2 \times 9.0 \times 10^{-6} = 1.8 \times 10^{-5}$.
4. **Same backend family and single operator.** Pre-run screening on `ibm_fez` and `ibm_marrakesh` found zero in-region T5 placements, so replication ran on a disjoint physical patch of `ibm_kingston` in a fresh calibration cycle. One operator still played operator, analyst, and referee roles (procedural and cryptographic separation only).
5. This is a hardware benchmark on a group of order 11, not cryptanalysis.

## Contents

Only publishable files: `public/` (55 files), `SHA256SUMS` (56 entries), `leakscan_public.json` (50 files, 0 findings), `sigma_hygiene.json` (0 findings over 60 forbidden values). `operator_side/`, `referee_sealed/`, the instance and workspace directories stay outside the repository.

Verify: `cd w24_hardware_replication_v4_4_2 && shasum -a 256 -c SHA256SUMS`
