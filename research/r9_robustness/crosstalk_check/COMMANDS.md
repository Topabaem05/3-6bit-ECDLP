# COMMANDS — r9 크로스토크 트랙 독립 검사자

모든 명령은 이 디렉터리(`research/r9_robustness/crosstalk_check/`)에서 실행했다. 파이썬은 `/Users/topamini/code/양자연구/.venv/bin/python -I -B`이다. 스레드는 `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1`로 묶었다. 작업자 프로세스는 언제나 2개 이하였다. 시뮬레이션만 했고, IBM 제출·자격 증명·git은 쓰지 않았다.

| 순서 | 명령 | 출력 | 내용 |
|:--|:--|:--|:--|
| 0 | `python -I -B c0_selftest_quick.py` | 화면 | 초기 점검: 크로스토크 0에서 dmsim과 비교(19개 회로 × K-median, ×2) |
| 1 | `python -I -B xc1_laws.py all` 다음에 `python -I -B xc1_laws.py extra` | `out/laws/<시나리오>.npz`, `logs/xc1_laws_*.log` | 검사자 시뮬레이터(`xclib.py`)로 65개 시나리오 + 추가 점(클래스 (ii) 경계, 결합 상쇄, 다른 시각 규약 `_alt`)의 정확 법칙 |
| 2 | `python -I -B xc0_selftest.py` | `out/xc0_selftest.json` | 자체 점검 C1–C5 |
| 3 | `python -I -B xc2_exact.py` | `out/xc2_exact.json` | 여유, f_eq, 클래스 (ii), 최대 틀린 키 우위, KF 상호정보량, 생산자 법칙과의 TVD, 사전 job 정확 꼬리 확률, 고정 `prejob_v41.report()`의 κ 출력 여부 |
| 4 | `python -I -B xc3_campaign.py` (인자 없음: 65개 시나리오 + `_alt` 9개) | `out/camp/<시나리오>.json`, `.npz` | 검사자 캠페인 구동기(`xccamp.py`)로 캠페인 몬테카를로. 가상 Job B를 모든 시행에서 그림 |
| 5 | `python -I -B xc4_worst.py 2000` | `out/xc4_worst.json` | 클래스 (ii)가 깨진 법칙 중 틀린 키 우위가 가장 큰 3개에서 표당 규칙 S |
| 5b | `python -I -B xc5_rerun.py drive_0.003_x1.5 8000` | `out/camp_rep/drive_0.003_x1.5_rep2.json` | 생산자와 z = −2.7로 가장 크게 벗어난 점을 새 씨앗으로 다시 돌림 |
| 6 | `python -I -B xc9_results.py` | `results.json`, `out/tables.md` | 수집과 생산자 값 비교 |

초기 시각 규약 탐색(생산자 법칙과 비교해 규약을 찾은 단계, 결과는 RESULTS.md §2)은 스크래치 스크립트로 했다. 같은 계산은 `xclib.law(ops, nz, dict(p_md=0.05, md_pos=0.0))` 등으로 재현할 수 있다.

참고:
- 법칙 계산은 기계 부하 때문에 도중에 한 번 다시 시작했다(`logs/xc1_laws_all_part1.log`가 앞부분이다). 다시 시작한 뒤의 관객 시나리오(묶음 7개와 `_alt` 묶음 2개)는 무게 1e-5 미만의 관객 들뜸 배치를 버리고 다시 정규화했다(버린 무게 ≤ 2e-5, `xclib.SPEC_WMIN`). spec_3kHz / spec_10kHz / spec_30kHz / spec_only_30kHz는 12개 배치를 모두 썼다.
- 캠페인 씨앗: `sha256("r9-crosstalk-checker:<시나리오>")`의 앞 15자리 16진수. 재실행 씨앗: `"r9-crosstalk-checker-rep2:<시나리오>"`. xc4 씨앗: 20261208.
- 1초 미만의 읽기 전용 보조 파이썬(시나리오 목록 확인, JSON 요약 출력)이 2개 작업자와 몇 번 겹쳤다. 계산 프로세스는 언제나 2개 이하였다.
