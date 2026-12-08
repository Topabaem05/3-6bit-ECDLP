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
- **M4H 최신 판정 — 최종 동결 캠페인 v4.3.2 모형 안 조건부 도달 (`V-eval8`, `package_ready: true`, `AUDIT SOUND`, 시뮬레이션).** 최종 동결 등록 `w17_campaign_v4_3_2/campaign_v4_3_2.json`(sha256 `cfc2a6b2…13fda95`, 총 78핀, 단일 `USER_PACKAGE` 37파일 `tree_digest = a40e48ce…`, 이론 보충 `THEOREM_v4_3_2.md` sha256 `7285321b…`)이 독립 재검증 **V-eval8**에서 기준 H1–H8 전원 충족, 소박한 운영자 리허설 `PASS`(Blocker 0 / Major 0 / Nit 0 / 추측 0건, 의무 리허설 41/41분기 `B01–B44`·`package_all` 39/39 `ok: true`), 세 렌즈 적대적 감사 **`SOUND`**(Blocker 0 / Major 0 / Nit 3, 직전 V-eval7 지적 10/10 전수 해소)으로 **`REACHED (in-model, conditionally)`** 판정을 받았습니다(IBM 제출 0건). 단, 이는 가정 잡음 모형 안의 시뮬레이션 증명이며, 실제 IBM 장치 성공이나 사용자 전용 준비(runtime `0.51.0` 설치·자격 증명·저장소 밖 재블라인드·공개 기록·제출) 완료를 뜻하지는 않습니다. 기준과 결정은 자동승인으로 정했습니다. 사용자의 사후 확인은 아직 없습니다.
- **M4H 개정 이력 (rev 1 → v4.1 → v4.2 → v4.3 → v4.3.1 → v4.3.2).** 캠페인 v4 개정 1(`6763d569…`, V-eval3 도달)은 공통 키 무관 잡음 누설(83,590캠페인 중 85건)로 대체되었고, v4.1(`ef50bd3b…`, V-eval4 조건부 충족)은 `Fable 5.2 Max` 평가에서 하드웨어 패키지가 **not sound**였습니다. 이어진 v4.2(`6a727dda…`)는 V-eval5에서 **미도달**했습니다(미보정 탐침 규칙 F8로 K-median ×1.5가 0.3591로 하락, 바이트코드 우회 및 멈춘 시도 σ 누설, 패키지 결함 6건 P1–P6·운영자 추측 8건 G1–G8). 결정 H-D8의 v4.3(`668b8444…`, 76핀·36파일)은 V-eval6에서 기준 완화 없이 모형 안 조건부 도달·`package_ready: true`를 이뤘으나 감사 `SOUND WITH ISSUES`(Major 9건·`H4-F1`)가 남았습니다. 결정 H-D8a의 v4.3.1(`17bec9b8…`, 77핀·37파일)은 V-eval7에서 `H4-F1` 86/86·`prejob_v431.py` 10,000회 패리티 0차이·`L2-M2`를 확인한 한편, 감사가 실제 결함 2건(`V7-L2-M1` fail-open `export_check`, `V7-L3-M1` 동결 전 V-eval7 과거형 서술)을 적발했습니다. 결정 H-D8b의 최종 동결 v4.3.2(`cfc2a6b2…`)는 앞선 디렉터리를 불변 보존한 채 V-eval7 지적 10/10을 전수 해소해 V-eval8 `AUDIT SOUND`에 도달했습니다.
- **고해상도 H7+ 독립 검증 (`v_h7plus_check`: CONFIRMED) 및 R9 모형 밖 강건성 (`REPORT_R9.md`).** `v_h7plus_check`는 39구성(180M Aer 샷)에서 `|Δη| ≤ 0.000472`, 가파른 58점에서 `|ΔP| ≤ 0.01435`, N = 8,192에서 `|ΔP| = 0.0000`, 사전 job 문턱 92/193/192 정확 일치를 확인했습니다(생산자 부차 결론 F3는 비확인). R9 독립 검증은 결맞음(`PARTLY CONFIRMED`), 크로스토크(`CONFIRMED`), 장치 편차(`PARTLY CONFIRMED`) 실패가 모두 거짓 인증 없는 안전 실패임을 보이고, 모형 기반 Heron r2 첫 시도 성공률을 선별일 65–85%·통상 비선별일 35–65%·악조건일 <5–30%로 추정합니다. 예외로 Job B 단일 PUB 판독 판별기 고장(e01 ≥ 0.45)은 중복 키 차단 후에도 0.20%–0.80% 잔여 거짓 인증을 남기며, 표적 전용 키 무관 잡음(440/500, 결합 무작위화 p ≤ 10⁻⁶ 기준 0)과 함께 알려진 한계로 기록합니다.
- **교차 모델 AI 검증 계보.** v4.2까지 생산과 검증은 Claude Opus 5.5 별도 세션들이 맡았고(v4.1에 Fable 5.2 Max 읽기 전용 평가), 2026-12-08 주간 한도 도달 이후 Antigravity (Gemini 4)가 인수인계받아 v4.3·V-eval6·`v_h7plus_check`·R9 마무리·v4.3.1·V-eval7·v4.3.2·V-eval8을 완료했습니다(v4.3–v4.3.2에 대한 Fable 5.2 Max 재검토와 사람 검토는 없음).
- **H-direct의 위치.** H-direct는 M4R 판정 대상이 아닙니다. M4H에서 치환표 열쇠 컴파일러로 다시 컴파일했고(기준 H1), 규칙 S 아래의 Aer 재시뮬레이션(H7·`v_h7plus_check`)과 등록 절차 전체의 끝에서 끝까지 성능(H3)을 판정했습니다.
- **공개 소형 키 주장 재평가 (후속 연구 F1).** 공개 코드와 데이터로 주장 5개(출처 4곳)를 다시 평가했습니다. 우리 기준(미리 정한 검정, 주장당 거짓 인증 확률 10⁻⁶ 이하)으로 인증되는 키는 없습니다. 주장 4개에서는 회로 상수가 키(이산로그)에서 계산됩니다. 공개된 하드웨어 샷 데이터에서는 키 정보를 찾지 못했고, Lelli와 TEYGU는 샷 단위 데이터를 공개하지 않았습니다. 이것은 공개 코드와 데이터에 대한 사실이며, 하드웨어 실행이 실패했다는 뜻은 아닙니다. 해석은 논문에서 우리 해석으로 표시했습니다.
- **원본 패키지 대비 핵심 변화.**
  - 같은 키(d\* = 7) 회로의 CZ 수: 원본 2,412개 → L-direct 522개(원본의 약 4.6분의 1) → H-direct 330개.
  - 원본 회로의 신호 비율 η는 R1의 잡음 설정 96개 모두에서 0.0144 이하였습니다. 이 수준에서는 예산 안에 인증할 수 없었습니다.
  - 재설계 회로(L-direct)를 K-median 잡음, 키당 6,144샷으로 시뮬레이션했습니다. 키별 인증 확률 추정값의 최솟값은 1.0000입니다(키 10개, 키당 10,000회 몬테카를로).
  - 거짓 인증 상한을 대표본 근사(규칙 R)에서 유한표본 증명(규칙 S)으로 바꿨습니다.
  - 블라인드로 설계한 절차(KAT 관문, 카나리아, 봉인 대응표를 가진 심판)를 캠페인 v3로 사전 등록했습니다. 캠페인 v4는 표적 데이터 전에 동결했고, 분석 도구는 허용 목록 파일만 있는 빈 디렉터리에서 돌았습니다(기준 H6). 역할 분리는 아직 없습니다.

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
- **KF, KF-G**: KF는 표적과 배치가 같지만 키가 없는 대조 회로입니다. KF-G는 KF 데이터에 대한 일반 대립가설 독립성 e-값 관문으로, 캠페인 v4.1에서 더했습니다. 둘 다 캠페인을 멈추게만 할 수 있습니다.
- **(C_τ)**: 표적 데이터 전의 정보가 주어졌을 때 표적 데이터가 클래스 (i) 또는 (ii)의 법칙을 따른다는 가정입니다. 캠페인 v4 전체의 키당 상한은 이 가정 아래에서 성립합니다.
- **V-eval3–V-eval8, V-proof2, V-F1, V-F1b, R9**: 각 개정(v4 rev 1, v4.1, v4.2, v4.3, v4.3.1, 최종 동결 v4.3.2)의 독립 검증자·증명 검토·공개 주장 재평가 검증자·모형 밖 강건성 연구입니다. v4.2까지는 Claude 별도 세션, v4.3 V-eval6·`v_h7plus_check`·R9 마무리·v4.3.1 V-eval7·v4.3.2 V-eval8은 Antigravity(Gemini) 세션이 수행했습니다.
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
| H-direct 고정 N_T = 8,192 계획 비용 | 기준 모형 49.0 s (job당 sub-job 하나), 비관 모형 198.3 s (PUB마다) | M4H 주 설계의 계획입니다. KAT 관문을 포함한 끝에서 끝까지 값은 아래 M4H 행에 있습니다. |
| 귀무 시행의 거짓 인증 | V-eval2 800,000회 중 0회, W6a 1.23 × 10⁷회 중 0회 | 귀무는 균일, 주변분포 곱, 다른 키 회로입니다. 캠페인 v3 절차와 L-direct 고정 N 시뮬레이션의 표 2,151,124개에서도 거짓 인증은 0회입니다(W7). 그림 5(a)의 합계에는 H-direct 고정 N 표도 들어 있습니다. 상한 수준(9.0 × 10⁻⁷)은 몬테카를로로 확인할 수 없습니다. 그래서 이 수치는 일관성 점검입니다. |
| Aer 대 dmsim 차이 (L-direct, K-median) | 캠페인 N = 6,144, 8,192에서 각각 \|ΔP(인증)\| = 10⁻⁴, 0. 가파른 구간 최대 0.041(허용 0.05). \|Δη\| 최대 0.0009(V-eval2 자체 Aer, K-median) | V-eval2가 로더, 규칙 S, Aer 회로를 다시 구현했습니다. 두 경로는 같은 잡음 모형 정의를 씁니다. 그래서 구현만 확인합니다. H-direct의 Aer 비교(M4H 기준 H7)는 아래 M4H 행에 있습니다. |
| M4H 끝에서 끝까지 (캠페인 v4 개정 1, H3) | K-median 1.0000, K-layered 1.0000, ×1.5 1.0000 (Wilson 하한의 최솟값 0.9996); ×2 0.0000. 모든 설정의 캠페인 42,000회 중 거짓 인증 0회 | 등록 절차 전체(관문, KF, 카나리아, 복제 KAT)를 시나리오당 10,000회 시뮬레이션했습니다(V-eval3). 기준은 각각 0.99, 0.95, 0.90 이상입니다. ×2에서는 인증 없이 끝나며 거짓 인증도 없습니다. |
| M4H 거짓 인증 통제 (H5) | 키당 상한 9.0 × 10⁻⁷; 귀무 표 400,048개 중 거짓 인증 0회(병렬 판정은 2,100,000개 중 0회) | 상한은 가정 (C_τ) 아래의 증명입니다(V-proof2 검토). 귀무는 균일, 주변분포 곱, 다른 키 회로, KF 법칙입니다. 두 검증은 코드와 표본 수가 달라 값이 다릅니다. |
| M4H 예산 (H4) | job 상한 합 최대 469 s (한도 480 s) | 허용 경로 2개의 max_execution_time 합입니다. 샷당 비용이 2.175 ms를 넘으면 job이 상한에서 끊기고 결론 없음으로 끝납니다. IBM이 상한을 모형대로 지키는지는 확인하지 않았습니다. |
| M4H Aer 대 dmsim (H-direct, H7) | \|Δη\| 최대 0.0012; 가파른 구간 \|ΔP(인증)\| 첫 계산 최대 0.0495, 표를 늘린 재계산 0.036 (허용 0.05) | 여유가 작습니다. 두 경로는 같은 잡음 모형 정의를 쓰므로 구현만 확인합니다. |
| 캠페인 v4.2 (V-eval5, 미도달) | K-median 0.9986, K-layered 0.9990, ×1.5 0.3591 (기준 0.90); 패키지 결함 6건(P1–P6), 추측 8건(G1–G8) | 등록 `6a727dda…`. 탐침 규칙 F8 미보정으로 ×1.5에서 6,408건 조기 정지(탐침 제외 시 0.9999), 바이트코드 우회 및 멈춘 시도 σ 누설로 H2·H3 미충족. |
| 동결 캠페인 v4.3 끝에서 끝까지 (V-eval6, H3) | K-median 1.0000, K-layered 1.0000, ×1.5 0.9999 (Wilson 하한 0.9994); ×2 0.0000; 90,000캠페인 중 거짓 인증 0회 | 등록 `668b8444…`(36파일 `USER_PACKAGE`). 결정 H-D8 F8 재보정(모서리 오정지 상한 0.00910 ≤ 0.01)으로 ×1.5 완전 회복. |
| 동결 캠페인 v4.3 예산·통제·보안·리허설·감사 (V-eval6) | 최악 상한 합 458 s(사전 job 35 s 포함, 한도 480 s); 귀무 418,000표 거짓 인증 0회; 오류 28,000캠페인 거짓 인증 0회; 변조 36/36 차단; C++ SHA-256 43,545,600회 열거 복원 0건; 리허설 PASS(추측 0건); 감사 SOUND WITH ISSUES(Blocker 0 / Major 9 / Nit 12) | H1 TVD 1.77 × 10⁻¹⁵, H6 C3 변이 56/56 거부·위반 0건, `p = NOT COMPUTED` 안전 폴백 확인. H4는 IBM의 `max_execution_time` 5 s(P2 1 s) 내 준수 가정, H5는 (C_τ)·(INT) 가정. |
| 캠페인 v4.3.1 (V-eval7, H-D8a) | H3 직접 30,000캠페인 1.0000/1.0000/1.0000(거짓 0); `H4-F1` 86/86 차단; `prejob_v431.py` 10,000회 패리티 0차이·비유한 15/15 차단; 변조 66/66; 리허설 PASS(40/40분기); 감사 SOUND WITH ISSUES(Blocker 0 / Major 2 / Nit 7) | 등록 `17bec9b8…`(77핀·37파일). V-eval6 지적 23/26건 해소 확인, 감사가 실제 결함 `V7-L2-M1`·`V7-L3-M1` 적발 → v4.3.2 패치 근거. |
| 최종 동결 캠페인 v4.3.2 (V-eval8, H-D8b, AUDIT SOUND) | 최악 상한 합 458 s(사전 job 35 s 포함, 예비+안전 479 s ≤ 480 s); `V7-L2-M1` 단위 공격 17/17 차단; 경로·하드링크 30/30(+감사 19/19) 거부; 변조·`.pyc` 45/45 차단(카나리아 0); `C++17` SHA-256 σ-열거 500,774,436회 실제 적중 0건(대조군 82/82); 리허설 PASS(41/41분기 `B01–B44`, `package_all` 39/39, Blocker 0/Major 0/Nit 0/추측 0); 감사 **SOUND**(Blocker 0/Major 0/Nit 3) | 등록 `cfc2a6b2…`(78핀·37파일 `USER_PACKAGE` `tree_digest = a40e48ce…`, `THEOREM_v4_3_2.md` `7285321b…`). 누설 0/41, H6 위반 0, V-eval7 지적 10/10 전수 해소(잔여 비악용 Nit `V8-L1-N1`·`V8-L2-N1`·`V8-L2-N2`). |
| 고해상도 H7+ 독립 검증 (`v_h7plus_check`, CONFIRMED) | 39구성(180M 샷) \|Δη\| ≤ 0.000472; 가파른 58점 \|ΔP\| ≤ 0.01435; N = 8,192 \|ΔP\| = 0.0000; 규칙 재채점 불일치 0/232,000 | 사전 job 문턱 92/193/192 정확 일치(72구성, χ² p = 0.834). 확인 항목 13개 중 12개 일치; 생산자 부차 결론 F3(CRN 과소추정)는 비확인(비율 1.263 / 0.978). |
| 모형 밖 강건성·예비 설계·표준 경계 (R9, `REPORT_R9.md`) | Heron r2 모형 기반 첫 시도 성공률 선별일 65–85% / 통상 35–65% / 악조건 <5–30%; 크로스토크 f_eq = 1.16 ×1.5 0.563 / f_eq = 1.42 0.000; 편차 H8 0.868 → H9s 0.925 (`KF0` AUC 0.93); 국소 판독 고장 e01 ≥ 0.45 잔여 거짓 인증 0.20%–0.80% | 검증자 확인값 기준(결맞음·편차는 `PARTLY CONFIRMED`). L-direct 고정 N = 8,192는 K-layered 0.0482·×1.5 0.000로 예비 경로 불가. 하드웨어 표준 경계는 낙관 블록 B_opt r = 13(c* ≥ 1.5 ms 또는 검증 블록 B_cons는 r = 11, r ≥ 17 불가). |
| 키 무관 잡음, 표적 회로에만 (시뮬레이션) | 캠페인 1,000회 중 거짓 인증 1,000회 (복사 세기 0.2, v4 + KF-G) | 일부러 구성한 잡음 법칙이며 하드웨어 근거는 없습니다. 클래스 (i)/(ii) 밖이라 상한이 적용되지 않고, KAT·KF·보정 회로에는 걸리지 않으므로 v4와 v4.1의 관문이 보지 못합니다. 이를 막은 프레임 검사는 비용과 증명 범위 때문에 채택하지 않았습니다(결정 H-D6). |
| 공개 주장 재평가: Tippeconnic (5비트, 6비트) | 무잡음 회로에서 주장한 키의 확률 0(저자 디코딩); 두 레지스터 의존의 순열 p = 0.696, 0.942; 신호 비율 상한 0.0030, 0.0015 (95% 상한) | 오라클의 상수가 키의 이산로그에서 계산됩니다. 저자의 목록 기준은 같은 데이터에서 후보 키 32개 중 32개, 64개 중 49개가 통과합니다. 인증되는 키는 없습니다. 상한보다 작은 신호는 배제하지 않습니다. |
| 공개 주장 재평가: Lelli, TEYGU, Aoki(geoAlpine) | TEYGU: 키 6개 중 인증 가능 0개(공개 요약으로 가능한 가장 작은 p = 1.4 × 10⁻³) | Lelli: 색인 인코딩 전략에서 회로 상수가 d이고, 샷 데이터가 공개되지 않았습니다. TEYGU: 오라클은 Q만 쓰고, 계수가 공개되지 않았습니다. 이것이 디코딩된 키가 틀렸다는 뜻은 아닙니다. geoAlpine: 회로 상수가 키에서 계산되고, IBM 하드웨어 데이터에서 참 키 방향의 의존을 찾지 못했습니다. 우리 규칙은 참 키를 에뮬레이터 데이터에서, 데이터를 본 뒤 고른 분석으로만 인증합니다. |
| 공개 성공 기준의 귀무 통과율 | Tippeconnic 상위 100개 기준 97.2%(문헌 조사 때 계산; F1 재분석 96.9%–97.1%); Lelli 후보 기준 46%, 26%(16비트, 17비트) | 출력을 균일한 무작위 결과로 바꿨을 때 기준이 충족될 확률입니다(우리 계산, 저자의 기준을 우리가 읽은 대로). 이 기준들은 통계 검정으로 제안된 것이 아닙니다. |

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

