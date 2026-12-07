# R6 — M4 redesign: shared specification (all agents read this first)

Goal: design an E(F_7) Shor-ECDLP dynamic circuit (r = 11) that an IBM Heron r2 device (ibm_kingston-like) could plausibly run so that a
**blind, certified** key recovery succeeds within the Open Plan budget (600 QPU-seconds per rolling 28 days), and quantify honestly
where the break-even lies. Nothing is submitted to IBM. All hardware numbers are assumptions taken from public data (see §6).

Background (verified in tracks R1–R5, see `../r1_qasm_audit/RESULTS.md`, `../r2_decoder_model/RESULTS.md`, `../r3_oracle_resources/RESULTS.md`):
- Curve y² = x³ + 2x + 6 over F_7, #E = r = 11 (prime), G = (1,3). Multiples kG: 1:(1,3) 2:(2,2) 3:(5,1) 4:(3,5) 5:(4,1) 6:(4,6) 7:(3,2) 8:(5,6) 9:(2,5) 10:(1,4).
  The package key is d* = 7, Q = (3,2). For the campaign we need circuits for all keys d = 1..10 (Q = [d]G).
- Package circuit: 5 physical qubits, 8 stages (m_a = m_b = 4), 2,412 CZ, 2Q depth 2,317, ~225–334 µs. Its oracles are correct but under
  Heron-r2-class noise it cannot reach τ_cert within 8,192 shots/key (η ≤ 0.0144). Break-even for that file: e2 ≤ 2e-4 at T1/T2 = 300/200 µs.
  A hypothetical 145-CZ circuit would be feasible (16–276 shots). The break-even CZ count in between is **unknown — R6 must find it**.
- Lexicographic labels ("L"): O → 0, points sorted by (x, y) → 1..10: P1=(1,3) P2=(1,4) P3=(2,2) P4=(2,5) P5=(3,2) P6=(3,5) P7=(4,1) P8=(4,6) P9=(5,1) P10=(5,6).
  Labels 11..15 are unused ("don't care"); any completion (permutation of the unused labels) is allowed per stage because they are never populated.
- Semiclassical QPE (one recycled control qubit): register a uses m_a stages with constants [2^(m_a-1)]G, …, [2]G, [1]G (in that order),
  register b uses m_b stages with constants [2^(m_b-1)]Q, …, [1]Q. Stage s of a register: H on control, controlled translation,
  phase corrections rz(-π/2^(s-t)) on the control for every earlier bit t of the SAME register that was 1, H, measure, conditional X reset.
  The record maps to integers LSB-first: u = Σ ca[i]·2^i, v = Σ cb[i]·2^i (R1-verified convention; the package QASM shows the exact pattern).
- Ideal outcome distribution (M_a = 2^m_a, M_b = 2^m_b): P(u,v|d) = (1/r) Σ_k F_{M_a}(k/r − u/M_a) · F_{M_b}(k d/r − v/M_b),
  F_M(x) = (sin(πMx) / (M sin(πx)))². The single-register marginals are independent of d (proved in R2); only the joint (u,v) carries d.

## 1. Compilation policies (d-agnostic rules)

The compiler may use only public data: the curve, G, Q and points derived from them by EC arithmetic (e.g. [2^j]G, [2^j]Q).
**It must never compute or use d = log_G(Q)**, never compare candidates with [d]G == Q, and the decoder never sees Q.
Three policies are compared; every result must say which policy it belongs to.

- **L-direct**: each stage is the controlled translation c-π_C in lexicographic labels, synthesized directly (completion free per stage).
- **L-conj**: each stage is self-contained: c-π_C = (I⊗σ_C⁻¹) · c-B · (I⊗σ_C), where σ_C relabels points by their discrete log
  **with respect to the stage's own public constant C** (enumerate multiples of C) — or any other relabeling computed only from C —
  and B is a fixed cheap-to-control permutation (e.g. +1 mod 11 on 4-bit labels, or any 11-cycle conjugate that is cheap to control).
  Each stage block, taken alone, needs only C.
