"""a1_kf_law.py -- PART A numbers for section (A1): the delivered KF law and the near-product bound.

Usage:  python -I -B a1_kf_law.py out/a1_kf_law.json

(1) Ideal (noiseless) delivered KF law, three independent routes:
    (a) closed form  L(u, v) = 1[u = 0] F_16(1/32 - v/16),  F_M(x) = (sin(pi M x) / (M sin(pi x)))^2;
    (b) semiclassical one-control-qubit model of the KF stages: per stage  |0>, H, rz(alpha_s), rz(-omega_s), H,
        measure; alpha_s = 2 pi 2^(3-s) phi (phi = 0 for the a-stages, 1/32 for the b-stages: the W8 kick),
        omega_s = 2 pi sum_{k<s} b_k 2^(k-s-1) (semiclassical inverse-QFT correction inside one register);
        all 2^8 record branches enumerated exactly;
    (c) textbook phase estimation: 4-qubit counting register (1/4) sum_k e^{2 pi i k phi}|k>, inverse DFT matrix.
    Also: the Fejer product formula F_16(x) = prod_{j=0}^{3} cos^2(pi 2^j x); P(v = 0), P(v = 1); the closed value
    1/(256 sin^2(pi/32)); TVD to the KF0 point mass delta_(0,0); exact product form.
(2) Noisy dmsim KF laws (9 SPEC settings; the KF is found in memory by its registered role "kf"; no ID is written):
    mutual information, P(u = 0), and the near-product constant
        rho* = min over product laws pi of max_x P(x) / pi(x)
    bracketed from both sides:
      lower bound (dual):  log rho* >= sum_x w(x) log P(x) + H(w_a) + H(w_b) for EVERY law w on the cells
                           (Gibbs inequality on each marginal); w is improved by exponentiated-gradient ascent and
                           the value is re-evaluated exactly at the final w;
      upper bound (primal): max_x P(x) / (w_a(u) w_b(v)) at the same w (an explicit product law), and the
                           producer's SLSQP value from w13 theory/out/t1_kf_law.json for comparison.
    Then the measure-change bounds alpha * rho^n1 (n1 = 6,144) at alpha2 = 1e-7 and alpha_KF = 1e-3, the rho - 1
    needed for a factor <= 10, and V-proof2's KL bound (N I + ln 2) / ln(1/alpha2).
(3) Class-(ii) margin of the noisy KF laws under the frozen rule S v3 statistic (comparison import of the pinned
    module, read only): max over m of min_{j != m} E_P[f_m - f_j].
Nothing is written outside this directory.  No sealed file is read.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))          # research/r6_m4_redesign
REG = os.path.join(ROOT, "w13_campaign_v4_1", "campaign_v4_1.json")
REG_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
LAWS = os.path.join(ROOT, "w8_hdirect", "out", "laws_dmsim.npz")
T1 = os.path.join(ROOT, "w13_campaign_v4_1", "theory", "out", "t1_kf_law.json")
RULE_DIR = os.path.join(ROOT, "w9_rules3")
SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
            "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
N_T, N0 = 8192, 2048
N1 = N_T - N0
ALPHA2, ALPHA_KF = 1e-7, 1e-3


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fejer(x, M=16):
    x = np.asarray(x, float)
    s = np.sin(np.pi * x)
    num = np.sin(np.pi * M * x)
    near_int = np.abs(x - np.round(x)) < 1e-12
    with np.errstate(divide="ignore", invalid="ignore"):
        val = (num / (M * s)) ** 2
    return np.where(near_int, 1.0, val)


def fejer_product(x, m=4):
    x = np.asarray(x, float)
    out = np.ones_like(x)
    for j in range(m):
        out = out * np.cos(np.pi * (2 ** j) * x) ** 2
    return out


H = np.array([[1, 1], [1, -1]], complex) / math.sqrt(2)


def rz(t):
    return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])


def ipe_law(phi, m=4):
    """semiclassical phase estimation with one control qubit, all 2^m branches, exact."""
    p = np.zeros(1 << m)
    for v in range(1 << m):
        bits = [(v >> s) & 1 for s in range(m)]
        prob = 1.0
        for s in range(m):
            alpha = 2 * math.pi * (2 ** (m - 1 - s)) * phi
            omega = 2 * math.pi * sum(bits[k] * 2.0 ** (k - s - 1) for k in range(s))
            psi = H @ rz(-omega) @ rz(alpha) @ H @ np.array([1, 0], complex)
            prob *= abs(psi[bits[s]]) ** 2
        p[v] = prob
    return p


def qpe_textbook(phi, m=4):
    M = 1 << m
    k = np.arange(M)
    state = np.exp(2j * math.pi * k * phi) / math.sqrt(M)
    idft = np.exp(-2j * math.pi * np.outer(k, k) / M) / math.sqrt(M)   # inverse QFT matrix
    return np.abs(idft @ state) ** 2


def mutual_info(P):
    pa, pb = P.sum(1), P.sum(0)
    m = P > 0
    return float((P[m] * np.log(P[m] / np.outer(pa, pb)[m])).sum())


def entropy(p):
    p = p[p > 0]
    return float(-(p * np.log(p)).sum())


def dual_value(w, lP):
    W = w.reshape(16, 16)
    return float((w * lP).sum() + entropy(W.sum(1)) + entropy(W.sum(0)))


def rho_bracket(P, iters=20000, eta=0.5):
    """lower and upper bound on log rho* (see module doc).  P must be > 0 on all cells."""
    lP = np.log(P).ravel()
    w = P.ravel().copy()
    best_lo, best_w = dual_value(w, lP), w.copy()
    for it in range(iters):
        W = w.reshape(16, 16)
        wa, wb = W.sum(1), W.sum(0)
        g = lP - np.log(np.outer(wa, wb)).ravel() - 2.0        # gradient of the dual objective
        g = g - g.max()
        w = w * np.exp(eta * g)
        w = w / w.sum()
        if it % 50 == 0 or it == iters - 1:
            val = dual_value(w, lP)
            if val > best_lo:
                best_lo, best_w = val, w.copy()
    W = best_w.reshape(16, 16)
    pi = np.outer(W.sum(1), W.sum(0))
    lo = best_lo
    up = float(np.log((P / pi).max()))
    # also the plain product of P's own marginals (upper bound)
    up_marg = float(np.log((P / np.outer(P.sum(1), P.sum(0))).max()))
    return lo, min(up, up_marg), up_marg


def main(out):
    res = {}
    # ---------------------------------------------------------------- (1) ideal law
    v = np.arange(16)
    closed_b = fejer(1 / 32 - v / 16)
    closed_a = fejer(0 - v / 16)
    L = np.outer(closed_a, closed_b)
    ipe_a, ipe_b = ipe_law(0.0), ipe_law(1 / 32)
    tb_a, tb_b = qpe_textbook(0.0), qpe_textbook(1 / 32)
    point = np.zeros((16, 16)); point[0, 0] = 1.0
    res["ideal"] = dict(
        sum=float(L.sum()),
        a_marginal_is_delta0=bool(abs(closed_a[0] - 1) < 1e-15 and np.abs(closed_a[1:]).max() < 1e-15),
        max_diff_closed_vs_semiclassical_b=float(np.abs(closed_b - ipe_b).max()),
        max_diff_closed_vs_semiclassical_a=float(np.abs(closed_a - ipe_a).max()),
        max_diff_closed_vs_textbook_b=float(np.abs(closed_b - tb_b).max()),
        max_diff_closed_vs_textbook_a=float(np.abs(closed_a - tb_a).max()),
        max_diff_fejer_product_formula=float(np.abs(fejer_product(1 / 32 - v / 16) - closed_b).max()),
        product_form_maxdiff=float(np.abs(L - np.outer(L.sum(1), L.sum(0))).max()),
        p_v=[float(x) for x in closed_b],
        p_v0=float(closed_b[0]), p_v1=float(closed_b[1]),
        p_v0_closed_1_over_256sin2=float(1 / (256 * math.sin(math.pi / 32) ** 2)),
        p_v_le1_sum=float(closed_b[0] + closed_b[1]),
        tvd_to_KF0_point_mass=float(0.5 * np.abs(L - point).sum()),
        symmetric_v_to_1_minus_v=float(np.abs(closed_b - closed_b[(1 - v) % 16]).max()),
        stage_kicks_b_rad=[2 * math.pi * 2 ** (3 - s) / 32 for s in range(4)],
    )
    # ---------------------------------------------------------------- (2) noisy KF laws
    if sha256_file(REG) != REG_SHA:
        raise RuntimeError("registration sha256 mismatch")
    reg = json.load(open(REG))
    kf_ids = [p["id"] for p in reg["jobs"][0]["pubs"] if p["role"] == "kf"]
    assert len(kf_ids) == 1
    z = np.load(LAWS)
    t1 = json.load(open(T1))["noisy_KF"]
    sys.path.insert(0, RULE_DIR)
    sys.dont_write_bytecode = True
    import rule_s_v3 as R3                                   # comparison import of the pinned module (read only)
    rs = R3.RuleS(os.path.join(RULE_DIR, "prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)")
    noisy = {}
    for s in SETTINGS:
        P = np.array(z[kf_ids[0] + "|" + s], float)
        P = P / P.sum()
        lo, up, up_marg = rho_bracket(P)
        Ef = rs.f @ P.ravel()
        m = int(np.argmax(Ef))
        margin = float(min(Ef[m] - Ef[j] for j in range(10) if j != m))
        noisy[s] = dict(
            mutual_info_nats=mutual_info(P),
            p_u0=float(P.sum(1)[0]),
            min_cell=float(P.min()),
            log_rho_lower=lo, log_rho_upper=up, log_rho_upper_own_marginals=up_marg,
            rho_minus_1_lower=math.expm1(lo), rho_minus_1_upper=math.expm1(up),
            rho_minus_1_t1_slsqp=float(t1[s]["rho_opt_minus_1"]),
            log10_factor_lower=N1 * lo / math.log(10), log10_factor_upper=N1 * up / math.log(10),
            bound_alpha2_lower=min(1.0, ALPHA2 * math.exp(N1 * lo)),
            bound_alpha2_upper=min(1.0, ALPHA2 * math.exp(N1 * up)),
            bound_alphaKF_lower=min(1.0, ALPHA_KF * math.exp(N1 * lo)),
            bound_alphaKF_upper=min(1.0, ALPHA_KF * math.exp(N1 * up)),
            kl_bound_vproof2=(N_T * mutual_info(P) + math.log(2)) / math.log(1 / ALPHA2),
            f_maximiser_key=m + 1, f_margin_raw=margin,
        )
    need = math.expm1(math.log(10) / N1)
    vals = list(noisy.values())
    res["noisy_KF"] = noisy
    res["summary"] = dict(
        n1=N1,
        mi_range=[min(d["mutual_info_nats"] for d in vals), max(d["mutual_info_nats"] for d in vals)],
        rho_minus_1_lower_range=[min(d["rho_minus_1_lower"] for d in vals), max(d["rho_minus_1_lower"] for d in vals)],
        rho_minus_1_upper_range=[min(d["rho_minus_1_upper"] for d in vals), max(d["rho_minus_1_upper"] for d in vals)],
        rho_minus_1_t1_range=[min(d["rho_minus_1_t1_slsqp"] for d in vals), max(d["rho_minus_1_t1_slsqp"] for d in vals)],
        log10_factor_lower_range=[min(d["log10_factor_lower"] for d in vals), max(d["log10_factor_lower"] for d in vals)],
        bound_alpha2_lower_range=[min(d["bound_alpha2_lower"] for d in vals), max(d["bound_alpha2_lower"] for d in vals)],
        bound_alpha2_upper_range=[min(d["bound_alpha2_upper"] for d in vals), max(d["bound_alpha2_upper"] for d in vals)],
        n_settings_alphaKF_vacuous_by_lower=sum(d["bound_alphaKF_lower"] >= 1.0 for d in vals),
        n_settings_alphaKF_vacuous_by_upper=sum(d["bound_alphaKF_upper"] >= 1.0 for d in vals),
        rho_minus_1_needed_for_factor_10=need,
        all_lower_exceed_needed=all(d["rho_minus_1_lower"] > need for d in vals),
        min_bound_alpha2_certified=min(d["bound_alpha2_lower"] for d in vals),
        kl_bound_range=[min(d["kl_bound_vproof2"] for d in vals), max(d["kl_bound_vproof2"] for d in vals)],
        f_margin_raw_range=[min(d["f_margin_raw"] for d in vals), max(d["f_margin_raw"] for d in vals)],
        p_u0_range=[min(d["p_u0"] for d in vals), max(d["p_u0"] for d in vals)],
    )
    res["inputs"] = dict(registration_sha256=REG_SHA, laws_sha256=sha256_file(LAWS), t1_sha256=sha256_file(T1),
                         rule_module_sha256=sha256_file(os.path.join(RULE_DIR, "rule_s_v3.py")),
                         note="KF found in memory by registered role 'kf'; no ID written")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res["ideal"], indent=1)[:1500])
    print(json.dumps(res["summary"], indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "a1_kf_law.json"))
