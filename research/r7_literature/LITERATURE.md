# R7 선행연구 조사: E(F₇) 반고전 Shor-ECDLP 동적 회로 재설계 관련 문헌

- 작성일: 2026-12-07
- 대상 설계: `research/r6_m4_redesign/SPEC.md` (r = 11, 제어 큐비트 1개 재활용 반고전 QPE, 중간 측정·리셋·피드포워드 rz 보정, 라벨 룩업 점 덧셈을 제어 4비트 순열로 합성, 블라인드 ML 디코더와 인증 임계값, 600 QPU초 예산)
- 기계 판독용 목록: `refs.json` (같은 디렉터리)

## 조사 방법과 한계

- **DOI 검증.** 학술지·학회 DOI는 Crossref REST API(`api.crossref.org/works/<DOI>`)로 조회해 제목·저자·권·쪽을 대조했습니다. arXiv에만 있는 문헌은 DataCite(`api.datacite.org`)에서 `10.48550/arXiv.<id>`를 확인했습니다. arXiv ID는 arXiv API로 제목·저자·journal_ref·doi 필드를 대조했습니다. 아래 표기 **[검증]**은 이 대조가 일치했다는 뜻입니다.
- **본문 접근.** arXiv PDF(합법 OA), 출판사 OA 페이지(CC BY), IACR ePrint 초록 페이지만 썼습니다. Sci-Hub·LibGen 등은 쓰지 않았습니다. IACR ePrint PDF는 봇 확인(Cloudflare) 페이지가 떠서 우회하지 않았습니다. Taylor & Francis와 Project Euclid 페이지는 403 또는 빈 응답이어서 해당 문헌은 메타데이터만 확인했습니다.
- **접근 수준 표기.** "전문(arXiv vN)" = 그 판본 전체를 읽음. "초록만" = 초록만 읽음. "메타데이터만" = DOI·서지만 확인하고 내용은 읽지 못함. 수치는 읽은 판본 기준이며 출판본과 다를 수 있습니다.
- **"우리 해석" 표시.** 논문이 말한 내용이 아니라 우리 설계에 적용한 추론이나 우리가 한 계산입니다.
- **위키.** 사용자 지침의 `llm-wiki` CLI 경로(`/Users/topamini/Developer/llm-wiki-drive/.venv/bin/llm-wiki`)가 이 컴퓨터에 없어 위키는 조회하지 못했습니다. Hindsight recall에는 R2 주변분포 정리 기록 1건 외에 관련 문헌 기록이 없었습니다. 위키·메모리에는 아무것도 쓰지 않았습니다.
- **구성.** 핵심 문헌 36편은 항목마다 전체 형식으로 적었고(§1–§6), 보조 문헌 16편은 §7 표에 한 줄씩 정리했습니다. 6.2에서 언급한 Ramdas 등(2023)까지 합쳐 `refs.json`에는 53편이 있습니다.

---

## §1. 반고전·반복 QFT, 큐비트 재활용, 동적 회로의 중간 측정 오류

### 1.1 Griffiths & Niu (1996) — 반고전 푸리에 변환
- 서지: R. B. Griffiths, C.-S. Niu, "Semiclassical Fourier Transform for Quantum Computation," *Phys. Rev. Lett.* **76**(17), 3228–3231 (1996).
- DOI: 10.1103/PhysRevLett.76.3228 **[검증]**
- OA: https://arxiv.org/abs/quant-ph/9511007 · 접근: 초록만
- 요약: Shor 알고리즘의 마지막 QFT와 측정을 반고전 방식으로 바꿀 수 있음을 보였다. 한 비트의 측정 결과(고전 신호)가 다음 비트에 할 측정의 종류를 정한다. 그 결과 QFT의 2큐비트 게이트가 모두 고전 제어 1큐비트 게이트로 바뀐다.
- **우리 설계에 주는 함의:** SPEC의 rz(−π/2^(s−t)) 보정은 이 구성 그대로이므로 QFT 부분의 CZ는 0개이고, 회로의 CZ는 전부 오라클 단에서 나온다. 같은 구조 때문에 앞 단의 측정 오류가 뒤 단의 보정 각도로 전파된다. 디코더 잡음 모델은 측정 오류를 "기록 오류 + 이후 보정 오류"로 함께 다루어야 한다(R1 모델과 같은 방향).

