# Goldfish Annotated Review Report

**Target:** `research/r6_m4_redesign/REPORT_M4_재설계.md` (full file)

- Reviewers: egm-design (heilmeier-standard), egm-codebase-details (re-implementation-standard), egm-zoom-out (zoom-out-standard), egm-comprehension (heilmeier-standard).
- Gate: auto accept (사용자 상시 지시 "자동승인으로 연구를 진행한다", 2026-12-07).

## Round 1

- Findings: 69 (Blocker 1, Major 33, Nit 35). Reviewers not run: none.
- Clean round: No (1 Blocker, 33 Major before fixes). All findings resolved by PROPOSE FIX and applied; report fully rewritten (355 lines).

### [Issue codebase_details-1-1] [`codebase_details`] - Severity: Blocker
*   **Affected Scope:** Lines 152, 240 (REPORT_M4_재설계.md, round-1 line numbers) (6.1 W6b delivery / 7.2 item 7)
*   **Discrepancy Description:** Line 152 says the file-to-key mapping is 'only in the sealed directory'. The same sentence then gives the KAT mapping (LK1→[생략], LK2→[생략]). The full target mapping (L01→[생략], L02→[생략], L03→[생략], L04→[생략], L05→[생략], L06→[생략], L07→[생략], L08→[생략], L09→[생략], L10→[생략]) is in plain text in several unsealed verification outputs.
*   **Rationale:** This contradicts the evidence about the current state of the files. The mapping appears in verification/v_eval2/VERIFICATION.md line 62, verification/v_proof/RESULTS.md line 72, and verification/orch_recheck/orch_recheck.json (file/key fields). W2 RESULTS 6.1 step 2 requires the KAT key to be sealed from the analyst, and W7 RESULTS line 33 says which ID is which KAT key is referee-only material. A reader who trusts line 152 could hand the report or the verification/ tree to the analyst and break the blind protocol for the hardware campaign.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. The mapping is printed in v_eval2 VERIFICATION.md, v_proof RESULTS.md and orch_recheck.json. The report also printed the KAT ID mapping.
*   ***Proposed Edit:*** Removed the ID→key mapping from the report; header 열람 범위 note; §6.1 corrected; §7.2 item 9 (blind broken); §7.3 step 2 (re-blind before hardware, owner Claude).

### [Issue codebase_details-1-10] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 209-218 (REPORT_M4_재설계.md, round-1 line numbers) (6.5 orchestrator recheck)
*   **Discrepancy Description:** Part of the recheck has no saved evidence, and the margin check is circular. The uniform/product null results ('0 / 0', 20,000 each) are only printed by the script. The cited JSON holds only per-file P(cert) and margins. Keys are assigned by the argmax of the margin, so the reported minimum margin 0.0394 cannot show class-(ii) membership by itself. The N used for the nulls (8,192) is not stated, and the recheck reuses W6a's rule_s.py rather than an independent implementation.
*   **Rationale:** orch_recheck.py lines 35-44 print the null counts without saving them. Line 46 writes the JSON to a session scratch path (/private/tmp/claude-501/.../scratchpad/orch_recheck.json), not to verification/orch_recheck/. orch_recheck.json contains only {file, key, margin, p_cert, false}. key_of() (lines 11-16) picks d = argmax margin, which by construction returns the largest margin. The keys happen to match V-eval2's noiseless mapping, but the report does not say so.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-11).
*   ***Proposed Edit:*** Same edit; N = 8,192 stated.

### [Issue codebase_details-1-11] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 110-116, 134 (REPORT_M4_재설계.md, round-1 line numbers) (5.1 rule S definition)
*   **Discrepancy Description:** A reader cannot re-implement rule S from the report. Missing: the θ grid (12 geometric points, 0.05–0.95) and weights 1/12; b_ji = max_x(f_i − f_j); the double-centring operator C; the visibility model m^vis with the frozen Va/Vb; the independence numerator (½ mixture of a uniform-background and a D0-marginal-product-background component, pseudo-count-16 smoothing, profile ML of (d0, η̂) on D0, Q̂ = 0.99[...] + 0.01/256 floor); the D0 tie rule (left unspecified, per V-proof); and the cell convention (u = Σ ca[i]2^i LSB-first, x = 16u + v).
*   **Rationale:** The re-implementation standard requires every behaviourally significant parameter to be explicit. All of these appear in THEOREM.md §0, §0.0, §0.1 and prereg_rule_s.json (theta_grid, independence.components, statistic). Line 115 'D0로 맞춘 모형' does not say the model is a two-component mixture, which changes E_I.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §5 intro names the normative files; §5.1 parameter table (α, statistic, V, b_ji, θ grid, split, independence components, smoothing, floor, tie rule).

### [Issue codebase_details-1-12] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 181-184 (REPORT_M4_재설계.md, round-1 line numbers) (6.3 campaign v3)
*   **Discrepancy Description:** The campaign decision logic is under-specified, and one example is wrong. Missing: the N_T rule (smallest grid value ≥ 1.15·34.50·(η̂ − 2 sd)^(−2.017), sd interpolation, mean of the two KAT η̂, the grid, STOP above the cap); the A' rule (N_T = max(16,384, table)); NOT_CERTIFIED → A'; Job B invalidation conditions; the budget guard (spent + 1.15 × remaining worst ≤ 480 s); the order-guard threshold (A > E + 8√(E+1) + 0.01N); and the canary patterns. The example 'η̂ ≥ 0.0817이면 8,192' is false for η̂ ≥ 0.0927 (→ 6,144) and η̂ ≥ 0.1114 (→ 4,096).
*   **Rationale:** See w7_campaign/RESULTS.md 2 (lines 51-58), 3 (line 65), 4 (line 71), 5 (line 99), and campaign_v3.json lines 280-330 (powerlaw, eta_thresholds, cap.dynamic_guard). Without these rules the reported operating characteristics (line 186 table) cannot be reproduced.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid; example was wrong.
*   ***Proposed Edit:*** §6.3 job table, KAT outcomes, progression, N_T rule with η̂ thresholds (≤ 8,192 iff η̂ ≥ 0.0817), A' rule, budget guard, invalidation, order guard, canary; campaign_v3.json and w7lib.py sha256 named normative.

### [Issue codebase_details-1-13] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 5, 45, 18, 205, 238 (REPORT_M4_재설계.md, round-1 line numbers) (1 / 2 / 7.2 item 5)
*   **Discrepancy Description:** The noise settings and the QPU-time model are never defined, although every result depends on them. The report does not give K-median, K-layered, K-good, K-slow, K-mcm3, K-mcm5 or the ×f scaling, nor the time model's overhead, rep_delay and circuit length (base and pessimistic). The 0.821 / 0.751 ms thresholds assume a 2 s overhead without saying so.
*   **Rationale:** SPEC §6 (lines 89-96) and §8 (line 118) define the settings. W6b line 89 defines ×f as e1, e2, e_ro × f and T1, T2 / f. V-eval2 line 129 and W7 line 80 define the budget model (2 s, 250 µs, 61–63 µs; pessimistic 5 s, 500 µs, 104–106 µs). W7 line 98 gives 0.790 / 0.614 ms at 5 s overhead.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §0.3 noise-setting table (incl. ×f definition) and QPU time model with base and pessimistic parameters; overhead assumption stated next to the 0.821/0.751 ms thresholds (§7.2 item 7).

### [Issue codebase_details-1-2] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 19, 207, 95 (REPORT_M4_재설계.md, round-1 line numbers) (1 summary / 6.4 G / 4)
*   **Discrepancy Description:** The G result is given as a general fact ('P(인증) 차이가 10^-4 이하', '|ΔP_cert| ≤ 1e-4') without saying at which shot count it holds.
*   **Rationale:** V-eval2 0 (line 20) and 8.2 (lines 191, 198-199) report <=1e-4 only at the campaign N of 6,144 and 8,192. At N = 2,048 / 3,072 the paired difference is 0.025 / 0.023, and the direct-table difference reaches 0.041, close to the 0.05 tolerance. W7 RESULTS line 126 gives 0.0075 at N = 4,096. Line 95 then sets iteration 1's 0.046 (measured at N = 1,024–4,096, the steep region) against this flat-region 1e-4, which reads as an improvement that the data do not show.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid; also iteration-1 0.046 regime.
*   ***Proposed Edit:*** §1, §4 (0.046 at N = 1,024–4,096), §6.4.

### [Issue codebase_details-1-3] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 82-87, 151, 158 (REPORT_M4_재설계.md, round-1 line numbers) (3.5 / 6.1)
*   **Discrepancy Description:** 'η' is never defined, and two different quantities share the name. The 3.5 column 'η 최소' (L-direct 0.090, H-direct 0.169) is η(uniform, oracle). The 6.1 row 'η*' (L-direct 0.0864–0.0960) is the W2 projection η*. Line 151 says 'η는 W4 값 그대로', but the two tables show 0.090 and 0.0864 for the same circuits. The H-direct entry 'η* 0.169 이상' is also wrong.
*   **Rationale:** W4 RESULTS line 70 gives η(균일, 최소) = 0.169 for H-direct, while the W4 per-key table (lines 150-161) gives η*(W2 투영) minimum 0.164 (key 10). So η* ≥ 0.169 contradicts the source. W6b line 108 explains that 0.090 is η(균일) and 0.0864 is η*. Under the Zero-Assumption rule the reader cannot tell which estimator a number comes from.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** η(균일), η*, η̂ defined in §0.3; columns labelled (§3.5 η(균일), §6.1 η*); H-direct corrected.

### [Issue codebase_details-1-4] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 133, 135, 236 (REPORT_M4_재설계.md, round-1 line numbers) (5.3 / 7.2 item 3)
*   **Discrepancy Description:** Class-(ii) margins from two scales are mixed with no unit stated. The -0.0093 in line 133 is a normalized margin. In line 135, 'K-median 최소 0.0394' is raw but '×3 최소 0.00012' is normalized. The 0.0039 / 0.0013 in line 236 are raw.
*   **Rationale:** THEOREM.md line 80 calls -0.0093 a '정규화 여유'. The raw g-margin at ×2 is -0.0079 (v_proof RESULTS line 67; W6b line 123). W6a RESULTS line 117 gives the raw K-median minimum 0.0394, but line 139 (normalized column) gives ×3 +0.00012, while the raw ×3 minimum is +0.00021 (v_proof line 69). A reader comparing the numbers within one sentence reaches wrong conclusions.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-8).
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-1-5] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 15, 9 (REPORT_M4_재설계.md, round-1 line numbers) (1 summary)
*   **Discrepancy Description:** The summary states 'a single key's false-certification probability is ≤ 9.0 × 10⁻⁷' with no condition.
*   **Rationale:** The bound is a theorem only for data laws in class (i), i.i.d. product laws, or class (ii), where the true key is a weak f-maximizer (THEOREM 정리 4, lines 108-113; v_proof line 11). Laws outside both classes, for example K-median ×4 or drift, are not covered (THEOREM 7; v_proof line 17). The condition appears only in 7.2 item 2, so a reader of the summary takes away an unconditional guarantee.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-2).
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-1-6] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 142-144, 15, 103 (REPORT_M4_재설계.md, round-1 line numbers) (5.4 V-proof issues)
*   **Discrepancy Description:** The report lists 'two small issues' from V-proof. It leaves out V-proof's second overstatement: SPEC §9 (i) says 'for every product law' and drops the i.i.d. condition. The report also calls rule S 'SPEC §9', but the SPEC §9 text describes a different rule.
*   **Rationale:** v_proof RESULTS lines 29 and 96: a sequence of shots, each from a product law but with a cycling eigenphase, was certified with P≈1, so i.i.d. is essential. SPEC.md line 139 still says 'for every product law'. SPEC §9 (lines 130-132) specifies the g statistic and Y ∈ [-1,1]. The frozen rule uses the double-centred f with Y up to 1.27 (v_proof line 23) and a two-component numerator (THEOREM 0.0). Lines 15 and 103 point readers to a SPEC text that does not match what was verified and is wrong about class (i).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid; SPEC §9 text differs from the frozen rule.
*   ***Proposed Edit:*** §5 intro names THEOREM §0.0–0.1 + prereg + rule_s.py as normative; SPEC §9 correction appended.

### [Issue codebase_details-1-7] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 22, 31, 89 (REPORT_M4_재설계.md, round-1 line numbers) (1 / 2 background / 3.5)
*   **Discrepancy Description:** Line 31 says the 2,412-CZ circuit 'cannot be certified with any number of shots (W4 F8)', with η≈0.002 at K-median. 'W4 F8' does not exist. The claim and the 420–740 CZ break-even depend on decoder and proxy choices that the report does not state. 'REPORT_v5 §3' points to the wrong section and gives no path.
*   **Rationale:** w4_eval/RESULTS.md has no F-numbered findings (grep 'F8' finds nothing in w4_eval). The η≈0.0019 and 'N90 = ∞' come from the recommended H-direct circuit padded to about 2,410 CZ (k=130), and 'never' comes from rule R's G_MIN = 1e-3 floor (W4 RESULTS lines 210, 220). REPORT_v5 C2 (line 74) says the real package file has η ≤ 0.0144 and would reach τ at ≥ 2.75×10⁴ shots under the earlier decoder. Rule S has no floor (W6b line 127). The 423/737 CZ break-evens are for rule R and were not recomputed for rule S. The 145-CZ discrepancy is in REPORT_v5 §0 item 3, §1 and §2 C2, not §3. The file is at the repo root: REPORT_v5_재검증과_연구진행.md.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-3).
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-1-8] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 99-102, 150, 201 (REPORT_M4_재설계.md, round-1 line numbers) (4 decision / 6.1 / 6.4 A)
*   **Discrepancy Description:** The criterion-A caveats are missing. Lines 37, 102 and 150 suggest Q is never compared. In fact Q-derived points are compared with enumerated curve points during label and library lookups, and the permutation-table key corresponds one-to-one to the stage point. The SPEC §1 statement that these circuits are hardware benchmarks, not cryptanalysis, appears nowhere in the report. The decision is labelled '자동승인' without saying it was not user-approved.
*   **Rationale:** V-eval2 line 55 counts curve–Q 120 and Q–Q ≈101 comparisons. W6b line 43 says the table key is one-to-one with the stage point and 'does not hide point information'. V-eval2 line 66 says the library lookup identifies which translation is applied. SPEC §1 lines 38-39 require the 'not cryptanalysis' disclosure for every R6 circuit. V-eval (v_eval line 14) said a user interpretation decision was needed, and MILESTONE line 32 records the decision as auto-approved.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.1 meaning of A (Q compared with curve labels; table key ↔ stage point); §0.2 defines 자동승인.

### [Issue codebase_details-1-9] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 43, 226-230 (REPORT_M4_재설계.md, round-1 line numbers) (2 criteria table / 7.1 changes)
*   **Discrepancy Description:** The list of criterion reinterpretations is incomplete. MILESTONE G requires η and P(certified) to agree with W4 values. V-eval2 instead compared Aer against the W6b dmsim laws under rule S at the campaign N. The W4 P(cert) values were computed under rule R, so no matching W4 rule-S P(cert) exists. The summary of G in line 43 also drops the η requirement and the 'W4 값' reference.
*   **Rationale:** MILESTONE line 17: 'η와 P(certified)가 W4 값과 허용오차 ... 안에서 일치'. The decision record (MILESTONE lines 32-38) moves D and F to rule S but says nothing about G. V-eval2 line 20 and 8.2 use W6b dmsim laws as the reference (equal to the W4 laws, difference 0.0). 7.1 says it lists what was changed but leaves this out.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. G reference values were reinterpreted (rule S on the same laws) and §2 dropped 'η와 … W4 값'.
*   ***Proposed Edit:*** §2 criteria table restored with MILESTONE method column; §7.1 G reinterpretation bullet.

### [Issue comprehension-1-1] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 1-5, 9, 29-33, 112 (REPORT_M4_재설계.md, round-1 line numbers) (Title / 1. 요약 / 2. 배경 (Heilmeier: Objectives))
*   **Discrepancy Description:** The report never states in plain language what problem the circuit solves. Words that never appear: 'Shor', 'elliptic-curve discrete logarithm', the curve equation y^2 = x^3+2x+6, G = (1,3), Q = [d]G. It never says that recovering d from measurement records is the task, or what the a/b registers are (u, v first appear at line 112 as 'a-레지스터 4비트'). 'M4', 'M4R' and '원본 패키지' are never defined. Line 5 packs E(F₇), order 11, keys d = 1..10 and ibm_kingston into one jargon-heavy scope sentence.
*   **Rationale:** The Heilmeier standard requires a no-jargon objective that an engineer new to the project can follow. The defining context exists only elsewhere: SPEC.md lines 3-20 (goal, curve, G, Q = [d]G, semiclassical QPE registers) and REPORT_v5_재검증과_연구진행.md line 1 ('Shor ECDLP M1–M9 패키지'). A reader of this report alone cannot say what 'recovering a key' means or why CZ count matters.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same gap as design-1-1).
*   ***Proposed Edit:*** §0.1 defines the curve, G, Q = [d]G, key d, registers, M4/M4R and the original package with path.

### [Issue comprehension-1-2] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 7-27, 220-241 (REPORT_M4_재설계.md, round-1 line numbers) (1. 요약 / 7.2 한계 (Heilmeier: Impact))
*   **Discrepancy Description:** The report never says who benefits or what the result changes. It also drops the project's key framing caveat: building any of these lookup oracles requires classically enumerating the 11-element group, which at this size is as much work as solving the DLP. So the circuits are hardware benchmarks, not cryptanalysis. Searching the report for 암호, 벤치마크, Shor or ECDLP finds nothing.
*   **Rationale:** This caveat appears in SPEC.md line 38-39, W4 RESULTS §12 line 314, W1a line 31, W1b line 272 and V-eval2 VERIFICATION §2 line 66 ('이 결과는 하드웨어 벤치마크이고 암호 해독 시연이 아닙니다'). Without it, 'key recovery … certified' (lines 9-17) can be read as a quantum cryptanalysis result. The Heilmeier standard also requires an explicit 'who cares / what difference' answer, and the report has none.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same gap as design-1-1).
*   ***Proposed Edit:*** §0.2 impact paragraph and not-cryptanalysis caveat; §7.2 item 1.

### [Issue comprehension-1-3] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 13, 16, 19, 22, 80-87, 158, 167-174, 181-182 (REPORT_M4_재설계.md, round-1 line numbers) (Throughout (undefined project terms))
*   **Discrepancy Description:** Several project-specific terms that carry the verdict are never defined in the report. (a) T5: a 5-qubit T-shaped subgraph $2,$3,$4,$16,$23 with the control on the hub. (b) (4,4) = (m_a, m_b), the number of phase stages per register. (c) The noise settings K-median, K-layered, K-good, K-slow, K-mcm3, K-mcm5 and '×1.5/×2' (all error rates scaled). K-median is the setting criterion D is judged on. (d) H-direct, first used at line 84: R-variant a-stages plus L-direct b-stages. (e) L-conj and L-merged are only partly described. (f) dmsim, used in criterion G and lines 19 and 197. (g) Three different η quantities: η 'signal ratio' (line 22), η* (line 158) and η̂ (line 182). (h) N_T, used at line 181 before its meaning is given at 182.
*   **Rationale:** These terms are defined only in SPEC.md §1, §3, §6 and §8 and W4 RESULTS §2 lines 19-24 ('H-direct: hybrid: R-variant a-stages + L-direct b-stages'). Undefined η variants cause visible confusion. §3.5 lists L-direct η minimum 0.090, while §6.1 lists η* 0.0864–0.0960 for the same circuits and noise. W6b RESULTS line 108 explains that 0.090 is η(균일, oracle) and 0.0864 is the W2-projection η*, but the report never says so.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §0.3 glossary (policies, H-direct, T5, (4,4), KAT, dmsim, η(균일)/η*/η̂, margin, N90/N99, N_T) and noise-setting table.

### [Issue comprehension-1-4] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 133, 135, 218, 236 (REPORT_M4_재설계.md, round-1 line numbers) (5.3 통계량 선택 / 6.5 / 7.2(3))
*   **Discrepancy Description:** '여유' (margin) is used throughout and never defined. Mathematically it is min_j E_Q[f_d − f_j], the quantity that decides class (ii) membership and therefore whether the F bound applies at all. The report also mixes two scales without saying so. In line 135, 'K-median 최소 0.0394' is the raw margin (W6a §5.1, V-proof §4), while '×3 최소 0.00012' is the normalized margin (margin divided by statistic range, W6a §5.2 table). The raw ×3 value is +0.00021 (V-proof §4 line 69), and the normalized K-median value is 0.0235. Line 133's '−0.0093' for SPEC g is also normalized (raw −0.0079 per V-proof line 67 and W6b line 123). Line 236's 0.0039/0.0013 are raw.
*   **Rationale:** A reader comparing 0.0394 with 0.00012 in the same parenthesis will misjudge how close ×3 is to failure by about a factor of 2. Margin sign is the only bridge between the proved theorem and the simulated laws (THEOREM §2 note, §4 last bullet). Leaving it undefined hides why limitation 7.2(2)/(3) matters.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid; margin was undefined.
*   ***Proposed Edit:*** Margin defined in §0.3 and §5.2; raw values throughout.

### [Issue comprehension-1-5] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 22, 31, 89 (REPORT_M4_재설계.md, round-1 line numbers) (1. 요약 / 2. 배경 / 3.5)
*   **Discrepancy Description:** Line 31 says the 2,412-CZ package circuit has η ≈ 0.002 under K-median and 'therefore cannot be certified with any shot count (W4 F8)'. Three problems. (1) η ≈ 0.0019 was not measured on the package circuit. It comes from W4's proxy: the H-direct design padded with identity CZ pairs to about 2,410 CZ (W4 RESULTS §6, k = 130 row and line 220). (2) 'Any shot count' is an artefact of rule R's floor G_MIN = 1e-3 nats/shot (W4 line 220: '샷당 여유 ≈ 1e-5 < G_MIN … 규칙 R로는'), not a property of the circuit. Rule S has no such floor. (3) 'W4 F8' does not exist: neither w4_eval/RESULTS.md nor its JSON contains an F-numbered finding. Separately, 'REPORT_v5 §3' is the wrong section; the 2,412 vs 145 CZ discrepancy is in REPORT_v5 §0 item 3, the §1 table and §2 C2.
*   **Rationale:** The measured package numbers are different and weaker: SPEC.md line 11 gives η ≤ 0.0144 over 96 Heron-class settings, and REPORT_v5 line 14 says the circuit cannot certify within 8,192 shots per key. This is the report's stated root cause ('원인은 회로 크기였다', line 22), so its provenance matters.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-3).
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-1-6] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 19, 95, 207 (REPORT_M4_재설계.md, round-1 line numbers) (1. 요약 / 4 / 6.4 (criterion G))
*   **Discrepancy Description:** The summary's G figure, '|ΔP_cert| ≤ 10⁻⁴', is measured at N = 6,144 and 8,192, where P(cert) is about 1.0000 under both simulators. A difference near zero there is almost guaranteed and says little about agreement. V-eval2 also reported the informative comparison in the steep region (P between 0.2 and 0.9; N = 2,048 and 3,072): 0.025 for paired resamples and up to 0.041 for direct Aer tables (L08, 0.790 vs 0.831), close to the 0.05 tolerance. The report omits these. Line 95 then gives iteration 1's 0.046, which was measured at steep N = 1,024–4,096. A reader will wrongly conclude that agreement improved about 460-fold.
*   **Rationale:** V-eval2 VERIFICATION §8.2 lines 191-199: the steep-region numbers are listed as the sensitivity check. v_eval VERIFICATION line 19: the iteration-1 figure 0.046 was at N = 1,024–4,096 and was 0.0002 at N ≥ 2,048. The two iterations' figures are not comparable as presented.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as codebase_details-1-2).
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-1-7] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 9, 15, 122-125 (REPORT_M4_재설계.md, round-1 line numbers) (1. 요약 / 5.2 (criterion F scope))
*   **Discrepancy Description:** The summary row (line 15) states without qualification that '키 하나의 거짓 인증 확률은 9.0 × 10⁻⁷ 이하다'. The proof covers only two classes of data laws: i.i.d. product laws, and laws in which the true key is a weak f-maximizer. Membership is shown only by simulated margins, and the bound does not cover K-median ×4 and beyond, drift, or hardware laws. The report never defines '약한 f-최대자' (line 123), the condition the whole guarantee depends on.
*   **Rationale:** V-proof RESULTS line 11 gives the verdict as 'PROVED. 범위는 THEOREM.md가 진술한 두 클래스'. THEOREM §7 lists uncovered laws, and V-eval2 line 24 says membership of hardware laws is not shown. The caveat appears only at §7.2(2) (line 235), so readers of the summary see an unconditional guarantee.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid; also defined weak f-maximizer.
*   ***Proposed Edit:*** §1 row qualified; §5.2 defines classes (i), (ii) and weak f-maximizer.

### [Issue comprehension-1-8] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 9, 99-104, 224-230 (REPORT_M4_재설계.md, round-1 line numbers) (4. 1차 판정과 결정 / 7.1 판정)
*   **Discrepancy Description:** After the first verdict failed, four things changed: the judged design, the addition of rule S to SPEC, the replacement of D's stated method ('W2 디코더') with rule S, and the explicit addition of calibration shots to E. All are recorded as '결정(자동승인)'. The report never explains who or what auto-approved these changes. Lines 99 and 227 say '기준 문구는 바꾸지 않았다', yet line 229 admits that D's judging method differs from the written 판정 방법 column (F's column also says '디코더 몬테카를로'). The summary (line 9) does not mention any post-failure change. The report also omits evidence that would ease the concern: the literal W2 decoder (rule R) also passes D for this design.
*   **Rationale:** MILESTONE.md lines 32-38 record the decision as '자동승인' with no named approver. W7 RESULTS §6 line 120 (rule R diagnostic: K-median P(10개 모두) 1.0000) and W4 line 79 (L-direct rule R P = 1.000 at 8,192) show D would pass under the written method too. Only F actually required rule S. A fresh reader cannot judge whether the goalposts moved or who authorised it.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-5).
*   ***Proposed Edit:*** Same edit; §7.1 states the rule change matters only for F.

### [Issue comprehension-1-9] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 209-218 (REPORT_M4_재설계.md, round-1 line numbers) (6.5 오케스트레이터 재확인)
*   **Discrepancy Description:** The row 'uniform null 20,000 / product null 20,000 → certifications 0 / 0' has no persisted evidence. verification/orch_recheck/orch_recheck.json contains only the per-file P(cert) and margins for N = 5,120 and 6,144. The null counts are only print()ed by orch_recheck.py (lines 38, 44), and there is no log file in the directory. The script writes its JSON to a session scratchpad path (/private/tmp/claude-501/s/460337186513/scratchpad/orch_recheck.json, line 46), not to the cited directory, so re-running it does not regenerate the cited file. The script also identifies each file's key by the argmax of the margin (lines 11-16), not by the noiseless law. Its margin check therefore cannot come out negative, and its 'K-median 최소 여유 0.0394' is not an independent confirmation of class (ii).
*   **Rationale:** The task requires reported numbers to agree with evidence files. The keys in the JSON ([키 순서 생략]) do match V-eval2's noiseless mapping, so the P(cert) rows are fine. The null row and the 'confirmation' nature of the margin row are not supported as described. The 검증자 값 '0 / 0' compares against V-eval2 runs of 200,000 at N = 8,192/40,960, not 20,000.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-11); V-eval2 trial counts now given.
*   ***Proposed Edit:*** Same edit.