#### 그림 8. 공개 소형 키 주장 재평가 (후속 연구 F1)

![공개 소형 키 주장 재평가 (후속 연구 F1)](research/r6_m4_redesign/paper/figures/fig8_reeval.png)

다른 연구의 공개 데이터와 코드를 다시 분석한 결과입니다(그들의 코드는 텍스트로만 읽고 실행하지 않았습니다). (a) 키 정보가 없는 데이터(균일 결과, 관측 주변분포 안의 치환, 키 무작위화 귀무, 키와 무관한 공통 복사 잡음)에서 각 주장의 성공 기준이 통과할 확률입니다. 음영은 우리 기준(주장당 10⁻⁶ 이하)이고, 실선은 규칙 S의 키당 상한 9.0 × 10⁻⁷입니다(클래스 (i)/(ii)에서만 성립). 균일 결과에서 Tippeconnic의 상위 100개 기준은 0.970, Lelli의 17비트 실행 기준은 0.264의 확률로 통과합니다. TEYGU의 전체 정답은 균일 결과에서 나오지 않지만, 공개 요약으로 얻을 수 있는 가장 작은 p 값은 1.4 × 10⁻³입니다. 마지막 행은 KAT 관문이 없는 규칙 S형 검정도 같은 복사 잡음에서 틀린 키를 0.365의 확률로 인증함을 보입니다(생산자 값 0.255). (b) 공개 데이터에서 키 정보를 찾는 검정의 순열 p 값입니다. Tippeconnic은 5비트 0.696, 6비트 0.942입니다. IBM 하드웨어 데이터에서는 참 키 방향의 신호를 찾지 못했습니다. ibm_fez 실행 하나는 두 레지스터가 의존하지만 가장 잘 맞는 키가 참 키가 아닙니다. Quantinuum H2-1E 자료는 에뮬레이터 출력입니다. Lelli와 TEYGU는 샷 단위 데이터를 공개하지 않아 신호 유무를 판단할 수 없습니다. 채운 표시는 검증자(V-F1, V-F1b), 빈 표시는 생산자 값입니다.

