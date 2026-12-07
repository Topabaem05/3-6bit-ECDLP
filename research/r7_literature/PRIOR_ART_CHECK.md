# 선행 사례 점검: "이 연구는 이미 해결된 연구인가?"

- 작성일: 2026-12-07 (검색과 확인도 이날 했습니다)
- 비교 대상(우리 연구): E(F₇): y² = x³ + 2x + 6, 위수 r = 11, G = (1,3), 키 d = 1..10. 제어 큐비트 1개를 재활용하는 반고전 Shor-ECDLP 회로(중간 측정, 피드포워드)입니다. 목표 장비는 IBM Heron r2(ibm_kingston급)입니다. 하드웨어 실행은 아직 없습니다.
- 함께 읽은 문서: `LITERATURE.md`(같은 폴더, 이전 조사), 저장소 `README.md`, `research/r6_m4_redesign/SPEC.md`, 논문 초안 `research/r6_m4_redesign/paper/sections/background.tex`
- 표기: **[검증자]** = 이 워크플로의 검증 단계가 1차 자료를 읽고 넘겨준 내용입니다. **[직접]** = 이 문서를 쓰면서 제가 1차 자료를 직접 확인한 내용입니다. **[우리 해석]** = 자료에 없는 우리의 추론이나 계산입니다.

---

## 1. 결론

**우리 연구의 질문 그대로는 해결되지 않았습니다. 그러나 구성 요소 대부분은 이미 따로따로 있습니다. 그리고 우리는 아직 하드웨어를 돌리지 않았습니다.**

- **이미 있는 것.** 소형 곡선 Shor-ECDLP를 IBM Heron급 장비에서 돌린 공개 사례가 여럿 있습니다(Lelli, Aoki/geoAlpine, Tippeconnic, TEYGU). d를 쓰지 않고 만든 소형 곡선 회로도 있습니다. 실제 타원곡선 산술로 F₇ 곡선을 컴파일한 Qrisp 연구가 있습니다(시뮬레이션만). 제어 큐비트 1개의 반고전 QFT로 5–10비트 곡선을 완전 시뮬레이션한 Jaques–Häner 연구가 있습니다. 가장 가까운 사례는 TEYGU입니다(2026-12-06, 작업일 하루 전 공개). TEYGU는 위수 7 곡선 E(F₁₃)의 키 6개 전부를 ibm_fez(Heron r2)에서 복원했다고 보고합니다. 회로는 Q만으로 만든 표 오라클입니다. "최빈값"이나 [d]G == Q 검증 필터 대신 통계 검정을 써야 한다는 주장과 구현도 이미 있습니다(Gidney, yuvadm의 귀무 대조, geoAlpine의 순열 검정과 사전 등록, Aono 등의 성공 척도).
- **찾지 못한 것.** 다음 다섯 가지를 한 연구에서 모두 한 사례는 검색 범위에서 찾지 못했습니다. (1) 제어 큐비트 1개를 재활용하는 반고전 회로를 ECDLP 회로 안에서 씀. (2) d를 쓰지 않고, 점을 군 지수로 부호화하지도 않고 컴파일함. (3) 군의 모든 비영 키를 분석자가 모르는 상태에서 복원하는 절차(KAT 관문, 봉인 대응표, 심판). (4) 키별 유한 표본 오인증 상한(e-값, Ville, 보편 추론). (5) 독립 재시뮬레이션.
- **한계.** 이 조합은 아직 시뮬레이션과 사전 등록 문서로만 있습니다. 하드웨어 결과가 없습니다. 키별 상한 9.0 × 10⁻⁷은 데이터 법칙이 가정한 클래스 (i)/(ii)에 속할 때만 성립합니다. 하드웨어 법칙이 이 클래스에 속하는지는 보이지 않았습니다(README). 블라인드 실행에는 새 파일 ID와 분석자 격리가 아직 필요합니다(README, 캠페인 v4). 따라서 "이미 해결됨"도 아니고 "우리가 처음 해결함"도 아닙니다. 우리가 정직하게 말할 수 있는 것은 "작은 사례의 하드웨어 시연은 이미 있으며, 우리는 그 시연을 판정하는 더 엄격한 절차와 그 절차의 시뮬레이션 증거를 더한다"입니다.

---

## 2. 가장 가까운 선행 사례 표

가까운 순서입니다. "d 사용?"은 비밀 키 d(또는 답)가 회로 구성이나 판정에 들어갔는지를 뜻합니다.

