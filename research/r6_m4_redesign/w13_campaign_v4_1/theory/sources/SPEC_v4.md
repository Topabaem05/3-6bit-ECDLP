# R6 — campaign v4 / milestone M4H: shared specification (read with SPEC.md and MILESTONE_H.md)

Added 2026-12-07 by the orchestrator. SPEC.md §1–§9 stay in force; this file adds the v4 contracts. All numbers are simulation-only
under the assumed noise model. Nothing is submitted to IBM; no credentials.

## 1. Design (auto-approved decisions H-D1..H-D5 in MILESTONE_H.md)

- Primary: H-direct / T5 / (4,4). a-stages: W1c R-variant blocks (SPEC §8), exact on reachable-domain columns; b-stages: W1a L-direct
  full-domain blocks. The existing W4/W5 H-direct circuits select blocks "by constant point" from a library carrying [k]G names; v4 must
  instead use a coordinate-only, permutation-table-keyed compiler (reuse w6_ldirect/compile_strict.py and s0_build_lib.py patterns; the
  a-stage tables depend only on G, the b-stage tables only on Q). The compiled ops must equal the verified W4/W5 H-direct ops (or be
  re-verified block by block if they differ).
- Fallback (optional, report-only unless primary fails): L-direct / T5 / (4,4) fixed N.
- Key-free control circuit KF: same template, layout, schedule and timing as an H-direct target, but every oracle block replaced by a
  timing-matched identity (same CZ count and depth if feasible, e.g. CZ pairs on the same edges, or the closest identity with matched
  duration). Its ideal law is a product law (u, v independent). Purpose: hardware check for key-free u–v dependence (rule S class (i)).

## 2. Registration (frozen before any target data)

- prereg v3 = v2 + explicit D0 tie rule: when several keys tie in the D0 profile fit within relative 1e-9 of the best log-likelihood,
  choose the smallest key. Implemented in a new rule_s_v3.py (no absolute paths; imports passed by argument or relative), pinned by sha256.
- campaign_v4.json: job list, shot counts, gate rules, outcome table, max_execution_time per job, all constants used by decision code,
  and sha256 of every code/data file the decision path reads (rule_s_v3.py, decoder.py or its minimal analyst copy, prereg v3, analyst
  module, circuits, CALA/CALB, KF). Decision code reads constants from campaign_v4.json and verifies hashes at load.
- No file-to-key linkage in any analyst-visible or public file: per-key tables sorted by key or aggregated; never iterate targets in
  file-ID order when writing public outputs. Sealed map only in a referee directory. Provide an automated leak scanner.

## 3. Protocol skeleton (fixed N; agents may refine but must keep these properties)

- Job A (gate): KAT k=2 and k=3 (file IDs random) × 8,192 each, CALA and CALB × 8,192 each, KF × 8,192.
  Gate: STOP on canary failure, SWAP_ALARM, PIPELINE_ERROR, KF certification, or KF independence e-value ≥ 1/α2; STOP unless both KATs PASS.
- Job B: 10 targets × 8,192, KAT replicas × 8,192, CALA/CALB × 2,048 (KF replica optional). Invalidation: replica KAT wrong key or canary
  failure. Outcomes for the referee: CERTIFIED_CORRECT / FALSE_CERTIFICATION / NOT_CERTIFIED per target; campaign success = all 10
  CERTIFIED_CORRECT and n_false = 0 and no invalidation; any false certification = failure.
- Optional post-STOP branch only if Job A STOPs for KAT NOT_CERTIFIED without alarms: a second gate/target attempt at a larger fixed N chosen
  by a pre-registered rule from KAT data only (no target data were analysed, so no α split is needed for targets; if any target data were
  analysed, an α split is mandatory). Must fit the hard budget (§4).
- Probes are optional. If used, they may only lower caps, never raise them.

## 4. Budget (hard)

- QPU model R5 (SPEC §6): usage = sub-jobs × overhead + Σ shots × (rep_delay + duration); base 2 s / 250 µs, pessimistic 5 s / 500 µs,
  H-direct duration 42.7 µs base / 86.2 µs pessimistic (W7 s5_hdirect), CAL 10 / 29 µs.
- max_execution_time per job such that, on EVERY allowed path, the sum of the caps of all jobs is ≤ 480 s. Expected costs under base and
  pessimistic per-PUB models must also be ≤ the caps (so the caps do not cut normal runs). Report per-shot break-even costs.

## 5. Statistics

- Rule S v3 with α1 = α2 = 1e-7 for every certification decision on targets, KATs and KF. Per-key bound must stay ≤ 1e-6 for the whole
  v4 protocol (union over attempts if targets are analysed more than once). KF decision: "KF certifies some key" or "KF independence test
  rejects" → STOP; justify validity (KF only blocks).
- N is fixed before target data; the split is the PubResult BitArray row index t mod 8 < 2 (row order kept); an order guard only blocks.

## 6. Verification rules

- Every builder writes Korean RESULTS.md + results.json + reproduction commands in its own directory and never edits other tracks.
- Verifiers write their own code; they may import producer code only for comparison. Sealed files: verifiers may open them only for the
  final referee comparison and must not copy mappings into reports (refer to IDs only by role, or report aggregated results).
- Do not print or store file-ID→key mappings in any non-sealed file (reports, logs, results.json, scripts).