#### 그림 9. 키 무관 의존 스트레스 (캠페인 v4)

![키 무관 의존 스트레스 (캠페인 v4)](research/r6_m4_redesign/paper/figures/fig9_kfgap.png)

동결한 캠페인 v4 개정 1(H-direct, N_T = 8,192)에 키와 무관한 잡음을 넣고, 캠페인이 거짓 인증을 보고할 확률을 그렸습니다. (a) 모든 PUB에 걸리는 공통 복사 잡음(K-median)입니다. KAT 관문이 없으면 이 확률이 최대 0.998까지 오릅니다. 동결 v4와 v4 + KF-G (α_KF = 10⁻³)는 거짓 인증을 보고하지 않았습니다. (b) 모든 PUB에 걸리는 구성한 기록 사상입니다. 찾은 최악 칸(K-good, 세기 0.4725)에서 동결 v4는 캠페인 40,000회 중 264회(0.66%) 거짓 인증을 보고했고, KF-G를 더하면 보고하지 않았습니다. (c) 표적 회로에만 걸리는 잡음입니다. 세기 0.2에서 이미 v4와 v4 + KF-G 모두 캠페인 2,000회 중 2,000회 거짓 인증을 보고했습니다. 프레임 검사(채택하지 않음)는 이를 막지만, 회로에 묶인 반례를 캠페인의 최대 10.5%에서 통과시킵니다. 점선은 V-proof2의 캠페인 상한 9.0 × 10⁻⁶이며 클래스 (i)/(ii)에만 해당합니다. 잡음 형태는 가정이고 일부는 관문을 피하도록 구성했습니다. 하드웨어 근거는 없습니다. v4.1 자체는 그리지 않았습니다.

