# Paper figures (R6 / M4 redesign, E(F_7), r = 11)

All figures show **simulation-only** results: exact density-matrix laws (dmsim; Aer for the
cross-check) under an **assumed** Heron-r2-like noise model (no crosstalk, leakage, coherent
errors or drift). Nothing was run on quantum hardware. The circuits are hardware benchmarks,
not cryptanalysis: building the oracle enumerates the 11-point group. Each PNG/PDF carries this
caveat in a footer line.

Style conventions after figures4papers (Chen Liu), CC BY-NC 4.0
(https://github.com/ChenLiu-1996/figures4papers; skill notes in
`third_party/figures4papers_skill`, commit daa2833f). The helpers in `../figlib.py` are an
independent implementation of the documented API; no upstream script was copied.

## Build

```
paper/scripts/build_all.sh            # numbers.tex + all figures + checks
M4H_MODE=off paper/scripts/build_all.sh
```

`build_all.sh` runs `make_numbers.py`, every `figures/scripts/fig*.py`, then
`scripts/check_outputs.py` (outputs exist, evidence sha256 unchanged, no file-ID tokens,
no Type 3 fonts). Python: `.venv/bin/python -I`, backend Agg. Output: PNG at 300 dpi and PDF
(TrueType fonts, Arial). `manifest.json` records, per figure: script and its sha256, outputs
with sha256, every evidence file with sha256 and the key paths actually read, and a caption
draft.

## Colour semantics

| colour | meaning |
|:--|:--|
| blue (`#0F4D92`) | judged design L-direct; certification rule S |
| green (`#8BCF8B`, lines `#3F8F45`) | improvement variant H-direct (fewer CZ, recommended for hardware) |
| red / pink (`#B64342`, `#E9A6A1`) | baselines: original package circuit, rule R, L-conj; regions where a guarantee fails |
| neutral grey (`#CFCECE`, hatched) | L-merged (structure-exposing, key readable from the circuit); guides |

## Figures

| file | content | evidence (all read-only) |
|:--|:--|:--|
| `fig1_concept` | (a) semiclassical QPE dynamic circuit; (b) blind certification pipeline | w4 s5_breakeven (m_a, m_b), w6_ldirect results (targets, sorted KAT keys), w6_rigorous results (alpha, split, bound) |
| `fig2_resources` | (a) CZ per key circuit by design; (b) rule-R break-even of padded H-direct | r1 out_s5_resources, w4 results, w4 s5_breakeven, SPEC (package key) |
| `fig3_power` | rule-S P(cert) vs N, L-direct and H-direct, K-median and K-layered | w6_rigorous s5_power, w7 s3_oc (N_T shares), v_eval2 e6_D, MILESTONE (D), MILESTONE_H (H-D1) |
| `fig4_margins` | class-(ii) margin vs degradation factor, frozen statistic vs SPEC g (normalised) and frozen raw | w6_rigorous s5b_margins |
| `fig5_campaign` | (a) P(all 10 certified) per scenario; (b) modelled QPU seconds of campaign paths vs 480 s | w7 s3_oc, s5_hdirect, s2_budget, MILESTONE (E), MILESTONE_H |
| `fig6_agreement` | independent Aer vs dmsim: abs(Delta P_cert) vs N and Delta eta vs eta* | v_eval2 e9_G, w7 s3_oc (campaign N), MILESTONE (G) |
| `fig7_nulls` | null tests: max log E_I and max wrong-key pair log E vs threshold | v_eval2 e8_F, w6_rigorous s6_nulls_N{5120,16384,32768} |

## Privacy rules applied

- No file-ID -> key mapping is read or written. Verifier rows that carry file IDs are only
  aggregated, or plotted after sorting by value without labels (fig6).
- Per-key tables registered in file-ID order (`p_by_key` in w7 outputs, per-file durations)
  are never read.
- KAT keys appear only as a sorted pair.

## Not made / limitations

- End-to-end H-direct campaign with a KAT gate, the key-free control circuit (KF) and all
  milestone-M4H results: **pending M4H** (running in parallel; placeholders only, see
  `../numbers.tex` macros `\MfourH...`).
- Fig. 2b and the break-even crossings use rule R (W4); they were not recomputed under rule S.
- Fig. 3 power is in-sample (statistic and visibilities fitted to the same simulated laws).
- Fig. 5a fixed-N rows simulate targets only (no KAT gate); registered per-job
  max_execution_time caps (which can exceed 480 s) are not drawn.

## Acknowledgment

The figure library, figure scripts, number macros and the underlying computations and analysis
were produced with AI agents (Claude) under the author's direction. The rule-S theorem
(`w6_rigorous/THEOREM.md`) has not been reviewed by a human expert.