### [Issue design-1-1] [`design`] - Severity: Major
*   **Affected Scope:** Lines 1-9, 21-27 (REPORT_M4_재설계.md, round-1 line numbers) (Title / 1. Summary (Heilmeier: Objectives, Impact, State of the Art))
*   **Discrepancy Description:** There is no plain-language statement of what is being attempted or why it matters. The report never says Shor, discrete logarithm, ECDLP, phase estimation, cryptography or benchmark (grep returns zero matches). The opening is jargon throughout: E(F7), r = 11, dynamic circuit, K-median, eta, KAT, L-direct/T5/(4,4), e-process. It also leaves out the framing caveat that every other track carries: building the lookup oracle classically enumerates the 11-element group, which at this size is as much work as solving the DLP classically. The result is therefore a hardware benchmark, not a cryptanalytic demonstration. State of the art is limited to the internal package baseline. Prior hardware Shor/ECDLP demonstrations and the compiled-Shor critique are not mentioned.
*   **Rationale:** The Heilmeier standard requires a jargon-free Objective and an explicit Impact ('who cares, what difference'). A fresh reader cannot tell from this report that the circuit is a Shor-type key-recovery benchmark. The reader may also assume a successful 'key certification' means cryptanalytic capability. The caveat appears in the sources but not in the report: SPEC.md lines 38-39, w4_eval/RESULTS.md line 314, w1a_direct/RESULTS.md line 31, w6_ldirect/RESULTS.md line 43, and verification/v_eval2/VERIFICATION.md line 66 ('이 결과는 하드웨어 벤치마크이고 암호 해독 시연이 아닙니다'). SPEC.md lines 35-36 and section 8 already cite the Smolin-Smith-Vargo compiled-Shor class and Monz 2016 as context.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Objective, impact, not-cryptanalysis caveat and prior work were missing.
*   ***Proposed Edit:*** Added §0.1 (plain-language objective), §0.2 (impact, SPEC §1 caveat, prior work incl. Smolin–Smith–Vargo, Monz 2016, Córcoles 2021), §7.2 item 1.

### [Issue design-1-2] [`design`] - Severity: Major
*   **Affected Scope:** Lines 15 (also 9, 124) (REPORT_M4_재설계.md, round-1 line numbers) (1. Summary table – 인증 규칙 row)
*   **Discrepancy Description:** The summary states the bound without its conditions: '키 하나의 거짓 인증 확률은 9.0 × 10⁻⁷ 이하다. 점근 근사 없이 증명했고'. The theorem bounds false certification only when the observed data law is in class (i) (i.i.d. product law) or class (ii) (the true key is a weak f-maximizer). It also requires i.i.d. shots with outcome-independent row order for (i), and N fixed before target data. Laws outside both classes are not covered at all.
*   **Rationale:** Each source states the bound with these conditions: THEOREM.md section 4 (lines 108-113) and section 7; v_proof/RESULTS.md line 11 ('F-analytic: PROVED. 범위는 THEOREM.md가 진술한 두 클래스'); v_eval2/VERIFICATION.md line 24. The report qualifies it only in sections 5.2 and 7.2(2). Readers of the summary table, the most-read part, get an unconditional guarantee. V-proof's D1 test shows the cost of breaking the i.i.d. condition: P(cert) is about 1 at N = 1,024 for non-identical product shots (v_proof/RESULTS.md line 29).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 table row now states classes (i)/(ii), simulated membership up to ×3, hardware membership not shown.

### [Issue design-1-3] [`design`] - Severity: Major
*   **Affected Scope:** Lines 22, 31, 89 (REPORT_M4_재설계.md, round-1 line numbers) (1. 새로 알게 된 것 / 2. 배경 / 3.5)
*   **Discrepancy Description:** The report gives the package circuit's signal as 'η ≈ 0.002 at 2,412 CZ' and concludes '어떤 샷 수로도 인증할 수 없다(W4 F8)'. The 0.0019 figure does not come from the package file. It comes from a proxy: the H-direct circuit padded with identity CZ pairs to about 2,410 CZ (W4 break-even curve, k = 130). For the actual package file, R1 found eta <= 0.0144 across 96 settings. The 'no shot count suffices' conclusion follows from rule R's misspecification floor G_MIN = 1e-3 nats/shot. It is not a fundamental impossibility, and rule S, which the report adopts, has no such floor. W4 RESULTS.md has no 'F8'. The F8 labels in the repo belong to W1a/W1b (verification/v_synth/VERIFICATION.md lines 84, 88).
*   **Rationale:** Source passages: w4_eval/RESULTS.md section 6, line 210 (k=130 row: eta 0.0019) and line 220 ('샷당 여유 ≈ 1e-5 < G_MIN = 1e-3이라 규칙 R로는 어떤 샷 수로도 인증 불가 ... R1이 실제 패키지 파일에서 얻은 η ≤ 0.0144'). SPEC.md line 11 gives eta <= 0.0144 for the package file. w2_decoder/RESULTS.md line 222 attributes non-certification to the G_MIN floor. The first 'new finding' bullet makes a causal root-cause claim on top of this misattributed number.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. η≈0.002 is the padded proxy; package file η ≤ 0.0144 (R1); 'any shot count' is rule R's G_MIN floor; 'W4 F8' does not exist.
*   ***Proposed Edit:*** §1 bullet and §2 rewritten; citations now W4 RESULTS §6 and REPORT_v5 §0 item 3 / §2 C2; break-even labelled rule R (§3.5).

### [Issue design-1-4] [`design`] - Severity: Major
*   **Affected Scope:** Lines 152, 240 (REPORT_M4_재설계.md, round-1 line numbers) (6.1 W6b blind delivery / 7.2(7))
*   **Discrepancy Description:** The report says '파일과 키의 대응표는 봉인 디렉터리에만 있다.' The evidence files contradict this. The full target mapping (L01→[생략], L02→[생략], L03→[생략], L04→[생략], L05→[생략], L06→[생략], L07→[생략], L08→[생략], L09→[생략], L10→[생략]) is published in plain text in verification/v_eval2/VERIFICATION.md line 62 and verification/v_proof/RESULTS.md line 72. It also appears as file/key pairs in verification/orch_recheck/orch_recheck.json. The blinding of the delivered files is therefore already broken for anyone with repository access. Section 7.3 recommends running the hardware campaign with these files, and section 7.2(7) presents the blind as intact apart from CZ-count leakage.
*   **Rationale:** The campaign's 'blind, certified' claim (SPEC.md line 4) and the W7 analyst-isolation procedure (w7_campaign/RESULTS.md line 170, checklist item 12) depend on the analyst not knowing the file→key map. If the user submits these same files, the result is not blind with respect to anyone who can read the verification reports.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as codebase_details-1-1).
*   ***Proposed Edit:*** Same edit.

### [Issue design-1-5] [`design`] - Severity: Major
*   **Affected Scope:** Lines 99-104, 226-230 (REPORT_M4_재설계.md, round-1 line numbers) (4. 결정 / 7.1 판정)
*   **Discrepancy Description:** The MILESTONE REACHED verdict depends on interpretation decisions that a workflow auto-approved ('결정(자동승인)'). The milestone itself was defined by the user. The first verifier explicitly asked for a user decision on interpretation. The key deviation is criterion D: its method column says 'W2 디코더로 몬테카를로 시행', but D was judged with rule S. Line 227 says '기준 A–G의 문구는 바꾸지 않았다', yet the method stated in D's 판정 방법 column was replaced. The report does not say whether the user has seen or confirmed these decisions. Evidence exists that would close the gap, but the report does not cite it.
*   **Rationale:** MILESTONE.md line 4 ('정의 근거: 사용자 지시'). v_eval/VERIFICATION.md line 14 ('사용자의 해석 결정이 필요합니다'). MILESTONE.md lines 32-38 (auto-approved decision) and line 51. Literal-D evidence that is available: w4_eval/RESULTS.md table row 10 (L-direct/T5/(4,4), rule R, min P(cert) 0.923 at N = 4,096 and 1.000 at 8,192, within the E budget), and w7_campaign/RESULTS.md line 120 (rule R diagnostic on the same tables: K-median P(all 10) = 1.0000).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. The auto-approved status and the D method change were not visible in §1; rule-R evidence for literal D exists.
*   ***Proposed Edit:*** §0.2 defines 자동승인; §1 '판정에 쓴 해석 결정'; §7.1 lists deviations, rule-R D evidence (W4 0.923@4,096, 1.000@8,192; W7 rule-R 1.0000).

### [Issue design-1-6] [`design`] - Severity: Major
*   **Affected Scope:** Lines 25, 184, 232-241 (REPORT_M4_재설계.md, round-1 line numbers) (1 / 6.3 W7 / 7.2 한계)
*   **Discrepancy Description:** The report presents KAT plus the asymmetric bit-pattern canary as the fix for pipeline errors ('추가 샷 없이 0회로 줄였다'). It does not disclose the error classes that W7 found the pair cannot catch. Those errors would let rule S confidently certify a wrong key, and that case lies outside the theorem.
*   **Rationale:** w7_campaign/RESULTS.md section 11, item 4 lists two undetected classes: (a) 575 of 40,319 record-bit permutations (permutations among equal-valued bits of the two patterns, also section 4, line 75); (b) non-record errors that keep the limits for keys 2 and 3 but change other keys, e.g. a compile error affecting only one stage constant. Class (b) is not in the simulated error list. THEOREM.md section 7, item 1: when another key is the f-maximizer, the certification probability tends to 1 as N grows, and no statistical rule protects against this. On hardware these are the main remaining routes to a confident wrong answer, and section 7.2 does not mention them.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.2 item 5 (575/40,319 permutations; non-record errors preserving keys 2,3) with THEOREM §7 consequence.

### [Issue design-1-7] [`design`] - Severity: Major
*   **Affected Scope:** Lines 243-247 (whole document) (REPORT_M4_재설계.md, round-1 line numbers) (7.3 후속 작업 (Heilmeier: Cost, Timeline))
*   **Discrepancy Description:** The Cost and Timeline questions are not answered. There is no timeline, decision gate or owner for the follow-ups (re-registration of the tie rule, re-blinding, hardware run, recalibration), apart from '사용자'. The report does not state the compute or effort cost of the simulation campaign, e.g. roughly 1e7–1e8 Monte Carlo tables and multi-hour Aer runs. QPU cost is given only for the R5-model worst path.
*   **Rationale:** The heilmeier-standard.md 'Cost' and 'Timeline' requirements are explicit. The persona lists missing cost estimates as a standard compliance gap. A reader planning the hardware step cannot tell how long it will take, what happens if probes show per-shot cost above 0.821 ms, or what re-registration and re-blinding involve.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.3 table with order, owner, cost, gating; compute used summarised.

### [Issue zoom_out-1-1] [`zoom_out`] - Severity: Major
*   **Affected Scope:** Lines 1-45 (esp. 5, 13, 35-43) (REPORT_M4_재설계.md, round-1 line numbers) (Header / §1 요약 / §2 배경과 판정 기준)
*   **Discrepancy Description:** A new reader cannot find the problem being solved. The report never says this is a Shor-type ECDLP circuit for y^2 = x^3 + 2x + 6 over F_7 with G = (1,3) and Q = [d]G, or that 'key d' means the discrete log being recovered. The jargon in the headline table (line 13) and the criteria table (lines 37-43) is never defined: L-direct / L-conj / L-merged / H-direct, T5, (4,4) = (m_a, m_b), K-median / K-layered / K-good / K-slow / K-mcm3/5, the ×1.5/×2/×2.5 scenarios, dmsim, η vs η*, N90/N99, KAT, R5, REPORT_v5, and 'W4 F8'. The W5 track, which defines the ×f scenarios and the KAT error list used in §6.3, is never mentioned.
*   **Rationale:** Zoom-Out Standard §0 asks that the objective and its motivation can be understood from the document itself. All of these definitions exist only in SPEC.md (lines 3-20 for the problem, §1 for policies, §3 for layouts, §4 for (m_a, m_b), §6 and §8 for noise settings), so the report is not self-contained. A grep of the report finds no 'Shor', 'ECDLP', curve equation, 'G = (1,3)' or '[d]G'.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §0.1 problem statement and §0.3 glossary with pointers to SPEC sections.

### [Issue zoom_out-1-2] [`zoom_out`] - Severity: Major
*   **Affected Scope:** Lines 102, 150-152, 232-241 (REPORT_M4_재설계.md, round-1 line numbers) (§4 결정 2 / §6.1 W6b / §7.2 한계)
*   **Discrepancy Description:** The report leaves out the framing caveat that every upstream source states: this is a hardware benchmark of coherent dynamic-circuit execution, not cryptanalysis, because classically enumerating the 11-element group is as much work as solving the DLP. It also presents the strict reading of criterion A (blocks keyed by permutation table, line 102 and line 150) as real d-free compilation. It does not say that the table key is one-to-one with the stage point, so the lookup does identify which translation is used. In practice compile_strict.py is a third compile path: it joins w4lib.compile_stage_blocks and its wrapper w5lib.compile_public, and its output is bit-identical to W4.
*   **Rationale:** SPEC.md lines 38-39 ('All R6 circuits are hardware benchmarks ... not cryptanalysis'), W4 RESULTS §12 line 314, W6b RESULTS §1 line 43 (the honest-limitation paragraph: 'the table key is one-to-one with the stage point ... it does not hide point information'), V-eval2 VERIFICATION line 66, and V-synth VERIFICATION line 76 all state this. A grep of the report for 암호/벤치마크/열거/DLP returns nothing. For a Shor-ECDLP report this is the most important 'what this verdict does not say'. Leaving it out invites readers to over-read 'd를 쓰지 않는 컴파일'. Code search shows w4_eval/w4lib.py:388 compile_stage_blocks and w6_ldirect/compile_strict.py:159 compile_public produce the same ops (W6b RESULTS line 15).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Criterion A is formal compliance; table key is one-to-one with the stage point; compile_strict reproduces W4 ops.
*   ***Proposed Edit:*** §6.1 paragraph on the meaning of A; §7.2 item 1.

### [Issue zoom_out-1-3] [`zoom_out`] - Severity: Major
*   **Affected Scope:** Lines 16, 186-191, 232-238 (REPORT_M4_재설계.md, round-1 line numbers) (§1 요약 / §6.3 W7 / §7.2 한계 1·5)
*   **Discrepancy Description:** The report does not draw out how little noise margin the registered protocol has. At K-median ×1.5 (η* 0.028-0.033) the campaign STOPs in 100% of runs, with P(all 10) = 0, while line 234 says real devices are likely worse than the model. The billing limit compounds this. Line 238 says per-shot cost above 0.821 ms breaks the static worst path, and R5's only recorded figure is 1.03-1.28 ms/shot. At about 1.1 ms/shot the budget guard caps N_T at 20,480, but K-layered runs mostly need N_T = 32,768. So K-layered-level noise plus R5-level billing would mostly STOP as well. The summary reports P = 1.0000 without this context.
*   **Rationale:** W7 RESULTS line 114 (×1.5 → STOP, P = 0) and line 119 (A' KAT not certified 79.7%, table STOP 19.4%). W7 line 99 (budget guard example: ĉ = 1.1 ms → 20,480). W7 line 109 (K-layered N_T 20,480-40,960, 32,768 in 67% of runs). V-eval2 line 143 (R5 1.03-1.28 ms/shot). This bears directly on the follow-up hardware run in §7.3.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 rows (×1.5 STOP; budget context) and §7.2 item 4 (1.1 ms → N_T ≤ 20,480; K-layered needs 32,768 in 67 %).

### [Issue zoom_out-1-4] [`zoom_out`] - Severity: Major
*   **Affected Scope:** Lines 152, 240 (REPORT_M4_재설계.md, round-1 line numbers) (§6.1 W6b / §7.2 한계 7)
*   **Discrepancy Description:** Line 152 says the file-to-key mapping is only in the sealed directory ('파일과 키의 대응표는 봉인 디렉터리에만 있다'). That is false at the time of this report. The full mapping L01→[생략], L02→[생략], ..., LK1→[생략], LK2→[생략] is published in two unsealed verification reports, and per-file CZ counts are also published. These same IDs are frozen in campaign_v3.json (PUB order and file sha256), so the hardware campaign the report hands to the user would reuse IDs whose keys are already public in the repository.
*   **Rationale:** V-eval2 VERIFICATION.md line 62 (full mapping) and line 81 (CZ per file ID). V-proof RESULTS.md line 72 (full mapping). W7 RESULTS line 58 (Job B PUB order fixed in campaign_v3.json). W7 checklist item 12 relies on the analyst receiving only analyst_view.json plus shots. §7.2.7 mentions only CZ/placement leakage, not the published mapping.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as codebase_details-1-1).
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-1-5] [`zoom_out`] - Severity: Major
*   **Affected Scope:** Lines 4, 9, 99-104, 226-230 (REPORT_M4_재설계.md, round-1 line numbers) (Header 상태 / §1 결론 / §4 결정 / §7.1 판정)
*   **Discrepancy Description:** The summary declares the milestone reached ('완료', 'A–G를 모두 충족'). It does not say that the verdict depends on interpretive decisions labelled '자동승인' (auto-approved), and that term is never defined. Those decisions are: (a) replacing D's prescribed method ('W2 디코더') with rule S; (b) switching the judged design after the first failed verdict; (c) the strict reading of A; (d) reading the header 'A–F' as a typo. They are disclosed only in §4 and §7.1, and '기준 문구는 바꾸지 않았다' sits next to an admitted departure from D's method column.
*   **Rationale:** MILESTONE.md line 4 says the criteria were defined by user instruction ('사용자 지시'). Line 14 (D method column: 'W2 디코더로 몬테카를로') and lines 32-38 (decisions marked 자동승인). Each decision is reasonable, but a user reading only §1 would not know that one user-defined criterion was judged by a different method than written, or that no explicit user ratification is recorded.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-5).
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-1-14] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 55, 241 (REPORT_M4_재설계.md, round-1 line numbers) (3.1 / 7.2 item 8)
*   **Discrepancy Description:** '증명된 하한 9–12 CZ' mixes layouts. For the judged T5 layout the proven bound is 9–10; 10–12 is path5.
*   **Rationale:** W1a RESULTS lines 23 and 196: T5 9–10, path5 10–12.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit (§3.1).

### [Issue codebase_details-1-15] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 59, 62 (REPORT_M4_재설계.md, round-1 line numbers) (3.2 W1b)
*   **Discrepancy Description:** '전결합 25 CZ' and 'F₁₃⁻¹의 최소 CZ 비용 31' are model costs (CX=1, CCX=6, C3X=14), not native CZ counts.
*   **Rationale:** W1b RESULTS lines 18, 79 and 257-260 mark these [증명-모델]. v_synth VERIFICATION line 88 confirmed the F13 witness only partially; the lower bound was not reproduced.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §3.2 states model-only; F₁₃⁻¹ removed.

### [Issue codebase_details-1-16] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 67 (REPORT_M4_재설계.md, round-1 line numbers) (3.3 W1c)
*   **Discrepancy Description:** The report quotes the m_a = 3 a-register total (about 32 CZ), but the designs are (4,4). It also omits that a3 R-blocks were found for only 6 of 24 T5 layouts.
*   **Rationale:** W1c RESULTS lines 12, 90, 101 and 116: m_a = 4 total 66 CZ at T5 [0,2,3,4]. W4 per-stage counts are [4, 9, 20, 33].
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §3.3 now gives the (4,4) total 66 CZ (4/9/20/33) and a3 coverage 6 of 24 T5 assignments.

### [Issue codebase_details-1-17] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 171-172 (REPORT_M4_재설계.md, round-1 line numbers) (6.2)
*   **Discrepancy Description:** H-direct N99 is shown as '–' for K-good and K-slow, but values exist.
*   **Rationale:** W6a RESULTS lines 151-152: N99 = 501 (K-good) and 2,093 (K-slow).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Filled.

### [Issue codebase_details-1-18] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 150 (REPORT_M4_재설계.md, round-1 line numbers) (6.1)
*   **Discrepancy Description:** '단계마다 ... EC 덧셈 88회' reads as 88 per stage. 88 is the total (8 stages × 11).
*   **Rationale:** W6b RESULTS line 34; V-eval2 line 56 ('ec_add 88(8단계 × 11 라벨)').
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.1 '단계당 EC 덧셈 11회, 합계 88회'.

### [Issue codebase_details-1-19] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 124, 133 (REPORT_M4_재설계.md, round-1 line numbers) (5.2 / 5.3)
*   **Discrepancy Description:** (a) The per-key row names '합집합 상한' as its tool, but the bound is max(α2, 9α1) over the union of the two classes. A union bound across the classes would give α2 + 9α1 = 1.0e-6. (b) '여유가 음수이면 N이 클 때 틀린 키를 인증한다' overstates: certification also needs the independence test to pass, which requires u and v to still be dependent, and a unique winner.
*   **Rationale:** THEOREM 정리 4, line 111 (max); THEOREM 2.1, line 80 ('u와 v가 아직 의존적이면').
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §5.2 tool column 'max(α2, 9α1)'; §5.3 '인증할 수 있다' with the dependence condition.

### [Issue codebase_details-1-20] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 188-189, 161, 246 (REPORT_M4_재설계.md, round-1 line numbers) (6.3 / 6.1 / 7.3)
*   **Discrepancy Description:** (a) The K-median N_T distribution leaves out the one N_T = 12,288 path that V-eval2 observed. The K-layered STOP is 0.22% (20 cap + 2 KAT not certified), not cap only. (b) The Aer shot-branching TVD 0.205 comes from one 3-measurement e_ro = 0.3 test, but the report states it generally. (c) The path 'user_tools/campaign_tools.py' does not resolve; the file is w7_campaign/user_tools/campaign_tools.py.
*   **Rationale:** V-eval2 lines 120 and 123; W7 line 118; W6b lines 139-144. Glob finds no research/r6_m4_redesign/user_tools/.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.3 adds the 12,288 path and K-layered STOP composition; §6.1 TVD 0.205 test-circuit qualifier; full user_tools path.

### [Issue comprehension-1-10] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 158 (REPORT_M4_재설계.md, round-1 line numbers) (6.1 표)
*   **Discrepancy Description:** 'η* (K-median) | H-direct 0.169 이상' is wrong. 0.169 is H-direct's minimum η(균일, oracle fit). Its η* (W2 projection) ranges from 0.164 (key 10) to 0.178.
*   **Rationale:** W4 RESULTS §4 per-key table lines 152-161: η*(W2 투영) for d = 10 is 0.164 and for d = 1 is 0.166.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as codebase_details-1-3).
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-1-11] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 159, 84 (REPORT_M4_재설계.md, round-1 line numbers) (6.1 표 / 3.5)
*   **Discrepancy Description:** H-direct 'block correctness: 도달 가능 정의역에서만' overgeneralises. Only the a-stage blocks are R-variant; the b-stage blocks are full-domain L-direct blocks, exact on all 32 basis states.
*   **Rationale:** W4 RESULTS line 9 and line 22. Line 247 of the report states this correctly.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.1 table: a-stage blocks reachable-domain only, b-stage blocks full.

### [Issue comprehension-1-12] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 171-172 (REPORT_M4_재설계.md, round-1 line numbers) (6.2 표)
*   **Discrepancy Description:** H-direct N99 for K-good and K-slow is shown as '–', but W6a reports 501 and 2,093.
*   **Rationale:** W6a RESULTS §5.3 lines 151-152. A dash reads as 'not computed'.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Filled.

### [Issue comprehension-1-13] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 55, 241 (REPORT_M4_재설계.md, round-1 line numbers) (3.1 / 7.2(8))
*   **Discrepancy Description:** '증명된 하한은 … 9–12 CZ뿐이다' merges T5 (9–10) with path5 (10–12). The judged design is T5. 'Only' also understates: W1b's model-restricted proof of a 33-CZ minimum core applies to L-direct blocks within the same gate model.
*   **Rationale:** W1a RESULTS line 23 ('T5 9–10, path5 10–12'). W1b RESULTS §5 line 255 (the 33-CZ core bound is also an L-direct block bound in that model).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid in part. Native bound fixed; the 33-CZ model bound is stated as model-only in §3.2 rather than as an L-direct block bound.
*   ***Proposed Edit:*** §3.1, §3.2.

### [Issue comprehension-1-14] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 62 (REPORT_M4_재설계.md, round-1 line numbers) (3.2 W1b)
*   **Discrepancy Description:** 'F₁₃⁻¹' and 'R4' are never defined. The value 31 is a cost in a model (X = 0, CX = 1, CCX = 6), not a native CZ count. The independent verifier only partially confirmed it: the witness was confirmed, but the lower bound '≤ 30 impossible' was not reproduced.
*   **Rationale:** W1b RESULTS §6 lines 259-260. v_synth VERIFICATION line 88 ('부분 확인 … ≤ 30 없음(하한)은 재현하지 않았습니다').
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** F₁₃⁻¹ removed (off-topic, partially verified).

### [Issue comprehension-1-15] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 67 (REPORT_M4_재설계.md, round-1 line numbers) (3.3 W1c)
*   **Discrepancy Description:** The report quotes the a-register total for m_a = 3 (about 32 CZ), but every design discussed is (4,4). The relevant figure for H-direct T5 (4,4) is 66 CZ (a0..a3 = 4/9/20/33).
*   **Rationale:** W1c RESULTS §4 line 101 and line 125. W4 per-stage list [4, 9, 20, 33].
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-1-16] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 161 (REPORT_M4_재설계.md, round-1 line numbers) (6.1)
*   **Discrepancy Description:** The 'TVD 0.205' Aer shot-branching failure came from a 3-measurement test circuit with exaggerated readout error e_ro = 0.3, not from the delivered circuits under K-median. As written, it reads as if the real circuit's distribution was off by 0.205.
*   **Rationale:** W6b RESULTS §6.1 lines 139-144.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.1 qualifier (3-measurement test circuit, e_ro 0.3).

### [Issue comprehension-1-17] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 143, 245 (REPORT_M4_재설계.md, round-1 line numbers) (5.4 / 7.3)
*   **Discrepancy Description:** The report limits the unspecified D0 tie rule to 'N ≤ 16인 표'. V-eval2 also found a 0.015-nat difference in log E_I at N = 256 and 6,144 (the operational N) under the ×2.5 law. That difference arises because V-eval2 already implements the 'tolerance → smaller key' rule proposed in §7.3, which deviates from the normative rule_s.py.
*   **Rationale:** V-eval2 VERIFICATION §1 line 41. V-proof line 39 ('실제 규범은 sha로 고정된 rule_s.py').
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §5.4 item 1 adds the operational-N 0.015-nat difference and the re-registration note.

### [Issue comprehension-1-18] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 136 (REPORT_M4_재설계.md, round-1 line numbers) (5.3 사전 등록)
*   **Discrepancy Description:** '데이터가 생기기 전에' is ambiguous. The excluded 'data' is hardware target data, which does not yet exist. The statistic, the visibilities V and the θ grid were tuned on the same simulated L-direct K-median and K-layered laws later used to evaluate criterion D, selecting among 1,400 candidates. D's power figures are therefore in-sample. Validity is unaffected, and the D margin is large.
*   **Rationale:** W6a RESULTS §3 line 46 (objective J uses N90 on the L-direct laws) and §3.1 line 50 (V fitted to the K-median laws). THEOREM §0.1 line 41.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-15).
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-1-19] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 80-89, 165 (REPORT_M4_재설계.md, round-1 line numbers) (3.5 / 6.2)
*   **Discrepancy Description:** N90 is used in §3.5 but defined only at line 165. The break-even values (about 423 and 737 CZ) are specific to rule R and H-direct padding, but they are quoted in the summary (line 22) as general 'certifiable in thousands of shots' thresholds without that qualifier.
*   **Rationale:** W4 RESULTS §6 uses rule R with its G_MIN floor. Rule S N90s differ (W6a: 3,370 vs rule R 4,013 for L-direct).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** N90/N99 defined in §0.3; rule-R qualifier added in §1, §3.5.

### [Issue comprehension-1-20] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 18, 41, 238 (REPORT_M4_재설계.md, round-1 line numbers) (1 / 2 (Heilmeier: Cost))
*   **Discrepancy Description:** The source of the 600 s budget is never explained: the IBM Open Plan allows 600 QPU-seconds per rolling 28 days (SPEC line 4). The 'R5 시간 모형' is unexplained and unlinked. There is no statement of the simulation and compute resources spent on the redesign.
*   **Rationale:** The Heilmeier Cost question. Without the 28-day-window context, a reader cannot tell whether the 188.6 s worst path must fit one window, or how much margin remains for retries.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (cost).
*   ***Proposed Edit:*** §0.3 budget model; §7.3 cost column.

