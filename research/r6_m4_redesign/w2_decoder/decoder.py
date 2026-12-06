"""decoder.py -- R6/W2 blind decoder, certification rule and evaluation tools for E(F_7) Shor-ECDLP (r = 11).

Blindness contract
  The decoder functions (decode, decode_batch) receive ONLY record counts, r and (m_a, m_b).
  They never receive Q, the true key, or a noise model.  Evaluation helpers (evaluate, n90, ...)
  receive a TRUE outcome distribution only to SAMPLE synthetic counts; the decoding inside them
  is the same blind function.

Model (SPEC section 5)
  P_eta(u, v | d) = eta * P(u, v | d) + (1 - eta) * B(u, v),   d = 1..r-1
  B = outer product of the empirical marginals of the counts (d-independent: the ideal single-register
      marginals do not depend on d, R2 theorem 1, so B carries no key information).
  eta in [0, 1] is a nuisance parameter, eliminated by PROFILE likelihood (maximised separately for
      every candidate d on the same data).  No calibration of eta from other runs is used.

Decision and certification ("profile GLRT")
  L_d   = max_eta sum_x n_x log P_eta(x | d)            (profile log-likelihood)
  L_0   = sum_x n_x log B(x)                            (eta = 0, identical for all d)
  Lam_d = L_d - L_0 >= 0                                (signal log-likelihood ratio)
  d_hat = argmax_d Lam_d,  gap = Lam_(1) - Lam_(2)
  certified  <=>  gap >= max(TAU, G_MIN * N)   (this implies Lam_(1) >= TAU: the signal itself is significant)
  TAU = ln(1e6) + ln(r - 1) = 16.118 nats (same number as the package tau_cert, but now applied to the
  profile statistic); G_MIN = 1e-3 nats/shot is a misspecification floor: evidence that accumulates more
  slowly than G_MIN per shot is never certified, because structured (non-eta-family) noise biases the
  per-shot log-likelihood ranking by up to ~3e-4 nats/shot in the proxies and in R1's gate-level data.
  Robust level "R" (DEFAULT) additionally requires, for every competitor e, the Vuong (1989) statistic
      z_e = sqrt(N) mean(X_e) / sd(X_e) >= Z_V = 5.2,   X_e(x) = log m_hat(x) - log m_e(x) per shot
  (profiled models, empirical mean/sd).  For ANY i.i.d. data law in which competitor e fits at least as well as
  the winner, P(z_e >= 5.2) -> Phi_bar(5.2) = 1e-7 (CLT), so false certification <= 9e-7 without trusting the
  eta-family.  Level "M" (model-based) = gap rule only; it is calibrated for nulls inside / near the eta-family
  but NOT for structured dynamic-circuit noise (s2: up to 3e-4 false certification at 1e4 shots).
  Calibration argument and empirical checks: RESULTS.md section 3, s2_null_calibration.py, s6_misspec.py.

Record convention (dmsim / R1): classical record bit i = ca[i] (i < 4), bit 4+i = cb[i];
  u = sum_i ca[i] 2^i (i < m_a), v = sum_i cb[i] 2^i (i < m_b)  (LSB first; ca[0] is measured first and
  uses the largest constant [2^(m_a-1)]G).
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

R = 11
TAU = math.log(1e6) + math.log(R - 1)          # 16.1181 nats
G_MIN = 1e-3     # nats/shot: misspecification floor; certification threshold = max(TAU, G_MIN * N)
Z_V = 5.2        # robust (Vuong-type) z requirement: 9 * Phi_bar(5.2) = 9.0e-7 <= 1e-6 for ANY i.i.d. data law
RULE = "R"       # default certification level: "R" (robust) or "M" (model-based)
CONFIGS = [(2, 2), (2, 3), (3, 2), (3, 3), (3, 4), (4, 3), (4, 4)]
KEYS = list(range(1, R))


# ============================================================================ ideal model
def fejer(M: int, x: np.ndarray) -> np.ndarray:
    """F_M(x) = (sin(pi M x) / (M sin(pi x)))^2, period 1, F_M(0) = 1."""
    x = np.asarray(x, dtype=float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


@lru_cache(maxsize=None)
def _ideal_joint_cached(d: int, ma: int, mb: int, r: int) -> np.ndarray:
    Ma, Mb = 1 << ma, 1 << mb
    k = np.arange(r)
    fu = fejer(Ma, k[:, None] / r - np.arange(Ma)[None, :] / Ma)                  # (r, Ma)
    fv = fejer(Mb, ((k * d) % r)[:, None] / r - np.arange(Mb)[None, :] / Mb)      # (r, Mb)
    P = fu.T @ fv / r
    P.setflags(write=False)
    return P


def ideal_joint(d: int, ma: int, mb: int, r: int = R) -> np.ndarray:
    """Ideal Shor-ECDLP outcome distribution P[u, v | d], shape (2^ma, 2^mb)."""
    return _ideal_joint_cached(int(d) % r, int(ma), int(mb), int(r))


def ideal_marginals(ma: int, mb: int, r: int = R):
    """d-independent single-register marginals (computed from d = 1)."""
    P = ideal_joint(1, ma, mb, r)
    return P.sum(1), P.sum(0)


@lru_cache(maxsize=None)
def models(ma: int, mb: int, r: int = R) -> np.ndarray:
    """Candidate matrix, shape (r-1, Ma*Mb); row d-1 = ideal_joint(d).ravel()."""
    M = np.stack([ideal_joint(d, ma, mb, r).ravel() for d in range(1, r)])
    M.setflags(write=False)
    return M


# ============================================================================ record conversion
def records_to_uv(P_records_256, ma: int, mb: int, strict: bool = True, tol: float = 1e-12) -> np.ndarray:
    """Map a length-256 vector over classical records (probabilities OR integer counts) to the (u, v) grid.

    record bit i = ca[i], bit 4+i = cb[i]; u = sum_{i<ma} ca[i] 2^i, v = sum_{i<mb} cb[i] 2^i.
    strict: raise if any weight sits on a record with a bit set outside the configuration
    (ca[i], i >= ma or cb[i], i >= mb) -- such weight indicates a bookkeeping / register-mapping error.
    """
    p = np.asarray(P_records_256)
    if p.shape != (256,):
        raise ValueError("expected a length-256 record vector")
    rec = np.arange(256)
    u = rec & ((1 << ma) - 1)
    v = (rec >> 4) & ((1 << mb) - 1)
    bad = ((rec & 15) >> ma) != 0
    bad |= ((rec >> 4) >> mb) != 0
    w_bad = float(np.abs(p[bad]).sum())
    tot = float(np.abs(p).sum())
    if strict and w_bad > tol * max(tot, 1.0):
        raise ValueError(f"weight {w_bad:.3g} on record bits outside (m_a, m_b) = ({ma}, {mb})")
    out = np.zeros((1 << ma, 1 << mb), dtype=p.dtype if np.issubdtype(p.dtype, np.integer) else float)
    np.add.at(out, (u, v), p)
    return out


def uv_to_records(P_uv) -> np.ndarray:
    """Inverse of records_to_uv for a (2^ma, 2^mb) array (puts weight on rec = u | v << 4)."""
    P_uv = np.asarray(P_uv)
    Ma, Mb = P_uv.shape
    out = np.zeros(256, dtype=P_uv.dtype)
    for u in range(Ma):
        for v in range(Mb):
            out[u | (v << 4)] = P_uv[u, v]
    return out


def bitstring_counts_to_uv(counts: dict, ma: int, mb: int, layout: str = "cb ca") -> np.ndarray:
    """Qiskit-style counts {'cbbits cabits': n} (space separated, each register MSB-first, the register
    declared LAST printed FIRST).  layout names the order in the printed key.  Returns integer (Ma, Mb)."""
    out = np.zeros((1 << ma, 1 << mb), dtype=np.int64)
    first, second = layout.split()
    for key, n in counts.items():
        parts = key.split()
        if len(parts) != 2:
            raise ValueError(f"cannot split key {key!r}")
        regs = {first: parts[0], second: parts[1]}
        a = int(regs["ca"], 2)
        b = int(regs["cb"], 2)
        if a >> ma or b >> mb:
            raise ValueError(f"record {key!r} has bits outside (m_a, m_b)")
        out[a, b] += int(n)
    return out


# ============================================================================ profile likelihood core
def _profile_eta(n, B, P, iters: int = 60, tol: float = 1e-11, return_logm: bool = False):
    """Vectorised profile maximisation.

    n: (T, X) counts, B: (T, X) background, P: (D, X) candidate models.
    Returns eta_hat (T, D) in [0, 1] and the profile log-likelihood L (T, D).
    f(eta) = sum_x n_x log(B_x + eta (P_x - B_x)) is concave; safeguarded Newton with a bracket.
    """
    T, X = n.shape
    D = P.shape[0]
    Delta = P[None, :, :] - B[:, None, :]                       # (T, D, X)
    w = n[:, None, :].astype(float)                              # (T, 1, X)
    Bs = B[:, None, :]
    # derivative at 0 and 1 (cells with n=0 contribute nothing; guard 0/0)
    with np.errstate(divide="ignore", invalid="ignore"):
        r0 = np.where(w > 0, Delta / Bs, 0.0)
        r1 = np.where(w > 0, Delta / (Bs + Delta), 0.0)
    g0 = (w * r0).sum(-1)
    g1 = (w * r1).sum(-1)
    eta = np.zeros((T, D))
    lo = np.zeros((T, D))
    hi = np.ones((T, D))
    at1 = g1 >= 0
    eta[at1] = 1.0
    act = (g0 > 0) & (g1 < 0)
    eta[act] = 0.5
    for _ in range(iters):
        if not act.any():
            break
        idx = np.nonzero(act)
        e = eta[idx][:, None]
        Dl = Delta[idx]
        ww = w[idx[0], 0, :]
        den = B[idx[0]] + e * Dl
        with np.errstate(divide="ignore", invalid="ignore"):
            rr = np.where(ww > 0, Dl / den, 0.0)
        f1 = (ww * rr).sum(-1)
        f2 = -(ww * rr * rr).sum(-1)
        e0 = e[:, 0]
        l0 = lo[idx]
        h0 = hi[idx]
        pos = f1 > 0
        l0 = np.where(pos, e0, l0)
        h0 = np.where(pos, h0, e0)
        with np.errstate(divide="ignore", invalid="ignore"):
            en = e0 - f1 / f2
        bad = ~np.isfinite(en) | (en <= l0) | (en >= h0)
        en = np.where(bad, 0.5 * (l0 + h0), en)
        lo[idx] = l0
        hi[idx] = h0
        eta[idx] = en
        done = (np.abs(en - e0) < tol) | ((h0 - l0) < tol)
        a2 = act.copy()
        a2[idx] = ~done
        act = a2
    with np.errstate(divide="ignore"):
        logm = np.where(w > 0, np.log(np.maximum(Bs + eta[:, :, None] * Delta, 1e-300)), 0.0)
    L = (w * logm).sum(-1)
    if return_logm:
        return eta, L, logm
    return eta, L


def background_product(n_uv: np.ndarray) -> np.ndarray:
    """Outer product of empirical marginals; n_uv shape (T, Ma, Mb) -> (T, Ma*Mb)."""
    n_uv = np.asarray(n_uv, dtype=float)
    N = n_uv.sum((1, 2))
    ra = n_uv.sum(2) / N[:, None]
    cb = n_uv.sum(1) / N[:, None]
    return (ra[:, :, None] * cb[:, None, :]).reshape(n_uv.shape[0], -1)


def threshold(N, tau: float = TAU, g_min: float = G_MIN):
    """Certification threshold on the gap for N shots."""
    return np.maximum(tau, g_min * np.asarray(N, dtype=float))


def decode_batch(counts_uv, ma: int, mb: int, r: int = R, tau: float = TAU, candidates=None, g_min: float = G_MIN,
                 z_v: float = Z_V, rule: str = RULE):
    """Blind profile-GLRT decoding of many count tables at once.

    counts_uv: integer array (T, Ma, Mb) (or (Ma, Mb) for a single table).
    Returns dict of arrays: d_hat, gap, lam (T, D) signal LLRs, eta (T, D), z_min (robust statistic),
    certified_M, certified_R, certified (= the requested rule), lam_max, N.
    """
    c = np.asarray(counts_uv)
    if c.ndim == 2:
        c = c[None]
    T, Ma, Mb = c.shape
    assert (Ma, Mb) == (1 << ma, 1 << mb), "count table shape does not match (m_a, m_b)"
    P = models(ma, mb, r)
    ds = np.arange(1, r)
    if candidates is not None:
        sel = np.array([d - 1 for d in candidates])
        P = P[sel]
        ds = ds[sel]
    n = c.reshape(T, -1).astype(float)
    B = background_product(c)
    eta, L, logm = _profile_eta(n, B, P, return_logm=True)
    with np.errstate(divide="ignore"):
        L0 = (n * np.where(n > 0, np.log(np.maximum(B, 1e-300)), 0.0)).sum(-1)
    lam = np.maximum(L - L0[:, None], 0.0)
    order = np.argsort(-lam, axis=1)
    top = np.take_along_axis(lam, order[:, :2], 1)
    gap = top[:, 0] - top[:, 1]
    d_hat = ds[order[:, 0]]
    N = n.sum(-1)
    # misspecification-robust (Vuong-type) z statistic of the winner against every competitor:
    # per-shot log-ratio X = log m_hat(x) - log m_e(x) with the profiled models; z_e = sqrt(N) mean(X) / sd(X)
    sel = logm[np.arange(T), order[:, 0]]                                   # (T, X)
    ns = n * sel
    s1 = ns.sum(-1)                                                          # sum n X_win
    s2 = (ns * sel).sum(-1)                                                  # sum n X_win^2
    c1 = np.matmul(logm, n[:, :, None])[..., 0]                              # sum n log m_e
    c2 = np.matmul(logm * logm, n[:, :, None])[..., 0]                       # sum n log m_e^2
    cx = np.matmul(logm, ns[:, :, None])[..., 0]                             # sum n log m_win log m_e
    m1 = (s1[:, None] - c1) / N[:, None]
    m2 = (s2[:, None] - 2 * cx + c2) / N[:, None]
    sd = np.sqrt(np.maximum(m2 - m1 * m1, 1e-300))
    z = np.sqrt(N)[:, None] * m1 / sd
    z[np.arange(T), order[:, 0]] = np.inf
    z_min = z.min(1)
    cert_M = gap >= threshold(N, tau, g_min)
    cert_R = cert_M & (z_min >= z_v)
    if rule not in ("R", "M"):
        raise ValueError("rule must be 'R' or 'M'")
    return dict(d_hat=d_hat, gap=gap, lam=lam, eta=eta, certified=(cert_R if rule == "R" else cert_M),
                certified_M=cert_M, certified_R=cert_R, lam_max=top[:, 0], N=N, candidates=ds, z_min=z_min)


def decode(counts_uv, ma: int, mb: int, r: int = R, tau: float = TAU, gof: bool = True, g_min: float = G_MIN,
           z_v: float = Z_V, rule: str = RULE) -> dict:
    """Blind decoding of ONE count table (Ma, Mb).  Returns a JSON-friendly dict."""
    c = np.asarray(counts_uv)
    res = decode_batch(c[None], ma, mb, r, tau, g_min=g_min, z_v=z_v, rule=rule)
    d_hat = int(res["d_hat"][0])
    out = dict(d_hat=d_hat, gap=float(res["gap"][0]), certified=bool(res["certified"][0]), rule=rule,
               certified_M=bool(res["certified_M"][0]), certified_R=bool(res["certified_R"][0]),
               z_min=float(res["z_min"][0]), z_v=z_v, tau=tau, g_min=g_min,
               threshold=float(threshold(res["N"][0], tau, g_min)),
               shots=int(res["N"][0]), lam={int(d): float(x) for d, x in zip(res["candidates"], res["lam"][0])},
               eta_hat={int(d): float(x) for d, x in zip(res["candidates"], res["eta"][0])})
    if gof:
        out["gof"] = goodness_of_fit(c, ma, mb, d_hat, out["eta_hat"][d_hat], r)
    return out


def goodness_of_fit(counts_uv, ma, mb, d, eta, r: int = R) -> dict:
    """Deviance of the fitted model (d, eta, product background) vs the saturated model.
    Diagnostic only (chi-square reference valid only when expected counts are >~5 per cell)."""
    from scipy.stats import chi2
    c = np.asarray(counts_uv, dtype=float)
    N = c.sum()
    B = background_product(c[None])[0]
    m = eta * ideal_joint(d, ma, mb, r).ravel() + (1 - eta) * B
    n = c.ravel()
    nz = n > 0
    dev = 2.0 * float((n[nz] * np.log(n[nz] / (N * m[nz]))).sum())
    X = n.size
    dof = X - 1 - ((1 << ma) - 1) - ((1 << mb) - 1) - 1
    return dict(deviance=dev, dof=dof, p_value=float(chi2.sf(dev, dof)), min_expected=float(N * m.min()))


# ============================================================================ evaluation helpers
def sample_counts(Q_uv, shots: int, trials: int, rng) -> np.ndarray:
    q = np.asarray(Q_uv, dtype=float).ravel()
    q = np.maximum(q, 0)
    q = q / q.sum()
    Ma, Mb = np.asarray(Q_uv).shape
    return rng.multinomial(int(shots), q, size=int(trials)).reshape(trials, Ma, Mb)


def evaluate(Q_true_uv, d_star, ma: int, mb: int, shots: int, trials: int = 2000, tau: float = TAU,
             rng=None, batch: int = 2500, r: int = R, g_min: float = G_MIN, z_v: float = Z_V, rule: str = RULE) -> dict:
    """Monte-Carlo performance of the blind decoder on data sampled from Q_true_uv.

    d_star: the key that generated Q_true_uv (None for key-less nulls -> every certification is false).
    Returns P(ML correct), P(certified correct), P(false certified) for the requested rule (+ both levels
    as p_cert_R / p_false_cert_R / p_cert_M / p_false_cert_M) and Wilson 95% upper bounds."""
    rng = np.random.default_rng() if rng is None else rng
    ok = 0
    cnt = {"R": [0, 0], "M": [0, 0]}
    hist = {}
    done = 0
    gaps = []
    while done < trials:
        t = min(batch, trials - done)
        res = decode_batch(sample_counts(Q_true_uv, shots, t, rng), ma, mb, r, tau, g_min=g_min, z_v=z_v)
        right = (res["d_hat"] == d_star) if d_star is not None else np.zeros(t, bool)
        ok += int(right.sum())
        for lv in ("R", "M"):
            c = res["certified_" + lv]
            cnt[lv][0] += int((right & c).sum())
            cnt[lv][1] += int((~right & c).sum())
        for d in np.unique(res["d_hat"]):
            hist[int(d)] = hist.get(int(d), 0) + int((res["d_hat"] == d).sum())
        gaps.append(res["gap"])
        done += t
    g = np.concatenate(gaps)
    cert, fcert = cnt[rule]
    return dict(shots=int(shots), trials=int(trials), rule=rule, tau=tau, g_min=g_min, z_v=z_v, p_ml=ok / trials,
                p_cert=cert / trials, p_false_cert=fcert / trials, n_false_cert=fcert,
                p_false_cert_upper95=wilson_upper(fcert, trials),
                p_cert_R=cnt["R"][0] / trials, p_false_cert_R=cnt["R"][1] / trials, n_false_cert_R=cnt["R"][1],
                p_cert_M=cnt["M"][0] / trials, p_false_cert_M=cnt["M"][1] / trials, n_false_cert_M=cnt["M"][1],
                winner_hist=hist, gap_median=float(np.median(g)))


def wilson_upper(k: int, n: int, z: float = 1.959964) -> float:
    if n == 0:
        return 1.0
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    s = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return min(1.0, (c + s) / den)


def n90(Q_true_uv, d_star, ma: int, mb: int, target: float = 0.9, trials: int = 1000, tau: float = TAU,
        rng=None, n_max: float = 1e9, rel_tol: float = 0.04, n_start=None, r: int = R, g_min: float = G_MIN,
        z_v: float = Z_V, rule: str = RULE) -> dict:
    """Smallest shot count N with P(certified correct) >= target (Monte-Carlo, log-bisection).

    Returns dict(n90, p_at, history).  n90 = inf if not reached by n_max."""
    rng = np.random.default_rng(12345) if rng is None else rng
    hist = []

    def P(N):
        e = evaluate(Q_true_uv, d_star, ma, mb, int(N), trials, tau, rng, r=r, g_min=g_min, z_v=z_v, rule=rule)
        hist.append((int(N), e["p_cert"], e["p_false_cert"]))
        return e["p_cert"]

    if n_start is None:
        a = n90_clt(Q_true_uv, d_star, ma, mb, target, tau, r=r, g_min=g_min, z_v=z_v, rule=rule)["n90_clt"]
        n_start = 8 if not np.isfinite(a) else max(4, int(a))
    N = max(2, int(n_start))
    p = P(N)
    if p >= target:
        hi = N
        lo = N
        while lo > 1:
            lo = max(1, int(lo / 1.6))
            if P(lo) < target:
                break
            hi = lo
        if lo == hi:
            return dict(n90=hi, history=hist)
    else:
        lo = N
        hi = N
        while True:
            hi = int(math.ceil(hi * 1.8))
            if hi > n_max:
                return dict(n90=float("inf"), history=hist)
            if P(hi) >= target:
                break
            lo = hi
    while hi / lo > 1 + rel_tol and hi - lo > 1:
        mid = int(round(math.sqrt(lo * hi)))
        if mid in (lo, hi):
            break
        if P(mid) >= target:
            hi = mid
        else:
            lo = mid
    return dict(n90=int(hi), history=hist)


# ============================================================================ asymptotic analysis
def _profile_dist(Q, P, B):
    """KL projection (population version): maximise sum_x Q_x log(B_x + eta (P_x - B_x)) over eta."""
    q = np.asarray(Q, float).ravel()[None]
    eta, L = _profile_eta(q, np.asarray(B, float).ravel()[None], np.atleast_2d(P))
    return eta[0], L[0]


def projection(Q_uv, ma: int, mb: int, r: int = R) -> dict:
    """Population (infinite-shot) behaviour of the decoder on true distribution Q_uv.

    eta_star[d], expected per-shot profile log-likelihood ell[d] (B = product of Q's marginals),
    the limiting decision argmax_d ell[d] and the per-shot margin to the runner-up."""
    Q = np.asarray(Q_uv, float)
    Q = Q / Q.sum()
    B = np.outer(Q.sum(1), Q.sum(0)).ravel()
    eta, ell = _profile_dist(Q, models(ma, mb, r), B)
    ell0 = float((Q.ravel() * np.log(B)).sum())
    lam = ell - ell0
    order = np.argsort(-lam)
    return dict(eta_star={d: float(eta[d - 1]) for d in range(1, r)},
                lam_per_shot={d: float(lam[d - 1]) for d in range(1, r)},
                limit_decision=int(order[0] + 1), margin_per_shot=float(lam[order[0]] - lam[order[1]]),
                runner_up=int(order[1] + 1))


def n90_clt(Q_true_uv, d_star, ma: int, mb: int, target: float = 0.9, tau: float = TAU, r: int = R,
            g_min: float = G_MIN, z_v: float = Z_V, rule: str = RULE) -> dict:
    """CLT + union-bound estimate of N90 (fast; used for scans, checked against Monte Carlo).

    Per-shot LLR X_d = log Pstar_{d*}(x) - log Pstar_d(x) with Pstar = population KL projections.
    P(fail) ~ sum_{d != d*} Phi_bar((N mu_d - tau) / (sqrt(N) sigma_d)).  Solve P(fail) = 1 - target."""
    from scipy.stats import norm
    Q = np.asarray(Q_true_uv, float).ravel()
    Q = Q / Q.sum()
    Qm = Q.reshape((1 << ma), (1 << mb))
    B = np.outer(Qm.sum(1), Qm.sum(0)).ravel()
    P = models(ma, mb, r)
    eta, _ = _profile_dist(Q, P, B)
    M = eta[:, None] * P + (1 - eta[:, None]) * B[None]
    logM = np.log(M)
    i = d_star - 1
    mus, sds = [], []
    for j in range(r - 1):
        if j == i:
            continue
        x = logM[i] - logM[j]
        mu = float(Q @ x)
        sd = math.sqrt(max(float(Q @ (x - mu) ** 2), 1e-300))
        mus.append(mu)
        sds.append(sd)
    mus = np.array(mus)
    sds = np.array(sds)
    if (mus <= 0).any():
        return dict(n90_clt=float("inf"), mu_min=float(mus.min()), eta_star=float(eta[i]))

    zz = z_v if rule == "R" else 0.0

    def fail(N):
        thr = np.maximum(max(tau, g_min * N), zz * sds * np.sqrt(N))
        return float(norm.sf((N * mus - thr) / (np.sqrt(N) * sds)).sum())

    if mus.min() <= g_min:
        return dict(n90_clt=float("inf"), mu_min=float(mus.min()), eta_star=float(eta[i]))
    lo, hi = 1.0, 2.0
    while fail(hi) > 1 - target:
        hi *= 2
        if hi > 1e15:
            return dict(n90_clt=float("inf"), mu_min=float(mus.min()), eta_star=float(eta[i]))
    for _ in range(80):
        mid = math.sqrt(lo * hi)
        if fail(mid) > 1 - target:
            lo = mid
        else:
            hi = mid
    return dict(n90_clt=hi, mu_min=float(mus.min()), eta_star=float(eta[i]))


def kl_min_ideal(d: int, ma: int, mb: int, r: int = R):
    P = ideal_joint(d, ma, mb, r).ravel()
    best, arg = float("inf"), None
    for e in range(1, r):
        if e == d:
            continue
        Qe = ideal_joint(e, ma, mb, r).ravel()
        kl = float((P * (np.log(P) - np.log(Qe))).sum())
        if kl < best:
            best, arg = kl, e
    return best, arg


# ============================================================================ synthetic noise proxies
def gd_proxy(d: int, ma: int, mb: int, lam: float, r: int = R) -> np.ndarray:
    """Global depolarizing proxy: lam * P_d + (1 - lam) * uniform."""
    P = ideal_joint(d, ma, mb, r)
    return lam * P + (1 - lam) / P.size


def bitflip_channel(Q_uv, ma: int, mb: int, p01: float, p10: float) -> np.ndarray:
    """Apply an independent asymmetric classical flip channel to every record bit:
    0 -> 1 with prob p01, 1 -> 0 with prob p10 (readout asymmetry / T1 decay during measurement)."""
    K = np.array([[1 - p01, p10], [p01, 1 - p10]])            # K[out, in]
    Q = np.asarray(Q_uv, float)
    Ma, Mb = Q.shape
    # all bits get the same kernel, so the kron order is irrelevant
    def kern(m):
        Kf = np.ones((1, 1))
        for _ in range(m):
            Kf = np.kron(K, Kf)       # bit i of the integer = i-th kron factor from the right
        return Kf
    Ka, Kb = kern(ma), kern(mb)
    return Ka @ Q @ Kb.T


def biased_product(ma: int, mb: int, beta: float) -> np.ndarray:
    """Product background in which every record bit is 1 with probability beta."""
    def marg(m):
        x = np.arange(1 << m)
        ones = np.array([bin(t).count("1") for t in x])
        return beta ** ones * (1 - beta) ** (m - ones)
    return np.outer(marg(ma), marg(mb))


def t1_proxy(d: int, ma: int, mb: int, lam: float, beta: float = 0.45, p01: float = 0.01, p10: float = 0.03,
             r: int = R) -> np.ndarray:
    """T1-biased proxy: [lam * P_d + (1 - lam) * B_beta] followed by an asymmetric flip channel on every bit.
    The flip channel also distorts the signal part, so the result is NOT exactly in the eta-family
    (structured misspecification)."""
    Q = lam * ideal_joint(d, ma, mb, r) + (1 - lam) * biased_product(ma, mb, beta)
    return bitflip_channel(Q, ma, mb, p01, p10)


def inverse_mod(d: int, r: int = R) -> int:
    return pow(int(d), -1, r)


# ============================================================================ false-certification analytics
def chernoff_boundary_tail(t, K: int = R - 1):
    """Asymptotic bound on P(max_d Lam_d >= t) under a product null (all candidate families meet at eta = 0):
    each profile LLR -> (1/2) max(Z_d, 0)^2 with Z_d ~ N(0, 1) (Chernoff 1954 boundary case), union over K."""
    from scipy.stats import norm
    return K * norm.sf(np.sqrt(2.0 * np.asarray(t, float)))


def misspec_certificate(Q_true_uv, d_true, ma: int, mb: int, tau: float = TAU, g_min: float = G_MIN,
                        r: int = R, n_grid=None, z_v: float = Z_V, rule: str = RULE) -> dict:
    """Semi-analytic false-certification estimate for data from a (possibly misspecified) distribution Q_true_uv
    generated by key d_true.  Uses population KL projections Pstar_e (eta*_e, B = product of Q's marginals):
    per-shot drift w_e = E_Q[log Pstar_e - log Pstar_true] and sd s_e; then
    P(false cert at N) <~ sum_{e != d_true} Phi_bar((thr_e(N) - N w_e) / (sqrt(N) s_e)), maximised over N,
    thr_e(N) = max(TAU, G_MIN N) for rule M and additionally >= Z_V s_e sqrt(N) for rule R.
    (CLT on fixed projections: ignores the O(1) profile/plug-in fluctuations -- checked by Monte Carlo.)"""
    from scipy.stats import norm
    Q = np.asarray(Q_true_uv, float).ravel()
    Q = Q / Q.sum()
    Qm = Q.reshape(1 << ma, 1 << mb)
    B = np.outer(Qm.sum(1), Qm.sum(0)).ravel()
    P = models(ma, mb, r)
    eta, _ = _profile_dist(Q, P, B)
    logM = np.log(eta[:, None] * P + (1 - eta[:, None]) * B[None])
    i = d_true - 1
    ws, ss = [], []
    for j in range(r - 1):
        if j == i:
            continue
        x = logM[j] - logM[i]
        w = float(Q @ x)
        ws.append(w)
        ss.append(math.sqrt(max(float(Q @ (x - w) ** 2), 1e-300)))
    ws = np.array(ws)
    ss = np.array(ss)
    if n_grid is None:
        n_grid = np.unique(np.round(np.logspace(0, 9, 400)).astype(np.int64))
    best = 0.0
    argN = None
    zz = z_v if rule == "R" else 0.0
    for N in n_grid:
        thr = np.maximum(threshold(N, tau, g_min), zz * ss * np.sqrt(N))
        p = float(norm.sf((thr - N * ws) / (np.sqrt(N) * ss)).sum())
        if p > best:
            best, argN = p, int(N)
    return dict(max_drift_wrong=float(ws.max()), worst_wrong=int(np.delete(np.arange(1, r), i)[np.argmax(ws)]),
                p_false_cert_max=best, at_shots=argN, eta_star=float(eta[i]))


def dispersion(Q_uv, d_true, ma: int, mb: int, r: int = R) -> dict:
    """Variance-to-drift ratio of the per-shot log-likelihood ratio between the true key and its runner-up
    at the population KL projections: phi = Var_Q[X] / (2 E_Q[X]), X = log Pstar_true - log Pstar_runnerup.
    phi ~ 1 when the eta-family is correct and the two models are close (the LR link E[exp(-X)] = 1);
    phi >> 1 flags structured misspecification (rule M unsafe, rule R needed).  phi < 0: wrong limit decision.
    The same quantity can be estimated on KAT data (known key) from counts: see kat_dispersion()."""
    Q = np.asarray(Q_uv, float).ravel()
    Q = Q / Q.sum()
    Qm = Q.reshape(1 << ma, 1 << mb)
    B = np.outer(Qm.sum(1), Qm.sum(0)).ravel()
    P = models(ma, mb, r)
    eta, _ = _profile_dist(Q, P, B)
    logM = np.log(eta[:, None] * P + (1 - eta[:, None]) * B[None])
    i = d_true - 1
    best = None
    for j in range(r - 1):
        if j == i:
            continue
        x = logM[i] - logM[j]
        mu = float(Q @ x)
        if best is None or mu < best[0]:
            best = (mu, float(Q @ (x - mu) ** 2), j + 1)
    mu, var, e = best
    return dict(runner_up=e, margin=mu, var=var, phi=(var / (2 * mu) if mu != 0 else float("inf")))


def kat_dispersion(counts_uv, k: int, ma: int, mb: int, r: int = R) -> dict:
    """Empirical dispersion on KNOWN-ANSWER data (key k): profiled models on the KAT counts, runner-up = the
    competitor with the smallest Lam gap to k; phi_hat = sd^2 / (2 mean) of the per-shot log ratio."""
    c = np.asarray(counts_uv)
    n = c.reshape(-1).astype(float)
    B = background_product(c[None])
    eta, L, logm = _profile_eta(n[None], B, models(ma, mb, r), return_logm=True)
    lam = L[0]
    i = k - 1
    others = [j for j in range(r - 1) if j != i]
    j = min(others, key=lambda t: lam[i] - lam[t])
    N = n.sum()
    x = logm[0, i] - logm[0, j]
    m1 = float((n * x).sum() / N)
    var = float((n * x * x).sum() / N - m1 * m1)
    return dict(runner_up=j + 1, gap=float(lam[i] - lam[j]), mean=m1, var=var,
                phi_hat=(var / (2 * m1) if m1 > 0 else float("inf")), eta_hat=float(eta[0, i]), shots=int(N))
