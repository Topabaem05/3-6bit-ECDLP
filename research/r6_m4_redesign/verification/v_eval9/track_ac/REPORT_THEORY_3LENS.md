# Theory & 3-Lens Adversarial Challenge Report (`w18_campaign_v4_4`)

- **Reviewer:** `nonclaude-challenger` (`teamwork_challenger`, Gemini model — distinct from Claude Sonnet 5.5 author)
- **Target:** `research/r6_m4_redesign/w18_campaign_v4_4/` (vs `SPEC.md`, `ORIGINAL_REQUEST.md`, and cross-boundary `research/r10_physics_closure/`)
- **Runtime Hygiene:** Every check executed with `PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -B` (zero `__pycache__` / `.pyc`).
- **Severity Summary:** **0 Blockers** (mathematical/statistical validity & `H6` analyst isolation hold cleanly), **5 Majors**, **7 Minors**, **4 Nits**.
  - **Lens 1 (Mathematical Proof Audit of `THEOREM_v4_4.md`):** 2 Majors, 3 Minors, 2 Nits.
  - **Lens 2 (`H6` Analyst Isolation & Security Audit):** 0 Blockers, 0 Majors, 2 Minors, 1 Nit.
  - **Lens 3 (Package, Doc, Freeze & Cross-Boundary `B5`/`B3` Coherence):** 3 Majors, 2 Minors, 1 Nit.

---

## Executive Verdict

1. **Statistical Validity & Security Core (`v4.4`):** **SOUND.**
   - Blocking Lemma (`D.1 Lemma 6`), exchangeable `KF-G` (`36`-partition `Prod`-directed Dirichlet-Multinomial mixture, `C.2 Theorem 3`), pair e-process (`A3.1 Theorem 1`), 4-fold contiguous cross-fit expectation bound (`C.4 Theorem 4`), per-key/campaign bounds (`9.0e-7` / `9.0e-6`, `C.3 Theorem 5` & `C.5`), and permutation randomization p-value (`Theorem 7` & `Corollary 7.1`) preserve validity under stated assumptions.
   - `H6` analyst isolation holds cleanly across all AST-inspected modules in `w18_campaign_v4_4/analyst/` (zero `scipy`, `qiskit`, `secrets`, `dmsim`, or `joint_dm` imports; all 6 `analyst_allowlist_v4_4.json` hashes and all 84 `pins` in `campaign_v4_4_DRAFT.json` match 100%).
2. **Requiring Remediation Before Freeze / Hardware Claim Closure:**
   - **Proof/Code Mismatch (Theorem 4 / §B.2 vs `rule_s_v4.py`):** `THEOREM_v4_4.md` L73–75 & L141 write the per-shot mixture $\prod_{t \in F_m} \hat{Q}^{(m)}(x_t)$ (and omit the `uniform` component), whereas `rule_s_v4.py` L434–438 & `prereg_rule_s_v4.json` L68–80 implement a **fold/sequence-level** mixture $\sum_k w_k \prod_{t \in F_m} \hat{Q}_k^{(m)}(x_t)$ (`8.085 nats` divergence verified numerically, though $\mathbb{E}[I_m \mid D^{(m)}] \le 1$ still holds).
   - **Filtration Gap in `(C_tau)` on `E_ii`:** `THEOREM_v4_4.md` L54 states only marginal per-row $\mathbb{E}[f_d - f_j \mid \mathcal{G}] \ge 0$, missing the filtration conditional null $\mathbb{E}[Y_{jd}(x_t) \mid \mathcal{F}_{t-1}] \le 0$ needed by Theorem 1 (L89).
   - **Cross-Boundary `B5`/`B3` Physics Mismatches:**
     - `w18` `probe_recalib_2048.py` misdiagnosed `PRE_ZZ` (`AUC_ZZ_30kHz = 0.50487`) because it passed `axes=None` and `('id', q, 32e-9, phase)` to `JointBranchDM`, whose `_compile_tape` (`joint_dm.py` L1338–1340) discards `op[3]`. Passing `axes={"crosstalk": {"zz_khz": 30.0}}` restores full `PRE_ZZ` sensitivity (`max|dP| = 0.0551`, repeat-readout error `0.01725 -> 0.07223`, well above `count_threshold = 50`).
     - `R3-MG` `p_v15_max = 0.1129` (calibrated on single-axis `SPEC+driftlib`) triggers `26.9%` (`Screened_Good_H9s`) to `43.5%` (`Typical_H8`) honest `KF_MARGINAL_COLLAPSE` stops under 4-axis `JointBranchDM`.
   - **Stale `v4.3.2` Constants/Text in `OPERATOR_GUIDE_KO.md`, `CHECKLIST_KO.md`, `campaign_v4_4_DRAFT.json`** (including contradictory `THEOREM_v4_4.md` sha256 at `DRAFT` L1424, stale `pub_order_seed_v4_3_2.json` path at L145, stale `37/37` / `85 s` / `cap 35` / `capB_min = 274` / `rule S v3`).
   - **Freeze Status:** `campaign_v4_4.json` and `.sha256` are not yet frozen (`DRAFT` only); `freeze/WAVE3_TODO.md` does not exist.