### [Issue comprehension-1-21] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 31, 62, 66, 238, 243-247 (REPORT_M4_재설계.md, round-1 line numbers) (References / 7.3 (Heilmeier: Timeline))
*   **Discrepancy Description:** Several citations lack paths or full references: REPORT_v5 (actual path /Users/topamini/code/양자연구/REPORT_v5_재검증과_연구진행.md), R4, R5, and 'Monz 2016' (doi given in SPEC §8). §7.3 lists follow-ups with no owner beyond 'user' and no timeline.
*   **Rationale:** Comprehension persona: references must be linked. Heilmeier: Timeline.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (timeline/references).
*   ***Proposed Edit:*** §7.3 order and gating; §0.2 literature pointer.

### [Issue design-1-10] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 142-144 (REPORT_M4_재설계.md, round-1 line numbers) (5.4 검증)
*   **Discrepancy Description:** 'V-proof가 지적한 작은 문제 두 가지' undercounts. V-proof reported one unspecified tie rule, two overstatements and one understatement. The omitted overstatement is that the SPEC section 9 guarantee (i) says 'every product law' and drops i.i.d. SPEC.md line 139 still carries that wording, yet the report names SPEC section 9 as the home of rule S (lines 15, 103). The D1 result (non-i.i.d. product sequence gives P(cert) of about 1 at N = 1,024) is the quantitative evidence behind limitation 7.2(4) and is not cited.
*   **Rationale:** v_proof/RESULTS.md line 29 and section 7, lines 94-97.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Three V-proof points plus the loose-α understatement.
*   ***Proposed Edit:*** §5.4 lists all items; SPEC §9 correction appended (i.i.d., normative definition); V-proof D1 cited.

### [Issue design-1-11] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 209-218 (REPORT_M4_재설계.md, round-1 line numbers) (6.5 오케스트레이터 재확인)
*   **Discrepancy Description:** The orchestrator re-check is weaker than it appears:
- It imports W6a's own rule_s.py, so it is not an independent implementation.
- It assigns each file's key by the argmax of the margin (orch_recheck.py lines 11-16), so the 'K-median 최소 여유 0.0394' row confirms nothing unless cross-checked against the noiseless mapping.
- The uniform and product null counts (line 217) are only printed to stdout and are not in orch_recheck.json.
- The script writes its JSON to a session scratchpad path (line 46), not to the evidence directory.
*   **Rationale:** verification/orch_recheck/orch_recheck.py and orch_recheck.json; the JSON contains only the 5120 and 6144 P(cert) rows.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Re-check reused rule_s.py, keyed files by margin argmax, and did not persist nulls.
*   ***Proposed Edit:*** orch_recheck.py rewritten: keys by TVD to ideal law (agree 12/12 with V-eval2), nulls and max log E_I persisted, output inside the repo, log saved; §6.5 relabelled same-code replication.

### [Issue design-1-12] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 158, 171-172 (REPORT_M4_재설계.md, round-1 line numbers) (6.1 table / 6.2 table)
*   **Discrepancy Description:** In the 6.1 row 'η* (K-median)', the H-direct value '0.169 이상' is the minimum of eta(uniform). The minimum eta* (W2 projection) is 0.164 (key 10), so the row mixes two definitions. In the 6.2 table, H-direct N99 for K-good and K-slow is shown as '–', but W6a reports 501 and 2,093.
*   **Rationale:** w4_eval/RESULTS.md key table (d = 10: eta 0.169, eta* 0.164); w6_rigorous/RESULTS.md section 5.3, lines 151-152.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** H-direct η* 0.164–0.178; N99 501 / 2,093 filled (§6.1, §6.2).

### [Issue design-1-13] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 55, 62, 241 (REPORT_M4_재설계.md, round-1 line numbers) (3.1 / 3.2 / 7.2(8))
*   **Discrepancy Description:** Two claims are stated more broadly than the sources support:
- 'F₁₃⁻¹의 최소 CZ 비용이 정확히 31임을 보였다' holds only within the R4 cost model. V-synth only partially confirmed it (witness checked, the lower bound '≤ 30 impossible' not reproduced), and the term is undefined in the report.
- The proven lower bound is quoted as 9–12 CZ per block. For T5, the judged layout, it is 9–10; 10–12 is for path5.
*   **Rationale:** verification/v_synth/VERIFICATION.md line 88; w1a_direct/RESULTS.md line 23.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** T5 9–10 (path5 10–12); F₁₃⁻¹ by-product removed as off-topic.

### [Issue design-1-14] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 18, 182 (REPORT_M4_재설계.md, round-1 line numbers) (1 QPU 예산 / 6.3)
*   **Discrepancy Description:** The budget summary gives only 188.6 s. It leaves out the pessimistic per-PUB value of 473.3 s, which leaves 6.7 s of margin. It also leaves out that the worst path breaks 480 s at 0.821 ms per shot, below the 1.03–1.28 ms per shot recorded in R5. Line 182, 'η̂ ≥ 0.0817이면 8,192', is imprecise: eta-hat >= 0.0817 maps to N_T <= 8,192, and K-median gave 6,144 in 10% of runs.
*   **Rationale:** v_eval2/VERIFICATION.md section 6, line 143; w7_campaign/RESULTS.md lines 54 and 98.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 budget row (473.3 s, 0.821 ms, R5 1.03–1.28 ms); §6.3 example reworded.

### [Issue design-1-15] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 133-136, 169-177, 246 (REPORT_M4_재설계.md, round-1 line numbers) (5.3 / 6.2 / 7.3)
*   **Discrepancy Description:** The power figures are in-sample. The visibility model V, the theta grid and the eta-hat→N_T power law were all fit on the same dmsim laws that are then used to report D power and N_T. Validity is unaffected, but hardware power may be lower and the frozen V cannot be refit without re-registration. Section 7.2 does not say this.
*   **Rationale:** w6_rigorous/RESULTS.md section 9, items 4 and 9; section 3.1 (V fit to the K-median laws).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §5.3 last bullet and §7.2 item 8 (power in-sample).

### [Issue design-1-8] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 133, 135 vs 218, 236 (REPORT_M4_재설계.md, round-1 line numbers) (5.3 / 7.2(3))
*   **Discrepancy Description:** Raw and normalized class-(ii) margins are mixed without labels. Line 135 places 'K-median 최소 0.0394' (raw) next to '×3 최소 0.00012', which is the normalized margin from W6a section 5.2. The raw x3 margin is +0.00021 (V-proof section 4). Line 133's −0.0093 is also normalized, while V-proof and W6b give the raw figure as −0.0079. Line 236 uses raw values (0.0039, 0.0013).
*   **Rationale:** Source values: w6_rigorous/RESULTS.md section 5.2 header ('정규화 여유 = 여유 / 통계량 범위'); v_proof/RESULTS.md lines 67-69; w6_ldirect/RESULTS.md line 123. A reader comparing the report with V-proof finds mismatched numbers for a quantity with the same name.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Normalized and raw margins were mixed.
*   ***Proposed Edit:*** All margins now raw: g ×2 −0.0079; frozen 0.0394 / 0.0039 / 0.0013 / 0.00021 / ×4 −0.00033 (§5.3); glossary states margins are raw.

### [Issue design-1-9] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 19, 207 (REPORT_M4_재설계.md, round-1 line numbers) (1 summary / 6.4 G row)
*   **Discrepancy Description:** The G headline '|ΔP_cert| ≤ 1e-4' is measured at campaign N, where P(cert) is about 1 in both simulators, so the comparison has little power to detect a difference. In the steep region (N = 2,048/3,072) the differences are 0.025 (paired) and 0.041 (direct tables), close to the 0.05 tolerance. G also checks only the simulator implementation, not the noise semantics, which all paths share.
*   **Rationale:** v_eval2/VERIFICATION.md section 8.2, lines 191-199 (sensitivity column; L08 0.790 vs 0.831), and section 10, line 218 ('G는 시뮬레이터 구현을 확인하고, 잡음 모형 자체를 확인하지는 않습니다').
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 and §6.4 G now give campaign-N (≤1e-4) and steep-region (≤0.041) values and the shared noise semantics.

### [Issue zoom_out-1-10] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 171-173 (REPORT_M4_재설계.md, round-1 line numbers) (§6.2 W6a 검정력 표)
*   **Discrepancy Description:** The H-direct N99 for K-good and K-slow is shown as '–' although the values exist (501 and 2,093). The K-mcm3/K-mcm5 row gives only N90, although N99 exists for both designs.
*   **Rationale:** W6a RESULTS §5.3 lines 151-154 (H-direct N99: K-good 501, K-slow 2,093, K-mcm3 1,760, K-mcm5 2,383). §5.1 lines 121-122 (L-direct N99: K-mcm3 5,793, K-mcm5 8,017).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** All N99 values filled, incl. K-mcm3/5 and ×1.5/×2 rows.

### [Issue zoom_out-1-11] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 209-218 (REPORT_M4_재설계.md, round-1 line numbers) (§6.5 오케스트레이터 재확인)
*   **Discrepancy Description:** Part of this section has no persisted evidence, and the section adds little independence. The null row (uniform / product 20,000 runs, 0/0) is not in orch_recheck.json, which holds only the N = 5,120/6,144 P(cert) rows; the nulls were printed to stdout only. The script writes its JSON to a session scratchpad path (orch_recheck.py line 46), not into the repository. It also re-uses W6a's rule_s.py and W6b's laws and takes the 'true key' as the argmax of the tested statistic's own margin (lines 10-16), so it is a seed-only replication, not an independent check.
*   **Rationale:** orch_recheck.json contains only keys '5120' and '6144'. orch_recheck.py lines 33-44 print null results without saving them, and line 46 writes to /private/tmp/.../scratchpad. Ground truth from margin argmax is circular, although it happens to match V-eval2's noiseless mapping (V-eval2 line 62). V-eval2 already supplies independent nulls of 0/200,000 each.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-11). Kept the section (short) as a same-code replication with persisted evidence.
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-1-12] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 19, 207 (REPORT_M4_재설계.md, round-1 line numbers) (§1 요약 / §6.4 G 행)
*   **Discrepancy Description:** The G agreement is quoted as |ΔP_cert| ≤ 1e-4. That figure is measured at N = 6,144/8,192, where P(cert) is saturated at 1.0, so the comparison is insensitive. In the informative steep region (N = 2,048/3,072) the differences reach 0.025 (paired) and 0.041 (direct tables), close to the 0.05 tolerance.
*   **Rationale:** V-eval2 VERIFICATION §8.2 line 191 (sensitivity columns 0.025 / 0.023) and line 199 (direct-table max 0.041 for L08 at N = 3,072, attributed to fluctuation with p = 0.045). The stronger evidence for G is the TVD test at 1e7 shots (W6b line 173).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-9).
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-1-13] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 49-69, 112-116 (REPORT_M4_재설계.md, round-1 line numbers) (§3.1-3.3 설계 트랙 / §5.1 규칙)
*   **Discrepancy Description:** The report drops into implementation detail that is irrelevant to the verdict: the Z₄-module proof, RCCX/RC3X CZ counts, NCT gate counts, and the full e-process formula. Three subsections describe designs that were not used (L-conj, L-merged, R-variant). Line 62's byproduct 'F₁₃⁻¹ 최소 CZ 비용이 정확히 31' comes from an unrelated R4 problem and was only partially verified.
*   **Rationale:** Zoom-Out Standard §3 (altitude control). V-synth VERIFICATION line 88 calls the F₁₃⁻¹ result 'partially confirmed; the ≤ 30 lower bound was not reproduced; unrelated to the milestone' ('부분 확인 ... 마일스톤과 무관한 부산물'). The details already live in W1a/W1b/W1c RESULTS and THEOREM.md.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid in part. §3 kept as a short 'options considered' summary because §4 and §6.1 refer to H-direct and L-merged; Z₄ proof detail and the F₁₃⁻¹ by-product removed; e-process formula kept in §5.1 because the re-implementation reviewer asked for more detail, not less.
*   ***Proposed Edit:*** §3 condensed; §5.1 retains a parameter table.

### [Issue zoom_out-1-6] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 133, 135, 236 (REPORT_M4_재설계.md, round-1 line numbers) (§5.3 / §7.2 한계 3)
*   **Discrepancy Description:** Normalised and raw class-(ii) margins are mixed without saying which is which. −0.0093 (line 133) and the '×3 최소 0.00012' in line 135 are normalised margins (margin divided by statistic range). '0.0394' in the same parenthesis of line 135, and 0.0039 / 0.0013 in line 236, are raw margins. The raw values would be −0.0079 for g at ×2 and +0.00021 at ×3.
*   **Rationale:** W6a RESULTS §5.2 table lines 133-139 (normalised: ×2 g −0.0093, ×3 frozen +0.00012) against §5.1 lines 117, 124-125 (raw: 0.0394, 0.0039, 0.0013). V-proof RESULTS lines 67 and 69 (raw ×2 g −0.0079, raw ×3 +0.00021). W6b line 123 (raw g ×2 −0.0079). Comparing 0.0394 with 0.00012 exaggerates how fast the margin decays.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-8).
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-1-7] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 124 (REPORT_M4_재설계.md, round-1 line numbers) (§5.2 보장 표)
*   **Discrepancy Description:** The '쓴 도구' column for the row '키당 (두 클래스의 합집합)' says '합집합 상한' (union bound). A law in the union of the two classes gets max(α2, 9α1), not a union bound. A union bound would give α2 + 9α1 = 1.0e-6.
*   **Rationale:** THEOREM.md §4 line 111: 'two classes 합집합 위에서 ... ≤ max(α2, 9α1) = 9.0e-7'. V-proof RESULTS line 26 says the same.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-1-8] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 22, 31 (REPORT_M4_재설계.md, round-1 line numbers) (§1 / §2 배경)
*   **Discrepancy Description:** The claim that a 2,412-CZ circuit 'cannot be certified with any shot count' ('어떤 샷 수로도 인증할 수 없다') is specific to rule R. Under rule R the G_MIN floor of 1e-3 nats/shot exceeds the margin of about 1e-5. Rule S has no such floor, so the honest claim is 'not within budget'. Also, η ≈ 0.002 comes from the padded H-direct proxy at k = 130, not from the actual package file (R1 measured η ≤ 0.0144). The cited source 'W4 F8' does not exist in W4 RESULTS.md. The 420-740 CZ break-even in line 22 was also computed with rule R.
*   **Rationale:** W4 RESULTS §6 line 220 ('규칙 R로는 어떤 샷 수로도 인증 불가'). SPEC line 11 ('cannot reach τ_cert within 8,192 shots/key (η ≤ 0.0144)'). Grep finds no 'F8' in w4_eval. W6b RESULTS line 127 notes rule S lacks the G_MIN floor.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-1-3).
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-1-9] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 82-87, 158 (REPORT_M4_재설계.md, round-1 line numbers) (§3.5 / §6.1 표)
*   **Discrepancy Description:** The H-direct η* entry '0.169 이상' is actually η(uniform) min. The W2-projection η* min for H-direct is 0.164 (key 10). The §3.5 column 'η 최소' is η(uniform), while §6.1 reports η*. Neither is defined.
*   **Rationale:** W4 RESULTS line 70 (η(균일, 최소) 0.169) against W4 per-key table line 161 (η* = 0.164 for d = 10). W6b line 108 distinguishes the two.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as codebase_details-1-3).
*   ***Proposed Edit:*** Same edit.

## Round 2

- Findings: 57 (Blocker 0, Major 15, Nit 42). Reviewers not run: none.
- Clean round: No (15 Major before fixes). All Majors resolved by PROPOSE FIX; one Nit declined (zoom_out-2-9).

### [Issue codebase_details-2-1] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 29, 160-165, 321-327, 347 (REPORT_M4_재설계.md, round-2 line numbers) (§0.2 / §4 / §7.1 / §7.3 — auto-approved interpretation decisions)
*   **Discrepancy Description:** The report contradicts itself about which criterion interpretations were made and which need user confirmation. §0.2 (line 29) and §7.3 step 1 (line 347) say there are exactly four auto-approved interpretation decisions, the ones in §4, and route only those four to the user. §7.1 (lines 323-327) then lists the departures from criterion wording and calls them all auto-approved decisions. Two of those four bullets are not among the §4 decisions: (a) the G baseline swap, where rule S applied to the W4/W6b law replaces 'W4 값'; (b) treating 'A–F' as a typo. Meanwhile §4 decision 2, the reinterpretation of criterion A, is missing from the §7.1 list. Decision 2 is also mislabelled 'Q 비교 없음을 엄격하게 읽는다'. MILESTONE A's method column says '…Q 비교가 쓰이지 않았음을 확인'. V-eval2 counted 120 curve–Q comparisons per compile (VERIFICATION.md §2 table, line 55). The adopted reading, 'no G–Q comparison', is narrower than the literal text, not stricter.
*   **Rationale:** If the user confirms 'the 4 decisions in §4', they never see the G-baseline substitution, and the G verdict depends on it. MILESTONE.md's '결정' section (lines 32-38) lists only design / A / F / E. The G baseline choice appears only in V-eval2's own handling and in this report, so it currently has no approval path. Calling the A reading 'strict' hides that the literal wording is not met (§6.1 line 231 admits it is '형식적인 준수').
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-2-1); 'strict' renamed 'narrowed'.
*   ***Proposed Edit:*** Same edit; decision 2 worded '좁혀 읽음'; MILESTONE note added.

### [Issue codebase_details-2-2] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 6, 232, 339, 348 (REPORT_M4_재설계.md, round-2 line numbers) (§7.2 item 9 — blind broken (inventory of leaks))
*   **Discrepancy Description:** Item 9 says the file-to-key mapping was written to three files outside the sealed directory: v_eval2/VERIFICATION.md, v_proof/RESULTS.md and orch_recheck/orch_recheck.json. A search of the evidence tree finds the mapping (L01→[생략] … LK2→[생략]) in at least 13 files under verification/. The extra files are v_eval2/results.json, v_eval2/out/e1_A.json, e2_B.json, e3_C.json, v_eval2/logs/e1_A.log, e2_B.log, e3_C.log, v_proof/results.json, v_proof/out/vp3_margins.json, v_proof/logs/vp3_margins.log, and orch_recheck/orch_recheck.py, which hard-codes VEVAL2_MAP at line 16. The item also omits a structural link that re-blinding with new IDs does not remove. The KAT files are op-identical to the targets with keys 2 and 3 (W6b RESULTS §2 line 57, 'KAT 파일은 같은 키의 표적 파일과 ops가 같습니다'). So anyone holding the circuit files can identify two targets' keys from the publicly known KAT keys.
*   **Rationale:** §7.2-9 and §7.3 step 2 are the instructions for restoring the blind. A reader who scrubs or withholds only the three listed files leaves the mapping in at least ten others. Line 6's blanket rule (do not give verification/ to the analyst) covers these files, but the inventory itself is stated as fact and is wrong by omission.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid; inventory was incomplete.
*   ***Proposed Edit:*** Item 9 now says the mapping is throughout verification/v_eval2, v_proof, orch_recheck (reports, results.json, out/, logs/, scripts) and in goldfish_review_report.md; arrow-form mappings in goldfish_review_report.md are redacted.

### [Issue codebase_details-2-3] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 43, 52-65 (REPORT_M4_재설계.md, round-2 line numbers) (§0.3 noise settings / QPU time model)
*   **Discrepancy Description:** The noise table gives e2, e1, e_ro, T1/T2 and measurement/feed-forward times. It leaves out several contracts that decide the results. (1) Gate durations t2q = 68 ns and t1q = 32 ns (SPEC §6 line 90); these set the 61–63 µs circuit length and the idle decay. (2) Channel definitions: an additive model; depolarizing with λ1 = 2·e1 and λ2 = (4/3)·e2, so e is average gate infidelity (V-eval VERIFICATION §3.2 line 61, V-eval2 §8.1 line 175); thermal relaxation during gates and idle periods. (3) Readout semantics: the recorded bit equals the true outcome XOR the flip, the post-measurement state equals the true outcome, and conditional resets and phase corrections act on the recorded bit (W6b §6.1 line 148, V-eval2 §8.1). (4) ASAP schedule rules: new-bit conditionals wait t_ff and old-bit conditionals wait 0 (V-eval §1 line 31; W4 §5). The report cites SPEC §6·§8 as the source, but SPEC §6 only says to use '../r1_qasm_audit/dmsim.py::Noise / BranchDM (ADDITIVE)'. The report never names that code path.
*   **Rationale:** Each omitted item changes the numbers. Turning idle relaxation off moves η from about 0.18 to 0.28 (W4 §9 line 282). The schedule variants change N90 by +18 % to +85 % (W4 §5). A wrong readout/reset semantic produced a TVD 0.205 error in Aer (W6b §6.1). A reader using only this report cannot reproduce the laws, η*, N90 or circuit lengths, which fails the zero-assumption rule.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §0.3 noise-semantics block (gate times, λ mapping, relaxation, readout semantics, schedule) with dmsim.py and vlib.py as normative code and sha256 in HASHES_2026-12-07.sha256.

### [Issue codebase_details-2-4] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 275 (REPORT_M4_재설계.md, round-2 line numbers) (§6.3 W7 campaign — N_T rule)
*   **Discrepancy Description:** The N_T rule is written as '격자 {4,096, 6,144, …, 65,536} 중 1.15 · 34.50 · (η̂ − 2 sd)^(−2.017) 이상인 가장 작은 값'. The ellipsis implies a uniform 2,048 step. The registered grid (campaign_v3.json lines 266-279) is irregular: {4,096, 6,144, 8,192, 10,240, 12,288, 16,384, 20,480, 24,576, 32,768, 40,960, 49,152, 65,536}. 'sd' is never defined. It is the standard deviation of η̂, linearly interpolated from 8 registered (η, sd) points (campaign_v3.json lines 286-306, sd_multiplier 2.0). η̂ is the W2 decode_batch profile η of the certified key with a product background (campaign_v3.json line 173); §6.3 does not say this. The case η̂ − 2sd ≤ 0 is not stated either.
*   **Rationale:** Filling in the ellipsis arithmetically gives values that do not exist in the registered grid (14,336, 18,432, …). Without the sd table, nobody can compute N_T from KAT data. The report presents this rule as pre-registered and fixed before target data, so an ambiguous statement of it undercuts the pre-registration claim.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.3 lists all 12 grid values, defines sd and η̂, gives the STOP condition η̂ < 0.0412.

### [Issue comprehension-2-1] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 12, 33-50, 43, 65, 78, 84, 93, 95, 109-150, 227-315, 337 (REPORT_M4_재설계.md, round-2 line numbers) (§0.3 용어 and throughout)
*   **Discrepancy Description:** The report never defines its project-specific identifiers. W1a, W1b, W1c, W2, W4, W6a, W6b and W7 (tracks), V-eval, V-eval2 and V-proof (verifiers), R1, R5, 'SPEC' and 'W2 투영' have no definition or location. The glossary's '정의 위치' column cites 'W4 §4', 'W4 §2', 'W2 §6' and 'W2' with no file path. Directories for W1a–W4 are never given; only w6_*, w7_campaign and verification/ paths appear, in §6 headings. R1 has two meanings: the simulator label (line 43, 'dmsim | ... 시뮬레이터(R1)') and an actor that measured η (lines 84, 93, 'R1이 잰 η'). R5 is the origin of the QPU time model (line 65) and of the unsourced 1.03–1.28 ms/shot figure (lines 78, 337), but it is never introduced.
*   **Rationale:** A fresh reader cannot follow the evidence chain the report relies on. The glossary's own location mechanism points to documents the reader cannot resolve. The real sources are w4_eval/RESULTS.md, w2_decoder/RESULTS.md and API.md, w1a_direct/, w1b_conj/ and w1c_reachable/RESULTS.md. SPEC.md line 7 names the R1–R5 tracks (../r1_qasm_audit/), and line 86 names ../r5_context/RESULTS.md as the source of the noise and time model. 'W2 투영' is W2's `projection` function, i.e. η* computed from an exact law (w6_ldirect/RESULTS.md §5.1, w4_eval/RESULTS.md §4).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §0.4 track/document table; glossary locations now use file paths; R1 role clarified; W2 projection defined.

### [Issue comprehension-2-2] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 29, 160-165, 323-327, 347 (REPORT_M4_재설계.md, round-2 line numbers) (§0.2 자동승인 / §4 결정 / §7.1 판정 / §7.3 후속 작업)
*   **Discrepancy Description:** The report gives two different lists of auto-approved decisions.
- §0.2 says the auto-approved decisions are 'the 4 decisions of §4'.
- §4 lists: (1) judged design → L-direct, (2) strict reading of A, (3) rule S for D and F, (4) calibration shots inside E.
- §7.1 lists four deviations and says '모두 자동승인 결정이고(§0.2)': design change, rule S instead of the W2 decoder, G baseline replaced by rule S applied to the W6b/W4 laws, and the MILESTONE header 'A–F' read as a typo.

The G-baseline substitution and the 'A–F' reading are not among §4's decisions. Yet §7.3 step 1 asks the user to confirm only '자동승인 결정 4개(§4)'.
*   **Rationale:** The user's after-the-fact confirmation is a prerequisite before hardware (§7.3, '하드웨어 실행 전 필수: 예'), and it would skip two interpretations the verdict depends on. MILESTONE.md G requires agreement with 'W4 값', but W4 has only rule R P(cert) values. MILESTONE.md's '결정 (자동승인)' section (lines 32-38) also lists only the §4 items. The G-baseline substitution is recorded nowhere as a decision, and the 'A–F' reading appears only inside the 2차 판정 record (line 52).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-2-1).
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-2-3] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 10-19 (REPORT_M4_재설계.md, round-2 line numbers) (§0.1 무엇을 하려고 했는가 (Heilmeier: Objectives))
*   **Discrepancy Description:** The objective is stated only in jargon. Line 19 depends on 'IBM Heron r2급 장치(ibm_kingston 근사)', '블라인드', '거짓 인증 확률에 증명된 상한' and 'IBM Open Plan 예산'. Lines 13-17 add '반고전 위상 추정', '피드포워드', '동적 회로' and '타원곡선 이산로그'. There is no plain-language sentence saying what was attempted.
*   **Rationale:** heilmeier-standard.md line 18-19 says the Objectives answer must be written with absolutely no jargon. A competent engineer from outside the field cannot tell from §0.1 what success means.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §0.1 opens with a plain-language paragraph.

