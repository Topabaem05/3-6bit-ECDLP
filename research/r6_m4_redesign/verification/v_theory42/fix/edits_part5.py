from edits_part4 import E, e

# ---- C
e("Fable Major 1; scope N12",
"""- PART A의 적대적 검토(X_A)는 Blocker 0, Major 6, Nit 16을 냈다. 편집 세션이 받은 검토 본문은 다섯째 Nit에서 끊겼다. 그래서 나머지 Nit 11개는 반영하지 못했다.""",
"""- PART A의 적대적 검토(X_A)는 Blocker 0, Major 6, Nit 16을 냈다. 초판 편집 세션이 받은 검토 본문은 다섯째 Nit에서 끊겼다. 그래서 초판은 나머지 Nit 11개(X_A finding 11–21)를 반영하지 못했다. 전체 본문은 `theory_work/draft_workflow_record.json` `review_A.findings`에 있다. 그 11개는 검증 회차 V-theory42에서 모두 다시 확인하고 반영했다(§C.1).""")

e("SECTION C UPDATE (task): verification round V-theory42",
"""---

## D. 공식 색인""",
"""### C.1 검증 회차 V-theory42 (2026-12-07)

- 대상은 이 문서의 초판(sha256 `2c9eb27e…df1459`)이다. 검증자는 기존 파일을 읽기만 했다. 봉인 대응표는 읽지 않았다. IBM에 아무것도 보내지 않았다. 출력은 `verification/v_theory42/`에 있다.
- 렌즈와 판정:
  1. PART A 증명(proofA): SOUND WITH ISSUES. Blocker 0, Major 2, Nit 16. 자체 상태벡터 시뮬레이터로 연산 717개 KF를 다시 계산했다. 통계량, KF-G, 슬롯 모형 (A5.5)는 독립 구현으로 다시 셌다.
  2. PART B 증명(proofB): SOUND WITH ISSUES. Blocker 0, Major 4, Nit 7. 10! 전단사 전수 열거, 루크 수와 포함배제, 비트마스크 DP의 세 방법으로 §B2의 값을 다시 만들었다.
  3. 코드 대조(code): 무작위화 p-값 줄에 대해 NOT SOUND(Blocker 1). 키당 상한, 캠페인 상한, KF-G는 SOUND WITH ISSUES. Major 6, Nit 9. 등록 핀 38개, 설계 해시 17개, 인용 sha256 24개를 대조했다.
  4. 범위·정직성(scope): SOUND WITH ISSUES. Blocker 0, Major 5, Nit 13. §E 47행 가운데 45행이 재현되었다.
  5. Fable 5.2 Max 수식 검토: "FINAL EVAL: SOUND WITH ISSUES". Blocker 0, Major 2, Nit 13. 상한 경로의 모든 증명이 진술한 가정 아래 성립한다고 판정했다. Fable은 실행 도구 없이 손 계산과 저장 출력 대조로 확인했다.
- 합계(렌즈 사이 중복 포함)는 Blocker 1, Major 19, Nit 58이다. 같은 문제를 여러 렌즈가 따로 냈다. 예를 들어 KF 관문 헛된 STOP의 합 α2 + α_KF + P(KF 순서 가드 경보)는 네 렌즈가 냈다.
- 어느 검증도 키당 상한 9.0 × 10⁻⁷, 캠페인 상한 9.0 × 10⁻⁶, KF 법칙 (A1.1), KF-G의 타당성, 정리 B2의 p-값 타당성, p ≤ 10⁻⁶ 동치를 반박하지 않았다.

| 지적 | 처리 |
|:--|:--|
| code B-1 (Blocker): reblind_v4x.py가 솔트 없는 `operator_manifest_sha256`을 공개해 σ를 몇 분 안에 찾을 수 있다 | 반영. 코드에서 확인했다(289–292, 300–301행). §B4 서술, 보조정리 B4.1 뒤 문장, 요구 6, 확인하지 않은 것 1을 고쳤다. 고치기 전 도구로 만든 인스턴스의 p는 무효라고 적었다. 도구 자체는 이 문서 밖의 일이다. |
| KF 관문 헛된 STOP ≤ α2 (proofA PA-M2, code M-4, scope M5, Fable Major 2, X_A finding 11) | 반영. §0.3 표, §A1.3, §A1.6에 α2 + α_KF + P(KF 순서 가드 경보)를 적었다. THEOREM_v4가 이미 클래스 (i) 조건을 붙였다는 것도 적었다. |
| X_A Nit 11개 미반영 (Fable Major 1, scope N12) | 반영. finding 11–21을 모두 다시 확인하고 아래 행들로 반영했다. 기호 이름 바꾸기(finding 20)만 부분 반영했다. |
| (H_σ)가 파생 등록 다이제스트 때문에 구성상 거짓 (proofB M1, code M-1) | 반영. §B0에서 𝒵_dec를 두 사영(재블라인드 블록과 등록 유도 다이제스트를 자리표로, 제출 기록은 ID와 job id만)으로 정의했다. §B2와 요구 8을 맞추었다. 조각과 NOTE의 귀무 문구 수정은 등록 개정 조건(§0.1)에 넣었다. |
| (FIX)의 "ψ는 봉인 사상을 읽지 않는다"가 코드와 다르다 (code M-2, proofB N3) | 반영. ψ는 봉인 파일을 읽지만 그 값은 S₀를 통해서만 봉인에 의존한다고 고쳤다. 요구 8을 고쳤다. |
| (INT)의 구현 조건 (code M-3, scope M1, proofB M2) | 반영. (INT)를 (INT-E) 내보내기 충실도, (INT-D1) 고정 분석자의 출력, (INT-D2) 공개 뒤 불변으로 나누었다(§A3.3, §A6 항목 15, §B0.1 C1 행, §B3 보고 틀). C1은 (INT-E)를 확인하지 않는다고 적었다. |
| v4.1의 "등록된 Job B"가 중복 제출에서 정의되지 않는다 (proofA PA-M1) | 반영. §A0.4와 §A6 항목 13. |
| 고정된 RULE_V42_NOTE와 조각이 X_B Blocker 수정을 담지 않는다 (proofB M3) | 부분 반영. 어긋나는 곳에서 이 문서가 우선한다는 것과 대체하는 문장을 §0.3에 적었다. NOTE, 조각, 코드의 수정은 이 문서 밖의 일이므로 등록 개정 조건(§0.1)과 따름정리 B2.2 뒤의 요구로 남겼다. |
| 인용 sha256 세 개의 오류 (proofB M4, code M-6) | 반영. 재계산 값으로 고쳤다(§B4, §B5, §E 47). |
| p 계산 실패의 "계산 안 됨" 경로가 코드에 없다 (code M-5, Fable Nit) | 반영. §B3 사전 등록 항목 3, 4. |
| 몬테카를로 분해능이 적혀 있지 않다 (scope M3, proofA PA-N15) | 반영. §A1.4에 Wilson 위 경계, §A4.4에 H3의 4,200,000표와 분해능. |
| §A6 목록이 불완전하다 (scope M2) | 반영. 항목 6(KF-G와 공통 모드 크기), 항목 16(감사 코드의 적재 검사 없음), 새 항목 17(레지스터 의존 기제). |
| 보고 틀에 범위 문구가 없다 (scope M4) | 반영. §B3 보고 틀에 고정 문장을 더했다. |
| Nit (proofA PA-N1–N16, proofB N1–N7, code N-1–N-9, scope N1–N13, Fable Nit 13개) | 아래 "반려와 부분 반영"을 뺀 나머지를 반영했다. 주요 수정: (1 + 4.4 × 10⁻¹⁶)^6144 ≤ 1 + 2.8 × 10⁻¹², a-레지스터 1.8 × 10⁻¹⁵, 상호정보 ≤ 2.23 × 10⁻⁶, 보조정리 A3.1은 (B2)만 쓴다, §A3.4 제목, 비고 A5.2의 균일성·슬롯 0–16·(S2), P는 𝒢-가측·p는 𝒦-가측, 풀이기 경계·r_a 식·코드의 멈춤 경로, P2-1 표본 설명, "그대로인 것"과 rev1,π의 범위, 정리 A3.3·B0의 "모든 표적", K^{v4.1}_t = 1_Rep·C_t, v4.2의 Rep과 G_A 조건, 음성 대조의 (B1.10), C와 C′의 범위, k_max, "정확히 1"의 조건, 옛 재블라인드 도구의 등록 사본, C1 재현의 부동소수점 조건, NOT_ANALYZED의 위치, V8 반환 순서의 조건, §A6 항목 1, 4, 8, 9, 13, 14의 범위, 등록 `theory.assumption` 문구, §E 제목. |

**반려와 부분 반영.**
- 기호 이름 바꾸기(proofA PA-N10, Fable Nit, X_A finding 20): 부분 반영. 문서 전체의 π, ρ, A, y, b, E, B, r을 바꾸면 수정이 백 곳이 넘고 새 불일치의 위험이 크다. 제안된 ψ(행 사상)는 PART B의 ψ((B0.1))와 겹친다. 대신 §0.3에 "겹치는 기호" 목록을 두고, (B2.9)의 "완전한 순열"(전단사 인증 벡터)과 교란순열 수 D_n을 구별했다.
- §E에 빠진 수치 행의 추가(Fable Nit): 부분 반영. 제목을 "주요 수치"로 바꾸고 빠진 값과 그 위치를 적었다. Fable은 빠진 값이 모두 원본과 맞는다고 확인했다.
- 도구 목록에 전확률 공식을 더하라는 지적(X_A finding 13의 일부): 반영하지 않았다. 탑 성질과 이산 확률변수의 조건부 확률이 이미 목록에 있다.

- 이 회차의 편집은 같은 모델의 편집 세션이 했다. 편집 세션은 Blocker, Major, 수치 Nit의 사실 근거를 원본에서 다시 확인했다. 확인한 곳은 `reblind_v4x.py` 230–335행, `derive_check.py` 143행, w12 `reblind.py` 866·896행, w13 `reblind.py` 547·558·690·771행, `rule_s_v3.py` 180–181·259·383–390·454–460행, prereg v3 `reference_marginals`, `rule_v42_extras.py` `null_counts`와 `target_statuses_v42`, `pub_order_v41.py` 94–95행, `referee.py` `referee_kat`와 `referee_targets`, `operator_v41.submission_record`, 체인 조각 `attempt_rules`, `campaign_v4_1.json` `gate.rules`·`theory.assumption`·`job_b_validity.rules`, THEOREM_v4.md 80행, THEOREM.md 86행, `a1_kf_law.json`, `a2_kfg_exact.json`, `a3_cite.json`, `t3_blocking.json`, H5 `s6_nulls.json`, `p5_margins.json`, `p1b_dhat.py`, H3·H8·H2 RESULTS, `kf_gap/physics/RESULTS.md`, `kf_gap/RECOMMENDATION.md`, `caps/RESULTS.md`, `r2_stress.json`, `xb2_negctl_samecheck.json`, 인용 파일의 sha256이다. 편집안과 점검 스크립트는 `verification/v_theory42/fix/`에 있다.
- 반영 뒤의 판에 대한 Fable 재검토와 사람 검토는 없다.

---

## D. 공식 색인""")