#### 그림 10. 키 무관 스트레스 비교: v4 개정 1 대 v4.1

![키 무관 스트레스 비교: v4 개정 1 대 v4.1](research/r6_m4_redesign/paper/figures/fig10_stress_v41.png)

캠페인 v4 개정 1과 v4.1(KF-G 및 Job B 무작위 PUB 순서 적용)의 스트레스 지점 18개별 거짓 인증 비율(생산자 시뮬레이션, 95% Wilson 구간, 회색 눈금은 관문 전 규칙 S 단독)입니다. (a) 모든 PUB에 같은 키 무관 사상이 걸릴 때 개정 1은 지점 3개에서 누설했으나(최악 20,000회 중 140회, 규칙 S 단독 5,346회), v4.1은 0회로 차단했습니다. (b) Job B 특정 슬롯에 묶인 잡음은 개정 1 4,000/4,000에서 v4.1 199/4,000로 줄었으나 완전히 사라지지는 않습니다. (c) 표적 회로에만 걸리는 잡음은 둘 다 1,000/1,000로 어느 관문도 보지 못합니다. 독립 H8 검증(V-eval4)도 시나리오 103개·83,590캠페인에서 개정 1 85건, v4.1 0건을 확인했습니다.

#### 그림 11. 허용 경로별 하드 QPU 예산 상한 합

