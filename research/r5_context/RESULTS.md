# R5 결과: 외부 사실, 문헌 맥락, 캠페인 예산 모델, 워크벤치 HTML 정적 감사

- 트랙: R5 (외부 사실, 문헌, Open Plan 예산, workbench HTML)
- 기준일: 2026-12-06 (웹 자료 접근일도 모두 2026-12-06)
- 원본 패키지: `original/shor_ecdlp_m1_m9_carbon_verified` (읽기 전용으로만 사용했고 수정하지 않음)
- 증거 등급: **(a)** 실행·측정, **(b)** 수학적 증명, **(c)** 추론·추정, **(d)** 가정, **[웹]** 외부 자료(URL은 `sources.json`)
- 제약: IBM 계정·QPU는 사용하지 않았다. HTML은 텍스트로만 읽었고 실행하거나 브라우저로 열지 않았다. `llm-wiki` CLI가 이 컴퓨터에 없어서 위키는 조회하지 못했다.

## 0. 요약 (판정)

| ID | 대상 주장 | 판정 | 핵심 수치 |
|---|---|---|---|
| F1 | `ibm_kingston`은 156Q Heron r2이고, Open Plan 예산은 600 s | **대체로 맞음** | Open Plan은 "28일 롤링 창 10분"이다(월 단위가 아님). kingston은 Heron r2, 156 qubit이고 2026-03-16부터 Open Plan에서 쓸 수 있다 [웹 S1–S4] |
| F2 | measure_2 520 ns, K=16 트월링, stretch XY4, M3 | **일부만 맞음** | measure_2는 실제로 있고 약 0.5–0.7 µs로 추정되어 520 ns는 그럴듯하다. 그러나 IBM 내장 DD와 게이트 트월링은 동적 회로와 함께 쓸 수 없다. 제출용 QASM에는 위 기능이 하나도 들어 있지 않다 |
| F3 | 456 PUB / 477,184 shots / 600.00 s | **산술은 맞음 (a)** | 세 출처(JSON, 로드맵, HTML)가 서로 일치한다. 다만 job별 초 값은 어떤 문서화된 모델로도 재현되지 않는다 |
| F4 | 600 s면 캠페인 수행에 충분함 | **조건부로 그럴듯함 (c)** | IBM 공식 추정식으로 계획된 shot 수를 돌리면 187–223 s이다. sub-job을 PUB마다 나누는 경우에만 1,115 s가 된다 |
| F5 | M4 10/10 키 인증이 계획 예산 안에서 가능함 | **반박됨 (c, 가정 d)** | 실제 QASM은 CZ 2,412개, CZ 깊이 2,317, 회로 길이 약 225 µs이고 ESP는 0.8% 이하이다. τ_cert에 도달하려면 키당 약 5.6만–104만 shot이 필요한데 계획은 키당 8,192 shot이다 |
| F6 | Fault 1B는 주변분포 TVD가 0이고 canary TVD는 0.9866 | **맞음 (a+b)** | 1B의 전체 분포 TVD는 1.5e-15, canary TVD는 0.98663이다. 그러나 HTML은 Fault 1A의 canary를 0.9866으로 하드코딩했다. 올바른 값은 0.96827이다 |
| F7 | 워크벤치의 보안·네트워크 | **새 결과 (a)** | 외부 CDN 스크립트 4개와 Google Fonts를 SRI·CSP 없이 불러온다. fetch, XHR, WebSocket 호출은 0건, 자격 증명 처리도 0건이다 |
| F8 | 워크벤치가 "카본 4대 검증 센터" 역할을 함 | **반박됨 (a)** | 하드코딩되었거나 장식에 그치는 항목이 20개 넘게 있다. 수치가 로드맵과 맞지 않고, 내장된 z3 스텁은 올바른 회로를 검증하지 못한다 |
| F9–F11 | 문헌 맥락 | 정보 | 자원 추정(2003–2026), 소형 키 하드웨어 주장과 그 비판, Ekerå 다중 실행 방식, Griffiths–Niu |

