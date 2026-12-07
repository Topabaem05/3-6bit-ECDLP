# V-eval5 PART H1H2 — 실행한 명령 (2026-12-08, 시뮬레이션 전용)

- 위치: `verification/v_eval5_parts/H1H2/` (이 디렉터리 밖의 저장소 파일은 쓰지 않았다).
- 파이썬: `PY=/Users/topamini/code/양자연구/.venv/bin/python` (3.11.16), 항상 `-I -B`.
- 스크래치: `SCR=/private/tmp/claude-501/s/460337186513/scratchpad/v5h1h2` (git 밖, 0700). 끝에 통째로 지웠다.
- IBM 제출·계정 호출·자격 증명: 없음. 리허설은 등록 패키지의 STUB 런타임만 썼다.
- 봉인 대응표는 직접 읽지 않았다. 등록 도구(재블라인드·derive_check·심판 코드)와 이 디렉터리의 누설 검사 코드만 봉인 바이트를 해시하거나 약속값을 열었고, ID별 키는 출력·저장하지 않았다.
- 안전 분류기 거부: 없음.

```bash
R6=/Users/topamini/code/양자연구/research/r6_m4_redesign
REG=$R6/w14_campaign_v4_2/campaign_v4_2.json
REGSHA=6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3
H=$R6/verification/v_eval5_parts/H1H2
CH=$R6/w14_campaign_v4_2/integrate/chain          # 등록이 고정한 운영 체인 R

# 0. 등록 sha256 (시작)
shasum -a 256 $REG                                  # 6a727dda...527df3

# 1. H2-a 고정값 해석 (자체 코드)
$PY -I -B $H/v1_pins.py                             # out/v1_pins.json

# 2. H1-a/H1-c 납품·사전 job 회로 v4.1 대 v4.2
$PY -I -B $H/v2_delivery.py                         # out/v2_delivery.json

# 3. 버리는 파생 인스턴스 (등록 도구, 사용자 단계를 대신 실행)
$PY -I -B $CH/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REGSHA --out $SCR/inst1
#   -> derived d8665b0c...4b3eaa, leak_scan n_unkeyed_sigma_dependent 0
$PY -I -B $CH/secrets/derive_check.py --instance $SCR/inst1 --json $H/out/v3_dc_public.json                     # PASS
$PY -I -B $CH/secrets/derive_check.py --instance $SCR/inst1 --mode psi --mode operator --json $H/out/v3_dc_psi_operator.json   # PASS
$PY -I -B $CH/secrets/derive_check.py --instance $SCR/inst1 --mode sigma --mode operator \
     --json $H/out/v3_dc_sigma_operator_THROWAWAY.json                                                           # PASS (버리는 인스턴스에서만)
#   양성 대조: 등록되지 않은 v1 도구로 누설 인스턴스
$PY -I -B $R6/w14_campaign_v4_2/package/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 $REGSHA \
     --out $SCR/inst_v1_POSCTRL
$PY -I -B $H/v3_instance_own.py $SCR/inst1          # out/v3_instance_own.json (자체 바이트 재구성, QASM3 13/13)
$PY -I -B $H/v3b_derive_negctrl.py $SCR/inst1       # out/v3b_derive_negctrl.json (음성 대조 6/6)

# 4. sigma 열거 (10! x 2! = 7,257,600 배정, 모든 공개 해시)
$PY -I -B $H/v4_sigma_enum.py --instance $SCR/inst1 --label inst1_v2_public           # 0 일치, 검증 M/S/P 각 1
$PY -I -B $H/v4_sigma_enum.py --instance $SCR/inst_v1_POSCTRL --label POSCTRL_v1_public # 1 일치 (v1 누설 재현)

# 5. 바이트 단위 변동(삽입 순서 포함) 시험: 등록 도구 derive()를 검증된 바이트로 실행
$PY -I -B $H/v5_variation.py                         # 3,047 변형, 마스크 후 차이 0
$PY -I -B $H/v5_variation.py --extra-draws 5         # 추가 5 추첨 3,235 변형, 차이 0

# 6. 적재 시 해시 검사 (심링크 거울에서 변조; 저장소 무변경)
$PY -I -B $H/v6_mirror.py                            # $SCR/mirror (파일 6,970개 = 심링크)
cd $SCR && $PY -I -B $SCR/mirror/research/r6_m4_redesign/w14_campaign_v4_2/integrate/chain/guide/ref/s0_preflight.py \
     --ws $SCR/ws_base --rehearsal --instance $SCR/inst1 --campaign-sha256 d8665b0c4553259e20cc792ba7e9361d9094522edcd49e49ec9c974d9a4b3eaa
$PY -I -B $H/v6_hashload.py                          # out/v6_hashload.json (A 55+55+3, B 34, C .pyc)

# 7. 상수
$PY -I -B $H/v7_constants.py                         # out/v7_constants.json

# 8. 봉인 분리 (SIGMA 파일 chmod 000 상태로 예행연습 happy 경로, 거울의 등록 바이트)
$PY -I -B $H/v8_sealsplit.py                         # out/v8_sealsplit.json (231 s)

# 9. 실행 공개 파일·분석자 파일 누설 검색 + ID 순서 감사
$PY -I -B $H/v9_runscan.py                           # out/v9_runscan.json

# 10. 멈춘 시도 종료 기록 + 반환 묶음 + 같은 인스턴스 재사용
$PY -I -B $H/v10_closeout_reuse.py                   # out/v10_closeout_reuse.json
cd $SCR && $PY -I -B $SCR/mirror/.../guide/ref/s0_preflight.py --ws $SCR/ws_v1try --rehearsal --instance $SCR/inst_v1_POSCTRL \
     --campaign-sha256 3e5bc117...6a5           # REFUSED (v1 인스턴스), logs/v10b_preflight_v1_instance.log

# 11. 공개 64-hex 전수 분류와 약속값 열기
$PY -I -B $H/v11_hexclass.py $SCR/inst1             # out/v11_hexclass.json

# 12. 등록 sha256 (끝), 스크래치 삭제
shasum -a 256 $REG                                  # 6a727dda...527df3 (변화 없음)
chmod -R u+rwX $SCR && rm -rf $SCR                  # 버린 인스턴스(봉인 포함)·거울·작업 공간 삭제
```