- **L-merged** (structure-exposing): consecutive uncontrolled relabelings are merged across stages ("frames", §2). E.g. a-stages in the
  log_G frame become controlled "+2^j mod 11"; one transition block σ_Q∘σ_G⁻¹ precedes the b-stages. The compiler still never computes d,
  **but the transition block equals "multiply labels by d⁻¹ mod 11", so d is readable from the circuit**. This is the Smolin–Smith–Vargo
  "compiled Shor" class: report it only as a structure-exposing lower bound with that disclosure, never as a cryptanalytic demonstration.

Note for every policy: building any lookup oracle needs a classical enumeration of the 11-element group, which at this size is as much
work as solving the DLP classically. All R6 circuits are hardware benchmarks of coherent dynamic-circuit execution, not cryptanalysis.

## 2. Frames (how stage blocks are verified)

A stage block acts on 5 qubits: 1 control + 4 register qubits. The register is interpreted in a frame: `frame_in` / `frame_out` are lists of
16 ints, `frame[f] = lexicographic label represented by register basis state f`. The block must satisfy, for every f with frame_in[f] ≤ 10:
  |c⟩|f⟩ → e^{iφ} |c⟩|f'⟩,   f' = frame_out⁻¹( π_C^c( frame_in[f] ) ),  π_C(ℓ) = label(P_ℓ + C), π_C^0 = identity,
with ONE global phase φ for all 32 basis states (relative phases are forbidden because the register is in superposition).
For f with frame_in[f] ≥ 11 the block may permute those states among themselves (completion), still with the same global phase,
and must not mix them with used labels. L-direct and L-conj use frame_in = frame_out = identity (lexicographic). The first stage's
frame_in must map register state 0 to label 0 (O), because the register starts in |0000⟩.

## 3. File formats

Stage block JSON (one file per block, or a list in one file):
```
{"policy": "L-direct|L-conj|L-merged", "key_d": <int or null if key-independent>, "stage": "a0|a1|...|b0|...",
 "constant": {"name": "[8]G", "point": [5,6]}, "layout": "T5|path5", "control": <local qubit>,
 "register_qubits": [q_bit0, q_bit1, q_bit2, q_bit3], "frame_in": [16 ints], "frame_out": [16 ints],
 "ops": [["rz", q, theta], ["sx", q], ["x", q], ["cz", a, b], ...],
 "cz": <int>, "cz_depth": <int>, "verified": {"max_abs_dev": <float>, "method": "..."}, "generator": "<script path>"}
```
Local qubits are 0..4, little-endian (basis index bit q = qubit q), exactly the convention of `../r1_qasm_audit/r1lib.py` /
`dmsim.py` (ops tuples ('rz', q, θ), ('sx', q), ('x', q), ('cz', a, b)). Native gate set only: rz, sx, x, cz.
Layouts (local edges; every cz must be on an edge):
- **T5** = the package's subgraph {$2,$3,$4,$16,$23} → local 0..4, edges (0,1) (1,2) (1,3) (3,4); hub = local 1.
- **path5** = a 5-qubit path, edges (0,1) (1,2) (2,3) (3,4); recommended control = local 2.
Blocks must end with the same qubit placement they started with (no net SWAP permutation left over).
Full circuits (W4) use the ops format of `../r1_qasm_audit/r1lib.py::parse_qasm` (including ('measure', q, (reg, i)) and
('if', (reg, i), [ops])) so that `dmsim.BranchDM` can run them, and are also exported as OpenQASM 3 that loads with `qiskit.qasm3.loads`
(conditions written `if (ca[0] == true)` or `if (ca[0])`; physical qubits for T5 = $2,$3,$4,$16,$23 like the package; for path5 use
placeholders $0..$4 and say that the user must map them to a real path on the device).

## 4. Phase-register configurations

(m_a, m_b) ∈ {(2,2), (2,3), (3,2), (3,3), (3,4), (4,3), (4,4)}. Fewer stages = fewer CZ and higher visibility, but less information per shot.
The decision metric is the number of shots needed for certified recovery under noise (W2 decoder), not CZ alone.

## 5. Decoder and certification (W2 defines; everyone uses W2's library once available)

