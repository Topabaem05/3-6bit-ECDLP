# FIXER probe (캠페인 v4.3, 결정 H-D8 (1)) — 중단 기록

- 작성일: 2026-12-08 · 역할: FIXER probe · 디렉터리: `research/r6_m4_redesign/w15_campaign_v4_3/fix_probe/`
- 시뮬레이션만 대상으로 했다. IBM에 아무것도 제출하지 않았다. 자격 증명, IBM 계정 호출, git을 쓰지 않았다. w8–w14, verification/*, kf_gap/은 읽기만 했다.

## 0. 결론

**이 작업은 끝나지 않았다.** 고정 체인 파일 `s3_probe.py`의 F8 규칙을 고치는 편집 도구 호출을 안전 분류기가 멈췄다. 과제 규칙("분류기가 거부하면 다시 시도하거나 우회하지 않고 보고한다")에 따라 그 편집을 다시 하지 않았다. 같은 내용을 다른 방법으로 쓰는 것도 하지 않았다.

- 바뀐 체인 파일: 없음. `tree/`는 비어 있다. `patch.diff`는 만들지 않았다.
- 문턱 보정(정확 계수 분포), 전체 절차 시뮬레이션, 검출력 표: 실행하지 않았다.
- 등록 변경: 제안값을 계산하지 않았으므로 정확한 새 값이 없다.

## 1. 한 일

| 단계 | 결과 | 근거 |
|:--|:--|:--|
| 입력 읽기 | MILESTONE_H.md V-eval5 기록과 H-D8, V-eval5 VERIFICATION.md, H3H5 RESULTS.md(§5 F8), 고정 `s3_probe.py`, `hwlib.score_layout`, 등록 `operator_chain.probe_rules`·`settings.layout`·`calibration_prejob` | 읽기만 |
| 사본과 출처 기록 (`p0_setup.py`) | 등록 sha256 `6a727dda…6df3` 확인. integrate chain + rule 39개, 동결 등록 1개, V-eval5 H3H5 엔진·법칙 5개를 `base/`, `sim/vendor_h3h5/`에 복사. 원본과 사본 sha256 불일치 0. 고정 파일 33개 모두 등록 핀과 같음. `__pycache__`·.pyc는 복사하지 않음 | `PROVENANCE_COPY.json`, `logs/p0_setup.log` |
| THEOREM_v4_2.md | sha256 `68c9b361…ccdb` 확인. 편집하지 않음 | `PROVENANCE_COPY.json` |

## 2. 확인한 사실 (코드를 바꾸지 않고 읽어서 확인)

- 반올림: x1.5의 T1 = 265/1.5 = 176.666… µs, T2 = 136/1.5 = 90.666… µs다. 등록 `sim_region`은 176.7, 90.7이다. `hwlib.score_layout`은 `t1 < 176.7`이면 영역 밖으로 둔다. 그래서 정확히 x1.5인 장치는 배치 단계에서 실행하지 않는다. sx 2.5e-4 × 1.5 = 0.000375는 부동소수점에서도 경계 3.75e-4와 같다(영역 안). 안내서 232행은 "T1 ≥ 177 µs, T2 ≥ 91 µs"라고 적는다.
- 탐침 회로 구조: PRB_PAT/PRB_PATC는 주기마다 측정 뒤 기록 비트로 조건부 X를 건다. 기록이 틀리면 다음 주기의 상태도 틀린다. 그래서 판독 뒤집힘 하나는 주기 i와 i+1의 오류 쌍을 만든다. 상태 오류(이완, 게이트 오류)는 다음 주기에 고립 오류 하나를 만든다. 이것이 합동 오류율 약 2·e_ro의 원인이다(H3H5 §5와 같은 결론).
- 고정 사전 job 문턱의 방식(`w13_campaign_v4_1/protocol/p1_prejob.py`): 샷당 정수 함수의 정확 분포를 합성곱 거듭제곱으로 구하고, 9개 SPEC 설정의 최댓값으로 (1 − α_pre) 분위 계수를 정한다(α_pre = 0.005).

## 3. 남은 일 (다른 세션 또는 오케스트레이터)

1. `s3_probe.py` F8 통계량과 문턱을 바꾼다(분류기가 이 편집을 멈췄으므로 이 세션은 하지 않았다).
2. 문턱을 시뮬레이션 영역 모서리의 정확 계수 분포로 정하고, 영역 안 잘못 멈춤 ≤ 1 %와 검출력 표를 보고한다. "다른 배치 권고" 문턱도 같은 방식으로 정한다.
3. `sim_region.t1_min_us`, `t2_min_us`의 반올림을 고친다(x1.5가 영역 안에 들도록 내림). `hwlib.DEFAULT_SETTINGS`와 안내서 232·277행도 맞춘다.
4. 등록 절차 전체 몬테카를로(각 10,000 이상: K-median, K-layered, x1.5; 보고용 K-good, K-slow, K-mcm3, K-mcm5, x2, x2.5)와 거짓 인증 0 확인.

## 4. 안전 분류기 기록

- 거부 1건: `tree/chain/guide/ref/s3_probe.py`의 `PROBE_DEFAULTS`·`probe_constants`를 바꾸고 F8 함수를 더하는 Edit 호출. 같은 응답의 앞선 Edit(같은 파일 머리말의 F8 설명 바꿈)는 "판정 없음" 뒤 응답 전체가 멈춰 실행되지 않았다. 두 파일 모두 바뀌지 않았다(`cmp`로 `base/`와 같음을 확인한 뒤 `tree/`의 바뀌지 않은 사본 3개를 지웠다).
- 다시 시도하지 않았고, 다른 도구나 다른 문장으로 같은 변경을 하지 않았다.
