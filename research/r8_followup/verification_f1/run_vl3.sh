#!/bin/zsh
# V-F1 RE-L 무잡음 법칙 계산 (순차 실행)
P=/Users/topamini/code/양자연구/.venv/bin/python
O=out/vl3_ideal.json
$P -I vl3_ideal.py exact $O ch4_dense 7 6 16 8192
$P -I vl3_ideal.py exact $O ch6_dense 31 18 64 8192
$P -I vl3_ideal.py exact $O ripple_shape_n7 7 6 8
$P -I vl3_ideal.py exact $O ripple_shape_n139 139 103 256
$P -I vl3_ideal.py exact $O ch8_perm 139 103 512 8192
$P -I vl3_ideal.py exact $O ch9_perm 313 135 1024 8192
$P -I vl3_ideal.py ctl $O 31 18 64 8 400000 20261209
$P -I vl3_ideal.py exact $O ripple_shape_n547 547 165 1024
$P -I vl3_ideal.py mc $O val_ripple_n547 547 165 1024 16000 11
$P -I vl3_ideal.py mc $O ch16_ripple 32497 20248 32768 16000 12
$P -I vl3_ideal.py mc $O ch17_ripple 65173 1441 65536 16000 13
$P -I vl3_ideal.py exact $O ch10_perm 547 165 2048 1024
