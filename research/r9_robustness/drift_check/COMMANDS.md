# COMMANDS — r9_robustness / drift_check (드리프트 트랙 독립 검증)

모든 계산은 시뮬레이션이다. IBM 제출, 자격 증명, git은 쓰지 않았다. 바이트코드는 쓰지 않았다(`-B`, `sys.dont_write_bytecode`). 다른 디렉터리의 파일은 sha256을 확인한 뒤 읽기 전용으로 불러왔다(`chklib.PINS`). `referee_sealed/`와 납품 회로 파일은 열지 않았다. 회로는 키에서 직접 컴파일했다(`compile_hdirect.compile_public`, Q = [d]G는 이 디렉터리의 EC 산술로 계산). 파일 ID와 키의 대응은 어디에도 쓰지 않았다. 생산자 디렉터리(`r9_robustness/drift/`)에서는 결과 비교를 위해 `out/*.json`과 문서를 읽었고, 시나리오 정의(창 길이, 혼합 비율)를 맞추려고 `d3_campaign.py`·`d2c_attack_refine.py`의 정의 부분만 읽었다. 생산자 코드는 불러오거나 실행하지 않았다.

공통 설정:

```
cd /Users/topamini/code/양자연구/research/r9_robustness/drift_check
P=/Users/topamini/code/양자연구/.venv/bin/python
```

CPU는 2코어까지만 썼다(동시에 프로세스 2개까지, 각 `OMP_NUM_THREADS=1`, 단독 실행은 `OMP_NUM_THREADS=2`). 공유 기계의 부하 평균은 12–24였다.

| 순서 | 명령 | 출력 | 시간 | 내용 |
|--:|:--|:--|--:|:--|
| 0 | `OMP_NUM_THREADS=2 $P -I -B c0_selftest.py` | `out/c0_selftest.json` | 24 s | 고정 파일 해시, 무잡음 법칙, 자체 DM 대 dmsim(×1, ×2, ×4), 비대칭 판독·시작 비트 뒤집힘 대 kf_gap physlib, CAL 최빈 셀, K-median 여유 |
| 1a | `OMP_NUM_THREADS=1 $P -I -B c1_margins.py fam` | `out/c1_fam.json` | 24 s | SPEC ×f 계열(×1–×12)의 최소 여유 |
| 1b | `OMP_NUM_THREADS=1 $P -I -B c1_margins.py points` | `out/c1_points.json` | 7 s | 생산자의 언덕 오르기 최악점과 무작위 최악점을 자체 법칙으로 다시 계산 |
| 1c | `OMP_NUM_THREADS=1 $P -I -B c1_margins.py rand_0` | `out/c1_rand_0.json` | 약 30 min | 자체 무작위 표본(개연 상자, 로그 균일 분포) 150점 |
| 1d | `OMP_NUM_THREADS=1 $P -I -B c1_margins.py rand_1` | (돌리지 않음) | — | 같은 상자, 다른 씨앗 150점. 공유 기계 부하(평균 24–32) 때문에 시간이 길어 대기열에서 뺐다 |
| 2a | `OMP_NUM_THREADS=1 $P -I -B c2_tables.py A` | `out/c2_A.json` | 89 s | M_d 밖 단일 상태 독립동일 법칙 8개 × 키 10개 × 표 1,000개, λ* |
| 2b | `OMP_NUM_THREADS=1 $P -I -B c2_tables.py B` | `out/c2_B.json` | 약 120 s | 두 상태 혼합: 키 10 확인 칸 3개(표 4,000개), 혼합 지도 칸 9개(키별 500표) |
| 2c | `OMP_NUM_THREADS=1 $P -I -B c2_tables.py C` | `out/c2_C.json` | 75 s | D0/D1 정렬 대 정렬 없음(같은 나쁜 비율) |
| 2d | `OMP_NUM_THREADS=1 $P -I -B c2_tables.py D` | `out/c2_D.json` | 43 s | 클래스 안 법칙(×4 독립동일, 표 안 계단식 ×1→×3) |
| 2e | `OMP_NUM_THREADS=1 $P -I -B c2_tables.py E` | `out/c2_E.json` | 2 s | 증인 표 400개(행 단위 표집) 대 고정 `analyst.analyze_table` |
| 2f | `OMP_NUM_THREADS=2 $P -I -B c2b_confirm_large.py` | `out/c2b_confirm_large.json` | 약 30 s | 헤드라인 칸(키 10, e01 0.45, λ 0.8)과 e01 0.42/λ 0.85 칸을 씨앗 5개 × 4,000표로 |
| 3 | `bash run_c3.sh` (안에서 `c3_campaign.py <시나리오> <캠페인 수>`를 차례로) | `out/c3_<시나리오>.json` | 시나리오당 20–45 s | 자체 v4.1 캠페인 시뮬레이터(관문, Job B 무효, 표적 판정, v4.2 규칙 (a)) |
| 3x | `OMP_NUM_THREADS=1 $P -I -B c3_campaign_extra.py` | `out/c3x_X_e01_0.5_pubwin_B_more.json` | 약 90 s | e01 = 0.5 창 시나리오를 새 씨앗 4,000 캠페인으로 더 |
| 4 | `OMP_NUM_THREADS=1 $P -I -B c4_guards.py` | `out/c4_guards.json` | 39 s | 순서 가드 기대 초과/여유(정확 계산), KF n1·MI, KF-G 표 몬테카를로 |
| 5 | `OMP_NUM_THREADS=1 $P -I -B c5_memory.py KM` / `... x2` | `out/c5_memory_KM.json`, `out/c5_memory_x2.json` | 각 약 2–3 min | 리셋 실패 기억: 시작 기저 상태 32개 × 키 10개 법칙, 조건부 여유 |
| 5b | `OMP_NUM_THREADS=1 $P -I -B c5b_memory_crossing.py` | `out/c5b_memory_crossing.json` | 약 10 min | 조건부 법칙이 M_d 밖으로 나가는 최소 r(이분법), K-median과 ×2 |
| 6 | `OMP_NUM_THREADS=1 $P -I -B c6_markov.py` | `out/c6_markov.json` | 약 3 min | 정확한 비적응 Markov 키당 양(AB ×f, Job B 선형 ×1→×3), 순서 가드 자체 구현 대 고정 analyst 300표 |
| 9 | `$P -I -B c9_results.py` | `results.json` | 1 s | 집계(엄격 JSON, 출력 sha256 포함) |

`run_after.sh`는 `run_c3.sh`가 끝난 뒤 5, 6, 1d를 차례로 돌리는 대기 스크립트다(동시 프로세스 2개 제한을 지키려고 썼다). 6이 도는 동안 이 대기 스크립트를 멈춰 1d는 실행하지 않았다. `run_after2.sh`는 1c가 끝난 뒤 3x를 돌렸다. `summ_c3.py`는 캠페인 출력을 화면에 요약하는 보조 스크립트다.
