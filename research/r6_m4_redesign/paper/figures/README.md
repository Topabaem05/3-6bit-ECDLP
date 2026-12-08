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
| `fig8_reeval` | re-evaluation of public small-key claims (follow-up F1, part F-A) and Defect A2 reconciliation: (a) pass rates of each claim's own success criterion without key information, against our per-claim standard and the rule-S bound, with archived 200-rep vs matched 20,000-rep Aoki reconciliation; (b) permutation p-values of tests for key information in the public data | r8_followup verification_f1, verification_f1b (verifiers), reeval_{tippeconnic,lelli,teygu,geoalpine} (producers), reconcile_f1b_geoalpine (A2) |
| `fig9_kfgap` | key-free dependence stress of the frozen campaign v4 rev 1: (a) common-mode copy, (b) constructed record map, (c) noise on target circuits only; gate options incl. KF-G (baseline gate set adopted in v4.1--v4.4) and the frame check (not adopted) | kf_gap mitigation m3_combine, kf_gap check (c1, c3), v_proof2 (campaign bound) |
| `fig10_stress_v41` | key-free stress families under the frozen v4 rev 1 rules and under campaign v4.1 (KF-G and random Job B order): share of campaigns with a reported false certification per stress point, Wilson 95 % intervals, rule S alone as grey ticks; (a) same map on every PUB, (b) slot-bound noise, (c) target-only positive control | w13_campaign_v4_1 protocol results (stress; producer), v_eval4 results (H8 totals, caption note only) |
| `fig11_budget` | hard QPU budget per allowed path: cap sums of v4.1 (pre-job outside and counted) and of frozen campaign v4.4 (probes, 7-PUB PRE, Job A, Job B inside 480 s under uniform shots and `qiskit-ibm-runtime >= 0.52.0`), 480 s and 600 s lines | v_eval4_parts H4 results, w18_campaign_v4_4 campaign_v4_4.json |
| `fig12_v43_robustness` | (a) R10 4-axis `JointBranchDM` MC (10,000 campaigns/regime) comparing frozen v4.3.2 vs frozen v4.4 across Screened Good H9s, Typical H8, and Adverse (0 false certs, 0 R3-MG alerts); (b) top: R9 non-tautological benchmarks plus R10 qutrit `|2>` leakage at `p_leak = 3e-3`; bottom: localized `e01 >= 0.45` fault closure (`31/10,000` -> `0/10,000` in 4-axis MC, `103,910` old order guard / `101,625` raw -> `0/360,000` in stress) | r9_robustness results, r10_physics_closure joint_mc/results.json, qutrit_leakage/results.json, w18_campaign_v4_4 guards_calibration_v44.json |

## Privacy rules applied

- No file-ID -> key mapping is read or written. Verifier rows that carry file IDs are only
  aggregated, or plotted after sorting by value without labels (fig6).
- Per-key tables registered in file-ID order (`p_by_key` in w7 outputs, per-file durations)
  are never read.
- KAT keys appear only as a sorted pair.

## Not made / limitations

- No figure shows the end-to-end M4H results of campaign v4 rev 1 or v4.1; they are in Tables
  `tab:m4hres`, `tab:vfourone` (hardware.tex) and `tab:m4hnum` (appendix), filled from the gated
  `\MfourH...` and `\vfo...` macros. Fig. 10 shows the producer's stress simulation of v4.1 (not the
  verifier's); Fig. 11 compares v4.1 H4 with frozen v4.4 caps (`w18_campaign_v4_4/campaign_v4_4.json`);
  Fig. 12 shows R10 4-axis MC, qutrit `|2>` leakage, R9 non-tautological benchmarks, and localized
  `e01 >= 0.45` closure for v4.3.2 vs frozen v4.4.
- Fig. 3 and Fig. 5a use the first-iteration H-direct circuits; the table-keyed compilation of
  M4H reproduces their gate lists (producer w8_hdirect), but the end-to-end v4 procedure (KAT
  gate, KF, canaries) is not drawn.
- Fig. 8 re-analyses public data and code of other groups (their code was read as text and never
  executed); statements are facts about the published material. Fig. 9 noise families are
  assumptions, some constructed to defeat the gates.
- Fig. 2b and the break-even crossings use rule R (W4); they were not recomputed under rule S.
- Fig. 3 power is in-sample (statistic and visibilities fitted to the same simulated laws).
- Fig. 5a fixed-N rows simulate targets only (no KAT gate); registered per-job
  max_execution_time caps (which can exceed 480 s) are not drawn.

## Acknowledgment

The figure library, figure scripts, number macros and the underlying computations and analysis
were produced with AI agents (Claude Opus 5.5 through v0.4; Antigravity / Gemini 4 from the
2026-12-08 handoff for v0.5--v0.5.1; Wave 1--3 cross-model Claude Sonnet, Codex, and Gemini for
R10, A2, v4.4, V-eval9, and v0.6) under the author's direction.
The rule-S theorem (`w6_rigorous/THEOREM.md`) and campaign theory supplements (`THEOREM_v4_2.md`,
`THEOREM_v4_3.md`, `THEOREM_v4_3_1.md`, `THEOREM_v4_3_2.md`, `THEOREM_v4_4.md`) have not been
reviewed by a human expert.
