# rule_s.py — API for other agents (R6 / W6a)

Import (never copy or edit the file):

```python
import sys
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w6_rigorous")
import rule_s as S
rs = S.RuleS(design="L-direct/T5/(4,4)")     # loads the FROZEN prereg_rule_s.json; design selects visibilities
```

Run scripts with `/Users/topamini/code/양자연구/.venv/bin/python -I <script>`. Dependencies: numpy, scipy, W2 `decoder.py`
(only `ideal_joint` is used). Statement and proofs: `THEOREM.md`. Check the frozen rule with
`shasum -a 256 prereg_rule_s.json` against `prereg_rule_s.sha256` before use.

## Data conventions

- Cell index `x = 16*u + v` for (m_a, m_b) = (4, 4); count vectors have 256 entries (or shape (16, 16) = [u, v]).
- Record convention: `ca[i]` -> record bit i, `cb[i]` -> record bit 4+i; u = Σ ca[i] 2^i, v = Σ cb[i] 2^i.
  Convert 256-record counts with W2 `D.records_to_uv(P256, 4, 4)`; qiskit per-shot strings must be joined PER SHOT.
- Split: shot index t (0-based, in acquisition order) goes to D0 iff `t % den < num` (`rs.split_num`, `rs.split_den`).
  With the frozen rule see `prereg_rule_s.json` → `rule.independence.split`. If num = 0, D0 is empty.
  The analyst needs either per-shot cells (preferred: `rs.decide_cells`) or the three count tables (full, D0, D1).

## Decision functions (blind: counts only)

| call | input | output |
|:--|:--|:--|
| `rs.decide_cells(cells)` | per-shot cells in shot order (int array) | dict for one table (below) |
| `rs.decide(full, d0, d1)` | three count vectors (256,) with full = d0 + d1 and the pre-registered split sizes | dict |
| `rs.decide_batch(full, d0, d1)` | arrays (T, 256) | dict of arrays (vectorised) |
| `rs.counts_from_cells(cells)` | per-shot cells | (full, d0, d1) |
| `rs.pair_log_e(full)` | (T, 256) | (T, 10, 10) log E_ji, [:, j-1, i-1]; diagonal nan |
| `rs.log_e_indep(d0, d1)` | (T, 256) each | (T,) log E_I |
| `rs.pair_log_e_sequential(cells, j)` | per-shot cells, candidate key j | (n, 9) running log E_{j,i} after every shot (anytime reporting) |
| `rs.first_crossing(cells, j)` | per-shot cells, key j | first shot count at which all 9 pair tests of j have crossed log(1/α1) (inf if never) |

Single-table dict (`decide`): `d_hat` (argmax_j min_i log E_ji, reported even if not certified), `certified`,
`cert_key` (0 if none), `n_pass` (number of keys whose 9 pair tests all reject), `passes`, `log_EI`, `indep_reject`,
`pair_margin` = min_i log E_{d_hat,i} − log(1/α1), `indep_margin` = log E_I − log(1/α2), `pair_log_e` (all 90
ordered pairs, key "j,i"), `thresholds`, `N`, `n0`, `n1`.
Batch dict adds `pair_min_log_e` (T, 10) and the same fields as arrays.

Certification rule: key j is certified iff all 9 tests (j, i) reject, no other key passes, and the independence test
rejects. The guarantee (THEOREM.md §4): per key, P(false certification) ≤ α2 = 1e-7 for i.i.d. product laws and
≤ 9 α1 = 9e-7 for laws whose true key is a weak f-maximizer (report `rs.margins(Q, d)` for every simulated law).

## Rules for users

1. Fix N (and the split) BEFORE the target data. N may be chosen from KAT data (other circuits) by a pre-registered
   table (see RESULTS.md §7 / `out/s7_recommend.json`). Do not add target shots after looking at the target data and
   re-test the independence part (not covered). The pair tests alone are anytime-valid.
2. Do not change any parameter of the frozen rule after seeing data. A different α is a different rule (re-register).
3. Job C replicate: diagnostic only (default), or the valid combination of THEOREM.md §5 (concatenate the pair
   e-processes; multiply per-batch independence e-values). Never re-test C separately at the full α as a second chance.
4. The a/b register swap gives exactly the law of d⁻¹ (undetectable by any test): always run the KATs (k ∉ {1, 10}).
5. Report the class-(ii) margin `rs.margins(Q, d)` for every simulated law used to justify a design; a negative margin
   means the rule would converge to a wrong key for that law.

## Simulation helpers (use the true law ONLY to sample)

- `S.sample_split(Q, N, T, rng, num, den)` -> (full, d0, d1): D0 ~ Mult(n0, Q), D1 ~ Mult(n1, Q) independent
  (equivalent to an i.i.d. shot sequence split by index).
- `rs.margins(Q, d)` -> (min_j E_Q[f_d − f_j], argmin j); `rs.growth(Q, d)` -> per-shot log-growth of the weakest
  true-key pair test (no mixture-weight penalty).
- `S.wilson(k, n)` -> two-sided 95 % Wilson interval. `S.file_sha256(path)`, `S.canonical_sha256(obj)`.

## Building blocks (for alternative pre-registrations)

- `S.ideal_models(ma, mb)`, `S.vis_models(Va, Vb, ma, mb)` (per-stage visibility model, V = 1 gives the ideal law),
  `S.family_matrix(stat)`, `S.theta_grid(spec)`.
- `S.RuleS(prereg_dict_or_path, design=...)` accepts any rule dict with keys `alpha1, alpha2, statistic, theta_grid,
  independence` (see `prereg_rule_s.json` for the schema; `s2_prereg.py` lists all candidate dicts that were compared).
