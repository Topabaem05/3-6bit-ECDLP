# 논문 트랙 v0.4 — 실행한 명령 (2026-12-07)

작업 디렉터리: `research/r6_m4_redesign/paper/`. Python: 저장소 `.venv/bin/python -I -B`. `OMP_NUM_THREADS=2`, 작업자 프로세스 1개. IBM 제출, 자격 증명, git, 내려받기는 없다.

```bash
# 0) 시작 전 백업(스크래치) 후 기존 빌드 확인: MILESTONE_H.md의 H-D6 문장이 바뀌어 make_numbers.py가 멈춤 -> 정규식 수정
bash scripts/build_all.sh

# 1) 숫자 매크로(v4.1 관문 require, M4H require)
V41_MODE=require OMP_NUM_THREADS=2 ../../../.venv/bin/python -I -B scripts/make_numbers.py --m4h require

# 2) 새 그림
MPLBACKEND=Agg ../../../.venv/bin/python -I -B figures/scripts/fig10_stress_v41.py
MPLBACKEND=Agg ../../../.venv/bin/python -I -B figures/scripts/fig11_budget.py

# 3) 전체 빌드와 검사(숫자, 참고문헌 검사, 그림 11개, check_outputs.py, check_tex.py)
OMP_NUM_THREADS=2 bash scripts/build_all.sh          # 기본 M4H_MODE=require, V41_MODE=require

# 4) 격리 관문 시험(근거 파일을 고치지 않음; 상태 파일 대조군은 임시 디렉터리)
cd track_v04 && MPLBACKEND=Agg OMP_NUM_THREADS=2 ../../../../.venv/bin/python -I -B test_v04_gates.py   # 19/19

# 5) PDF(오프라인 캐시만; 실패: 캐시된 LaTeX 형식 없음, 내려받지 않음)
tectonic --only-cached main.tex
```

- 상태 바꾸기(오케스트레이터): `status/theory_v4_2.json`의 `status`를 바꾸고(`verified`이면 `document_sha256`과 `evidence`도) `bash scripts/build_all.sh`를 다시 돌린다.
- 시험용으로 v4.1 자리표시자 상태를 보려면: `V41_MODE=auto` (관문 실패 시 `[pending v4.1]`와 WARNING).