## 1. 외부 사실 (F1, F2) [웹, 접근일 2026-12-06]

| 항목 | 값 | 출처 | 신뢰도 |
|---|---|---|---|
| Open Plan 한도 | QPU 10분(RU 기준) / **28일 롤링 창**, us-east 전용 | S1, S2 | 1차 문서 |
| Open Plan 실행 모드 | session 모드 불가, job·batch 모드만 가능 | S11 | 1차 문서이나 검색 요약으로만 확인(중간) |
| Open Plan 프로모션 | 1회, 12개월 동안 180분. 비체험 계정이고 12개월 안에 20분을 써야 받을 수 있음 | S2, S3 | 1차 |
| Open Plan dry-run | **사용 불가**(Flex, Premium, On-Prem만 가능). 사전에 정확한 과금량을 측정할 수 없다 | S7 | 1차 |
| ibm_kingston | **Heron r2**, 156 programmable qubit(physical 332 = 156 + coupler 176), us-east. 2026-03-16부터 Open Plan 개방 | S3, S4, S5 | 1차 |
| kingston 실시간 표(2026-12-06) | 2Q error(best) 8.575e-4, 2Q error(layered/EPLG) **3.347e-3**, readout(median) **1.080e-2**, CLOPS 340K, MCPS 3.8 kHz | S4 (두 번 조회, 값 동일) | 1차(값은 매일 바뀜) |
| kingston median CZ | 약 2.0e-3 (2025-07-11: 2.07e-3, 2025-09: 2e-3, 2026-03: 2.015e-3[제3자]) | C1, C2, C3 | 2차·제3자 |
| T1 / T2 | 약 260–270 µs / 130–143 µs (2025 스냅샷) | C1, C2 | 2차 |
| 게이트 시간 | CZ 68 ns(Heron r2), dt = 4 ns, 일반 측정 1.56–1.66 µs(ibm_fez 예시) | S6, S10, C1 | 1차·2차 |
| 기본 rep_delay | 대부분의 IBM 백엔드에서 250 µs | S7 | 1차 |
| QPU 사용량 과금 | 사용량 ≈ sub-job당 약 2 s + (rep_delay + 회로 길이) × 실행 수(회로 × shot). 빠른 근사식은 `2 + 0.00035 × 실행 수` | S7 | 1차 |
| MidCircuitMeasure (`measure_2`) | qiskit-ibm-runtime ≥ 0.43.0에서 제공. 백엔드에 따라 지원하지 않을 수 있다. 결과가 **940 ns** 빨라지고 길이가 **65%** 줄며, feed-forward는 약 **600 ns** | S10, S12 | 1차 |
| measure_2 길이(파생값) | 0.65·T_old = 0.94 µs에서 T_new ≈ 0.51 µs. 또는 1.56 µs − 0.94 µs = 0.62 µs. 따라서 **0.5–0.7 µs (c)**이고, 패키지의 520 ns는 이 범위 안에 있다. kingston 실측값은 확인하지 못했다 | 파생 | 추정 |
| `stretch` | Qiskit 2.0.0부터 있음. IBM Quantum Compute 지원은 **실험적**이며 `X*stretch+Y` 형태 등의 제약이 있다 | S9 | 1차 |
| 호환성 | 동적 회로는 **내장 DD, 게이트 트월링, MCM 측정 트월링과 함께 쓸 수 없다**(client-side primitives ≥ 0.50). 게이트 트월링은 stretch와도 함께 쓸 수 없다 | S8 | 1차 |