---

## Lens 1 — Line-by-Line Mathematical Proof Audit (`THEOREM_v4_4.md`)

### Verified Sound Elements
- **Self-contained English (zero dangling `THEOREM_v4_3_2.md` proof links):** Verified across L1–250. All proofs (Theorem 1, Theorem 3, Theorem 4, Theorem 5, Lemma 6, Theorem 7, Corollary 7.1) are stated and proved inline in English.
- **Blocking Lemma (`D.1 Lemma 6`, L153–159):** Exact set-inclusion proof (`{Cert and not Blk} \subseteq {Cert}`) plus $\mathcal{F}_0$-measurability conditioning for pre-Job-B rules (`PRE R4–R7`, `P0–P5`, `F8`, Job A gate, `KF-G` on Job A, `PUB-order`) cleanly covers `order_guard (frac=0)`, `R3-SW`, `R3-MG`, `KF-G`, `PRE`, `F8`, `PUB-order`, and `dup_key_block`.
- **Exchangeable `KF-G` (`C.1`–`C.2 Theorem 3`, L95–123 vs `kfg_v44.py`):**
  - Exact parameter match verified between `THEOREM_v4_4.md` L97–109 and `kfg_v44.py` L36–138: `ALPHA_KF = 0.001` (`thr = 6.907755`), `EPS_REF = 0.10`, `S_CONC = 16.0`, `36` partition pairs `{"id", "h1", "h2", "h3", "l1", "l2"}^2`, `L_KF(u,v) = 1[u=0] G(v)` with normalized `F_16(1/32 - v/16)`.
  - Permutation invariance verified empirically (`0.00e+00` diff under random row permutation).
  - Tonelli + product-MLE dominance (`M(c~) >= P~_0(x~_{1..N})` pointwise) rigorously yields $\mathbb{E}_{p_a \otimes p_b}[Q_k / M_k] \le \sum_{\tilde{x} : \tilde{P}_0 > 0} Q_k(\tilde{x}) \le 1$, hence $\mathbb{E}[G_N] \le 1$ for any fixed $N \ge 1$ without splitting. Empirical sanity check over 5,000 draws (`N=64`, skewed product law): `mean = 0.0010, max = 0.5008 <= 1`.
- **Resolution of 5 Prior Contradictions (§E.1–E.5 & §F):**
  - `E.1`: Explicitly retracts `F_0`-KAT independence; conditions `(C_tau)` on $\mathcal{G} \supseteq \mathcal{F}_0$.
  - `E.2`: Separates anytime-valid pair e-processes $\Lambda_n^{ji}$ (Ville) from fixed-$N$ (`N = 8192`) cross-fit $\bar{I}_N$ and split-free permutation-invariant $G_N$.
  - `E.3`: Deterministic `d_hat` tie-breaking (`np.argmax` smallest 1-based key under exact float comparison, verified in `rule_s_v4.py`) never decides certification.
  - `E.4`: States `(H_sigma)` hypothesis (`L(Z_dec | sigma=s) = L(Z_dec)`) and explicitly notes voiding under target-only signals or CZ/depth/duration asymmetry (`AUDIT_BINDING_NOT_SIGMA` refusal). Corollary 7.1 counts independently verified for $n=10$: $R_{10} = R_9 = 1$ ($p = 1/10! = 2.7557\times 10^{-7}$, $\log_{10} p = -6.5598$), $R_8 = 46$ ($p = 1.2676\times 10^{-5} > 10^{-6}$), $R_7 = 286$ ($p = 7.8814\times 10^{-5} > 10^{-6}$).
  - `E.5` / `§F`: Complete 24-item honest "Not covered" list matches `SPEC.md` gaps (items 1–24, including `e01 >= 0.45`, qutrit `|2>`, coherent `CP`/`OR` & `ZZ`, honest envelope dependence, stationarity).

