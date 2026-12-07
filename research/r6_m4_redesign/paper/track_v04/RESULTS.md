# 논문 트랙 v0.4 — 캠페인 v4.1 부분 (2026-12-07)

- 범위: `r6_m4_redesign/paper/`만 고쳤다. 시뮬레이션 결과만 다룬다. IBM에는 아무것도 보내지 않았다. 자격 증명, git, 봉인 디렉터리(`referee_sealed/`)는 쓰지 않았다. llm-wiki와 Hindsight는 쓸 수 없었다(연결 실패). 안전 분류기 거부는 없었다.
- 저자 표기는 "Anonymous Author(s)"로 두었다. 개인 정보는 쓰지 않았다.
- 수치 근거: `results.json`(매크로 값, 근거 파일과 키 경로, 출력 sha256). 모든 수치는 `scripts/make_numbers.py`가 근거 파일에서 읽는다. 손으로 친 수치는 없다(`check_tex.py` 통과).

## 1. 결론

| 항목 | 결과 |
|:--|:--|
| v4.1 판정 서술 | **"criteria met in-model, conditionally"**, 조건 C1–C7. 판정자 V-eval4의 마지막 줄("MILESTONE M4H (v4.1) REACHED")은 인용만 하고, 본문 판정어로 쓰지 않는다. |
| v4.1 매크로 | `\vfo...` 94개. 관문 `add_v41()`이 통과할 때만 채운다. 실패하면 모두 `[pending v4.1]`(auto) 또는 빌드 중단(require, 기본). |
| rev 1 M4H 판정 | 기록으로 남기고 "대체됨"으로 표시했다. V-eval4 H8 표본에서 rev 1 규칙은 키 무관 공통 잡음 계열 83,590 캠페인 중 85건의 거짓 인증을 보고했다(v4.1은 0건). |
| Fable 5.2 Max 평가 | 검토자 4개. 수식: 평가 불완전(1/2/8), 판정: SOUND WITH ISSUES(0/12/2), 하드웨어 패키지: **NOT SOUND**(2/13/6), 범위: SOUND WITH ISSUES(0/12/6). 잡음 모형 오차 여유 약 1.6배, ×1.75에서 P(성공) 0.2775. 본문은 "하드웨어 실행 준비가 아니다, v4.2에서 고치는 중"이라고 적는다. |
| 이론(THEOREM_v4_2.md) | 진술 수준으로 넣었다(인증 절 `sec:cert:vfourtwo`). 상태는 `status/theory_v4_2.json`에서 읽는다(현재 `under_verification`). |
| v4.2 결과 | 자리표시자 `\VFourTwoPending`("[pending v4.2]"). 읽지 않았다. 예외: 예산 그림은 v4.2 **초안** cap을 "초안, 등록 아님, 검증 아님"으로 표시해 보인다. |
| 새 그림 | `fig10_stress_v41`(스트레스 계열 거짓 인증 비율, rev 1 대 v4.1), `fig11_budget`(허용 경로별 cap 합, 사전 job 포함, 480 s·600 s 선) |
| 빌드와 검사 | `build_all.sh`(M4H require, v4.1 require) 통과, `check_outputs.py`·`check_tex.py` 통과, 격리 관문 시험 19/19 통과. PDF는 만들지 못했다(`tectonic --only-cached`: 캐시된 LaTeX 형식 없음, 내려받지 않음). |

## 2. 무엇을 바꿨나

### 2.1 `scripts/make_numbers.py` (v0.4 블록, 파일 끝)

- **v4.1 관문 `add_v41()`.** 다음이 모두 맞을 때만 `\vfo...`를 채운다.
  1. `verification/v_eval4/results.json`: status `final`, verdict `REACHED`, 마지막 줄 고정 문자열, H1–H8 판정이 모두 MET으로 시작(H7은 rev 1에서 넘겨받음, 넘겨받기 조건 참), 조건 C1..Cn, H-D6 미완(항목 5 없음).
  2. 판정 sha256 = 디스크의 `campaign_v4_1.json` = `campaign_v4_1.sha256` = 개정 기록 = freeze 기록 = 기준별 검증자 7개의 시작·끝 sha256(모두 MET).
  3. `MILESTONE_H.md`: "### V-eval4 판정 — 기준 충족, 조건부" 기록(전체 sha256과 모든 조건 포함), 상단 배너 "조건부로 충족", rev 1 기록의 "v4.1로 대체됨".
  4. 판정자의 결정 문자열과 검증자의 구조화된 수치가 같다(H1 TVD, H2 누설 검사 파일 수, H3 개수와 합계, H4 cap 합, H8 시나리오·캠페인·rev 1 누설 수, ISA 감사 수).