| # | 제목 | 누가 | 날짜 | 플랫폼 | 규모 | d·답 사용? | 블라인드? | 통계 | 출처 품질 | 링크 |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|:--|:--|
| 1 | TEYGU secp256k1 저장소의 `ibm-fez-qpu` 실험 1 "Blind Pure-Q E(F₁₃)" | TEYGU Security Research (개인 저자명 없음) | 저장소 생성·첫 커밋 2026-12-06 | IBM ibm_fez (Heron r2). job 1개, 회로 16개 × 4,096샷 중 실험 1은 6개 | y² = x³ + 7 (F₁₃), 위수 7, 키 1..6 전부. 7큐비트(a 2, b 2, 점 3). CZ 191(자체 컴파일 요약값) | 회로 구성에 d 없음. 점 덧셈은 7점을 열거한 표의 순열이고, 라벨은 열거 순서입니다(군 지수 아님) **[직접]** | 부분적. 키 순서를 CSPRNG로 섞음. 같은 스크립트가 d를 들고 판정함. KAT·역할 분리 없음 **[직접]** | 키별 템플릿 우도 argmax(임의 평활, (0,0)·\|111⟩ 제거). 6/6 복원. 1위–2위 여유 0.004–0.044(샷당 평균 로그우도). 오인증 상한·귀무 대조 없음 **[직접]** | 1차(코드·결과 JSON을 읽고 GitHub 사본과 바이트 일치 확인). 자가 보고, 비심사, 재실행 안 함 | https://github.com/teygu/teygu-secp256k1-quantum-research (커밋 8e8210f) |
| 2 | ai-quantum-cryptanalysis / Zenodo "Beyond the Verification Filter — A Recovery-Free Genuineness Test for Shor-ECDLP, and Its Fundamental Limit" | Yosuke Aoki (GeoAlpine LLC). LLM 에이전트(Claude)를 공동 저자로 표기 | 저장소 2026-04-29 생성, 마지막 push 2026-06-11. 사전 등록 문서 2026-06-02 | IBM ibm_fez, ibm_kingston, Quantinuum H2-1 에뮬레이터, IonQ 잡음 모형 | m = 3(n = 7) 회로, 15큐비트, 2Q 1,243개. 검증 필터 영역의 22비트 실행도 보고 | 예. 점을 군 지수로 부호화합니다(`SubgroupIndexer.index_of` = 열거 또는 BSGS 이산로그). Q 덧셈 상수가 d입니다 **[직접]** | 아니오(단일 키). 물리 QPU 확인 실험을 사전 등록함 | 순열 검정(k 열을 섞음, 3,000회). ibm_kingston p ≈ 0.61(신호 없음), H2-1 에뮬레이터 p ≈ 0.0003. "결과 통계만으로는 답을 아는 적대자에 맞서 진위를 인증할 수 없다"는 한계 정리를 주장 **[직접]** | 1차(README, 사전 등록 문서 앞부분, 코드 일부). 자가 보고, 비심사. Zenodo는 DataCite 메타데이터만 확인 | https://github.com/geoAlpine/ai-quantum-cryptanalysis · https://doi.org/10.5281/zenodo.20636286 |
| 3 | Shor's Algorithm for ECDLP, Q-Day Prize 제출물 (README, brief.md) | Giancarlo Lelli. Project Eleven이 1 BTC 상 수여(2026-04-24) | 저장소 2026-03-28 생성, 마지막 push 2026-04-05 | IBM ibm_kingston(반고전, 동적 회로), ibm_torino, ibm_fez | y² = x³ + 7. 반고전 실행: 4비트(n = 7), 6비트(n = 31), 7비트(n = 79), 각 256샷. 16·17비트 ripple 실행(20,000샷) | 사실상 예. 점을 군 지수로 부호화해 "Q 더하기"가 "+d"가 됩니다. 게이트 라벨이 `CAdd{d}`입니다 **[검증자]** | 아니오. 곡선마다 공개 키 1개 | 후보 하나라도 d·G == Q를 통과하면 성공. 균일 난수 입력으로도 4·6·7비트 반고전 설정에서 성공 확률 ≈ 1.000, 1.000, 0.9998 **[검증자 재구현]** | 1차(코드, 로그, 커밋 이력). 비심사 | https://github.com/GiancarloLelli/quantum |
| 4 | Replacing the QPU with /dev/urandom (URANDOM_DEMO.md) | Yuval Adam (yuvadm) | 커밋 25ad2e7, 2026-04-24 | 노트북 고전 계산(os.urandom이 IBM 샘플러를 대체) | Lelli의 4–10, 16, 17비트 문제 | 해당 없음(귀무 실험). 판정은 공개 Q만 사용 | 해당 없음 | 4–10비트 첫 시도에 모두 복원. 16비트 4/5, 17비트 2/5. 이론 1 − (1 − 1/n)^S와 일치 **[검증자]** | 1차(문서, 커밋, 실행 로그). 비심사 | https://github.com/yuvadm/quantumslop/blob/25ad2e76ae58baa96f6219742459407db9dd17f5/URANDOM_DEMO.md |
| 5 | The predictable failure of the QDay Prize | Craig Gidney (개인 블로그. 고용주 의견 아님) | 2026-04-25, 갱신 2026-04-26 | 해설만(장비 이름 없음) | 15비트 키 수상작을 논의 | 해설. 회로 구성은 맞다고 봄. 문제는 검증 필터 | 다루지 않음 | 정성적 처방: 방법이 "깨져야 할 때 깨지는지" 확인, 난수 대체 대조 **[검증자]** | 1차(전문가 블로그). 비심사 | https://algassert.com/post/2601 |
| 6 | Breaking a 5-Bit Elliptic Curve Key using a 133-Qubit Quantum Computer (arXiv:2507.10592) | Steve Tippeconnic (단독) | 2025-07-11 (v1만). 실행 2025-06-25 | IBM ibm_torino, 16,384샷, 1회 | 위수 32 군(곡선 식 없음), k = 7, 15큐비트, CZ 34,319 | 예. 군을 Z₃₂ 지수로 바꾸고 Q_IDX를 상수로 넣음. 넣은 상수 23은 k = 23을 뜻함 **[검증자]** | 아니오. k = 7을 판정 코드에 고정 | "상위 100개 안에 7이 있으면 성공". 균일 잡음 통과율 ≈ 0.971 **[검증자, `prior_art/noise_baselines.json`: 0.972]**. 무잡음 재시뮬레이션은 k = 25를 냄 **[검증자 재시뮬레이션]** | 1차(arXiv PDF 전문). 비심사 | https://arxiv.org/abs/2507.10592 |
| 7 | Breaking a 6-Bit Elliptic Curve Key using IBM's 133-Qubit Quantum Computer (Qwork Experiment 76) | Steve Tippeconnic | 실행 2025-07-27. 게시일 표시 없음 | IBM ibm_torino, 16,384샷, 1회 | 위수 64 군(Z₆₄ 지수 산술), k = 42, 18큐비트, CZ 180,184 | 예. Q_IDX = 14에서 k = 14 · 11⁻¹ mod 64 = 42 **[검증자]** | 아니오 | 상위 100개 기준. 균일 잡음 통과율 ≈ 0.80. k = 42 비율 1.42%는 우연 수준(1/64 = 1.56%)보다 낮음 **[검증자]** | 1차(웹 페이지, 코드 포함). 자가 게시, 비심사 | https://stevetipp.github.io/Qwork.github.io/experiment76.html |
| 8 | Breaking a 3-Bit Elliptic Curve Key with a 133-Qubit Quantum Computer (Qwork Experiment 66) | Steve Tippeconnic | 실행 2025-05-02(로그) | IBM ibm_torino, 8,192샷 | E(F₁₁), 위수 8, k = 7, 9큐비트, CZ 1,201, 깊이 2,491 | 예. 코드에 `Q_IDX = 7`(= k)을 상수로 넣음. 페이지는 "k를 오라클에 넣지 않는다"고 적음 **[직접]** | 아니오 | 가장 빈도가 높은 가역 행을 답으로 씀. 귀무 대조 없음 **[직접]** | 1차(웹 페이지 코드·로그. 온라인 존재 확인). 자가 게시, 비심사. 디코딩 정합성은 확인 안 함 | https://stevetipp.github.io/Qwork.github.io/experiment66.html |
| 9 | End-to-end compilable implementation of quantum elliptic curve logarithm in Qrisp (arXiv:2501.10228) | Diego Polimeni, Raphael Seidel | 2025-01-17 (v1). Zenodo 사본 2026-04-07 | 고전 시뮬레이션만(Qrisp 희소 시뮬레이터로 서브루틴 검사) | F₇: y² = x³ + 5x + 4, G = (3,2), 위수 10(합성수). 69큐비트, T 93,942, CX 225,246 | 아니오. 실제 EC 산술(Kaliski 역원), 군 열거 없음 **[검증자]** | 아니오. 저장소의 끝에서 끝 시험은 알려진 키와 비교(CI 제외) | 복원 결과·히스토그램 보고 없음. 저장소 시험 기준은 균일 잡음에서도 1000/1000 통과 **[검증자 계산]** | 1차(arXiv, 코드). 프리프린트 | https://arxiv.org/abs/2501.10228 · https://github.com/diehoq/quantum-elliptic-curve-logarithm |
| 10 | Leveraging State Sparsity for More Efficient Quantum Simulations | Samuel Jaques, Thomas Häner (Microsoft Quantum) | arXiv 2021-05-04. ACM TQC 3(3):1–17, 2022 | 고전 희소 상태 시뮬레이터, 무잡음 | 5–10비트 소수체 곡선 6개, 59–110큐비트, 곡선당 30회 | 회로 구성에는 d가 필요 없음(일반 점 덧셈). Q·d를 어떻게 골랐는지는 미기재 **[검증자]** | 아니오 | 실행 시간, 상태 크기, 중단 횟수만 보고. 키 복원율 보고 없음 **[검증자]** | 1차(arXiv 전문). 심사 학술지판 있음 | https://doi.org/10.1145/3491248 |
| 11 | The Present and Future of Discrete Logarithm Problems on Noisy Quantum Computers | Y. Aono, S. Liu, T. Tanaka, S. Uno, R. Van Meter, N. Shinohara, R. Nojima | arXiv 2021-11-11. IEEE TQE 3:1–21, 2022 | IBM ibm_kawasaki + 잡음 시뮬레이션 | 정수 2비트 DLP(타원곡선 아님), 가장 단순한 회로 7큐비트 | 초록으로는 판단 불가 | 초록에 언급 없음 | 후처리 성공 확률에 기반한 정량 성공 척도를 제안 **[직접, 초록만]** | 1차 초록 + Crossref·arXiv 메타데이터. 심사 학술지 | https://doi.org/10.1109/TQE.2022.3183385 |
| 12 | Brace for impact: ECDLP challenges for quantum cryptanalysis (arXiv:2508.14011v3) | P.-L. Dallaire-Demers, W. Doyle, T. Foo | v1 2025-08-19, v3 2026-10-29 | 해당 없음(문제 사다리와 자원 추정) | y² = x³ + 7, 256비트에서 6비트까지 | 비밀 스칼라를 미리 고르지 않는 NUMS 점 사용 | 해당 없음 | 해당 없음 **[직접, 초록만]** | 1차 초록 + arXiv 메타데이터. 프리프린트 | https://arxiv.org/abs/2508.14011 |