패키지 주장과 대조한 결과:
- "156Q Heron r2 `ibm_kingston`"은 맞다. "600.00 s Open Plan"도 맞지만 기준은 28일 롤링 창이다. HTML의 `openPlanMonthlySec`라는 이름은 옛 표현이다. kingston은 2026-03-16 이전에는 유료 플랜에서만 쓸 수 있었다.
- HTML의 `HERON_R2_SPEC` 값과 비교했다. czMedianErr 2.071e-3은 2025-07-11 스냅샷(2.07e-3)과 일치한다. readoutMedianErr 1.080e-2는 오늘 IBM 표의 값과 같다. eplg100Q 3.257e-3은 오늘 layered 값 3.347e-3과 비슷하다. 즉 실제 공개 값을 옮겨 놓은 것이다. 단, 이 값을 쓰는 HTML 시뮬레이터는 "opt" 파이프라인에 손으로 정한 파라미터(drift 0, readout 0.0028, pMid 0.00922)를 넣는다(§4).
- "3단 QEM(K=16 CZ 트월링 + measure_2 + stretch XY4 DD + M3)"에 대해: IBM 내장 옵션으로는 동적 회로에 적용할 수 없으므로 클라이언트 쪽에서 직접 구현해야 한다(S8). 이 구현은 제출된 QASM에 없다. QASM에는 일반 `measure`, `if (c==1) x $3` 방식의 조건부 리셋, rz 보정만 있다.
- **(c) 추론:** M3 같은 판독 오류 역보정은 기록된 비트열의 통계만 보정한다. 중간 측정이 잘못 읽히면 그 잘못된 값으로 조건부 X 리셋과 보정 rz가 실행되어 다음 단계의 양자 상태 자체가 바뀐다. 이런 오류는 단계 사이에 상관되므로 텐서곱 형태의 혼동 행렬로는 보정할 수 없다.

## 2. 캠페인 스케줄 산술 (F3) (a)

`r5_schedule_budget.py`가 JSON, 로드맵 표, HTML의 `OPEN_PLAN_MASTER_JOBS`를 각각 파싱했다.

| 항목 | JSON 합계 | 로드맵 주장 | 일치 |
|---|---|---|---|
| PUBs | 456 | 456 | 예 |
| shots | 477,184 | 477,184 | 예 |
| QPU s | 600.00 (활성 555.63 + 예비 44.37) | 600.00 | 예 |
| 세 출처 간 job별 불일치 | 0건 | | |

그러나 job별 초 값은 어디에서도 유도되지 않는다.
- shot당 시간은 1.03–1.28 ms이다. HTML이 스스로 둔 상수(`jobLoadOverheadSec 2.0`, `shotNominalSec 0.00035`)는 IBM의 빠른 근사식과 같은데, 이 식으로 계산하면 총 **187 s**가 된다. 패키지 값은 이것의 약 3배다.
- 선형 회귀 `a + b·shots (+ c·PUBs)`의 최대 잔차는 5.0 s다. 절편은 음수(−10.9 s)로 물리적으로 맞지 않는다.
- JOB-09(M7, 64 PUB, 2-run)와 JOB-10(M8+M9, 48 PUB, 3-run, 더 깊은 회로)은 shot 수(70,656)와 초(90.26 s)가 똑같다. JOB-05와 JOB-06은 PUB와 shot 수가 같은데 초만 다르다(42.15 s, 43.50 s).
- JOB-11은 PUB 0, shot 0인 예비분이다. 따라서 "10+1 Jobs"는 job 10개에 예비 시간을 더한 것이다.

## 3. QPU 시간 모델 (F4) (c, 가정 d)

IBM 공식 추정식은 `사용량 ≈ Σ_sub-job 2 s + Σ shots × (rep_delay + 회로 길이)`이다(S7). 회로 길이는 다음처럼 잡았다.
- M4: 실제 QASM을 ASAP로 스케줄해서 구했다.
- M5–M9: 회로 파일이 없으므로 주장된 CZ 수에 M4에서 얻은 CZ당 µs 값을 곱했다(가정).
- JOB-01(probe): 10–30 µs로 가정했다.

