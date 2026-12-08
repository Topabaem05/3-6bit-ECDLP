# Aoki rule-S reconciliation

## Finding

The archived comparison is 51/200 = 25.5% versus 73/200 = 36.5% for wrong-key certification under N4, epsilon 0.20, N=512. These are independent 200-replicate simulations, not matched trials. Per-run binomial SEs are 3.08 and 3.40 percentage points; two-sample SE is 4.59 pp (z=2.40, two-sided normal p=0.0166).

Both implementations include d_true=6 in the candidate set; certified_other counts certifications of keys other than 6. The 11-point difference is not a numerator-definition or d_true-exclusion effect. Newton versus bisection profile fitting and separate versus shared RNG split streams create small implementation-level discordance, but matched same-data trials show those do not explain a systematic 11-point shift. The practical root cause is comparing two short, independent Monte Carlo streams; the exact random streams and 200-sample variation account for the observed discrepancy.

## Matched 20,000-replicate results

| Law | epsilon | Producer wrong-key | Verifier wrong-key | Producer 95% Wilson | Verifier 95% Wilson | Agreement | Paired z |
|---|---:|---:|---:|---:|---:|---:|---:|
| N4 | 0.05 | 0.000% | 0.000% | [0.000, 0.019]% | [0.000, 0.019]% | 100.000% | 0.000 |
| N4 | 0.10 | 0.000% | 0.000% | [0.000, 0.019]% | [0.000, 0.019]% | 100.000% | 0.000 |
| N4 | 0.20 | 30.675% | 30.690% | [30.040, 31.318]% | [30.055, 31.333]% | 98.805% | 0.194 |
| N5 | 0.20 | 0.000% | 0.000% | [0.000, 0.019]% | [0.000, 0.019]% | 98.775% | 0.000 |

Rate estimates use the producer and verifier candidate laws with their documented correct argument order. At N4, ε=0.20, each engine certified a wrong key at about 30.7%; the difference was 0.015 percentage points (marginal z-test p≈0.974; paired McNemar z=0.194, p≈0.846). N5 ε=0.20 certified the true key at about 25.6% and produced no wrong-key certification in either engine.

Function-by-function source hashes and reviewed differences are included in `results.json`.