### Findings (Lens 1)

| Severity | Location | Finding & Evidence |
|:--|:--|:--|
| **Major** | `THEOREM_v4_4.md` L73–77, L141 vs `rule_s_v4.py` L434–438 & `prereg_rule_s_v4.json` L68–80 | **Theorem 4 / §B.2 mixture formula disagrees with `rule_s_v4.py`:** `THEOREM_v4_4.md` L73 defines each `fitted_single` component using smoothed marginals of `D^{(m)}` for `B` (omitting component 0 `"background": "uniform"`, `B = 1/256` in `prereg_rule_s_v4.json` L68) and L75 / L141 write $I_m = \prod_{t \in F_m} \hat{Q}^{(m)}(x_t) / M_m$ (a **per-shot** mixture). `rule_s_v4.py` L434–438 instead computes `_logsumexp(num + np.log(comp_weights)) - den`, which is the **fold/sequence-level** mixture $\sum_{k=1}^2 w_k \prod_{t \in F_m} \hat{Q}_k^{(m)}(x_t) / M_m$. Verified empirically on a skewed-marginal test (`eta = (0.672, 0.1994)`): `code_log_e = -11.9596016578`, `fold_level_mix = -11.9596016578` (`diff = 5.68e-14`), whereas `per_shot_mix = -20.0448599469` (**`8.085 nats` discrepancy**). Statistical validity $\mathbb{E}[I_m \mid D^{(m)}] \le 1$ still holds ($\sum_{x_{F_m}} \sum_k w_k \prod_t \hat{Q}_k^{(m)}(x_t) = \sum_k w_k \cdot 1 = 1$), so the proof must be updated to match the implemented fold-level mixture. |
| **Major** | `THEOREM_v4_4.md` L54 vs L89, L131 | **`(C_tau)` on `E_ii` is weaker than Theorem 1's premise:** L54 requires only per-row conditional expectation given $\mathcal{G}$ (`Ex[ f_d - f_j | G ] >= 0`), whereas Theorem 1 (L89) requires the filtration conditional null `Ex[Y_ji(x_t) | F_{t-1}] <= 0 a.s.` (and `F_{t-1}` is not defined in §A.2). Theorem 5 proof (L131) writes `Ex[Y_jd | .] <= 0` without bridging `(C_tau)` to `F_{t-1}`. Requiring rows on `E_ii` to be conditionally independent given $\mathcal{G}$ (or directly assuming $\mathbb{E}[f_d(x_t) - f_j(x_t) \mid \sigma(\mathcal{G}, x_1, \dots, x_{t-1})] \ge 0$ a.s.) closes this gap. |
| **Minor** | `THEOREM_v4_4.md` L27–45, L73, L91, L164, L189–199 | **Incomplete elimination of symbol overloads:** §0 (L27) claims to remove the 8 v4.3.2 overloads (`pi, rho, A, y, b, E, B, r`), defining `m` (L44) as fold index `1..4` or block index. However, `m` is still overloaded as Ville's stopping bound ($\tau_c \wedge m$, L91), match threshold (`G_c(m)`, `m*`, L189–197), and key multiplicity (`m_k`, L199); `r` appears as `r_j(c)` (L199); and `B` appears as the background law in `Qhat^{(m)}` (L73, L140) alongside `"Job B"` (`Sub_B`, L54). |
| **Minor** | `THEOREM_v4_4.md` L13, L17, L87, L113, L125, L135, L153 | **Label collision & out-of-order numbering:** Both `C. Theorem 1` (L13, L87) and `D.1 Lemma 6` (L17, L153) carry the tag `A3.1`. Theorem numbering jumps `1 -> 3 -> 5 -> 4 -> Lemma 6 -> 7` (no Theorem 2; Theorem 5 precedes Theorem 4). |
| **Minor** | `THEOREM_v4_4.md` L123 vs `integrate/out/kfg_null_big.json` | **`C.2 Remark` max-`log G_N` mismatch with `kfg_null_big.json`:** L123 states `maximum log G_N between -7.8 and -4.5 against the threshold +6.9` right before citing `kfg_null_big.json`. That `[-7.8, -4.5]` range is from 2,000-table `kfg_eval.json`, whereas `kfg_null_big.json` (20,000 tables/law) reaches `logE_max = -2.1822` on `K-median` (`-3.2329` `K-layered`, `-3.2536` `K-slow`, `0` alarms). Threshold `+6.9078` remains comfortably safe. |
| **Nit** | `THEOREM_v4_4.md` L195 vs L185, L193 | Theorem 7 writes `Pr(p <= q) <= q` without conditioning `| Rep` (when `AUDIT_BINDING_NOT_SIGMA` holds, L193 refuses to compute `p`). |
| **Nit** | `THEOREM_v4_4.md` L172 | Compares the *per-table* rule-of-three bound `3/360,000 = 8.3e-6` against `9e-6` (the 10-target *campaign* bound; per-table bound is `9e-7`, and the 10-target stressed campaign bound for `36,000` campaigns is `8.3e-5`). |

