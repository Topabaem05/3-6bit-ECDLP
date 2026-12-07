#!/bin/zsh
# V-F1 RE-L 16/17비트 ripple 무잡음 적중률 (조건부 추정량) + 검증
P=/Users/topamini/code/양자연구/.venv/bin/python
O=out/vl3_ideal.json
$P -I vl3_ideal.py mc $O val_ripple_n139 139 103 256 6000 2
$P -I vl3_ideal.py mc $O val_ripple_n547 547 165 1024 3000 3
$P -I vl3_ideal.py mc $O ch16_ripple 32497 20248 32768 3000 12
$P -I vl3_ideal.py mc $O ch17_ripple 65173 1441 65536 3000 13
