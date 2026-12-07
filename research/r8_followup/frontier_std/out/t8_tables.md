## 표 M. 모든 키의 클래스 (ii) 여유 (최솟값, 괄호는 그 키; 음수 키 수)

| r | 구성 | 설정 | B | ×1 | ×1.5 | ×2 | 음수 키 수 ×1 / ×1.5 / ×2 | KF 최대 쌍 여유 ×1 |
|--:|:--|:--|--:|:--|:--|:--|:--|--:|
| 11 | (4,4) | K-good | 66 | 0.241 (7) | 0.138 (7) | 0.0801 (7) | 0 / 0 / 0 | 8e-06 |
| 11 | (4,4) | K-median | 66 | 0.104 (7) | 0.0462 (7) | 0.0212 (7) | 0 / 0 / 0 | 7.4e-06 |
| 13 | (4,4) | K-good | 80.5 | 0.174 (5) | 0.0939 (5) | 0.0512 (2) | 0 / 0 / 0 | 9.9e-06 |
| 13 | (4,4) | K-median | 80.5 | 0.0624 (2) | 0.0249 (2) | 0.0103 (2) | 0 / 0 / 0 | 9.3e-06 |
| 13 | (4,4) | K-good | 243 | 0.0158 (2) | 0.00512 (2) | 0.00179 (2) | 0 / 0 / 0 | 1.8e-06 |
| 13 | (4,4) | K-median | 243 | 0.00208 (2) | 0.000423 (2) | 9.44e-05 (2) | 0 / 0 / 0 | 8.1e-07 |
| 17 | (4,4) | K-good | 201 | 0.0167 (15) | 0.00497 (15) | 0.00158 (15) | 0 / 0 / 0 | 4.6e-06 |
| 17 | (4,4) | K-median | 201 | 0.00199 (15) | 0.000371 (15) | 7.72e-05 (15) | 0 / 0 / 0 | 4.5e-07 |
| 17 | (4,4) | K-good | 606 | 9.06e-05 (15) | – | – | 0 / – / – | 3.2e-07 |
| 17 | (4,4) | K-median | 606 | 1.97e-06 (15) | – | – | 0 / – / – | 1.4e-07 |
| 17 | (5,5) | K-good | 201 | 0.0334 (12) | 0.00956 (12) | 0.00291 (12) | 0 / 0 / 0 | 4.9e-07 |
| 17 | (5,5) | K-median | 201 | 0.00481 (12) | 0.000791 (12) | 0.000141 (12) | 0 / 0 / 0 | 3.9e-07 |
| 19 | (4,4) | K-good | 316.25 | 0.00216 (17) | 0.000439 (17) | 9.93e-05 (17) | 0 / 0 / 0 | 1.9e-06 |
| 19 | (4,4) | K-median | 316.25 | 6.82e-05 (17) | 8.87e-06 (17) | 1.51e-06 (17) | 0 / 0 / 0 | 8.4e-07 |
| 19 | (4,4) | K-good | 955 | 2.1e-06 (17) | – | – | 0 / – / – | 4.5e-08 |
| 19 | (4,4) | K-median | 955 | -4.85e-05 (11) | – | – | 2 / – / – | 3.3e-08 |
| 19 | (5,5) | K-good | 316.25 | 0.00398 (17) | 0.000704 (17) | 0.000137 (17) | 0 / 0 / 0 | 2.4e-06 |
| 19 | (5,5) | K-median | 316.25 | 0.000233 (17) | 1.86e-05 (17) | -0.000154 (3) | 0 / 0 / 6 | 1e-06 |
| 23 | (4,4) | K-good | 353.6 | 0.000859 (13) | -0.0014 (13) | – | 0 / 6 / – | 4.4e-07 |
| 23 | (4,4) | K-median | 353.6 | -0.00195 (13) | -0.000996 (13) | – | 6 / 6 / – | 4.4e-07 |
| 23 | (5,5) | K-good | 353.6 | 0.00171 (21) | 0.00026 (2) | 4.32e-05 (2) | 0 / 0 / 0 | 1.4e-06 |
| 23 | (5,5) | K-median | 353.6 | 0.000122 (2) | 6.98e-06 (2) | -5.58e-05 (2) | 0 / 0 / 10 | 6.3e-08 |
| 11 (납품 dmsim) | (4,4) | K-median | 측정 | 0.103 (7) | 0.0455 (7) | 0.0205 (7) | 0 / 0 / 0 | 6.3e-06 |

