# w21_campaign_v4_4_2 -- Wave 1-A results (DRAFT; simulation only)

Nothing here is frozen, cross-verified or reviewed by a human. All noise numbers are simulation values inside assumed models.

## Defect A1 (package / runtime >= 0.52)

* `hwlib.score_layout`: fail-closed on every mapped qubit (`t1_us`, `t2_us`, `sx_error`, control **and** non-control `measure_error`) and every edge error; invalid layouts return `ok=False`, `inside_simulated_region=False`, `score=None`; unit suite refuses 137 invalid inputs (`None`, `NaN`, `inf`, `0`, `-1`, `1.0`, `True`, strings, missing keys).
* `runtime_check` / `s0_preflight` / `api_smoke`: semantic version `>= 0.52` (unparseable or lower refused). Stub reports `0.52.0` and refuses mixed shots unconditionally.
* One shot count per job: P1 3 x 1,024, P1b 1 x 2,048, P2 1 x 16,384, PRE 7 x 2,048, A 7 x 8,192, B 17 x 8,192 (24 campaign PUBs, 196,608 shots). `budget_v44`: worst-path cap sum **458 s**, reserve sum **469 s**, `c* = 1.2614 ms/shot` (caps P1 21, P1b 10, P2 3/14, PRE 57, A 107, B 260; capB_min 256; per-job pessimistic break-even >= 1.2556 ms/shot except P2). `c* >= 1.5 ms` is algebraically impossible here (196,608 shots + PRE R5-R7 in 480 s).
* F8 thresholds re-calibrated for 1,024-shot PAT / PATC (`tools/f8_calibrate_v44.py`): DNS counts `73/73/798/826/413/446`, other-placement `49/48/518/550/274/311`; exact union bound at the worst corner 0.00919 (<= 0.01).
* `s4b_prepare`: `id` allowed, `id_gate_count` per circuit and in the manifest; `s4p_order verify/open`: `operator/job_B.json` required (`PUBLIC_SUBMISSION_B_RECORD_MISSING`); `s4d/s4g/s4b` text `OPERATOR_GUIDE_KO.md section 9`; guide and checklist: zero personal paths, zero stale record-file name, zero `0.51` / `guide 4.11`.

## Defect C7 (split-free, row-order-invariant KF-G; 4-fold cross-fit E_I)

* `kfg_v44`: bit-identical under sort / reverse / shuffle: 360 permutations over 120 tables, max `|dlog E| = 0.0` (`out/kfg_eval.json`).
* Honest false STOP: 0 of 180,000 tables (9 SPEC laws x 20,000, `out/kfg_null_big.json`), max `log E = -2.18` vs threshold 6.91; 0 of 2,000 on each of 12 laws incl. uniform and two skewed products.
* Power vs the v4.1 split KF-G (N = 8,192): equal at every strong failure (eps >= 0.3: 100%), higher at weaker points (K-median map:2,8 eps 0.2: 0.958 vs 0.721; K-good map:2,8 0.2: 0.574 vs 0.102; K-layered copy eps 0.1: 0.568 vs 0.050), lower at K-median copy_mul10 eps 0.2 (0.861 vs 0.912).
* Design note: a single 256-cell Dirichlet-multinomial centred on the noiseless law paid `-350` nats on honest tables (no power); the registered form is an equal-weight mixture over 36 product partitions, which keeps the exact `Ex[G] <= 1` proof and pays `-12`.

## Defect C8 (theta grid, alpha2)

* `K = 16`, `[0.005, 0.95]`, `alpha2 = 9.0e-7 = beta`, `thr2 = 13.9208`. Growth of the weakest pair test (`out/c8_growth.json`): L-direct K-median x2.5: min `-2.70e-4 -> -1.74e-5` (still negative: the weakest key has a negative class (ii) margin `-4.5e-3`), mean `-3.8e-5 -> +3.7e-5`; r = 17 K-median x1.5 (B201): `-1.01e-4 -> +8.4e-6` (positive). H-direct per-table certification at N = 8,192: K-median 1.000, K-layered 1.000, K-median x1.5 min 0.9967 over 12 IDs (v3 1.000), 0 wrong certifications in 3,900 tables per setting.

## Defect C6 (order guard without deadzone, R3-SW, R3-MG)

* Honest false-block 2 / 32,000 (R3-SW 2; alpha_SW = 1e-4), R3-MG 0, order guard 0.
* e01 in {0.45, 0.5, 0.6, 0.7, 0.9}, **360,000** stressed tables (per-shot mixtures and contiguous windows): v4.3.2 rule + old order guard: **103,855** wrong certifications; v4.4 rule before guards: **101,567**; **after guards: 0**. Rule-of-three 95% upper bound **8.33e-6 <= 9e-6** per stressed table (empirical, stressed family only). The 150,000-table first run is kept as `out/guards_calibration_v44_150k.json`.

## Defect B5 (pre-job integration; spec_plus merged)

* `prejob_v44.py` + `s3c_calib.independent_evaluate`: R4 (`P6_KF0_LOW_P0`, count of cell 0 >= 635 of 2,048, i.e. P0 >= 0.31), R5 (`P7_Q23_OR_C34`: control ca[0] = 1 count > 54), R6 (`P8_COHERENT_CPOR`: > 69), R7 (`P9_ZZ_OR_PMD`: ca[0] xor ca[1] count > 50); rule kind `predicate_count_max`; uniform-shots and finite checks; evaluators agree on every unit case (19 checks).
* **spec_plus circuits could not be merged as shipped**: PRE_Q23 and PRE_CPOR measure $16 / $23 / $4 / $2, and the frozen hardened ISA audit (`isa_audit.PinnedRef`) refuses any measurement on a qubit other than the control (`pinned circuit violates its own delivery placement`; the rehearsal PRE build failed). They were re-authored with a control-only readout (parity transfer by CNOTs onto $3; `integrate/probe_src/`) and re-calibrated; PRE_ZZ is the spec_plus circuit. All three: expected cell 0, `P_ideal(0) = 1` (referee audit), transpiler keeps every sx / cz / delay at optimization_level 1. Further changes: `id` -> `delay[32ns]` (the importer lowers `id` to u(0,0,0): deleted at level 1, rejected by the referee audit) and a `barrier` after every gate.
* Shots: PRE stays 7 x 2,048 (legacy thresholds 92/193/192 are 2,048-shot values); thresholds re-derived at 2,048 shots (`tools/probe_recalib_2048.py`, 2,000 realizations per class, clean-day FPR <= 0.01): Q23 54, CPOR 69, ZZ 50. AUC 1.0 for every fault except **ZZ_30kHz, AUC 0.50: the shipped spec_plus calibration script does not reproduce its recorded ZZ sensitivity** (the simulator ignores the idle ZZ phase); R7 is effective for readout / p_md only. The first calibration of the shipped circuits is kept as `out/probe_calibration_2048_specplus_circuits.json`.
* R4: 0.35 is infeasible at 2,048 shots (in-region corners K-median-x1.5 / sim_corner have P(cell 0) = 0.348); 0.31 gives exact in-region false alarm <= 1.1e-4.

## Open items for later waves

* Wave 2 cross-verification; Wave 3 freeze with `freeze/f1_seed.py` then `freeze/f3_freeze.py` (dry run passes; no `campaign_v4_4_2.json` exists).
* `OPERATOR_GUIDE_KO.md` still contains v4.3.2-era sections outside the lines changed here (section 0.0 lists what changed; `--show` is authoritative).
