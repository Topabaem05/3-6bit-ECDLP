# V-eval6 PART H1H2 — 실행 명령 기록 (2026-12-08)

모든 Python 명령은 바이트코드 생성 차단 및 2-스레드 제한 환경에서 실행했다:

```bash
PY=/Users/topamini/code/양자연구/.venv/bin/python
ENV="PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2"
DIR=/Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2
```

## 1. H1 납품 연속성 및 무잡음 TVD 재검증

```bash
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/v1_h1_delivery.py
```

- 출력: `out/v1_h1_delivery.json` (`verdict: MET`, `max_tvd_d1_to_10: 1.7707054355761698e-15`).

## 2. H2-a / H2-b 동결 등록 76개 고정값, 단일 36파일 패키지, `check_user_package`, `leakscan`, 상수 검증

```bash
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/v2_h2_pins_leakscan.py
```

- 출력: `out/v2_h2_pins_leakscan.json`, `out/v2_leakscan_v43.json` (`H2a_verdict: MET`, `H2b_verdict: MET`, `n_pins_verified: 76`, `n_pkg_files: 36`, `leakscan_findings: 0`).

## 3. H2-c 바이트코드(`.pyc`) 및 변조 내성 시험 (`/tmp/v43_eval6_h1h2_tamper/`, 종료 시 자동 삭제)

```bash
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/v3_h2c_tamper.py
```

- 출력: `out/v3_h2c_tamper.json` (`H2c_verdict: MET`, 양성 대조 2/2 실행 확인, 변조 시험 36/36 통과, 카나리아 실행 0건).

## 4. H2-d / H2-e / H2-f 봉인 분리, 인스턴스 소진 규칙, 전수 7,257,600 σ-열거 (`/tmp/v43_eval6_h1h2_sigma/`, 종료 시 자동 삭제)

```bash
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  /Users/topamini/code/양자연구/.venv/bin/python -I -B \
  /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2/v4_h2def_seals_burn_enum.py
```

- 내부적으로 `clang++ -O3 -std=c++17 -pthread v5_sigma_enum.cpp -o /tmp/v43_eval6_h1h2_sigma/sigma_enum_bin` 컴파일 후 2스레드 CommonCrypto SHA-256으로 7,257,600 결합 배정(43,545,600회 SHA-256) 전수 검사 수행.
- 출력: `out/v4_h2def_seals_burn_enum.json` (`H2d_verdict: MET`, `H2ef_verdict: MET`, 공개 파일 3개 군 0건, 양성 대조 6/6 유일 복원).

## 5. 사후 정리 및 자체 누설·바이트코드 무결성 점검

```bash
ls -d /tmp/v43_eval6_h1h2_* 2>/dev/null || echo "NO_TMP_LEFTOVERS"
find /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3 \
     /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H1H2 \
     \( -name "__pycache__" -o -name "*.pyc" -o -name "*.pyo" \)
shasum -a 256 /Users/topamini/code/양자연구/research/r6_m4_redesign/w15_campaign_v4_3/campaign_v4_3.json
```