| 시나리오 | 총 QPU 시간 | 600 s 이내 |
|---|---|---|
| IBM 빠른 근사식 (2 s/job + 0.35 ms/실행) | **187.0 s** | 예 |
| rep_delay 250 µs, 회로 nominal, job당 sub-job 1개 | **199.0 s** | 예 |
| rep_delay 250 µs, 회로 pessimistic, job당 sub-job 1개 | **223.4 s** | 예 |
| rep_delay 250 µs, pessimistic, **PUB마다 sub-job**(각 2 s) | **1,115.4 s** | **아니오** |
| MCPS 하한 (shots / 3.8 kHz + 2 s/job) | 145.6 s | 예 |

결론:
- **계획된 shot 수**만 보면 600 s는 보수적이고 그럴듯한 예산이다. 패키지의 job별 초는 공식 추정치의 2.5–3.8배다.
- 결과를 가장 크게 좌우하는 가정은 다음과 같다. (1) sub-job 분할 규칙: 문서화되어 있지 않고, dry-run이 Open Plan에서 불가능해서 사전 측정도 못 한다. 동적 회로 payload의 오버헤드도 모른다. (2) rep_delay와 init 시간. (3) 회로 길이: M4는 약 225 µs여서 rep_delay와 비슷한 크기다.
- 반면 아래 F5에서 보듯이, 계획된 shot 수 자체가 실제 회로로 신호를 얻기에는 크게 부족하다. 예산 문제의 핵심은 "초"가 아니라 "신호"다.

## 4. 제출용 M4 회로의 물리적 타당성 (F5) (a: 회로 측정, c/d: 잡음 모델)

`r5_qasm_timing.py`는 QASM을 직접 파싱했다(qiskit 로더를 쓰지 않았으므로 `==1` 패치도 필요 없었다). 파싱하지 못한 줄은 0개다.

| 항목 | 값 |
|---|---|
| op 수 | rz 8,816 / sx 4,634 / cz 2,412 / measure 8 / if 20 (if 안: x 8, rz 12) |
| CZ 쌍별 수 | $3–$16: 1,078, $2–$3: 557, $3–$4: 512, $16–$23: 265 (허브 $3이 참여한 CZ 2,147개) |
| CZ 층 깊이(ASAP) | **2,317** (로드맵 주장 2Q 깊이 88, CZ 145) |
| 회로 길이 | 224.7 µs (nominal: sx 24 ns, cz 68 ns, meas 0.62 µs, ff 0.6 µs) / 223.9 µs (optimistic) / 315.3 µs (pessimistic) |
| 데이터 큐비트 유휴 시간 | 약 99–198 µs (nominal). 회로 길이가 T2(130–160 µs)보다 길고 T1에 가깝다 |
| ESP (독립 오류 가정 d) | CZ만, e=2e-3: **0.80%**. CZ+SX+판독: **0.18%**. layered e=3.35e-3: 0.03%. 유휴 위상 붕괴까지 곱하면 1e-5 수준 |
| 비교: 주장된 CZ 145개 | ESP 75% (e=2e-3) |

τ_cert(11) = 16.12 nats에 도달하는 데 필요한 shot 수를 추정했다. 모델은 전역 탈분극 혼합 `p = η·p_ideal + (1−η)/256`이며, 결맞는 오류나 드리프트가 없다고 가정한 낙관적 모델이다. `r5_signal_shots.py`:

| η (시나리오) | KL(p‖U) nats/shot | 평균 LLR ≥ τ에 필요한 shot |
|---|---|---|
| 1 (이상) | 1.69 | 10 |
| 0.748 (주장된 145 CZ) | 1.01 | 16 |
| 0.26 (주장된 M2 673 CZ) | 0.177 | 91 |
| 0.0080 (실제 QASM, CZ만) | 2.9e-4 | **55,536** |
| 0.0018 (실제 QASM, CZ+SX+판독) | 1.5e-5 | **1,041,260** |
| 0.00031 (layered 오류) | 4.5e-7 | 3.6e7 |

