# Live Superconducting QPU Validation (`ibm_fez`, 156 Qubits)

**Author:** TEYGU Security Research (`https://teygu.com`)  
**IBM Quantum Job ID:** `dcap29saia7s73ernakg`  
**Processor:** `ibm_fez` (IBM Heron r2, `156` superconducting physical qubits)  
**Total Live Shots:** `16` circuits × `4,096` shots = **`65,536` live superconducting measurements** (`20s` QPU billed)  
**Independent Verification Record:** [`VERIFICATION.json`](VERIFICATION.json) (raw job counts re-queried read-only from IBM Quantum and independently recomputed)

---

## Audited Experimental Scope & Findings

> **Honest Scope:** Breaking a full 256-bit `secp256k1` key requires `831+` fault-tolerant logical qubits. This run physically tests Stage 8's three core primitives on real superconducting hardware (`ibm_fez`) and tests conditional 256-bit error resilience by injecting the empirically measured `12,288`-shot hardware phase-error histogram onto simulated 256-bit Seifert phases.

1. **Experiment 1 — Blind Scaled Pure-`Q` Curve $E(\mathbb{F}_{13})$ (`N = 7`, `7` Qubits, `191 CZ`):**
   - Secret `d` never enters circuit construction; only public point $Q = [d]G$ is used.
   - Across `200` random single-shot draws, the single-shot miss rate is `77.7%` (`22.3%` single-shot hit rate).
   - Combining forbidden-state filtering (`|111>`) with multi-shot phase-template fusion recovers **`6/6` blind keys** (`d ∈ {5, 1, 3, 6, 2, 4}`).
2. **Experiment 2 — Stage 8 Theorem 11 (4-Gate Hybrid `UMA/UNMAJ` Cell vs. Controlled Cuccaro):**
   - Local `ibm_fez` Heron transpilation: **`2.70×` fewer physical `CZ` gates** at 2-bit width (`329 → 122 CZ`, depth `1,102 → 386`) and **`2.64×` fewer `CZ` gates** at 3-bit width (`542 → 205 CZ`, depth `1,682 → 603`).
   - Raw QPU Bhattacharyya distribution fidelity ($F_B$):
     - 2-bit: **`0.3312 → 0.4946`** (**`+16.34` percentage points absolute / `+49.3%` relative gain**)
     - 3-bit: **`0.0901 → 0.1116`** (`+2.15` percentage points absolute / `+23.9%` relative gain)
3. **Experiment 3 — Stage 8 Theorem 9 (Real-Time Dynamic `if_else Z^m` Mid-Circuit Reset):**
   - Uncorrected circuits resolved only `1/3` targets; real-time hardware `if_else Z^m` feedforward recovered **`3/3` targets** with **`96.73% – 98.73%`** clean scratch-qubit resets (`s0 = 0`):
     - Target `s = 10`: **`6.59% → 69.31%`** (all shots) · **`6.53% → 71.30%`** (clean reset `s0 = 0`)
     - Target `s = 6`: **`7.08% → 69.78%`** (all shots) · **`7.15% → 71.62%`** (clean reset `s0 = 0`)
     - Target `s = 8`: **`6.79% → 60.77%`** (all shots) · **`6.68% → 61.37%`** (clean reset `s0 = 0`)
4. **Conditional 256-Bit Error-Resilience Test (Empirical `12,288`-Shot Histogram → Apple M4 Pro Metal GPU):**
   - Injecting `ibm_fez`'s empirical `12,288`-shot phase-error histogram (`66.62%` exact zero, `74.21%` within `±1`) onto 256-bit Seifert phases generated from known test keys: standalone Babai solved **`6/20` (`30%`)**, while Apple M4 Pro Metal GPU rescued **`13/20` additional keys** for **`19/20` (`95%`, `34.4 ms` avg)**.

---

## Offline Verification (No IBM Account Required)

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B test_ibm_fez_verification.py
```

To submit a fresh live run to an IBM Heron r2 processor with your own IBM Quantum token:

```bash
IBM_QUANTUM_TOKEN="your-ibm-quantum-token" PYTHONDONTWRITEBYTECODE=1 python3 -B run_live_ibm_stage8_metal.py
```