Blind: uses only the record counts, r = 11 and (m_a, m_b). Candidate model for key d:
P_η(u,v|d) = η·P(u,v|d) + (1−η)·B(u,v) with B a d-independent background (e.g. the product of the empirical marginals — allowed because
marginals carry no information about d). η is a nuisance parameter (profile likelihood) unless W2 justifies something else.
Certification threshold must be calibrated so that the false-certification rate is ≤ 1e-6 per key under realistic nulls
(uniform, structured product-of-marginals null, and data generated by the noisy circuit of a DIFFERENT key). Known-answer controls (KAT)
and the a/b register-swap failure mode (which makes d⁻¹ look certified) must be addressed in the campaign design.

## 6. Noise settings for evaluation (ALL ASSUMPTIONS; sources: `../r5_context/RESULTS.md`, accessed 2026-12-06)

Use `../r1_qasm_audit/dmsim.py::Noise` / `BranchDM` (exact branch density matrix; ADDITIVE model unless stated). Named settings:
- **K-median**: e2 = 2.0e-3, e1 = 2.5e-4, e_ro = 1.5e-2 (all measurements, conservative for mid-circuit), T1 = 265 µs, T2 = 136 µs,
  t2q = 68 ns, t1q = 32 ns, t_meas = 0.6 µs, t_ff = 0.6 µs.
- **K-layered**: as K-median but e2 = 3.35e-3.
- **K-good**: e2 = 1.0e-3, e1 = 2.0e-4, e_ro = 1.0e-2, T1 = 300 µs, T2 = 200 µs, same timings (a carefully chosen good subgraph).
- **K-slow**: as K-median but t_meas = 1.6 µs, t_ff = 2.0 µs (plain `measure` instead of `measure_2`).
Public kingston numbers (2026-12-06 table): 2Q best 8.575e-4, layered 3.347e-3, readout median 1.080e-2; median CZ ≈ 2.0e-3 (secondary
sources); T1 ≈ 260–270 µs, T2 ≈ 130–143 µs (2025 snapshots); CZ 68 ns; measure_2 ≈ 0.5–0.7 µs; feed-forward ≈ 0.6 µs; rep_delay 250 µs;
QPU usage ≈ 2 s per sub-job + Σ shots × (rep_delay + circuit duration). Crosstalk, leakage, coherent errors and drift are not modelled,
so results are optimistic; say so.

## 7. Rules

- Work in your own sub-directory of `research/r6_m4_redesign/`. Never modify `original/` or other tracks' files; import shared code by
  adding the other directory to sys.path (e.g. `sys.path.insert(0, '/Users/topamini/code/양자연구/research/r1_qasm_audit')`).
- Python: `/Users/topamini/code/양자연구/.venv/bin/python -I <script>` (qiskit 2.6.3, qiskit-aer 0.18.4, mqt.qcec 3.12, z3, pysat, numpy, scipy).
  C++ (clang++) and zig are available. When transpiling a block that acts on arbitrary states, ALWAYS pass `qubits_initially_zero=False`
  (R3 found the default silently miscompiles oracles).
- Cap any single computation at ~15 minutes; record time-outs as inconclusive. Never submit anything to IBM; no credentials.
- Verify every circuit you report exactly (5-qubit unitary vs the §2 spec). Report negative results honestly; label assumptions.
- Write a Korean `RESULTS.md` and a machine-readable `results.json` in your directory and list the command that reproduces each number.

## 8. Additions after the literature review (2026-12-07; see ../r7_literature/LITERATURE.md). These ADD options; §1–§7 are unchanged.

- **R-variant for a-stages (reachable-domain exactness).** Before a-stage k (0-based, constant [2^(m_a-1-k)]G) the register is supported only on
  D_k = { [j·2^(m_a-k)]G : j = 0 .. 2^k − 1 } (D_0 = {O}), a set fixed by the public point G and the stage order (no d involved). An R-variant
  a-stage block needs to satisfy the §2 rule only for basis states whose register part is (the frame label of) a point in D_k — on those
  2·|D_k| states with ONE global phase; every other column is unconstrained (relative phases there are allowed). b-stages always see the
  full group, so they keep the §2 rule. R-variant blocks carry an extra JSON field "domain": [lexicographic labels]. Precedent: Monz et al.
  2016 (Science, doi 10.1126/science.aad9480) simplified their first stage because its input is a single known state.
