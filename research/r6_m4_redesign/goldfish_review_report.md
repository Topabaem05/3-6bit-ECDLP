# Goldfish Annotated Review Report

**Target:** `research/r6_m4_redesign/REPORT_M4_재설계.md` (full file)

- Reviewers: egm-design (heilmeier-standard), egm-codebase-details (re-implementation-standard), egm-zoom-out (zoom-out-standard), egm-comprehension (heilmeier-standard).
- Gate: auto accept (사용자 상시 지시 "자동승인으로 연구를 진행한다", 2026-12-07).

## Round 1

- Findings: 69 (Blocker 1, Major 33, Nit 35). Reviewers not run: none.
- Clean round: No (1 Blocker, 34 Major before fixes). All findings resolved by PROPOSE FIX and applied; report fully rewritten (355 lines).

### [Issue codebase_details-1-1] [`codebase_details`] - Severity: Blocker
*   **Affected Scope:** Lines 152, 240 (REPORT_M4_재설계.md, round-1 line numbers) (6.1 W6b delivery / 7.2 item 7)
*   **Discrepancy Description:** Line 152 says the file-to-key mapping is 'only in the sealed directory'. The same sentence then gives the KAT mapping (LK1 = key 2, LK2 = key 3). The full target mapping (L01->7, L02->5, L03->2, L04->8, L05->3, L06->6, L07->9, L08->4, L09->10, L10->1) is in plain text in several unsealed verification outputs.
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
*   **Rationale:** The task requires reported numbers to agree with evidence files. The keys in the JSON (7,5,2,8,3,6,9,4,10,1) do match V-eval2's noiseless mapping, so the P(cert) rows are fine. The null row and the 'confirmation' nature of the margin row are not supported as described. The 검증자 값 '0 / 0' compares against V-eval2 runs of 200,000 at N = 8,192/40,960, not 20,000.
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
*   **Discrepancy Description:** The report says '파일과 키의 대응표는 봉인 디렉터리에만 있다.' The evidence files contradict this. The full target mapping (L01→7, L02→5, L03→2, L04→8, L05→3, L06→6, L07→9, L08→4, L09→10, L10→1) is published in plain text in verification/v_eval2/VERIFICATION.md line 62 and verification/v_proof/RESULTS.md line 72. It also appears as file/key pairs in verification/orch_recheck/orch_recheck.json. The blinding of the delivered files is therefore already broken for anyone with repository access. Section 7.3 recommends running the hardware campaign with these files, and section 7.2(7) presents the blind as intact apart from CZ-count leakage.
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
*   **Discrepancy Description:** Line 152 says the file-to-key mapping is only in the sealed directory ('파일과 키의 대응표는 봉인 디렉터리에만 있다'). That is false at the time of this report. The full mapping L01→7, L02→5, ..., LK1→2, LK2→3 is published in two unsealed verification reports, and per-file CZ counts are also published. These same IDs are frozen in campaign_v3.json (PUB order and file sha256), so the hardware campaign the report hands to the user would reuse IDs whose keys are already public in the repository.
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

