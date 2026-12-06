# W2 decoder library — API (`decoder.py`, `proxies.py`)

Import (other tracks; never copy or edit the files):

```python
import sys
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w2_decoder")
import decoder as D          # numpy + scipy only
import proxies as PX         # optional; needs ../../r1_qasm_audit (dmsim, r1lib) -- added to sys.path by itself
```

Run scripts with `/Users/topamini/code/양자연구/.venv/bin/python -I <script>`.

## Constants

| name | value | meaning |
|---|---|---|
| `D.R` | 11 | group order |
| `D.TAU` | ln(1e6)+ln(10) = 16.1181 | base certification threshold (nats) on the profile-LLR gap |
| `D.G_MIN` | 1e-3 | misspecification floor (nats/shot); the threshold is `max(TAU, G_MIN*N)` |
| `D.Z_V` | 5.2 | robust (Vuong-type) z requirement of rule R; 9·Φ̄(5.2) = 9.0e-7 |
| `D.RULE` | "R" | default certification level (R = robust; M = model-based) |
| `D.CONFIGS` | [(2,2),(2,3),(3,2),(3,3),(3,4),(4,3),(4,4)] | SPEC section 4 |
| `D.KEYS` | 1..10 | candidate keys |

## Record conversion (convention: `ca[i]` -> record bit i, `cb[i]` -> record bit 4+i, for every (m_a, m_b))

* `D.records_to_uv(P_records_256, ma, mb, strict=True)` -> array `(2**ma, 2**mb)`.
  Accepts probabilities or integer counts over the 256 records (e.g. `dmsim.BranchDM(...).probs256()`).
  `u = sum_{i<ma} ca[i] 2^i`, `v = sum_{i<mb} cb[i] 2^i`. With `strict=True` it raises `ValueError` if any weight
  sits on `ca[i]` with `i >= ma` or `cb[i]` with `i >= mb` (bookkeeping / register-mapping error, e.g. a record-level
  a/b transposition in an asymmetric config).
* `D.uv_to_records(P_uv)` inverse (weight on `rec = u | v<<4`).
* `D.bitstring_counts_to_uv(counts, ma, mb, layout="cb ca")` for qiskit-style keys `"<cb bits> <ca bits>"`
  (each register MSB first). Check the layout of your own result object; the function only splits on the space.

## Ideal model

* `D.ideal_joint(d, ma, mb, r=11)` -> `P[u, v | d]`, shape `(2**ma, 2**mb)` (read-only cached array).
* `D.ideal_marginals(ma, mb)` -> `(p_a, p_b)` (d-independent; exactly uniform for a 2- or 3-bit register at r = 11).
* `D.models(ma, mb)` -> `(10, Ma*Mb)` matrix of all candidates.
* `D.kl_min_ideal(d, ma, mb)` -> `(KL_min, closest_key)`.
* `D.inverse_mod(d)` -> `d^-1 mod 11`.

## Blind decoding (counts only; never Q, never the true key)

* `D.decode(counts_uv, ma, mb, rule="R")` -> dict for ONE table:
  `d_hat, gap, certified (requested rule), certified_R, certified_M, z_min, z_v, threshold, tau, g_min, shots,
  lam{d: Lam_d}, eta_hat{d: eta_d}, gof{deviance, dof, p_value, min_expected}`.
  `gof` is a diagnostic only (the chi-square reference is valid only when the expected counts are >~ 5 per cell).
* `D.decode_batch(counts (T, Ma, Mb), ma, mb, tau=D.TAU, g_min=D.G_MIN, z_v=D.Z_V, rule="R")` -> dict of arrays
  `d_hat (T,), gap (T,), lam (T,10), eta (T,10), z_min (T,), certified, certified_R, certified_M (T,), N (T,)`.
  Vectorised; ~0.5-1 s per 2,500 tables at (4,4) on an idle machine.
* `D.threshold(N)` -> `max(TAU, G_MIN*N)`.

Model: `P_eta(u,v|d) = eta P(u,v|d) + (1-eta) B(u,v)`, `B` = outer product of the empirical marginals of the
same counts; `eta in [0,1]` profiled separately for each candidate; `Lam_d = max_eta LL_d(eta) - LL(B)`;
`d_hat = argmax Lam_d`; `gap = Lam_(1) - Lam_(2)`.
* rule M (model-based): certified iff `gap >= max(TAU, G_MIN*N)`.
* rule R (robust, DEFAULT): rule M AND `z_min >= Z_V`, where for every competitor e
  `z_e = sqrt(N) mean(X_e)/sd(X_e)`, `X_e(x) = log m_dhat(x) - log m_e(x)` with the profiled models, mean/sd over the
  observed shots (Vuong 1989 non-nested test). Use rule R for any claim of "false certification <= 1e-6";
  rule M is only safe when the eta-family is adequate (see `D.dispersion`, `D.kat_dispersion`).