---

## 3. 각 사례가 우리 연구와 무엇이 같고 다른가

### 3.1 TEYGU (가장 가까움)
- **같은 점.** 작은 소수 위수 곡선입니다. 회로를 공개 Q만으로 만듭니다. 점 덧셈은 표로 만든 순열이고, 라벨은 군 지수가 아닙니다. 군의 비영 키를 전부 돌렸습니다. 장비는 Heron r2입니다. 디코더는 키별 템플릿 우도를 비교합니다(우리 블라인드 ML 디코더와 같은 계열).
- **다른 점.** ECDLP 회로는 반고전이 아닙니다. 제어 레지스터 2 + 2큐비트에 전체 역QFT를 씁니다. 실시간 `if_else` 리셋은 별도의 8큐비트 장난감 회로(실험 3)에서만 시험했습니다. 레지스터는 2비트로 log₂ 7보다 짧습니다. |a⟩|[a]G⟩ 상태를 `StatePreparation`으로 고전 계산해 넣습니다. "블라인드"는 키 순서를 섞었다는 뜻입니다. 같은 스크립트가 d를 들고 판정하므로 역할 분리가 없습니다. 평활 상수(0.85/0.15)는 임의로 정했고, 오인증 상한과 귀무 대조가 없습니다. 위수는 7이고 우리는 11입니다. 그들은 하드웨어를 돌렸고 우리는 돌리지 않았습니다.
- **[우리 해석]** 장비 출력이 회로와 무관하다면 argmax는 6개 회로에서 같은 키를 내므로 최대 1/6만 맞습니다. 그래서 6/6은 Q에 의존하는 잔여 신호가 있다는 증거입니다. 다만 그 크기와 오인증 확률은 정량화되지 않았습니다. 분석 출력 문자열에 "ibm_marrakesh"가 남아 있고 결과 파일의 backend는 "ibm_fez"입니다. 이 불일치는 해결하지 않았습니다.

