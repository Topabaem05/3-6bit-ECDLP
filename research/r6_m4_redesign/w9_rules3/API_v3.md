# rule_s_v3.py — API (R6 / X2, w9_rules3)

규칙 S v3의 판정 모듈이다. v2(`w6_rigorous/rule_s.py`)와 판정 코드가 같고, D0 적합의 키 동률 처리만 다르다(MILESTONE_H H-D4).

## 고정값

| 파일 | sha256 |
|:--|:--|
| `prereg_rule_s_v3.json` | `f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d` (`prereg_rule_s_v3.sha256`) |
| `rule_s_v3.py` | `b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9` (`rule_s_v3.sha256`) |
| 규칙 정규형 (prereg `rule` 사전) | `d8fc119ad441ebc8e5c31d9681adbd2be13c8f58e628078a9cb4eff51160eff2` |

- 모듈은 prereg 파일의 sha256을 불러올 때 검사한다. 기준은 모듈에 박힌 `PREREG_V3_SHA256`이다. 호출자가 `expected_sha256`을 주면 그 값도 같아야 한다.
- 모듈의 sha256은 prereg 안에 넣을 수 없다(순환 참조). campaign_v4.json이 두 sha256을 모두 고정해야 한다.

## 의존성과 격리

- 표준 라이브러리와 numpy만 쓴다. scipy도 필요 없다.
- 절대 경로가 없다. sys.path를 바꾸지 않는다. prereg 파일 하나만 연다.
- W2 이상 법칙(`decoder.ideal_joint`)은 순수 함수 `fejer()`·`ideal_joint()`로 모듈 안에 옮겼다(식은 그대로).
- 확인: 빈 디렉터리에 `rule_s_v3.py`와 `prereg_rule_s_v3.json`만 두고 `python -I -B`로 실행했다. import·open 감사에서 표준 라이브러리 밖 모듈은 numpy뿐이었다(`out/e2_determinism.json`).

```python
import importlib.util
spec = importlib.util.spec_from_file_location("rule_s_v3", "<dir>/rule_s_v3.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
rs = S.RuleS(design="H-direct/T5/(4,4)")          # 기본 prereg: 모듈과 같은 디렉터리의 prereg_rule_s_v3.json
rs = S.RuleS("<path>/prereg_rule_s_v3.json", design="H-direct/T5/(4,4)",
             expected_sha256="f579e5e8...297d")    # 경로와 기대 sha256을 직접 줄 수도 있다
```

`design`은 `"H-direct/T5/(4,4)"` 또는 `"L-direct/T5/(4,4)"`이다. (m_a, m_b) = (4, 4)와 r = 11은 prereg의 `rule.geometry`에서 읽는다.
v2와 달리 생성자에 `ma`, `mb` 인자가 없다. 사전(dict)을 넘기려면 `allow_unpinned=True`가 필요하고, 그 객체는 `pinned=False`로 표시된다(동결 규칙이 아니다).

## 함수 (v2와 같은 이름과 의미)

| 호출 | 입력 | 출력 |
|:--|:--|:--|
| `rs.decide_cells(cells)` | 행 순서의 샷별 셀(정수 배열, x = 16u + v) | 표 하나의 dict |
| `rs.decide(full, d0, d1)` | 개수 벡터 3개(256,) | dict |
| `rs.decide_batch(full, d0, d1)` | (T, 256) 배열 3개 | 배열 dict |
| `rs.counts_from_cells(cells)` | 샷별 셀 | (full, d0, d1) |
| `rs.pair_log_e(full)` | (T, 256) | (T, 10, 10) log E_ji |
| `rs.log_e_indep(d0, d1, return_fit=False)` | (T, 256) 2개 | (T,) log E_I (return_fit=True이면 D0 적합 진단도) |
| `rs.pair_log_e_sequential(cells, j)`, `rs.first_crossing(cells, j)` | 샷별 셀, 키 j | v2와 같음(보고용) |
| `rs.margins(Q, d)`, `rs.growth(Q, d)` | 시뮬레이션 법칙 | 시뮬레이션 전용(분석자는 쓰지 않음) |
| `S.sample_split(Q, N, T, rng, num, den)` | 법칙 | 시뮬레이션 전용 |
| `S.wilson(k, n)` | 정수 | 95 % Wilson 구간 |
| `S.tie_select(ll, rel_tol)` | (T, 10) D0 로그우도 | (선택한 0-기반 키, 동률 집합 크기) |

- `decide`의 dict는 v2의 항목에 `d0_key`(성분별 선택 키), `d0_tie_size`, `rule_version`(3), `prereg_sha256`, `pinned`를 더한다. `decide_batch`는 `d0_key`, `d0_eta`, `d0_tie_size` 배열을 더한다.
- 입력 검사가 v2보다 엄격하다. 음수 개수와 범위 밖 셀은 예외를 낸다(v2도 그런 입력은 올바르게 처리하지 못한다).

## D0 동률 규칙 (v3에서 바뀐 유일한 판정 단계)

성분마다 D0에서 키 j의 프로파일 로그우도 L_j를 계산한다(η는 [0, 1]에서 프로파일, v2와 같은 풀이기). L_max = max_j L_j, tol = 1e-9 · max(1, |L_max|)이다. L_j ≥ L_max − tol인 키를 동률로 보고, 그중 가장 작은 키를 고른다. v2는 부동소수점 값 위의 `numpy.argmax`를 썼다.

## 사용 규칙

v2의 API.md 규칙 1–5가 그대로 적용된다. N과 분할은 표적 데이터보다 먼저 정한다. 데이터를 본 뒤 상수를 바꾸지 않는다. KAT를 항상 실행한다. 두 번째 시도와 α 분할은 `THEOREM_v4.md` §4를 따른다.