## Evaluation (the true distribution is used ONLY to sample synthetic counts)

* `D.evaluate(Q_true_uv, d_star, ma, mb, shots, trials=2000, rng=None, rule="R")` ->
  `p_ml, p_cert, p_false_cert, n_false_cert, p_false_cert_upper95` (requested rule) plus
  `p_cert_R, p_false_cert_R, n_false_cert_R, p_cert_M, p_false_cert_M, n_false_cert_M, winner_hist, gap_median`.
  `d_star=None` for key-less nulls (every certification counts as false).
* `D.n90(Q_true_uv, d_star, ma, mb, target=0.9, trials=1000, rng=None, n_max=1e9, rel_tol=0.04, rule="R")` ->
  `{"n90": int or inf, "history": [(N, p_cert, p_false), ...]}`. Monte-Carlo log-bisection; `target=0.99` gives N99.
* `D.n90_clt(Q_true_uv, d_star, ma, mb, rule="R")` -> fast CLT+union estimate (`n90_clt`, `mu_min`, `eta_star`);
  ratio to Monte Carlo 0.73..3.6 (median 1.37) in s3; inf when the expected per-shot margin is <= G_MIN or the limit
  decision is wrong. Use it for scans, Monte Carlo (`D.n90`) for reported numbers.
* `D.projection(Q_uv, ma, mb)` -> infinite-shot behaviour: `eta_star{d}`, `lam_per_shot{d}`, `limit_decision`,
  `margin_per_shot`, `runner_up`. **Use this on every noisy distribution you produce**: if
  `limit_decision != true key` the decoder is inconsistent for that circuit/noise (misspecification), and if
  `margin_per_shot < G_MIN` the design can never be certified.
* `D.misspec_certificate(Q_uv, d_true, ma, mb, rule="R")` -> semi-analytic max over N of the false-certification
  probability (CLT on the KL projections), `max_drift_wrong` (per-shot drift towards the worst wrong key).
* `D.dispersion(Q_uv, d_true, ma, mb)` -> `phi = Var[X]/(2 E[X])` for true key vs runner-up (population). phi ~ 1
  (GD proxies: 0.56..1.34) means the eta-family is adequate; phi >> 1 (R1 gate-level data: 2..1258) means
  structured misspecification; phi < 0 means the decoder converges to a wrong key.
* `D.kat_dispersion(counts_uv, k, ma, mb)` -> the same estimated from KAT counts with known key k (`phi_hat`,
  `eta_hat`, `gap`, `runner_up`).
* `D.chernoff_boundary_tail(t, K=10)` -> asymptotic `K * Phi_bar(sqrt(2 t))` null tail.
* `D.wilson_upper(k, n)` -> Wilson 95 % upper bound.

## Synthetic proxies (placeholders until W4's real distributions)

* `D.gd_proxy(d, ma, mb, lam)` = `lam P_d + (1-lam) U`.
* `D.t1_proxy(d, ma, mb, lam, beta=0.45, p01=0.01, p10=0.03)` = asymmetric bit-flip channel on every record bit
  applied to `lam P_d + (1-lam) B_beta`.
* `D.bitflip_channel(Q_uv, ma, mb, p01, p10)`, `D.biased_product(ma, mb, beta)`.
* `PX.dynamic_proxy(d, ma, mb, cz_stage, setting="K-median", variant="local"|"global", swap=False, return_records=False)`:
  semi-exact dynamic circuit on R1's `dmsim.BranchDM` with IDEAL controlled translations, per-stage gate noise
  scaled by `cz_stage`, thermal relaxation, MCM assignment error with feed-forward, conditional reset.
  `setting` in `PX.SETTINGS` (`K-median`, `K-layered`, `K-good`, `K-slow`, `noiseless`). `swap=True` builds the
  compile-time G<->Q swap. Returns `P[u,v]` (and the 256-record vector and duration in s with `return_records`).
* `PX.semiclassical_k_model(d, ma, mb)`: textbook per-eigenmode model (independent check).

## Rules for users (W4/W5)

1. Decode with `D.decode` / `D.decode_batch` only; do not pass any key-dependent information.
2. Fix the shot count per circuit in advance. If you look at the data more than once (sequential stopping), add
   `ln(number_of_looks)` to `tau` (Bonferroni over looks).
3. Run `D.projection`, `D.dispersion` and `D.misspec_certificate(..., rule="R")` on every real noisy distribution
   (W4): report `limit_decision` (must equal the true key), `margin_per_shot` (must exceed ~2*G_MIN for the design
   to be certifiable), `phi`, and the certificate (must be <= 1e-6).
4. Use rule R (default) for N90 / campaign numbers; quote rule M only as a model-based lower bound.
5. KAT protocol: see RESULTS.md section 6.