# ---- D
e("Fable Nit (notation: 완전 순열)",
"""| (B2.9) | 완전 순열의 N_h | B2 | P |
| (B2.10) | 완전 순열 수 D_n | B2 | P |""",
"""| (B2.9) | 전단사 인증 벡터("완전한 순열")의 N_h | B2 | P |
| (B2.10) | 교란순열 수 D_n | B2 | P |""")

# ---- E
e("Fable Nit (§E completeness)",
"""## E. 수치 주장과 근거 파일""",
"""## E. 주요 수치 주장과 근거 파일

이 표는 주요 수치만 싣는다. 본문의 다른 수치(최소 비 2.098, t2의 5.6 × 10⁻¹⁶·0.318·0.499, a2의 7.5 × 10⁻¹⁵·0.011, t3 슬롯 장난감 값, C2의 ε 0.6·ε ≥ 0.65 칸, copy_tgt_only 2,000/2,000 칸, 1/90, H8 무작위 순서 1,000/1,000)는 본문이 인용한 파일에 있다.""")

e("proofA PA-N4; code N-6; scope N1; Fable Nit (a-register)",
"""7.2·2.0·1.1 × 10⁻¹⁶(a1)""",
"""a1: 반고전 b 7.2 × 10⁻¹⁶, a 1.8 × 10⁻¹⁵, 교과서형 2.0 × 10⁻¹⁶, 곱셈 공식 1.1 × 10⁻¹⁶""")