---

## Lens 2 — `H6` Analyst Isolation & Security Audit

### AST Import & `open()` Closure Verification
Inspected all 5 files in `w18_campaign_v4_4/analyst/` (`analyst_v44.py`, `rule_s_v4.py`, `kfg_v44.py`, `rule_v44_guards.py`, `prereg_rule_s_v4.json`) and `USER_PACKAGE/rule/rule_v44_extras.py`:
- **Imports:** Only Python stdlib (`__future__`, `argparse`, `base64`, `fractions`, `functools.lru_cache`, `hashlib`, `importlib.util`, `itertools`, `json`, `math`, `os`) and `numpy`. **Zero** `scipy`, `qiskit`, `secrets`, `dmsim`, or `joint_dm` imports.
- **`open()` / `exec()` / `compile()` closure:**
  - `analyst_v44.py` L42, L63, L77, L84, L385, L387: opens only pinned registration JSON, allow-list JSON, pinned sibling analyst modules (verified by SHA-256 before `compile`/`exec` at L84), and user-supplied `shots_*.json` / output JSON.
  - `rule_s_v4.py` L196, L213: opens only pinned `prereg_rule_s_v4.json` (refuses unpinned `dict`, verified by raising `ValueError("a dict pre-registration is not pinned; pass the frozen file path")` during our test).
  - `kfg_v44.py`, `rule_v44_guards.py`, `rule_v44_extras.py`: zero file opens or dynamic execution.
- **Hash Verification:**
  - `analyst_allowlist_v4_4.json` `fixed_members`: **6 / 6 match** on-disk SHA-256 (`analyst_v44.py` `c60dfc0a...`, `rule_s_v4.py` `039baf03...`, `prereg_rule_s_v4.json` `cb2b3360...`, `kfg_v44.py` `d4f27eb1...`, `rule_v44_guards.py` `fa4cf75e...`, `analyst_view.json` `b9c31ea2...`).
  - `campaign_v4_4_DRAFT.json` `pins`: **84 / 84 match** on-disk SHA-256 (including all 45 files in `USER_PACKAGE/`).