### [Issue design-2-1] [`design`] - Severity: Major
*   **Affected Scope:** Lines 29, 160-165, 323-327, 347 (REPORT_M4_재설계.md, round-2 line numbers) (§0.2 / §4 / §7.1 / §7.3 #1 (auto-approved decisions))
*   **Discrepancy Description:** The report says the verdict rests on "판정 해석 결정 4개(§4)" (line 29), and §7.3 #1 asks the user to confirm only "자동승인 결정 4개(§4)". But §7.1 (lines 323-327) labels four bullets "모두 자동승인 결정", and two of them are not among §4's four decisions. (a) Criterion G's reference "W4 값" was re-based from W4's rule-R P(cert) to rule S applied to the W4 laws (line 326). (b) MILESTONE's "A–F" is treated as a typo (line 327). In the other direction, §4's decisions 2 (strict-A operationalization) and 4 (calibration shots in E) are missing from §7.1. That makes at least six interpretive choices, the stated count is inconsistent, and the G re-basing appears neither in §4 nor in the user's confirmation queue.
*   **Rationale:** MILESTONE.md's decision block (lines 32-38) has no G item. Its 2차 판정 record (lines 40-55) notes the D-method and A–F deviations but says nothing about the G baseline. V-eval2 set the baseline itself (§8.2 "기준값 = W6b dmsim 법칙"). This choice matters: under the literal G reading (W4 rule-R values), the now-judged L-direct design had a round-1 Aer exceedance (V-eval VERIFICATION §3.2 line 77: −0.109 at N=4,096; the rerun was within tolerance). Line 4 makes the status depend on the user's after-the-fact confirmation, so an incomplete confirmation list understates how much interpretation the verdict involves.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Decision lists in §0.2, §4, §7.1, §7.3 disagreed; G baseline and A–F reading were missing from the confirmation list.
*   ***Proposed Edit:*** §4 now holds one table of 6 decisions (who decided, effect under literal reading); §0.2, §1, §7.1, §7.3 step 1 refer to it; MILESTONE.md '결정 보완' records the same table incl. G.

### [Issue design-2-2] [`design`] - Severity: Major
*   **Affected Scope:** Lines 276, 337, 351 (REPORT_M4_재설계.md, round-2 line numbers) (§6.3 budget guard / §7.2 #7 / §7.3 #5)
*   **Discrepancy Description:** §7.3 #5 says "예산 가드와 STOP 규칙이 한도를 지킨다", but the guard is a forecast. The only hard spending control in the registered campaign is the per-job max_execution_time, which the report never mentions. For the high-N_T paths its registered values exceed the 480 s target: campaign_v3.json lines 1022-1033 set Job B to 465 s at N_T=32,768 and 554 s at N_T=40,960 (1.5x the pessimistic per-PUB cost; W7 RESULTS §5 line 100). Before Job B, the A' path has already spent 32.3 s (base) to 103.7 s (pessimistic per-PUB) (W7 §5 table, "A' 뒤 STOP"). If the forecast underestimates cost, Job B can legally run until it is cancelled, for a total of roughly 497-658 s: over 480 s and possibly over the 600 s Open Plan allotment. W7 checklist #18 notes that a job cancelled at the limit is billed up to the limit.
*   **Rationale:** The guard extrapolates from small probe jobs (P1-P3, 8,692 shots) to a Job B of up to about 500k shots. Line 337 says the guard's real behaviour was not verified. R5 itself recorded 1.03-1.28 ms/shot, 25-55 % above the 0.821 ms threshold at which the worst path breaks 480 s. A forecast without a hard backstop tied to the remaining budget leaves the main cost risk open.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. The registered max_execution_time for Job B (465 s / 554 s at N_T 32,768 / 40,960) can exceed 480 s; the guard is only a forecast.
*   ***Proposed Edit:*** §1 budget row, §6.3 lists registered max_execution_time, §7.2 item 7 explains the exposure (≈500–660 s), §7.3 step 3(c) requires max_execution_time = min(1.5×forecast, 480 − spent − reserve) recomputed per job in campaign v4. campaign_v3.json itself is frozen and is replaced by v4.

### [Issue design-2-3] [`design`] - Severity: Major
*   **Affected Scope:** Lines 6, 232, 339, 348 (REPORT_M4_재설계.md, round-2 line numbers) (Header scope note / §6.1 / §7.2 #9 / §7.3 #2 (re-blinding))
*   **Discrepancy Description:** The required pre-hardware re-blinding step (§7.3 #2) is: new random file IDs, a new sealed map, updated campaign_v3.json hashes and PUB order, and keeping verification/ away from the analyst. Renaming files does not change their content. Old ID↔sha256 tables sit outside verification/: w6_ldirect/qasm/manifest.json, campaign_v3.json lines 27-98, and w7_campaign/out/s0_inputs.json. Old ID↔key mappings sit in verification/ files, including orch_recheck.py line 16 (hard-coded VEVAL2_MAP), which §7.2 #9 omits. More fundamentally, W6b RESULTS §2 (line 58) states that anyone holding the circuits, ops or laws can recover each key by enumeration or noiseless simulation, and per-file CZ counts already split the keys into pairs. Blindness therefore depends entirely on role separation (the analyst gets only analyst_view.json and shot files, with no repository access; W7 checklist #12). The report never states this. If the user is both operator and analyst, the campaign is not blind however the files are named.
*   **Rationale:** The objective (line 19) promises blind recovery, and §7.3 marks re-blinding as required. As written, the step does not achieve blindness against anyone with repository or circuit access. Because rule S is mechanical and pre-registered, analyst knowledge does limited damage, so blinding is a secondary procedural safeguard. The report should say that rather than imply that renaming fixes it.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Renaming does not restore blindness; it needs role separation.
*   ***Proposed Edit:*** §7.2 item 9 rewritten (all current IDs exposed; circuits/ops/laws reveal keys; KAT op-identical; whitelist rule; operator = analyst → 'pre-registered, unblinded'); header access rule changed to the W7 whitelist.

### [Issue design-2-4] [`design`] - Severity: Major
*   **Affected Scope:** Lines 343-355 (REPORT_M4_재설계.md, round-2 line numbers) (§7.3 follow-up (Heilmeier: Timeline) and §7.2 risks)
*   **Discrepancy Description:** The Heilmeier Timeline question is not answered for the remaining work. §7.3 gives minutes or hours of local compute for Claude's tasks and QPU seconds for the hardware run. It gives no wall-clock or calendar estimate for the campaign, which is a chain of at least five sequential jobs (P1, P2, P3, A, [A'], B), each followed by analyst and referee steps and each subject to Open Plan queueing. Because of this, a related risk is never discussed: N_T is fixed from Job A's KAT eta-hat (line 275), but Job B may run hours or days later on a different calibration or on degraded layout qubits. A drop in eta lowers power. In Job B, a replica KAT that is NOT_CERTIFIED only triggers a warning (W7 §2 line 56), so a drifted Job B would spend budget and could fail D with no registered response.
*   **Rationale:** The eta-hat→N_T table has built-in slack: W6a §7 picks 8,192 for K-median against an actual N99 of 4,467, and 32,768 for K-layered against 13,936. So a moderate eta drop is absorbed (N scales roughly as eta^-2), but the report neither states this headroom nor bounds the A→B gap. Validity is unaffected, because THEOREM §2 allows non-identical shots. The exposure is power and cost.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.3 has a duration column (queue time stated as an assumption); §7.3 step 3(d) max A→B gap; §7.2 item 10 drift headroom (~26 % η drop at K-median, estimate).

### [Issue design-2-5] [`design`] - Severity: Major
*   **Affected Scope:** Lines 286, 334, 351-353 (REPORT_M4_재설계.md, round-2 line numbers) (§6.3 operating characteristics / §7.2 #4 / §7.3 (Heilmeier: Risks and payoffs))
*   **Discrepancy Description:** The report's own numbers make STOP a likely hardware outcome: x1.5 noise always STOPs, K-layered at about 1.1 ms/shot mostly STOPs, and line 332 says a real device is likely worse than the model. Yet there is no plan for what happens after a STOP. §7.2 #4 also presents the x1.5 STOP as a noise-headroom fact, but W7 §6 (line 119) shows it comes mostly from the registered gate and table. At x1.5, a fixed N=40,960 gives P(all 10)=0.990, and the A→A'→B(40,960) path costs 188.6 s, well within budget. The protocol STOPs anyway because the A' escalation (16,384 shots) fails KAT certification in 79.7 % of runs and the N_T table STOPs in 19.4 %. The H-direct fallback (§7.3 #6, N90 about one third) has no eta-hat→N_T table (W7 §11 #10) and needs B to be reinterpreted. A second attempt needs a new registration with an alpha split (W7 checklist #17). None of this is sequenced or costed.
*   **Rationale:** The risk that matters most is named but not mitigated. After a 32 s STOP, about 568 s of the 28-day allotment would remain. That is enough for a second, pre-registered attempt only if it is prepared before any target data exist.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Applied as a required v4 item; the post-STOP branch itself must be registered with the chosen design (step 2), so it is not registered in this round.
*   ***Proposed Edit:*** §7.2 item 4 separates model headroom from protocol conservatism; §7.3 step 3(e) post-STOP branch with α split within the remaining ≈448 s.

### [Issue zoom_out-2-1] [`zoom_out`] - Severity: Major
*   **Affected Scope:** Lines 29, 160-165, 323-327, 347 (REPORT_M4_재설계.md, round-2 line numbers) (§0.2 자동승인 / §4 결정 / §7.1 판정 / §7.3 항목 1)
*   **Discrepancy Description:** Three places in the report give different sets of interpretive decisions. §0.2 (line 29) and §7.3 item 1 (line 347) ask the user to confirm 'the 4 auto-approved decisions in §4': judged design to L-direct, strict reading of A, Rule S for D/F, and calibration shots in E. §7.1 (lines 323-327) instead lists the criteria departures as: design switch, D/F method column ('W2 디코더' replaced by Rule S), redefining G's baseline from 'W4 값' to Rule S applied to the W4 laws, and reading MILESTONE's 'A–F' as a typo. It then says '모두 자동승인 결정이고'. The G-baseline redefinition and the A–F typo reading are not among the four §4 decisions the user is asked to confirm. The strict-A reading and the calibration-shot decision are missing from the §7.1 list.
*   **Rationale:** MILESTONE.md '결정 (자동승인)' (lines 32-38) records only design, A strict, F/D by Rule S, and E calibration. The G re-baselining is not recorded there at all; it first appears in this report and in V-eval2's G method (VERIFICATION.md §8.2, baseline 'W6b dmsim 법칙'). Criterion G literally says 'W4 값과 … 일치', and W4's P(cert) values are Rule R values (W4 RESULTS §4). So the user's sign-off, which is the report's stated precondition for hardware (§7.3 item 1, '하드웨어 실행 전 필수: 예'), would not cover every departure the verdict relies on.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-2-1).
*   ***Proposed Edit:*** Same edit, incl. 'effect under literal reading' column.

### [Issue zoom_out-2-2] [`zoom_out`] - Severity: Major
*   **Affected Scope:** Lines 23, 332-334, 351-352 (REPORT_M4_재설계.md, round-2 line numbers) (§0.2 / §7.2 항목 4 / §7.3 항목 5-6)
*   **Discrepancy Description:** The report never states which design it recommends for hardware, and it understates what switching designs would cost. The 12 L-direct circuits are presented as what the user gets to run (line 23), and follow-up 5 runs them on hardware. But the report's own evidence shows L-direct has the thinnest noise margin of the candidates: the protocol STOPs every time at K-median x1.5 (line 334), and K-layered needs N_T=32,768 in 67% of runs. Line 332 itself says real hardware will probably be worse than the model. H-direct needs about one third the shots and was dropped only on the wording of criteria A/B. Follow-up 6 lists the cost of choosing H-direct as '결정만' (decision only).
*   **Rationale:** W7 RESULTS §12: with H-direct at fixed N, P(all 10) is 1.000 at K-median N=2,048 and 1.000 at x1.5 with N=8,192. For L-direct, x1.5 always ends in STOP (§6, 32.3 s), and only fixed N=40,960 reaches 0.990. W6a RESULTS §5.3: H-direct margins are larger at every setting (K-median 0.103 vs 0.0394). W7 RESULTS §11 item 10: 'H-direct 대안은 고정 N만 평가했다(η̂ 표 없음)'. So switching would need a new η̂→N_T table, a new campaign JSON and registration, B re-verified under widened wording, and a new blind delivery. It is not 'decision only'. The root goal in SPEC (preamble) is plausible blind certified recovery on hardware; passing the simulation milestone is a proxy for that.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. The milestone design and the hardware-robust design differ.
*   ***Proposed Edit:*** §1 '하드웨어 설계 권고' (H-direct recommended, trade-off numbers, R-variant leakage caveat); §7.3 step 2 with the real switching cost.

### [Issue zoom_out-2-3] [`zoom_out`] - Severity: Major
*   **Affected Scope:** Lines 6, 232, 339, 348 (REPORT_M4_재설계.md, round-2 line numbers) (헤더 열람 범위 / §6.1 / §7.2 항목 9 / §7.3 항목 2)
*   **Discrepancy Description:** The report says the file-to-key mapping leaked into three files, all under verification/. Its access rule (line 6, and the re-blind procedure in item 2) is to withhold verification/ from the analyst. A code search shows the mapping in many more files, at least one of them outside verification/.
*   **Rationale:** Grep for the mapping (e.g. 'L01→[생략]', "'L01': [생략]", 'L08, 4') matched:
- verification/orch_recheck/orch_recheck.py line 16 (VEVAL2_MAP hard-coded);
- verification/v_eval2/results.json, out/e1_A.json, out/e2_B.json, out/e3_C.json, logs/e1_A.log, logs/e2_B.log, logs/e3_C.log;
- verification/v_proof/results.json, out/vp3_margins.json, logs/vp3_margins.log;
- /Users/topamini/code/양자연구/research/r6_m4_redesign/goldfish_review_report.md (2 occurrences), which sits at the track root, outside verification/.
The W7 user checklist (W7 RESULTS §9 item 12) and W6b §2 already define a whitelist: the analyst gets only analyst_view.json and the shot files. That rule is stronger than the report's blacklist and would not have this gap.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-2-3).
*   ***Proposed Edit:*** Same edit; whitelist rule adopted.

### [Issue codebase_details-2-10] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 25 (REPORT_M4_재설계.md, round-2 line numbers) (§0.2 prior work)
*   **Discrepancy Description:** The report says 'DOI 52개를 Crossref로 확인'. LITERATURE.md line 14 says 52 is the number of papers (36 core plus 16 supplementary; refs.json holds 53). Line 9 says journal DOIs were checked with Crossref, and arXiv-only items with DataCite and the arXiv API. Some entries were checked for metadata only.
*   **Rationale:** The provenance claim does not match the cited source.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §0.2 literature provenance corrected (52 papers; Crossref / DataCite·arXiv API).

### [Issue codebase_details-2-11] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 175-189 (REPORT_M4_재설계.md, round-2 line numbers) (§5.1 rule S summary)
*   **Discrepancy Description:** Some re-implementation details are missing even though the summary is labelled non-normative. (a) The D0 product background is smoothed with 16 pseudo-counts toward the ideal marginals (THEOREM §0.0 line 31; rule_s.py lines 293-301), not toward uniform; the report does not name the reference. (b) The shot index t is 0-based (campaign_v3.json line 165). (c) The thresholds are inclusive, log E ≥ log(1/α) (rule_s.py lines 387, 390), while the report says '넘고'. (d) η̂ is a continuous profile ML on [0,1], not a grid fit.
*   **Rationale:** Each item changes log E_I or the D0/D1 split. The normative files are cited with sha256, so the impact is limited, but the table looks like a complete parameter list.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §5.1 adds smoothing reference, 0-based index, ≥ semantics, continuous η̂; table labelled incomplete.

### [Issue codebase_details-2-12] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 229-231, 271, 276-279 (REPORT_M4_재설계.md, round-2 line numbers) (§6.1 compiler / §6.3 campaign summary)
*   **Discrepancy Description:** Omitted contracts: (1) Job C is allowed only if N_T ≤ 8,192 and job_C_allowed() returns true, and it uses 12·N_T + 4,096 shots (campaign_v3.json line 256; W7 §2). The table shows '—'. (2) The order guard is evaluated separately for x, u and v, with E = Σ c(c−1)/N (campaign_v3.json line 170). (3) A budget-guard cap of 0 means STOP before Job A. (4) A replica KAT that is NOT_CERTIFIED gives a warning only. (5) The canary bit order is (ca[0..3], cb[0..3]), with modal cells 43 and 212. (6) The compiler picks the register placement minimising (total CZ, total CZ depth), with ties broken by placement-tuple order (W6b §1 step 5).
*   **Rationale:** These rules determine protocol and compile behaviour. A reader working only from the report would have to guess them.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.3 adds Job C condition and shots, order guard per x/u/v with μ formula, guard cap 0 → STOP, replica NOT_CERTIFIED → warning, canary bit order and cells 43/212; §6.1 placement rule.

### [Issue codebase_details-2-13] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 263 (REPORT_M4_재설계.md, round-2 line numbers) (§6.3 normative references)
*   **Discrepancy Description:** The w7lib.py hash '932937e5…d1f7' does not appear in any evidence file; a search finds it only in this report. The campaign_v3.json hash 61bf6b72…2c49 does match w7_campaign/results.json line 7.
*   **Rationale:** A hash given as a normative anchor should be traceable to a recorded artifact; otherwise the user's checklist cannot confirm it.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit; report says where the hash was recorded.

### [Issue codebase_details-2-14] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 351, 337 (REPORT_M4_재설계.md, round-2 line numbers) (§7.3 step 5 vs §7.2 item 7)
*   **Discrepancy Description:** Step 5 says '예산 가드와 STOP 규칙이 한도를 지킨다'. §7.2 item 7 (line 337) and V-eval2 §6 (line 143) say the guard's actual behaviour was not checked, because there are no billing data.
*   **Rationale:** An unverified safeguard is stated as a guarantee in the action table.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Step 5 no longer claims the guard keeps the limit; §7.2 item 7.

### [Issue codebase_details-2-15] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 212 (REPORT_M4_재설계.md, round-2 line numbers) (§5.3 margins under degradation)
*   **Discrepancy Description:** The unnormalised margins for ×3 (0.00021) and ×4 (−0.00033, 5 keys) come from V-proof §4 (vp3_margins). W6a, the track the section summarises, reports normalised values (+0.00012 and −0.00019) in RESULTS §5.2. The bullet gives no source.
*   **Rationale:** A reader checking W6a finds different numbers. Line 48's 'all margins unnormalised' explains the gap only if the source is named.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §5.3 cites V-proof §4 for raw ×3/×4 margins.

### [Issue codebase_details-2-5] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 314 (REPORT_M4_재설계.md, round-2 line numbers) (§6.5 orchestrator re-check table)
*   **Discrepancy Description:** The row labelled 'N = 8,192 균일 귀무 / 곱 귀무' gives the V-eval2 value as '0 / 0 (각 200,000회)'. V-eval2 ran 100,000 trials at N = 8,192 and 100,000 at N = 40,960 for each of the uniform and product nulls (VERIFICATION.md §7.2 lines 160-162). 200,000 is the total over both N values, not the count at N = 8,192.
*   **Rationale:** This is a misquoted evidence number in a side-by-side comparison. It has low impact but the report should match the evidence files.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-2-6] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 205 (REPORT_M4_재설계.md, round-2 line numbers) (§5.2 guarantees)
*   **Discrepancy Description:** Line 205 says laws outside both classes '어떤 통계 규칙으로도 막을 수 없다'. THEOREM.md §7 item 1 is qualified: '정확한 모형 없이 이 경우를 막는 통계 규칙은 없다'. V-proof (§1, Theorem 6 row) shows a model-aware test can tell the swapped law from the honest d⁻¹ law (TVD 0.059–0.118). The parenthetical also defines 'outside both classes' only as 'another key is the f-maximiser'. It leaves out non-i.i.d. product laws (drift), which THEOREM §3 and V-proof D1 show are also uncovered.
*   **Rationale:** The report itself corrects the same kind of overstatement in W6a at line 222, so the two statements are inconsistent.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-2-7] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 221 (REPORT_M4_재설계.md, round-2 line numbers) (§5.4 V-proof findings, item 1)
*   **Discrepancy Description:** Item 1 calls (×2.5 law, N = 256 and 6,144) '운용 N'. N = 256 is far below any campaign N_T, whose minimum grid value is 4,096. Also, the 0.015-nat difference comes from V-eval2's own tie tolerance (keys whose D0 log-likelihoods agree to relative 1e-9 count as tied, and the smaller key wins). On those two tables W6a and V-proof agree with each other (VERIFICATION.md §1 line 41).
*   **Rationale:** The wording suggests the unspecified tie rule shows up at operating sample sizes in the frozen code. The evidence shows a difference between a third implementation's choice and the frozen code, including at a non-operational N.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-2-8] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 325 (REPORT_M4_재설계.md, round-2 line numbers) (§7.1 deviations from criterion wording)
*   **Discrepancy Description:** Line 325 says the method columns of both D and F read 'W2 디코더'. Only D does (MILESTONE.md line 14). F reads '디코더 몬테카를로를 검증자가 다시 실행한다' (MILESTONE.md line 16).
*   **Rationale:** This misquotes the criterion text being interpreted.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.1 quotes D ('W2 디코더') and F ('디코더 몬테카를로') separately.

### [Issue codebase_details-2-9] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 87 (REPORT_M4_재설계.md, round-2 line numbers) (§1 new findings)
*   **Discrepancy Description:** Line 87 says the reversed-8-bit-read error 'KAT 2개로 잡히지 않는다'. W7 RESULTS §7 (E4 row) shows that with KAT only, this error leads to NOT_CERTIFIED and then STOP in K-median and K-layered (2,000/2,000 runs stopped). The KAT-only gate missed it only in K-good, 54 of 2,000 runs, because both KAT keys are fixed points of the error. Line 279 states this correctly.
*   **Rationale:** As written, the sentence overstates the weakness and disagrees with line 279.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-2-10] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 275, 278 (REPORT_M4_재설계.md, round-2 line numbers) (§6.3 N_T 규칙, 순서 가드)
*   **Discrepancy Description:** Two formulas use symbols the report does not define.
- 'sd' in (η̂ − 2 sd)^(−2.017) is never defined. It is the standard deviation of the KAT η̂, interpolated from W6a's scenario rows (campaign_v3.json rule_NT.sd_interpolation).
- The order-guard inequality uses A and E. These are the count of adjacent equal rows and its expected value Σc(c−1)/N, but the names collide with Job A and criterion E.
*   **Rationale:** A reader cannot reproduce the N_T rule from the report, and 'A > E + …' is easy to misread in a section that also discusses Job A and budget criterion E.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.3 defines sd; order-guard symbols renamed n_adj, μ.

### [Issue comprehension-2-11] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 35, 65, 78, 129, 162-163, 302 (REPORT_M4_재설계.md, round-2 line numbers) (§0.3 용어 and §3.3, §6.4)
*   **Discrepancy Description:** Several structural terms are used but not in the glossary:
- '사전식 라벨' (lexicographic labels: points sorted by (x,y) → 1..10).
- '배치' / 'T5 배치 24개' / '[0,2,3,4]' (the register-qubit placement; 24 = 4! orderings).
- 'PUB' and 'sub-job'. Criterion E's two variants depend on these.
*   **Rationale:** SPEC.md line 13 defines the labels and SPEC §3 defines register_qubits; the report defines neither. Without 'PUB' and 'sub-job', the difference between the 188.6 s and 228.6 s budget figures is opaque.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Glossary rows for 사전식 라벨, 배치, PUB, sub-job.

### [Issue comprehension-2-12] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 74, 117, 312 (REPORT_M4_재설계.md, round-2 line numbers) (§1, §3.1, §6.5)
*   **Discrepancy Description:** Specific constants appear without context:
- '같은 키 7 회로' (lines 74, 117) assumes the reader knows the original package circuit was for d* = 7.
- 'N = 5,120' in the §6.5 table is never explained; it is W6a's fixed-N recommendation N_S.
*   **Rationale:** SPEC.md line 9: 'The package key is d* = 7'. w6_rigorous/RESULTS.md §7: N_S = 5,120. The report states neither.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** d* = 7 stated (§0.1, §1, §3.1); N_S defined in glossary.

### [Issue comprehension-2-13] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 351 (REPORT_M4_재설계.md, round-2 line numbers) (§7.3 후속 작업, 순서 5)
*   **Discrepancy Description:** 'QPU K-median 평균 53.4 s' is W7's value. V-eval2, the verdict the report cites elsewhere, gives 53.3 s.
*   **Rationale:** w7_campaign/RESULTS.md §6 table gives 53.4; verification/v_eval2/VERIFICATION.md §5 line 125 gives 53.3. The difference is trivial, but the source switches silently.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.3 gives 53.3–53.4 s.

### [Issue comprehension-2-14] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 23 (REPORT_M4_재설계.md, round-2 line numbers) (§0.2 왜 중요한가 (Heilmeier: Impact))
*   **Discrepancy Description:** The impact sentence says the user gets '직접 돌려 볼 수 있는 회로 12개' with no caveat. Under the report's own terms, the circuits cannot be used as a blind campaign until they are re-blinded.
*   **Rationale:** §7.2 item 9 and §7.3 step 2 mark re-blinding as mandatory before hardware. A reader of §0.2 alone would think the deliverable is ready to run.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §0.2 impact sentence qualified.

### [Issue comprehension-2-15] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 345-355 (REPORT_M4_재설계.md, round-2 line numbers) (§7.3 (Heilmeier: Timeline, Cost))
*   **Discrepancy Description:** The follow-up table gives order, owner and compute cost, but no durations or calendar for the user's steps. That covers reviewing the four decisions and running the hardware campaign within the 28-day rolling Open Plan window. The user's own time is not estimated either.
*   **Rationale:** heilmeier-standard.md requires an answer to 'How long will it take?'. Only the past 3.8 h of simulation and rough local-compute times for Claude's steps are given.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-2-16] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 48, 95 (REPORT_M4_재설계.md, round-2 line numbers) (§0.3 여유 / §2)
*   **Discrepancy Description:** The glossary defines 여유 as rule S's min E_Q[f_d − f_j] and says all 여유 values in the report are unnormalized, implying a single meaning. Line 95's '샷당 여유(약 1e-5)', compared against G_MIN, is a different quantity: W2 rule R's per-shot KL margin.
*   **Rationale:** w4_eval/RESULTS.md §6 line 220 and w2_decoder/API.md lines 74-79 (margin_per_shot vs G_MIN). A reader applying the glossary definition would compare unrelated quantities.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §2 renamed '규칙 R의 샷당 여유(W2 margin_per_shot)'; glossary notes the second meaning.

### [Issue comprehension-2-4] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 87 (REPORT_M4_재설계.md, round-2 line numbers) (§1 이번 재설계에서 새로 알게 된 것)
*   **Discrepancy Description:** Line 87 says the 8-bit record-reversal error '이번 KAT 2개로 잡히지 않는다'. That is stronger than the evidence, and stronger than the report's own line 279.
*   **Rationale:** w7_campaign/RESULTS.md §7 table, row E4: under K-median and K-layered, KAT-only stops the campaign on all 2,000 trials ('미인증 STOP'). Only under K-good did KAT-only miss, 54 of 2,000. The reason is that keys 2 and 3 are fixed points of the error, so the KATs can still PASS.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-2-5] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 156 (REPORT_M4_재설계.md, round-2 line numbers) (§4 1차 판정과 결정)
*   **Discrepancy Description:** '0.046은 N = 1,024–4,096 구간의 값이고, N ≥ 2,048에서는 0.0002였다' gives two overlapping N ranges. The reader cannot tell at which N the 0.046 occurred.
*   **Rationale:** verification/v_eval/VERIFICATION.md §3.2 line 80: the 0.046 maximum was T09 at N = 1,024; 1,024–4,096 was just the range examined.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §4: 0.046 occurred at N = 1,024 (range examined 1,024–4,096).

### [Issue comprehension-2-6] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 221 (REPORT_M4_재설계.md, round-2 line numbers) (§5.4 검증, 항목 1)
*   **Discrepancy Description:** The sentence calls '×2.5 법칙, N = 256과 6,144' the 운용 N, and it implies that rule_s.py's tie behaviour causes the 0.015 nats difference.
*   **Rationale:** N = 256 is not on the N_T grid {4,096 … 65,536} (line 275), and under ×2.5 noise the protocol always stops (line 286). verification/v_eval2/VERIFICATION.md §1 line 41 says W6a and V-proof agree with each other on those two tables. The 0.015 nats comes only from V-eval2's own tie convention: keys within 1e-9 relative are treated as tied and the smaller key is picked.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-2-7] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 334 (REPORT_M4_재설계.md, round-2 line numbers) (§7.2 한계, 항목 4)
*   **Discrepancy Description:** '×4 이상에서는 키 5개의 여유가 음수라 상한이 성립하지 않는다' stretches the ×4 result to every higher multiple. It also says the bound fails, when the evidence only shows that the proof stops applying.
*   **Rationale:** The count of 5 negative keys is reported only at ×4 (verification/v_proof/RESULTS.md §4 table; w6_rigorous/RESULTS.md §5.2). THEOREM.md §2.1 says this region is '증명으로 덮이지 않는다', i.e. not covered by the proof, not that the bound is violated.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.2 item 4: 'at ×4 the proof does not apply' instead of 'the bound fails'.

