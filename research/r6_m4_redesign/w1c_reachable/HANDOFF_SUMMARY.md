# W1c handoff summary (for W4 / V-synth)

Directory: research/r6_m4_redesign/w1c_reachable (RESULTS.md, results.json, blocks/, out/tables.md, out/table_blocks.json, out/endtoend.json).

- 394 R-variant blocks `blocks/R_ma{m}_a{k}_{layout}_rq{q0q1q2q3}.json` (SPEC §3 + "domain", "register_qubits"; lexicographic frames both sides).
  Coverage: a0, a1, a2 for m_a = 2, 3, 4, layouts T5 and path5, all 24 register assignments; a3 (m_a = 4) only for 10 cases:
  T5 rq [0,2,3,4] = 33 CZ, [0,2,4,3] = 40, [0,3,2,4] = 49 (+ mirror assignments); path5 [0,1,4,3] = 37, [0,3,1,4] = 39 (+ mirrors).
  Other a3 cases are inconclusive — m_a = 4 designs without an R-variant a3 must use a full-domain [1]G block (W1a/W1b) with the same register_qubits.
- Verification: every block exact on its domain columns with one global phase, two code paths (r1lib.unitary_of, qiskit Operator), max dev 4.7e-14;
  all cz on layout edges, no routing; only G used. End-to-end noiseless chains: 106 complete chains, branch dev <= 1.2e-15, a-record TVD <= 1.4e-15,
  register ends on D_{m_a}; a deliberately wrong block is caught.
- Best CZ (CZ depth) over 24 assignments: a0 = 2 (proved minimal by exhaustive search for all); m_a=2 a1 = 7; m_a=3 a1 = 8 (T5) / 9, a2 = 16 / 17;
  m_a=4 a1 = 8 / 9, a2 = 18 / 19, a3 = 33 (T5) / 37 (path5). a1 partly minimal by exhaustive search; a2/a3 heuristic (beam), vary 1–3 CZ.
- a-register totals at the b-stage producers' assignments: W1b T5 [0,3,4,2]: m_a=2 11, m_a=3 32, m_a=4 33 + full a3; W1b path5 [4,1,0,3]: 12 / 33 / 34 + full a3;
  W1a [1]G T5 [2,3,0,4]: 11 / 32 / 82 (with a3 = 49); W1a path5 [0,4,1,3]: 15 / 34 / 35 + full a3.
- Reference: W1a full-domain T5 blocks [8]G/[4]G/[2]G/[1]G = 74/57/64/63 CZ (each with its own assignment); W1b L-conj ≈ 109–117 CZ at fixed [0,3,4,2].
- Under noise the register can leak outside D_k: simulate the actual 32×32 blocks from the JSON ops (dmsim), never the ideal permutation.