## 표 P. 고정 N 캠페인 (모든 키), 예산, 판정

| 설계 | 모드 | N (1,024 격자) | 2의 거듭제곱 N | P(성공) ×1 / ×1.5 / ×2 | H4 한도 N (c≥1.28 / c≥1.5) | cap PRE/A/B (s) | 묶는 c* (ms) | R5 기준 s (job당) / 비관 s (PUB당) | 판정 H4 | 판정 c*≥1.5 | 사유 |
|:--|:--|--:|--:|:--|:--|:--|--:|:--|:--|:--|:--|
| r11_m44_K-good_B66 | 선택 | 2,048 | 2,048 | 1 / 1 / 0.1231 | 31,744 (13,312 / 10,240) | 35/171/263 | 1.831 | 25.2 / 178.8 | 가능 | 가능 | ok |
| r11_m44_K-median_B66 | 선택 | 5,120 | 8,192 | 1 / 0.8981 / 3.496e-25 | 31,744 (13,312 / 10,240) | 35/137/297 | 1.831 | 39.6 / 207.6 | 가능 | 가능 | ok |
| r11_delivered_K-median | 선택 | 6,144 | 8,192 | 1 / 0.9867 / 6.566e-23 | 31,744 (13,312 / 10,240) | 35/131/303 | 1.831 | 44.4 / 217.3 | 가능 | 가능 | ok |
| r13_m44_K-good_B243 | bracket_only | (81,920, 98,304] | – | 한도에서 ×1.5 8.14e-12, ×1 1 | 21,504 (11,264 / 9,216) | – | – | – | 불가 | 불가 | N needed in (81920, 98304] > H4 limit 21504 |
| r13_m44_K-median_B243 | infeasible_nonpositive_growth | inf | – |  | 21,504 (11,264 / 9,216) | – | – | – | 불가 | 불가 | x1.5: weakest pair test has non-positive expected growth on the registered theta grid (no N certifies the weakest key) |
| r13_m44_K-good_B80.5 | 선택 | 2,048 | 2,048 | 1 / 0.9418 / 1.956e-10 | 26,624 (11,264 / 9,216) | 35/158/276 | 1.831 | 26.7 / 191.7 | 가능 | 가능 | ok |
| r13_m44_K-median_B80.5 | 선택 | 12,288 | 16,384 | 1 / 0.9555 / 3.358e-23 | 26,624 (11,264 / 9,216) | 35/105/330 | 1.221 | 81.7 / 301.9 | 가능 | 불가 | ok |
| r17_m44_K-good_B201 | bracket_only | (98,304, 131,072] | – | 한도에서 ×1.5 1.05e-13, ×1 1 | 17,408 (8,192 / 7,168) | – | – | – | 불가 | 불가 | N needed in (98304, 131072] > H4 limit 17408 |
| r17_m44_K-median_B201 | infeasible_nonpositive_growth | inf | – |  | 17,408 (8,192 / 7,168) | – | – | – | 불가 | 불가 | x1.5: weakest pair test has non-positive expected growth on the registered theta grid (no N certifies the weakest key) |
| r17_m44_K-good_B606 | nominal_only | – | – | 한도에서 ×1 0 | 12,288 (8,192 / 7,168) | – | – | – | 불가 | 불가 | P(SUCCESS | x1) = 0 at the H4 limit N = 12288 |
| r17_m44_K-median_B606 | nominal_only | – | – | 한도에서 ×1 0 | 12,288 (8,192 / 7,168) | – | – | – | 불가 | 불가 | P(SUCCESS | x1) = 0 at the H4 limit N = 12288 |
| r17_m55_K-good_B201 | bracket_only | (65,536, 81,920] | – | 한도에서 ×1.5 0, ×1 1 | 16,384 (8,192 / 7,168) | – | – | – | 불가 | 불가 | N needed in (65536, 81920] > H4 limit 16384 |
| r17_m55_K-median_B201 | infeasible_nonpositive_growth | inf | – |  | 16,384 (8,192 / 7,168) | – | – | – | 불가 | 불가 | x1.5: weakest pair test has non-positive expected growth on the registered theta grid (no N certifies the weakest key) |
| r19_m44_K-good_B316.25 | infeasible_nonpositive_growth | inf | – |  | 14,336 (7,168 / 6,144) | – | – | – | 불가 | 불가 | x1.5: weakest pair test has non-positive expected growth on the registered theta grid (no N certifies the weakest key) |
| r19_m44_K-median_B316.25 | infeasible_nonpositive_growth | inf | – |  | 14,336 (7,168 / 6,144) | – | – | – | 불가 | 불가 | x1.5: weakest pair test has non-positive expected growth on the registered theta grid (no N certifies the weakest key) |
| r19_m44_K-good_B955 | nominal_only | – | – | 한도에서 ×1 0 | 9,216 (7,168 / 6,144) | – | – | – | 불가 | 불가 | P(SUCCESS | x1) = 0 at the H4 limit N = 9216 |
| r19_m44_K-median_B955 | nominal_only | – | – | 한도에서 ×1 0 | 9,216 (7,168 / 6,144) | – | – | – | 불가 | 불가 | P(SUCCESS | x1) = 0 at the H4 limit N = 9216; class (ii) margin <= 0 |
| r19_m55_K-good_B316.25 | infeasible_nonpositive_growth | inf | – |  | 12,288 (7,168 / 6,144) | – | – | – | 불가 | 불가 | x1.5: weakest pair test has non-positive expected growth on the registered theta grid (no N certifies the weakest key) |
| r19_m55_K-median_B316.25 | infeasible_nonpositive_growth | inf | – |  | 12,288 (7,168 / 6,144) | – | – | – | 불가 | 불가 | x1.5: weakest pair test has non-positive expected growth on the registered theta grid (no N certifies the weakest key) |
| r23_m44_K-good_B353.6 | infeasible_nonpositive_growth | inf | – |  | 10,240 (5,120 / 4,096) | – | – | – | 불가 | 불가 | x1.5: weakest pair test has non-positive expected growth on the registered theta grid (no N certifies the weakest key); class (ii) margin <= 0 |
| r23_m44_K-median_B353.6 | infeasible_nonpositive_growth | inf | – |  | 10,240 (5,120 / 4,096) | – | – | – | 불가 | 불가 | x1.5: weakest pair test has non-positive expected growth on the registered theta grid (no N certifies the weakest key); class (ii) margin <= 0 |
| r23_m55_K-good_B353.6 | infeasible_nonpositive_growth | inf | – |  | 9,216 (5,120 / 4,096) | – | – | – | 불가 | 불가 | x1.5: weakest pair test has non-positive expected growth on the registered theta grid (no N certifies the weakest key) |
| r23_m55_K-median_B353.6 | infeasible_nonpositive_growth | inf | – |  | 9,216 (5,120 / 4,096) | – | – | – | 불가 | 불가 | x1.5: weakest pair test has non-positive expected growth on the registered theta grid (no N certifies the weakest key) |

best_at_B_opt: {'r11|K-good': 'r11_m44_K-good_B66', 'r11|K-median': 'r11_m44_K-median_B66', 'r13|K-good': 'r13_m44_K-good_B80.5', 'r13|K-median': 'r13_m44_K-median_B80.5', 'r17|K-good': 'r17_m44_K-good_B201', 'r17|K-median': 'r17_m44_K-median_B201', 'r19|K-good': 'r19_m44_K-good_B316.25', 'r19|K-median': 'r19_m44_K-median_B316.25', 'r23|K-good': 'r23_m44_K-good_B353.6', 'r23|K-median': 'r23_m44_K-median_B353.6'}