![허용 경로별 하드 QPU 예산 상한 합](research/r6_m4_redesign/paper/figures/fig11_budget.png)

허용된 경로별 job `max_execution_time` 상한 합입니다. 캠페인 v4.1은 보정 사전 job을 캠페인 밖으로 셀 때만 한도 480 s 안이며, 포함하면 499 s가 됩니다. v4.2 초안 상한(변형 S; 이후 v4.2·동결 v4.3에 반영)은 탐침·사전 job(35 s)·Job A·Job B를 모두 한도 480 s 안에 넣어 허용 경로군 4개 최악 상한 합 458 s(P2 예비 포함 469 s, 손익분기 1.68 ms/샷)를 만족합니다. 점선은 한도 480 s와 허용량 600 s입니다.

#### 그림 12. 캠페인 v4.2 대 동결 v4.3 H3 성능 및 R9 모형 밖 강건성

![캠페인 v4.2 대 동결 v4.3 H3 성능 및 R9 모형 밖 강건성](research/r6_m4_redesign/paper/figures/fig12_v43_robustness.png)

모두 독립 검증자(checker)가 확인한 시뮬레이션 결과입니다. (a) 등록 절차 전체에서 표적 10개 모두 정답 인증·거짓 인증 없음 확률을 v4.2(V-eval5, 84,000캠페인)와 동결 v4.3(V-eval6, 90,000캠페인)으로 비교했습니다. 결정 H-D8의 탐침 규칙 F8 재보정으로 K-median ×1.5가 0.3591에서 0.9999로 회복되었고(기준 0.90), K-median(0.9986 → 1.0000, 기준 0.99)·K-layered(0.9990 → 1.0000, 기준 0.95) 모두 기준을 넘겼으며 거짓 인증은 0건입니다. (b) SPEC 모형 밖 R9 강건성(`REPORT_R9.md`)입니다. 상단은 장치 편차(공유 일별 인자 배치 선택 H9s 0.925 [0.890, 0.960], 무작위 일별 H8 0.868 [0.836, 0.899]), 크로스토크(개연적 f_eq = 1.16에서 ×1.5 0.563, 비관 f_eq = 1.42에서 0.000), 결맞음 CP+ 절벽(φ = 0.0931–0.0939 rad)이며 모두 거짓 인증 없음(안전 실패)입니다. 하단은 드리프트 예외인 Job B 단일 PUB 판독 판별기 고장(e01 ≥ 0.45)으로, 중복 키 차단 적용 전 v4.1(1.65% / 7.95% / 13.95%) 대비 v4.2·v4.3에서 0.00% / 0.20% / 0.80%로 크게 줄지만 잔여 거짓 인증이 남습니다. 별표는 검증자가 `PARTLY CONFIRMED`로 판정한 트랙입니다.

