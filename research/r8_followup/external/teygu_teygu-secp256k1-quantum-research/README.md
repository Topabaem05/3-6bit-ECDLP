# TEYGU Security Research — `secp256k1` Quantum Cryptanalysis, Live IBM `ibm_fez` Validation & Formal qLDPC Resource Proofs

[Türkçe README (`README_TR.md`)](README_TR.md) · [License (`MIT`)](LICENSE) · [Citation (`CITATION.cff`)](CITATION.cff)

**Author:** TEYGU Security Research (`https://teygu.com/en/research`)  
**Formal Verification:** **32/32 constructive Lean 4.35.0 theorems** (`0` warnings, `0 sorryAx`, `0 Classical.choice`)  
**Live Superconducting QPU Job:** IBM Heron r2 `ibm_fez` (`156` qubits, Job ID: `dcap29saia7s73ernakg`, `65,536` shots)  
**Hardware Acceleration:** Apple Silicon Metal GPU (`stage7_lattice_spine.metal`, `stage8_lattice_spine.metal`) + 64-lane C bit-sliced reversible gate simulator

---

## Honest Scientific Scope & Boundaries

> **What this repository proves—and what it does NOT claim:**
> - Fault-tolerant quantum hardware with `831+` logical qubits does not yet exist. This repository does **not** claim to break live 256-bit `secp256k1` keys on today's physical quantum chips.
> - **Core Stage 8 primitives** (blind $E(\mathbb{F}_{13})$ pure-$Q$ circuit, Theorem 11 4-gate hybrid adder cell, Theorem 9 real-time `if_else Z^m` mid-circuit qubit recycling) were **physically executed on IBM's 156-qubit `ibm_fez` processor** (`Job ID: dcap29saia7s73ernakg`, `65,536` shots) and independently re-verified against the raw IBM job record ([`ibm-fez-qpu/VERIFICATION.json`](ibm-fez-qpu/VERIFICATION.json)).
> - **Full 256-bit `secp256k1` circuit results** (`830/831` logical qubits, `38.80M`/`33.60M` shallow depth) consist of explicit 64-lane classical reversible gate simulations (`0` ancilla leakage, `0` phase residual), small-curve full statevector 2D-QFT validation ($E(\mathbb{F}_{67})$, $E(\mathbb{F}_{61})$), Apple Silicon Metal GPU lattice solvers, and **32 machine-checked Lean 4.35.0 theorems**.
> - **qLDPC physical-qubit figures** (`89,670` at $p = 10^{-3}$; `46,555–53,407` at $p = 10^{-4}$) follow published architectural equations from Iceberg Quantum's *Pinnacle* ([`arXiv:2602.11457`](https://arxiv.org/abs/2602.11457)) and IBM Quantum's *Tour de gross* ([`arXiv:2506.03094`](https://arxiv.org/abs/2506.03094)), including a formal negative theorem proving IBM *Tour de gross* alone fails the unit shot-error budget at $p = 10^{-3}$.

---

## Repository Map

| Directory | Contents | Formal & Automated Verification |
|---|---|---|
| [`stage8/`](stage8/README.md) | **Space Leader (`830` core / `831` chunked qubits, `1,618.10M` Toffolis):** Zero-garbage Euler continuants, Hadamard mid-circuit reset (`Z^m`), 4-gate hybrid `UMA/UNMAJ`, Gray `ACT_ID`, Metal GPU lattice solver | `12` Lean 4 theorems · `8/8` tests (`stage8/test_teygu_stage8.py`) |
| [`stage7/`](stage7/README.md) | **Depth Leader (`38.80M` @ `1,183q` / `33.60M` @ `1,439q`):** Entropy-compressed 5-trit → 8-bit Split-EEA + Metal GPU recovery | `10` Lean 4 theorems · `7/7` tests (`stage7/test_teygu_stage7.py`) |
| [`ibm-fez-qpu/`](ibm-fez-qpu/README.md) | **Live IBM Heron r2 (`ibm_fez`) Hardware Validation:** `65,536` live shots (`Job ID: dcap29saia7s73ernakg`), raw results, independent audit record (`VERIFICATION.json`), offline verifier + conditional Metal GPU test | `5/5` offline + Metal GPU tests (`ibm-fez-qpu/test_ibm_fez_verification.py`) |
| [`qldpc-resource-proof/`](qldpc-resource-proof/README.md) | **Formal qLDPC Resource, Error-Budget & Corrupted-Shot RANSAC Proof:** Exact Pinnacle & IBM Bicycle physical qubit, magic-engine, logical-error, and runtime bounds + live `2/17` corrupted-shot 256-bit Metal GPU RANSAC (`19/20`) | `10` Lean 4 theorems · `6/6` tests (`qldpc-resource-proof/test_qldpc_resource_proof.py`) |

---

## 1. 2026 `secp256k1` Logical Width & Gate-Depth SOTA Comparison

| Architecture (`secp256k1`, `K = 256`) | Logical Qubits | Single-Shot Toffolis | Std Surface Phys (`p=10⁻³`) | Google Willow (`Λ=2.14`) | Open 256-Bit Gates | Lean 4 Proved |
|---|---:|---:|---:|---:|:---:|:---:|
| Häner et al. (2020, Microsoft) | `2,124` | `2,200.00M` | `5.97M` (`d=25`) | `56.67M` (`d=77`) | Yes | No |
| Google Quantum AI (Mar 2026, Gate-Opt) | `1,441` | `64.02M` | `3.43M` (`d=23`) | `29.11M` (`d=67`) | No | No |
| Google Quantum AI (Mar 2026, Space-Opt) | `1,191` | `80.47M` | `2.84M` (`d=23`) | `24.06M` (`d=67`) | No | No |
| Schrottenloher (Jun 2026, Space-Opt) | `1,208` | `82.00M` | `2.88M` (`d=23`) | `24.40M` (`d=67`) | No | No |
| Chevignard et al. (Eurocrypt 2026) | `1,098` | `274,877.91M` | `4.16M` (`d=29`) | `39.14M` (`d=89`) | No | No |
| Luo et al. (Sep 2026, `arXiv:2607.13816v3`) | `835` | `2,214.59M` | `2.35M` (`d=25`) | `21.14M` (`d=75`) | Yes | No |
| **TEYGU Stage 7-G (Chunked `K=256`)** | `1,439` | **`33.60M`** | `2.86M` (`d=21`) | `27.36M` (`d=65`) | **Yes (64/64)** | **Yes (10)** |
| **TEYGU Stage 7-S (Chunked `K=256`)** | **`1,183`** | **`38.80M`** | `2.35M` (`d=21`) | `22.49M` (`d=65`) | **Yes (64/64)** | **Yes (10)** |
| **TEYGU Stage 8 (Chunked `K=256`)** | **`831`** | **`1,618.10M`** | **`2.34M` (`d=25`)** | **`19.93M` (`d=73`)** | **Yes (64/64)** | **Yes (12)** |
| **TEYGU Stage 8 (`Q_140` Short Key)** | **`831`** | **`898.94M`** | **`1.98M` (`d=23`)** | **`19.93M` (`d=73`)** | **Yes (64/64)** | **Yes (12)** |

---

## 2. Live IBM `ibm_fez` (`156` Qubits) Audited Findings (`Job ID: dcap29saia7s73ernakg`)

| Experiment (`16 × 4,096 = 65,536` Live Shots) | Audited Result | Notes / Conditioning |
|---|---|---|
| **Exp 1:** Blind Pure-`Q` $E(\mathbb{F}_{13})$ (`N=7`, `7q`, `191 CZ`) | **`6/6` blind keys recovered** | Despite `77.7%` single-shot miss rate across `200` random draws (`22.3%` hit rate) |
| **Exp 2:** Stage 8 Thm 11 Hybrid Cell vs. Ctrl-Cuccaro | **`329 → 122 CZ` (`2.70×`)** · **`F_B: 0.3312 → 0.4946`** | Local Heron transpilation (`3`-bit: `542 → 205 CZ`, `2.64×`); raw QPU `F_B` **`+16.34` pts / `+49.3%` relative** |
| **Exp 3:** Stage 8 Thm 9 Real-Time `if_else Z^m` Reset | **`3/3` targets recovered** (`96.73%–98.73%` clean `s0=0`) | `s=10`: `6.59%→69.31%` (all), `6.53%→71.30%` (`s0=0`); `s=6`: `7.08%→69.78%` (all), `7.15%→71.62%` (`s0=0`); `s=8`: `6.79%→60.77%` (all), `6.68%→61.37%` (`s0=0`) |
| **Conditional 256-Bit Error-Resilience Test** | **Babai `6/20` (`30%`) → Metal GPU `19/20` (`95%`)** | Empirical `12,288`-shot `ibm_fez` phase-error histogram injected onto simulated 256-bit phases (`34.4 ms` avg) |

---

## 3. Lean 4.35.0 Verified qLDPC Physical Qubit & Error-Budget Table (`t_c = 1 µs`)

| qLDPC Architecture & Code | Phys. Error (`p`) | TEYGU Circuit | Physical Qubits (Blocks + Engine) | Vs. Surface Code | Clean Shot (`p_S`) | Budget & Serial Runtime |
|---|---:|---|---:|---:|---:|---|
| **Pinnacle GB `[[510,16,24]]`** | `10⁻³` | Stage 8 (`831+1q`) | **`89,670`** (`52×1,620 + 5,430`) | **`26.1×`** | `93.41%` | `18` shots (`97.3%`) · `3.14 days/shot` |
| **Pinnacle GB `[[510,16,24]]`** | `10⁻³` | Stage 7-S (`1,183+1q`) | **`125,310`** (`74×1,620 + 5,430`) | **`18.7×`** | `99.83%` | `16` shots (`99.97%`) · **`28.9 hours`** |
| **Pinnacle GB `[[254,14,16]]`** | `10⁻⁴` | Stage 8 (`831+1q`) | **`53,407`** (`60×860 + 1,807`) | **`43.8×`** | `93.73%` | `18` shots (`97.7%`) · `2.05 days/shot` |
| **Pinnacle GB `[[126,12,10]]`** | `10⁻⁴` | Stage 7-S + RANSAC | **`46,555`** (`99×452 + 1,807`) | **`50.4×`** | `86.83%` | `19` shots (`90.5%`) · **`22.4 hours`** |
| IBM Two-Gross `[[288,12,18]]` | `10⁻⁴` | Stage 8 (`831q`) | `76,983` (`76×768 − 34 + 18,649`) | `30.4×` | `> 99.99%` | Bracketed `[10⁻¹⁸]` adapter assumption |
| IBM Gross `[[144,12,12]]` | `10⁻⁴` | Stage 7-S (`1,183q`) | `44,001` (`108×400 − 22 + 823`) | `53.4×` | `99.97%` | Bracketed `[10⁻¹²]` adapter assumption |
| IBM Two-Gross `[[288,12,18]]` | `10⁻³` | Stage 7-S / Stage 8 | `83,402` / `58,826` | Fails budget | Faults `> 3.25` | **Lean 4 Thm 3:** T-factory insufficient |

- **Live Secret-Blind 256-Bit Metal GPU RANSAC (`2/17` Catastrophic Corrupted Shots):** Naive all-shot solver **`0/20` (`0%`)** → RANSAC (`C(17,15)=136` subsets, public-$Q$ verified) + Apple Silicon Metal GPU **`19/20` (`95%`, `2.89 s/key` avg)**.

---

## Quickstart (Apple Silicon macOS)

### Prerequisites
- Apple Silicon Mac (`clang` with Metal framework)
- Python 3.10+ with `numpy` (`pip install numpy`)
- Lean 4 (`4.35.0` recommended via [`elan`](https://github.com/leanprover/elan), or pass `LEAN_BIN=/path/to/lean`)

### One-Command Full Build & Verification (`26/26` Tests, `32/32` Lean 4 Theorems)

```bash
make verify
# Optionally specify a custom Lean binary:
# LEAN_BIN=/path/to/lean make verify

# Clean generated .dylib and .olean build artifacts:
make clean
```

---

## Citation

If you build on this work, please cite using [`CITATION.cff`](CITATION.cff) or:

```bibtex
@misc{teygu2026secp256k1quantum,
  author       = {{TEYGU Security Research}},
  title        = {Sub-835-Qubit Zero-Garbage Quantum Cryptanalysis of secp256k1, Live Superconducting QPU Primitive Validation, and Formal qLDPC Resource Proofs},
  year         = {2026},
  month        = dec,
  url          = {https://teygu.com/en/research},
  note         = {Lean 4.35.0 (32/32 constructive theorems, 0 sorryAx) and IBM ibm\_fez Job ID dcap29saia7s73ernakg}
}
```