- **Extra noise sensitivity settings:** K-mcm3 = K-median with e_ro = 3e-2; K-mcm5 = K-median with e_ro = 5e-2 (in-circuit MCM error can be
  far above calibration values: Hothem et al. 2025, doi 10.1038/s41467-025-60923-x). Not modelled: measurement-induced coherent Z (Stark)
  phases on spectators (Govia et al. 2023, doi 10.1088/1367-2630/ad0e19) and dynamical decoupling; IBM's automatic DD does not apply to
  dynamic circuits, so DD must be inserted by hand (Bäumer et al. 2024, doi 10.1103/PhysRevLett.133.150602).
- **Certification rigor:** the likelihood-ratio + Markov/Ville bound is rigorous only in split/predictive form — fit nuisances (η, background)
  on separate data (e.g. KAT runs or an earlier half of the shots) and evaluate the LR on the remaining data (Wasserman, Ramdas & Balakrishnan
  2020, doi 10.1073/pnas.1922664117). Profiling both sides on the same data breaks the bound; Wilks/χ² is not valid at η → 0.

## 9. Rule S — finite-sample rigorous certification (added 2026-12-07 after the first MILESTONE verdict; §1–§8 unchanged)

Purpose: give MILESTONE F an analytic false-certification bound that needs no asymptotics. Rule R stays as a diagnostic.

- Statistic (pre-registered, d-symmetric, public): g_j(u,v) = P(u,v|j) / Σ_k P(u,v|k) with the ideal laws of W2 (`D.ideal_joint`).
  A different d-symmetric bounded family may be pre-registered if it is fixed from simulation only, before any data.
- Pair tests, for every ordered pair j ≠ i: H0_{j,i}: E_Q[g_j − g_i] ≤ 0. With Y_t = g_j(x_t) − g_i(x_t) ∈ [−1, 1], the e-value is a
  pre-registered mixture over λ ∈ Λ ⊂ [0, 1) of Π_t (1 + λ Y_t). Under H0 every component is a nonnegative supermartingale, so by Ville's
  inequality P(sup_n E_n ≥ 1/α1) ≤ α1. This holds for any stopping rule and also for non-identical shots whose conditional means satisfy H0.
- Independence test: split the shots by a rule fixed before the data (for example even and odd shot index) into D0 and D1. Numerator: any
  strictly positive law Q̂ fitted on D0 only. Denominator: the product of the D1 empirical marginals, which is the exact maximum-likelihood
  product law on D1. E_I = Π_{x∈D1} Q̂(x) / (p̂_a(u) p̂_b(v)). For any product law, E[E_I] ≤ 1, so P(E_I ≥ 1/α2) ≤ α2 (universal inference).
- Certify j iff all 9 pair tests (j, i) reject at α1, the independence test rejects at α2, and no other key also passes.
- Guarantee (finite sample): (i) for every product law, P(any certification) ≤ α2; (ii) for every law Q whose true key d is a weak
  g-maximizer (E_Q[g_d] ≥ E_Q[g_j] for all j), P(certify some j ≠ d) ≤ 9 α1. Defaults α1 = α2 = 1e-7, so both bounds are ≤ 1e-6.
  Laws outside both classes (noise that makes another key the g-maximizer) are not covered by any test; report the margin
  min_j E_Q[g_d − g_j] for every simulated law to show membership in class (ii).
- **Correction (2026-12-07, after V-proof):** guarantee (i) needs **i.i.d.** shots from a product law and a row order that does not depend on
  the outcomes; "for every product law" above is too broad (a sequence of non-identical product-law shots can be certified). The normative
  definition of the frozen rule is `w6_rigorous/THEOREM.md` §0.0–§0.1 together with `w6_rigorous/prereg_rule_s.json` (sha256 d1dcf0c4…6e23)
  and `w6_rigorous/rule_s.py`. The frozen statistic is a double-centred log visibility-model statistic, not g_j, and Y_ji can exceed 1
  (only Y_ji ≥ −1 is needed). The text of this section is the design intent, not the specification.
