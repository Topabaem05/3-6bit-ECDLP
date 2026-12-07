#!/bin/zsh
# V-F1 전체 재현 (이 디렉터리에서 실행). 외부 데이터는 인자로만 넘긴다. 외부 코드는 실행하지 않는다.
# 벽시계 시간: 부하가 큰 기계(load ~60)에서 약 20분. 모든 난수는 시드 고정.
set -e
cd "$(dirname "$0")"
P=/Users/topamini/code/양자연구/.venv/bin/python
E=../external/SteveTipp_Qwork.github.io
U=$E/unzipped_5bit_arXiv_and_Noise
L=../external/GiancarloLelli_quantum
mkdir -p out logs
# RE-T
$P -I vt1_problem.py out/vt1_problem.json $E/Shors_ECC_5_Bit_Key_0.json $E/Shors_ECC_6_Bit_Key_0.json \
   $E/unzipped_6bit_full_results/job-d23dgqd30n1c73engvv0-result.json > logs/vt1_problem.log
$P -I vt2_tests.py out/vt2_tests.json $E/Shors_ECC_5_Bit_Key_0.json $E/Shors_ECC_6_Bit_Key_0.json \
   $E/unzipped_6bit_full_results/job-d23dgqd30n1c73engvv0-result.json 20000 20000 \
   $U/Shor_style_ECC_5_Bit_NoQFT_Noise_0.json $U/Shor_style_ECC_5_Bit_QFT_Scrambled_Noise_0.json \
   $U/Shor_style_ECC_5_Bit_QFT_Scrambled_1QFT_Noise_0.json $U/Shor_style_ECC_5_Bit_DualQFT_Random_Noise_0.json \
   $U/Shor_style_ECC_5_Bit_Key_Noise_Baseline_Scramble_IF_Single_QFT_0.json $U/Shors_ECC_5_Bit_SingleQFT_RealOracle_0.json > logs/vt2_tests.log
$P -I vt3_parse_variants.py out/vt1_problem.json out/vt3_parse_variants.json > logs/vt3_parse_variants.log
# RE-L
$P -I vl1_reconstruct.py $L/input_curves.json $L/executions out/vl1_reconstruct.json > logs/vl1_reconstruct.log
$P -I vl2_noise.py out/vl1_reconstruct.json out/vl2_noise.json 400000 > logs/vl2_noise.log
rm -f out/vl3_ideal.json
O=out/vl3_ideal.json
$P -I vl3_ideal.py exact $O ch4_dense 7 6 16 8192
$P -I vl3_ideal.py exact $O ch6_dense 31 18 64 8192
$P -I vl3_ideal.py exact $O ripple_shape_n7 7 6 8
$P -I vl3_ideal.py exact $O ripple_shape_n139 139 103 256
$P -I vl3_ideal.py exact $O ch8_perm 139 103 512 8192
$P -I vl3_ideal.py exact $O ch9_perm 313 135 1024 8192
$P -I vl3_ideal.py ctl $O 31 18 64 8 400000 20261209
$P -I vl3_ideal.py exact $O ripple_shape_n547 547 165 1024
$P -I vl3_ideal.py exact $O ch10_perm 547 165 2048 1024
$P -I vl3_ideal.py mc $O val_ripple_n139 139 103 256 6000 2
$P -I vl3_ideal.py mc $O val_ripple_n547 547 165 1024 3000 3
$P -I vl3_ideal.py mc $O ch16_ripple 32497 20248 32768 3000 12
$P -I vl3_ideal.py mc $O ch17_ripple 65173 1441 65536 3000 13
$P -I vl4_unique.py out/vl4_unique.json > logs/vl4_unique.log
# FR-C, FR-S
$P -I vc1_catalog.py out/vc1_catalog.json > logs/vc1_catalog.log
$P -I vs1_stats.py out/vs1_stats.json 6000 > logs/vs1_stats.log
# 통합
$P -I vf9_merge.py out results.json