### 해석 결정과 한계

- M4R 판정에는 해석 결정 7개를 썼고, M4H에는 자동승인 결정 H-D1–H-D8b를 썼습니다. 모두 자동승인입니다. 사용자의 사후 확인은 아직 없습니다. M4R 판정에 실질적인 영향을 줄 수 있는 것은 결정 2, 3, 7입니다. 기준보다 더 엄격하게 적용한 것은 결정 4, 6입니다. ([결정 보완 표](research/r6_m4_redesign/MILESTONE.md#결정-보완-자동승인-2026-12-07-보고서-검토-2라운드-뒤))
- 모든 결과는 시뮬레이션입니다. M4R·M4H 기준 모형에는 크로스토크·누설·결맞음·드리프트가 없으며, R9 모형 밖 강건성(`REPORT_R9.md`)은 국소 판독 판별기 고장(e01 ≥ 0.45)의 잔여 거짓 인증(0.20%–0.80%)과 현재 사전 job의 CP·크로스토크 맹점을 명시합니다. 하드웨어 성공을 보장하지 않습니다.
- 암호 해독이 아닙니다. 오라클을 만들려면 점 11개를 고전적으로 열거해야 합니다.
- 검증 계보: v4.2까지 생산과 검증은 Claude Opus 5.5 별도 세션들이 수행했고(v4.1에 Fable 5.2 Max 읽기 전용 평가), 2026-12-08 주간 한도 도달 이후 Antigravity (Gemini 4)가 v4.3·V-eval6·`v_h7plus_check`·R9 마무리·v4.3.1·V-eval7·v4.3.2·V-eval8을 수행했습니다(교차 모델 AI 검증이지만 v4.3–v4.3.2에 대한 Fable 5.2 Max 재검토와 사람 검토는 없음).
- 규칙 S 증명(`w6_rigorous/THEOREM.md`), 캠페인 v4 확장(`w9_rules3/THEOREM_v4.md`), v4.1/v4.2 정리(`w14_campaign_v4_2/theory/THEOREM_v4_2.md`), v4.3–v4.3.2 보충(`w15_campaign_v4_3/theory/THEOREM_v4_3.md`, `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md`, `w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md`), 다른 소수 위수 일반화(`r8_followup/frontier_stats/THEOREM_F.md`)는 사람이나 외부 기관이 검토하지 않았습니다.
- 현재 저장소 안의 파일 ID는 키와 연결되어 노출된 것으로 봅니다. 블라인드 실행에는 새 ID와 분석자 격리가 필요합니다. 최종 동결 캠페인 v4.3.2는 단일 `USER_PACKAGE`(37파일)와 저장소 밖 재블라인드 도구(`reblind_v4x.py`), SIGMA 분리·소각 원장, fail-closed `export_check()` 및 외부 `--public-file` 경로·하드링크 검증을 갖췄으나, 실제 하드웨어 실행 전 사용자가 저장소 밖에서 새로 재블라인드하고 역할 분리를 유지해야 합니다. [M4H 판정 기록](research/r6_m4_redesign/MILESTONE_H.md)을 보십시오.
- 예산 한도는 R5 시간 모형의 예측입니다. 실제로 지출을 끊는 것은 job별 max_execution_time 등록값입니다. 캠페인 v3에서 앞선 job들도 각자 상한까지 쓰면(합계 156 s), N_T ≥ 20,480에서 상한의 합은 487–710 s입니다. 이 값은 한도 480 s보다 큽니다. 상한의 합이 600 s를 넘는 경우도 있습니다. 최종 동결 캠페인 v4.3.2는 사전 job(35 s)을 포함해 허용 18경로 최악 상한 합 458 s(예비+안전 479 s)로 한도 480 s 안이며, 직접 예산 모듈 `H4-F1` 방어(86/86)를 갖췄습니다(IBM의 상한 준수 가정; V-eval7/V-eval8 H4).
- 전체 한계 목록은 [보고서 §7.2](research/r6_m4_redesign/REPORT_M4_재설계.md#72-한계--이-판정이-말하지-않는-것)에 있습니다.

### 문서 안내

- [`REPORT_M4_재설계.md`](research/r6_m4_redesign/REPORT_M4_재설계.md): M4 재설계 보고서(목표, 결과, 한계, 후속 작업).
- [`MILESTONE.md`](research/r6_m4_redesign/MILESTONE.md): M4R 기준 A–G, 판정 기록, 해석 결정 표.
- [`MILESTONE_H.md`](research/r6_m4_redesign/MILESTONE_H.md): M4H 기준 H1–H8과 자동승인 결정.
- [`VERIFICATION.md`](research/r6_m4_redesign/verification/v_eval8/VERIFICATION.md): 최종 동결 캠페인 v4.3.2 V-eval8 최종 판정 보고서(`REACHED`, `package_ready: true`, `AUDIT SOUND`).
- [`THEOREM_v4_3_2.md`](research/r6_m4_redesign/w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md): 최종 동결 캠페인 v4.3.2 이론 보충 문서(결정 H-D8b 반영).
- [`VERIFICATION.md`](research/r6_m4_redesign/verification/v_eval7/VERIFICATION.md): 캠페인 v4.3.1 V-eval7 판정 보고서(`V7-L2-M1`·`V7-L3-M1` 적발, H-D8b의 근거).
- [`VERIFICATION.md`](research/r6_m4_redesign/verification/v_eval6/VERIFICATION.md): 캠페인 v4.3 V-eval6 판정 보고서(`REACHED`, `package_ready: true`, H-D8a의 근거).
- [`THEOREM_v4_3.md`](research/r6_m4_redesign/w15_campaign_v4_3/theory/THEOREM_v4_3.md): 캠페인 v4.3 이론 보충 문서(결정 H-D8 반영).
- [`RESULTS.md`](research/r6_m4_redesign/verification/v_h7plus_check/RESULTS.md): 고해상도 H7+ 독립 재시뮬레이션 보고서(`CONFIRMED`, F3 비확인).
- [`REPORT_R9.md`](research/r9_robustness/REPORT_R9.md): R9 모형 밖 강건성·예비 설계·하드웨어 표준 경계 종합 보고서.
- [`VERIFICATION.md`](research/r6_m4_redesign/verification/v_eval5/VERIFICATION.md): 캠페인 v4.2 V-eval5 판정 보고서(`NOT REACHED`, H-D8의 근거).
- [`VERIFICATION.md`](research/r6_m4_redesign/verification/v_eval3/VERIFICATION.md): M4H rev-1 단일 독립 검증자 V-eval3 보고서(대체됨).
- [`paper/`](research/r6_m4_redesign/paper/): 논문 LaTeX 초안(`main.tex`), 수치 매크로(`numbers.tex`, `numbers_manifest.json`), 그림(`figures/`), 생성 스크립트(`scripts/`).
- [`REPORT_F1.md`](research/r8_followup/REPORT_F1.md): 후속 연구 F1 보고서(공개 소형 키 주장 재평가, 인증 가능 경계의 첫 예측).
- [`RECOMMENDATION.md`](research/r6_m4_redesign/kf_gap/RECOMMENDATION.md): 키 무관 의존 위험 조사와 권고(결정 H-D6의 근거).
- [`REPORT_v5_재검증과_연구진행.md`](REPORT_v5_재검증과_연구진행.md): 원본 패키지 재검증 종합 보고서.

마지막 갱신: 2026-12-08. 생성: `tools/update_readme.py`. 근거: `research/r6_m4_redesign/paper/numbers_manifest.json`(매크로 1,551개), `research/r6_m4_redesign/paper/figures/manifest.json`(그림 12개). M4H 최종 판정: 반영함(최종 동결 캠페인 v4.3.2 `cfc2a6b2…`, V-eval8 `REACHED (in-model, conditionally)`, `package_ready: true`, `AUDIT SOUND`).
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
| `research/r6_m4_redesign/w8_hdirect` – `w11_campaign_v4` | M4H 작업: H-direct 납품과 대조 회로, 규칙 S v3, 실행·분석·심판 도구, 캠페인 v4 |
| `research/r6_m4_redesign/kf_gap`, `w12_hw_package` | 키 무관 의존 위험 조사와 권고(결정 H-D6의 근거), 하드웨어 패키지(운영 안내, 도구, 감사 시험, 제출 전 재블라인드) |
| `research/r6_m4_redesign/w13_campaign_v4_1` | 캠페인 v4.1(결정 H-D6): KF-G, Job B PUB 순서 무작위화, 보정 사전 job, 강화 ISA 감사(`V-eval4` 조건부 충족, Fable 5.2 Max 패키지 `NOT SOUND`) |
| `research/r6_m4_redesign/w14_campaign_v4_2` | 캠페인 v4.2(결정 H-D7): 사전 job 480 s 편입, 중복 키 차단·무작위화 p-값, `theory/THEOREM_v4_2.md`(`V-eval5` 미도달) |
| `research/r6_m4_redesign/w15_campaign_v4_3` | 캠페인 v4.3(결정 H-D8): 탐침 F8 재보정, 바이트 검증 실행기·σ 위생·단일 `USER_PACKAGE`(36파일), `theory/THEOREM_v4_3.md`(`V-eval6` 모형 안 조건부 도달) |
| `research/r6_m4_redesign/w16_campaign_v4_3_1` | 캠페인 v4.3.1(결정 H-D8a): `H4-F1` 예산 직접 방어·`prejob_v431.py`·`L2-M2` 외부 공개 `submission_B.json` 검증, `USER_PACKAGE`(37파일), `theory/THEOREM_v4_3_1.md`(`V-eval7`에서 `V7-L2-M1`·`V7-L3-M1` 적발) |
| `research/r6_m4_redesign/w17_campaign_v4_3_2` | 최종 동결 캠페인 v4.3.2(결정 H-D8b): `V7-L2-M1` fail-closed `export_check()`·`V7-L2-N1` 경로/하드링크 거부·`V7-L3-M1` 해소, 단일 `USER_PACKAGE`(37파일), `theory/THEOREM_v4_3_2.md`(`V-eval8` 모형 안 조건부 도달·`AUDIT SOUND`) |
| `research/r6_m4_redesign/verification` | 독립 검증: M4R(`v_synth`, `v_eval`, `v_eval2`, `v_proof`, `orch_recheck`), M4H(`v_eval3`, `v_proof2`, `orch_recheck_m4h`, `v_eval4`, `fable_egm_v41`, `v_theory42`, `v_eval5`, `v_eval6`, `v_h7plus_check`, `v_eval7`, `v_eval8`) |
| `research/r6_m4_redesign/paper` | 논문 LaTeX 초안(`main.tex`, v0.5.1), 근거 파일에서 만든 수치 매크로(`numbers.tex`, `numbers_manifest.json`), 그림(`figures/`), 생성 스크립트(`scripts/`) |
| `research/r7_literature` | 선행연구 조사(DOI 확인, 오픈 액세스 경로) |
| `research/r8_followup` | 후속 연구 F1: 공개 소형 키 주장 재평가(공개 코드는 텍스트로만 읽음), 인증 가능 경계의 첫 예측, 검증 `verification_f1`, `verification_f1b` |
| `research/r9_robustness` | R9 모형 밖 강건성(결맞음·크로스토크·드리프트·장치 편차), L-direct 예비 설계 검토, 하드웨어 표준 차수 한계 종합 보고서(`REPORT_R9.md`, `results.json`) |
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
PYTHONDONTWRITEBYTECODE=1 bash research/r6_m4_redesign/paper/scripts/build_all.sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -I -B tools/update_readme.py                 # 날짜를 정하려면 --date YYYY-MM-DD
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -I -B tools/update_readme.py --dry-run       # README를 바꾸지 않고 블록만 출력
```

- 블록의 수치는 모두 매크로나 근거 파일에서 옵니다.
- 경고가 하나라도 있으면 README를 바꾸지 않고 종료 코드 3으로 끝납니다. `--allow-warnings`를 주면 경고가 있어도 쓰고, 없는 값은 "—"로 표시합니다.
- 그림 manifest가 없거나 그림이 하나라도 빠져 있으면 README를 바꾸지 않고 종료 코드 2로 끝납니다. `build_all.sh`가 도는 동안에는 이렇게 끝날 수 있습니다.
- M4H 판정은 논문 매크로의 모든 게이트가 일치해 채워졌을 때만 들어갑니다. `make_numbers.py`는 개정별 검증 기록(`v_eval3`·`results_parallel.json`, `v_eval4`, `v_eval5`, `v_eval6`, `v_eval7`, `v_eval8`)과 디스크 동결 등록·이론 보충·패키지 트리 해시, 그리고 `MILESTONE_H.md`의 판정 기록이 모두 일치할 때만 해당 게이트 매크로(`MfourH*`, `vfo*`, `vfr*`, `vfb*`)를 채웁니다. `update_readme.py`는 `numbers_manifest.json`의 `m4h`·`v43`·`v432` 게이트와 `MILESTONE_H.md`의 `V-eval3`·`V-eval6`·`V-eval8`(`package_ready: true`, `AUDIT SOUND`, 등록 sha256) 기록을 다시 대조하며, 하나라도 어긋나면 README를 바꾸지 않고 종료 코드 2로 끝납니다.
- `build_all.sh`는 기본으로 모든 게이트 매크로가 채워져야 하고(`M4H_MODE=require`, `V41_MODE=require`, `V43_MODE=require`, `V432_MODE=require`), 채워진 판정이 논문 본문이 전제한 문구(`M4H_TEXT_VERDICT`, `V41_TEXT_VERDICT`, `V43_TEXT_VERDICT`, `V432_TEXT_VERDICT` 및 `AUDIT SOUND`)와 다르면 멈춥니다.
- 진행 중인 중간 결과는 쓰지 않습니다.
- `--date`를 주지 않으면, 날짜 말고 바뀐 것이 없을 때 "마지막 갱신" 날짜를 그대로 둡니다.

## 주의

- 하드웨어 잡음 수치는 공개 자료에 근거한 가정입니다.
- IBM Quantum에 제출한 작업은 없습니다.
- 모든 회로는 11원소 군에서 동작하는 하드웨어 벤치마크입니다. 암호 해독 시연이 아닙니다.
