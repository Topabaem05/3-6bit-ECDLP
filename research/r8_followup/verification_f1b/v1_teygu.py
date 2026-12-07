"""V-F1b / RE-TEYGU independent recomputation.

usage: python -I v1_teygu.py <LIVE_QPU_RESULTS.json> <out.json> [mc_reps=200000] [rs_reps=300]

Everything is recomputed from the published summary JSON and from the circuit definition read as text
(run_live_ibm_stage8_metal.py lines 62-165, 405-463). No TEYGU code is imported or executed.
"""
from __future__ import annotations

import itertools
import json
import math
import sys
import time

import numpy as np
from scipy.optimize import linprog

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import vrs  # noqa: E402

P = 13


# ---------------------------------------------------------------- curve (own arithmetic)
def ec_add(A, Bp):
    if A is None:
        return Bp
    if Bp is None:
        return A
    x1, y1 = A
    x2, y2 = Bp
    if x1 == x2 and (y1 + y2) % P == 0:
        return None
    if A == Bp:
        lam = 3 * x1 * x1 * pow(2 * y1, -1, P) % P
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P) % P
    x3 = (lam * lam - x1 - x2) % P
    return (x3, (lam * (x1 - x3) - y1) % P)


def ec_mul(k, A):
    R = None
    for _ in range(k):
        R = ec_add(R, A)
    return R


def enumerate_points():
    pts = [None]
    for x in range(P):
        for y in range(P):
            if (y * y - x ** 3 - 7) % P == 0:
                pts.append((x, y))
    return pts


# ---------------------------------------------------------------- ideal law by direct state vector
def ideal_law(pts, G, Q):
    """P(u, v, label): |a>|[a]G> (a<4), H on b (b<4), controlled +Q, +2Q, inverse QFT_4 on a and b."""
    lab = {p: i for i, p in enumerate(pts)}
    w = np.exp(-2j * np.pi / 4)
    amp = np.zeros((4, 4, 8), dtype=complex)
    for a in range(4):
        for b in range(4):
            Pt = ec_add(ec_mul(a, G), ec_mul(b, Q))
            r = lab[Pt]
            for u in range(4):
                for v in range(4):
                    amp[u, v, r] += 0.25 * 0.25 * w ** (a * u + b * v)
    return np.abs(amp) ** 2


def template_formula(N=7, Ma=4, Mb=4):
    """Their template formula (lines 139-148) re-implemented from the text."""
    T = {}
    for d in range(1, N):
        amp = np.zeros((N, Ma, Mb), dtype=complex)
        for a in range(Ma):
            for b in range(Mb):
                amp[(a + b * d) % N, a, b] = 1.0 / math.sqrt(Ma * Mb)
        q = np.fft.ifft2(amp, axes=(1, 2), norm="ortho")
        T[d] = np.sum(np.abs(q) ** 2, axis=0)
    return T


def score_table(T):
    """f_d(u,v) = log(0.85*T'_d + 0.15/16 + 1e-12), T'_d(0,0)=0 (decoder lines 151-165). Returns (6, 16)."""
    F = np.zeros((6, 16))
    for d in range(1, 7):
        t = T[d].copy()
        t[0, 0] = 0.0
        F[d - 1] = np.log(0.85 * t + 0.15 / 16 + 1e-12).ravel()
    return F


CELLS15 = [c for c in range(16) if c != 0]  # cell = 4u + v, drop (0,0)


def decide_keys(counts16, F, tol=1e-9):
    """counts16: (R,16). argmax_d of sum counts*F over cells != (0,0); ties (relative tol) -> smaller key."""
    S = counts16[:, CELLS15] @ F[:, CELLS15].T  # (R,6)
    mx = S.max(axis=1, keepdims=True)
    tie = S >= mx - tol * np.maximum(1.0, np.abs(mx))
    first = np.argmax(tie, axis=1)
    ntie = tie.sum(axis=1)
    return first + 1, ntie