### 3.2 Aoki / geoAlpine
- **같은 점.** 검증 필터가 아닌 통계 검정으로 "진짜 신호"를 판정하려 합니다. 귀무 모형을 명시하고 분석을 사전 등록합니다. m = 3(n = 7)의 작은 회로를 IBM Heron r2에서 돌렸습니다. 저장소에 단일 재활용 큐비트 반고전 모듈도 있습니다(j, k 각 1개).
- **다른 점.** 오라클이 점을 군 지수로 부호화해 Q 덧셈 상수가 d입니다. 키는 하나이고 블라인드가 아닙니다. 검정 대상이 다릅니다. 그들은 "j–k 상관이 있는가"를 순열 검정으로 봅니다. 우리는 "보고한 키가 틀렸을 확률"을 키별로 제한합니다. IBM에서는 p ≈ 0.61로 신호가 없었습니다. m = 3 IBM 실행(15큐비트)이 반고전 모듈을 썼는지는 확인하지 않았습니다.
- **우리에게 주는 함의.** 그들의 한계 정리 주장(결과 통계만으로는 답을 아는 적대자에 맞서 진위를 인증할 수 없음)은 우리 상한에도 해당합니다. 우리 e-값 상한은 "출력이 키를 맞혔다"를 보장할 뿐 "양자 계산이 그 일을 했다"를 보장하지 않습니다. 이 간극은 블라인드 절차와 KAT 같은 프로토콜로만 줄일 수 있습니다. 논문에 이 점을 적어야 합니다.