- 판정어는 판정자의 "REACHED"가 아니라 "criteria met in-model, conditionally"로 찍는다. H2·H6·H8은 지금 강제되지 않는 조건 C1–C3에 기대고, H-D6 항목 (5)가 없기 때문이다(C6).
- 옛 자리표시자 4개(`icVFourOnePending`, `lcVFourOnePending`, `rhVFourOnePending`, `apxVFourOnePending`)를 지웠다. 본문의 쓰임은 새 매크로로 바꿨다.
- **Fable 매크로 `\fbl...`.** `egm_v41_raw.json`에서 검토자별 판정어와 Blocker/Major/Nit 수를 센다. `REPORT_KO.md` 표와 같아야 한다. 1.6배 여유와 0.2775(×1.75)는 판정 검토자의 지적에서 읽고, M4H가 채워지면 병렬 판정의 절벽 값과 같아야 한다.
- **이론 매크로 `\thq...`.** `THEOREM_v4_2.md`에서 정규식으로 읽고 정확 계산으로 다시 확인한다: 키당 9.0e-7·캠페인 9.0e-6(정리 A3.3, `boundPerKey`와 같음), 정정된 KF 법칙의 매개변수와 P(v = 0) = 1/(256 sin²(π/32)) = 0.40659, 점질량과의 TVD 0.59341, 1/10! = 2.76e-7, 읽기 p ≤ 1e-6 ⇔ 거짓 인증 0이고 r ≥ 8, 그 귀무 확률 2/10!, 거짓 인증이 있을 때 최소 p 10/10!, 덮이지 않는 항목 16개.
- **상태 파일 `status/theory_v4_2.json`.** 허용값: `under_verification`(기본), `verified`, `verified_with_corrections`(둘 다 디스크의 THEOREM sha256과 같은 `document_sha256`, 비어 있지 않은 `evidence` 목록이 필요), `failed_verification`(빌드를 멈춤: 이론 문단을 먼저 고쳐야 함). 오케스트레이터는 이 파일만 바꾸면 된다.
- **그림 캡션 매크로** `\sfv...`(스트레스), `\bgt...`(예산).
- **고친 것.** `MILESTONE_H.md`의 H-D6 문장이 Fable 평가 뒤 바뀌어 기존 빌드가 멈췄다(정규식 불일치). 두 문장 형태를 모두 받도록 고쳤다. 세 수치(ε, 0.66, 0.78)는 그대로 검사한다.
- 동의어 검사 추가: v4.1 cap = 등록 cap, 상한 = `boundPerKey` = `thqPerKey`, v4.1 사전 job 포함 합 = 예산 그림 값, Fable 절벽 = 병렬 판정 절벽.

### 2.2 본문

- `main.tex`: 제목 v0.4, 상태 상자(rev 1 대체, v4.1 조건부, 패키지 NOT SOUND, v4.2 대기, 이론 상태).
- `abstract.tex`, `introduction.tex`, `conclusion.tex`: 머리 결과를 v4.1로 바꿨다. 조건, rev 1 대체 이유, Fable 결과, v4.2 대기를 적었다.
- `hardware.tex`: rev 1 절을 "superseded"로 표시했다. 새 절 `sec:hardware:vfourone`(등록, 검증, 표 `tab:vfourone`, 조건 C1–C7, v4.1이 여전히 막지 못하는 것, 그림 10)과 `sec:hardware:fable`(표 `tab:fable`, 결정 H-D7, v4.2 자리표시자, 그림 11)을 넣었다.
- `certification.tex`: 새 절 `sec:cert:vfourtwo`. 막기 보조정리와 키당 상한, 정정된 KF 법칙, 결합 결과의 정확한 무작위화 p-값, 덮이지 않는 목록을 진술 수준으로 적고 상태 매크로를 붙였다. "이 초안의 판정에는 쓰지 않는다"고 적었다.
- `limitations.tex`, `appendix.tex`, `backmatter.tex`, `results.tex`: v4.1 결과, 하드웨어 준비 아님, 결정 H-D1–H-D7 미확인, Fable 평가도 사람 검토가 아님, v4.1 봉인 디렉터리와 H2 검증자가 찾은 노출(다른 검증자의 공개 출력에 ID별 회로 해시)을 적었다.
- `README.md`, `figures/README.md`, `CHANGELOG.md`(v0.4 항목)를 고쳤다.