def mutual_info(joint):
    joint = joint / joint.sum()
    px = joint.sum(axis=1, keepdims=True)
    py = joint.sum(axis=0, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(joint > 0, joint * np.log(joint / (px * py)), 0.0)
    return float(t.sum())


def main(path, out, mc_reps=200000, rs_reps=300):
    t0 = time.time()
    res = {"input": path}
    J = json.load(open(path))
    rows = J["exp1_live_q_only_ef13_blind"]["rows"]
    shots = J["shots_per_circuit"]

    # ------------------------------------------------ 1. curve, labels, Q check
    pts = enumerate_points()
    G = pts[1]
    idx_of_label = {}
    for k in range(7):
        idx_of_label[pts.index(ec_mul(k, G))] = k
    res["points"] = [str(p) for p in pts]
    res["label_to_group_index"] = {str(l): idx_of_label[l] for l in range(7)}
    res["labels_equal_group_index"] = all(idx_of_label[l] == l for l in range(7))
    res["Q_equals_dG_all_rows"] = all(ec_mul(r["true_d"], G) == tuple(r["public_Q"]) for r in rows)
    res["true_d_order"] = [r["true_d"] for r in rows]
    res["pred_equals_true_filtered"] = [r["filtered_pred_d"] == r["true_d"] for r in rows]
    res["pred_equals_true_unfiltered"] = [r["unfiltered_pred_d"] == r["true_d"] for r in rows]

    # ------------------------------------------------ 2. ideal laws, template check, information
    laws = {d: ideal_law(pts, G, ec_mul(d, G)) for d in range(1, 7)}
    Tf = template_formula()
    Tsv = {d: laws[d].sum(axis=2) for d in laws}
    res["max_abs_template_vs_statevector"] = float(max(np.abs(Tf[d] - Tsv[d]).max() for d in laws))
    res["label7_ideal_prob"] = float(max(laws[d][:, :, 7].sum() for d in laws))
    # information with uniform prior on keys
    def I_key(marg_fn):
        Pj = np.array([marg_fn(laws[d]).ravel() for d in range(1, 7)]) / 6.0
        return mutual_info(Pj)
    res["I_key_full_nats"] = I_key(lambda L: L)
    res["I_key_uv_nats"] = I_key(lambda L: L.sum(axis=2))
    res["I_key_point_nats"] = I_key(lambda L: L.sum(axis=(0, 1)))
    res["H_key_nats"] = math.log(6)
    # d vs 7-d templates differ only in odd-odd cells
    diffcells = {}
    for d in (1, 2, 3):
        dif = np.abs(Tsv[d] - Tsv[7 - d]) > 1e-12
        diffcells[f"{d}vs{7-d}"] = [(int(u), int(v)) for u, v in zip(*np.nonzero(dif))]
    res["cells_where_d_and_7minus_d_differ"] = diffcells

    F = score_table(Tf)  # their formula (float behaviour as in their code)
    Fsv = score_table(Tsv)
    res["max_abs_F_formula_vs_sv"] = float(np.abs(F - Fsv).max())

    # ------------------------------------------------ 3. single-shot structure
    # single-cell decisions with exact-tie rule (tol) -> smaller key
    one = np.eye(16)
    dec1, nt1 = decide_keys(one, F)
    table = {int(c): int(dec1[c]) for c in CELLS15}
    res["single_cell_decision"] = {f"({c//4},{c%4})": table[c] for c in CELLS15}
    res["single_cell_count_per_key"] = {k: sum(1 for c in CELLS15 if table[c] == k) for k in range(1, 7)}
    res["single_cell_ties"] = int(sum(1 for c in CELLS15 if nt1[c] > 1))
    hit = {}
    for d in range(1, 7):
        Puv = Tsv[d].ravel().copy()
        Puv[0] = 0
        Puv /= Puv.sum()
        hit[d] = float(sum(Puv[c] for c in CELLS15 if table[c] == d))
    res["ideal_single_shot_hit_rate"] = hit
    res["ideal_single_shot_mean"] = float(np.mean(list(hit.values())))
    res["ideal_single_shot_mean_miss"] = 1 - res["ideal_single_shot_mean"]
    res["published_mean_single_shot_hit_pct"] = J["exp1_live_q_only_ef13_blind"]["mean_single_shot_hit_pct"]
    # smoothed-template mass and uniform-data expected score
    mass = {}
    unif_score = {}
    for d in range(1, 7):
        t = Tf[d].copy()
        t[0, 0] = 0
        sm = 0.85 * t + 0.15 / 16
        mass[d] = float(sm.ravel()[CELLS15].sum())
        unif_score[d] = float(F[d - 1, CELLS15].mean())
    res["smoothed_template_mass_15cells"] = mass
    res["expected_score_uniform15"] = unif_score

    # ------------------------------------------------ 4. distribution-free tests
    perms = list(itertools.permutations(range(6)))
    fixed = np.array([sum(1 for i, p in enumerate(pp) if p == i) for pp in perms])
    res["randomization_fixed_point_distribution"] = {int(k): int((fixed == k).sum()) for k in range(7)}
    res["p_joint_6of6_randomization"] = 1 / 720
    res["p_joint_6of6_iid_bound"] = 6.0 ** -6
    res["p_single_key_randomization"] = 1 / 6

    # ------------------------------------------------ 5. their criterion under noise (MC)
    rng = np.random.default_rng(20261207)
    outcomes = np.arange(128)
    u_of = outcomes & 3
    v_of = (outcomes >> 2) & 3
    st_of = (outcomes >> 4) & 7
    keep = st_of < 7
    cell_of = 4 * u_of + v_of

    def to_cells(cnt128):
        C16 = np.zeros((cnt128.shape[0], 16))
        for o in range(128):
            if keep[o]:
                C16[:, cell_of[o]] += cnt128[:, o]
        return C16

    noise_res = {}
    for name, p1 in [("uniform128", None), ("bitflip_p0.20", 0.20), ("bitflip_p0.35", 0.35)]:
        if p1 is None:
            pr = np.full(128, 1 / 128)
        else:
            bits = (outcomes[:, None] >> np.arange(7)[None, :]) & 1
            pr = np.prod(np.where(bits == 1, p1, 1 - p1), axis=1)
        dist = np.zeros(7)
        ties = 0
        done = 0
        B = 20000
        while done < mc_reps:
            b = min(B, mc_reps - done)
            cnt = rng.multinomial(shots, pr, size=b)
            dk, nt = decide_keys(to_cells(cnt), F)
            dist += np.bincount(dk, minlength=7)
            ties += int((nt > 1).sum())
            done += b
        pi = dist[1:] / mc_reps
        pass_rate = {r["true_d"]: float(pi[r["true_d"] - 1]) for r in rows}
        noise_res[name] = {"decoder_output_dist": {k: float(pi[k - 1]) for k in range(1, 7)},
                           "pass_rate_by_true_key": pass_rate,
                           "expected_correct_of_6": float(sum(pass_rate.values())),
                           "P_6of6_exact_product": float(np.prod(list(pass_rate.values()))),
                           "exact_tie_fraction": ties / mc_reps, "reps": mc_reps}
    res["noise_pass_rates"] = noise_res

    # ------------------------------------------------ 6. key-2 bound for rule-S pair e-value on THEIR statistic
    # e-process over decoder shots (15 cells); f = their template log score (no centring)
    f15 = F[:, CELLS15]
    bound = {}
    for r in rows:
        d = r["true_d"]
        forb = round(r["forbidden_111_filtered_pct"] / 100 * shots)
        nmax = shots - forb
        m_hi = r["ml_margin_top1_vs_top2"] + 0.5e-5
        best_jensen, best_lp = -np.inf, -np.inf
        per_i = {}
        for i in range(1, 7):
            if i == d:
                continue
            delta = f15[d - 1] - f15[i - 1]
            bdi = float(np.max(-delta))
            # Jensen: sum_t log(1+theta*delta/b) <= n*log(1+theta*m/b), maximised at n = nmax
            jen = vrs.logsumexp(np.log(1 / 12) + nmax * np.log1p(vrs.THETAS * m_hi / bdi))
            jen_max = float(np.max(nmax * np.log1p(vrs.THETAS * m_hi / bdi)))
            # exact LP per theta: max sum_c n_c g_c s.t. sum_c n_c (delta_c - m) = 0, sum n_c <= nmax, n >= 0
            lp_vals = []
            for th in vrs.THETAS:
                g = np.log1p(th * delta / bdi)
                resl = linprog(-g, A_ub=np.ones((1, 15)), b_ub=[nmax], A_eq=(delta - m_hi)[None, :], b_eq=[0.0],
                               bounds=[(0, None)] * 15, method="highs")
                lp_vals.append(-resl.fun if resl.status == 0 else np.nan)
            lp_vals = np.array(lp_vals)
            lp_mix = vrs.logsumexp(np.log(1 / 12) + lp_vals)
            per_i[i] = {"b": bdi, "jensen_mixture": float(jen), "jensen_max_theta": jen_max,
                        "lp_mixture_bound": float(lp_mix), "lp_max_theta": float(np.max(lp_vals))}
            best_jensen = max(best_jensen, jen)
            best_lp = max(best_lp, float(np.max(lp_vals)))
        bound[d] = {"n_max": int(nmax), "margin_upper": m_hi, "n_times_margin": nmax * m_hi,
                    "per_runner_up": per_i, "bound_log_e_lp_maxtheta": best_lp, "bound_log_e_jensen_mixture": best_jensen,
                    "below_log1e7": bool(best_lp < math.log(1e7)), "below_log5e6": bool(best_lp < math.log(5e6))}
    res["rule_s_pair_bound_their_statistic"] = bound
    res["log_1e7"] = math.log(1e7)

    # ------------------------------------------------ 7. product laws (u independent of v) that output each key
    def V_of(d, starts=200, iters=60, seed=0):
        rs = np.random.default_rng(seed + d)
        D = np.array([(F[d - 1] - F[j - 1]).reshape(4, 4) for j in range(1, 7) if j != d])  # (5,4,4)
        D[:, 0, 0] = 0.0  # (0,0) shots are discarded by the decoder
        best, best_pq = -np.inf, None
        for s in range(starts):
            q = rs.dirichlet(np.ones(4))
            val = -np.inf
            for _ in range(iters):
                # maximise over p (LP): max z s.t. z <= sum_u p_u (D_j q)_u
                Mq = np.einsum("juv,v->ju", D, q)
                cvec = np.r_[np.zeros(4), -1.0]
                A_ub = np.c_[-Mq, np.ones(5)]
                rr = linprog(cvec, A_ub=A_ub, b_ub=np.zeros(5), A_eq=[[1, 1, 1, 1, 0]], b_eq=[1],
                             bounds=[(0, None)] * 4 + [(None, None)], method="highs")
                p = rr.x[:4]
                Mp = np.einsum("juv,u->jv", D, p)
                A_ub = np.c_[-Mp, np.ones(5)]
                rr = linprog(cvec, A_ub=A_ub, b_ub=np.zeros(5), A_eq=[[1, 1, 1, 1, 0]], b_eq=[1],
                             bounds=[(0, None)] * 4 + [(None, None)], method="highs")
                q = rr.x[:4]
                new = -rr.fun
                if new <= val + 1e-12:
                    val = max(val, new)
                    break
                val = new
            # normalise to the decoder's view (condition on not (0,0))
            mass = 1 - p[0] * q[0]
            if mass > 1e-9:
                vv = val / mass
                if vv > best:
                    best, best_pq = vv, (p.tolist(), q.tolist())
        # vertex check: point masses (u,v) != (0,0)
        vert = max(float(np.min([D[j][u, v] for j in range(5)])) for u in range(4) for v in range(4) if (u, v) != (0, 0))
        return best, best_pq, vert
    prod = {}
    for r in rows:
        d = r["true_d"]
        V, pq, vert = V_of(d)
        prod[d] = {"V_max_min_margin_product_law": V, "argmax_pq": pq, "best_point_mass": vert,
                   "published_margin": r["ml_margin_top1_vs_top2"], "V_exceeds_published_margin": bool(V > r["ml_margin_top1_vs_top2"])}
    res["product_law_check"] = prod

    # ------------------------------------------------ 8. model B (interpretation): (u,v) depolarising fit
    def model_margin(d, mu):
        q = (1 - mu) * Tsv[d].ravel() + mu / 16
        q15 = q[CELLS15] / q[CELLS15].sum()
        diffs = [float(q15 @ (f15[d - 1] - f15[j - 1])) for j in range(1, 7) if j != d]
        return min(diffs), q
    mB = {}
    rngB = np.random.default_rng(7)
    for r in rows:
        d = r["true_d"]
        m = r["ml_margin_top1_vs_top2"]
        lo, hi = 0.0, 1.0
        if model_margin(d, 1.0)[0] > m:
            mu = 1.0
        else:
            for _ in range(60):
                mid = 0.5 * (lo + hi)
                if model_margin(d, mid)[0] > m:
                    lo = mid
                else:
                    hi = mid
            mu = 0.5 * (lo + hi)
        _, q = model_margin(d, mu)
        forb = round(r["forbidden_111_filtered_pct"] / 100 * shots)
        nkeep = shots - forb
        q15 = q[CELLS15] / q[CELLS15].sum()
        nf = nkeep * q[CELLS15].sum()
        diffs = {j: (f15[d - 1] - f15[j - 1]) for j in range(1, 7) if j != d}
        jstar = min(diffs, key=lambda j: q15 @ diffs[j])
        sd = math.sqrt(float(q15 @ diffs[jstar] ** 2 - (q15 @ diffs[jstar]) ** 2))
        cnt = rngB.multinomial(nkeep, q, size=4000).astype(float)
        dk, _ = decide_keys(cnt, F)
        mB[d] = {"mu": mu, "runner_up": jstar, "margin_SE": sd / math.sqrt(nf), "P_decoder_correct": float(np.mean(dk == d)),
                 "n_kept": int(nkeep)}
    res["model_B"] = mB

    # rule-S (own implementation, double-centred ideal statistic, 16 cells, alpha 1e-7) under model B
    mlaws = np.array([Tsv[d].ravel() for d in range(1, 7)])
    rs = vrs.RuleS(mlaws, 4, 4, keys=list(range(1, 7)), alpha1=1e-7, alpha2=1e-7)
    rsres = {}
    rngC = np.random.default_rng(11)
    for d in (1, 6, 2, 3):
        mu = mB[d]["mu"]
        q = (1 - mu) * Tsv[d].ravel() + mu / 16
        n = mB[d]["n_kept"]
        out_d = {}
        for mult in (1, 4):
            N = n * mult
            cert_true = cert_wrong = 0
            for _ in range(rs_reps):
                cells = rngC.choice(16, size=N, p=q)
                full, n0, n1 = vrs.split_counts_random(cells, 16, rngC)
                dec = rs.decide(full, n0, n1)
                if dec["certified"] == d:
                    cert_true += 1
                elif dec["certified"] is not None:
                    cert_wrong += 1
            out_d[f"x{mult}"] = {"N": N, "P_cert_true": cert_true / rs_reps, "wrong_cert": cert_wrong, "reps": rs_reps}
        rsres[d] = out_d
    res["model_B_rule_s_double_centred"] = rsres
    res["elapsed_sec"] = time.time() - t0
    json.dump(res, open(out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps({k: res[k] for k in ["labels_equal_group_index", "Q_equals_dG_all_rows", "max_abs_template_vs_statevector",
                                           "ideal_single_shot_hit_rate", "ideal_single_shot_mean", "single_cell_count_per_key"]}, indent=1))
    for k, v in noise_res.items():
        print(k, v["decoder_output_dist"], "P6/6", v["P_6of6_exact_product"], "ties", v["exact_tie_fraction"])
    for d, v in bound.items():
        print("bound key", d, round(v["bound_log_e_lp_maxtheta"], 3), "jensen", round(v["bound_log_e_jensen_mixture"], 3), v["n_max"])
    for d, v in prod.items():
        print("product", d, round(v["V_max_min_margin_product_law"], 4), "pointmass", round(v["best_point_mass"], 4))
    for d, v in mB.items():
        print("modelB", d, v)
    print("ruleS modelB", rsres)
    print("elapsed", res["elapsed_sec"])


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]) if len(a) > 3 else 200000, int(a[4]) if len(a) > 4 else 300)
