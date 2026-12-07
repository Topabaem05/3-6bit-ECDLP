# 3–6bit ECDLP — Shor ECDLP 패키지 재검증과 M4 재설계

이 저장소는 소형 타원곡선 이산대수 문제(ECDLP)를 대상으로 한 Shor 알고리즘 연구 기록입니다. 내용은 세 가지입니다.

1. 사용자 제공 패키지(`original/`)의 독립 재검증
2. 재검증 결과를 바탕으로 한 E(F₇) M4 동적 회로 재설계
3. 관련 선행연구 조사

<!-- RESULTS:BEGIN -->
<!-- 이 블록은 tools/update_readme.py가 만듭니다. 직접 고치지 말고 스크립트를 다시 실행하십시오. -->

## 연구 결과

> 모든 결과는 가정한 잡음 모형의 시뮬레이션입니다. 하드웨어에서 실행한 것은 없습니다. 회로는 하드웨어 벤치마크이며, 암호 해독이 아닙니다.

### 한눈에 보기

대상은 E(F₇)의 소형 ECDLP입니다(군의 위수 r = 11, 키 d 10개).

- **M4R 도달 (시뮬레이션).** 판정 대상 설계는 L-direct / T5 / (4,4)입니다. 기준 A–G 7개를 모두 충족했습니다. 2차 반복에서 독립 검증으로 판정했습니다(검증자 V-eval2, 2026-12-07).
- **M4H 진행 중.** M4H는 하드웨어 실행 준비가 시뮬레이션에서 증명되었는지를 판정합니다. 주 설계는 H-direct / T5 / (4,4), 고정 N_T = 8,192입니다. 기준은 H1–H8 8개입니다. 기준과 결정은 자동승인으로 정했습니다. 사용자의 사후 확인은 아직 없습니다. 아직 최종 판정이 없습니다. 진행 중인 중간 결과는 여기에 싣지 않습니다.
- **H-direct의 위치.** H-direct는 M4R 판정 대상이 아닙니다. 규칙 S 기준의 Aer 재시뮬레이션이 없습니다(해석 결정 7). 기준 A–G의 독립 검증도 없습니다. 규칙 S 아래의 독립 검증은 M4H에서 진행 중입니다.
- **원본 패키지 대비 핵심 변화.**
  - 같은 키(d\* = 7) 회로의 CZ 수: 원본 2,412개 → L-direct 522개(원본의 약 4.6분의 1) → H-direct 330개.
  - 원본 회로의 신호 비율 η는 R1의 잡음 설정 96개 모두에서 0.0144 이하였습니다. 이 수준에서는 예산 안에 인증할 수 없었습니다.
  - 재설계 회로(L-direct)를 K-median 잡음, 키당 6,144샷으로 시뮬레이션했습니다. 키별 인증 확률 추정값의 최솟값은 1.0000입니다(키 10개, 키당 10,000회 몬테카를로).
  - 거짓 인증 상한을 대표본 근사(규칙 R)에서 유한표본 증명(규칙 S)으로 바꿨습니다.
  - 블라인드로 설계한 절차(KAT 관문, 카나리아, 봉인 대응표를 가진 심판)를 캠페인 v3로 사전 등록했습니다. 실제 블라인드는 분석자 격리가 필요하며 캠페인 v4에서 구현합니다.

### 용어

