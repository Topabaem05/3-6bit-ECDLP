# V-eval5 H3/H5 — 재현 명령

모든 명령은 이 디렉터리(`research/r6_m4_redesign/verification/v_eval5_parts/H3H5/`)에서 실행한다. 파이썬은 `-I`로 실행한다.

```sh
PY=/Users/topamini/code/양자연구/.venv/bin/python

# 0. 시작 해시 (등록, 정리 문서, v4.2 규칙 모듈, v4.2 심판)
shasum -a 256 ../../../w14_campaign_v4_2/campaign_v4_2.json ...   # logs/sha_start.txt

# 1. 자체 정확 법칙 (회로 24개 x 무잡음 + SPEC 설정 9개; 생산자 dmsim과 비교만)
$PY -I s1_laws.py                        # out/s1_laws.json, laws/laws_own.npz, logs/s1_laws.log   (약 25 s)

# 2. 자체 구성 요소와 고정 생산자 모듈의 나란히 비교 (비교 전용)
$PY -I s2_compare.py                     # out/s2_compare.json   (약 4 s)
$PY -I s2b_probe_check.py                # out/s2b_probe_check.json: 탐침 F8 (약 180 s)

# 3. H3 끝에서 끝까지 몬테카를로 (등록 절차 전체, 그리고 진단용 '-noprobe' 변형)
./run_s3_all.sh                          # out/s3_honest_<설정>.json, out/s3_honest-noprobe_<설정>.json (약 6 분)
#   개별:  $PY -I s3_h3.py K-median 10000 honest 100

# 4. H5 귀무 몬테카를로 (균일, 주변분포 곱, 다른 키(H0-perm), KF 법칙; 설정 9개 x 1,500 캠페인)
$PY -I s4_h5_nulls.py 1500               # out/s4_nulls.json   (약 100 s)

# 5. 무작위화 p-값의 정확 재계산(루크 수, Ryser 영구식, 10! 전수 열거)과 귀무 점검
$PY -I s5_perm.py                        # out/s5_perm.json   (약 55 s)

# 6. 결정 코드와 THEOREM_v4_2의 일치, NOT COMPUTED 경로 결함 주입
$PY -I s6_code_check.py                  # out/s6_code_check.json   (약 210 s)

# 7. 결과 모음
$PY -I s9_results.py                     # results.json
```

- 난수 씨앗은 시나리오 이름과 계열 이름의 sha256에서 정해진다(`s3_h3.py`, `s4_h5_nulls.py`). 같은 명령은 같은 수를 낸다.
- 생산자 모듈은 `s2_compare.py`, `s2b_probe_check.py`(dmsim과 analyst.cal_check), `s5_perm.py`, `s6_code_check.py`에서만 비교용으로 읽는다. 읽기 전에 등록 핀과 sha256을 맞춘다. 결함 주입은 메모리 안의 모듈 사본에만 한다. 파일은 고치지 않았다.
- 시뮬레이션 전용이다. IBM에 아무것도 제출하지 않았고 자격 증명과 IBM 계정 호출을 쓰지 않았다. git을 쓰지 않았다.
