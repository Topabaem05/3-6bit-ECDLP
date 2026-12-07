# COMMANDS — frontier_std_check (F-B frontier_std 독립 검증)

모든 명령은 이 디렉터리에서 실행한다. Python은 `-I`로 실행하고, 스크립트는 바이트코드 쓰기를 끈다(`sys.dont_write_bytecode = True`, 다른 디렉터리에 `__pycache__`를 만들지 않음). CPU는 최대 2코어(작업자 2개, 작업자당 BLAS 1스레드)만 쓴다. IBM, 자격 증명, git, `referee_sealed/`는 쓰지 않는다.

```bash
cd /Users/topamini/code/양자연구/research/r8_followup/frontier_std_check
P='/Users/topamini/code/양자연구/.venv/bin/python -I'
export OMP_NUM_THREADS=1

$P c0_selftest.py                 # 구현 점검: r = 11에서 rule_s_v3와 동일, KF-G 동일, 곡선 표, 무잡음 법칙, r = 13·17 교차 구현 (약 1분)
$P c1_laws.py 2                   # 대리 법칙 56개 그룹(모든 키 + KF), FR-C fc_sim 사용 (작업자 2개, 부하에 따라 1–2시간)
                                  #   재개 가능. 둘로 나눠 돌릴 때: CK_IDX=c1_index_b.json $P c1_laws.py 1 r23_m55  (뒤에 색인 병합)
$P c1b_compare_laws.py            # 생산자 법칙 파일과 비교(비교용으로만 읽음)
$P c2_margins.py                  # 가시도 적합, 모든 키의 클래스 (ii) 여유, 최약 쌍 성장률, KF 여유, r = 11 납품 법칙 기준점
$P c4_budget.py                   # 예산(사전 job 포함 cap), H4 최대 N, 카나리아 상한, 순서 가드 점검
CK_WORKERS=2 $P c3_power.py "<설계>|<배율>|<N>|<표 수>" ...   # 고정 N 캠페인 검정력 몬테카를로 (점마다 15–90초)
$P c9_results.py                  # 판정 조립, results.json
```

`c3_power.py`에 넣은 점 목록은 `logs/c3_power_batch*.log` 첫 줄들과 `out/c3_power.json`의 키(`설계|x배율|N|T|태그`)에 모두 있다. 난수 시드는 태그 문자열의 sha256에서 정하므로 같은 명령은 같은 값을 낸다.

색인 병합(두 번째 인스턴스를 쓴 경우):

```bash
$P -c "import json;a=json.load(open('out/c1_index.json'));b=json.load(open('out/c1_index_b.json'));a.update(b);json.dump(a,open('out/c1_index.json','w'),indent=1)"
```