### [Issue comprehension-2-8] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 339 (REPORT_M4_재설계.md, round-2 line numbers) (§7.2 한계, 항목 9)
*   **Discrepancy Description:** The list of non-sealed files that contain the file-to-key mapping is incomplete. verification/orch_recheck/orch_recheck.py hard-codes the full mapping at line 16 (VEVAL2_MAP).
*   **Rationale:** Line 6 and §7.3 step 2 withhold all of verification/ from the analyst, so the practical risk is low. But item 9 reads as an exhaustive list, and verification/v_eval2/VERIFICATION.md line 81 also gives per-file CZ counts, which narrow each key to a pair.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-2-9] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 263 (REPORT_M4_재설계.md, round-2 line numbers) (§6.3 W7 — 캠페인 v3)
*   **Discrepancy Description:** w7lib.py is declared normative with sha256 932937e5…d1f7, but no evidence file records that hash.
*   **Rationale:** campaign_v3.json pins hashes for the QASM files, CALA and CALB, prereg, rule_s.py and the decoder (lines 32-143), but not for w7lib.py. The w7_campaign/RESULTS.md §9 checklist asks the user to record only campaign_v3.json's hash. The campaign_v3 hash 61bf6b72…2c49 does match w7_campaign/results.json line 7; the w7lib hash has no such anchor.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue design-2-10] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 85, 258 (REPORT_M4_재설계.md, round-2 line numbers) (§1 new findings / §6.2)
*   **Discrepancy Description:** The claim "규칙 S는 … 샷도 더 적게 든다 (K-median N90 4,013 → 3,370)" compares rule S, tuned on the very laws it is scored on, against rule R, which was not tuned. Rule S's visibilities were fit to the K-median laws and its form was chosen from 1,400 candidates by an objective built from N90 on the same laws (W6a §3). The two N90 searches also used different bisection tolerances: 4 % in W4 and 3 % in W6a.
*   **Rationale:** §5.3 (line 214) does say the power figures are in-sample, but the headline claims at lines 85 and 258 omit that, so the advantage may not carry over to hardware.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 and §6.2 mark the rule S vs rule R comparison as in-sample, with different bisection tolerances.

### [Issue design-2-11] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 79, 156, 304 (REPORT_M4_재설계.md, round-2 line numbers) (§4 first verdict / G results)
*   **Discrepancy Description:** §4 summarizes round-1 G only for H-direct. It omits that V-eval round 1 saw an Aer exceedance on the now-judged L-direct design: key 4 had |dP| 0.109 at N=4,096 with eta 3.4 sigma low, and a rerun came back within tolerance (V-eval §3.2 lines 77-82). In round 2, the largest direct-table deviation (0.041 against the 0.05 tolerance) is again key 4 (L08; V-eval2 line 199). W6b's 1e7-shot Aer run (key 4 eta-hat 0.0892 vs eta* 0.0893) argues against a systematic bias.
*   **Rationale:** G's margin to tolerance is thin in the steep region, and a reader judging G for L-direct should see the full history.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §4 adds the round-1 L-direct key-4 excursion, rerun and W6b 1e7 cross-check.

### [Issue design-2-12] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 87 (REPORT_M4_재설계.md, round-2 line numbers) (§1 new findings)
*   **Discrepancy Description:** "8비트 기록을 거꾸로 읽는 오류는 이번 KAT 2개로 잡히지 않는다" is too absolute. W7 §7 shows that at K-median and K-layered the KAT-only gate STOPs this error in 2,000 of 2,000 runs (via NOT_CERTIFIED), and misses it in 54 of 2,000 runs only at K-good.
*   **Rationale:** The accurate point is structural: KAT keys 2 and 3 are fixed points of this error under the rule-S statistic, so the KAT cannot tell it apart and stops only through lost power.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 and §6.3 KAT/E4 wording corrected.

### [Issue design-2-13] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 28, 163, 231 (REPORT_M4_재설계.md, round-2 line numbers) (§0.2 literature / §4 decision 2)
*   **Discrepancy Description:** Line 163 calls the criterion-A decision "엄격하게 읽는다", but the operational rule still allows comparisons between Q-derived points and curve points (V-eval2 §2: 120 curve–Q comparisons per key). It is a narrower reading ("no G–Q comparison"), not a stricter one, and §6.1 line 231 and §7.2 #1 concede that compliance is formal. Line 28 likewise sets L-direct against L-merged under the Smolin–Smith–Vargo critique, while line 24 admits that every oracle needs group enumeration.
*   **Rationale:** "Strict" invites a reader to think the literal criterion was tightened when it was actually narrowed.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Decision 2 renamed 'narrowed reading'; §0.2 Smolin line notes that every oracle needs group enumeration.

### [Issue design-2-14] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 263, 355 (REPORT_M4_재설계.md, round-2 line numbers) (§6.3 normative hashes / compute accounting)
*   **Discrepancy Description:** The w7lib.py sha256 (932937e5…d1f7) appears in no evidence file; only the campaign_v3 hash is recorded, in w7_campaign/results.json. campaign_v3.json, the file users are told to hash and publish, does not pin the hashes of w7lib.py or user_tools/campaign_tools.py, so the decision code could change without changing the published hash. Separately, line 355 gives V-proof as "약 10⁶" tables, but V-proof §3 A4 alone is 120 x 3 x 2·10⁴ = 7.2·10⁶, plus B2 8·10⁵, the 177,852-table comparison and 2.4·10⁵ nulls, about 8·10⁶ in total.
*   **Rationale:** Pre-registration integrity and cost accounting should be traceable to evidence files.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** w7lib.py and campaign_tools.py sha256 recorded in HASHES_2026-12-07.sha256; v4 must pin them (§7.3 3(b)); V-proof count corrected to ≈8×10⁶.

### [Issue design-2-6] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 13-28 (REPORT_M4_재설계.md, round-2 line numbers) (§0.1-0.2 (Heilmeier: Objectives, State of the Art, Impact))
*   **Discrepancy Description:** The objective (line 19) is written in jargon: 반고전 위상 추정, 동적 회로, Heron r2급, 거짓 인증 확률에 증명된 상한. The standard asks for an objective with no jargon. The state-of-the-art bullets (lines 25-28) cite prior work without saying what each one could not do or what this work adds. Impact is limited to "사용자는 … 얻는다".
*   **Rationale:** The Heilmeier standard requires a jargon-free objective and asks for the limits of current practice and who benefits. The terms table helps, but a fresh engineer still cannot tell what a hardware success would show beyond Córcoles 2021 or Monz 2016.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §0.1 plain-language paragraph; §0.2 adds each prior work's limitation and what this work adds.

### [Issue design-2-7] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 314 (REPORT_M4_재설계.md, round-2 line numbers) (§6.5 orchestrator re-check table)
*   **Discrepancy Description:** The row is labelled N = 8,192, but its V-eval2 column says "0 / 0 (각 200,000회)". At N=8,192, V-eval2 ran 100,000 trials per null; the 200,000 is the total over N=8,192 and N=40,960 (V-eval2 §7.2, lines 160-162). V-eval2's max log E_I at 8,192 was −2.56 / −15.5.
*   **Rationale:** The report is supposed to match its evidence files. As written, the cell doubles V-eval2's trial count at that N.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.5 now gives V-eval2's 100,000 trials at N = 8,192 and its max log E_I.

### [Issue design-2-8] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 221 (REPORT_M4_재설계.md, round-2 line numbers) (§5.4 item 1 (D0 tie handling))
*   **Discrepancy Description:** The phrase "운용 N(×2.5 법칙, N = 256과 6,144)" is inaccurate. N=256 is not an operating N, and x2.5 is a regime where the protocol always STOPs. The 0.015-nat difference also came from V-eval2's own tie rule (keys within 1e-9 relative D0 log-likelihood are treated as tied and the smaller key wins), not from rule_s.py's ambiguity (V-eval2 §1 line 41).
*   **Rationale:** The wording overstates how much the tie issue affects operations, and it hides the more useful point: a v3 tie rule would change log E_I at realistic N, which is exactly what §7.3 #3 proposes.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §5.4 item 1 reworded (V-eval2's own tolerance rule, two ×2.5 tables, decisions unchanged).

### [Issue design-2-9] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 205 (REPORT_M4_재설계.md, round-2 line numbers) (§5.2 guarantees)
*   **Discrepancy Description:** The parenthetical "두 클래스 밖의 법칙(다른 키가 f-최대자인 법칙)" treats "outside both classes" as the same thing as "another key is the f-maximizer". Non-i.i.d. product laws (drift, cyclic eigenphases) are also outside class (i), and V-proof D1 certifies them with P≈1 at N=1,024. The sentence also drops THEOREM §7's qualifier "정확한 모형 없이".
*   **Rationale:** It understates the uncovered region, which drift is part of, and overstates the impossibility claim.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §5.2 lists both uncovered kinds and restores 'without an exact model'.

### [Issue zoom_out-2-10] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 154-158 (REPORT_M4_재설계.md, round-2 line numbers) (§4 1차 판정)
*   **Discrepancy Description:** The round-1 G summary quotes only H-direct numbers. It leaves out that V-eval's first Aer run of L-direct key 4, now the judged design, gave |ΔP_cert| = 0.109 at N=4,096 and Δη of -3.4σ, outside the 0.05 tolerance. A re-run was in agreement and the excursion was put down to statistical fluctuation.
*   **Rationale:** V-eval VERIFICATION §3.2, table row 'L-direct T5 (4,4), 키 4, 1차' and the paragraph '**L-direct 키 4 1차 실행의 이탈**'. V-eval2's 2×10^6-shot runs settle the question, but this is the obvious precedent a reader would ask about.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-2-11] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 306-315 (REPORT_M4_재설계.md, round-2 line numbers) (§6.5 오케스트레이터 재확인)
*   **Discrepancy Description:** The orchestrator recheck runs the same rule_s.py on the same laws with only a new seed, at 2,000 trials per key. That is weaker than V-eval2's independent implementation at 10^4 trials per key, and it produced two more mapping-bearing files (orch_recheck.py and orch_recheck.json).
*   **Rationale:** orch_recheck.py lines 2-6 call it 'same-code, different-seed replication, not an independent implementation'. Every number it gives is already in V-eval2 VERIFICATION §5 and §7.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.5 shrunk to one paragraph and labelled referee-side.

### [Issue zoom_out-2-12] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 4, 23 (REPORT_M4_재설계.md, round-2 line numbers) (헤더 상태 / §0.2)
*   **Discrepancy Description:** '상태: 완료' and 'this gives you 12 circuits you can run yourself' read as ready for hardware. Yet §7.3 marks items 1 (user confirmation) and 2 (re-blinding) as mandatory before any hardware run, and §7.2 item 9 says the current IDs are not blind.
*   **Rationale:** Line 339 says '이 파일 ID를 그대로 하드웨어에 쓰면 블라인드가 아니다'. Line 347 says user confirmation is required before hardware.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Header status now says hardware submission is not allowed before user confirmation, design choice and campaign v4.

### [Issue zoom_out-2-4] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 87 (REPORT_M4_재설계.md, round-2 line numbers) (§1 새로 알게 된 것)
*   **Discrepancy Description:** '8비트 기록을 거꾸로 읽는 오류는 이번 KAT 2개로 잡히지 않는다' overstates the problem. Line 279 states it correctly.
*   **Rationale:** W7 RESULTS §7, E4 row: in K-median and K-layered, the KAT-only gate stops on NOT_CERTIFIED. It misses the error only in K-good, 54 times in 2,000 runs. The precise point is that KATs cannot raise an alarm for this error, because E4 maps keys 2 and 3 to themselves.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-2-5] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 84 (REPORT_M4_재설계.md, round-2 line numbers) (§1 새로 알게 된 것)
*   **Discrepancy Description:** '규칙 R 기준으로 키당 수천 샷에 인증하려면 약 420–740 CZ 아래가 필요했다' is stated as a general CZ threshold. It actually holds only for one circuit family under the superseded rule.
*   **Rationale:** W4 §6 derived the threshold from H-direct plus identity-CZ padding. V-eval VERIFICATION §6 warns that circuits with the same CZ count but a different structure give different values. Example: padded H-direct at 522 CZ has N90 3,132, while L-direct at 522 CZ has 4,013. Line 150 also says the threshold was not recomputed under Rule S, but §1 omits both caveats.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 qualifies the 420–740 CZ break-even (padded H-direct family, rule R, not recomputed for rule S).

### [Issue zoom_out-2-6] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 221 (REPORT_M4_재설계.md, round-2 line numbers) (§5.4 항목 1)
*   **Discrepancy Description:** 'V-eval2는 운용 N(×2.5 법칙, N = 256과 6,144)에서도 0.015 nats 차이를 봤다' calls N=256 an operating N, and x2.5 is a scenario where the protocol always STOPs.
*   **Rationale:** V-eval2 VERIFICATION §1 reports the two tables only as tie-handling outliers. The protocol never runs N=256, and the x2.5 law never reaches Job B (W7 §6).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-2-7] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 271 (REPORT_M4_재설계.md, round-2 line numbers) (§6.3 Job 표)
*   **Discrepancy Description:** The Job C row gives shots as '—', but W7 defines C as 'B와 같음' with 12 N_T + 4,096 shots. The report also never says what decision Job C informs. Job C is diagnostic only and is excluded from certification, yet it still uses QPU time and adds a protocol branch (YAGNI).
*   **Rationale:** W7 RESULTS §2 table (C: 12 N_T + 4,096). V-eval2 §6 budget row 'A → B(8,192) → C(진단)' costs 87.5 s against 53.8 s without C. W7 §9 item 16 lets C run only when N_T ≤ 8,192.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.3 Job C row: shots, condition, purpose, and 'consider removing in v4'.