계획은 키당 **8,192 shot**(JOB-02/03의 40,960 shot을 키 5개로 나눈 값)이다. 실제 회로로 키 10개를 인증하려면 낙관적으로 잡아도 약 266 s(CZ만 고려)에서 약 4,945 s(CZ+SX+판독)가 필요하다. 후자는 600 s의 8배가 넘는다. 따라서 **제출된 회로로는 계획된 shot 수 안에서 τ_cert를 넘을 수 없다는 추정이 나온다**. M4가 성공하려면 "145 CZ / 88 깊이" 주장이 성립해야 하는데, 패키지에 들어 있는 QASM이 그 주장과 모순된다.

## 5. Pillar-4 canary 재계산 (F6) (a + b)

**증명(b):** 반고전 QPE의 s번째 단계에서 1이 나올 확률은 P(c_s=1) = sin²(θ_s/2)이고, θ_s = 2π·2^{m−1−s}φ − Σ_{t<s} c_t·π/2^{s−t}이다. 보정 부호를 모두 뒤집으면 θ'_s(φ) = −θ_s(−φ)가 된다. sin²은 짝함수이므로 결합 분포는 위상이 −φ일 때의 정상 분포와 같다. |O⟩는 고유모드의 균등 혼합이므로, 두 레지스터를 모두 뒤집으면 k → r−k로 바뀔 뿐이고 혼합 전체는 그대로다. 따라서 주변분포의 TVD는 0이다.

| 경우 | 재계산 값 | 문서 / HTML |
|---|---|---|
| 1B: 두 레지스터 부호 반전, 전체 분포 TVD | 1.5e-15 | 0 (일치) |
| 1B canary TVD | **0.98663** | 문서 0.9866 (일치) |
| 1A: cb만 반전, canary TVD | **0.96827** | HTML에 0.9866 **하드코딩** (불일치) |
| 1A 전체 분포 TVD (d → r−d와 같음) | 0.7144 | HTML은 계산함 |

## 6. 워크벤치 HTML 정적 감사 (F7, F8) (a, 텍스트 분석만 수행)

파일 크기 159,014 B, sha256 `e8c2f07e…285b`.

**네트워크와 보안 (F7)**

| 항목 | 결과 |
|---|---|
| 외부 스크립트 | `cdn.tailwindcss.com/3.4.17`(Tailwind Play CDN, 개발용), `cdn.jsdelivr.net` chart.js 4.4.1, JSZip 3.10.1, `unpkg.com` lucide 0.460.0 |
| 기타 외부 자원 | Google Fonts (preconnect 2개, CSS 1개) |
| SRI(integrity) / CSP | **없음 / 없음**. CDN이 침해되면 페이지 문맥에서 임의 JS가 실행된다. 파일을 열기만 해도 CDN과 Google에 IP가 노출된다. 오프라인에서는 차트와 ZIP 기능이 동작하지 않는다 |
| fetch, XHR, WebSocket, EventSource, sendBeacon, Worker, postMessage | 모두 **0건** |
| localStorage, sessionStorage, IndexedDB, cookie | 0건 |
| token, API key, Bearer, password, IBM API 호스트, QiskitRuntimeService | **0건**. "secret" 57건은 모두 타원곡선 비밀키 변수 `secretD`다 |
| eval, new Function, document.write | 0건. `import(` 1건은 내장된 Zig 텍스트의 `@import`로 JS가 아니다 |
| innerHTML | 9곳. 내부에서 계산한 값만 넣으므로 XSS 위험은 낮다 |
| 다운로드 | Blob과 `a.download`로 3곳(QASM, JSONL, ZIP) |

**계산되는 것과 하드코딩된 것 (F8)**

JS에서 실제로 계산하는 것은 다음과 같다.
- 타원곡선 연산
- 64-lane bit-sliced 진리표(M1, F11, F13, P7 블록). 단 MARG를 CCX로 취급하므로 위상은 검사하지 않는다.
- P_7 블록 하나에 대한 소형 QMDD
- 작은 블록 4개에 대한 DPLL SAT miter
- d=7에 대한 256분기 분포
- "Shor 시뮬레이션"
- 전 후보를 훑는 우도 디코더

