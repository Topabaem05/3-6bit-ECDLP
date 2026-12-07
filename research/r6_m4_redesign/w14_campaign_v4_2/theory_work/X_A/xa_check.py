"""xa_check.py -- adversarial re-computation of the numbers in PART A (v4 -> v4.1 theory draft).

Usage:  python -I -B xa_check.py out/xa_check.json

Independent routes (none of PART A's scripts is imported):
 (1) delivered KF noiseless law by exact state-vector simulation of the delivered KF op list (5 qubits, all 2^8
     measurement branches, conditional ops executed on the recorded bit); the congruence (A1.7) for every s, v;
 (2) noisy dmsim KF laws: mutual information, P(u = 0); my own rule-S statistic f built from the draft formulas
     (A0.5)-(A0.9) and compared with the frozen rule_s_v3.f (comparison import, bytecode off); KF f-maximiser margin;
 (3) rho* = min over product laws pi of max_x P(x)/pi(x) by Kelley cutting planes on the convex program in
     (log pi_a, log pi_b) with scipy HiGHS: LP relaxation value = certified LOWER bound, normalised LP point = explicit
     product law = UPPER bound;  then alpha * rho^n1 bounds, vacuity counts, KL route;
 (4) KF-G from (A4.1)-(A4.4) against the pinned kfg_v41.kfg_log_e (comparison import) on random tables; floor (A4.8);
 (5) arithmetic: Wilson intervals, combinatorial slot probabilities, 1/10!, (1+eps)^n1, thresholds, D0 index sets,
     order-guard expectation by exact enumeration of permutations on small multisets;
 (6) sha256 of the base documents against the registration.
No sealed file is read.  No file ID is written (the KF is found in memory by its registered role).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import os
import sys

import numpy as np
from scipy.optimize import linprog

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REG = os.path.join(ROOT, "w13_campaign_v4_1", "campaign_v4_1.json")
SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
            "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
N_T, N0 = 8192, 2048
N1 = N_T - N0


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def fejer(x, M=16):
    x = np.asarray(x, float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


# ------------------------------------------------------------------ (1) exact simulation of the delivered KF ops
def sim_ops(ops, nq=5):
    """branching state-vector simulation; returns dict record(tuple of 8 bits ca0..ca3, cb0..cb3) -> prob."""
    I2 = np.eye(2, dtype=complex)
    SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    X = np.array([[0, 1], [1, 0]], complex)

    def apply1(psi, U, q):
        psi = psi.reshape([2] * nq)
        psi = np.moveaxis(psi, q, 0)
        psi = np.tensordot(U, psi, axes=(1, 0))
        psi = np.moveaxis(psi, 0, q)
        return psi.reshape(-1)

    def apply_op(psi, op):
        k = op[0]
        if k == "rz":
            t = op[2]
            return apply1(psi, np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)]), op[1])
        if k == "sx":
            return apply1(psi, SX, op[1])
        if k == "x":
            return apply1(psi, X, op[1])
        if k == "cz":
            a, b = op[1], op[2]
            psi = psi.reshape([2] * nq).copy()
            idx = [slice(None)] * nq
            idx[a] = 1
            idx[b] = 1
            psi[tuple(idx)] *= -1
            return psi.reshape(-1)
        raise ValueError(k)

    psi0 = np.zeros(2 ** nq, complex)
    psi0[0] = 1.0
    branches = [(psi0, {}, 1.0)]
    for op in ops:
        new = []
        for psi, rec, p in branches:
            if op[0] == "measure":
                q, (reg, i) = op[1], op[2]
                t = psi.reshape([2] * nq)
                t = np.moveaxis(t, q, 0)
                for bit in (0, 1):
                    comp = t[bit]
                    pb = float(np.vdot(comp, comp).real)
                    if pb < 1e-18:
                        continue
                    s = np.zeros_like(t)
                    s[bit] = comp / math.sqrt(pb)
                    s = np.moveaxis(s, 0, q).reshape(-1)
                    r2 = dict(rec)
                    r2[(reg, i)] = bit
                    new.append((s, r2, p * pb))
            elif op[0] == "if":
                (reg, i), body = op[1], op[2]
                if rec.get((reg, i), 0) == 1:
                    for b in body:
                        psi = apply_op(psi, b)
                new.append((psi, rec, p))
            else:
                new.append((apply_op(psi, op), rec, p))
        branches = new
    law = np.zeros((16, 16))
    for psi, rec, p in branches:
        u = sum(rec[("ca", i)] << i for i in range(4))
        v = sum(rec[("cb", i)] << i for i in range(4))
        law[u, v] += p
    return law, len(branches)


# ------------------------------------------------------------------ (2) own statistic from the draft formulas
def stage_kernel(phi, V):
    u = np.arange(16)
    out = np.ones((len(phi), 16))
    for s in range(4):
        out *= 0.5 * (1 + V[s] * np.cos(2 * np.pi * 2 ** (3 - s) * (np.asarray(phi)[:, None] - u[None, :] / 16)))
    return out


def own_statistic(Va, Vb):
    k = np.arange(11)
    A = stage_kernel(k / 11, Va)
    m = []
    for j in range(1, 11):
        B = stage_kernel(k * j / 11, Vb)            # (A0.6) uses kj/11 without reduction mod 11
        m.append((A.T @ B / 11).ravel())
    m = np.array(m)
    g = np.log(0.5 * m + 0.5 / 256)
    G = g.reshape(10, 16, 16)
    f = G - G.mean(2, keepdims=True) - G.mean(1, keepdims=True) + G.mean((1, 2), keepdims=True)
    return m, f.reshape(10, 256)


def mutual_info(P):
    pa, pb = P.sum(1), P.sum(0)
    m = P > 0
    return float((P[m] * np.log(P[m] / np.outer(pa, pb)[m])).sum())


# ------------------------------------------------------------------ (3) rho* by Kelley cutting planes
def rho_star(P, iters=400, tol=1e-12):
    lP = np.log(P)
    nA, nB = P.shape
    nv = nA + nB + 1                        # variables a (nA), b (nB), t
    c = np.zeros(nv)
    c[-1] = 1.0
    rows, rhs = [], []
    for u in range(nA):
        for v in range(nB):
            r = np.zeros(nv)
            r[u] = -1.0
            r[nA + v] = -1.0
            r[-1] = -1.0
            rows.append(r)
            rhs.append(-lP[u, v])                 # lP - a_u - b_v - t <= 0
    base_rows, base_rhs = np.array(rows), np.array(rhs)
    cuts, cut_rhs = [], []

    def add_cut(a0, which):
        # sum e^{a0}(1 + a - a0) <= 1  ->  sum e^{a0} a <= 1 - sum e^{a0}(1 - a0)
        e = np.exp(a0)
        r = np.zeros(nv)
        if which == "a":
            r[:nA] = e
        else:
            r[nA:nA + nB] = e
        cuts.append(r)
        cut_rhs.append(1.0 - float((e * (1 - a0)).sum()))

    # start from own marginals
    a0 = np.log(P.sum(1))
    b0 = np.log(P.sum(0))
    add_cut(a0, "a")
    add_cut(b0, "b")
    lo, up = -math.inf, math.inf
    best_ab = None
    bounds = [(-60, 5)] * (nA + nB) + [(None, None)]
    for it in range(iters):
        A_ub = np.vstack([base_rows, np.array(cuts)])
        b_ub = np.concatenate([base_rhs, np.array(cut_rhs)])
        res = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
        if res.status != 0:
            raise RuntimeError(res.message)
        lo = max(lo, float(res.fun))
        a = res.x[:nA]
        b = res.x[nA:nA + nB]
        an = a - np.log(np.exp(a).sum())
        bn = b - np.log(np.exp(b).sum())
        val = float((lP - an[:, None] - bn[None, :]).max())
        if val < up:
            up, best_ab = val, (an.copy(), bn.copy())
        if up - lo < tol:
            break
        add_cut(a, "a")
        add_cut(b, "b")
    return lo, up, it + 1


# ------------------------------------------------------------------ helpers
def wilson(k, n, z=1.959963984540054):
    p = k / n
    den = 1 + z * z / n
    cc = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [cc - h, cc + h]


def main(out):
    res = {}
    reg_sha = sha(REG)
    reg = json.load(open(REG))
    kf_id = [p["id"] for p in reg["jobs"][0]["pubs"] if p["role"] == "kf"][0]

    # (1) delivered KF ops
    ops = json.load(open(os.path.join(ROOT, "w8_hdirect", "ops", kf_id + ".json")))["ops"]
    law, nbr = sim_ops(ops)
    v = np.arange(16)
    closed = np.outer((v == 0).astype(float), fejer(1 / 32 - v / 16))
    point = np.zeros((16, 16))
    point[0, 0] = 1
    # congruence (A1.7) for every s, v
    cong = 0.0
    for vv in range(16):
        bits = [(vv >> k) & 1 for k in range(4)]
        for s in range(4):
            alpha = 2 * math.pi * 2 ** (3 - s) / 32
            omega = 2 * math.pi * sum(bits[k] * 2.0 ** (k - s - 1) for k in range(s))
            lhs = alpha - omega - math.pi * bits[s]
            rhs = 2 * math.pi * 2 ** (3 - s) * (1 / 32 - vv / 16)
            d = (lhs - rhs) / (2 * math.pi)
            cong = max(cong, abs(d - round(d)))
    res["kf_ideal"] = dict(
        n_ops=len(ops), n_branches=nbr, sim_sum=float(law.sum()),
        max_diff_sim_vs_closed=float(np.abs(law - closed).max()),
        tvd_sim_vs_closed=float(0.5 * np.abs(law - closed).sum()),
        p_v0=float(closed[0, 0]), p_v1=float(closed[0, 1]),
        p_v0_closed=1 / (256 * math.sin(math.pi / 32) ** 2),
        tvd_to_point=float(0.5 * np.abs(closed - point).sum()),
        sim_p_u0=float(law.sum(1)[0]),
        congruence_A1_7_max_frac_dev=cong,
        a_stage_kicks_in_ops="see sim (u deterministic)",
    )

    # (2) statistic and noisy KF
    pre = json.load(open(os.path.join(ROOT, "w9_rules3", "prereg_rule_s_v3.json")))
    dv = pre["rule"]["designs"]["H-direct/T5/(4,4)"]
    m_own, f_own = own_statistic(dv["Va"], dv["Vb"])
    sys.dont_write_bytecode = True
    sys.path.insert(0, os.path.join(ROOT, "w9_rules3"))
    import rule_s_v3 as R3
    rs = R3.RuleS(os.path.join(ROOT, "w9_rules3", "prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)")
    th_draft = 0.05 * 19.0 ** (np.arange(12) / 11)
    # b_ji and Y per draft (A0.8)
    bmat = np.array([[np.max(f_own[i] - f_own[j]) if i != j else np.nan for i in range(10)] for j in range(10)])
    Ymin = min(np.min((f_own[j] - f_own[i]) / bmat[j, i]) for j in range(10) for i in range(10) if i != j)
    # reference marginals of the ideal law (key independence)
    Pid = R3.ideal_models(4, 4).reshape(10, 16, 16)
    res["statistic"] = dict(
        f_own_vs_frozen_maxabs=float(np.abs(f_own - rs.f).max()),
        theta_draft_vs_frozen_maxabs=float(np.abs(th_draft - rs.theta).max()),
        b_min=float(np.nanmin(bmat)), b_max=float(np.nanmax(bmat)), Y_min=float(Ymin),
        mvis_rowsum_maxdev=float(np.abs(m_own.sum(1) - 1).max()),
        ideal_a_marginal_key_dependence=float(np.abs(Pid.sum(2) - Pid[0].sum(1)).max()),
        ideal_b_marginal_key_dependence=float(np.abs(Pid.sum(1) - Pid[0].sum(0)).max()),
        thr1=math.log(1e7), thrKF=math.log(1e3),
    )
    z = np.load(os.path.join(ROOT, "w8_hdirect", "out", "laws_dmsim.npz"))
    noisy = {}
    for s in SETTINGS:
        P = np.array(z[kf_id + "|" + s], float)
        P = P / P.sum()
        Ef = f_own @ P.ravel()
        order = np.argsort(-Ef)
        mkey = int(order[0]) + 1
        margin = float(Ef[order[0]] - Ef[order[1]])
        lo, up, nit = rho_star(P)
        noisy[s] = dict(
            mi=mutual_info(P), p_u0=float(P.sum(1)[0]), f_max_key=mkey, f_margin=margin,
            log_rho_lo=lo, log_rho_up=up, lp_iters=nit,
            rho_m1_lo=math.expm1(lo), rho_m1_up=math.expm1(up),
            alpha2_bound_lo=1e-7 * math.exp(N1 * lo), alpha2_bound_up=1e-7 * math.exp(N1 * up),
            alphaKF_bound_lo=1e-3 * math.exp(N1 * lo), alphaKF_bound_up=1e-3 * math.exp(N1 * up),
            kl_route=(N_T * mutual_info(P) + math.log(2)) / math.log(1e7),
            dual_at_P_equals_MI=float((P * np.log(P)).sum() - (P.sum(1) * np.log(P.sum(1))).sum()
                                      - (P.sum(0) * np.log(P.sum(0))).sum()),
        )
    vals = list(noisy.values())
    need = math.expm1(math.log(10) / N1)
    res["noisy_kf"] = noisy
    res["noisy_summary"] = dict(
        mi_range=[min(d["mi"] for d in vals), max(d["mi"] for d in vals)],
        p_u0_range=[min(d["p_u0"] for d in vals), max(d["p_u0"] for d in vals)],
        f_max_keys=sorted({d["f_max_key"] for d in vals}),
        f_margin_range=[min(d["f_margin"] for d in vals), max(d["f_margin"] for d in vals)],
        rho_m1_lo_range=[min(d["rho_m1_lo"] for d in vals), max(d["rho_m1_lo"] for d in vals)],
        rho_m1_up_range=[min(d["rho_m1_up"] for d in vals), max(d["rho_m1_up"] for d in vals)],
        max_gap_log_rho=max(d["log_rho_up"] - d["log_rho_lo"] for d in vals),
        alpha2_lo_range=[min(d["alpha2_bound_lo"] for d in vals), max(d["alpha2_bound_lo"] for d in vals)],
        alphaKF_lo_min=min(d["alphaKF_bound_lo"] for d in vals),
        n_vacuous_alphaKF_by_lower=sum(d["alphaKF_bound_lo"] >= 1 for d in vals),
        vacuous_settings_by_lower=[s for s, d in noisy.items() if d["alphaKF_bound_lo"] >= 1],
        rho_needed_factor10=need,
        min_lo_over_need=min(d["rho_m1_lo"] for d in vals) / need,
        rho_m1_needed_alphaKF_vacuous=math.expm1(math.log(1e3) / N1),
        kl_range=[min(d["kl_route"] for d in vals), max(d["kl_route"] for d in vals)],
    )

    # (4) KF-G
    sys.path.insert(0, os.path.join(ROOT, "w13_campaign_v4_1", "protocol"))
    import kfg_v41 as KG
    rng = np.random.default_rng(int.from_bytes(hashlib.sha256(b"X_A kfg").digest()[:8], "little"))

    def kfg_own(cells):
        t = np.arange(len(cells))
        m0 = (t % 8) < 2
        c0 = np.bincount(cells[m0], minlength=256).astype(float)
        c1 = np.bincount(cells[~m0], minlength=256).astype(float)
        n0, n1 = c0.sum(), c1.sum()
        C0 = c0.reshape(16, 16)
        emp = (c0 + 0.5) / (n0 + 128)
        pa = (C0.sum(1) + 0.5) / (n0 + 8)
        pb = (C0.sum(0) + 0.5) / (n0 + 8)
        prod = np.outer(pa, pb).ravel()
        C1 = c1.reshape(16, 16)
        a1, b1 = C1.sum(1), C1.sum(0)
        den = sum(float((m[m > 0] * np.log(m[m > 0] / n1)).sum()) for m in (a1, b1))
        nums = [float((c1 * np.log(l * emp + (1 - l) * prod)).sum()) for l in (0.1, 0.3, 0.5, 0.8)]
        mx = max(nums)
        qmin = min(float((l * emp + (1 - l) * prod).min()) for l in (0.1, 0.3, 0.5, 0.8))
        qsum = max(abs(float((l * emp + (1 - l) * prod).sum()) - 1) for l in (0.1, 0.3, 0.5, 0.8))
        return mx + math.log(sum(math.exp(x - mx) for x in nums) / 4) - den, qmin, qsum

    maxd, qmin_all, qsum_all, n_tab = 0.0, 1.0, 0.0, 0
    Pk = np.array(z[kf_id + "|K-median"], float).ravel()
    Pk /= Pk.sum()
    for eps in (0.0, 0.1, 0.2):
        Q = Pk.reshape(16, 16).copy()
        if eps > 0:                      # u -> v copy mixing (u's low bits copied into v)
            Qc = np.zeros_like(Q)
            for u in range(16):
                Qc[u, u] += Q[u].sum()
            Q = (1 - eps) * Q + eps * Qc
        Q = Q.ravel() / Q.sum()
        for _ in range(40):
            cells = rng.choice(256, size=N_T, p=Q)
            le, qm, qs = kfg_own(cells)
            d0, d1 = KG.split_counts(cells)
            le2 = float(KG.kfg_log_e(d0, d1)[0])
            maxd = max(maxd, abs(le - le2))
            qmin_all = min(qmin_all, qm)
            qsum_all = max(qsum_all, qs)
            n_tab += 1
    # sparse D0 table to hit the floor: all D0 rows in one cell
    cells = np.zeros(N_T, dtype=np.int64)
    le, qm, qs = kfg_own(cells)
    floor = 0.1 / (2 * (N0 + 128)) + 0.9 / (4 * (N0 + 8) ** 2)
    res["kfg"] = dict(n_tables=n_tab, max_abs_logE_diff_vs_pinned=maxd, min_qhat_random=qmin_all,
                      max_sum_err=qsum_all, floor_A4_8=floor, min_qhat_degenerate_table=qm,
                      degenerate_hits_floor=bool(abs(qm - floor) < 1e-15))

    # (5) arithmetic
    C = math.comb
    res["arith"] = dict(
        ln1e7=math.log(1e7), ln1e3=math.log(1e3),
        need_rho=need, eps_pow=(1 + 4.4e-16) ** N1 - 1, eps_pow_bound=N1 * 4.4e-16,
        inv10fact=1 / math.factorial(10),
        slot_valid_prob_3=C(7, 3) / C(17, 3), slot_valid_prob_2=C(7, 2) / C(17, 2),
        slot_valid_prob_3_slots0_4=C(12, 3) / C(17, 3),
        A5_3_k1=1 - C(16, 10) / C(17, 10), A5_3_by_k={k: 1 - C(17 - k, 10) / C(17, 10) for k in range(0, 18)},
        wilson_107_2000=wilson(107, 2000), wilson_1645_2000=wilson(1645, 2000),
        wilson_579_2000=wilson(579, 2000), wilson_49_2000=wilson(49, 2000),
        frac_1645=1645 / 2000, frac_3254=3254 / 4000, frac_419=419 / 4000, frac_874=874 / 2000,
        frac_33=33 / 2000, two_analyses=2 * 9e-7,
        kfpair_margin=16.118095650958319 - 9.263872589828875,
    )
    t = np.arange(N_T)
    D0_0 = set(np.where(t % 8 < 2)[0].tolist())
    t1 = np.arange(1, N_T + 1)
    D0_1 = set((t1[t1 % 8 < 2] - 1).tolist())          # same rule on 1-based shot numbers, mapped to rows
    res["split"] = dict(n0_0based=len(D0_0), n0_1based=len(D0_1), same_set=D0_0 == D0_1,
                        first_rows_0based=sorted(D0_0)[:6], first_rows_1based=sorted(D0_1)[:6])
    # order guard expectation: exact over all permutations of small multisets
    og = 0.0
    for ms in ([0, 0, 1, 1, 2], [0, 0, 0, 1, 2, 2], [3, 3, 3, 3, 1, 2]):
        N = len(ms)
        tot, cnt = 0, 0
        for perm in itertools.permutations(ms):
            tot += sum(perm[i] == perm[i - 1] for i in range(1, N))
            cnt += 1
        c = np.bincount(ms)
        og = max(og, abs(tot / cnt - float((c * (c - 1)).sum() / N)))
    res["order_guard_E_exact_maxdev"] = og

    # (6) hashes
    res["hashes"] = dict(
        registration=reg_sha,
        theorem=sha(os.path.join(ROOT, "w6_rigorous", "THEOREM.md")),
        theorem_v4=sha(os.path.join(ROOT, "w9_rules3", "THEOREM_v4.md")),
        reg_theory_base=reg["theory"]["base_document_sha256"], reg_theory_doc=reg["theory"]["document_sha256"],
        rule_s_v3=sha(os.path.join(ROOT, "w9_rules3", "rule_s_v3.py")),
        kfg_v41=sha(os.path.join(ROOT, "w13_campaign_v4_1", "protocol", "kfg_v41.py")),
        pub_order_v41=sha(os.path.join(ROOT, "w13_campaign_v4_1", "protocol", "pub_order_v41.py")),
    )
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    txt = json.dumps(res, indent=1)
    if kf_id in txt:
        raise RuntimeError("ID leak")
    with open(out, "w") as f:
        f.write(txt)
    print(json.dumps({k: res[k] for k in ("kf_ideal", "statistic", "noisy_summary", "kfg")}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "xa_check.json"))
