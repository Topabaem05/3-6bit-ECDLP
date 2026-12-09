# arXiv Submission Guide

## 1. Upload File (Source Tarball)
Upload this single verified `.tar.gz` archive at https://arxiv.org/submit:

- **File**: `/Users/topamini/code/양자연구/research/r6_m4_redesign/paper/arxiv_submission.tar.gz` (`970 KB`)
- **Contents**: `main.tex` (with `\pdfoutput=1`), pre-built `main.bbl`, `numbers.tex`, `references.bib`, `sections/*.tex`, and all 13 referenced PDF figures (`figures/fig1_concept.pdf` through `figures/fig13_hardware.pdf`). Verified to compile cleanly from standalone unpacked archive.

## 2. Metadata (Copy & Paste into arXiv Web Form)

### Primary & Cross-List Categories
- **Primary**: `quant-ph` (Quantum Physics)
- **Cross-list (optional)**: `cs.CR` (Cryptography and Security), `stat.ME` (Methodology)

### Title
```text
Certifying Small Shor-ECDLP Quantum Circuits: Auditing Prior Hardware Claims, Blind Prospective Replication on IBM Heron r2, and Machine-Checked Lean 4 Verification
```

### Authors
```text
Choi Min Wook
```
*(Affiliation: Department of Biology, Changwon National University; Email: `20242140@gs.cwnu.ac.kr`)*

### Comments
```text
62 pages, 13 figures. Accompanied by a machine-checked Lean 4 formalization of the core certification theorems.
```

### License (Recommended)
- **CC BY 4.0** (Creative Commons Attribution 4.0 International) — standard for open quantum benchmarks and journals.

### Abstract (arXiv Metadata Box — 1,622 / 1,920 chars)
```text
Self-published reports describe Shor-type circuits for small elliptic-curve discrete-logarithm (ECDLP) instances on superconducting processors. Re-evaluating 5 such claims (4 sources) from public code and data under a finite-sample standard (per-claim false-certification probability at most 10^{-6}) yields no certified key: 4 embed the discrete logarithm in oracle constants, public shot data show no detectable register dependence, two omit shot-level records, and two criteria pass uniformly random outcomes at high rates (97.2%; 26%-46%).

We introduce a pre-registered, blind-by-design benchmarking protocol on the order-11 group of E(F_7) within a free-tier QPU budget. It combines (i) key-free, table-keyed compilation of verified point-addition blocks into one-recycled-qubit dynamic circuits (323-337 CZ reachable-domain; 509-530 CZ direct); (ii) rule S, a non-asymptotic e-value certification rule (pair betting e-processes, 4-fold cross-fit independence e-value, exchangeable key-free control test, and blocking guards) with proved per-key false-certification probability at most 9.0e-7 (9.0e-6 per campaign), whose core theorems are machine-checked in Lean 4 without sorry; and (iii) sealed target blinding, known-answer tests, canaries, ISA audits, and an exact randomisation test.

Across three runs on IBM Heron r2 (ibm_kingston; 183.0 s cumulative QPU time), the first run (31.0 s) halted cleanly at Gate A on patch (58,71,72,70,69) when unmodelled control-register bias pushed c_b[0]=0.5604 above its qubit-only envelope (0.5502), keeping targets sealed. After a pre-target envelope amendment (76.0 s), 10/10 blind targets were certified with zero false certifications (p=2.76e-7). A zero-modification prospective replication (76.0 s) on a physically disjoint patch (4,3,16,2,1) again certified 10/10 targets with zero false certifications (p=2.76e-7, 0 guard flags) while clearing even the unamended envelope (c_b[0]=0.4408). These runs are dynamic-circuit benchmarks on an 11-element group, not cryptanalysis.
```