### 3.3 Lelli (Q-Day Prize 수상작)
- **같은 점.** 소형 곡선 Shor-ECDLP를 IBM ibm_kingston의 반고전 동적 회로(중간 측정, 리셋, `if_test`)로 돌렸습니다.
- **다른 점.** 곡선, 키 수, 방법이 다릅니다. 재활용 큐비트가 2개(j, k)입니다. QFT 위상 보정이 잘렸습니다(`max_corrections` 기본값 1). 점을 군 지수로 부호화해 d가 상수로 들어갑니다. 블라인드와 KAT가 없습니다. 성공 기준은 "후보 하나라도 [d]G == Q 통과"이며, 균일 난수로도 사실상 항상 성공합니다.
- **우리에게 주는 함의.** 우리 SPEC의 L-direct와 H-direct는 사전식(lexicographic) 라벨을 씁니다. 그래서 Q 덧셈이 "+d"로 줄지 않습니다. L-conj의 재라벨은 단계 자신의 공개 상수 C의 배수를 열거해 만들므로 G 기준 지수가 아닙니다. d가 읽히는 L-merged는 판정에서 뺐습니다(SPEC 기준, 이번 작업에서 코드는 다시 확인하지 않음). 논문에 이 구분을 명시해야 Lelli 비판이 우리에게 적용되지 않음을 보일 수 있습니다.

### 3.4 yuvadm URANDOM_DEMO와 Gidney 블로그
- **같은 점.** 둘 다 "같은 파이프라인이 난수에서도 성공하는가"를 확인하라고 요구합니다. 우리 README의 귀무 시행(균일, 주변분포 곱, 다른 키 회로)은 같은 원칙입니다.
- **다른 점.** 둘은 회로나 인증 규칙을 내놓지 않습니다. 형식적 검정도 없습니다.
- **[우리 해석]** r = 11에서 "검증된 후보가 하나라도 나왔다"를 성공으로 쓰면, 균일 잡음 아래 P(적어도 한 번 적중) = 1 − (10/11)^S입니다. S = 50에서 약 0.99, S = 100에서 약 0.99993입니다(후보가 Z₁₁에서 균일하면 1/11, 0 제외면 1/10). 그래서 우리는 이 기준을 쓰지 않습니다.

### 3.5 Tippeconnic의 3·5·6비트 실험
- **같은 점.** 작은 군의 Shor형 ECDLP를 IBM 장비에서 돌렸습니다. 3비트(Exp 66)는 우리와 같은 크기 등급입니다.
- **다른 점.** 세 실험 모두 군을 Z_n 지수 산술로 바꾸고 Q의 지수(사실상 k)를 상수로 넣습니다. 실제 곡선 산술이 없습니다. 키는 하나이고 블라인드가 아닙니다. 판정은 "상위 100개 안" 또는 "최빈 가역 행"입니다. 5비트와 6비트에서 검증자의 무잡음 재시뮬레이션은 공개된 디코딩이 장비가 완벽해도 참 키를 내지 못함을 보였습니다. 기준은 잡음만으로 각각 약 97%, 80% 통과합니다.
- **원본 패키지와의 관계.** 원본 패키지는 3–6비트 ECDLP 마일스톤을 주장했습니다. 공개된 3–6비트 "해독" 선례(Tippeconnic, 그리고 6비트를 기준선으로 쓴 Project Eleven 보도)는 지수 부호화이고 통계적 신호가 입증되지 않았습니다. 따라서 이들을 마일스톤 달성의 근거로 인용하면 안 됩니다.

### 3.6 Qrisp (Polimeni & Seidel)
- **같은 점.** F₇ 위 장난감 곡선입니다. d 없이 끝에서 끝까지 컴파일합니다.
- **다른 점.** 실제 EC 산술(Kaliski 역원)을 써서 군 열거가 없습니다. 이 축에서는 우리 표 오라클보다 강합니다. 반면 결함 허용 지향(T 약 10⁵개)이고, 전체 레지스터 QFT를 씁니다. 반고전 회로가 없습니다. 복원 결과, 블라인드, 통계, 하드웨어 대상이 없습니다. 곡선 위수가 10(합성수)이고 우리는 11(소수)입니다.

### 3.7 Jaques & Häner
- **같은 점.** 제어 큐비트 1개 반고전 QFT입니다. 일반 점 덧셈이라 d가 필요 없습니다. 게이트 수준 완전 시뮬레이션입니다.
- **다른 점.** 5–10비트 곡선이고 무잡음입니다. 키 복원율을 보고하지 않습니다. 블라인드, 통계, 장비 대상이 없습니다. 그들은 "3비트 곡선(40큐비트)은 아직 하지 않았다"고 2021년에 적었습니다. 그 뒤 Qrisp(F₇ 컴파일), Tippeconnic Exp 66(3비트, 지수 부호화, 하드웨어), TEYGU(F₁₃, 하드웨어)가 나왔으므로 이 공백을 우리 기여로 내세우면 안 됩니다.