하드코딩되었거나 장식에 그치는 항목(줄 번호는 `out/html_audit.json`):
- Pillar-4 결함 표의 canary 값 0.9866(1A), 0.8912, 0.8840, 0.5120은 리터럴이다. clean과 1B만 계산된다.
- M4 "Sim-to-Real TVD 0.412 → 0.068 (−83.5%)"은 리터럴이다. 프로브 데이터는 존재하지 않는다.
- QASM 패널은 `p2.pass` 값과 상관없이 항상 "카본 QMDD 등가성: PASS … |e^{iφ}|=1.000000"을 출력한다.
- 정적 텍스트 "MID 위상붕괴 93.8% 억제"와 "활성 555.63s + 예비 44.37s = 600.00s"
- M4 표는 모든 행에 무조건 "(일치)"를 붙인다. KPI의 LLR 문자열은 값과 관계없이 항상 "≥"를 쓴다.
- Pillar-3의 `fi_f13_fixed` 결함은 플래그 하나로 FAIL을 만든다. 회로는 바꾸지 않는다.
- 라우터는 기본 모드에서 {3,2,4,16,23}을 하드코딩해서 반환한다(VF2++ 탐색이 아니다). "ibm_kingston" 격자는 8×16 격자에 bridge를 붙인 **합성 격자**이고, 오류율은 `mulberry32(156176)` 난수로 만든다.
- Ridge 대리모델의 R²는 자기 공식으로 만든 합성 표본에 적합한 결과다.
- **r > 32에서 시뮬레이터는 ⟨G⟩ 전체의 이산로그 표(`_pubLogTable`)를 만들어 d를 읽어 낸다.** 즉 고전 DLP를 먼저 푼 뒤 그 값을 해석적 샘플러에 넣는다.
- `verifyZeroSecretTaint`는 Q와 무관한 G-단계 순열만 비교하므로 항상 참이다(동어반복).
- "/dev/urandom 대조군"은 실제로는 시드가 고정된 `mulberry32` PRNG다. skipNull일 때는 `nullBest = 2.8`을 기본값으로 쓴다.
- 최종 키는 r−1개 후보 전체의 우도 argmax로 정한다. LLL/SE-CVP 결과는 화면에 표시만 된다.
- Gatekeeper는 고정 시드로 마일스톤당 1회만 실행한다. M9는 `window._lastLiveM9`를 재사용할 수 있다.
- **수치가 서로 맞지 않는 세트가 3개다.**
  - HTML 내장 로드맵: M2 145/88, M5 1,004/696, M6 1,623/582, M7 1,907/784, M8 1,422/611, M9 1,541/674, τ 20.05/20.74
  - 공식 로드맵: M2 673/615, M5 918/637, M6 1,301/467, M7 1,320/543, M8 1,596/685, M9 1,811/792, τ 20.03/20.71
  - JS `CURVE_PRESETS`: p=61 1312/910 … p=1021 4480/1960
  - τ를 다시 계산하면 20.026과 20.705이므로 공식 로드맵이 맞고 HTML 내장 값은 틀렸다.
- **ZIP 내보내기**에 들어가는 "패키지 스크립트"는 314–788자짜리 스텁이다. 실제 파일은 1.8–4.5 KB이고 유사도는 0.02–0.52다. 같은 경로 이름으로 다른 패키지가 만들어지는 셈이다. 내장된 z3 스텁은 올바른 12게이트 F11 역원 회로를 **검증하지 못한다**. 4비트 BitVec 곱셈에서 오버플로가 나서 x=5라는 허위 반례가 나온다. 8비트 unsigned로 고친 판은 UNSAT를 증명한다(`r5_embedded_z3_stub_check.py`). 열거로도 회로가 올바른 F11 역원임을 확인했다.