### 2.3 그림

- `fig10_stress_v41`: 근거 `w13_campaign_v4_1/protocol/results.json`의 `stress`(생산자 시뮬레이션 18개 지점). rev 1과 v4.1을 같은 기록으로 평가했다(슬롯 행만 등록 순서와 무작위 순서를 따로 뽑음). (a) 모든 PUB에 같은 사상: rev 1은 3개 지점에서 샜고(최악 140/20,000) v4.1은 0이다(KF-G가 A·B에서 발동). (b) Job B 슬롯 잡음: 4,000/4,000 → 199/4,000(무작위 순서 + B의 KF-G, 줄었지만 없어지지 않음). (c) 표적에만 거는 잡음: 1,000/1,000 → 1,000/1,000(어떤 관문도 보지 못함). 회색 표시는 관문 전 규칙 S 단독.
- `fig11_budget`: 근거 `v_eval4_parts/H4/results.json`, `w14_campaign_v4_2/caps/out/campaign_v4_2_budget_fragment_DRAFT.json`, `caps/results.json`. v4.1: A 133 s, A→B 469 s(사전 job은 H-D6에 따라 480 s 밖), 사전 job을 넣으면 499 s > 480 s. v4.2 초안(변형 S): 허용 경로 4개 모두 480 s 안(최대 cap 합 458 s, P2 예약 포함 469 s).
- 두 그림 모두 figlib(figures4papers 양식)로 만들었고, 빌드할 때 그림 글자에서 파일 ID를 검사한다.

## 3. 검사

| 검사 | 결과 |
|:--|:--|
| `scripts/build_all.sh` (M4H_MODE=require, V41_MODE=require) | 통과: 숫자 1,226개 매크로, 참고문헌 검사, 그림 11개, `check_outputs.py`, `check_tex.py` |
| 격리 관문 시험(`track_v04/test_v04_gates.py`, 근거 파일은 고치지 않고 읽기 값을 바꿔치기) | 19/19: 정상 1건(채움), v4.1 심은 실패 11건(auto는 모두 자리표시자, require는 중단), 이론 상태 7건 |
| 숫자 린트 확인 | 심은 손 숫자("140", "95%", "rev~1")를 `number_lint`가 잡음을 확인 |
| 누설 검사 | `track_v04/`, `status/`, README, CHANGELOG에서 파일 ID 토큰 0 |
| PDF | 만들지 못함(오프라인 캐시 없음). 내려받지 않았다. |

## 4. 남은 것과 한계

- 이론 문서는 검증 중이다(`verification/v_theory42/`, 이 작업 동안 진행 중). 상태 파일은 `under_verification`으로 두었다. 검증이 끝나면 오케스트레이터가 `status`, `document_sha256`, `evidence`를 채운다. THEOREM 파일이 바뀌면 `build_all.sh`를 다시 돌려야 한다(정규식 검사가 바뀐 값을 잡는다).
- v4.2 결과는 자리표시자다. v4.2 판정이 나오면 `add_v41()`과 같은 방식의 관문을 만들고 `\VFourTwoPending`을 바꿔야 한다.
- 그림 10은 생산자 시뮬레이션이다. 독립 검증자 H8의 합계(85 대 0, 83,590 캠페인)는 캡션과 본문에서 따로 인용한다.
- 예산 그림의 v4.2 cap은 초안이다(등록 아님, 동결 아님, 검증 아님). R5 비용 모형은 가정이다.
- 모든 생산자·검증자·검토자는 AI 에이전트 세션이다. 사람 검토는 없다. 결정 H-D1–H-D7은 사용자가 확인하지 않았다("검토 없이 진행" 지시는 확인이 아니다).
- 근거 파일(w14 등)이 다른 작업으로 바뀌면 `check_outputs.py`가 그림 근거 해시 불일치를 보고한다. 그때는 `build_all.sh`를 다시 돌린다.