### 3.8 Aono 등, Dallaire-Demers 등
- Aono 등은 DLP 실험의 성공을 정량 척도로 판정하자고 제안한 심사 논문입니다. 정수 DLP이고 타원곡선이 아닙니다. 초록만 읽었으므로 척도가 유한 표본 오인증을 제한하는지는 모릅니다.
- Dallaire-Demers 등은 비밀 스칼라를 미리 고르지 않는 ECDLP 문제 사다리를 제안합니다. 우리와 문제가 다르고, 배경 인용용입니다.

---

## 4. 우리 연구가 새로 더하는 점과 더하지 못하는 점

### 4.1 더한다고 말할 수 있는 점 (조합으로서, 검색 범위 안에서)
1. **절차.** 블라인드 표적, KAT 관문, KAT 데이터로만 정하는 샷 수, 봉인 대응표를 가진 심판을 사전 등록했습니다. 소형 ECDLP 공개 사례 중 이런 역할 분리를 둔 것은 찾지 못했습니다. TEYGU는 키 순서만 섞었고, geoAlpine은 단일 키의 확인 검정을 사전 등록했습니다.
2. **판정 통계.** "보고한 키가 틀렸을 확률"을 키별로 유한 표본에서 제한합니다(규칙 S, 상한 9.0 × 10⁻⁷). geoAlpine의 순열 검정은 "상관이 있는가"를 묻고, TEYGU·Lelli·Tippeconnic은 형식적 상한이 없습니다.
3. **귀무 대조.** 균일, 주변분포 곱, 다른 키 회로에서 거짓 인증 0회(80만 회, 1.23 × 10⁷회)를 보고합니다. 원칙은 yuvadm·Gidney와 같고, 우리 디코더에 맞춰 구현했습니다.
4. **회로.** 하나의 재활용 제어 큐비트로 두 레지스터(4 + 4단계)를 처리하는 반고전 ECDLP 회로를 5큐비트에 넣었습니다. 키를 쓰지 않는 표 오라클이고, 라벨이 군 지수가 아닙니다. 위수 11, 키 10개 전부입니다. 도달 집합 블록(H-direct)으로 CZ를 키당 323–337개로 줄였습니다.
5. **독립 재시뮬레이션.** L-direct의 규칙 S 인증 확률을 Aer와 별도 구현(dmsim 정확 법칙)으로 다시 계산했습니다. 두 경로는 같은 잡음 모형 정의를 쓰므로 구현만 확인합니다. H-direct는 아직 규칙 S 기준으로 Aer와 비교하지 않았습니다(README).

### 4.2 더하지 못하는 점 (정직하게 적어야 할 것)
1. **하드웨어 결과가 없습니다.** 다른 사람들은 IBM Heron급 장비에서 실제로 돌렸습니다(TEYGU 6/6 주장, Lelli, geoAlpine의 신호 없음 결과). 우리 주장은 모두 가정한 잡음 모형의 시뮬레이션입니다.
2. **작은 사례의 시연 자체는 새롭지 않습니다.** 작은 곡선 Shor-ECDLP의 IBM 실행, d를 쓰지 않는 소형 회로, 키 전부를 돌린 실행은 형태는 다르지만 이미 있습니다. 특히 TEYGU는 설계 축 여러 개가 겹칩니다(Q만 사용, 표 오라클, 키 전부, Heron r2).
3. **제어 큐비트 1개 반고전 QFT 자체는 표준입니다.** Griffiths–Niu, Mosca–Ekert, Beauregard 이후의 기법이고, IBM 동적 회로 QFT도 이미 있습니다(Bäumer 2024b, Córcoles 2021; `LITERATURE.md` §1).
4. **d를 쓰지 않는 성질은 우리만의 것이 아닙니다.** Qrisp는 군 열거 없이 실제 산술로 했습니다. 우리 표 오라클은 11점 군을 열거해야 하므로 고전 해법과 같은 일을 합니다. 그래서 암호 해독이 아니라 하드웨어 벤치마크입니다.
5. **통계로 판정하자는 생각은 새롭지 않습니다.** Gidney, yuvadm, geoAlpine, Aono 등이 이미 주장하거나 구현했습니다. 우리가 더하는 것은 특정한 형태(키별 e-값 상한)입니다.
6. **상한의 범위가 좁습니다.** 상한은 모형 클래스 가정 아래에서만 성립합니다. 양자 출처(provenance)를 인증하지 않습니다.
7. **크기가 아주 작습니다.** r = 11은 Lelli·geoAlpine이 다룬 크기보다 작습니다. 다만 그들의 큰 크기 결과는 검증 필터 영역이라 신호의 증거가 아닙니다.

### 4.3 논문에서 피할 표현
- "최초의 d-free ECDLP", "최초의 블라인드 ECDLP", "최초의 전체 키 복원", "IBM에서 최초의 반고전 ECDLP", "Shor-ECDLP 최초의 통계적 인증"은 쓰지 않습니다.
- 써도 되는 표현의 예: "2026-12-07까지 우리가 찾은 범위에서, 위 다섯 요소를 함께 갖춘 공개 연구는 없었다. 우리 결과는 시뮬레이션이다."