- **L-direct, H-direct**: 재설계 회로입니다. L-direct는 M4R 판정 대상입니다. H-direct는 a-단계 블록이 도달 가능한 입력에서만 정확합니다. CZ가 더 적고 잡음 여유가 커서 보고서가 하드웨어에 권합니다.
- **T5, (4,4)**: T5는 제어 큐비트가 가운데에 있는 5큐비트 T자형 레이아웃입니다. (4,4)는 a-단계와 b-단계의 수입니다.
- **K-median, K-layered, ×f**: 가정 잡음 설정입니다. K-median은 M4R 기준 D에 쓴 설정입니다. K-layered는 두 큐비트 게이트 오류만 더 큽니다. ×f는 K-median의 오류율을 f배로 키우고 T1, T2를 f로 나눈 설정입니다.
- **η**: 신호 비율입니다. 기록 분포에서 이상 분포가 차지하는 몫입니다. 나머지는 키와 무관한 배경입니다.
- **규칙 R, 규칙 S**: 인증 규칙입니다. 규칙 R의 거짓 인증 상한은 대표본 근사입니다. 규칙 S의 상한은 유한표본 증명입니다.
- **N90, N_T**: N90은 가장 불리한 키에서 P(인증) ≥ 0.9가 되는 키당 샷 수입니다. N_T는 캠페인에서 표적 회로마다 쓰는 샷 수입니다.
- **KAT**: 알려진 키로 같은 파이프라인을 돌리는 점검 회로입니다. KAT 관문은 KAT 결과로 캠페인을 계속할지 정하는 단계입니다.
- **PUB, sub-job**: PUB은 한 job 안의 (회로, 샷 수) 묶음입니다. sub-job은 IBM이 과금 오버헤드를 매기는 실행 단위입니다. 예산은 "job당 sub-job 하나"와 "PUB마다 sub-job 하나" 두 가정으로 계산합니다.
- **W6a, W6b, W7, V-eval2**: 작업 트랙 이름입니다. W6a는 규칙 S의 검정력, W6b는 L-direct 납품, W7은 캠페인 v3, V-eval2는 M4R 독립 판정을 맡았습니다.
- 전체 용어는 [보고서 §0.3](research/r6_m4_redesign/REPORT_M4_재설계.md#03-용어)에 있습니다.

### 핵심 수치

값은 `paper/numbers_manifest.json`의 매크로에서 가져옵니다. 매크로마다 근거 파일과 키 경로가 적혀 있습니다.

| 항목 | 값 | 조건 |
|:--|:--|:--|
| CZ 수 (키당 회로) | 원본 2,412 → L-direct 509–530, H-direct 323–337 | 원본은 키 7 회로 하나입니다. 재설계는 T5 레이아웃, (4,4)입니다. 범위는 키 10개의 최소–최대입니다. |
| 키당 거짓 인증 상한 | ≤ 9.0 × 10⁻⁷ (기준 ≤ 10⁻⁶) | 규칙 S, α₁ = α₂ = 10⁻⁷. 데이터 법칙이 클래스 (i)(독립동일 곱 법칙) 또는 (ii)(진짜 키의 여유가 음수가 아님)에 속할 때만 성립합니다. 하드웨어 법칙이 여기에 속하는지는 보이지 않았습니다. 표적 10개를 합한 상한은 9.0 × 10⁻⁶입니다. |
| K-median 최소 P(인증), N = 6,144 | 1.0000 | 키별 추정값의 최솟값입니다. 키당 10,000회 몬테카를로입니다(V-eval2, L-direct). N = 5,120에서는 0.9979입니다. |
| 최악 키 N90 (K-median, 규칙 S) | L-direct 3,370, H-direct 1,046 | 키당 샷 수입니다. 시뮬레이션 법칙에 맞춘 표본 내 값입니다(W6a). H-direct는 M4R 판정 대상이 아닙니다. |
| 등록 절차 P(표적 10개 모두 인증) | K-median 1.0000 (Wilson 하한 0.9996), K-layered 0.9978, K-median ×1.5 0.0000 | L-direct 적응형 캠페인 v3, 시나리오당 10,000회(W7). V-eval2 재구현의 K-median 값은 1.0000입니다. ×1.5에서는 거짓 인증 없이 멈춥니다(STOP). |
| 허용 최악 QPU 경로 | 기준 모형 188.6 s (job당 sub-job 하나), 228.6 s (PUB마다). 비관 모형 373.3 s (job당 sub-job 하나), 473.3 s (PUB마다) | 한도는 480 s(600 s의 80%)입니다. R5 시간 모형(가정)의 값이고, 보정 샷을 포함합니다. 실제 샷당 비용이 문턱을 넘으면 허용 최악 경로가 한도를 넘습니다. 오버헤드 2 s 가정의 문턱은 job당 sub-job 하나이면 0.821 ms, PUB마다이면 0.751 ms입니다. 오버헤드 5 s이면 각각 0.790 ms, 0.614 ms입니다. R5 기록값(출처 미상)은 1.03–1.28 ms입니다. 이 값은 위 문턱보다 모두 큽니다. |
| H-direct 고정 N_T = 8,192 계획 비용 | 기준 모형 49.0 s (job당 sub-job 하나), 비관 모형 198.3 s (PUB마다) | M4H 주 설계의 계획입니다. KAT 관문을 포함한 끝에서 끝까지 성능은 M4H에서 검증합니다. |
| 귀무 시행의 거짓 인증 | V-eval2 800,000회 중 0회, W6a 1.23 × 10⁷회 중 0회 | 귀무는 균일, 주변분포 곱, 다른 키 회로입니다. 캠페인 v3 절차와 L-direct 고정 N 시뮬레이션의 표 2,151,124개에서도 거짓 인증은 0회입니다(W7). 그림 5(a)의 합계에는 H-direct 고정 N 표도 들어 있습니다. 상한 수준(9.0 × 10⁻⁷)은 몬테카를로로 확인할 수 없습니다. 그래서 이 수치는 일관성 점검입니다. |
| Aer 대 dmsim 차이 (L-direct, K-median) | 캠페인 N = 6,144, 8,192에서 각각 \|ΔP(인증)\| = 10⁻⁴, 0. 가파른 구간 최대 0.041(허용 0.05). \|Δη\| 최대 0.0009(V-eval2 자체 Aer, K-median) | V-eval2가 로더, 규칙 S, Aer 회로를 다시 구현했습니다. 두 경로는 같은 잡음 모형 정의를 씁니다. 그래서 구현만 확인합니다. H-direct는 아직 규칙 S 기준으로 Aer와 비교하지 않았습니다. |
| M4H 끝에서 끝까지 (캠페인 v4) | — (진행 중) | 최종 판정 전에는 중간 결과를 싣지 않습니다. |

### 그림

그림은 `paper/figures/`에 있고, 모두 시뮬레이션 결과입니다. 캡션은 `figures/manifest.json`의 초안과 그림 내용을 짧게 옮긴 것입니다.

#### 그림 1. 개념: 동적 회로와 블라인드로 설계한 인증 절차

![개념: 동적 회로와 블라인드로 설계한 인증 절차](research/r6_m4_redesign/paper/figures/fig1_concept.png)

(a) 제어 큐비트 하나를 재활용하는 반고전 위상 추정 회로입니다. 앞 4단계(a-단계)는 G의 배수를, 뒤 4단계(b-단계)는 Q = [d]G의 배수를 같은 4큐비트 점 레지스터에 더합니다. 단계마다 중간 측정, 피드포워드 위상 보정, 조건부 리셋을 씁니다. (b) 인증 절차입니다. KAT 관문, KAT 데이터로만 정한 샷 수, 블라인드로 설계한 표적 실행, 분석자의 규칙 S, 봉인 대응표를 가진 심판 순서로 이어집니다.

#### 그림 2. 자원: CZ 수와 손익분기

![자원: CZ 수와 손익분기](research/r6_m4_redesign/paper/figures/fig2_resources.png)

(a) 키당 회로의 CZ 수입니다. 원본은 2,412개입니다(키 7만). 판정 설계 L-direct는 509–530개입니다. 하드웨어 권고 설계 H-direct는 323–337개입니다. 빗금 친 L-merged는 회로에서 키가 드러나므로 판정에 쓰지 않습니다. (b) H-direct에 항등 CZ 쌍을 넣어 키울 때 규칙 R의 최악 키 N90입니다. K-median에서 N90 기준선(2,048, 8,192)과 만나는 CZ 수는 약 423, 737입니다. 이 손익분기는 규칙 S로 다시 계산하지 않았습니다.

#### 그림 3. 규칙 S의 검정력

![규칙 S의 검정력](research/r6_m4_redesign/paper/figures/fig3_power.png)

규칙 S로 정답 키가 인증될 확률을 키당 샷 수 N에 대해 그렸습니다. 굵은 선은 최악 키입니다. 가는 선은 키별 몬테카를로 점입니다. 최악 키 N90은 K-median에서 L-direct 3,370, H-direct 1,046입니다. K-layered에서는 L-direct 10,554, H-direct 2,139입니다. 모두 시뮬레이션 법칙에 맞춘 표본 내 값입니다. H-direct는 M4R 판정 대상이 아닙니다.

#### 그림 4. 잡음 열화와 클래스 (ii) 여유

![잡음 열화와 클래스 (ii) 여유](research/r6_m4_redesign/paper/figures/fig4_margins.png)

모든 오류율을 K-median의 f배로 키울 때 키 10개 중 가장 작은 클래스 (ii) 여유입니다. 음수 구간(분홍)에서는 거짓 인증 상한이 성립하지 않습니다. L-direct의 동결 통계량은 ×3까지 양수입니다. ×4에서는 키 5개의 여유가 음수입니다. 처음 제안한 통계량 g는 ×2에서 이미 키 8개의 여유가 음수입니다.

#### 그림 5. 캠페인 운용 특성과 QPU 예산

![캠페인 운용 특성과 QPU 예산](research/r6_m4_redesign/paper/figures/fig5_campaign.png)

(a) 표적 10개가 모두 인증될 확률입니다. 등록된 L-direct 적응형 캠페인 v3는 K-median 1.0000, K-layered 0.9978입니다. 이 절차는 ×1.5 이상에서 인증 없이 멈춥니다. H-direct 고정 N = 8,192 계획은 ×1.5에서도 1.000입니다(키당 2,000회, 표적만, KAT 관문 제외). H-direct는 M4R 판정 대상이 아닙니다. (b) 캠페인 경로별 모형 QPU 시간입니다. 허용된 최악 경로는 기준 모형 188.6 s입니다. 비관 모형, PUB마다 sub-job 가정에서는 473.3 s입니다. 두 값 모두 한도 480 s 아래입니다. job별 max_execution_time 상한은 그림에 없습니다.

#### 그림 6. 독립 재시뮬레이션: Aer 대 dmsim

![독립 재시뮬레이션: Aer 대 dmsim](research/r6_m4_redesign/paper/figures/fig6_agreement.png)

(a) Aer 데이터와 dmsim 정확 법칙에서 얻은 규칙 S 인증 확률의 차이입니다(L-direct). 캠페인 N = 6,144, 8,192(K-median)에서 차이는 각각 10⁻⁴, 0입니다. 가파른 구간에서도 최대 0.041입니다(허용 0.05). (b) 신호 비율 추정의 차이입니다. \|Δη\|는 V-eval2 자체 Aer, K-median에서 최대 0.0009입니다. 자체 Aer의 K-layered 점은 이 값에 들지 않습니다. W6b 파일 전체에서는 최대 0.0012입니다. 두 시뮬레이터는 같은 잡음 모형 정의를 씁니다. 그래서 이 비교는 구현만 확인합니다.

#### 그림 7. 귀무 검정

![귀무 검정](research/r6_m4_redesign/paper/figures/fig7_nulls.png)

세 귀무(균일, 주변분포 곱, 다른 키 회로)에서 두 검정의 최대 로그 e-값을 문턱 16.118 nats와 비교했습니다. 원은 독립성 검정이고, 네모는 최선의 틀린 키 쌍 검정입니다. 모든 행에서 둘 중 하나는 늘 문턱 아래였습니다. 거짓 인증은 V-eval2 800,000회 중 0회, W6a 1.23 × 10⁷회 중 0회입니다.

### 해석 결정과 한계

- M4R 판정에는 해석 결정 7개를 썼습니다. 모두 자동승인입니다. 사용자의 사후 확인은 아직 없습니다. 그중 판정에 실질적인 영향을 줄 수 있는 것은 결정 2, 3, 7입니다. 기준보다 더 엄격하게 적용한 것은 결정 4, 6입니다. ([결정 보완 표](research/r6_m4_redesign/MILESTONE.md#결정-보완-자동승인-2026-12-07-보고서-검토-2라운드-뒤))
- 모든 결과는 가정 잡음 모형의 시뮬레이션입니다. 크로스토크, 누설, 결맞는 오류, 드리프트는 모형에 없습니다. 하드웨어 성공을 보장하지 않습니다.
- 암호 해독이 아닙니다. 오라클을 만들려면 점 11개를 고전적으로 열거해야 합니다.
- 독립 검증과 보고서 검토는 모두 같은 모델(Claude)의 에이전트가 했습니다. 맥락, 코드, 데이터 수준의 분리이며, 모델 수준의 독립은 아닙니다.
- 규칙 S 증명(`w6_rigorous/THEOREM.md`)은 사람이나 외부 기관이 검토하지 않았습니다.
- 현재 파일 ID는 키와 연결되어 모두 노출된 것으로 봅니다. 블라인드 실행에는 새 ID와 분석자 격리가 필요합니다. 이것은 캠페인 v4의 일입니다.
- 예산 한도는 R5 시간 모형의 예측입니다. 실제로 지출을 끊는 것은 job별 max_execution_time 등록값입니다. 캠페인 v3에서 앞선 job들도 각자 상한까지 쓰면(합계 156 s), N_T ≥ 20,480에서 상한의 합은 487–710 s입니다. 이 값은 한도 480 s보다 큽니다. 상한의 합이 600 s를 넘는 경우도 있습니다. 캠페인 v4에서 고칩니다(M4H 기준 H4).
- 전체 한계 목록은 [보고서 §7.2](research/r6_m4_redesign/REPORT_M4_재설계.md#72-한계--이-판정이-말하지-않는-것)에 있습니다.

### 문서 안내

- [`REPORT_M4_재설계.md`](research/r6_m4_redesign/REPORT_M4_재설계.md): M4 재설계 보고서(목표, 결과, 한계, 후속 작업).
- [`MILESTONE.md`](research/r6_m4_redesign/MILESTONE.md): M4R 기준 A–G, 판정 기록, 해석 결정 표.
- [`MILESTONE_H.md`](research/r6_m4_redesign/MILESTONE_H.md): M4H 기준 H1–H8과 자동승인 결정.
- [`paper/`](research/r6_m4_redesign/paper/): 논문 LaTeX 초안(`main.tex`), 수치 매크로(`numbers.tex`, `numbers_manifest.json`), 그림(`figures/`), 생성 스크립트(`scripts/`).
- [`REPORT_v5_재검증과_연구진행.md`](REPORT_v5_재검증과_연구진행.md): 원본 패키지 재검증 종합 보고서.

마지막 갱신: 2026-12-07. 생성: `tools/update_readme.py`. 근거: `research/r6_m4_redesign/paper/numbers_manifest.json`(매크로 590개), `research/r6_m4_redesign/paper/figures/manifest.json`(그림 7개). M4H 최종 판정: 없음(진행 중).
<!-- RESULTS:END -->

## 구조

| 경로 | 내용 |
|:--|:--|
| `REPORT_v5_재검증과_연구진행.md` | 재검증 종합 보고서(M1–M9 판정, 새 결과, 수정 로드맵) |
| `original/` | 사용자 제공 원본 패키지(수정하지 않음) |
| `research/r1_qasm_audit` | M4 QASM 파싱, 오라클 검증, 정확 분기 잡음 시뮬레이터 |
| `research/r2_decoder_model` | 올바른 측정 모델, 주변분포 정리, 블라인드 디코더 |
| `research/r3_oracle_resources` | d를 쓰지 않는 룩업 오라클 합성과 자원 추정 |
| `research/r4_subblock_math` | M1·M3·M6 수학, SAT 최소 합성, 불일치 목록 |
| `research/r5_context` | IBM·문헌 사실, 예산 모델, 워크벤치 감사 |
| `research/r6_m4_redesign` | M4 재설계. 보고서 `REPORT_M4_재설계.md`, 공통 규약 `SPEC.md`, M4R 판정 기준 `MILESTONE.md` |
| `research/r6_m4_redesign/SPEC_v4.md`, `MILESTONE_H.md` | 캠페인 v4 규약과 M4H 판정 기준(하드웨어 실행 준비의 시뮬레이션 증명) |
| `research/r6_m4_redesign/w1a_direct` – `w5_campaign` | 1차 반복: 블록 합성(L-direct, L-conj·L-merged, R-변형), 디코더와 규칙 R, 조립·잡음 평가, 캠페인 v2 |
| `research/r6_m4_redesign/w6_ldirect`, `w6_rigorous`, `w7_campaign` | 2차 반복: L-direct 납품, 규칙 S 증명·검정력, 캠페인 v3 |
| `research/r6_m4_redesign/w8_hdirect` – `w11_campaign_v4` | M4H 작업: H-direct 납품과 대조 회로, 규칙 S v3, 실행·분석·심판 도구, 캠페인 v4. 진행 중이며 일부 디렉터리는 아직 없습니다 |
| `research/r6_m4_redesign/verification` | 독립 검증: `v_synth`, `v_eval`, `v_eval2`(M4R 판정), `v_proof`, `orch_recheck`. M4H 검증 `v_proof2`, `v_eval3`은 진행 중입니다 |
| `research/r6_m4_redesign/paper` | 논문 LaTeX 초안(`main.tex`), 근거 파일에서 만든 수치 매크로(`numbers.tex`, `numbers_manifest.json`), 그림(`figures/`), 생성 스크립트(`scripts/`) |
| `research/r7_literature` | 선행연구 조사(DOI 확인, 오픈 액세스 경로) |
| `third_party/figures4papers_skill` | 그림 양식 참고 문서(figures4papers, Chen Liu, CC BY-NC 4.0). 코드는 복사하거나 실행하지 않습니다 |
| `tools/autosync.sh` | 변경 사항 자동 커밋·푸시 스크립트 |
| `tools/update_readme.py` | 이 README의 "연구 결과" 블록을 근거 파일에서 다시 만드는 스크립트 |

## 재현 환경

Python 3.11 가상환경을 만들고 아래 패키지를 설치합니다. 각 트랙의 재현 명령은 `research/<트랙>/RESULTS.md`에 있습니다.

```bash
uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python numpy scipy sympy matplotlib qiskit qiskit-aer qiskit-qasm3-import z3-solver python-sat mqt.qcec pyzx
```

## 결과 다시 만들기

"연구 결과" 블록은 근거 파일에서 만듭니다. 순서는 다음과 같습니다.

1. 수치 매크로와 그림을 만듭니다. `build_all.sh`는 `make_numbers.py`, 그림 스크립트, 출력 검사를 차례로 실행합니다.
2. README의 "연구 결과" 블록을 다시 씁니다. HTML 주석 표시 `RESULTS:BEGIN`과 `RESULTS:END` 사이만 바뀝니다.

```bash
research/r6_m4_redesign/paper/scripts/build_all.sh
.venv/bin/python -I tools/update_readme.py                 # 날짜를 정하려면 --date YYYY-MM-DD
.venv/bin/python -I tools/update_readme.py --dry-run       # README를 바꾸지 않고 블록만 출력
```

- 블록의 수치는 모두 매크로나 근거 파일에서 옵니다.
- 경고가 하나라도 있으면 README를 바꾸지 않고 종료 코드 3으로 끝납니다. `--allow-warnings`를 주면 경고가 있어도 쓰고, 없는 값은 "—"로 표시합니다.
- 그림 manifest가 없거나 그림이 하나라도 빠져 있으면 README를 바꾸지 않고 종료 코드 2로 끝납니다. `build_all.sh`가 도는 동안에는 이렇게 끝날 수 있습니다.
- M4H 판정은 세 조건이 모두 맞을 때만 들어갑니다. `verification/v_eval3/results.json`의 status가 `final`이어야 합니다. 판정 문자열이 REACHED, NOT REACHED, 도달, 미도달 중 하나와 정확히 같아야 합니다. `MILESTONE_H.md`의 판정 기록에 같은 판정이 있어야 합니다. 두 판정이 다르면 README를 바꾸지 않고 종료 코드 2로 끝납니다.
- 진행 중인 중간 결과는 쓰지 않습니다.
- `--date`를 주지 않으면, 날짜 말고 바뀐 것이 없을 때 "마지막 갱신" 날짜를 그대로 둡니다.

## 주의

- 하드웨어 잡음 수치는 공개 자료에 근거한 가정입니다.
- IBM Quantum에 제출한 작업은 없습니다.
- 모든 회로는 11원소 군에서 동작하는 하드웨어 벤치마크입니다. 암호 해독 시연이 아닙니다.