### 1.2 Mosca & Ekert (1999; 학회 1998) — 고유값 추정과 제어 큐비트 1개
- 서지: M. Mosca, A. Ekert, "The Hidden Subgroup Problem and Eigenvalue Estimation on a Quantum Computer," in *Quantum Computing and Quantum Communications (QCQC'98)*, LNCS 1509, pp. 174–188, Springer (Crossref 발행연도 1999).
- DOI: 10.1007/3-540-49208-9_15 **[검증]**
- OA: https://arxiv.org/abs/quant-ph/9903071 · 접근: 전문(arXiv v1)
- 요약: 순서 찾기, 이산로그, 아벨 숨은 부분군 문제를 모두 고유값 추정으로 서술했다. 이산로그에서 위수 r을 알면 k/r과 (km mod r)/r을 추정하는 데 log r 비트 정밀도면 충분하다(연분수 전개용 2 log r 비트가 필요 없음). 측정을 제어 회전보다 먼저 할 수 있으므로, 제어 큐비트 하나를 측정·재준비하며 되풀이 쓰거나 날아가는 큐비트(flying qubit)를 차례로 쓸 수 있다고 정리했다.
- **우리 설계에 주는 함의:** r = 11을 알고 있으므로 m_a = m_b = ⌈log₂ 11⌉ = 4가 이론적 기준점이고 (4,4)보다 긴 레지스터는 필요 없다. (2,2)–(3,3) 설정은 샷당 정보가 모자라 여러 샷을 결합해야 하며, 이는 §3의 Ekerå 트레이드오프와 같은 성격이다. 제어 큐비트 1개 구조는 SPEC과 같다.

### 1.3 Parker & Plenio (2000) — 순수 큐비트 1개와 혼합 상태 레지스터
- 서지: S. Parker, M. B. Plenio, "Efficient Factorization with a Single Pure Qubit and log N Mixed Qubits," *Phys. Rev. Lett.* **85**(14), 3049–3052 (2000).
- DOI: 10.1103/PhysRevLett.85.3049 **[검증]**
- OA: https://arxiv.org/abs/quant-ph/0001066 · 접근: 전문(arXiv v3)
- 요약: 순수 큐비트 1개와 임의의 혼합 상태(최대 혼합 포함)에 있는 log₂ N 큐비트만으로 Shor 인수분해를 효율적으로 할 수 있음을 보였다. 작업 레지스터의 각 기저 상태는 어떤 수열(궤도)의 고유상태 중첩이므로 위상 추정이 그대로 작동한다.
- **우리 설계에 주는 함의(우리 해석):** 소수 위수 군에서 작업 레지스터가 O가 아닌 다른 군 원소에서 시작해도 고유모드 k의 가중치는 균일하고 위상만 달라지므로 (u,v) 분포는 같다. 따라서 *시작 시점*에 레지스터가 다른 유효 라벨(1–10)에 있는 오류는 무해하다. 그러나 중간 단의 비트 반전은 군의 평행이동이 아니어서 해롭다. 미사용 라벨 11–15로 새는 성분은 완비화 순열이 만드는 가짜 위상을 낸다. 완비화를 "11–15 고정"으로 고르면 이 성분은 d와 무관한 배경(u = v = 0 근처)이 되어 디코더의 배경항이 흡수한다. 완비화를 비용 최소화로 고를지 배경 단순화로 고를지 정해야 한다.

### 1.4 Beauregard (2003) — 2n+3 큐비트 Shor 회로와 제어 큐비트 1개 기법
- 서지: S. Beauregard, "Circuit for Shor's algorithm using 2n+3 qubits," *Quantum Inf. Comput.* **3**(2), 175–185 (2003).
- DOI: 10.26421/QIC3.2-8 **[검증]**
- OA: https://arxiv.org/abs/quant-ph/0205095 · 접근: 전문(arXiv v3)
- 요약: n비트 정수를 2n+3 큐비트, O(n³ lg n) 게이트, 깊이 O(n³)으로 인수분해하는 회로를 제시했다. §2.4 "one controlling-qubit trick"에서 제어-U 게이트들이 서로 교환하고 역QFT를 반고전으로 적용할 수 있으므로 제어 큐비트 하나로 충분하다고 설명한다. 그림 8은 측정 결과에 따른 R 회전과 조건부 X(반전)로 제어 큐비트를 재사용한다.
- **우리 설계에 주는 함의:** SPEC의 "H → 제어 이동 → rz 보정 → H → 측정 → 조건부 X 리셋" 순서는 Beauregard 그림 8의 표준형이다. 이 형식에서는 측정이 틀리면 리셋도 틀린다(R1 지적). 하드웨어 `reset` 명령을 쓰는 변형과 오류 구조를 비교할 가치가 있다.

### 1.5 Martín-López et al. (2012) — 큐비트 재활용 Shor (광자, N = 21)
- 서지: E. Martín-López, A. Laing, T. Lawson, R. Alvarez, X.-Q. Zhou, J. L. O'Brien, "Experimental realization of Shor's quantum factoring algorithm using qubit recycling," *Nat. Photonics* **6**(11), 773–776 (2012).
- DOI: 10.1038/nphoton.2012.259 **[검증]**
- OA: https://arxiv.org/abs/1111.4147 · 접근: 전문(arXiv v2)
- 요약: n큐비트 제어 레지스터를 n번 재활용하는 큐비트 하나로 바꾸어 N = 21, x = 4의 순서 찾기를 광자 2개로 구현했다. 작업 레지스터는 큐트릿 하나이며, 실제로 도달하는 상태 {1, 4, 16}을 log₄ 값으로 라벨링했다(N, x에 맞춘 컴파일). 측정과 피드포워드 대신 사후선택을 썼다. 제어 레지스터 출력 확률은 이상값 (3/8, 1/4, 1/8, 1/4)과 충실도 99 ± 4%로 일치했다.
- **우리 설계에 주는 함의:** (1) 작업 레지스터를 "이산로그 라벨"로 표현하는 것은 컴파일 시연의 표준 수법이며 SPEC의 L-merged와 같은 계열이다. 이 경우 암호해독 증거가 아니라고 공시해야 한다. (2) 사후선택 재활용은 실시간 피드포워드가 아니다. 우리는 단일 동적 회로로 실시간 피드포워드를 써야 "반고전 QFT 실행"이라 부를 수 있다. (3) 99%는 소형 광학 회로의 값이라 수백 CZ 회로의 기대치로 쓰면 안 된다.

### 1.6 Monz et al. (2016) — 확장 가능한 Shor (이온, Kitaev 방식)
- 서지: T. Monz, D. Nigg, E. A. Martinez, M. F. Brandl, P. Schindler, R. Rines, S. X. Wang, I. L. Chuang, R. Blatt, "Realization of a scalable Shor algorithm," *Science* **351**(6277), 1068–1070 (2016).
- DOI: 10.1126/science.aad9480 **[검증]**
- OA: https://arxiv.org/abs/1507.08852 · 접근: 전문(arXiv v1)
- 요약: 반고전 QFT, 단일 큐비트 순차 판독, 피드포워드, 큐비트 재활용을 쓰는 Kitaev 방식으로 이온트랩에서 15를 인수분해했다(3비트 해상도, 밑 a ∈ {2, 7, 8, 11, 13}). SSO는 0.968, 0.964, 0.966, 0.901, 0.972였지만, 정답 주기를 주는 출력의 확률은 56(2), 51(2), 54(2), 47(2), 50(2)%였고 99% 신뢰에는 약 8회 실행이 필요했다. 첫 곱셈은 입력이 |1⟩ 하나뿐이므로 |1⟩ → |a^(2^k) mod N⟩ 사상으로 단순화했다. 이후 단을 "가능한 출력만 다루는 사상"으로 바꾸는 것은 단마다 경우가 지수적으로 늘고 결국 고전 인수분해만큼 어렵다고 지적하며 전체 모듈러 곱셈기를 구현했다.
- **우리 설계에 주는 함의:** (1) **도달 집합 단순화(우리 해석).** a-단을 먼저 실행하면 각 단 입력에 도달하는 점은 공개 상수 G만으로 정해진다. 이산로그로 쓰면 a0 입력 {0}, a1 입력 {0, 8}, a2 입력 {0, 1, 4, 8}, a3 입력 {0, 1, 2, 3, 4, 6, 8, 10}이다. 첫 단은 "제어 쓰기"(|0000⟩ → |label([8]G)⟩ = |1010⟩, CNOT 2개 수준)로 충분하고, a1–a3도 2/4/8개 입력에서만 정확하면 된다. d를 쓰지 않으므로 L-direct/L-conj 정책을 어기지 않지만, SPEC §2의 "모든 used label에서 정확" 조건을 a-단에 한해 "도달 집합에서 정확"으로 바꿔야 한다. b-단은 입력이 11점 전부이므로 적용할 수 없다. (2) 초록의 "90% 초과"는 SSO 값이고, 사용자가 원하는 "정답 주기" 확률은 47–56%였다. 우리도 SSO·TVD가 아니라 인증된 키 복원율로 보고해야 한다.

### 1.7 Córcoles et al. (2021) — IBM 동적 회로로 반복 위상 추정
- 서지: A. D. Córcoles, M. Takita, K. Inoue, S. Lekuch, Z. K. Minev, J. M. Chow, J. M. Gambetta, "Exploiting Dynamic Quantum Circuits in a Quantum Algorithm with Superconducting Qubits," *Phys. Rev. Lett.* **127**(10), 100501 (2021).
- DOI: 10.1103/PhysRevLett.127.100501 **[검증]**
- OA: https://arxiv.org/abs/2102.01682 · 접근: 전문(arXiv v1)
- 요약: IBM 14큐비트 프로세서의 트랜스몬 2개로 적응형 반복 위상 추정(IPE, 동적 회로)과 비적응형 Kitaev 방식을 최대 10비트, 무작위 위상 600개에서 비교했다. 판독 오류는 P(0|1) = 0.0104, P(1|0) = 0.0062(100 kHz 반복)였고, 조건부 리셋을 두 번 한 뒤 리셋 오류는 0.01이었다. 측정·리셋 사이클을 두 번 반복해 총 리셋 지연은 1.4 µs였다(판독 펄스 300 ns, 상태 판정 488 ns, 리셋 펄스 585 ns). 제어-U^(2^(k−1))은 위상을 미리 2^(k−1)배 한 제어-U′(CNOT 2개)로 구현했다. 측정 횟수(자원)가 약 100회 미만일 때 IPE의 오류가 일관되게 낮았고, 자원이 늘면 두 방식이 비슷해졌다. 이득은 "잡음과 지연이 충분히 낮을 때"만 생긴다고 결론지었다.
- **우리 설계에 주는 함의:** (1) 리셋 오류(0.01, 시뮬레이션 가정값 0.03)가 판독 오류와 같은 크기이므로, SPEC 잡음 모델에 측정 오류와 별개로 리셋 오류 항을 넣어야 한다. (2) 측정·리셋 지연(µs 단위) 동안 레지스터 4큐비트가 쉬는 시간이 동적 회로의 주된 대가다. (3) U^(2^k)를 따로 "컴파일"한 것은 U가 알려진 벤치마크라 정당했다. 우리 단 상수 [2^j]G, [2^j]Q도 공개 정보로 계산하므로 같은 정당성을 가진다.

### 1.8 Govia et al. (2023) — 중간 측정용 무작위 벤치마킹 묶음 (IBM)
- 서지: L. C. G. Govia, P. Jurcevic, C. J. Wood, N. Kanazawa, S. T. Merkel, D. C. McKay, "A randomized benchmarking suite for mid-circuit measurements," *New J. Phys.* **25**(12), 123016 (2023).
- DOI: 10.1088/1367-2630/ad0e19 **[검증]**
- OA: https://arxiv.org/abs/2207.04836 · 접근: 전문(arXiv v2)
- 요약: RB를 확장해 측정 큐비트와 인접 비측정(관객) 큐비트의 측정 유발 오류를 검출·정량하는 mcm-rb 묶음을 제안했다. IBM Falcon R8(ibm_peekskill)에서 17큐비트를 동시에 측정했다(두 배치로 27개 중 23개). 대부분의 관객 큐비트에 측정 유발 오류가 있었고, 여러 쌍에서 측정 유발 2큐비트 오류의 증거가 보였다. 측정 토모그래피로 본 가장 큰 오류원은 Stark shift가 만드는 결맞는 Z 위상 오류였다. 그림 2의 관객 큐비트 적합값은 쌍에 따라 크게 달랐고 큰 값은 10⁻² 수준(예: 1.4×10⁻²)이었다.
- **우리 설계에 주는 함의:** 제어 큐비트를 최대 8번 측정하는 동안 레지스터 4큐비트는 관객이다. 관객 큐비트의 결맞는 Z 오류는 레지스터 중첩의 위상, 곧 정보를 직접 손상한다. 결맞는 오류는 DD(X 에코)로 상당 부분 상쇄할 수 있으므로 레지스터 DD가 첫 번째 완화책이다. 측정 큐비트(제어)와 레지스터의 배치(T5 허브 대 path5 중앙)를 고를 때 측정 유발 오류가 작은 이웃을 고르는 근거가 된다.

### 1.9 Bäumer et al. (2024a) — 동적 회로로 장거리 얽힘 (IBM, 오류 예산)
- 서지: E. Bäumer, V. Tripathi, D. S. Wang, P. Rall, E. H. Chen, S. Majumder, A. Seif, Z. K. Minev, "Efficient Long-Range Entanglement Using Dynamic Circuits," *PRX Quantum* **5**(3), 030339 (2024).
- DOI: 10.1103/PRXQuantum.5.030339 **[검증]**
- OA: https://arxiv.org/abs/2308.13065 · 접근: 전문(arXiv v2)
- 요약: 99개 중간 측정을 피드포워드해 최대 101큐비트 거리의 CNOT 텔레포테이션과 GHZ 준비를 했다. 오류 예산 λ_tot = t_idle·λ_idle + N_CNOT·λ_CNOT + N_meas·λ_meas를 쓰고, 과정 충실도의 느슨한 하한을 e^(−λ_tot)로 두었다. 동적 회로는 λ_meas < 3λ_CNOT일 때 대규모에서 유리하다. 그림 7 모델값은 μ = (t_meas + t_ff)/t_cnot ≈ 3.65, λ_idle = 0.03, λ_CNOT = 0.02, λ_meas = 0.03이다. 장비 값은 ibm_sherbrooke 판독 1.2 µs·피드포워드 약 0.7 µs·2Q 0.5 µs, ibm_peekskill 판독 0.9 µs·피드포워드 약 0.7 µs였다. 교차점에서 충실도 0.5를 넘으려면 λ_CNOT = 0.01일 때 λ_meas ≲ 0.003, λ_CNOT = 0.001일 때 λ_meas ≲ 0.012가 필요하다고 추정했다.
- **우리 설계에 주는 함의(우리 계산):** 같은 1차 예산을 쓰면 우리 회로는 λ_tot ≈ N_CZ·e2 + 8·λ_meas + t_idle·λ_idle이다. 측정 8회 × λ_meas(0.01–0.03) = 0.08–0.24로, e2 = 2×10⁻³에서 CZ 40–120개와 같다. 단당 CZ가 수십 개로 줄면 중간 측정이 지배 오류원이 되므로, m_a + m_b(측정 횟수)를 줄이는 것이 CZ를 줄이는 것만큼 중요하다. (m_a, m_b) 선택을 "인증까지 샷 수"로 하자는 SPEC §4의 결정 지표를 지지한다.

### 1.10 Bäumer et al. (2024b) — 동적 회로로 QFT (IBM, FC-DD)
- 서지: E. Bäumer, V. Tripathi, A. Seif, D. Lidar, D. S. Wang, "Quantum Fourier Transform Using Dynamic Circuits," *Phys. Rev. Lett.* **133**(15), 150602 (2024).
- DOI: 10.1103/PhysRevLett.133.150602 **[검증]**
- OA: https://arxiv.org/abs/2403.09514 · 접근: 전문(arXiv v2)
- 요약: 측정이 바로 뒤따르는 QFT를 O(n²) 2큐비트 게이트 대신 O(n) 중간 측정과 피드포워드(반고전 QFT)로 구현했다. ibm_kyiv(127큐비트 Eagle)에서 인증된 과정 충실도가 16큐비트까지 50% 초과, 37큐비트까지 1% 초과였다. DD가 없으면 n > 9에서 1% 미만으로 떨어졌다. 판독 τ_readout = 1244 ns(측정 펄스 781 ns + 지연 463 ns), 피드포워드 τ_FF = 653 ns이고 피드포워드 중에는 펄스를 넣을 수 없다. 그래서 피드포워드 구간 양 끝에 X 펄스(X2)를, 남은 591 ns에 XY4를 넣는 "feed-forward-compensated DD(FC-DD)"를 제안했고 충실도가 크게 올랐다. 과정 충실도를 효율적으로 인증하는 방법도 함께 제시했다.
- **우리 설계에 주는 함의:** (1) 반고전 QFT를 IBM 동적 회로로 돌린 가장 가까운 선례다. (2) 레지스터 DD는 필수다. 그런데 IBM Sampler의 자동 DD는 동적 회로와 호환되지 않으므로(R5 S8), FC-DD처럼 X/Y 펄스를 회로에 직접 넣고 피드포워드 구간에는 펄스를 두지 않는 제약을 반영해야 한다. (3) Eagle 값 1244 + 653 ns ≈ 1.9 µs/회는 SPEC의 K-median(0.6 + 0.6 µs)과 K-slow(1.6 + 2.0 µs) 사이다. Heron `measure_2` 실측값은 계정으로 확인해야 한다. (4) 우리 계산: 측정 최대 8회 × 1.2–1.9 µs = 9.6–15.2 µs 유휴이며, T2 = 136 µs에서 e^(−t/T2) 기준으로 레지스터 큐비트당 결맞음 손실은 약 6.8–10.6%다(DD가 없을 때의 거친 추정).

### 1.11 Hothem et al. (2025) — 회로 안에서 잰 중간 측정 오류율
- 서지: D. Hothem, J. Hines, C. Baldwin, D. Gresh, R. Blume-Kohout, T. Proctor, "Measuring error rates of mid-circuit measurements," *Nat. Commun.* **16**(1), 5761 (2025).
- DOI: 10.1038/s41467-025-60923-x **[검증]**
- OA: https://arxiv.org/abs/2410.16706 · 접근: 전문(arXiv v1; 출판본 수치와 대조하지 않음)
- 요약: 다큐비트 회로에서 중간 측정(MCM)이 유발하는 오류율을 재는 첫 RB 프로토콜(QIRB)을 제시했다. 20큐비트 이온트랩에서 미검출 크로스토크를 찾아 없앴다(추정 ε_MCM 0.63 ± 0.09% → 0.29 ± 0.06%). IBM 27큐비트 ibmq_algiers에서는 관측된 층 오류율이 보정 데이터 기반 예측의 4–5배였고, n = 15에서 ε_MCM이 예측의 26배였다. XX DD를 넣자 층 오류율이 약 22%, ε_MCM이 최대 38% 줄었지만 차이의 대부분은 남았다.
- **우리 설계에 주는 함의:** IBM 공개 판독 오류(kingston 1.08×10⁻²)는 회로 속 MCM 오류를 크게 과소평가할 수 있다. SPEC 잡음 설정(e_ro = 1.0–1.5×10⁻²)은 낙관적일 가능성이 크므로, 캠페인에 알려진 답 대조(KAT)와 MCM 오류의 현장 추정 회로(예: 반복 측정)를 넣어야 한다. DD는 도움이 되지만 완전한 해결책은 아니다.

### 1.12 Koh, Koh & Thompson (2026) — 피드포워드가 있는 중간 측정의 판독 오류 완화
- 서지: J. M. Koh, D. E. Koh, J. Thompson, "Readout Error Mitigation for Mid-Circuit Measurements and Feedforward," *PRX Quantum* **7**(1), 010317 (2026).
- DOI: 10.1103/cj89-4h5t **[검증]**
- OA: https://arxiv.org/abs/2406.07611 · 접근: 전문(arXiv v2) 중 초록·방법 개요만 확인
- 요약: 피드포워드 층 수와 무관하게, 회로 깊이와 2큐비트 게이트 수를 늘리지 않고 MCM 판독 오류를 완화하는 일반 프로토콜을 제안했다. 측정 앞뒤에 무작위 X를 넣고 고전 비트를 뒤집는 비트반전 평균화와 확률적 재가중을 결합한다. 초전도 장비(예: ibmq_kolkata)의 동적 리셋, GHZ 준비, 다단 텔레포테이션에서 오류를 최대 약 60% 줄였다. 대가는 표본 오버헤드 ξ²다.
- **우리 설계에 주는 함의:** 이 방법은 기댓값을 완화하므로 샷별 ML 디코딩에 바로 쓰지는 못한다. 다만 비트반전 평균화(측정 트월링)는 MCM 오류를 대칭 채널로 만들어 디코더 잡음 모델을 단순하게 할 수 있다. 이때 뒤집힌 고전 비트를 rz 보정 논리에도 반영해야 한다. 표본 오버헤드는 600초 예산을 직접 줄인다.

---

## §2. Shor ECDLP 알고리즘과 자원

### 2.1 Shor (1997) — 인수분해와 이산로그의 다항시간 알고리즘
- 서지: P. W. Shor, "Polynomial-Time Algorithms for Prime Factorization and Discrete Logarithms on a Quantum Computer," *SIAM J. Comput.* **26**(5), 1484–1509 (1997).
- DOI: 10.1137/S0097539795293172 **[검증]**
- OA: https://arxiv.org/abs/quant-ph/9508027 · 접근: 전문(arXiv v2)
- 요약: 양자컴퓨터에서 인수분해와 이산로그를 다항시간에 푸는 무작위 알고리즘을 제시했다. 이산로그(§6)는 두 지수 레지스터 a, b를 균일 중첩으로 두고 g^a x^(−b)를 계산한 뒤 두 레지스터에 QFT를 적용해 (c, d) 쌍을 얻는다. 좋은 상태를 관측할 확률에 최소 1/480이라는 느슨한 하한을 증명했다.
- **우리 설계에 주는 함의:** 우리 (u, v) 결합 측정은 Shor의 (c, d)와 같다. 레지스터 하나만으로는 d를 알 수 없고(R2 정리) 쌍 정보가 반드시 필요하다는 점과 맞는다. Shor의 원문은 모듈러 곱셈군(위수 p − 1)을 다루며, 소수 위수 타원곡선 군에 맞춘 구성은 Proos–Zalka(2.2)다.

### 2.2 Proos & Zalka (2003) — 타원곡선 이산로그용 Shor 구현
- 서지: J. Proos, Ch. Zalka, "Shor's discrete logarithm quantum algorithm for elliptic curves," *Quantum Inf. Comput.* **3**(4), 317–344 (2003).
- DOI: 10.26421/QIC3.4-3 **[검증]**
- OA: https://arxiv.org/abs/quant-ph/0301141 · 접근: 전문(arXiv v2)
- 요약: GF(p) 위 타원곡선 군에 Shor 이산로그를 구현하는 방법을 자세히 제시했다. 160비트 ECC 키는 약 1000 큐비트(대략 6n), 같은 보안 수준의 RSA-1024는 약 2000 큐비트가 필요하다. 주된 난점은 유클리드 알고리즘 기반 모듈러 역원이며, 실행 시간이 입력에 따라 달라 "양자 정지 문제"가 생긴다. 반고전 QFT로 x, y 레지스터를 없애면 누산기 레지스터에 고전적으로 알려진 점 P_i(또는 Q_i)를 차례로 더하는 단계만 남는다.
- **우리 설계에 주는 함의:** SPEC의 단 구성([2^j]G, [2^j]Q의 제어 덧셈)은 PZ의 반고전 구성과 같다. 좌표 산술은 n = 3(F₇)에서도 룩업보다 훨씬 크므로(R3) 룩업 라벨 방식 선택은 타당하다. 다만 룩업은 군 전체를 열거해야 하므로 확장성이 없고 암호해독의 증거가 될 수 없다.

### 2.3 Roetteler, Naehrig, Svore & Lauter (2017) — ECDLP 양자 자원 추정
- 서지: M. Roetteler, M. Naehrig, K. M. Svore, K. Lauter, "Quantum Resource Estimates for Computing Elliptic Curve Discrete Logarithms," in *ASIACRYPT 2017*, LNCS 10625, pp. 241–270 (2017).
- DOI: 10.1007/978-3-319-70697-9_9 **[검증]**
- OA: https://arxiv.org/abs/1706.06752 · 접근: 전문(arXiv v3)
- 요약: 제어 점 덧셈의 Toffoli 네트워크를 LIQUi|⟩로 시뮬레이션해, n비트 소수체 곡선의 ECDLP를 최대 9n + 2⌈log₂ n⌉ + 10 큐비트와 최대 448n³ log₂ n + 4090n³ Toffoli로 풀 수 있다고 추정했다. P-256은 논리 큐비트 2330개, 약 1.26×10¹¹ Toffoli다. 반고전 QFT(Griffiths–Niu)로 제어 레지스터를 큐비트 1개로 줄인 구성을 가정했다.
- **우리 설계에 주는 함의:** 공식은 큰 n용 근사식이다. n = 3에 대입하면 41 큐비트로, Heron 5큐비트 부분그래프에 들어가지 않는다(우리 계산). 좌표 산술은 이번 설계에서 빼고, 룩업 라벨 방식만 현실적이라는 R3 결론과 맞는다.

### 2.4 Häner, Jaques, Naehrig, Roetteler & Soeken (2020) — 개선된 ECDLP 회로
- 서지: T. Häner, S. Jaques, M. Naehrig, M. Roetteler, M. Soeken, "Improved Quantum Circuits for Elliptic Curve Discrete Logarithms," in *PQCrypto 2020*, LNCS 12100, pp. 425–444 (2020).
- DOI: 10.1007/978-3-030-44223-1_23 **[검증]**
- OA: https://arxiv.org/abs/2001.09580 (IACR ePrint 2020/077) · 접근: 전문(arXiv v1)
- 요약: 윈도잉, 역계산 위치 조정, 이진 유클리드 역원 재구성으로 아핀 점 덧셈 회로를 개선했다. 256비트 곡선에서 RNSL 대비 논리 큐비트 2338 → 2124, T-count 1/119, T-depth 1/54이고, 폭·T·깊이 사이의 트레이드오프와 Q# 구현을 제시했다. 반고전 QFT를 가정하며, RNSL은 제어 큐비트 1개를, 이 논문은 윈도잉을 위해 여러 개를 쓴다.
- **우리 설계에 주는 함의:** "제어 큐비트 여러 개로 윈도잉"은 큐비트를 늘려 단 수를 줄이는 방향이다. 5큐비트 레이아웃에서는 불가능하지만, 6–7큐비트 레이아웃이면 2비트 윈도(제어 2개, 단당 측정 2회, 상수 {0, 1, 2, 3}·C 룩업)로 단 수를 절반으로 줄이는 안을 비교할 근거가 된다. 대신 2-제어 순열은 더 비싸다. 참고로 RNSL 원문은 P-256에 2330 큐비트, 이 논문 표 1은 RNSL 값을 2338로 적는다(T-depth 1 Toffoli 가정의 추가 큐비트 8개로 보임; 미확인).

### 2.5 Litinski (2023) — 5천만 Toffoli로 256비트 타원곡선 키 계산
- 서지: D. Litinski, "How to compute a 256-bit elliptic curve private key with only 50 million Toffoli gates," arXiv:2306.08585 (2023), 프리프린트.
- DOI: 10.48550/arXiv.2306.08585 **[검증: DataCite]**
- OA: https://arxiv.org/abs/2306.08585 · 접근: 초록만
- 요약: 실리콘 광자 기반 능동 부피(active-volume) 구조에서 Shor ECDLP 자원을 추정했다. 비국소 연결이 키당 비용을 300–700배 줄인다. 10% 임계, 10 µs 코드 주기에서 모듈 6000개(각 1152 물리 큐비트)로 10분마다 키 1개를 계산하고, 2D 국소 구조는 키당 38시간이다. 저장 상태 재사용과 모듈러 나눗셈 비용 분산으로 키당 Toffoli를 최대 5배 줄였다.
- **우리 설계에 주는 함의:** 암호학적 규모(키당 약 5×10⁷ Toffoli)와 우리 장난감 규모(단당 CZ 수십–수백 개)의 간극을 보고서에 적는 기준점이다. 우리 실험은 하드웨어 벤치마크일 뿐 ECDLP 위협 평가가 아니다.

### 2.6 Chevignard, Fouque & Schrottenloher (2026) — 큐비트 수 감소
- 서지: C. Chevignard, P.-A. Fouque, A. Schrottenloher, "Reducing the Number of Qubits in Quantum Discrete Logarithms on Elliptic Curves," in *EUROCRYPT 2026*, LNCS, pp. 371–401 (2026); IACR ePrint 2026/280.
- DOI: 10.1007/978-3-032-25291-3_13 **[검증]**
- OA: https://eprint.iacr.org/2026/280 (CC BY 4.0) · 접근: 초록만(ePrint 페이지)
- 요약: 잉여수체계(RNS)로 kP의 사영좌표를 직접 계산하고 르장드르 기호로 1비트로 압축해 모듈러 역원을 피했다. 큐비트는 3.12n + o(n)개이고(이전 최선 PZ 5n + o(n)), 게이트 수는 O(n³)에서 Õ(n⁴)로 는다. n = 256에서 1193 큐비트, 독립 실행 22회, 실행당 2^38.98 Toffoli로 추정했다.
- **우리 설계에 주는 함의:** "실행당 정보를 줄이고 실행 횟수를 늘리는" 설계(22회 독립 실행)가 최신 연구의 주류다. 우리 (m_a, m_b) < (4, 4) 설정도 같은 트레이드오프로 설명되며, 결정 지표는 SPEC대로 인증까지의 샷 수다. Luo 등(§7)은 이 논문의 수치를 1098로 인용해 초록의 1193과 다르다(미해결).

---

## §3. 후처리와 짧은 레지스터

### 3.1 Ekerå & Håstad (2017) — 짧은 이산로그와 트레이드오프
- 서지: M. Ekerå, J. Håstad, "Quantum Algorithms for Computing Short Discrete Logarithms and Factoring RSA Integers," in *PQCrypto 2017*, LNCS 10346, pp. 347–363 (2017).
- DOI: 10.1007/978-3-319-59879-6_20 **[검증]**
- OA: https://arxiv.org/abs/1702.00249 · 접근: 초록만
- 요약: 짧은 이산로그 알고리즘을 일반화해, 실행 횟수와 실행당 양자 요구사항 사이를 조절할 수 있게 했다. RSA 인수분해 등을 짧은 이산로그 문제로 바꾸어, n비트 인수분해에서 지수 길이를 Shor의 2n비트 대신 n/2비트를 약간 넘는 수준으로 줄였다.
- **우리 설계에 주는 함의:** 실행당 양자 연산을 줄이고 실행 횟수로 보충하는 이론적 근거다. 다만 우리 d는 [0, 11) 전 범위라 "짧은 로그"가 아니므로 직접 적용되지는 않고, (m_a, m_b) 축소의 정성적 근거로만 쓴다.

### 3.2 Ekerå (2020) — 짧은 이산로그 알고리즘의 후처리
- 서지: M. Ekerå, "On post-processing in the quantum algorithm for computing short discrete logarithms," *Des. Codes Cryptogr.* **88**(11), 2313–2335 (2020).
- DOI: 10.1007/s10623-020-00783-2 **[검증]** (CC BY 4.0)
- OA: https://link.springer.com/article/10.1007/s10623-020-00783-2 · 접근: 초록만(Crossref·Springer 초록)
- 요약: Ekerå–Håstad 알고리즘이 유도하는 확률분포를 정밀하게 분석해, 성공확률이 이전 보고보다 높음을 보였다. 더 효율적이고 더 나은 트레이드오프를 주며 실행 횟수도 적은 후처리 알고리즘을 제안했다. 주어진 로그에 대해 분포를 표본추출하는 고전 시뮬레이터를 만들었고, 이를 핵심 기여로 꼽았다.
- **우리 설계에 주는 함의:** "정답을 알 때 출력 분포를 정확히 시뮬레이션"하는 것은 Ekerå의 표준 방법이고, 우리 P(u, v | d) 정확식 기반 디코더·샷 수 연구(R2)와 같은 접근이다. 이런 시뮬레이터는 d를 알고 만들므로 하드웨어 결과의 대체물이 아니다. 패키지 suite_v4가 d로 계산한 분포를 "복원 결과"로 쓴 오류(R2 C1)와 구분해 서술해야 한다.

### 3.3 Ekerå (2021) — 일반 이산로그와 위수 계산의 트레이드오프
- 서지: M. Ekerå, "Quantum algorithms for computing general discrete logarithms and orders with tradeoffs," *J. Math. Cryptol.* **15**(1), 359–407 (2021).
- DOI: 10.1515/jmc-2020-0006 **[검증]** (CC BY 4.0)
- OA: https://doi.org/10.1515/jmc-2020-0006 · 접근: 초록만
- 요약: 짧은 로그 트레이드오프를 일반 이산로그로 확장했다. Shor 대비 실행당 양자 군 연산을 최대 절반으로 줄이는 대신 여러 번 실행한다. Shor와 달리 위수를 몰라도 되며 위수와 로그를 동시에 계산한다. 유도 분포를 분석하고, 해를 알 때의 시뮬레이션 방법과 목표 성공확률에 필요한 실행 횟수를 추정했다.
- **우리 설계에 주는 함의:** 위수를 아는 우리 경우(r = 11)는 모르는 경우보다 유리하다. (2,2)–(3,3) 같은 짧은 레지스터 설정은 "실행당 연산 감소 + 다회 실행" 트레이드오프의 장난감 판이며, 샷 수 표로 비교해야 한다.

### 3.4 Ekerå (2019, arXiv v6) — 반고전 QFT용 Shor 일반 이산로그 재검토
- 서지: M. Ekerå, "Revisiting Shor's quantum algorithm for computing general discrete logarithms," arXiv:1905.09084 (v6), 프리프린트.
- DOI: 10.48550/arXiv.1905.09084 **[검증: DataCite]** (학술지 판본은 확인하지 못함)
- OA: https://arxiv.org/abs/1905.09084 · 접근: 전문(arXiv v6) 중 도입·알고리즘 정의 부분 확인
- 요약: 반고전 QFT와 제어 큐비트 재활용으로 효율적으로 구현할 수 있게 수정한 Shor 이산로그 알고리즘(제어 레지스터를 [0, 2^(m+ς))와 [0, 2^ℓ)의 2의 거듭제곱 크기 균일 중첩으로 둠, m은 r의 비트 길이)이 1회 실행에서 대략 60–82%의 성공확률을 가진다고 휴리스틱하게 보였다. 군 연산을 약간 늘리고 후처리에서 제한 탐색을 한 번(또는 두 번) 하면 1 − 10⁻⁴를 넘는다는 것을 엄밀히 증명했다. 유도 분포를 정확히 분석하고 이를 이용한 정확 시뮬레이터를 제시했다.
- **우리 설계에 주는 함의:** 우리 u ∈ [0, 2^m_a), v ∈ [0, 2^m_b) 구조가 바로 이 수정판이며 r = 11이면 m = 4다. 우리 결합 분포식 P(u, v | d)는 이 분석의 특수 경우이므로 독립 대조 검증에 쓸 수 있다. 성공확률 수치는 큰 r 극한, 무잡음, 1회 실행 기준이라 r = 11, 잡음, 다샷 ML 디코딩에 그대로 옮길 수 없다. 제한 탐색 후처리는 [d]G == Q 고전 검증을 쓰는데, 이는 SPEC의 블라인드 규칙(디코더가 Q를 보지 않음)과 다르다. 블라인드 인증과 고전 검증 기반 성공 판정을 따로 보고해야 한다.

---

## §4. 컴파일된(지나치게 단순화된) 시연과 그 비판

### 4.1 Smolin, Smith & Vargo (2013) — 양자 인수분해의 과잉 단순화
- 서지: J. A. Smolin, G. Smith, A. Vargo, "Oversimplifying quantum factoring," *Nature* **499**(7457), 163–165 (2013). (arXiv 제목: "Pretending to factor large numbers on a quantum computer")
- DOI: 10.1038/nature12290 **[검증]**
- OA: https://arxiv.org/abs/1301.7007 · 접근: 전문(arXiv v1)
- 요약: 인수 p, q를 알면 CRT로 a² ≡ 1 (mod pq)인 밑 a를 만들 수 있고, 그러면 주기가 2가 되어 반고전 QFT 회로가 CNOT 하나와 H 하나로 줄어든다. 이 방법으로 서로 다른 홀수 소수의 곱 pq를 상수 시간, 결맞는 큐비트 2개로 "인수분해"할 수 있다. 동전 던지기로 RSA-768을 "인수분해"하는 풍자 실험도 실었다. 구현 난이도의 올바른 척도는 N의 크기가 아니라 찾는 주기의 길이라고 결론지었다.
- **우리 설계에 주는 함의:** L-merged(전이 블록 = 라벨에 d⁻¹ 곱하기)는 이 계열이라 회로에서 d가 읽힌다. L-direct와 L-conj만 블라인드 벤치마크로, L-merged는 구조 노출 하한으로만 표기한다(SPEC 반영 완료). 또한 r = 11 군 전체를 열거해 만든 룩업 오라클은 고전 해법과 같은 일을 하므로, 어떤 정책도 암호해독 증거가 아님을 결과 요약 첫머리에 적어야 한다. 관련 원형: Lanyon 등(2007, §7)이 "compiled version"이라는 이름을 처음 썼다.

### 4.2 Gutmann & Neuhaus (2025) — VIC-20, 주판, 개로 양자 인수분해 기록 재현
- 서지: P. Gutmann, S. Neuhaus, "Replication of Quantum Factorisation Records with an 8-bit Home Computer, an Abacus, and a Dog," IACR Cryptology ePrint Archive 2025/1237 (최종 개정 2025-12-01), 프리프린트, CC BY 4.0.
- DOI: 없음(ePrint는 DOI를 부여하지 않음) — **미검증**
- OA: https://eprint.iacr.org/2025/1237 · 접근: 초록만(PDF는 봇 확인 페이지가 떠서 우회하지 않음)
- 요약: 1981년 VIC-20 가정용 컴퓨터, 주판, 개로 현재의 양자 인수분해 기록을 따라잡거나 넘는 "구현"을 제시한다는 풍자 논문이다. 개정 메모에 "sqrt(n) 사용"과 "FIPS 186 요구사항"에 관한 수정이 언급된다. 본문의 구체적 평가 기준은 읽지 못했다.
- **우리 설계에 주는 함의:** 같은 파이프라인이 무작위 비트(/dev/urandom)나 고전 장치로도 같은 "성공"을 내는지 보이는 귀무 대조가 반드시 필요하다(SPEC §5의 귀무 보정 요구와 같음). R6 문서의 "Gutmann–Neuhaus 기준" 표현은 본문을 확인하지 못했으므로 "귀무 대조 원칙"으로 바꾸는 것이 안전하다.

### 4.3 Amico, Saleem & Kumph (2019) — IBM Q에서 컴파일된 Shor
- 서지: M. Amico, Z. H. Saleem, M. Kumph, "Experimental study of Shor's factoring algorithm using the IBM Q Experience," *Phys. Rev. A* **100**(1), 012305 (2019).
- DOI: 10.1103/PhysRevA.100.012305 **[검증]**
- OA: https://arxiv.org/abs/1903.00768 · 접근: 전문(arXiv v3)
- 요약: ibmqx5에서 N = 15, 21, 35의 컴파일된 Shor를 반고전 QFT 형태로 실행했다. 당시 장비에 리셋과 측정 조건부 연산이 없어, 반고전 QFT를 별도 회로 세 개로 나누고 앞 회로의 측정값에 따라 고전 계산한 작업 레지스터 상태를 준비했다. 제곱 통계 중첩(SSO)으로 주기를 판정했으며, N = 15와 21은 이론과 잘 맞았지만 N = 35는 약 14%만 성공했다. N = 35에서 SSO 최고값 0.99는 틀린 r = 7이었고, 맞는 r = 6은 0.98이었다.
- **우리 설계에 주는 함의:** (1) 분포 유사도(SSO, TVD)가 가장 큰 후보를 답으로 고르면 잡음 아래에서 오답을 고를 수 있다. 오인증 확률을 통제하는 인증 임계값이 필요한 직접 사례다. (2) 측정마다 회로를 나누고 상태를 고전적으로 준비하는 방식은 실시간 피드포워드가 아니다. 현재 IBM 장비는 실시간 피드포워드를 지원하므로 우리는 단일 동적 회로로 실행해야 한다.

### 4.4 Tippeconnic (2025) — 133큐비트 컴퓨터로 5비트 타원곡선 키 "해독"
- 서지: S. Tippeconnic, "Breaking a 5-Bit Elliptic Curve Key using a 133-Qubit Quantum Computer," arXiv:2507.10592 (2025), 단일 저자 프리프린트(심사 전).
- DOI: 10.48550/arXiv.2507.10592 **[검증: DataCite]**
- OA: https://arxiv.org/abs/2507.10592 · 접근: 전문(arXiv v1)
- 요약: ibm_torino에서 15큐비트 회로(a 5, b 5, 점 레지스터 5)로 위수 32 부분군의 키 k = 7을 찾았다고 보고했다. 16,384샷, 회로 깊이 67,428, CZ 34,319개였다. 1024개 (a, b) 결과 중 b가 가역인 상위 100개 안에 k = 7이 있으면 성공으로 선언했다. k = 7은 54, 41, 32회로 세 번 나타났고, 최다 항목은 k = 8(63회)이었다. 군 원소를 Z₃₂ 지수로 라벨링하고("xP → x") "(2^i Q) mod 32를 더한다"고 적었다.
- **우리 설계에 주는 함의(우리 해석):** (1) 키 후보가 32개뿐인데 "상위 100개 안"이라는 기준은 무작위 기준선 비교가 없으면 의미가 약하다. (2) 지수 라벨에서 Q를 더하는 것은 라벨에 k를 더하는 것과 같아 회로 상수에 k가 들어간다. 이는 L-merged와 같은 구조 노출이다. 본문에는 "Q = 7P → 23"이라는 서로 맞지 않는 표기도 있다. (3) CZ 34k에서도 "성공"을 주장한 사례는 오인증 ≤ 10⁻⁶ 인증 규칙과 귀무 대조가 왜 필요한지 보여 준다. 동료심사된 반박 논문은 찾지 못했다(언론과 GitHub 재현만 있음, R5 L12–L13).

---

## §5. 소형 순열의 가역 합성

### 5.1 Barenco et al. (1995) — 양자 계산의 기본 게이트
- 서지: A. Barenco, C. H. Bennett, R. Cleve, D. P. DiVincenzo, N. Margolus, P. Shor, T. Sleator, J. A. Smolin, H. Weinfurter, "Elementary gates for quantum computation," *Phys. Rev. A* **52**(5), 3457–3467 (1995).
- DOI: 10.1103/PhysRevA.52.3457 **[검증]**
- OA: https://arxiv.org/abs/quant-ph/9503016 · 접근: 전문(arXiv v1)
- 요약: 1큐비트 게이트와 CNOT이 보편 게이트 집합임을 보였다. W ∈ SU(2)이면 제어-W는 CNOT 2개와 1큐비트 게이트 3개로 만든다(Lemma 5.1). 2-제어 U는 1큐비트 게이트 8개와 CNOT 8개 이하로 만든다(Corollary 6.2). 위상만 다른("congruent modulo phase") Toffoli는 더 싸지만, 위상 차이는 일반적으로 위험하고 서로 상쇄되는 배치에서만 쓸 수 있다고 지적했다. 인접한 A와 A†를 병합해 지우는 방식으로 게이트 수를 센다.
- **우리 설계에 주는 함의:** 제어 순열을 싸게 만드는 기본 항등식 c-(σ⁻¹Bσ) = (I⊗σ⁻¹)·c-B·(I⊗σ)는 c = 0일 때 σ⁻¹σ = I라는 초등적 사실이며(우리 유도), SPEC의 L-conj가 바로 이것이다. 제어가 필요 없는 부분을 제어 밖으로 빼는 Barenco식 병합 원리의 직접 적용이다. 위상이 다른 Toffoli는 계산–역계산 쌍 안에서만 쓰고, 블록 경계에서는 전역 위상 하나만 허용한다(SPEC §2).

### 5.2 Shende, Prasad, Markov & Hayes (2003) — 가역 논리 회로 합성
- 서지: V. V. Shende, A. K. Prasad, I. L. Markov, J. P. Hayes, "Synthesis of reversible logic circuits," *IEEE Trans. Comput.-Aided Des. Integr. Circuits Syst.* **22**(6), 710–722 (2003).
- DOI: 10.1109/TCAD.2003.811448 **[검증]**
- OA: https://arxiv.org/abs/quant-ph/0207001 · 접근: 전문(arXiv v4)
- 요약: NOT, CNOT, TOFFOLI(NCT)만으로 임시 저장선 없이 모든 짝순열을 구현할 수 있음을 구성적으로 증명했다. n선 회로에 n×n 게이트가 없으면 짝순열만 계산한다(Lemma 11). 따라서 홀순열에는 임시 저장선이 필요하다. 3선 가역 함수의 최적 회로 크기 분포도 보고했다.
- **우리 설계에 주는 함의:** 4비트 레지스터에서 X, CX, CCX로는 A₁₆만 만들 수 있다(R4 확인과 일치). 제어-π를 5큐비트 순열로 보면 그 홀짝은 π의 홀짝과 같으므로(우리 해석), 완비화(라벨 11–15)를 π_C가 짝순열이 되도록 고르면 NCT 계열 합성기(R4 SAT, Golubitsky–Maslov 표)를 그대로 쓸 수 있다. 11-순환은 짝순열이므로 "11–15 고정" 완비화는 이 조건을 만족한다. 홀순열을 고르면 임의각 회전을 쓰는 더 비싼 구성이 필요하다.

### 5.3 Miller, Maslov & Dueck (2003) — 변환 기반 가역 합성
- 서지: D. M. Miller, D. Maslov, G. W. Dueck, "A transformation based algorithm for reversible logic synthesis," in *Proc. 40th Design Automation Conference (DAC)*, pp. 318–323 (2003).
- DOI: 10.1145/775832.775915 **[검증]**
- OA: 찾지 못함 · 접근: 메타데이터만. 내용은 Saeedi & Markov 서베이(§7)의 2차 기술로 확인
- 요약(서베이 기준): 주어진 순열 F와 항등 함수를 비교하고, 진리표 행을 차례로 고치는 양의 제어 다중제어 Toffoli를 붙여 F를 항등으로 바꾼다. 게이트 선택에는 해밍 거리를 쓴다. 입력·출력 양쪽에서 게이트를 붙이는 양방향 변형과, 항등 회로 패턴(템플릿)으로 게이트를 줄이는 후처리 규칙을 도입했다.
- **우리 설계에 주는 함의:** 단 블록의 초기 해를 빠르게 만드는 휴리스틱으로 적합하지만 최적성 보장이 없다. 비제어 4비트 σ_C에는 Golubitsky–Maslov 최적 합성이 낫다. 5비트 제어 블록에서는 SAT 결과를 비교할 기준선으로 쓴다.

### 5.4 Golubitsky & Maslov (2012) — 최적 4비트 가역 Toffoli 회로
- 서지: O. Golubitsky, D. Maslov, "A Study of Optimal 4-Bit Reversible Toffoli Circuits and Their Synthesis," *IEEE Trans. Comput.* **61**(9), 1341–1353 (2012).
- DOI: 10.1109/TC.2011.144 **[검증]**
- OA: https://arxiv.org/abs/1103.2686 · 접근: 전문(arXiv v2)
- 요약: NOT, CNOT, TOF, TOF4 라이브러리로 16! ≈ 2.09×10¹³개 4비트 순열 각각의 게이트 수 최적 회로를 합성하는 알고리즘을 제시했다. 최대 15게이트가 필요한 함수는 144개(정규 대표 5개)이고, 무작위 4비트 순열의 평균 최적 게이트 수는 11.93937이다. 선형 가역 함수 322,560개는 최대 10게이트다. 무작위 순열 하나의 최적 합성은 평균 약 0.00756초였고, LNN 제약판도 보고했다.
- **우리 설계에 주는 함의:** (1) L-conj의 비제어 재라벨링 σ_C, σ_C⁻¹는 4비트 순열이므로 게이트 수 최적해(15 이하)를 바로 얻을 수 있다. 다만 TOF4를 포함한 게이트 수 최적은 CZ 최적이 아니다(TOF4는 CNOT 여러 개; R4 N3과 같은 결론). (2) R4의 F₁₁⁻¹ 10게이트(X, CX, CCX만 사용)는 평균 11.94보다 작아 그럴듯하다. (3) 제어 블록은 5비트 함수(32! 규모)라 이 표의 범위 밖이므로, "비제어 σ 최적 + 값싼 제어 B" 분해가 합리적이다.

### 5.5 Shende & Markov (2009) — Toffoli의 CNOT 비용
- 서지: V. V. Shende, I. L. Markov, "On the CNOT-cost of TOFFOLI gates," *Quantum Inf. Comput.* **9**(5&6), 461–486 (2009).
- DOI: 10.26421/QIC8.5-6-8 **[검증]** (DOI 접미사는 "qic8"이지만 Crossref의 권호는 9(5&6)임)
- OA: https://arxiv.org/abs/0803.2316 · 접근: 전문(arXiv v1) 중 초록·결론 확인
- 요약: Toffoli의 6-CNOT 분해가 CNOT 최적임을 처음 증명했다. n큐비트 Toffoli는 CNOT이 최소 2n개 필요하다. 3큐비트 대각 연산자의 CNOT 비용을 완전히 분류했으며, 이 분류는 보조 큐비트가 있어도 성립한다.
- **우리 설계에 주는 함의:** 정확한 CCX의 CZ 비용 하한은 6이므로(라우팅 전), 제어 4비트 순열을 정확한 CCX/CCCX로 합성하면 단당 CZ는 적어도 (CCX 수) × 6이다. 4큐비트 Toffoli는 8 CNOT 이상, 5큐비트 Toffoli는 10 CNOT 이상이다. 이를 줄이려면 상대위상 Toffoli(5.6)를 쓰거나, L-conj로 제어 부분 B를 단순한 순환 이동으로 만들어야 한다.

### 5.6 Maslov (2016) — 상대위상 Toffoli의 이점
- 서지: D. Maslov, "Advantages of using relative-phase Toffoli gates with an application to multiple control Toffoli optimization," *Phys. Rev. A* **93**(2), 022311 (2016).
- DOI: 10.1103/PhysRevA.93.022311 **[검증]**
- OA: https://arxiv.org/abs/1508.03273 · 접근: 전문(arXiv v2)
- 요약: 특정 배치의 다중제어 Toffoli를 기능을 바꾸지 않고 더 간단한 상대위상 구현으로 바꾸는 회로 항등식 3개를 제시했다. 3큐비트 상대위상 Toffoli는 CNOT 3개·T 4개이며 CNOT 3개가 최소다. 4큐비트 상대위상 Toffoli는 CNOT 6개·T 8개다. 정확한 Toffoli는 CNOT 6개·T 7개가 최소다. Toffoli-4는 행렬식 논증상 Clifford+T로는 보조 큐비트 없이 만들 수 없다. 다중제어 Toffoli의 CNOT 수, T 수, 보조 큐비트 수를 줄인 결과를 보고했다.
- **우리 설계에 주는 함의:** 제어 순열 블록 안의 CCX를 계산–역계산 쌍 단위로 상대위상 Toffoli(3 CNOT)로 바꾸면 CZ를 절반 가까이 줄일 수 있다. M1 가산기의 Margolus 61-CZ 결과(R4)와 같은 원리다. 블록 경계에서 상대위상이 상쇄되어야 하므로, 5큐비트 유니터리 비교나 QCEC로 SPEC §2 조건을 반드시 검증한다.

### 5.7 Gidney (2018) — 측정 기반 역계산으로 덧셈 비용 절반화
- 서지: C. Gidney, "Halving the cost of quantum addition," *Quantum* **2**, 74 (2018).
- DOI: 10.22331/q-2018-06-18-74 **[검증]**
- OA: https://quantum-journal.org/papers/q-2018-06-18-74/ (arXiv:1709.06648) · 접근: 전문(arXiv v3)
- 요약: "임시 논리-AND"로 n비트 덧셈의 T-count를 8n + O(1)에서 4n + O(1)로 줄였다. 논리-AND 계산에는 T 4개가 들고, 역계산은 보조 큐비트를 측정한 뒤 고전 제어 보정(Clifford)만 하므로 T가 0개다. 이 비대칭은 측정이 비가역이기 때문이다. Jones(2013, §7)의 구성과 동등하며, 제어 덧셈기는 T-count 8n + O(1)이다.
- **우리 설계에 주는 함의(우리 해석):** 측정 기반 역계산은 우리 장비에서 가능하지만 역계산 1회마다 MCM 1회와 보조 큐비트 1개가 더 든다. Bäumer 오류 예산 기준 λ_meas(0.01–0.03)는 e2 = 2×10⁻³에서 CZ 5–15개와 같으므로, 그만큼 CZ를 아낄 때만 이득이다. 5큐비트 레이아웃에는 보조 큐비트도 없으므로 이번 설계에서는 불리할 가능성이 크다.

---

## §6. 인증의 통계학

### 6.1 Wasserman, Ramdas & Balakrishnan (2020) — 보편 추론
- 서지: L. Wasserman, A. Ramdas, S. Balakrishnan, "Universal inference," *Proc. Natl. Acad. Sci. USA* **117**(29), 16880–16890 (2020).
- DOI: 10.1073/pnas.1922664117 **[검증]**
- OA: https://arxiv.org/abs/1912.11436 · 접근: 전문(arXiv v4)
- 요약: 정칙성 조건 없이 유한표본 보장을 주는 검정을 제안했다. 데이터를 D₀, D₁로 나누어 D₁에서 대립 추정 θ̂₁을, D₀에서 귀무 MLE θ̂₀를 구하고, 분할 LRT 통계량 U = L₀(θ̂₁)/L₀(θ̂₀)를 1/α와 비교한다. Markov 부등식으로 제1종 오류가 α 이하다(Theorem 3). 혼합모형처럼 비정칙인 모형에서 특히 유용하고, 프로파일 우도로 nuisance 파라미터를 다룰 수 있다. 이동 MLE(이전 표본까지로 추정)를 쓰는 순차판은 Ville 부등식으로 임의 시점 정지에도 유효하다.
- **우리 설계에 주는 함의:** R4의 τ_cert(= ln 10⁶, "우도비 + Markov + Bonferroni")가 엄밀하려면 두 조건이 필요하다. (1) 분자(후보 키 모형)의 η 등은 다른 데이터 분할이나 이전 샷까지의 예측적 추정으로 정해야 한다. (2) 분모(경쟁 키 귀무)는 η와 배경을 포함한 nuisance에 대해 최대화해야 한다. 같은 데이터로 양쪽을 모두 최대화한 프로파일 LR에 Markov를 그대로 적용하면 보장이 깨진다. 우리 모형 P_η = ηP + (1 − η)B는 혼합모형이고 η → 0에서 d를 식별할 수 없어 비정칙이므로, Wilks 근사(§7)에도 기댈 수 없다. 분할 LRT나 예측적(prequential) LR로 바꾸면, 시뮬레이션으로 10⁻⁶을 직접 보정하지 않아도 해석적 보장을 얻는다(모형이 맞다는 가정은 여전히 필요).

### 6.2 Shafer, Shen, Vereshchagin & Vovk (2011) — 검정 마틴게일, 베이즈 인자, p-값
- 서지: G. Shafer, A. Shen, N. Vereshchagin, V. Vovk, "Test Martingales, Bayes Factors and p-Values," *Stat. Sci.* **26**(1), 84–101 (2011).
- DOI: 10.1214/10-STS347 **[검증]**
- OA: https://arxiv.org/abs/0912.4269 · 접근: 전문(arXiv v3) 중 §1–3 확인
- 요약: 초기값 1인 비음 마틴게일(검정 마틴게일)을 가설에 반하는 증거의 척도로 다룬다. 대립 Q 대 귀무 P의 우도비는 P 아래에서 검정 마틴게일이다. Ville의 최대 부등식 P{sup_t X_t ≥ c} ≤ 1/c가 성립한다. 최댓값으로 과장된 증거를 p-값으로 보정하는 함수들을 특성화했다.
- **우리 설계에 주는 함의:** 샷을 차례로 쌓다가 Λ가 τ를 넘는 순간 멈추는 적응형 캠페인도, 고정 대립이나 예측적 plug-in 우도비를 쓰는 한 오인증 확률 e^(−τ) 이하를 유지한다. 600초 예산을 키별로 적응 배분할 근거다. 반대로 데이터를 본 뒤 모형을 바꿔 가며 Λ의 최댓값을 고르면 보장이 사라진다. 관련 개관으로 Ramdas 등(2023, *Stat. Sci.* 38(4), 576–601, DOI 10.1214/23-STS894, 초록만 확인)이 있다.

### 6.3 Kimmel, Low & Yoder (2015) — 견고한 위상 추정
- 서지: S. Kimmel, G. H. Low, T. J. Yoder, "Robust calibration of a universal single-qubit gate set via robust phase estimation," *Phys. Rev. A* **92**(6), 062315 (2015). 정오표: *Phys. Rev. A* **104**, 069901 (2021), DOI 10.1103/PhysRevA.104.069901(내용 미확인).
- DOI: 10.1103/PhysRevA.92.062315 **[검증]**
- OA: https://arxiv.org/abs/1502.02677 · 접근: 전문(arXiv v3) 중 도입·정리 진술 확인
- 요약: 상태 준비·측정 오류 등을 측정 확률의 "가산 오류" δ로 묶고, 모든 단계에서 |δ| < 1/√8이면 Heisenberg 스케일로 위상을 정확히 추정한다는 견고한 위상 추정(RPE) 정리를 제시했다. 이를 단일 큐비트 게이트 집합의 진폭·비공명 오류 보정에 적용했다.
- **우리 설계에 주는 함의:** QPE 출력의 견고성을 오류 크기 상한으로 보장하는 드문 QPE 특화 결과다. 단일 비트 확률에서 가시도가 η이면 최대 편차는 (1 − η)/2이므로, 이 조건은 η > 1 − 1/√2 ≈ 0.29일 때만 성립한다(우리 계산, 비유적 적용). 현재 예상 가시도(0.01–0.1)에서는 적용 범위 밖이므로 RPE식 보장 대신 §6.1의 우도비 인증에 의존해야 한다.

---

## §7. 보조 문헌 (한 줄 정리)

| 문헌 | DOI (검증) | 접근 | 우리 설계와의 관련 |
|:--|:--|:--|:--|
| A. Yu. Kitaev, "Quantum measurements and the Abelian Stabilizer Problem," arXiv:quant-ph/9511026 (1995) | 10.48550/arXiv.quant-ph/9511026 [DataCite] | 메타데이터만 | 반복 위상 추정의 원형. Monz 2016이 이 방식을 구현함 |
| M. Dobšíček, G. Johansson, V. Shumeiko, G. Wendin, *Phys. Rev. A* 76, 030306 (2007) | 10.1103/PhysRevA.76.030306 [검증] | 전문(arXiv v3) | 보조 큐비트 1개 반복 위상 추정을 2큐비트 벤치마크로 제안. 오류는 주로 하위 비트에서 생기므로 처음 몇 비트만 반복 측정·다수결하면 O(log(1/ε)) 추가 측정으로 충분. **함의:** 첫 단(최하위 비트)만 반복하는 변형을 샷 수 비교에 넣을 가치 |
| K. Rudinger et al., *Phys. Rev. Applied* 17, 014014 (2022) | 10.1103/PhysRevApplied.17.014014 [검증] | 초록만 | 트랜스몬 MCM을 양자 기기 GST로 특성화. 지연 1000 ns 이상에서 총 오류(반 다이아몬드 거리) 8.1 ± 1.4%, 판독 충실도 97.0 ± 0.3%, 측정 후 상태 충실도 96.7%/93.7%. **함의:** 판독 충실도보다 MCM 총 오류가 훨씬 클 수 있음 |
| A. Hashim et al., *PRX Quantum* 6, 010307 (2025) | 10.1103/PRXQuantum.6.010307 [검증] | 초록만 | 측정 무작위 컴파일로 측정 오류를 확률적 모형으로 바꾸고, 능동 피드백용 MCM 오류를 준확률 오류 상쇄로 보정. Koh 2026과 같은 계열 |
| M. Ekerå, "On the success probability of the quantum algorithm for the short DLP," *IACR Commun. Cryptol.* 3(1) (2026); arXiv:2309.01754 | 10.62056/an2isgsfg [검증] | 초록만 | Ekerå–Håstad 1회 실행 성공확률 하한을 증명. 제한 탐색 후처리로 1 − 10⁻¹⁰까지 가능. 짧은 로그용이라 우리 d에는 직접 적용 안 됨 |
| H. Luo et al., arXiv:2607.13816 (2026) | 10.48550/arXiv.2607.13816 [DataCite] | 초록만 | 3n + 6⌊log₂ n⌋ + O(1) 논리 큐비트, 256비트에서 835개. 모듈러 역원 공간 절약. 대규모 자원 맥락 |
| R. Babbush et al., arXiv:2603.28846 (2026) | 10.48550/arXiv.2603.28846 [DataCite] | 초록만 | secp256k1: 논리 큐비트 1200개 미만·Toffoli 9천만 미만, 또는 1450개 미만·7천만 미만. 세부는 공개하지 않고 영지식 증명으로 검증. 대규모 자원 맥락 |
| B. P. Lanyon et al., *Phys. Rev. Lett.* 99, 250505 (2007) | 10.1103/PhysRevLett.99.250505 [검증] | 초록만 | 광자로 "compiled version" Shor를 구현. 알고리즘 성능과 회로 성능은 다르다고 강조 |
| U. Skosana, M. Tame, *Sci. Rep.* 11, 16599 (2021) | 10.1038/s41598-021-95973-w [검증] | 전문(arXiv v3) | IBM 5큐비트로 N = 21 컴파일 QPE. 제어 큐비트 3개(당시 MCM 없음), Margolus(상대위상) Toffoli, 25 CX·깊이 35에서 이상 분포 대비 TVD 0.169/0.178(무작위 균등 0.435), 상태 충실도 약 0.70. **함의:** 25 CX급에서 신호가 남는다는 IBM 실측 기준점. 정오표 2건 있음(10.1038/s41598-023-28616-x, 10.1038/s41598-023-30980-7; 내용 미확인) |
| P. Bagourd et al., arXiv:2512.15330 (2025) | 10.48550/arXiv.2512.15330 [DataCite] | 초록만 | 공개 구현으로 여러 클라우드 QPU에서 Shor를 실험. 회로가 여전히 모듈러스별로 특화되어 있고 오류율이 높고 불안정함 |
| M. Saeedi, I. L. Markov, *ACM Comput. Surv.* 45(2), 21 (2013) | 10.1145/2431211.2431220 [검증] | 전문(arXiv v2) 일부 | 가역 합성 서베이. MMD 2003 내용 확인에 쓴 2차 문헌 |
| C. Jones, *Phys. Rev. A* 87, 022328 (2013) | 10.1103/PhysRevA.87.022328 [검증] | 초록만 | T 4개 Toffoli와 측정 기반 구성. Gidney 2018의 원형 |
| S. S. Wilks, *Ann. Math. Stat.* 9(1), 60–62 (1938) | 10.1214/aoms/1177732360 [검증] | 메타데이터만 | 정칙 모형에서 −2 ln Λ → χ² (일반 지식, 원문 미열람). 우리 모형은 η → 0에서 비정칙이라 그대로 쓸 수 없음 |
| H. Chernoff, *Ann. Math. Stat.* 25(3), 573–578 (1954) | 10.1214/aoms/1177728725 [검증] | 메타데이터만 | 참 파라미터가 경계에 있을 때의 LR 분포(χ² 혼합으로 알려짐; 원문 미열람). η = 0 경계 문제와 관련 |
| S. G. Self, K.-Y. Liang, *J. Am. Stat. Assoc.* 82(398), 605–610 (1987) | 10.1080/01621459.1987.10478472 [검증] | 메타데이터만 | 비표준 조건(경계)에서 MLE와 LRT의 점근 성질(원문 미열람) |
| R. Royall, *J. Am. Stat. Assoc.* 95(451), 760–768 (2000) | 10.1080/01621459.2000.10474264 [검증] | 메타데이터만 | "오도하는 증거" 관측 확률. 우도비 k 이상의 오도 증거 확률 ≤ 1/k라는 보편 상한으로 알려져 있으나 원문 미열람(위 상한 자체는 6.1–6.2의 Markov·Ville 논증으로 확인됨) |

---

## 설계 결정에 대한 시사점 요약

1. **레지스터 DD를 명시적으로 넣는다.** 반고전 QFT를 IBM에서 돌린 가장 가까운 선례(Bäumer 2024b)에서 DD가 없으면 n > 9에서 충실도가 1% 미만이었고, FC-DD로 크게 회복했다. Sampler 자동 DD는 동적 회로와 호환되지 않으므로 X/XY4 펄스를 회로에 직접 넣고, 피드포워드 구간(Eagle 653 ns)에는 펄스를 두지 않는다. MCM 관객 오류의 주원인이 결맞는 Stark-shift Z 오류라는 결과(Govia 2023)도 같은 결론을 준다.
2. **MCM 오류 모델을 비관적으로 잡고 현장에서 잰다.** IBM 장비에서 회로 속 MCM 오류가 보정 예측의 최대 26배였고 DD로는 최대 38%만 줄었다(Hothem 2025). 판독 충실도 97%에서도 MCM 총 오류는 8%였다(Rudinger 2022). SPEC의 e_ro = 1–1.5×10⁻²는 하한으로 보고, 리셋 오류 항(Córcoles: 0.01)을 따로 넣으며, 캠페인에 MCM 특성화 회로와 KAT를 포함한다.
3. **측정 횟수도 CZ만큼 비싸다.** 1차 오류 예산(Bäumer 2024a)으로 보면 MCM 8회는 CZ 40–120개와 같다. (m_a, m_b) 선택은 SPEC §4대로 인증까지의 샷 수로 하되, 측정당 오류와 1.2–1.9 µs 유휴(T2 = 136 µs에서 큐비트당 6.8–10.6% 결맞음 손실, DD 없음 기준)를 모형에 넣는다. 측정 기반 역계산(Gidney 2018)은 MCM을 늘리므로 이번 규모에서는 불리하다.
4. **m = 4가 기준이고 그보다 짧으면 다샷 트레이드오프다.** 위수를 알면 log r 비트로 충분하다(Mosca–Ekert). [0, 2^m) 제어 레지스터를 쓰는 반고전용 수정 Shor의 정확한 분포 분석(Ekerå 1905.09084)이 있으므로 우리 P(u, v | d) 식을 독립 대조 검증하는 데 쓴다.
5. **a-단은 도달 집합만 정확하면 된다(Monz 2016 (i)형, d 미사용).** a0 입력 {O}, a1 2점, a2 4점, a3 8점이다. 첫 단은 CNOT 2개 수준의 제어 쓰기로 충분하다. 이를 쓰려면 SPEC §2의 정확성 조건을 a-단에 한해 "도달 집합"으로 바꿔야 한다. b-단에는 적용할 수 없다.
6. **합성은 "비제어 σ 최적 + 값싼 제어 B + 상대위상 Toffoli" 순서로 한다.** 4비트 순열은 최적 15게이트 이하, 평균 11.94게이트다(Golubitsky–Maslov). 정확한 CCX는 CZ 6개가 하한이고(Shende–Markov), 상대위상 CCX는 3개다(Maslov 2016). 완비화는 π_C가 짝순열이 되도록 고른다(Shende 2003). 게이트 수 최적과 CZ 최적은 다르므로 CZ로 평가한다.
7. **"11–15 고정" 완비화는 누설을 d와 무관한 배경으로 만든다(우리 해석).** 비용 최소 완비화와 비교해, 디코더 배경항의 단순화 이득과 CZ 비용 차이를 함께 평가한다.
8. **L-merged와 지수 라벨 시연은 암호해독이 아니다.** 답을 아는 컴파일(Smolin 2013), 이산로그 라벨(Martín-López 2012), 지수 라벨에 Q를 더하는 구성(Tippeconnic 2025, 우리 해석)은 모두 회로 상수에 비밀이 들어간다. 우리 보고서 첫머리에 "모든 정책은 하드웨어 벤치마크이며, 룩업 오라클 구성 자체가 고전 해법과 같은 일을 한다"고 적는다.
9. **유사도 최대값이나 "상위 N개 안"은 성공 기준이 아니다.** SSO 최대값이 오답을 고른 사례(Amico 2019), SSO > 90%인데 정답 확률은 47–56%였던 사례(Monz 2016), 32개 후보에서 상위 100개 기준을 쓴 사례(Tippeconnic 2025)가 있다. 성공은 오인증 확률을 통제한 인증 복원율로만 보고하고, 같은 디코더에 무작위 비트를 넣은 귀무 대조를 사전 등록한다.
10. **인증 통계량을 분할 LRT나 예측적 LR로 바꾼다.** Markov·Ville 보장은 분자가 독립 데이터나 과거 샷으로 정해지고 분모가 nuisance(η, 배경)에 대해 최대화될 때만 성립한다(Wasserman 2020, Shafer 2011). 그렇게 하면 적응형 정지(키별 예산 배분)도 허용된다. 혼합모형 η → 0의 비정칙성 때문에 Wilks·χ² 보정은 쓰지 않는다.

## 확인하지 못한 항목

- Gutmann & Neuhaus(ePrint 2025/1237) 본문의 평가 기준. PDF가 봇 확인 페이지로 막혀 우회하지 않았습니다.
- Miller–Maslov–Dueck(2003) 본문. ACM 유료이고 OA 판본을 찾지 못해, Saeedi–Markov 서베이의 2차 기술로만 확인했습니다.
- Wilks(1938), Chernoff(1954), Self–Liang(1987), Royall(2000)의 본문과 초록. Project Euclid, JSTOR, Taylor & Francis 접근이 403 또는 빈 응답이었습니다. §7 표의 내용 서술은 일반 지식이며 원문으로 확인하지 않았습니다.
- Ekerå–Håstad(2017), Ekerå DCC(2020), Ekerå JMC(2021)의 본문 세부. 초록만 읽었습니다. DCC와 JMC는 CC BY OA라 다음 단계에서 본문을 확인할 수 있습니다.
- Tippeconnic(arXiv:2507.10592)에 대한 동료심사된 비판 논문. 언론 기사와 GitHub 재현(R5 L12–L13)만 찾았습니다.
- 제어 순열 비용을 켤레(conjugation)로 줄이는 방법만을 다룬 1차 문헌. 찾지 못했습니다. 항등식은 초등적이므로 Barenco(1995)의 병합 원리로 설명했습니다.
- Heron r2(ibm_kingston)에서 MCM 오류, `measure_2` 지속시간, 피드포워드 지연을 직접 잰 동료심사 논문. 찾지 못했습니다. 인용한 IBM 실측은 Falcon(peekskill, algiers, kolkata)과 Eagle(kyiv, sherbrooke) 장비 값입니다.
- Shor형 이산로그 QPE 출력에 대해 오인증 확률을 통제하는 통계적 인증을 다룬 1차 문헌. 찾지 못했습니다. 가장 가까운 것은 Bäumer 2024b의 과정 충실도 인증과 Kimmel 2015의 RPE입니다.
- arXiv 판본과 출판본의 수치 대조(Córcoles v1, Hothem v1, Monz v1 등). 하지 않았습니다.
- 정오표 내용: Kimmel 등(PRA 104, 069901), Skosana–Tame(정오표 2건). 확인하지 않았습니다.
- 서지 불일치(기록만 함):
  - Shende–Markov: DOI 접미사 "qic8", Crossref 권호 9(5&6).
  - Mosca–Ekert: 학회 1998, Crossref 발행연도 1999.
  - RNSL: 원문 P-256 2330 큐비트, HJNRS 표 1은 2338.
  - Chevignard 등: 초록 1193 큐비트, Luo 등 인용 1098.
  - Ekerå IACR CiC 2026(10.62056/an2isgsfg): Crossref 논문번호 "cc3-1-11", arXiv journal_ref "3(1):10".
  - Tippeconnic: 본문 "Q = 7P → 23" 표기가 "xP → x" 라벨링과 맞지 않음.
- 사용자 지침의 `llm-wiki` CLI가 없어 위키 기존 기록을 조회하지 못했습니다.