---

## 5. 확인하지 못한 것과 검색 한계

- **입력 목록 잘림.** 검증 단계가 넘긴 목록은 7번째 항목(Qrisp) 중간에서 잘렸습니다. 그 뒤 항목이 있었는지 모릅니다. 작업 폴더에는 다른 후보를 살핀 흔적이 있습니다(Classiq ECDLP 노트북, 한국어 블로그의 Qiskit ECDLP 구현, Bagourd 2025, Cao–Liu의 Monz 비판 노트, Zhu 등의 중간 측정 양자성 증명, 블라인드 양자 계산 논문, 다른 Q-Day 14비트 ibm_fez 산출물, QUBO 변환 논문). 이들은 검증 결과를 받지 못해 이 문서에서 평가하지 않았습니다.
- **제가 직접 더한 항목의 범위.** TEYGU, geoAlpine, Exp 66, Aono 등, Dallaire-Demers 등은 제가 직접 확인했습니다. 범위는 표의 "출처 품질" 열에 적은 만큼입니다. TEYGU와 geoAlpine은 재실행하지 않았습니다. IBM job ID도 IBM에서 조회하지 않았습니다. Aono 등과 Dallaire-Demers 등은 초록만 읽었습니다. geoAlpine의 Zenodo 프리프린트 본문과 Quantinuum 물리 QPU 결과(사전 등록 이후)는 확인하지 않았습니다. Exp 66의 디코딩 공식과 이상 출력의 정합성은 확인하지 않았습니다.
- **Project Eleven.** 공식 블로그가 HTTP 403이었습니다. 수상 사실은 보도자료 사본에서 왔습니다. "15비트 키"가 Lelli 저장소의 어느 문제인지는 확인하지 못했습니다.
- **2차 출처로만 아는 것.** Project Eleven X 게시물의 Community Note, 약 20줄 고전 재현 보도, 하드웨어 약 70큐비트라는 인용은 2차 출처(Protos, Decrypt)뿐입니다.
- **검색하지 않은 곳.** Google Scholar·Web of Science 전수 검색, 중국어·일본어 학술지, 비색인 블로그와 SNS, IBM 커뮤니티 게시물, Q-Day 2라운드의 다른 제출물. 자가 게시 저장소는 빠르게 나타납니다. TEYGU는 작업일 하루 전에 공개됐습니다. 논문 제출 직전에 다시 검색해야 합니다.
- **위키·메모리.** `llm-wiki` CLI가 이 컴퓨터에 없습니다. Hindsight 엔드포인트는 이번 세션에서 연결되지 않았습니다(ECONNREFUSED). 위키와 메모리에는 아무것도 쓰지 않았습니다.
- **`LITERATURE.md`가 놓친 것과 고칠 것.**
  - 놓친 항목: 표의 1–5, 7–12번(Tippeconnic 5비트만 §4.4에 있었음). 특히 TEYGU, geoAlpine, Lelli, Qrisp, Jaques–Häner입니다.
  - "Shor형 이산로그 QPE 출력의 오인증 확률을 통제하는 통계적 인증 1차 문헌은 찾지 못했다"는 문장은 고쳐야 합니다. geoAlpine(순열 검정, 사전 등록, 자가 게시)과 Aono 등(정량 성공 척도, 심사 논문)이 있습니다. 둘 다 키별 유한 표본 오인증 상한은 아니지만, 통계적 판정 기준을 제안한 선례입니다.
  - §4.4 Tippeconnic 항목과 모순은 없습니다. 검증자의 재시뮬레이션(공개 상수로는 k = 25, 7이 아님)은 §4.4의 "Q = 7P → 23 표기 불일치" 지적을 강화합니다.
- **논문 초안.** `background.tex`는 Tippeconnic2025와 Bagourd2025를 "소형 실험을 보고하고 실제 장애를 논의한 프리프린트"로만 소개합니다. Tippeconnic 결과의 지수 부호화와 잡음 통과 문제를 반영하도록 표현을 바꾸는 것이 좋습니다.

---

## 6. 논문 관련 연구 절에 넣을 인용 후보 (검증된 것만)

아래는 1차 자료를 검증 단계나 제가 직접 읽은 항목입니다. 웹 자료는 접근일 2026-12-07을 적습니다.

