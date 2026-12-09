# Certifying Small Shor-ECDLP Quantum Circuits

**Auditing Prior Hardware Claims, Blind Prospective Replication on IBM Heron r2, and Machine-Checked Lean 4 Verification**

[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25010900-blue.svg)](https://doi.org/10.5281/zenodo.25010900)
[![License: MIT / CC BY 4.0](https://img.shields.io/badge/Preprint-CC%20BY%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Lean 4](https://img.shields.io/badge/Formal%20Verification-Lean%204%20(0%20sorry)-orange.svg)](research/r6_m4_redesign/formal_paper/)

**Author:** Choi Min Wook  
**Affiliation:** Department of Biology, Changwon National University  
**Contact:** `20242140@gs.cwnu.ac.kr` · [Research Profile](https://topabaem05.github.io/)  
**Preprint:** [Zenodo (DOI: 10.5281/zenodo.25010900)](https://doi.org/10.5281/zenodo.25010900) · Submitted to IACR Cryptology ePrint Archive

---

## Overview

Self-published reports describe Shor-type quantum circuits for small elliptic-curve discrete-logarithm (ECDLP) instances executed on superconducting processors. Re-evaluating **5 such claims (4 public sources)** from their public code and shot records under a finite-sample standard (per-claim false-certification probability $\le 10^{-6}$) yields **0 certified keys**:

- 4 of 5 claims embed the discrete logarithm inside oracle constants.
- Public hardware shot records show no detectable control-register dependence.
- 2 claims omit shot-level data (including a key-free table oracle whose summary-only archive yields at best a joint permutation floor of $1.4 \times 10^{-3}$).
- 2 published success criteria pass uniformly random outcomes at high rates ($97.2\%$; $26\%\text{–}46\%$).

This repository provides a **pre-registered, blind-by-design certification protocol** on the order-11 subgroup of $E(\mathbb{F}_7)$ that enforces this finite-sample standard within a free-tier QPU budget, combining:

1. **Key-free, table-keyed compilation** of verified point-addition blocks into one-recycled-qubit dynamic circuits (`L-direct`: 509–530 CZ; reachable-domain `H-direct`: 323–337 CZ).
2. **Rule S**, a non-asymptotic e-value certification rule (pair betting e-processes, 4-fold contiguous cross-fit independence e-value, exchangeable full-$N$ key-free control test, and blocking guards) with proved per-key false-certification probability $\le 9.0 \times 10^{-7}$ ($\le 9.0 \times 10^{-6}$ per campaign) for two explicit classes of data laws, whose core theorems are **machine-checked in Lean 4 without `sorry`** and using standard axioms only.
3. **Procedural & cryptographic blinding**: sealed target assignments, known-answer tests, bit-pattern canaries, pre-submission ISA audits, and an exact randomisation test.

---

## Live Hardware Results on IBM Heron r2 (`ibm_kingston`)

All three live hardware runs were executed sequentially under frozen protocols using **183.0 s cumulative QPU time** out of a 600 s free-tier budget:

| Execution | Qubit Patch (`ibm_kingston`) | QPU Time | Key-Free Control $c_b[0]$ | Blind Targets Certified | False Certifications | Exact Randomisation $p$ | Outcome |
|---|---|---:|---:|---:|---:|---:|---|
| **Run 1 (Initial)** | `(58, 71, 72, 70, 69)` | 31.0 s | `0.5604` (> `0.5502` envelope) | — (targets stayed sealed) | 0 | — | Clean Gate A stop triggered by unmodelled control-register bias |
| **Run 2 (Amended Envelope)** | `(58, 71, 72, 70, 69)` | 76.0 s | `0.5504` | **10 / 10** | **0** | $2.76 \times 10^{-7}$ | All blind targets certified under pre-target envelope amendment |
| **Run 3 (Prospective Replication)** | `(4, 3, 16, 2, 1)` *(disjoint)* | 76.0 s | **`0.4408`** (clears unamended `0.5502` by `0.1094`) | **10 / 10** | **0** | $2.76 \times 10^{-7}$ | Zero-modification confirmatory replication; 0 guard flags |

---

## Repository Layout

| Path | Description |
|---|---|
| [`research/r6_m4_redesign/paper/main.pdf`](research/r6_m4_redesign/paper/main.pdf) | Complete 62-page manuscript (13 figures, macros generated directly from immutable evidence files) |
| [`research/r6_m4_redesign/paper/main.tex`](research/r6_m4_redesign/paper/main.tex) | LaTeX source (`sections/`, `numbers.tex`, `figures/`, `references.bib`, and standalone `arxiv_submission.tar.gz`) |
| [`research/r6_m4_redesign/formal_paper/`](research/r6_m4_redesign/formal_paper/) | Machine-checked **Lean 4** formalization of core certification theorems (`CircuitAndLaw`, `RuleSAndCrossFit`, `KFGAndBlocking`, `RandomisationTest`) |
| [`research/r6_m4_redesign/w20_hardware_attempt1_v4_4_1/`](research/r6_m4_redesign/w20_hardware_attempt1_v4_4_1/) | Run 1 live `ibm_kingston` evidence archive (clean Gate A stop) |
| [`research/r6_m4_redesign/w22_hardware_live_v4_4_2/`](research/r6_m4_redesign/w22_hardware_live_v4_4_2/) | Run 2 live `ibm_kingston` evidence archive (10/10 certified) |
| [`research/r6_m4_redesign/w24_hardware_replication_v4_4_2/`](research/r6_m4_redesign/w24_hardware_replication_v4_4_2/) | Run 3 live `ibm_kingston` prospective confirmatory replication archive (disjoint patch, 10/10 certified) |
| [`research/r8_followup/`](research/r8_followup/) | Independent re-evaluation of prior public Shor-ECDLP hardware claims and certifiable frontier analysis |
| [`research/r9_robustness/`](research/r9_robustness/) | Out-of-model four-axis noise stress tests (coherent, crosstalk, drift, heterogeneity) |
| [`research/r10_physics_closure/`](research/r10_physics_closure/) | Three-level qutrit $\|2\rangle$ leakage modeling explaining control-register bias |

*Note on provenance:* The manuscript, formal Lean 4 package, and top-level documentation are written in English. To preserve immutable audit trails and SHA-256 provenance, several historical intermediate experiment logs inside `research/` retain their original Korean working notes.

---

## Reproducing the Manuscript & Lean 4 Proofs

### 1. Static LaTeX Audit & PDF Build
```bash
cd research/r6_m4_redesign/paper
python3 scripts/check_tex.py
bash scripts/build_pdf.sh
```

### 2. Machine-Checked Lean 4 Verification
```bash
cd research/r6_m4_redesign/formal_paper
lake build
```
All four theorem modules build cleanly with **zero `sorry`** and standard Lean axioms only.

---

## Scope & Limitations

- These experiments are **dynamic-circuit certification benchmarks** on an 11-element elliptic-curve group $E(\mathbb{F}_7)$, **not cryptanalysis** of deployed elliptic-curve cryptography.
- Procedural and cryptographic role separation was maintained by a single operator using pre-committed blinding artifacts.
- The finite-sample error bounds of Rule S hold rigorously under the formally stated data-law assumptions; physical superconducting hardware is empirically audited via blocking guards rather than assumed to satisfy idealized noise laws.

---

## Citation

```bibtex
@misc{choi2026certifying,
  author       = {Choi, Min Wook},
  title        = {Certifying Small Shor-ECDLP Quantum Circuits: Auditing Prior Hardware Claims, Blind Prospective Replication on IBM Heron r2, and Machine-Checked Lean 4 Verification},
  year         = {2026},
  month        = dec,
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.25010900},
  url          = {https://doi.org/10.5281/zenodo.25010900}
}
```
