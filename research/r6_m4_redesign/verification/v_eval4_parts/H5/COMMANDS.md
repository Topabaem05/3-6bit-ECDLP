# V-eval4 / H5 — 재현 명령

모든 명령은 이 디렉터리에서 실행한다. 시뮬레이션만 한다. IBM 접속, 자격 증명, git을 쓰지 않는다.

```
cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval4_parts/H5
P=/Users/topamini/code/양자연구/.venv/bin/python
shasum -a 256 ../../../w13_campaign_v4_1/campaign_v4_1.json           # 시작 sha256 (logs/s0_registration_sha256_start.txt)
$P -I -B s1_laws.py                                                     # 법칙 준비·대조          -> laws/laws_v41_h5.npz, out/s1_laws.json      (~1 s)
$P -I -B s0_audit.py                                                    # 등록·고정 해시·AST 감사·상한 산술 -> out/s0_audit.json      (~1 s)
OMP_NUM_THREADS=2 $P -I -B s2_compare.py                                # 자체 원시 판정 vs 고정 생산자 모듈 -> out/s2_compare.json   (~20 s)
OMP_NUM_THREADS=1 $P -I -B s3_chain.py                                  # 고정 v4.1 사슬 vs 자체 경로 vs rev 1 -> out/s3_chain.json    (~15 s)
OMP_NUM_THREADS=1 $P -I s4_nulls.py run 12 10000 250                    # 귀무 MC (360 청크, 이어 하기 가능) -> out/nulls/*.json      (~11 분, 12 프로세스)
$P -I -B s5_controls.py                                                 # (C_τ) 밖 양성 대조      -> out/s5_controls.json      (~2 분)
$P -I -B s6_collect.py                                                  # 귀무 합계               -> out/s6_nulls.json
$P -I -B s9_results.py                                                  # 판정                    -> results.json
```

- s4의 청크 하나(설정 하나, 캠페인 250개, 표적 표 4 × 2,500개)는 단일 프로세스에서 약 10–25 s다. 15분 상한보다 훨씬 짧다.
- 난수 씨앗은 태그 문자열의 sha256이다(`h5lib.seed_of`). 같은 명령은 같은 수를 낸다.
- s3는 스크래치 디렉터리 `/private/tmp/claude-501/s/460337186513/scratchpad/h5_v41_chain/`(저장소 밖)에 분석자 허용 목록 사본, 등록 사본(PUB 순서 약속값만 다름), 모의 샷 파일을 만들고 끝에서 지운다. 봉인 키 대응표는 메모리 안에만 있다(가짜 배정).