### [Issue zoom_out-2-8] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 263 (REPORT_M4_재설계.md, round-2 line numbers) (§6.3)
*   **Discrepancy Description:** The report names w7lib.py (sha256 932937e5…d1f7) as normative alongside campaign_v3.json. That hash appears in no evidence file, so it cannot be checked against the evidence.
*   **Rationale:** Grep for '932937e5' and 'w7lib' in w7_campaign/*.json finds no pinned hash; there is no *.sha256 file in w7_campaign/. The campaign_v3.json hash (61bf6b72…2c49) does match w7_campaign/results.json line 7. The W7 checklist (§9 item 2) pins only prereg_rule_s.json and campaign_v3.json, so the decision functions are not bound by the published pre-registration.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-2-9] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 179-189, 275-279 (REPORT_M4_재설계.md, round-2 line numbers) (§5.1 동결 v2 매개변수 / §6.3 규칙 요약)
*   **Discrepancy Description:** The report drops in altitude here. It copies frozen implementation constants into the narrative: Va/Vb to 4 decimals, pseudo-count 16, the 0.99/0.01 floor mix, the guard formula A > E + 8√(E+1) + 0.01N, and the N_T power law 1.15·34.50·(η̂−2sd)^(−2.017). This creates a second source of truth for values whose normative home is hash-pinned files.
*   **Rationale:** Line 169 itself calls prereg_rule_s.json, THEOREM.md and campaign_v3.json the normative definitions. All the values match today (checked against prereg_rule_s.json and W7 §2-§3), but any re-registration (follow-ups 2, 3, 7) would leave the report stale. Most readers need only α, the split, the statistic family, and the N_T thresholds as η̂ cut-offs.
*   ***AI Suggestion:*** DECLINE
*   ***Justification:*** Nit. The re-implementation reviewer asked for more parameters, not fewer (codebase_details-1-11, -2-11). The section is labelled a non-normative, incomplete summary pointing to hash-pinned files, which limits the staleness risk.
*   ***Proposed Edit:*** None.

## Round 3

- Findings: 29 (Blocker 0, Major 8, Nit 21). Reviewers not run: none.
- Clean round: No (8 Major before fixes). All findings resolved by PROPOSE FIX.

### [Issue codebase_details-3-1] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 74-79 (specifically 77) (REPORT_M4_재설계.md, round-3 line numbers) (§0.3 잡음 모형의 의미)
*   **Discrepancy Description:** Line 77 says T1/T2 relaxation is applied during gates, during idle, and during measurement ('게이트 중, 유휴 중, 측정 중에 모두 적용한다'). The base model that produced every law does not appear to relax the qubit being measured during t_meas. Other qubits waiting during the measurement relax as idle, and that case is already covered by '유휴 중'.
*   **Rationale:** verification/v_eval/VERIFICATION.md §3.3 lists, as an extra sensitivity outside SPEC, a 'pessimistic variant that ALSO adds relaxation to the measured qubit during the measurement time' ('측정 시간 동안 측정 큐비트에도 이완을 넣은 비관 변형'). That variant changed the law by TVD ~0.003 and eta* by ~-0.002. V-eval §3.1 shows its own DM equals dmsim to 1e-15, so the dmsim base has no measured-qubit relaxation. W4 RESULTS §9 likewise describes idle relaxation as covering waits during measurement and feed-forward. Someone re-implementing from line 77 would add relaxation on the measured qubit and get eta* about 0.002 low. That is more than twice the |d eta| <= 0.0009 agreement the report cites for G (§1, §6.4) and comparable to the class (ii) margins at x2/x2.5 (0.0039/0.0013). This is a behaviourally significant contract that the summary states wrongly, or at best ambiguously.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Confirmed in research/r1_qasm_audit/dmsim.py: measure() advances the measured qubit's time without relaxation.
*   ***Proposed Edit:*** §0.3 relaxation bullet rewritten (gates and idle incl. waiting qubits; not the measured qubit during t_meas; η* −0.002 if applied, V-eval §3.3).

### [Issue comprehension-3-1] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 120, 397 (vs 198) (REPORT_M4_재설계.md, round-3 line numbers) (§1 하드웨어 설계 권고; §7.3 step 2; §4)
*   **Discrepancy Description:** For H-direct the report only asks the user for a criterion-B decision. Line 120 says 'H-direct ... 기준 B 문구와 맞지 않고 ... 사용자의 기준 B 해석 결정 ... 이 필요하다'. Line 397 says 'H-direct를 고르면 기준 B를 도달 가능 입력으로 넓히는 결정이 필요하고'. But the report's own §4 (line 198) says 'A와 B는 조건부였다' for H-direct. That is because criterion A requires '정책 L-direct 또는 L-conj', and H-direct is a hybrid of R-variant a-stages and L-direct b-stages.
*   **Rationale:** The A conflict appears in three sources. MILESTONE.md line 29 (1차 판정) says 'A, B: 조건부 ... 위 표의 문구("정책 L-direct 또는 L-conj", "32개 기저상태 모두")와 맞지 않는다'. verification/v_eval/VERIFICATION.md line 13 (A 충족(조건부)) says '추천 정책 H-direct는 ... 혼합입니다. MILESTONE A 문언("L-direct 또는 L-conj")과 글자 그대로 같지는 않습니다'. Steps 1-2 of §7.3 are mandatory user decisions, so the user would be asked about B only. They would not see that picking H-direct also needs criterion A to be reinterpreted (or accepted as non-compliant) before the hardware design counts as meeting the milestone.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-3-1).
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-3-2] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 146, 204, 120 (REPORT_M4_재설계.md, round-3 line numbers) (§2 판정 기준 table (G); §4 decision table row 1)
*   **Discrepancy Description:** Criterion G in MILESTONE.md line 17 says to re-simulate '추천 설계' (the recommended design). The report's restatement of G at line 146 drops the words '추천 설계'. Decision 1 (line 204) describes the criterion text as '(판정 대상 미지정)'. Meanwhile the report itself recommends H-direct as the hardware design (line 120), while G was checked under rule S only for L-direct. Reading '추천 설계' as the judged design L-direct is a seventh interpretation that is not disclosed. That contradicts the statement that exactly six decisions depart from the criterion wording (lines 118, 200, 365).
*   **Rationale:** MILESTONE.md line 17: 'dmsim이 아닌 경로 ... 로 추천 설계를 다시 시뮬레이션하고'. In V-eval2 (VERIFICATION.md §8) G covers only the 12 L-direct files. A fresh reader who sees 'recommended design = H-direct' in §1 and 'G met' in §6.4 cannot tell which design G certifies. The verdict probably would not change: verification/v_eval/VERIFICATION.md line 19 shows the first V-eval passed G for H-direct against W4 rule-R values (|ΔP| <= 0.046). But the report should say so, because it claims to list every departure from the wording.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-3-2).
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-3-3] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 390-401 (REPORT_M4_재설계.md, round-3 line numbers) (§7.3 후속 작업)
*   **Discrepancy Description:** The follow-up plan gives an order, owner, cost and duration for each step, but no acceptance or exit criteria. Step 3 says only 'cam페인 v4를 준비하고 독립 검증한다'. It does not say what the verification must show, or, on the H-direct branch, which milestone criteria (A-G, with which reinterpretations) the new delivery has to pass. Step 4 (recompute laws, margins and the eta-hat-to-N_T table from real calibrations) has no rule for what result should stop or redirect the campaign, for example negative margins or a table that returns STOP. Step 5 does not say which hardware outcome counts as a successful benchmark: 10/10 certified, partial certification, STOP, or Job B invalidation.
*   **Rationale:** Under the Heilmeier standard ('Metrics & Exams: mid-term and final exams'), the simulation phase has a clear final exam (A-G), but the next phase, which the report calls mandatory before hardware, has none. The report already defines the parts needed for such exams: KAT outcomes (line 317), Job B invalid conditions (line 326), and STOP rules (lines 318-324). It never says how these map to success or failure for the hardware benchmark, or how partial results would be reported.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.3 gains a pass-criteria column (step 3 independent A–G + (a)–(j); step 4 margins > 0 and no STOP at device η; step 5 mid-term and final exams with outcome reporting).

### [Issue design-3-1] [`design`] - Severity: Major
*   **Affected Scope:** Lines 120, 397 (cf. 198) (REPORT_M4_재설계.md, round-3 line numbers) (§1 하드웨어 설계 권고; §7.3 step 2)
*   **Discrepancy Description:** The H-direct recommendation says it needs only a user decision on criterion B ('기준 B 문구와 맞지 않고 ... 사용자의 기준 B 해석 결정과 캠페인 v4 준비가 필요하다'; step 2: '기준 B를 도달 가능 입력으로 넓히는 결정이 필요'). The iteration-1 record shows criterion A also fails its wording for H-direct. H-direct is a hybrid of R-variant a-stages (SPEC §8) and L-direct b-stages, not 'L-direct 또는 L-conj'. The report itself says at line 198 that 'A와 B는 조건부였다', which contradicts lines 120 and 397. The existing H-direct compile path has also not been checked against the narrowed A reading (decision 2). That path is W4 compile_stage_blocks / W5 compile_public, which picks blocks 'by constant point' from a library carrying [k]G names. W6b had to rebuild the L-direct library, keyed by permutation table with point, k and '[k]G' fields removed, to satisfy that reading. Finally, choosing H-direct means the hardware run would use a design that has not reached M4R. None of A-G has been independently verified for H-direct under rule S. W7 §12 evaluated fixed N only, and V-eval2 did not examine H-direct.
*   **Rationale:** Step 2 asks the user to make the design choice, so its prerequisites need to be complete. Evidence:
- MILESTONE.md line 29: 'A, B: 조건부 ... 문구("정책 L-direct 또는 L-conj", "32개 기저상태 모두")와 맞지 않는다'.
- verification/v_eval/VERIFICATION.md line 13: A '충족(조건부) ... 혼합 ... MILESTONE A 문언과 글자 그대로 같지는 않습니다'.
- w4_eval/RESULTS.md line 26 ('블록은 상수 점으로 고른다').
- w6_ldirect/RESULTS.md §1 line 41: the library was re-indexed and '[k]G' names were removed to meet the strict reading.
- w7_campaign/RESULTS.md §11 item 10 and §12: H-direct has fixed-N evaluation only.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. H-direct also conflicts with criterion A (hybrid policy), needs a table-keyed compiler for decision 2, and has no rule-S A–G verification.
*   ***Proposed Edit:*** §1 '하드웨어 설계 권고' rewritten as a bullet list incl. 'H-direct는 M4R에 도달한 설계가 아니다'; §7.3 step 2 and 3(h).

### [Issue design-3-2] [`design`] - Severity: Major
*   **Affected Scope:** Lines 118, 146, 200-209 (row 1), 365 (REPORT_M4_재설계.md, round-3 line numbers) (§2 판정 기준 table (G row); §4 decision table; §7.1)
*   **Discrepancy Description:** Criterion G in MILESTONE.md names its object: 'dmsim이 아닌 경로 ... 로 **추천 설계**를 다시 시뮬레이션하고'. The report's §2 summary of G drops '추천 설계'. Decision 1's 'criterion text' cell says '(판정 대상 미지정)', which is not true for G. The report also recommends H-direct, not L-direct, as the design for hardware (lines 120, 397). Read literally, with the report's own recommendation, G's object is therefore H-direct. Treating G as applying to the judged design L-direct is an interpretation that the decision list does not include, yet lines 118 and 365 say the decisions are '모두 6개'. Under a literal reading:
- Iteration-1 V-eval passed an Aer check of H-direct under rule R.
- Under decision 5's rule-S baseline, no Aer comparison exists for H-direct.
So the literal reading could leave G not verified, rather than met.
*   **Rationale:** The report presents the six decisions as the complete list of departures from the criterion text, and §7.3 step 1 asks the user to confirm exactly that list. An omitted reading that concerns which design G applies to is material to whether the milestone was met as written. Evidence:
- MILESTONE.md line 17: G text.
- Report line 146: summary without '추천 설계'.
- Report line 204: '(판정 대상 미지정)'.
- Report line 120: 'H-direct를 권한다'.
- verification/v_eval/VERIFICATION.md line 19: H-direct G under rule R.
- verification/v_eval2/VERIFICATION.md §8: L-direct only.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. G names '추천 설계'; reading it as L-direct is a 7th decision.
*   ***Proposed Edit:*** §2 G row restored; decision 7 added to §4 and to MILESTONE.md (normative table); counts updated to 7 in header, §0.2, §1, §7.1, §7.3.

### [Issue design-3-3] [`design`] - Severity: Major
*   **Affected Scope:** Lines 126, 328, 339, 367-388, 398 (REPORT_M4_재설계.md, round-3 line numbers) (§1 새로 알게 된 것; §6.3; §7.2 한계; §7.3 step 3)
*   **Discrepancy Description:** §7.2 ('이 판정이 말하지 않는 것') leaves out verification-scope gaps that V-eval2 and W7 declared themselves.
(a) V-eval2 did not re-verify the KAT pipeline error list (W7 E1-E7) or the canary's detection power. The KAT-only miss of 54/2000 and the canary result ('0회로 줄였다') come from W7 alone. V-eval2 confirmed only that the canary raised zero false alarms.
(b) The user tools that will run on hardware were not verified end-to-end by any independent party. These are campaign_tools.py: layout, prepare, export_shots, probe_fit, budget_guard, analyze and referee_*. export_shots preserves row order, which class (i) depends on. budget_guard is the spend predictor.
(c) Layout and prepare were tested only on a synthetic 156-qubit heavy-hex backend, not on the real kingston coupling map or calibrations.
(d) The measure_2 conversion path, offered in checklist item 5, is untested.
The report presents (a) as findings in §1 and §6.3. It mentions the tools only as a file pointer (line 339). §7.3 step 3 does not list independent verification of the tools as an item.
*   **Rationale:** These components are the single point of failure on the hardware path the report recommends, and the source files label them unverified. Evidence:
- verification/v_eval2/VERIFICATION.md §10, lines 213 and 217: 'measure_2 변환, 실제 kingston 결합 지도와 보정값 ...'; 'KAT 파이프라인 오류 목록(W7 E1–E7)과 카나리아의 오류 검출력, 사용자 도구(campaign_tools.py)의 끝에서 끝까지 동작은 다시 확인하지 않았습니다. 카나리아는 ... 거짓 경보 0만 확인'.
- w7_campaign/RESULTS.md §8 line 153: synthetic heavy-hex backend, 'kingston 아님'.
- w7_campaign/RESULTS.md §9 item 5: 'measure_2 ... 여기서 시험하지 못한 경로다'.
- w7_campaign/RESULTS.md §11 items 5, 7 and 8.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. KAT error list, canary detection power, campaign_tools.py end-to-end, real kingston layout and measure_2 were not independently verified.
*   ***Proposed Edit:*** §7.2 item 13; §6.3 attribution note; §7.3 step 3(i), 3(j).

### [Issue zoom_out-3-1] [`zoom_out`] - Severity: Major
*   **Affected Scope:** Lines 120, 397-398 (also 27, 372-376, 379, 386) (REPORT_M4_재설계.md, round-3 line numbers) (§1 하드웨어 설계 권고; §7.3 steps 2-3)
*   **Discrepancy Description:** The report recommends H-direct for hardware, but it assumes H-direct must take over L-direct's adaptive KAT-gated protocol. Line 120 says "η̂→N_T 표와 등록 절차가 아직 없다". Step 2 (line 397) says choosing H-direct means "3단계에서 η̂→N_T 표, 캠페인, 납품, 검증을 새로 만든다". The adaptive machinery includes the A' escalation, the η̂→N_T power-law table with sd interpolation, N_T up to 40,960, a budget guard that caps N_T, and B max_execution_time up to 554 s. W7 built it because fixed N failed for L-direct outside K-median (w7_campaign/RESULTS.md §6 line 123: K-layered 8,192 → 0.121, K-slow 5,120 → 0.653, "그래서 KAT 관문형을 쓴다"). For H-direct, W7 §12 (line 206) shows fixed N already reaches P(all 10) = 1.000 at 2,048 (K-median), 4,096 (K-layered), 3,072 (K-slow, K-mcm5) and 8,192 (×1.5). The fixed-N budget at 4,096 is 34.6/72.6/74.5/169.5 s. A fixed N_T = 8,192 campaign has the shot profile of the existing 'A → B(8,192)' path: 143,860 shots, 53.8 s baseline / 205.5 s pessimistic per-PUB (W7 §5). That path breaks 480 s only above 3.27/3.00 ms per shot (W7 §5 line 98), well above R5's recorded 1.03–1.28 ms, compared with 0.821 ms for the current worst path. The report never offers this simpler option.
*   **Rationale:** This is YAGNI and simplicity. The adaptive protocol was built for L-direct's thin margin (K-median margin 0.0394, ×2 0.0039). Carrying it into the recommended design brings along the very risks the report spends the most space on:
- §7.2 item 4 (STOP under ×1.5, coupling with billing).
- §7.2 item 7 (budget threshold of 0.821 ms; max_execution_time above 480 s at large N_T).
- §7.2 item 10 (A–B drift, since N_T comes from Job A).
- v4 items 3(c) and 3(d).
With H-direct's margins (K-median 0.103, ×2 0.021; W7 §12), a fixed-N protocol keeps rule S valid, because N is fixed before any target data (THEOREM §0/정리 3; report §5.2 line 248). It removes the η̂ table, A', the N_T-dependent caps and, if KAT replicas run in the same job as the targets, the A–B gap entirely. Job B already carries KAT replicas and invalidation rules (report line 326). The main loss is automatic scale-up at ×2-level noise (H-direct N99 25,022), where a fixed 8,192 would simply not certify, which is a safe outcome.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. A fixed-N campaign is the simplest candidate for H-direct.
*   ***Proposed Edit:*** §1 adds the fixed-N option (N_T = 8,192: 143,860 shots, 53.8 s / 205.5 s; breaks 480 s only above 3.27 / 3.00 ms per shot) and what it gives up; §7.3 step 2 lets v4 choose; §0.2 says the delivered circuits are L-direct.

### [Issue codebase_details-3-2] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 76 (REPORT_M4_재설계.md, round-3 line numbers) (§0.3 잡음 모형의 의미)
*   **Discrepancy Description:** Line 76 says gate errors are 'a depolarizing channel of the additive model' ('가법 모형의 탈분극 채널') but never says what 'additive' means. For example, it does not say whether depolarizing(lambda from e) is applied on top of thermal relaxation during the gate, or whether the relaxation share is subtracted from e.
*   **Rationale:** SPEC §6 says only 'ADDITIVE model unless stated'. Under the zero-assumption rule a re-implementer has to guess this, and the guess changes the laws. The lambda1 = 2e1 and lambda2 = 4e2/3 conversions are correct (they check against the average-fidelity formulas and V-eval §3.2's (16/15)*1.25 e2), but how depolarizing combines with relaxation is left open.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Confirmed in dmsim.py: gate superoperator = relaxation ∘ depolarizing ∘ U, budget_relax = False; rz virtual.
*   ***Proposed Edit:*** §0.3 gate-error bullet defines 'additive'.

### [Issue codebase_details-3-3] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 115 (vs 325, 379) (REPORT_M4_재설계.md, round-3 line numbers) (§1 요약 표, QPU 예산)
*   **Discrepancy Description:** Line 115 says the registered max_execution_time 'exceeds 480 s when N_T >= 32,768' ('현재 등록값은 N_T ≥ 32,768일 때 480 s를 넘는다'). The registered Job B cap at N_T = 32,768 is 465 s, which is below 480 s. Only the 40,960 cap (554 s) exceeds 480 s on its own. At 32,768, only the cap plus earlier spend exceeds 480 s.
*   **Rationale:** campaign_v3.json lines 1031-1032 give 465.0 (32,768) and 554.0 (40,960). Line 325 of the report correctly says 'B의 값이 480 s를 넘는 경우가 있다' (true only at 40,960), and §7.2 item 7 handles the 32,768 case by adding A/A' spend. So §1 and §6.3 disagree, and the §1 wording contradicts the frozen registration.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-3-4] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 379 (REPORT_M4_재설계.md, round-3 line numbers) (§7.2 항목 7)
*   **Discrepancy Description:** The figure 'about 500-660 s' combines modelled spend before B (32.3-103.7 s, the A' STOP path) with Job B running to its cap. If the cost model is wrong, the earlier jobs can also run to their own registered caps. The hard ceiling the registered caps actually enforce is 8+15+30+58+45+554 = 710 s.
*   **Rationale:** campaign_v3.json lines 1015-1032 give the per-job caps. W7 RESULTS §9 item 18 says a job stopped at its cap is billed up to the cap. The conclusion ('480 s를 넘고 600 s도 넘을 수 있다') still holds, but the stated upper end understates the worst case allowed by the controls actually in force.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-3-5] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 374 (REPORT_M4_재설계.md, round-3 line numbers) (§7.2 항목 4)
*   **Discrepancy Description:** The x1.5 STOP breakdown gives 79.7 % (A' KAT not certified) and 19.4 % (table STOP), which sums to 99.1 %. The source also lists 0.9 % STOP from the cap.
*   **Rationale:** w7_campaign/RESULTS.md line 119: 'A'에서 KAT 미인증 79.7 %, 표 STOP 19.4 %, 상한 0.9 %'. A reader cannot account for the missing 0.9 %, and the cap is one of the levers §7.3 step 3 proposes to change.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.2 item 4 adds the 0.9 % cap STOP.

### [Issue codebase_details-3-6] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 220 (REPORT_M4_재설계.md, round-3 line numbers) (§5.1 규칙)
*   **Discrepancy Description:** The split index t is described as 'shot index t (0-based, acquisition order)' ('획득 순서'). The registered rule defines t as the BitArray row index in PubResult order, and the report itself (§7.2 item 6) and W7 §3 say it is unverified whether that equals acquisition order.
*   **Rationale:** campaign_v3.json certification.split.rule: 'BitArray row index t (0-based, row order of the PubResult)'. A re-implementer who reads 'acquisition order' might try to reorder rows, which the registration forbids (W7 checklist item 11: keep row order).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §5.1 split index is the PubResult BitArray row index, order kept; equality with acquisition order unverified.

### [Issue codebase_details-3-7] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 357 (REPORT_M4_재설계.md, round-3 line numbers) (§6.5 오케스트레이터 재확인)
*   **Discrepancy Description:** The product-null comparison with V-eval2 is not like-for-like, and the recheck is not reproducible from the text. orch_recheck's product null uses only the K-median marginal products of the 10 target laws (2,000 each). V-eval2's 8,192 product null used 20 laws (K-median + K-layered). The report also omits the seed (20261207) and that keys were identified by minimum TVD to the ideal law, cross-checked 12/12 against V-eval2.
*   **Rationale:** orch_recheck.py lines 21, 18-20, 50-55. verification/v_eval2/VERIFICATION.md §7.2 table: '주변분포 곱(K-median 법칙 10개 + K-layered 법칙 10개)'. Setting the max log E_I values side by side (-18.7 vs -15.5) implies the same null family.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.5 states the product-null composition, the V-eval2 difference, the seed and the TVD key identification.

### [Issue codebase_details-3-8] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 208, 365 (REPORT_M4_재설계.md, round-3 line numbers) (§4 결정 표 5번, §7.1)
*   **Discrepancy Description:** Rows 3, 4 and 6 answer the column 'does the literal reading change the verdict?' ('문구대로 읽으면 판정이 바뀌는가') directly. Row 5 does not. It only reports the first V-eval comparisons. §7.1 then says only decisions 2 and 3 matter materially. Under the literal reading of G for the judged design (L-direct), the rule-R Aer-vs-W4 P(cert) comparison covers 1 of 10 keys (key 4), and its first run was out of tolerance (-0.109 at N=4,096).
*   **Rationale:** verification/v_eval/VERIFICATION.md §3.2 rows 'L-direct T5 (4,4), 키 4, 1차/반복'. MILESTONE.md decision-5 row. The user needs a clear answer for each decision to carry out §7.3 step 1. The likely answer is 'no', because the Aer laws for all 12 files match dmsim within multinomial noise (W6b §6.2, V-eval2 §8.2), but the report should say that and say why.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Decision 5 row answers the column ('아마 아니다' with reason and the key-4-only caveat) in both §4 and MILESTONE.md.

### [Issue comprehension-3-10] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 142, 175, 276, 318, 383 (REPORT_M4_재설계.md, round-3 line numbers) (§2 table (C); §3.4; §6.1; §6.3; §7.2)
*   **Discrepancy Description:** Several compressed or undefined terms. (1) The C row says '키 10개 무잡음 TVD ≤ 1e-12' without saying what the noiseless distribution is compared with; MILESTONE says noiseless record distribution vs ideal distribution. (2) 'gap' in rule R (line 175) is never defined; W2 defines it as Λ_(1) − Λ_(2), the best minus second-best profile log-likelihood ratio. (3) 'ops' (lines 276, 383) is a project artefact (the gate-operation list format, SPEC §3) and is not defined. (4) '경보' (line 318) is not mapped to SWAP_ALARM / PIPELINE_ERROR, which are defined one line earlier.
*   **Rationale:** Each is a project-specific term a fresh reader cannot resolve from the report. W2 RESULTS line 43 defines gap; SPEC.md lines 58 and 62 define ops; the W7 checklist treats 'canary 실패, SWAP_ALARM, PIPELINE_ERROR' as the STOP set.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** C row wording, rule R gap defined, 'ops' glossary row, 경보 = SWAP_ALARM or PIPELINE_ERROR.

### [Issue comprehension-3-4] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 115 (vs 325, 379) (REPORT_M4_재설계.md, round-3 line numbers) (§1 요약 table, QPU 예산 row)
*   **Discrepancy Description:** The summary says '현재 등록값은 N_T ≥ 32,768일 때 480 s를 넘는다'. But the registered Job B max_execution_time is 465 s at N_T = 32,768 and 554 s at 40,960. The per-job value therefore exceeds 480 s only at 40,960, as line 325 correctly says ('B의 값이 480 s를 넘는 경우가 있다'). The summary is only correct if the earlier jobs' spend is added to the Job B cap (465 + 20.1 s > 480), which is the reasoning in line 379, but line 115 does not say that.
*   **Rationale:** w7_campaign/campaign_v3.json max_execution_time_s_job_B_by_N_T has "32768": 465.0 and "40960": 554.0; w7_campaign/RESULTS.md line 100 matches. A reader checking §6.3 against §1 sees 465 < 480 and an apparent contradiction in the summary's budget-safety statement.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-3-5] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 386 (REPORT_M4_재설계.md, round-3 line numbers) (§7.2 항목 10 (KAT와 표적 사이의 드리프트))
*   **Discrepancy Description:** The validity justification '타당성은 영향을 받지 않는다(쌍 검정은 샷마다 다른 법칙을 허용한다)' covers only the class-(ii) pair tests. Class-(i) protection comes from the independence test, which needs i.i.d. shots (§5.2 line 249, §7.2 item 6). The real reason drift between A and B does not affect validity is that N_T depends only on KAT data, which THEOREM.md §3 보충 allows. A reader could wrongly conclude that drift in general is harmless. Also, '표가 고르는 8,192' holds only in 85 % of runs. With N_T = 6,144 (10 %, line 332) the same eta^-2 estimate gives only about 15 % tolerance (sqrt(4,467/6,144) ≈ 0.85), not 26 %.
*   **Rationale:** THEOREM.md lines 101 and 104: N may be set from KAT data, but non-identical product-law shots are not covered. W7 RESULTS line 108: N_T is 6,144 in 10 % of runs.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.2 item 10 validity reason changed (N_T from KAT data only, THEOREM §3 보충; drift inside Job B is uncovered).

### [Issue comprehension-3-6] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 357, 384, 398 (REPORT_M4_재설계.md, round-3 line numbers) (§6.5; §7.2 항목 9; §7.3)
*   **Discrepancy Description:** The blinding roles are never defined. '심판 쪽 자료' (line 357) is the only use of '심판' (referee), and the report never says what a referee does. The report also never says that the sealed-mapping holder, the person who runs referee_kat/referee_targets, and the analyst are different roles. Line 384 says blinding holds only if a separate analyst exists, but §7.3 gives no owner for that role and no user decision on whether one will exist.
*   **Rationale:** The objective (line 23) promises '블라인드로' recovery. The role split is only described in w7_campaign/RESULTS.md §2 and §9 items 12-14 (analyst runs analyze and publishes a commitment; referee applies the sealed manifest). A fresh reader cannot follow line 357 or tell who must exist for the campaign to count as blind.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Glossary row for 실행자 / 분석자 / 심판; step 1 decision on a separate analyst.

### [Issue comprehension-3-7] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 357 (REPORT_M4_재설계.md, round-3 line numbers) (§6.5 오케스트레이터 재확인)
*   **Discrepancy Description:** The orchestrator's product-of-marginals null is compared with V-eval2's as if they were the same null ('V-eval2는 같은 N에서 각 100,000회로 0 / 0, 최대 log E_I −2.56 / −15.5'). They use different law sets: the orchestrator re-check used the 10 K-median laws, while V-eval2 used 10 K-median laws plus 10 K-layered laws.
*   **Rationale:** verification/orch_recheck/orch_recheck.py lines 50-52 loop over labels[:10] using only '|K-median'. verification/v_eval2/VERIFICATION.md line 161 says '주변분포 곱(K-median 법칙 10개 + K-layered 법칙 10개)'.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-3-8] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 115, 351 (REPORT_M4_재설계.md, round-3 line numbers) (§1 QPU 예산; §6.4 E row)
*   **Discrepancy Description:** The '보정 샷 20,680' figure cannot be rebuilt from the §6.3 job table. That table gives calibration shots only for A (2 × 8,192) and B (2 × 2,048), totalling 20,480, and lists P1-P3 only as usage probes. The extra 200 shots are P3's CALA/CALB × 100.
*   **Rationale:** verification/v_eval2/VERIFICATION.md line 142: '보정 샷: P3 200, A 16,384, B 4,096'. w7_campaign/RESULTS.md line 44: P3 runs LK1, LK2, CALA, CALB × 100.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.3 P1–P3 row notes CALA/CALB × 100 in P3; §6.4 E row gives 20,680 = 200 + 16,384 + 4,096.

### [Issue comprehension-3-9] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 120 (REPORT_M4_재설계.md, round-3 line numbers) (§1 하드웨어 설계 권고)
*   **Discrepancy Description:** '모든 설정에서 여유가 크다(K-median 0.103 대 0.0394)' compares unnormalised margins computed with two different frozen statistics. Each design has its own Va/Vb, so f_j differs between designs, and the absolute numbers are not on a common scale.
*   **Rationale:** w6_rigorous/prereg_rule_s.json has separate H-direct and L-direct visibilities. In w6_rigorous/RESULTS.md §5.2 the normalised margins are 0.0500 vs 0.0235 (ratio ≈ 2.1), against 2.6 for the unnormalised values. The direction holds; the size does not carry over.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 states margins are per-design statistics and gives the normalised pair 0.050 vs 0.0235.

### [Issue design-3-4] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 115 vs 325, 379 (REPORT_M4_재설계.md, round-3 line numbers) (§1 QPU 예산 row; §6.3)
*   **Discrepancy Description:** The summary says '현재 등록값은 N_T ≥ 32,768일 때 480 s를 넘는다'. campaign_v3.json registers max_execution_time_s_job_B_by_N_T['32768'] = 465.0, which is below 480 s. Only 40,960 (554 s) exceeds 480 s on its own, which §6.3 line 325 states correctly. The 32,768 case exceeds 480 s only cumulatively, once spend from earlier jobs is added (465 + 20.1 or 32.3 s), as §7.2 item 7 explains.
*   **Rationale:** The headline table disagrees with the evidence file and with the report's own §6.3. Evidence: w7_campaign/campaign_v3.json lines 1022-1033; w7_campaign/RESULTS.md §5 line 100.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 budget row: B alone exceeds 480 s only at 40,960 (554 s); 32,768 only with earlier spend.

### [Issue design-3-5] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 379 (REPORT_M4_재설계.md, round-3 line numbers) (§7.2 item 7)
*   **Discrepancy Description:** The exposure figure 'A'까지 쓴 32.3–103.7 s를 더하면 ... 총 약 500–660 s' adds Job B's cap to the modelled spend before Job B (base to pessimistic per-PUB). The scenario, however, is a misprediction. In that case the earlier jobs can also exceed the model, and they are bounded only by their own registered caps: P1 8 + P2 15 + P3 30 + A 58 + A' 45 = 156 s. The worst cumulative spend under the registered caps is therefore 156 + 554 = 710 s, not about 660 s.
*   **Rationale:** The figure understates the exposure that the v4 max_execution_time change is meant to remove. Evidence: w7_campaign/campaign_v3.json lines 1015-1021 (pre-B caps) and line 1032 (B cap at 40,960).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.2 item 7 gives both the modelled range (500–660 s) and the cap-sum bound (710 s).

### [Issue design-3-6] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 386 (REPORT_M4_재설계.md, round-3 line numbers) (§7.2 item 10)
*   **Discrepancy Description:** 'K-median에서 표가 고르는 8,192는 N99 4,467보다 커서 η가 약 26 % 떨어져도 검정력 0.99를 유지한다' covers only the 85 % of K-median runs that land on 8,192. In about 10 % of runs the table picks 6,144, which tolerates only about a 15 % drop in η (sqrt(4467/6144) = 0.853). Also, N99 is the worst key's per-key 0.99, not P(all 10 certified).
*   **Rationale:** The drift margin is overstated for a non-trivial share of runs. Evidence: w7_campaign/RESULTS.md §6 (N_T 6,144 10 %); w6_rigorous/RESULTS.md §5.1 (N99 4,467 is worst-key per-key).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.2 item 10: 26 % for the 85 % of runs at 8,192, 15 % for the 10 % at 6,144; 0.99 is worst-key per-key power.

### [Issue design-3-7] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 390-401 (REPORT_M4_재설계.md, round-3 line numbers) (§7.3 후속 작업)
*   **Discrepancy Description:** The forward plan gives order, owner, cost and duration, but no explicit final exam for the hardware phase. It does not say what result counts as success or as a partial or negative result, for example 10/10 certified versus k/10, a Job B TARGETS_INVALID, or a STOP after A or A'. It also does not say how each outcome will be reported. Job A works as an implicit mid-term exam (the KAT gate), but it is not named as one.
*   **Rationale:** Under the Heilmeier standard ('Metrics & Exams: mid-term and final exams'), a fresh reader should be able to tell how the next phase will be judged. Simulation criteria A-G cover only the current scope. w7_campaign/RESULTS.md §9 item 15 gives reporting rules, but no success criterion.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit (step 5).

### [Issue zoom_out-3-2] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 115, 325, 379 (REPORT_M4_재설계.md, round-3 line numbers) (§1 QPU 예산 row; §6.3; §7.2 item 7)
*   **Discrepancy Description:** Line 115 says "현재 등록값은 N_T ≥ 32,768일 때 480 s를 넘는다". campaign_v3.json `max_execution_time_s_job_B_by_N_T` gives 32,768 → 465 s and 40,960 → 554 s. B's own registered cap exceeds 480 s only at 40,960. The 32,768 threshold holds only after adding modelled spend before B (20.1–103.7 s), which is what §7.2 item 7 does. Line 379's 'about 500–660 s' also uses modelled spend before B, but the scenario is 'the prediction is wrong'. In that case the earlier jobs can run to their own caps (P1 8 + P2 15 + P3 30 + A 58 + A' 45 = 156 s). The cap totals then exceed 480 s from N_T = 20,480 with A' (156 + 331 = 487) or 24,576 without A' (111 + 376 = 487), and the upper total is about 710 s (156 + 554), not 660 s.
*   **Rationale:** The summary row does not match the evidence file. It also understates the range of N_T where the only real spending stop fails to hold the budget. The decision is unaffected because v4 item 3(c) replaces the caps anyway (settled), so this is accuracy only.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit; cap-sum upper bound 710 s.

### [Issue zoom_out-3-3] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 202-209 (REPORT_M4_재설계.md, round-3 line numbers) (§4 해석 결정 표)
*   **Discrepancy Description:** The six interpretation decisions appear twice, here and in MILESTONE.md '결정 보완' (lines 61–68), and the copies differ. Report row 2 allows only "Q 점과 곡선 점의 라벨 조회". MILESTONE row 2 also allows "라이브러리 열쇠 조회" and adds the '엄격하게 → 좁혀 읽는다' correction. The verdict did rely on library-key lookups keyed by Q-derived stage tables (V-eval2 VERIFICATION §2: "라이브러리 조회 8(G 4, Q 4)"; report §6.4 line 347 and §6.1 line 275).
*   **Rationale:** §7.3 step 1 (line 396) asks the user to confirm "§4 표의 해석 결정 6개". That is the gating decision before hardware, and the user would be confirming a version that leaves out one permission the verdict used. A normative table kept in two places has already drifted.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid; the copies had drifted.
*   ***Proposed Edit:*** MILESTONE.md declared the normative table; report row 2 now includes library-key lookups; rows 5 and 7 synced.

### [Issue zoom_out-3-4] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 398 (step 3a) vs 381-385 (REPORT_M4_재설계.md, round-3 line numbers) (§7.3 step 3(a); §7.2 item 9)
*   **Discrepancy Description:** Re-blinding (new file IDs, sealed mapping, analyst allow-list procedure) is listed as a required pre-hardware step ('실행 전 필수: 예'). But §7.2 item 9 itself says three things:
- Blinding holds only if there is a separate analyst.
- If the user is both executor and analyst, the campaign is not blind.
- Rule S is mechanical, so the verdict does not change if the analyst knows the key ('블라인드는 2차 안전장치다').
*   **Rationale:** This is YAGNI. If no separate analyst exists, the re-blinding work in 3(a) produces no blinding at all, so its 'mandatory' status should depend on a decision that has not been asked yet. This does not dispute the settled deferral of re-blinding to v4. It only questions making it unconditional.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.3 step 1 adds the 'separate analyst?' decision; step 3(a) is conditional on it.

## Round 4

- Findings: 26 (Blocker 0, Major 5, Nit 21). Reviewers not run: none.
- Clean round: No (5 Major before fixes). All findings resolved by PROPOSE FIX.

### [Issue codebase_details-4-1] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 414 (REPORT_M4_재설계.md, round-4 line numbers) (§7.3 step 5 (hardware run, pass criteria))
*   **Discrepancy Description:** The intermediate test reads 'Job A에서 KAT 둘 다 PASS, 카나리아 정상'. The registered L-direct protocol does not stop when a KAT is NOT_CERTIFIED without an alarm. It escalates once to A' (2 × 16,384) and continues to Job B if both KATs then PASS. As written, every valid A→A'→B run fails the intermediate test. Two registered or operational branches are also missing from the outcome list: (a) a STOP before Job A because the probe budget guard returns cap 0; (b) Job B being terminated by max_execution_time.
*   **Rationale:** campaign_v3.json protocol.gate_A says 'else -> A''. gate_A2 says 'both PASS -> N_T = max(16,384, rule_NT(...))'. w7lib.py gate_decision (lines 266–284) returns RUN_A2 and then RUN_B. The A' route is common: W7 RESULTS §6 gives P(A') = 0.351 for K-layered, V-eval2 §5 gives 34 %, and every ×1.5–×2.5 run goes through it. w7lib.dynamic_cap (lines 458–472) returns 0 → STOP. W7 RESULTS §9 item 18 says a job that hits max_execution_time is still billed up to the cap. A reader using the step-5 table as the run sheet would have to guess whether an A' run passed. The same row says no re-analysis is allowed outside the pre-registered rules, so this guess has consequences.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. The intermediate test failed every valid A→A'→B run and two outcomes were missing.
*   ***Proposed Edit:*** §7.3 step 6 intermediate test covers A', NOT_CERTIFIED at A is not a failure; outcomes add cap 0 before A and max_execution_time termination.

### [Issue comprehension-4-1] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 6, 390-394, 412 (REPORT_M4_재설계.md, round-4 line numbers) (§7.2 item 9 (블라인드), §7.3 step 3(a))
*   **Discrepancy Description:** The list of places that record the file-to-key mapping misses the registered protocol file itself. In w7_campaign/campaign_v3.json, every operating_characteristic.fixed_N[*].p_by_key dict lists the keys in the order [키 순서 생략]. That is exactly the L01..L10 mapping (L01→[생략], L02→[생략], ... L10→[생략]) in V-eval2 §2 and V-proof §4. The generator w7_campaign/s3_oc.py (lines 182-188) loops `for c in targets` in file-ID order and inserts `pk[str(truth[c])]`, so the dict's insertion order encodes the mapping. The same pattern is in w7_campaign/out/s3_oc.json. Neither §7.2 item 9 (which lists only verification/v_eval2, v_proof, orch_recheck and goldfish_review_report.md) nor step 3(a) (new IDs, sealed mapping, analyst allowlist) covers it.
*   **Rationale:** This does not contest the settled deferral of re-blinding to v4. It is new evidence that the v4 re-blinding item, as written, would miss a leak. The file that leaks is the pre-registration artifact, the one whose sha256 the user records and publishes before submission (W7 RESULTS §9 item 2; campaign_v3.json user_checklist). For the hash to be checkable, the file has to be shared. campaign_v3.json itself says the KATs are 'sealed (referee only)' and W7 §1 says 'which ID is which key is referee material'. Yet the file reveals the full target mapping by key order. If v4 is generated by the same s3_oc.py / s7_campaign_json.py, campaign_v4.json will leak the new mapping in the same way, even with fresh IDs and a separate analyst. The 'blind' goal (§0.1 line 23) would fail without anyone noticing. Related: line 6 and line 393 say the analyst gets only analyst_view.json and the shot files. But W7 §8 shows analyze() also opens prereg_rule_s.json, rule_s.py and decoder.py, so the allowlist really includes public code and registration files, and those must also be free of key-ordered content.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Confirmed: campaign_v3.json operating_characteristic.fixed_N[*].p_by_key lists keys in file-ID order ([키 순서 생략]).
*   ***Proposed Edit:*** §7.2 item 9 adds campaign_v3.json and w7_campaign/out/s3_oc.json and the same-generator risk; allowlist defined as data + hash-pinned public code; v4 item (a) requires key-sorted or aggregated registration output and an automated leak scan.

### [Issue design-4-1] [`design`] - Severity: Major
*   **Affected Scope:** Lines 4, 108, 114, 271, 352-362, 412, 417 (REPORT_M4_재설계.md, round-4 line numbers) (Status / §1 summary / §5.4 / §6.4 / §7.3 step 3)
*   **Discrepancy Description:** The headline credibility rests on 'independent verifier V-eval2' (line 4, 108), a proof '별도 검토자가 확인했다' (line 114) and 'V-proof ... PROVED' (line 271), and the step-3 pass criterion again relies on an '독립 검증자' (line 412). The report never says what these verifiers are. The only hint is line 417 ('에이전트 5개'). A fresh reader cannot tell that W6a (author), V-proof (proof reviewer) and V-eval2 (final judge) appear to be agent sessions run by the same orchestrator, which line 35 identifies as Claude. The report also records no human or external review of THEOREM.md or of the verdict.
*   **Rationale:** Under the Heilmeier core principle, an unfamiliar engineer must be able to judge risks. 'Independent' here means code-level separation, which V-eval2 §1 documents. It does not mean model- or organization-level independence, so common-mode errors are possible: shared readings of SPEC/THEOREM and shared noise semantics. V-eval2 §1 and §10 already disclose shared code paths (V-eval vlib.DM for the exact laws, W2 decode_batch, identical SPEC noise semantics for G). The nature of the reviewers is the missing piece. The F verdict depends entirely on the analytic part, since V-eval2 §7.2 says Monte Carlo cannot show 1e-7, so the reviewer's nature matters for the central claim.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. All W/V tracks and the Goldfish reviewers are agent sessions of the same model under one orchestrator; no human review of THEOREM.md.
*   ***Proposed Edit:*** §0.4 '검증의 성격' paragraph; §7.2 item 14; §7.3 step 5 (recommended human/external review of THEOREM §1–§4).

### [Issue design-4-2] [`design`] - Severity: Major
*   **Affected Scope:** Lines 380, 413, 257 (REPORT_M4_재설계.md, round-4 line numbers) (§7.2 item 3 / §7.3 step 4)
*   **Discrepancy Description:** The main validity risk for a hardware result is that the hardware law may fall outside class (i)/(ii) (item 3). The plan has no empirical check for this risk. The only related gate is step 4: '실제 장치 보정값으로 법칙, 여유 ... 다시 계산 ... 모든 키의 여유 > 0'. Step 4 computes margins in the same SPEC-type simulator. That simulator, per line 74, has no crosstalk, leakage, coherent errors, drift or Stark phases, which are exactly the mechanisms THEOREM §7 item 1 names as producing another f-maximizer. In that model, margins stay positive up to K-median x3 (V-proof §4: x3 +0.00021, x4 -0.00033). The protocol already STOPs from x1.5 (W7 §6). So the margin half of the step-4 criterion can never bind before its STOP half does, and it adds no protection against the risk in item 3.
*   **Rationale:** Unmitigated risk combined with a misleading mitigation: a reader may believe step 4 addresses item 3. Cheap partial mitigations exist and are not mentioned. (1) KAT PASS certifies k only if all nine pair tests (k,i) reject H0: E[f_k - f_i] <= 0 (THEOREM §0 decision rule, Theorem 1). A PASS is therefore hardware evidence, at level alpha1, that class (ii) holds for the key-2 and key-3 circuits, which are op-identical to the targets for keys 2 and 3 (line 284). THEOREM §7 item 1 lists 'KAT 데이터에서 여유 추정' as a countermeasure, but neither campaign v3 nor §7.3 uses or reports it. (2) No key-free control is run on hardware. CALA/CALB are near-deterministic canaries and are not a rule-S null.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. Step-4 margins are model-only; KAT PASS gives class (ii) evidence only for the two KAT circuits; no key-free hardware control.
*   ***Proposed Edit:*** §7.2 item 3 extended; §7.3 step 4 criterion reworded as model-only; v4 item (k) key-free control PUB with pass criterion.

### [Issue zoom_out-4-1] [`zoom_out`] - Severity: Major
*   **Affected Scope:** Lines 122-126, 410-412 (REPORT_M4_재설계.md, round-4 line numbers) (§1 하드웨어 설계 권고; §7.3 steps 2-3)
*   **Discrepancy Description:** The report recommends H-direct and calls a fixed-N campaign the '단순한 선택지'. It still leaves fixed vs adaptive open (step 2), and it scopes the mandatory v4 work (a)-(j) and the 4-8 h estimate as amendments to the L-direct adaptive v3. The report's own numbers show that H-direct with fixed N = 8,192 matches or beats the L-direct adaptive campaign in every simulated scenario, at lower worst-case cost. Under that option much of the adaptive machinery is not needed. The other option the report offers, 'H-direct + adaptive', has no supporting artefacts, and creating them is not listed in (a)-(j).
*   **Rationale:** Evidence. H-direct fixed N, 2,000 trials/key (W7 RESULTS §12; W6a RESULTS §5.3): P(all 10) = 1.000 at <= 8,192 for K-median, K-layered, K-slow, K-mcm5 and x1.5, and 0 at x2. L-direct adaptive v3 (W7 §6): K-layered 0.9978, x1.5/x2/x2.5 = 0 (STOP). Budget: the H-direct fixed path costs 49.0 s base / 198.3 s pessimistic per-PUB (w7_campaign/out/s5_hdirect.json budget_fixed_N['8192']). It only breaks 480 s above about 3.27 ms/shot, which is about 2.5x R5's worst recorded 1.28 ms. The L-direct adaptive worst path is 188.6 s with a threshold of 0.821 ms. So under fixed-N H-direct the following become unnecessary: A', the eta-hat->N_T power-law table with sd interpolation (and with it W2 in the hardware decision path), the N_T cap set by the budget guard, Job C, and item (d) A-B gap. Probes P1-P3 (8,692 shots, about 8.7 s, about 18 % of a 49 s run) become optional. In the other direction, W7 RESULTS §11 item 10 says 'H-direct 대안(§12)은 고정 N만 평가했다(η̂ 표 없음)', and s5_hdirect.py computes only fixed-N power and budget. Choosing H-direct adaptive would therefore need a new eta-hat->N_T table, a protocol OC simulation and a per-N_T max_execution_time table. None of these is in (a)-(j) or the time estimate. This is not a re-raise of the settled point that (a)-(j) are deferred to v4. The settled point covers whether the work is done. This finding is about which work each offered option actually needs.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. H-direct + fixed N dominates in the simulated scenarios at lower worst-case cost.
*   ***Proposed Edit:*** §1 states the default (H-direct + fixed N = 8,192) with H-direct-specific cost 49.0 s / 198.3 s from s5_hdirect.json; §7.3 step 2 options [가]/[나]/[다]; step 3 items tagged 공통 / 적응형만 / H-direct만, per-option time estimates and a failure branch.

### [Issue codebase_details-4-2] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 117, 388 (REPORT_M4_재설계.md, round-4 line numbers) (§1 QPU budget row vs §7.2 item 7)
*   **Discrepancy Description:** The two sections give different ranges for what the earlier jobs cost under the model. §1 says '465 s + 20–104 s'. §7.2 item 7 says 'A'까지 32.3–103.7 s', giving '총 약 500–660 s'. With N_T = 32,768 reached directly from A (no A'), the total is 465 + 20.1 = 485 s. That is below the stated lower end of about 500 s, though still above 480 s. §7.2 item 7 also calls the probes 'a small probe job (8,692 shots)'. They are three jobs, P1–P3 (100 + 8,192 + 400 shots).
*   **Rationale:** W7 RESULTS §5 table: 'A 뒤 STOP' costs 20.1 s and 'A' 뒤 STOP' costs 32.3 / 103.7 s. campaign_v3.json max_execution_time_s_job_B_by_N_T gives 32768 → 465.0 s. The rule_NT thresholds allow N_T = 32,768 without A' when η̂ ∈ [0.0450, 0.0507). The jobs are listed in campaign_v3.json protocol.jobs P1/P2/P3. The conclusion (over 480 s) does not change, but the numbers do not agree.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-4-3] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 126, 414 (REPORT_M4_재설계.md, round-4 line numbers) (§1 H-direct simple option; §7.3 step 5 QPU cost)
*   **Discrepancy Description:** For an H-direct fixed N = 8,192 campaign the report quotes 'R5 모형에서 53.8 s (비관 PUB마다 205.5 s)' and 'about 54 s'. These are W7's numbers for the L-direct path A → B(8,192), computed with L-direct circuit lengths of 61–63 µs (pessimistic 104–106 µs). H-direct circuits are 41.9–42.7 µs, so the R5-model cost is lower, roughly 51 s. The 3.27 / 3.00 ms per-shot thresholds do not depend on circuit length and are correct.
*   **Rationale:** W7 RESULTS §5 table and §1 (durations come from the delivered L-direct files). W7 RESULTS §12 gives H-direct at N = 4,096 as 34.6 / 72.6 / 74.5 / 169.5 s, against 38.5 / 76.5 / 80.8 / 175.8 s for L-direct. W6b §8 gives H-direct lengths of 41.89–42.72 µs. The text attributes an L-direct-length figure to H-direct without saying so.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. The fixed-N cost used an L-direct proxy.
*   ***Proposed Edit:*** §1 and step 6 use s5_hdirect.json budget_fixed_N['8192'] (135,668 shots, 49.0 s / 198.3 s); thresholds recomputed as estimates (~3.5 / ~3.2 ms).

### [Issue codebase_details-4-4] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 79 (REPORT_M4_재설계.md, round-4 line numbers) (§0.3 noise-model semantics)
*   **Discrepancy Description:** The sentence 'applying t_meas relaxation to the measured qubit lowers η* by about 0.002 (V-eval §3.3)' does not say which design was measured. V-eval §3.3 measured this sensitivity on H-direct, the first-iteration recommended design. The design judged in this report is L-direct, which has about half the η* of H-direct.
*   **Rationale:** verification/v_eval/VERIFICATION.md §3.3 is in the section about the recommended design T01–T10, which is H-direct (§3.2 table). This section of the report sets out the noise semantics behind the L-direct verdict, so a reader will assume the 0.002 applies to L-direct.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §0.3 notes the −0.002 sensitivity was measured on H-direct.

### [Issue codebase_details-4-5] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 207 (REPORT_M4_재설계.md, round-4 line numbers) (§4 interpretation decisions (provenance))
*   **Discrepancy Description:** The report says decisions 5–6 'were recorded at the 2nd verdict'. MILESTONE.md says the table holding decisions 5, 6 and 7 was added 'after report review round 2'. Decision 5 (G baseline = rule S applied to the W6b dmsim law) does not appear in the 2nd-verdict record. Only decision 6 (A–F → A–G) does.
*   **Rationale:** In MILESTONE.md, lines 40–55 hold the 2nd-verdict record: line 52 is decision 6, and decision 5 is absent. Lines 57–59 say: '결정 보완 (자동승인, 2026-12-07, 보고서 검토 2라운드 뒤) … 위 "결정" 절의 4개에 3개(5, 6, 7)를 더해'. These decisions still await user confirmation (§7.3 step 1), so when each was recorded matters for judging how post hoc it was.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §4 provenance: 6 at the 2nd verdict, 5 after review round 2, 7 after round 3.

### [Issue comprehension-4-10] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 410 (REPORT_M4_재설계.md, round-4 line numbers) (§7.3 step 1 (Heilmeier: Cost))
*   **Discrepancy Description:** Step 1 gives the cost as '검토 시간만' (review time only), but it also asks the user to decide whether to appoint a separate analyst. Per §7.2 item 9 that is the only way the campaign is actually blind. The headcount and effort for that person (setup, running analyze, publishing the commitment, timing per job) are not estimated anywhere.
*   **Rationale:** The Heilmeier standard asks for cost in resources and headcount. The blind objective (line 23) depends on a second person whose cost is not stated, so the user cannot weigh 'blind' against 'pre-registered, non-blind'.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Step 1 cost includes the analyst's time and duties.

### [Issue comprehension-4-2] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 115-117, 126 (REPORT_M4_재설계.md, round-4 line numbers) (§1 요약)
*   **Discrepancy Description:** The summary relies on terms that are defined only later, in §6.3, and are missing from the §0.3 glossary: Job A / A' / B, 탐침 (probe), 예산 가드 (budget guard), max_execution_time, STOP, 카나리아 (first used at line 133), the η̂->N_T table, and the path notation 'A -> B(8,192)'. Line 126 has no forward pointer to §6.3.
*   **Rationale:** A first-time reader of §1 cannot follow the budget-risk cell (line 117) or the cost claim for the H-direct 'simple option' (line 126) until §6.3. These are the cells that support the hardware recommendation. The glossary already has rows for KAT and PUB/sub-job, so leaving these out is inconsistent.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-4-3] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 58, 123, 264 (REPORT_M4_재설계.md, round-4 line numbers) (§0.3 여유, §1 하드웨어 설계 권고, §5.3)
*   **Discrepancy Description:** Line 123 gives 'normalized margin' values (0.050 vs 0.0235), and line 264 refers to W6a's table as normalized. The report never says what the margin is normalized by. The glossary (line 58) also says 'all margins in this report are unnormalized', which line 123 contradicts.
*   **Rationale:** W6a RESULTS §5.2 defines normalized margin as margin / statistic range. Without that, a reader cannot see why the unnormalized ratio (0.103/0.0394 ≈ 2.6) differs from the normalized one (≈ 2.1), or which one supports 'H-direct margins are larger in every setting'.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Glossary defines normalised margin (margin / statistic range) and says margins are unnormalised unless stated.

### [Issue comprehension-4-4] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 126, 414 (REPORT_M4_재설계.md, round-4 line numbers) (§1 단순한 선택지, §7.3 step 5)
*   **Discrepancy Description:** The H-direct fixed-N=8,192 cost (53.8 s; pessimistic per-PUB 205.5 s; '약 54 s' at line 414) is the L-direct 'A -> B(8,192)' row from W7 §5 and V-eval2 §6. That row uses L-direct circuit lengths of 61.2-62.5 µs (pessimistic 104-106 µs). H-direct circuits run 41.9-42.7 µs. No evidence file computes the H-direct cost at N=8,192; W7 §12 gives H-direct only at N=4,096 (34.6 / 72.6 / 74.5 / 169.5 s).
*   **Rationale:** The number is conservative, an upper bound, so the budget conclusion holds. But it is presented as the H-direct cost under the R5 model, and a reader checking it against the sources will not find it. (The per-shot thresholds of 3.27 / 3.00 ms do not depend on circuit length, so they are correct as stated.)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-4-5] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 207 (REPORT_M4_재설계.md, round-4 line numbers) (§4 해석 결정)
*   **Discrepancy Description:** The report says decisions 5-6 were 'recorded at the 2nd verdict' (5–6은 2차 판정 때 ... 기록했다). In MILESTONE.md, the 2차 판정 record has the decision-6 content (the A–F typo) and the decision-3 note on D. Decision 5 (the G reference value moved from W4 rule R to rule S) first appears in '결정 보완 (… 보고서 검토 2라운드 뒤)'.
*   **Rationale:** These decisions are auto-approved and are part of the milestone verdict, so the audit trail should match the normative file exactly. A reader checking MILESTONE.md will find decision 5 missing from the 2차 판정 record.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-4-6] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 130, 139, 141, 203, 395 (REPORT_M4_재설계.md, round-4 line numbers) (§1, §2, §4, §7.2 item 10)
*   **Discrepancy Description:** The glossary (line 55) carefully separates η(균일), η* and η̂, but several statements use a bare 'η': R1's 'η ≤ 0.0144', the surrogate's 'η 최소 0.0019', V-eval's 'η가 3.4σ 낮았고', and 'η가 약 26 % 떨어져도'.
*   **Rationale:** The three definitions differ by up to about 0.007 at K-median (e.g. L-direct η(균일) min 0.090 vs η* min 0.0864). The reader cannot tell which one each threshold or comparison uses. For line 395, the N∝η⁻² scaling is applied to KAT η̂, which matters for the drift argument.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Bare η replaced by R1's η / η(균일) / η* where the source is clear.

### [Issue comprehension-4-7] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 141, 270, 399, 402, 412 (REPORT_M4_재설계.md, round-4 line numbers) (§2, §5.4, §7.2 item 13, §7.3)
*   **Discrepancy Description:** Several project-specific terms are used without definition or a nearby pointer: 'G_MIN' (line 141; the reader has to connect it to the 0.001·N term at line 182); '언제나형' (anytime-valid / sup over n, line 270); 'KAT 파이프라인 오류 목록(E1–E7)' (line 399); 'measure_2' (lines 402 and 412(j); an IBM measurement instruction that the K-slow setting assumes is not used).
*   **Rationale:** Each one is defined only in a source file (W2 §2, W6a §1, W7 §7, SPEC §6). A fresh reader cannot judge, for example, what an untested 'measure_2 변환 경로' risks without knowing what measure_2 is.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Glossary rows for G_MIN, 언제나형, measure_2, E1–E7.

### [Issue comprehension-4-8] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 60, 115, 359, 366 (REPORT_M4_재설계.md, round-4 line numbers) (§0.3 N_S, §1, §6.4 D, §6.5)
*   **Discrepancy Description:** The glossary defines N_S = 5,120, but the term is never used again. §6.5 checks N = 5,120 without saying it is N_S. Meanwhile criterion D is judged at N = 6,144 (lines 115, 359), and the report never says why 6,144.
*   **Rationale:** V-eval2 §0 explains that 6,144 is the smallest N_T the registered protocol picks at K-median. Without that, a reader may wonder why W6a's own recommendation (5,120, minimum P 0.9979) was not the D test point, or whether 6,144 was picked after seeing results.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Glossary explains why D is judged at N = 6,144; §6.5 marks N = 5,120 as N_S.

### [Issue comprehension-4-9] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 352 (REPORT_M4_재설계.md, round-4 line numbers) (§6.4 V-eval2)
*   **Discrepancy Description:** The list of components V-eval2 rebuilt leaves out that η̂ came from the producers' W2 decode_batch (V-eval2 §1 table: 'η̂ | W2 decode_batch'). η̂ drives N_T in the protocol-level D figure (P(all 10) = 1.0000) and the |Δη| figure for G.
*   **Rationale:** The report leans on V-eval2 being independent (line 4, §1). The per-key fixed-N D result does not depend on η̂, but the protocol-level D result and the G η comparison partly reuse producer code. A reader should know which numbers are fully independent.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.4 intro notes η̂ came from W2 decode_batch.

### [Issue design-4-3] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 117, 388 (REPORT_M4_재설계.md, round-4 line numbers) (§1 QPU 예산 / §7.2 item 7)
*   **Discrepancy Description:** The two descriptions of how far max_execution_time lets spending go past 480 s disagree with each other and understate the problem. Line 117 says prior-job usage is '20–104 s' and that only N_T >= 32,768 breaches. Line 388 says 'A'까지 32.3–103.7 s' and gives a total of '약 500–660 s'. N_T = 32,768 or 40,960 can be reached straight from Job A without A' (W7 §2 gate rule; K-layered P(A') is only 0.351, W7 §6), so the lower end is 465 + 20.1 = 485 s. Under the report's own 'prior jobs spend to their caps' scenario (P1–A' total 156 s), smaller N_T also breach: campaign_v3.json lines 1022-1033 give B caps of 331 s (20,480) and 376 s (24,576), so 331+156 = 487 s and 376+156 = 532 s.
*   **Rationale:** These numbers describe the current exposure that the deferred fix (c) must cover. The fix itself is settled; this finding is only about whether the current description is accurate. The internal inconsistency (20 vs 32.3 s) will confuse a re-implementer checking the arithmetic.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.2 item 7: one consistent statement (model-cost prior jobs: N_T ≥ 32,768, 485–658 s; caps: N_T ≥ 20,480, 487–710 s) citing the campaign_v3.json fields; §1 cell shortened.

### [Issue design-4-4] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 37-61, 115-117, 126, 133 (REPORT_M4_재설계.md, round-4 line numbers) (§0.3 glossary / §1 summary)
*   **Discrepancy Description:** The §1 summary uses many campaign terms that are defined only later in §6.3 (lines 317-335) and are missing from the §0.3 glossary: STOP, Job A / Job B / A', 탐침 (P1–P3), 예산 가드, max_execution_time, 'A → B(8,192)' 경로, 비트 패턴 카나리아, 순서 가드, KAT verdicts (PASS / SWAP_ALARM). Line 126, for example, says '적응형 절차(A', η̂→N_T 표, 큰 N_T)' without any prior definition.
*   **Rationale:** The Heilmeier core principle requires that a reader unfamiliar with the project can follow the summary without ambiguity. A reader of §1 cannot interpret the budget and procedure claims without first reading §6.3.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Glossary row '캠페인 용어' (probes, Job A/A'/B/C, path notation, STOP, budget guard, max_execution_time, canary).

### [Issue design-4-5] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 125-126, 411-412, 414 (REPORT_M4_재설계.md, round-4 line numbers) (§1 하드웨어 설계 권고 / §7.3 steps 2-3, 5)
*   **Discrepancy Description:** Step 2 lets the user pick H-direct with either a fixed-N or an adaptive campaign. Step 3's v4 list, however, has only one H-direct-specific item, (h) the compiler and library. Three H-direct-specific protocol artifacts are missing. (1) There is no eta-hat to N_T table for H-direct: W7 RESULTS §11 item 10 says 'H-direct 대안은 고정 N만 평가했다(η̂ 표 없음)', and W6a §9 item 9 says the power law was fitted only to L-direct scenarios. (2) There is no pre-registered fixed-N gate rule (what Job A KAT outcomes mean when N is fixed). (3) There is no H-direct budget or max_execution_time computed with H-direct circuit durations. The H-direct costs in §1 and step 5 (53.8 s, 3.27 ms, about 54 s) reuse the L-direct 'A → B(8,192)' path with 61-63 µs circuits, whereas H-direct runs 41.9-42.7 µs (W7 §12 has an H-direct-specific figure only at N = 4,096).
*   **Rationale:** H-direct is the recommended primary hardware design, and the step-3 cost and timeline (4-8 h) are built on the (a)-(j) list. The list under-scopes the H-direct path, particularly the adaptive option, which has no table at all. The reused L-direct costs are conservative but are not labelled as proxies.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Step 2 option [다] lists the missing H-direct adaptive artefacts; step 3 tags them.

### [Issue design-4-6] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 412 (REPORT_M4_재설계.md, round-4 line numbers) (§7.3 step 3 cost/timeline)
*   **Discrepancy Description:** The step-3 estimate ('약 4–8시간(2차 반복이 약 3.8시간)') is a single range anchored to iteration 2. It has no per-item breakdown and no branch for the case where the independent verification fails. Step 3 covers ten work items (a)-(j), a full A-G re-verification and a prereg v3 re-registration. If H-direct is chosen it also needs a new table-keyed library, including R-variant a3 blocks, which W1c found for only 6 of 24 T5 placements within its 20-minute caps (W1c RESULTS line 12).
*   **Rationale:** For the Heilmeier Cost and Timeline questions, the project's own history shows verification can fail: iteration 1 was NOT REACHED and needed a full second iteration (§4). The step-3 scope is larger than iteration 2's five-agent workflow, so the upper bound of 8 h has no stated basis.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Per-option estimates and a failure branch in step 3.

### [Issue zoom_out-4-2] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 125, 412 (REPORT_M4_재설계.md, round-4 line numbers) (§1 대가; §7.3 step 3 item (h))
*   **Discrepancy Description:** The report says a new 'R-변형 a-단계용 치환표 열쇠 컴파일러와 라이브러리' must be built for H-direct. Existing components already cover nearly all of it, and the H-direct a-stages do not depend on Q at all.
*   **Rationale:** w6_ldirect/compile_strict.py is generic: compile_public(p,a,b,G,Q), with a library keyed by translation table and pinned by sha256 and built by s0_build_lib.py. W1c already holds 394 verified R-variant block JSONs with a 'domain' field (w1c_reachable/RESULTS.md, file list). SPEC §8 says the a-stage domain D_k is 'fixed by the public point G and the stage order (no d involved)'. V-eval2 §2 confirms that the a-stage tables are identical for all 10 Q, and that the 8 library lookups split into G 4 and Q 4. So for H-direct, only the b-stages touch Q, and those are the same L-direct b-stage path that already passed criterion A. Calling this a new compiler overstates the cost of the recommended design.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. The H-direct a-stages do not depend on Q; re-indexing existing blocks is small work.
*   ***Proposed Edit:*** §1 '대가' bullet and step 3(h) say so.

### [Issue zoom_out-4-3] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 126, 414 (REPORT_M4_재설계.md, round-4 line numbers) (§1 단순한 선택지; §7.3 step 5)
*   **Discrepancy Description:** The H-direct fixed-N budget is quoted with an L-direct proxy: 'A → B(8,192)' at 143,860 shots, 53.8 s / 205.5 s, and thresholds of 3.27 / 3.00 ms. W7 has H-direct-specific figures, which the report neither cites nor labels the proxy against.
*   **Rationale:** w7_campaign/out/s5_hdirect.json budget_fixed_N['8192'] gives 135,668 shots and 49.0 / 87.0 / 103.3 / 198.3 s. Those figures use H-direct durations (42.7 µs base, 86.2 µs pessimistic) and Job A KAT x 4,096 (s5_hdirect.py lines 73-89). The report's figure is conservative, but it assumes a different Job A size and L-direct circuit lengths without saying so.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-4-4] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 117, 388 (REPORT_M4_재설계.md, round-4 line numbers) (§1 QPU 예산; §7.2 item 7)
*   **Discrepancy Description:** The two statements of prior-job spend disagree. Line 117 gives '465 s + 20–104 s'. Line 388 gives 'A'까지 32.3–103.7 s', which yields '총 약 500–660 s'.
*   **Rationale:** N_T = 32,768 can be chosen directly from Job A without A' when eta-hat is in [0.0450, 0.0605) (W7 RESULTS §2 thresholds). In K-layered this is the common case (P(A') = 0.351, 32,768 chosen 67 %). The prior spend is then the 'A 뒤 STOP' path, 20.1 s (W7 §5), so the lower total is about 485 s, not 500 s.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue zoom_out-4-5] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 117 (REPORT_M4_재설계.md, round-4 line numbers) (§1 요약 표, QPU 예산 row)
*   **Discrepancy Description:** The summary row for criterion E carries job-level max_execution_time arithmetic (554 s; 465 s + 20–104 s; 710 s), the per-shot threshold and the R5 provenance, all in one cell. This is detail that §7.2 item 7 already covers.
*   **Rationale:** Zoom-out standard §3 (altitude control): the executive summary should give the verdict and the key risk, not a per-job breakdown. The risk itself must stay visible. The arithmetic does not need to be in the summary.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 QPU cell reduced; details live in §7.2 item 7.

## Round 5

- Findings: 20 (Blocker 0, Major 8, Nit 12). Reviewers not run: none.
- Clean round: No (8 Major before fixes). All findings resolved by PROPOSE FIX. Round 5 is the cap; these fixes were not re-reviewed.

### [Issue codebase_details-5-1] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 6, 52, 398, 417 (REPORT_M4_재설계.md, round-5 line numbers) (Status header; §0.3 glossary (실행자/분석자/심판); §7.2 item 9; §7.3 step 1)
*   **Discrepancy Description:** The blinding procedure's analyst allow-list is internally inconsistent and too short to run the analyst tool. Lines 6 and 52 still say the analyst gets only analyst_view.json and the shot files. Line 398 adds only prereg_rule_s.json, rule_s.py and decoder.py. Line 417 asks the analyst to run analyze, which lives in w7_campaign/user_tools/campaign_tools.py, and that file needs more than any of these lists. Its import chain is: campaign_tools.py line 35 imports w7lib; w7lib.py lines 37-39 import rule_s, decoder and dmsim; dmsim.py line 24 imports r1lib; w7lib.py line 90 calls _w6a_table() at import time, which opens w6_rigorous/out/s7_recommend.json (line 47). w7lib.py line 24 also hardcodes an absolute ROOT path for all track directories, and the frozen, hash-pinned rule_s.py line 44 hardcodes an absolute W2 path. The minimal analyst environment is therefore campaign_tools.py, w7lib.py, rule_s.py, prereg, decoder.py, dmsim.py, r1lib.py, s7_recommend.json, numpy/scipy, and either the same absolute directory layout or a manual sys.path setup. The report states none of this.
*   **Rationale:** The report says blinding holds only if a separate analyst receives only allow-listed files (line 398), and step 1 asks the user to decide whether to appoint one. A separate analyst on another machine who receives the listed files cannot run analyze: the import fails, or the hardcoded paths do not exist. The operator would then have to add files ad hoc. Those added files would also be outside the v4 step-3(a) automated leak scan, which covers 'analyst and public files'. campaign_tools.py, w7lib.py and r1lib.py are not hash-pinned (§6.3 line 320; HASHES_2026-12-07.sha256 lists dmsim.py but not r1lib.py), so they are also not 'hash-pinned public code' as line 398 requires. Round 4 fixed only line 398 (goldfish_review_report.md line 1336). Lines 6 and 52 were left as they were, and the import-time dependencies were not covered.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-5-3); three inconsistent allowlist statements unified.
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-5-2] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 320, 332-336, 419 (item b) (REPORT_M4_재설계.md, round-5 line numbers) (§6.3 W7 campaign v3 (normative sources, N_T rule); §7.3 step 3(b))
*   **Discrepancy Description:** The report names campaign_v3.json and w7lib.py as the normative N_T rule and points to campaign_v3.json protocol.rule_NT.sd_interpolation for the sd interpolation (line 334). The code does not read those values from campaign_v3.json. At import, w7lib.py lines 84-90 load the power-law exponent and prefactor and the 8 (eta, sd) interpolation points from w6_rigorous/out/s7_recommend.json. rule_NT (lines 93-110) uses those module constants. s7_recommend.json is not hash-pinned in campaign_v3.json: grep finds only the string 'W6a s7_recommend.py (pre-registered there)' at line 265. It is not in HASHES_2026-12-07.sha256 either. The values agree today (s7_recommend.json lines 535-608 match campaign_v3.json lines 282-306). Even so, the tool's decision function depends on an unpinned W6a output file.
*   **Rationale:** Step 3(b) asks only that the w7lib.py and user-tool hashes be pinned in the v4 registration. Under the report's own pass criterion, pinning those two files does not fix the N_T decision. If s7_recommend.json is regenerated or edited (it sits in a track out/ directory that run_all_v2.sh rewrites), the N_T chosen for a hardware run changes, while the published registration file still shows the old constants. This affects options [나] and [다] in step 2, where N_T is a pre-registered decision taken from KAT data.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. w7lib reads the rule_NT constants from the unpinned w6_rigorous/out/s7_recommend.json.
*   ***Proposed Edit:*** §6.3 notes it; s7_recommend.json sha256 added to HASHES_2026-12-07.sha256; step 3(b) requires pinning or reading constants from the registration with a load-time hash check.

### [Issue codebase_details-5-3] [`codebase_details`] - Severity: Major
*   **Affected Scope:** Lines 129-130, 422 (step 6 [가]) (REPORT_M4_재설계.md, round-5 line numbers) (§1 하드웨어 설계 권고 (H-direct + 고정 N); §7.3 step 6)
*   **Discrepancy Description:** The recommended default's cost (135,668 shots, 49.0 s base, 198.3 s pessimistic per-PUB, about 3.5/3.2 ms per-shot thresholds, '[가] 약 49 s') comes from w7_campaign/s5_hdirect.py. That script's job structure is never stated in the report. Lines 84-86 shrink Job A's KATs to 2 x 4,096 ('W5 N_A'); calibration stays at CALA/CALB x 8,192; B is 12 x 8,192 + 2 x 2,048; there is one H-direct duration of 42.7 µs, and the pessimistic duration is 86.2 µs, not the 104-106 µs given in §0.3 line 86. The robustness claim on line 129 ('×1.5 ... N ≤ 8,192에서 P(10개 모두) 1.000') is the targets-only fixed-N evaluation, with no KAT gate. With the 4,096-shot KATs this budget assumes, the ×1.5 per-key P(cert) for KAT key 2 is only 0.867 (key 3: 0.995), from w7_campaign/out/s5_hdirect.json, K-median-x1.5 at N=4096. Both KATs would PASS in only about 86 % of runs.
*   **Rationale:** Fixed N is recommended over L-direct adaptive mainly because fixed N covers ×1.5 at P=1.000, where the adaptive design always stops (§1 line 129). The quoted cost, however, belongs to a plan whose KAT stage is too short at ×1.5. If the yet-undefined fixed-N gate (step 3(h)) requires KAT PASS, about 14 % of ×1.5 runs stop before Job B. If the KATs are run at 8,192 shots to avoid this, the plan has about 143,860 shots and costs about 51 s, not 49.0 s. A reader rebuilding the plan from §6.3's Job A (KAT 2 x 8,192) cannot reproduce 135,668 shots. Round 4 swapped in the s5_hdirect.json number but did not disclose these assumptions or the conflict with the ×1.5 claim.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-5-2); job composition and durations were missing.
*   ***Proposed Edit:*** §1 states the s5_hdirect.py composition (probes 8,692; A = KAT 2×4,096 + CAL 2×8,192; B = 12×8,192 + 2×2,048; 42.7 / 86.2 µs) and 5 s-overhead thresholds.

### [Issue comprehension-5-1] [`comprehension`] - Severity: Major
*   **Affected Scope:** Lines 129-130 (also 418 option [가], 422 QPU '[가] 약 49 s') (REPORT_M4_재설계.md, round-5 line numbers) (§1 하드웨어 설계 권고 (H-direct + 고정 N))
*   **Discrepancy Description:** The cost and success figures given for the recommended default (H-direct, fixed N_T = 8,192) come from two different plans, and neither plan is described in the report. (1) The cost '135,668샷에 49.0 s' comes from s5_hdirect.py, whose Job A runs the KATs at 4,096 shots each instead of 8,192 (lines 85-86: 'Job A: KATs x 4,096 (W5 N_A)'), so Job A = 2 x 4,096 + CAL 2 x 8,192 = 24,576. The report gives no Job A composition for this plan. A reader who uses the §6.3 table (Job A = 32,768) gets 8,692 + 32,768 + 102,400 = 143,860 shots, not 135,668. (2) The success claim '×1.5 ... N ≤ 8,192에서 P(10개 모두) 1.000' comes from fixed-N tables over the targets only, with no KAT gate. Yet the costed plan includes a KAT gate at 4,096 shots, and its pass rule is not defined (it is listed as v4 item (h)). Under ×1.5, H-direct's worst-key N90 is 4,371 and P(all 10) at 4,096 is 0.518 (W6a RESULTS §5.3), so a 4,096-shot KAT gate cannot be assumed to pass every time. The plan-level success at ×1.5 is therefore unknown, but the report presents it as 1.000. It then compares this with the end-to-end result for L-direct ('L-direct 적응형 캠페인은 ×1.5에서 매번 STOP한다'), so the two sides are not measured the same way.
*   **Rationale:** This paragraph is the main evidence for the recommended hardware design. A fresh reader cannot reproduce the 135,668-shot / 49.0 s figure from the report, and will read the 1.000 at ×1.5 as the success probability of the whole recommended plan. Evidence: w7_campaign/s5_hdirect.py lines 83-89 (Job A KAT shots overridden to 4,096); w7_campaign/out/s5_hdirect.json budget_fixed_N['8192'] = 135,668 shots / 49.04 s; w7_campaign/RESULTS.md §12 (tables are fixed N, 2,000 trials per key, targets only); w6_rigorous/RESULTS.md §5.3 (H-direct ×1.5: N90 4,371, P(all10)@4,096 = 0.518). This is separate from the settled 'H-direct has not reached M4R' item: the problem here is that the report's own numbers for the plan are mislabelled and cannot be reconstructed.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid (same as design-5-2).
*   ***Proposed Edit:*** Same edit.

### [Issue design-5-1] [`design`] - Severity: Major
*   **Affected Scope:** Lines 422 (with 52, 56) (REPORT_M4_재설계.md, round-5 line numbers) (§7.3 step 6 — final exam / Heilmeier Metrics)
*   **Discrepancy Description:** The final hardware exam says '표적 10개 모두 인증, 무효 없음 = 성공' (all 10 targets certified, nothing invalidated = success). But §0.3 (line 56) defines 인증 as the rule declaring a key, and a wrong declaration counts as a 거짓 인증 (false certification). Read literally, a run in which a target is certified to the wrong key counts as success. None of the pre-declared outcome categories (성공 / 부분 결과 / 결론 없음, i.e. success / partial result / inconclusive) covers a false certification that the referee finds on hardware. Yet that is the single outcome rule S exists to bound, and the only direct hardware evidence that the law lies outside classes (i)/(ii) (§7.2 item 3).
*   **Rationale:** The tool already separates the cases: w7_campaign/user_tools/campaign_tools.py lines 301-305 (referee_targets) emits CERTIFIED_CORRECT / FALSE_CERTIFICATION / NOT_CERTIFIED and counts n_false. The report's own exam does not use these categories, and the same cell forbids 'reanalysis outside the pre-registered rules'. So if a false certification occurs, there is no pre-registered way to report it, and a reader could legitimately call such a run a success.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. The final exam counted a wrong-key certification as success.
*   ***Proposed Edit:*** §7.3 step 6: success = referee CERTIFIED_CORRECT for all 10, n_false = 0, no invalidation; any false certification = reported failure (evidence of class violation or pipeline error); partial only without false certification.

### [Issue design-5-2] [`design`] - Severity: Major
*   **Affected Scope:** Lines 128-131, 418, 422 (REPORT_M4_재설계.md, round-5 line numbers) (§1 hardware recommendation; §7.3 steps 2 and 6)
*   **Discrepancy Description:** The recommended default [가] (H-direct, fixed N_T = 8,192) is justified mainly by robustness: P(all 10) = 1.000 at ×1.5, against L-direct's certain STOP. That figure covers Job B alone. The plan that is costed (135,668 shots, 49.0 s) also contains a Job A whose KATs run at only 4,096 shots: w7_campaign/s5_hdirect.py lines 85-86 ('Job A: KATs x 4,096 (W5 N_A)'), and 135,668 = 8,692 probe shots + 24,576 in Job A + 102,400 in Job B. At ×1.5 and N = 4,096, s5_hdirect.json gives P(cert) of 0.867 for key 2 and 0.995 for key 3. The only gate ever registered for 4,096-shot H-direct KATs is W5's (w5_campaign/RESULTS.md §5). That gate sends NOT_CERTIFIED to A' and otherwise STOPs. A' is neither in [가] nor in its cost. Under a 'both KATs PASS' gate, the end-to-end ×1.5 success is about 0.86, not 1.000. Also, the step-6 mid-term exam is written only for the adaptive path (it refers to A' and the N_T decision), so the recommended default has no mid-term exam. I am not re-raising the deferral of the fixed-N gate. The point is that the report's quantitative claim already assumes a gate that never blocks on NOT_CERTIFIED.
*   **Rationale:** Step 2 asks the user to choose among [가]/[나]/[다] on the basis of this comparison. L-direct's ×1.5 STOP is itself mostly a KAT-gate effect: A' KAT not certified in 79.7% of runs (W7 §6). So the comparison sets a gated campaign against an ungated single job. [가] probably still wins, but the stated margin is not what the costed plan delivers.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. The 1.000 figure is target-only without a KAT gate; the costed plan runs KATs at 4,096 (×1.5 key-2 P = 0.867, ≈86 % both PASS).
*   ***Proposed Edit:*** §1 labels the figure, states end-to-end success is not simulated, and requires v4 to raise KATs to 8,192 or register a non-blocking gate; step 3 (h) adds end-to-end OC simulation; step 6 adds a fixed-N mid-term exam.

### [Issue design-5-3] [`design`] - Severity: Major
*   **Affected Scope:** Lines 6, 398, 417 (REPORT_M4_재설계.md, round-5 line numbers) (§7.2 item 9 (analyst allowlist); §7.3 step 1)
*   **Discrepancy Description:** The report says blinding holds if the analyst receives only allowlisted files: analyst_view.json, the shot files, and the hash-pinned code prereg_rule_s.json, rule_s.py and decoder.py. Step 1 asks the user to decide whether a separate analyst will run `analyze` for each job. The current tool cannot run from that allowlist. campaign_tools.py line 35 imports w7lib at module level. w7lib.py lines 24-39 hard-code the author's absolute repo paths and put w6_ldirect (which contains referee_sealed/) and r1_qasm_audit on sys.path. It also imports dmsim at load time and defines SIM_TRUTH and sim_truth() (lines 53, 492), which derive the keys from noiseless simulation. In practice the analyst needs the repo tree, and the repo holds the key mappings.
*   **Rationale:** W7's isolation check (w7_campaign/RESULTS.md §8) only recorded files opened through builtins.open. Python module imports do not go through builtins.open, so the check never saw the code dependencies, and the allowlist in line 398 lists only opened data files plus three modules. Step 3(a) ('허용 목록 절차', the allowlist procedure) and 3(i) do not include making the analysis runnable in isolation. Without that work the step-1 option 'have a separate analyst' is not actually available, and blinding is part of the stated objective (line 23, '블라인드로').
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. analyze imports w7lib, which pulls dmsim, the w6_ldirect path and s7_recommend.json and contains absolute paths; W7's isolation check only traced builtins.open.
*   ***Proposed Edit:*** §7.2 item 9 states the real closure and that the current tool cannot run from the allowlist; header and glossary point to item 9; step 3(a) requires an analyst-only module with path arguments and an import/open closure audit as pass criterion.

### [Issue zoom_out-5-1] [`zoom_out`] - Severity: Major
*   **Affected Scope:** Lines 127-131, 418-419 (related: 120, 122, 388, 393) (REPORT_M4_재설계.md, round-5 line numbers) (§1 하드웨어 설계 권고; §7.3 steps 2-3)
*   **Discrepancy Description:** The hardware menu offers [가] H-direct fixed N, [나] L-direct adaptive (v3->v4) and [다] H-direct adaptive. It leaves out L-direct + fixed N, which pairs the only M4R-verified design with the simple protocol the report itself recommends. W7 already computed this option and the report never mentions it. In w7_campaign/out/s3_oc.json (fixed_N block, N = 16,384, 2,000 trials/key), P(all 10) is: K-median 1.0, K-layered 0.9975, K-good / K-slow / K-mcm3 / K-mcm5 1.0, x1.5 / x2 / x2.5 0.0. That is effectively the same as the registered adaptive protocol (W7 RESULTS §6: 1.0000, 0.9978, 1.0000 x4, 0 x3).
*   **Rationale:** The adaptive machinery buys no simulated coverage over a fixed 16,384: A', the η̂->N_T table with sd interpolation, the static and dynamic N_T caps, the A-B gap rule, Job C, and the per-N_T max_execution_time table. It only saves about 30 QPU s in K-median (W7 §5: 53.4 s mean vs 84.4 s for A->B(16,384)) against a 480 s limit, which is premature optimization. It is also the source of the budget fragility the report flags in line 122 and §7.2 item 7. The v3 worst path (569,844 shots) exceeds 480 s above 0.821 / 0.751 ms per shot, which is below R5's recorded 1.03-1.28 ms. A->B(16,384) (242,164 shots, W7 §5 table) exceeds it only above about 1.8-1.9 ms per shot (my arithmetic, same R5 model, 2 s overhead). The registered hard caps for P1+P2+P3+A+B(16,384) sum to 8+15+30+58+287 = 398 s <= 480 s (campaign_v3.json lines 1015-1033), so the overrun scenario in item 7 disappears. Compared with [가], this option needs no A/B reinterpretation, no new table-keyed compiler or library (item h), and no rule-S A-G re-verification of an unverified design. The accepted risk that the hardware design has not reached M4R would not arise. The trade-off is real and belongs to the user's step-2 decision: like [나], it does not cover x1.5, whereas H-direct at fixed 8,192 does (W7 §12).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. L-direct + fixed N (the verified design with the simple protocol) was missing.
*   ***Proposed Edit:*** §1 adds the option with W7 fixed-N OC (N = 16,384: K-median 1.0, K-layered 0.9975, ×1.5 0; N = 40,960: ×1.5 0.990) and costs (84.4 / 265.0 s; 176.4 / 443.5 s) and the KAT-gate caveat; step 2 option [라]; time and QPU estimates.

### [Issue codebase_details-5-4] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 388 (REPORT_M4_재설계.md, round-5 line numbers) (§7.2 item 4 (절차의 보수성))
*   **Discrepancy Description:** The sentence 'same noise, fixed N = 40,960 gives P(all 10) 0.990, and that path's cost (188.6 s) is within budget' puts two different paths together. The 0.990 is W7's targets-only fixed-N value, with no KAT gate (W7 RESULTS §6 line 119). The 188.6 s is the gated A -> A' -> B(40,960) path (W7 §5, V-eval2 §6). A fixed-N path with no escalation, A -> B(40,960), costs 176.4 s (V-eval2 §6 table).
*   **Rationale:** Under the gate, the ×1.5 run stops after A' in 79.7 % of cases, so the 0.990 does not apply to the path whose cost is quoted. A reader checking the arithmetic will not find which path is meant.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue codebase_details-5-5] [`codebase_details`] - Severity: Nit
*   **Affected Scope:** Lines 331, 336-337, 422 (REPORT_M4_재설계.md, round-5 line numbers) (§6.3 진행 규칙 / 예산 가드; §7.3 step 6 outcomes)
*   **Discrepancy Description:** Three branches of the registered logic are missing or loosely worded. (1) Line 331 says 'A'에서 ... PASS가 아니면 STOP'. The code requires both KATs to PASS (w7lib.gate_decision lines 274-284). (2) After A', N_T = max(16,384, table) is replaced by STOP when the effective cap is below 16,384 (line 278: 'max(nt, N_A2) if N_A2 <= cap else None'). (3) The budget guard is re-evaluated before A' and before B, with different remaining-cost sets (dynamic_cap lines 458-472, stages A/A2/B; W7 checklist item 14). No code or document defines the outcome when the stage-B re-check returns a cap below the N_T already chosen: referee_kat (campaign_tools.py lines 284-290) has no such branch. Step 6's outcome list names only 'A 전에 예산 가드 상한 0'.
*   **Rationale:** Step 6 says no re-analysis is allowed outside the pre-registered rules. An operator who meets cap < N_T before Job B therefore has no registered action: lowering N_T, stopping, and proceeding all have different validity and budget consequences. This is the same class of gap as the round-4 step-6 finding, for a branch that finding did not cover.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §6.3: both KATs must PASS after A'; STOP if the cap after A' is below 16,384; the guard is re-evaluated before A' and B.

### [Issue comprehension-5-2] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 422 (REPORT_M4_재설계.md, round-5 line numbers) (§7.3 단계 6 합격 기준)
*   **Discrepancy Description:** The mid-term exam ('Job A(확대했다면 A')가 KAT 둘 다 PASS, 카나리아 정상, N_T 결정으로 끝난다. A에서 경보 없이 미인증이면 ... A'로 간다') describes only the adaptive v3 path. Under the recommended default [가] (fixed N) there is no A' and no N_T decision (line 130), so the recommended plan has no stated mid-term exam.
*   **Rationale:** Heilmeier asks for explicit mid-term and final exams. A reader following the recommended default cannot tell what counts as passing Job A. The fixed-N gate rule is listed in step 3(h), but step 6 does not point to it.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Step 6 adds a fixed-N mid-term exam.

### [Issue comprehension-5-3] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 6, 52, 398 (REPORT_M4_재설계.md, round-5 line numbers) (머리말 열람 범위, §0.3 실행자·분석자·심판, §7.2 항목 9)
*   **Discrepancy Description:** Three different allowlists for the analyst appear. Line 6 says 'analyst_view.json과 샷 파일'; line 52 says '샷 파일과 analyst_view.json만'; line 398 adds code ('prereg_rule_s.json, rule_s.py, decoder.py'). None of the three includes w7_campaign/user_tools/campaign_tools.py, which defines analyze(), or w7lib.py, which campaign_tools.py imports. The analyst needs both to run the analysis the report assigns to them.
*   **Rationale:** The report says blinding holds only if the analyst gets nothing beyond the allowlist, so the allowlist must be one consistent and complete list. Evidence: campaign_tools.py line 207 'def analyze', line 35 'import w7lib as L'; w7_campaign/RESULTS.md §8 (analyst runs `analyze`). w7lib.py contains only paths to the sealed files, not the file-to-key mapping, so this is a completeness problem, not a leak.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-5-4] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 388 (REPORT_M4_재설계.md, round-5 line numbers) (§7.2 항목 4 절차의 보수성)
*   **Discrepancy Description:** '같은 잡음에서 고정 N = 40,960이면 P(10개 모두)가 0.990이고, 그 경로의 비용(188.6 s)도 예산 안이다.' 188.6 s is the cost of A → A' → B(40,960), the v3 worst allowed path. A fixed-N plan has no A'; A → B(40,960) costs 176.4 s (V-eval2 §6 table). The text does not say which path 'that path' refers to.
*   **Rationale:** A reader cannot tell whether 188.6 s is the cost of a fixed-N plan or of the adaptive procedure forced to 40,960 after A'. The figure is conservative, so this is a clarity issue only.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** Same edit.

### [Issue comprehension-5-5] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 135, 144 (REPORT_M4_재설계.md, round-5 line numbers) (§1 새로 알게 된 것, §2 배경)
*   **Discrepancy Description:** 'R1이 잰/맞춘 η ... 96개 설정에서 0.0144 이하' sits next to the surrogate's 'K-median에서 η ≈ 0.002 / η(균일) 최소 0.0019' without saying (a) which η definition R1 used, or (b) that 0.0144 is the maximum over all 96 R1 settings, including faster or better ones (R1 RESULTS line 116: budget-type 'fast' settings), while 0.0019 is K-median only. Read quickly, 'same size, 0.0144 vs 0.002' looks like a contradiction.
*   **Rationale:** §0.3 defines η(균일), η* and η̂, but 'R1's η' is not mapped to any of them. Per research/r1_qasm_audit/RESULTS.md line 103, R1's η is a fit to ηP_ideal + (1−η)U, i.e. the same as η(균일).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 says 0.0144 is the maximum over 96 R1 settings incl. better devices.

### [Issue comprehension-5-6] [`comprehension`] - Severity: Nit
*   **Affected Scope:** Lines 196 (REPORT_M4_재설계.md, round-5 line numbers) (§3.5 표)
*   **Discrepancy Description:** The row label 'H-direct / T5 / (4,4) (§8 변형)' cites '§8', but the report has no §8. It means SPEC §8. Elsewhere the report writes 'SPEC §8'.
*   **Rationale:** A reader looking inside the report for '§8' will not find it.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §3.5 row label 'SPEC §8 변형'.

### [Issue design-5-4] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 388 (REPORT_M4_재설계.md, round-5 line numbers) (§7.2 item 4)
*   **Discrepancy Description:** '같은 잡음에서 고정 N = 40,960이면 P(10개 모두)가 0.990이고, 그 경로의 비용(188.6 s)도 예산 안이다' (at the same noise, fixed N = 40,960 gives P(all 10) 0.990, and that path's cost, 188.6 s, is within budget). 188.6 s is the A → A' → B(40,960) path. A fixed-N campaign has no A', so its cost is A → B(40,960) = 176.4 s (pessimistic per-PUB 443.5 s), per V-eval2 §6 table.
*   **Rationale:** Small mislabel. The conclusion (within budget) is unchanged, but the figure points to a different path.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §7.2 item 4 uses A → B(40,960) = 176.4 s (443.5 s pessimistic per-PUB) and labels 0.990 as target-only.

### [Issue design-5-5] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 130 (REPORT_M4_재설계.md, round-5 line numbers) (§1 H-direct fixed-N budget)
*   **Discrepancy Description:** The break-even per-shot cost for the H-direct fixed-N path ('약 3.5 ms (PUB마다 약 3.2 ms)') is given only for the 2 s sub-job overhead. With 5 s overhead it is about 3.35 ms (one sub-job per job) and 2.65 ms (one per PUB): (480 − 25)/135,668 and (480 − 120)/135,668, with 5 jobs and 24 PUBs. §7.2 item 7 gives both overhead cases for L-direct.
*   **Rationale:** An inconsistent presentation of the same kind of threshold. The impact is low because both values sit far above the R5 figure of 1.03-1.28 ms.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 adds 5 s-overhead thresholds (~3.35 / ~2.65 ms).

### [Issue design-5-6] [`design`] - Severity: Nit
*   **Affected Scope:** Lines 25-34 (REPORT_M4_재설계.md, round-5 line numbers) (§0.2 — Heilmeier 'Impact')
*   **Discrepancy Description:** The 'who cares / what difference' question is answered only with what the user receives (circuits, rule, procedure) and with what is new compared with prior work. The report does not say what a hardware success or failure would change: for example, how M4R connects to the original package's later milestones (M5-M9, mentioned only at line 16), or which next decision depends on the result.
*   **Rationale:** The Heilmeier standard requires an explicit 'if successful, what difference will it make'. A fresh reader cannot tell why this benchmark matters beyond the deliverables.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §0.2 states what hardware success or failure would mean, incl. the link to M5–M9.

### [Issue zoom_out-5-2] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 130, 419 (step 3 item i, listed as 공통), 422 (REPORT_M4_재설계.md, round-5 line numbers) (§1 고정 N 설명; §7.3 steps 3 and 6)
*   **Discrepancy Description:** Line 130 says fixed N removes A', the η̂->N_T table, the budget-guard N_T cap, the A-B gap problem and Job C. But the fixed-N options still carry three adaptive-era parts. (1) The costed [가] plan (s5_hdirect.json, 135,668 shots / 49.0 s, built by s5_hdirect.py line 84 via jobs_for_path) still includes probes P1-P3 (8,692 shots, three extra jobs), which exist to feed probe_fit / budget_guard. (2) Step 3 item (i) lists independent verification of the 'probe_fit·budget_guard 산술' as common to all options. (3) The step 6 interim and final criteria are written for v3: '확대했다면 A'', 'A에서 경보 없이 미인증이면 ... A'로 간다', 'A 전에 예산 가드 상한 0'.
*   **Rationale:** For [가] the report's own break-even is about 3.5 ms per shot, roughly 3x R5's highest recorded value. A predictor fitted on probes therefore protects nothing that Job A's own reported usage plus per-job max_execution_time does not already cover. Yet it adds a component to verify independently and extra steps to the user checklist (W7 RESULTS §9 items 10 and 14). This is YAGNI on the recommended path, and it contradicts line 130.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 and step 3(h): probes and budget guard optional under fixed N.

### [Issue zoom_out-5-3] [`zoom_out`] - Severity: Nit
*   **Affected Scope:** Lines 131, 419 (item h) (REPORT_M4_재설계.md, round-5 line numbers) (§1 대가; §7.3 step 3 (h))
*   **Discrepancy Description:** The report says H-direct needs a '치환표 열쇠 컴파일러와 라이브러리(W4·W1c 블록 재색인)' but does not name the existing components to reuse. w6_ldirect/compile_strict.py already implements table-keyed block selection. It hard-codes LIB_PATH / LIB_SHA256 (lines 33-34) and policy='L-direct' (line 202), and picks the minimum-cost placement over all 24. w6_ldirect/s0_build_lib.py already re-indexes the W4 cache. For H-direct, the b-stages use the identical L-direct library, and the a-stage tables are the same for every Q (V-eval2 §2 metamorphic check). R-variant a3 blocks exist for only 6 of 24 T5 placements (W1c RESULTS lines 12 and 90), so the placement rule must be restricted.
*   **Rationale:** A parallel compiler would duplicate code that V-eval2's criterion-A instrumentation (e1_A_trace.py, which hooks mkpt, public_point, label_of, table_key and load_library) already targets. Parameterizing the existing compiler keeps the A audit reusable as is. The placement restriction is the only non-trivial change. It is worth stating because it breaks W6b's 'same placement rule as W4' invariance and is the likely place for an error.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** §1 and step 3(h) name compile_strict.py and s0_build_lib.py for reuse.


## Loop outcome

- Rounds run: 5 of 5 (cap). Reviewers not run in any round: none.
- Converged: **no**. No round was clean (Blocker/Major counts before fixes: R1 1/33, R2 0/15, R3 0/8, R4 0/5, R5 0/8). Total findings: 69, 57, 29, 26, 20 (201).
- Trend: early rounds found factual and citation errors (wrong sources, mixed margin scales, leaked file-to-key mapping); later rounds found operational gaps in the proposed hardware path (budget hard caps, gate rules, analyst tooling, option coverage). The milestone verdict itself was not changed by any finding.
- Decision at cap: accepted under the user's standing instruction "자동승인으로 연구를 진행한다" (2026-12-07). The round-5 fixes were applied but not re-reviewed.
- Open items carried forward (all recorded in the report, not resolved here): the seven auto-approved interpretation decisions await user confirmation (report §4, §7.3 step 1); campaign v4 items (a)–(k) (report §7.3 step 3); human review of THEOREM.md §1–§4 (step 5); one declined Nit (zoom_out-2-9).
- Mapping redaction: arrow-form file-to-key mappings and the key-order sequence quoted by reviewers are replaced with "[생략]" in this file. All current file IDs are treated as exposed (report §7.2 item 9).