e("proofA PA-N3; code N-5; scope N2; Fable Nit (fp)",
"""| 13 | Q̂ 합 오차와 그 영향 | ≤ 4.4 × 10⁻¹⁶, (1 + 4.4 × 10⁻¹⁶)^6144 ≤ 1 + 2.7 × 10⁻¹² | `H5/out/s2_compare.json` `invariants` |""",
"""| 13 | Q̂ 합 오차와 그 영향 | H5 구현 ≤ 4.4 × 10⁻¹⁶(관측 최댓값), (1 + 4.4 × 10⁻¹⁶)^6144 ≤ 1 + 2.8 × 10⁻¹²; 동결 코드 2.2 × 10⁻¹⁶, 1 + 1.4 × 10⁻¹² | `H5/out/s2_compare.json` `invariants`, `verification/v_proof2/out/p5_margins.json` `qhat_invariants` |""")

e("scope N2",
"""| 46 | PART A 인용 수치 재확인 | 157개, 불일치 0 | `TW/A/out/a3_cite.json` |""",
"""| 46 | PART A 인용 수치 재확인 | 157개, 불일치 0. 단, 한쪽 부등식 "≤ 1 + 2.7 × 10⁻¹²"는 대칭 허용오차로 통과했다. 실제 값은 2.73 × 10⁻¹²다(행 13). | `TW/A/out/a3_cite.json` |""")

e("proofB M4; code M-6",
"""| 47 | 인용 sha256 | `b1_dup_block.json` `1c9c7410…7f6819`, `r2_stress.json` `499dc825…6d7a`, `r2_honest.json` `7442ddce…0b9b`, `reblind_v4x.py` `5a939ec4…48ca` | 편집 세션의 sha256 계산, `m1_editor_checks.json` `c3.sha256` |""",
"""| 47 | 인용 sha256 | `b1_dup_block.json` `1c9c7410…8f6819`, `r2_stress.json` `499dc825…6d7a`, `r2_honest.json` `7442ddce…0b9b`, `reblind_v4x.py` `5a939ec4…0235cb`, `REBLIND_V4X_RULE.json` `380ca6be…3cb791` | `r2_stress.json`, `r2_honest.json`은 `m1_editor_checks.json` `c3.sha256`이다. 나머지는 검증 회차 V-theory42의 재계산이다(`verification/v_theory42/code/out/c0_hashes.json`). 초판의 세 값은 옮겨 적기 오류였다. |""")
