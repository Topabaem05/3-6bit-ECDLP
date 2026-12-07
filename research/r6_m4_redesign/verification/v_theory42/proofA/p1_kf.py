"""p1_kf.py -- independent check of THEOREM_v4_2 PART A section A1 (delivered KF law, noisy KF, near-product bound).

Usage: /Users/topamini/code/양자연구/.venv/bin/python -I -B p1_kf.py out/p1_kf.json

Read-only inputs (no sealed file is opened; the KF is located by its PUBLIC registered role "kf"; no ID is written):
  w13_campaign_v4_1/campaign_v4_1.json      (sha256 checked)
  w8_hdirect/ops/<kf>.json                   delivered KF op list
  w8_hdirect/out/laws_dmsim.npz              only the 9 entries '<kf>|<setting>' are accessed
  w9_rules3/rule_s_v3.py, prereg_rule_s_v3.json   (comparison import only, bytecode writing off)

(1) own state-vector simulator with mid-circuit measurement branching for the delivered op list, run from all 16
    register basis states (tests (K1): register identity, phase independent of the register); law vs (A1.1).
(2) own implementation of the frozen statistic (A0.5)-(A0.9) from the text; compared to the frozen module.
(3) noisy KF: mutual information, f-maximiser and margin (A1.10).
(4) rho* = min_{product pi} max_x P(x)/pi(x): own certified bracket.  Primal: smoothed convex minimisation over
    log-marginals (L-BFGS), evaluated exactly.  Dual: (A1.14) evaluated at the softmax weights of the primal point.
(5) arithmetic of (A1.12), (A1.15), alpha * rho*^n1, the KL route value.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import sys

import numpy as np
from scipy.optimize import minimize

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REG = os.path.join(ROOT, "w13_campaign_v4_1", "campaign_v4_1.json")
REG_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
            "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
N_T, N0, N1 = 8192, 2048, 6144
ALPHA2, ALPHA_KF = 1e-7, 1e-3


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


# ------------------------------------------------------------------ (1) own simulator
def gate(name, theta=None):
    if name == "rz":
        return np.diag([np.exp(-0.5j * theta), np.exp(0.5j * theta)])
    if name == "sx":
        return 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    if name == "x":
        return np.array([[0, 1], [1, 0]], complex)
    raise ValueError(name)


def apply1(psi, U, q):
    psi = np.moveaxis(psi, q, 0)
    psi = np.tensordot(U, psi, axes=([1], [0]))
    return np.moveaxis(psi, 0, q)


def apply_cz(psi, a, b):
    psi = psi.copy()
    idx = [slice(None)] * psi.ndim
    idx[a] = 1
    idx[b] = 1
    psi[tuple(idx)] *= -1
    return psi


def run_ops(ops, nq, psi0):
    branches = [(psi0, {})]
    for op in ops:
        branches = step(op, branches)
    return branches


def step(op, branches):
    kind = op[0]
    out = []
    if kind == "measure":
        q, (reg, bit) = op[1], op[2]
        for psi, cb in branches:
            for m in (0, 1):
                idx = [slice(None)] * psi.ndim
                idx[q] = 1 - m
                ph = psi.copy()
                ph[tuple(idx)] = 0
                if np.vdot(ph, ph).real > 1e-30:
                    c2 = dict(cb)
                    c2[(reg, bit)] = m
                    out.append((ph, c2))
        return out
    if kind == "if":
        (reg, bit), sub = op[1], op[2]
        assert isinstance(sub, list) and len(op) == 3
        for psi, cb in branches:
            if cb[(reg, bit)] == 1:
                bb = [(psi, cb)]
                for s in sub:
                    bb = step(s, bb)
                out.extend(bb)
            else:
                out.append((psi, cb))
        return out
    for psi, cb in branches:
        if kind == "cz":
            out.append((apply_cz(psi, op[1], op[2]), cb))
        elif kind == "rz":
            out.append((apply1(psi, gate("rz", op[2]), op[1]), cb))
        elif kind in ("sx", "x"):
            out.append((apply1(psi, gate(kind), op[1]), cb))
        else:
            raise ValueError(kind)
    return out


def fejer(x, M=16):
    x = np.asarray(x, float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


# ------------------------------------------------------------------ (2) own statistic from the text
def A_V(phi, V):
    u = np.arange(16)
    out = np.ones((len(phi), 16))
    for s in range(4):
        out *= 0.5 * (1 + V[s] * np.cos(2 * np.pi * 2 ** (3 - s) * (np.asarray(phi)[:, None] - u[None, :] / 16)))
    return out


def own_stat(Va, Vb):
    k = np.arange(11)
    Aa = A_V(k / 11, Va)
    m = []
    for j in range(1, 11):
        Ab = A_V(k * j / 11, Vb)                   # no reduction mod 11 on purpose (periodicity check)
        m.append((Aa.T @ Ab / 11))
    m = np.array(m)                                # (10, 16, 16)
    g = np.log(0.5 * m + 0.5 / 256)
    f = g - g.mean(2, keepdims=True) - g.mean(1, keepdims=True) + g.mean((1, 2), keepdims=True)
    return m.reshape(10, 256), f.reshape(10, 256)


# ------------------------------------------------------------------ (4) rho* bracket
def lse(z):
    m = z.max()
    return m + math.log(np.exp(z - m).sum())


def rho_bracket(P):
    lP = np.log(P)                                  # (16, 16), P > 0
    best = dict(up=np.inf, lo=-np.inf)
    a0 = np.log(P.sum(1)); b0 = np.log(P.sum(0))
    x = np.concatenate([a0, b0])
    for tau in [1e-2, 3e-3, 1e-3, 3e-4, 1e-4, 3e-5, 1e-5, 3e-6, 1e-6, 3e-7]:
        def F(xx):
            a, b = xx[:16], xx[16:]
            Z = (lP - a[:, None] - b[None, :]) / tau
            m = Z.max()
            E = np.exp(Z - m)
            S = E.sum()
            w = E / S
            val = tau * (m + math.log(S))
            ea = np.exp(a - a.max()); eb = np.exp(b - b.max())
            val += lse(a) + lse(b)
            ga = -w.sum(1) + ea / ea.sum()
            gb = -w.sum(0) + eb / eb.sum()
            return val, np.concatenate([ga, gb])
        r = minimize(F, x, jac=True, method="L-BFGS-B", options=dict(maxiter=20000, gtol=1e-14, ftol=1e-16))
        x = r.x
        a, b = x[:16] - lse(x[:16]), x[16:] - lse(x[16:])
        Z = lP - a[:, None] - b[None, :]
        up = float(Z.max())                          # exact primal value at an explicit product law
        w = np.exp((Z - Z.max()) / tau); w /= w.sum()
        wa, wb = w.sum(1), w.sum(0)
        def H(p):
            p = p[p > 0]
            return float(-(p * np.log(p)).sum())
        lo = float((w * lP).sum() + H(wa) + H(wb))   # (A1.14) at this w: a certified lower bound
        best["up"] = min(best["up"], up)
        best["lo"] = max(best["lo"], lo)
    return best["lo"], best["up"]


def mutual_info(P):
    pa, pb = P.sum(1), P.sum(0)
    m = P > 0
    return float((P[m] * np.log(P[m] / np.outer(pa, pb)[m])).sum())


def main(out):
    res = {}
    assert sha(REG) == REG_SHA
    reg = json.load(open(REG))
    kf = [p for p in reg["jobs"][0]["pubs"] if p["role"] == "kf"]
    kfB = [p for p in reg["jobs"][1]["pubs"] if p["role"] == "kf"]
    assert len(kf) == 1 and len(kfB) == 1
    kf_id = kf[0]["id"]
    res["kf_replica_same_id_as_jobA_kf"] = bool(kfB[0]["id"] == kf_id)
    ops = json.load(open(os.path.join(ROOT, "w8_hdirect", "ops", kf_id + ".json")))["ops"]
    qubits = set()
    def collect(o):
        if o[0] == "if":
            for s in o[2]:
                collect(s)
        elif o[0] == "cz":
            qubits.update([o[1], o[2]])
        else:
            qubits.add(o[1])
    for o in ops:
        collect(o)
    nq = max(qubits) + 1
    ctrl = sorted({o[1] for o in ops if o[0] == "measure"})
    regq = [q for q in range(nq) if q not in ctrl]
    v = np.arange(16)
    closed = np.outer((v == 0).astype(float), fejer(1 / 32 - v / 16))
    sims = []
    reg_identity_dev = 0.0
    nbr_max = 0
    for r in range(1 << len(regq)):
        psi0 = np.zeros((2,) * nq, complex)
        idx = [0] * nq
        for i, q in enumerate(regq):
            idx[q] = (r >> i) & 1
        psi0[tuple(idx)] = 1.0
        br = run_ops(ops, nq, psi0)
        nbr_max = max(nbr_max, len(br))
        L = np.zeros((16, 16))
        for psi, cb in br:
            p = float(np.vdot(psi, psi).real)
            u = sum(cb.get(("ca", i), 0) << i for i in range(4))
            vv = sum(cb.get(("cb", i), 0) << i for i in range(4))
            L[u, vv] += p
            # register unchanged: weight of |r> on the register qubits (any control value)
            sel = [slice(None)] * nq
            for i, q in enumerate(regq):
                sel[q] = (r >> i) & 1
            pr = float(np.sum(np.abs(psi[tuple(sel)]) ** 2))
            reg_identity_dev = max(reg_identity_dev, abs(pr - p))
        sims.append(L)
    sims = np.array(sims)
    res["kf_ideal"] = dict(
        n_ops=len(ops), n_qubits=nq, control_qubits=ctrl, n_register_qubits_touched=len(regq), n_register_basis_inputs=1 << len(regq),
        n_measure=sum(o[0] == "measure" for o in ops), n_if=sum(o[0] == "if" for o in ops),
        max_branches=nbr_max,
        max_abs_sim_minus_closed_over_all_register_basis_inputs=float(np.abs(sims - closed[None]).max()),
        max_tvd_sim_vs_closed=float(0.5 * np.abs(sims - closed[None]).sum((1, 2)).max()),
        register_identity_max_dev=reg_identity_dev,
        p_v0=float(closed[0, 0]), p_v1=float(closed[0, 1]),
        p_v0_formula=1 / (256 * math.sin(math.pi / 32) ** 2),
        tvd_to_point_mass=float(1 - closed[0, 0]),
        product_form_dev=float(np.abs(closed - np.outer(closed.sum(1), closed.sum(0))).max()),
        sim_p_u0_min=float(sims.sum(2)[:, 0].min()),
    )
    # congruence (A1.7)
    dev = 0.0
    for vv in range(16):
        bits = [(vv >> k) & 1 for k in range(4)]
        for s in range(4):
            alpha = 2 * math.pi * 2 ** (3 - s) / 32
            omega = 2 * math.pi * sum(bits[k] * 2.0 ** (k - s - 1) for k in range(s))
            d = (alpha - omega - math.pi * bits[s] - 2 * math.pi * 2 ** (3 - s) * (1 / 32 - vv / 16)) / (2 * math.pi)
            dev = max(dev, abs(d - round(d)))
    res["kf_ideal"]["congruence_A1_7_max_dev"] = dev
    res["kf_ideal"]["alphas"] = [2 * math.pi * 2 ** (3 - s) / 32 / math.pi for s in range(4)]

    # (2) statistic
    pre = json.load(open(os.path.join(ROOT, "w9_rules3", "prereg_rule_s_v3.json")))
    dv = pre["rule"]["designs"]["H-direct/T5/(4,4)"]
    m_own, f_own = own_stat(dv["Va"], dv["Vb"])
    spec = importlib.util.spec_from_file_location("rule_s_v3_cmp", os.path.join(ROOT, "w9_rules3", "rule_s_v3.py"))
    R3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(R3)
    rs = R3.RuleS(os.path.join(ROOT, "w9_rules3", "prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)")
    Y = np.array([f_own[j] - f_own[i] for j in range(10) for i in range(10) if i != j])
    bji = -Y.min(1)
    th = 0.05 * 19 ** (np.arange(12) / 11)
    res["statistic"] = dict(
        f_own_vs_frozen_max=float(np.abs(f_own - rs.f).max()),
        m_sum_dev=float(np.abs(m_own.sum(1) - 1).max()),
        b_min=float(bji.min()), b_max=float(bji.max()),
        theta_own_vs_frozen=float(np.abs(th - rs.theta).max()),
        ln_1e7=math.log(1e7), ln_1e3=math.log(1e3),
        ref_marg_key_indep=float(max(np.abs(R3.ideal_joint(j, 4, 4).sum(0) - R3.ideal_joint(1, 4, 4).sum(0)).max()
                                     for j in range(1, 11))),
    )

    # (3)-(5) noisy KF
    z = np.load(os.path.join(ROOT, "w8_hdirect", "out", "laws_dmsim.npz"))
    noisy = {}
    for s in SETTINGS:
        P = np.array(z[kf_id + "|" + s], float).reshape(16, 16)
        P = P / P.sum()
        Ef = f_own @ P.ravel()
        mx = int(np.argmax(Ef))
        margin = float(min(Ef[mx] - Ef[j] for j in range(10) if j != mx))
        lo, up = rho_bracket(P)
        noisy[s] = dict(mi=mutual_info(P), min_cell=float(P.min()), f_max_key=mx + 1, f_margin=margin,
                        rho_m1_lo=math.expm1(lo), rho_m1_up=math.expm1(up), log_rho_gap=up - lo,
                        a2_bound_lo=ALPHA2 * math.exp(N1 * lo), a2_bound_up=ALPHA2 * math.exp(N1 * up),
                        aKF_bound_lo=ALPHA_KF * math.exp(N1 * lo), aKF_bound_up=ALPHA_KF * math.exp(N1 * up),
                        kl_route=(N_T * mutual_info(P) + math.log(2)) / math.log(1 / ALPHA2),
                        kl_route_n1=(N1 * mutual_info(P) + math.log(2)) / math.log(1 / ALPHA2))
    need = math.expm1(math.log(10) / N1)
    vals = list(noisy.values())
    res["noisy"] = noisy
    res["noisy_summary"] = dict(
        mi_range=[min(d["mi"] for d in vals), max(d["mi"] for d in vals)],
        f_max_keys=sorted({d["f_max_key"] for d in vals}),
        f_margin_range=[min(d["f_margin"] for d in vals), max(d["f_margin"] for d in vals)],
        rho_m1_lo_range=[min(d["rho_m1_lo"] for d in vals), max(d["rho_m1_lo"] for d in vals)],
        rho_m1_up_range=[min(d["rho_m1_up"] for d in vals), max(d["rho_m1_up"] for d in vals)],
        max_log_rho_gap=max(d["log_rho_gap"] for d in vals),
        need_rho_m1=need,
        min_ratio_lo_over_need=min(d["rho_m1_lo"] for d in vals) / need,
        a2_bound_range=[min(d["a2_bound_lo"] for d in vals), max(d["a2_bound_up"] for d in vals)],
        aKF_bound_range=[min(d["aKF_bound_lo"] for d in vals), max(d["aKF_bound_up"] for d in vals)],
        aKF_vacuous_settings=[s for s in SETTINGS if noisy[s]["aKF_bound_lo"] >= 1.0],
        aKF_rho_m1_threshold=math.expm1(math.log(1e3) / N1),
        kl_range=[min(d["kl_route"] for d in vals), max(d["kl_route"] for d in vals)],
    )
    res["inputs"] = dict(registration_sha256=REG_SHA, laws_sha256=sha(os.path.join(ROOT, "w8_hdirect", "out",
                                                                                   "laws_dmsim.npz")),
                         ops_sha256=sha(os.path.join(ROOT, "w8_hdirect", "ops", kf_id + ".json")),
                         rule_sha256=sha(os.path.join(ROOT, "w9_rules3", "rule_s_v3.py")),
                         note="KF located by public role 'kf'; no ID written")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "p1_kf.json"))