- **Chain-R Fail-Closed Spot Checks:**
  - `hwlib.score_layout` (L588–664): fails closed (`invalid=True`, `score=None`, `ok=False`, `inside_simulated_region=False`) on missing/NaN/Inf/`<=0`/`>=1` across all 5 qubits and 4 edges.
  - `s4p_order.bind_public_to_record` (L84–98): fails closed on missing `record_<job>.json` or `ibm_job_id` mismatch.
  - `prejob_v44.evaluate` (L186–201): fails closed with `DO_NOT_START` (`P0_CELLS_CORRUPT`) on corrupt `cells_b64` or length mismatch.
  - `s4b_prepare.ALLOWED_OPS` (`s4b_prepare.py` L37) and `isa_audit.py` (L91, 231, 298, 530): consistently allow `delay` (`PRE_ZZ.qasm`'s `delay[32ns] $3;`).

### Findings (Lens 2)

| Severity | Location | Finding & Evidence |
|:--|:--|:--|
| **Minor** | `USER_PACKAGE/guide/ref/s3c_calib.py` L161–165 vs `USER_PACKAGE/protocol44/prejob_v44.py` L186–201 | **`s3c_calib.independent_evaluate` crashes unhandled on malformed `cells_b64` / missing `cells_sha256`:** Unlike `prejob_v44.evaluate` (which catches invalid base64 and emits `P0_CELLS_CORRUPT` / `DO_NOT_START`), `s3c_calib.independent_evaluate` runs `base64.b64decode(r["cells_b64"])` and `r["cells_sha256"]` without `try/except`. Empirically reproduced: invalid base64 raises `binascii.Error: Incorrect padding`; omitted `cells_sha256` raises `KeyError: 'cells_sha256'`. (Does not bypass fail-closed safety since uncaught exception aborts before `SUBMIT_ALLOWED` / `START`, hence Minor.) |
| **Minor** | `analyst/prereg_rule_s_v4.json` L4–5 & `analyst/rule_s_v4.py` L182, L297 | **Stale `v3` identifiers inside pinned analyst artifacts:** `prereg_rule_s_v4.json` L4–5 specifies `"module": "rule_s_v3.py (same directory)"` and `"rule_s_v3.sha256"`; `rule_s_v4.py` L182 docstring says `rule S v3` and L297 error string says `"rule S v3 supports only 'fitted_single'..."`. |
| **Nit** | `USER_PACKAGE/guide/ref/s3c_calib.py` L124, L138 | L138 docstring lists `"mismatch_count_max"` whereas L192–206 implements `"predicate_count_max"` (matching `campaign_v4_4_DRAFT.json`); L124 writes `not (rc.get("hardened") or {}).get("verdict") == "SUBMIT_ALLOWED"` (safe in Python due to `==` > `not` precedence, but parenthesizing avoids ambiguity). |

---

## Lens 3 — Package, Documentation, Freeze & Cross-Boundary Coherence

### Findings (Lens 3)

| Severity | Location | Finding & Evidence |
|:--|:--|:--|
| **Major** | `research/r6_m4_redesign/w18_campaign_v4_4/integrate/tools/probe_recalib_2048.py` L71 & `campaign_v4_4_DRAFT.json` L335–338 vs `research/r10_physics_closure/joint_mc/joint_dm.py` L1338–1340, L1352 | **`PRE_ZZ` 30 kHz insensitivity (`AUC = 0.50487`) is a `probe_recalib_2048` interface bug, not a `JointBranchDM` physics bug:** Both `spec_plus/calibrate_probes.py` and `w18`'s `probe_recalib_2048.py` passed `axes=None` and encoded 30 kHz ZZ as the 4th element `('id', q, 32e-9, 2*pi*zz_hz*32e-9)`. `joint_dm.py` `_compile_tape` L1338–1340 discards `op[3]` (`tape.append((OP_ID, op[1], dur))`), giving `max|dP| = 0.0` (`AUC = 0.50487`, `TPR = 0.004`). Testing `JointBranchDM` directly with its actual ZZ axis interface `axes={"crosstalk": {"zz_khz": 30.0}}` gives **`max|dP| = 0.0551`**, jumping repeat-readout error rate from **`0.01725`** (`~35/2048`) to **`0.07223`** (`~148/2048`, far above `R7_ZZ_PMD.count_threshold = 50`). Thus `campaign_v4_4_DRAFT.json` L337–338 and `THEOREM_v4_4.md` L236 falsely claim `JointBranchDM` ignores idle ZZ phase, leaving `R7`'s ZZ claim unverified under the v4.4 2,048-shot calibration. |
| **Major** | `w18_campaign_v4_4/campaign_v4_4_DRAFT.json` L26, L144–145, L935–940, L1035, L1180–1182, L1424, L1463–1489, L1892–1893 & `freeze/` | **Registration still `DRAFT` with broken SHA-256 self-reference & contradictory v4.3.2 fields:** (1) `campaign_v4_4.json` / `.sha256` do not exist yet; `freeze/WAVE3_TODO.md` does not exist. (2) `DRAFT` L1424 (`theory.v4_2_rule_note.theory_supplement.sha256`) = `7285321b9669f6999bc301b37257586582446241f6e1162523f00dd304a589ab`, contradicting L1410 & L1419 (`88eaf5d9febe1839561773a39d9b66197c434cd8e5b47928396d43419ff5734a`, the true SHA-256 of `THEOREM_v4_4.md`). (3) L144–145 retains `"drawn at the v4.3.2 freeze"` and `"pub_order_seed_v4_3_2.json"` (which `f3_freeze.py` L66–67 does not rewrite even though `f1_seed.py` writes `pub_order_seed_v4_4.json`). (4) Stale numeric constants in prose/constants blocks: L935 `capB_min (= 274 s)` vs `budget.caps.capB_min_s = 256` (L737); L938 `85 s counted` vs v4.4 pre-A reserves `102 s` (`21+10+14+57`); L940 `U_PRE > 35 + 5 s` & L1035 `cap 35 s` vs `cap_PRE = 57`; L1180 `N_CAL_canary: 2048` vs `8192`; L1182 `order_guard_frac: 0.01` vs `0.0`; L1463 `rule S v3`; L1468–1489 `THEOREM_v4_2` section tags; L1892–1893 `37 files` / `37/37` vs `45` files. |
| **Major** | `research/r10_physics_closure/joint_mc/RESULTS.md` L12–16, L40, L49, L54 vs `w18_campaign_v4_4/campaign_v4_4_DRAFT.json` (`guards_v44.R3_MG.p_v15_max = 0.1129`) | **Cross-boundary `R3-MG` honest power collapse under 4-axis `JointBranchDM` (`B3`/`B5`):** `w18`'s single-axis `SPEC+driftlib` envelope sets `p_v15_max = 0.1129` (`0.06793 + 0.045`). Under simultaneous 4-axis physics (`ZZ + phi_cz + Z-detuning`), honest `KF` `cb` register reaches `P(v=15) ~ 0.12–0.26`, triggering `KF_MARGINAL_COLLAPSE` false stops on **`26.9%`** of `Screened_Good_H9s` (`P(success)` drops `0.6466 -> 0.4643`) and **`43.5%`** (`3,406 / 7,822`) of `Typical_H8` (`P(success)` drops `0.6113 -> 0.3336`). Diagnostic `v4.4_kf_v15_recal` in `joint_mc` recovers full power with `0 / 10,000` false certs. (Also `spec_plus/probe_spec_v44.json` still lists `R4 p0_min_threshold = 0.35`, which `w18` lowered to `0.31` after observing `0.35` false-stops 56% of `K-median-x1.5` corners.) |
| **Minor** | `USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md` L150, L532, L613, L699, L784 & `USER_PACKAGE/guide/CHECKLIST_KO.md` L3, L6, L11, L67 | **Stale `v4.3.2` operator instructions inside `USER_PACKAGE/guide/`:** Zero `/Users/topamini`, `record_B.json`, `0.51.0`, or `guide 4.11` occurrences in `USER_PACKAGE/`, **but** stale `37파일` (`CHECKLIST_KO.md` L3) and `PACKAGE OK (37/37)` (`CHECKLIST_KO.md` L11, `OPERATOR_GUIDE_KO.md` L699) contradict `45` files (`OPERATOR_GUIDE_KO.md` L5, L91, L755); `CHECKLIST_KO.md` L67 & `OPERATOR_GUIDE_KO.md` L613 cite `85 s` pre-job window usage instead of v4.4 `102 s` reserves; `OPERATOR_GUIDE_KO.md` L150 states `"v42"` prefix while the same line shows `r6-v44-<attempt id>`; `CHECKLIST_KO.md` L6 & `OPERATOR_GUIDE_KO.md` L784 still quote v4.3.2's `0.20–0.80%` residual false certification despite v4.4 `C6` guards (`0 / 360,000`) and `B5` probes. |
| **Minor** | `USER_PACKAGE/protocol44/{referee_v44.py, budget_v44.py, prejob_v44.py}`, `USER_PACKAGE/rule/RULE_V44_NOTE.md`, `USER_PACKAGE/guide/ref/{s4g_referee.py, s4p_order.py}` | **Stale `v4.3.2` header docstrings/comments across pinned Python modules:** E.g., `referee_v44.py` L1, L3 (`REFEREE wrapper of campaign v4.3.2`), `RULE_V44_NOTE.md` L1, L3, L8 (`캠페인 v4.3.2 고정 패키지`), `hwlib.py` L1 (`v4.3.2`). Cosmetic only (logic uses `v4.4` paths/schemas), though changing headers later alters SHA-256 pins. |
| **Nit** | `integrate/RESULTS.md` L11 & `integrate/tests/t_v44_unit.py` L437 | `integrate/RESULTS.md` L11 mentions `"guide 4.11"` in a historical provenance note (outside `USER_PACKAGE/`, harmless). |

---

## Reproducible Verification Ledger (Executed Commands)

All checks executed read-only with `PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -B`:
1. **`RuleS.log_e_indep_fold` vs Theorem 4 formula:** Confirmed `code_log_e = -11.9596016578`, `fold_level_mix = -11.9596016578` (`diff = 5.68e-14`), `per_shot_mix = -20.0448599469` (`diff = 8.085258`).
2. **`kfg_v44.kfg_log_e`:** Confirmed `EPS_REF=0.1`, `S_CONC=16.0`, `36` partitions, `0.00e+00` permutation difference, and 5,000-draw skewed product-law `mean(E) = 0.0010 <= 1` (`max = 0.5008`).
3. **`RuleS.decide_batch` & `tie_select`:** Exact uniform 8,192 table produces `certified = False`, `d_hat = 9` (1-based key `9` wins `1.5e-13` float tie over key `2` per exact float `argmax`).
4. **AST + Allow-list + Pins:** All 5 `analyst/*.py`/`json` and `USER_PACKAGE/rule/rule_v44_extras.py` free of `scipy`/`qiskit`/`secrets`/`dmsim`; `6/6` allow-list SHA-256s match; `84/84` `DRAFT` pins (`45/45` `USER_PACKAGE`) match.
5. **Fail-Closed Differential (`s3c_calib.independent_evaluate` vs `prejob_v44.evaluate` & `hwlib.score_layout`):** Verified `s3c_calib` raises unhandled `binascii.Error` on corrupt `cells_b64` and `KeyError: 'cells_sha256'` when omitted; verified `hwlib.score_layout` fails closed (`score=None`, `ok=False`) on NaN/out-of-range inputs.
6. **`PRE_ZZ` `JointBranchDM` Differential:** Verified `axes=None` with `('id', q, 32e-9, phase)` gives `max|dP| = 0.0`, while `axes={"crosstalk": {"zz_khz": 30.0}}` gives `max|dP| = 0.0551` and repeat-readout error probability `0.01725 -> 0.07223`.


---

## Wave 3 Re-Verification (Post-Repair Gate 2)

- **Re-Check Date:** 2026-12-08 · **Reviewer:** `nonclaude-challenger` (`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B`)
- **Updated Severity Counts (`w18_campaign_v4_4/`):** **0 Blockers / 0 Majors / 0 Minors / 3 Nits** (all 5 Majors and 7 Minors resolved; remaining 3 Nits are cosmetic historical wording only: pinned module `v4.3.2` header docstrings, `OPERATOR_GUIDE_KO.md` L532 `v4.3.2에서는` phrasing, and `rule_s_v4.py` L184 `"carried over from v3"` docstring note).
- **Note on Out-of-Scope / Pending Freeze:** `campaign_v4_4.json` / `.sha256` remain pending the final `f3_freeze.py` step after Wave 3 sign-off; `research/r10_physics_closure/spec_plus/probe_spec_v44.json` (outside `w18_campaign_v4_4/`) retains its upstream `R4 = 0.35`, superseded in `w18` by `R4 = 0.31` (`THEOREM_v4_4.md` §F item 23).

### Itemized Verification Results
1. **Lens 1 (`THEOREM_v4_4.md` L1–274):**
   - **Theorem 3 / §B.2 vs `rule_s_v4.py` (Major -> FIXED):** §B.2 (L84–97) and Theorem 3 (L145–153) now specify both `k=0` (`uniform`) and `k=1` (`product_d0`) components and the **fold/sequence-level** mixture $I_m = (\sum_{k \in \{0,1\}} w_k \prod_{t \in \mathrm{Fold}_m} \hat{Q}_k^{(m)}(x_t)) / M_m$. Re-verified numerically against `RuleS.log_e_indep_fold`: `code_log_e = -11.9596016578`, `fold_level_mix = -11.9596016578`, `diff = 5.68e-14`.
   - **Filtration `\mathcal{F}_{t-1}` & `(C_tau)` (Major -> FIXED):** §A.2 (L60–65) defines `\mathcal{F}_0 := \mathcal{G}`, `\mathcal{F}_{t-1} := \sigma(\mathcal{G}, x_1, ..., x_{t-1})` and strengthens `(C_tau)` on `E_ii` to `\Ex[ f_{d_tau}(x_t) - f_j(x_t) | \mathcal{F}_{t-1} ] >= 0` a.s., matching Theorem 1 (L109) and Theorem 4 (L163).
   - **Notation, Numbering, Remarks, Corollary & §D.3 (3 Minors, 2 Nits -> FIXED):** Sequential numbering `Theorem 1 -> Corollary 2.1, Theorem 2 -> Theorem 3 -> Theorem 4 -> Theorem 5 -> Lemma 6 -> Theorem 7, Corollary 7.1` (`A3.1` collision removed); `B_blk`, `P_bg^{(k,m)}`, `T_cap`, `ell`, `mu_k`, `rho_j(c)` eliminate `m`/`r`/`B` overloads; `C.2 Remark` (L143) states `kfg_null_big.json` `max log G_N = -2.1822` (`K-median`, `0` alarms); Theorem 7 (L217) includes `| Rep` and `(FIX)`; §D.3 (L194) distinguishes `8.33e-6` per-table vs `<= 8.33e-5` 10-target union.
2. **Lens 2 (`H6` Isolation, Pins & `s3c_calib`):**
   - **AST & Hashes:** `analyst/*.py` (`analyst_v44.py`, `kfg_v44.py`, `rule_s_v4.py`, `rule_v44_guards.py`) remain stdlib + `numpy` only; `analyst_allowlist_v4_4.json` `fixed_members` match **6 / 6**; `campaign_v4_4_DRAFT.json` `pins` match **84 / 84** (with `unit_test_report.json`: `386 / 386`, `ok: True`).
   - **`s3c_calib.independent_evaluate` (Minor -> FIXED):** L161–169 now wraps `base64.b64decode(r["cells_b64"])` and `r["cells_sha256"]` in `try/except (KeyError, TypeError, ValueError)`. Empirically verified: both invalid `cells_b64` and missing `cells_sha256` cleanly return `{'verdict': 'DO_NOT_START', 'reasons': ['P0_CELLS_CORRUPT', ...]}` without crashing.
   - **Stale `v3` identifiers (Minor -> FIXED):** `prereg_rule_s_v4.json` L4–5 updated to `rule_s_v4.py`; `rule_s_v4.py` L297 error string fixed (only benign historical docstring note `"carried over from v3"` at L184 remains).
3. **Lens 3 (`PRE_ZZ`, `R3-MG`, `DRAFT` & Guides):**
   - **`PRE_ZZ` 30 kHz & `p_md` (Major -> FIXED):** `integrate/out/probe_calibration_2048.json` and `DRAFT` `R7_ZZ_PMD` (`mask_any 48`, `count_threshold = 101`, `JointBranchDM(..., spec_plus=True)`) both report **`AUC = 1.0`, `TPR = 1.0`** at `clean_day_FPR = 0.01` for both `ZZ_30kHz` and `p_md_0.05`.
   - **`R3-MG` 4-Axis Compatibility (`kf_p_v15_max = 0.28`, Major -> FIXED):** `rule_v44_guards.py` L128–154 and `analyst_v44.py` L165, L173, L291 propagate `role=role` so `kf_p_v15_max = 0.28` applies strictly when `role == "kf"`, while `target`/`kat` enforce `p_v15_max = 0.1129` (zero security regression).
   - **`campaign_v4_4_DRAFT.json` & Guides Sync (Major + Minor -> FIXED):** `THEOREM_v4_4.md` SHA-256 (`a19aee5b9e53a596dc04dadfab36420a5e91c1e5358a58d19af9b699f12d861f`) matches across `document_sha256`, `supplement.sha256`, and `v4_2_rule_note.theory_supplement.sha256`; `pub_order_seed_v4_4.json`, `capB_min_s = 256`, `prejob_cap_s = 57`, `102 s`, `N_CAL_canary = 8192`, `order_guard_frac = 0.0`, `45/45` synced across `DRAFT`, `CHECKLIST_KO.md` (`0` stale hits), and `OPERATOR_GUIDE_KO.md` (L150, L613, L699, L784 updated).
4. **Hygiene:** Verified zero `__pycache__` / `.pyc` under `w18_campaign_v4_4/`, `verification/v_eval9/`, and `r10_physics_closure/`.