판정: 워크벤치는 p=7 규모의 작은 블록을 일부 실제로 계산한다. 그러나 M1–M9 결과를 "독립 검증"하는 도구는 아니다. M5–M9 결과는 d를 넣은 시뮬레이션이고, 여러 PASS 표시는 리터럴이다.

## 7. 문헌 맥락 (F9–F11) [웹, 인용은 확인한 범위에서만]

**자원 추정 (256-bit 곡선)**

| 연구 | 핵심 수치 | 확인 수준 |
|---|---|---|
| Proos–Zalka, QIC 3(4):317 (2003) | 160-bit ECC에 약 1000 qubit (1024-bit RSA는 약 2000) | 초록 |
| Roetteler–Naehrig–Svore–Lauter, ASIACRYPT 2017 | ≤ 9n + 2⌈log₂n⌉ + 10 qubit, ≤ 448n³log₂n + 4090n³ Toffoli. P-256은 2330 qubit (Toffoli 1.26e11은 2차 인용) | 초록 |
| Häner–Jaques–Naehrig–Roetteler–Soeken, PQCrypto 2020 | windowing, 깊이와 T 수 감소. 2124 qubit은 후속 연구가 인용한 수치(초록에서 확인 못 함) | 초록 |
| Litinski, arXiv:2306.08585 (2023) | 키당 약 5천만 Toffoli. 모듈 6000개 × 1152 물리 qubit, 키당 10분 | 초록 |
| Chevignard–Fouque–Schrottenloher, EUROCRYPT 2026 (ePrint 2026/280) | 3.12n + o(n) qubit. n=256에서 **1193 qubit, 독립 실행 22회**, 실행당 2^38.98 Toffoli | 초록 |
| Babbush–Zalcman–Gidney 외, arXiv:2603.28846 (2026) | secp256k1: < 1200 lq·< 9천만 Toffoli 또는 < 1450 lq·< 7천만 Toffoli. 물리 < 50만 qubit, 수 분. ZK 증명 사용 | 초록 |
| Häner 외(IonQ), ePrint 2026/1916 | 물리 19,397 qubit, 25.7일 | 초록 |
| Luo 외, arXiv:2607.13816 (2026) | 835 lq. CFS의 수치를 1098로 인용해 1193과 불일치(미해결) | 초록, 프리프린트 |

작은 n에 대한 비교(c): RNSL 공식을 n=10(M9)에 넣으면 108 qubit, 점 덧셈당 약 2.8e5 Toffoli다. 패키지 주장은 22 logical qubit, 실행당 1,811 CZ다. 일반 공식은 작은 n에서 최적이 아니지만 차이가 두세 자릿수다. 이런 크기는 군 전체를 고전적으로 열거해서 만든 **룩업 테이블식(compiled) 오라클**로만 가능하다고 보인다. 그런데 군을 열거하는 작업은 이 r에서는 무차별 DLP 풀이와 같은 O(r) 비용이다. 이것이 Smolin–Smith–Vargo가 지적한 문제다(자세한 분석은 R3 트랙).

**소형 키 하드웨어 주장과 비판**
- Tippeconnic, arXiv:2507.10592 (2025): ibm_torino에서 15 qubit, 차수 32인 부분군, k=7, 67,000층 이상의 회로. k는 최빈값이 아니었고 **상위 100개 결과 안에서** 찾았다. 6-bit 주장(2025-09)은 웹에만 있다(미검증).
- Project Eleven Q-Day Prize (2026-04-24, Lelli): 보도자료는 "15-bit"라고 하고, 비판 저장소는 수상작을 17-bit라고 해서 서로 다르다. Yuval Adam은 IBM 백엔드를 `os.urandom`으로 바꿔도 같은 키가 복원됨을 보였다(16-bit 5회 중 4회, 17-bit 5회 중 2회). 파이프라인이 `d·G == Q`로 후보를 고전 검증하기 때문이다(L12, L13).
- Smolin–Smith–Vargo, "Oversimplifying quantum factoring", Nature 499:163 (2013): compiled Shor는 큐비트 2개로 아무 수나 "인수분해"할 수 있다. Gutmann–Neuhaus, ePrint 2025/1237도 같은 계열의 비판이다.
- 패키지와의 관계: 패키지는 `[d]G==Q` 사후선택을 금지한다(C5-G1). 이것은 urandom 함정을 피하는 옳은 설계다. 하지만 패키지의 성공 수치는 모두 d를 넣은 시뮬레이션에서 나왔다(Python: d로 계산한 Born 확률, JS: 이산로그 표). 하드웨어 데이터는 job ID도 counts도 없다. "/dev/urandom" 대조군도 시드가 고정된 PRNG다.