| 키(제안) | 서지 | 확인 수준 | 넣을 자리와 용도 |
|:--|:--|:--|:--|
| TEYGU2026 | TEYGU Security Research, "TEYGU secp256k1 Quantum Cryptanalysis…", GitHub `teygu/teygu-secp256k1-quantum-research`, 커밋 8e8210f (2026-12-06), `ibm-fez-qpu/` | [직접] 코드·결과 | 가장 가까운 하드웨어 선례. Q만 쓰는 표 오라클, 키 6개, Heron r2. 형식적 상한·역할 분리 없음 |
| Aoki2026 | Y. Aoki 외, "Beyond the Verification Filter — A Recovery-Free Genuineness Test for Shor-ECDLP, and Its Fundamental Limit," Zenodo, 2026, DOI 10.5281/zenodo.20636286; 코드 GitHub `geoAlpine/ai-quantum-cryptanalysis` | [직접] README·사전 등록·코드 일부. Zenodo는 메타데이터만 | 통계적 진위 검정과 사전 등록의 선례. 한계 정리 주장. 본문 인용 전 Zenodo 본문 확인 필요 |
| Lelli2026 | G. Lelli, "Shor's Algorithm for ECDLP" (Q-Day Prize 제출물), GitHub `GiancarloLelli/quantum` (2026-03-28 – 04-05) | [검증자] | 반고전 동적 회로 ECDLP의 IBM 실행. 지수 부호화와 검증 필터 문제 |
| Adam2026urandom | Y. Adam, "URANDOM_DEMO.md," GitHub `yuvadm/quantumslop`, 커밋 25ad2e7 (2026-04-24) | [검증자] | 난수 대체 귀무 대조의 근거 |
| Gidney2026QDay | C. Gidney, "The predictable failure of the QDay Prize," Algorithmic Assertions (blog), 2026-04-25 (갱신 04-26), https://algassert.com/post/2601 | [검증자] | "깨져야 할 때 깨지는지" 원칙 |
| Tippeconnic2025 (기존 키) | S. Tippeconnic, arXiv:2507.10592 (2025) | [검증자] 전문 + 재시뮬레이션 | 기존 인용 유지. 지수 부호화와 상위 100개 기준의 잡음 통과(≈ 0.97)를 함께 서술 |
| Tippeconnic2025exp76 | S. Tippeconnic, "Breaking a 6-Bit Elliptic Curve Key using IBM's 133-Qubit Quantum Computer," Qwork Experiment 76 (실행 2025-07-27) | [검증자] | Project Eleven의 "512배" 기준선. 우연 수준 결과 |
| Tippeconnic2025exp66 | S. Tippeconnic, "Breaking a 3-Bit Elliptic Curve Key with a 133-Qubit Quantum Computer," Qwork Experiment 66 (실행 2025-05-02) | [직접] 페이지 코드·로그 | 우리와 같은 3비트 등급의 지수 부호화 선례 |
| PolimeniSeidel2025 | D. Polimeni, R. Seidel, "End-to-end compilable implementation of quantum elliptic curve logarithm in Qrisp," arXiv:2501.10228 (2025) | [검증자] + arXiv 메타데이터 [직접] | F₇ 위 d-free 실제 산술 컴파일. 우리 표 오라클과 대비 |
| JaquesHaner2022 | S. Jaques, T. Häner, "Leveraging State Sparsity for More Efficient Quantum Simulations," ACM Trans. Quantum Comput. 3(3):1–17 (2022), DOI 10.1145/3491248 | [검증자] + Crossref [직접] | 제어 큐비트 1개 반고전 Shor-ECDLP의 완전 시뮬레이션(5–10비트) |
| Aono2022 | Y. Aono 외, "The Present and Future of Discrete Logarithm Problems on Noisy Quantum Computers," IEEE Trans. Quantum Eng. 3:1–21 (2022), DOI 10.1109/TQE.2022.3183385 | [직접] 초록 + Crossref | DLP 실험의 정량 성공 척도. 본문 인용 전 척도 정의 확인 필요 |
| DallaireDemers2025 | P.-L. Dallaire-Demers, W. Doyle, T. Foo, "Brace for impact: ECDLP challenges for quantum cryptanalysis," arXiv:2508.14011 (v3, 2026) | [직접] 초록 + arXiv 메타데이터 | 배경: 비밀을 미리 고르지 않는 문제 사다리 |

### `background.tex`의 "Compiled Shor and its critique" 문단 교체 초안 (영문, 검토용)

```text
Recent small elliptic-curve Shor experiments on IBM hardware encode group elements by their
discrete-log index, so the controlled "add Q" gate carries the key as a constant
[Tippeconnic2025, Tippeconnic2025exp66, Tippeconnic2025exp76, Lelli2026]; their success criteria
(a key among the top-100 outcomes, or any candidate passing [d]G = Q) are met by uniform noise
with high probability [Adam2026urandom, Gidney2026QDay]. Aoki proposed a permutation test and a
pre-registered confirmation run to separate genuine signal from such verification-filter
recovery [Aoki2026]. A self-published key-free table oracle on a 7-element curve is reported to
recover all six keys on an IBM Heron r2 device, without a formal error bound [TEYGU2026]. Key-free circuits with genuine
curve arithmetic exist for toy curves in simulation [PolimeniSeidel2025, JaquesHaner2022].
Our contribution is not a first demonstration: it is a blind, KAT-gated protocol with a per-key
finite-sample false-certification bound for a one-control-qubit semiclassical circuit, verified
in simulation only.
```