**Ekerå 계열 다중 실행 후처리와 반고전 QFT**
- 연구 목록: Ekerå–Håstad, PQCrypto 2017 (LNCS 10346:347–363) / Ekerå, DCC 88:2313 (2020) / Ekerå, JMC 15:359 (2021) / Ekerå, arXiv:1905.09084 (반고전 QFT로 1회 실행 성공률 약 60–82%, 연산을 약간 늘리면 1−1e-4 초과)
- Griffiths–Niu, PRL 76:3228 (1996): 반고전 QFT
- Beauregard, QIC 3:175 (2003): 2n+3 qubit
- 패키지와의 관계(c): 패키지의 s=(1,8,64) 3-run과 4D LLL 조합은 Ekerå식 다중 실행 격자 후처리와 비슷하지만 이 문헌을 인용하지 않는다. 다중 실행이 필요해진 이유는 위상 비트를 레지스터당 4비트로 잘랐기 때문이다. 표준 Shor-ECDLP처럼 위상 비트를 충분히 쓰면 1회 실행으로 높은 확률을 얻는다.

## 8. 재현 명령

```sh
# 전체 (순서 고정)
sh /Users/topamini/code/양자연구/research/r5_context/run_all.sh
# 개별
PY=/Users/topamini/code/양자연구/.venv/bin/python; cd /Users/topamini/code/양자연구/research/r5_context
$PY -I r5_qasm_timing.py            # QASM 파싱, 회로 길이, ESP          -> out/qasm_timing.json
$PY -I r5_signal_shots.py           # τ_cert 도달 shot 수, canary TVD    -> out/signal.json
$PY -I r5_schedule_budget.py        # 스케줄 산술, QPU 시간 모델         -> out/budget.json
$PY -I r5_html_audit.py             # HTML 정적 감사                     -> out/html_audit.json
$PY -I r5_embedded_z3_stub_check.py # 내장 z3 스텁 검사                  -> out/z3_stub_check.json
$PY -I r5_literature_numbers.py     # RNSL 공식, τ_cert 재계산           -> out/literature_numbers.json
$PY -I r5_build_results.py          # results.json 조립
```

## 9. 한계

- 웹 수치는 접근일(2026-12-06) 기준 값이다. IBM 표는 보정 때마다 바뀐다. 페이지 요약은 fetch 모델이 했으므로 핵심 수치(kingston 행 등)는 두 번 조회해서 대조했다. `sources.json`의 `not_found_or_unverified` 목록에 있는 항목, 즉 kingston의 measure_2 실측 길이, Open Plan의 job 수 제한, sub-job 분할 규칙, MCPS의 정의는 확인하지 못했다.
- 잡음 모델(독립 오류, 전역 탈분극)과 게이트·측정 시간은 **가정**이다. 결맞는 오류, 누설, crosstalk, 드리프트를 넣으면 shot 요구량은 더 커진다. M5–M9 회로 길이는 회로 파일이 없어서 주장된 CZ 수로 대신했다.
- HTML은 실행하지 않았다. 따라서 "계산된다"는 판정은 코드를 읽고 내린 것이다.
- 문헌 인용은 초록 페이지나 출판사 메타데이터로 확인한 범위에 한정했다. 표에 "2차" 또는 "검색 요약"으로 표시한 것은 원문을 확인하지 못한 항목이다.
