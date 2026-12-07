"""p1_selftest.py -- checks of the extended simulator physlib.PhysBranchDM (before any mechanism result is used).

 T1  all extras at default -> identical to R1 dmsim.BranchDM (targets k = 1..10, KF, KF0; K-median and K-mcm3)
 T2  control-only CAL-type circuits (8 measure + conditional-X cycles, prepared patterns) with ONLY classical
     mechanisms switched on (asymmetric assignment, non-QND flips, measurement leakage, p21, no T1/T2, no gate error):
     exact law vs an INDEPENDENT classical Markov enumeration written here (state in {0,1,2}, record bits)
 T3  failed reset at the a -> b boundary: noiseless target with q0 = q1 = 1 on record bit 3 only == dmsim law of the
     same ops with an extra x on the control right after the ca[3] reset (k = 1..10)
 T4  spectator Stark phase == dmsim on ops with rz(theta) inserted on every register qubit after every measurement
 T5  imperfect initialisation == mixture over the 32 initial basis states (dmsim with x gates prepended)
 T6  CZ leakage: control in |1>, one CZ, then measure: leaked mass == pL_cz and P(rec 1) as predicted; |2> -> |1>
     decay over a known idle == exp(-dt / T_L)
 T7  crosstalk: register neighbours prepared in |1>: P(rec 1 | control 0) == e_ro + n * kappa
 T8  trace == 1 and P >= 0 under every mechanism at stress values (targets and KF)
Output: out/p1_selftest.json.  Run: /Users/topamini/code/양자연구/.venv/bin/python -I p1_selftest.py
"""
import itertools
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import physlib as P  # noqa: E402
import dmsim  # noqa: E402  (read-only, via physlib's path)

C = P.CONTROL


def dm_law(ops, setting="K-median", **ov):
    sim = dmsim.BranchDM(P.noise(setting, **ov)).run_ops(ops)
    return P.p256_to_uv(sim.probs256())


def cal_ops(pattern):
    """CALA-type control-only circuit: cycle i: x if p_i, measure -> bit i, if (bit) x."""
    ops = []
    for i, ch in enumerate(pattern):
        reg, j = ("ca", i) if i < 4 else ("cb", i - 4)
        if ch == "1":
            ops.append(("x", C))
        ops.append(("measure", C, (reg, j)))
        ops.append(("if", (reg, j), [("x", C)]))
    return ops


def markov_cal(pattern, e01, e10, q0, q1, pLm, p21):
    """Independent exact enumeration of the classical model (no T1/T2, no gate errors)."""
    dist = {(0, 0): 1.0}  # (state, record-int) -> prob
    for i, ch in enumerate(pattern):
        new = {}
        for (s, rec), pr in dist.items():
            if ch == "1" and s in (0, 1):
                s = 1 - s
            outs = []
            if s == 2:
                outs = [(2, 1, p21), (2, 0, 1 - p21)]
            else:
                pw = e01 if s == 0 else e10
                outs = [(s, s, 1 - pw), (s, 1 - s, pw)]
            for (s1, r, pr1) in outs:
                if pr1 == 0:
                    continue
                branches = [(s1, 1.0)]
                if s1 == 1 and pLm > 0:
                    branches = [(2, pLm), (1, 1 - pLm)]
                for (s2, pr2) in branches:
                    if s2 == 2:
                        flips = [(2, 1.0)]
                    else:
                        qf = q0 if s2 == 0 else q1
                        flips = [(1 - s2, qf), (s2, 1 - qf)]
                    for (s3, pr3) in flips:
                        if pr3 == 0:
                            continue
                        s4 = s3
                        if r == 1 and s3 in (0, 1):
                            s4 = 1 - s3
                        key = (s4, rec | (r << i))
                        new[key] = new.get(key, 0.0) + pr * pr1 * pr2 * pr3
        dist = new
    p = np.zeros(256)
    for (s, rec), pr in dist.items():
        p[rec] += pr
    return P.p256_to_uv(p)


def insert_after_reset(ops, bit, extra_ops):
    out = []
    for o in ops:
        out.append(o)
        if o[0] == "if" and o[1] == bit and o[2] == [("x", C)]:
            out += extra_ops
    return out


def main():
    t0 = time.time()
    res = {}
    tgt = {d: P.target_ops(d) for d in range(1, 11)}
    kf = P.kf_ops("KF")
    kf0 = P.kf_ops("KF0")
    # ---- T1
    dev = 0.0
    n = 0
    for s in ("K-median", "K-mcm3"):
        for name, ops in list(tgt.items()) + [("KF", kf), ("KF0", kf0)]:
            A = P.law(ops, s)
            B = dm_law(ops, s)
            dev = max(dev, float(np.abs(A - B).max()))
            n += 1
    res["T1_default_equals_dmsim"] = dict(n_laws=n, max_abs_dev=dev, ok=dev < 1e-14)
    # ---- T2
    zero = dict(e1=0.0, e2=0.0, T1=None, T2=None)
    worst = 0.0
    cases = 0
    for pat in ("00000000", "01001101", "10110010", "11111111", "10000000"):
        for (e01, e10, q0, q1, pLm, p21) in [(0.01, 0.03, 0.0, 0.0, 0.0, 0.9), (0.02, 0.02, 0.05, 0.1, 0.0, 0.9),
                                             (0.01, 0.04, 0.02, 0.06, 0.05, 0.8), (0.0, 0.0, 0.0, 0.0, 0.2, 1.0),
                                             (0.03, 0.01, 0.3, 0.0, 0.1, 0.5)]:
            ex = P.PhysExtra(e01=e01, e10=e10, q0=q0, q1=q1, pL_meas=pLm, p21=p21, T_L=math.inf)
            A = P.law(cal_ops(pat), "K-median", ex, noise_override=zero)
            B = markov_cal(pat, e01, e10, q0, q1, pLm, p21)
            worst = max(worst, float(np.abs(A - B).max()))
            cases += 1
    res["T2_cal_vs_independent_markov"] = dict(cases=cases, max_abs_dev=worst, ok=worst < 1e-13)
    # ---- T3
    worst = 0.0
    for d, ops in tgt.items():
        ex = P.PhysExtra(q0=1.0, q1=1.0, qnd_bits=(3,))
        A = P.law(ops, "K-median", ex, noise_override=dict(e1=0.0, e2=0.0, e_ro=0.0, T1=None, T2=None))
        ops2 = insert_after_reset(ops, ("ca", 3), [("x", C)])
        B = dm_law(ops2, "K-median", e1=0.0, e2=0.0, e_ro=0.0, T1=None, T2=None)
        worst = max(worst, float(np.abs(A - B).max()))
    res["T3_boundary_flip_equals_inserted_x"] = dict(max_abs_dev=worst, ok=worst < 1e-12)
    # ---- T4
    th = 0.13
    worst = 0.0
    for d in (1, 4, 9):
        ops = tgt[d]
        A = P.law(ops, "K-median", P.PhysExtra(stark=th))
        ops2 = []
        for o in ops:
            ops2.append(o)
            if o[0] == "measure":
                ops2 += [("rz", q, th) for q in range(5) if q != C]
        B = dm_law(ops2, "K-median")
        worst = max(worst, float(np.abs(A - B).max()))
    res["T4_stark_equals_inserted_rz"] = dict(theta=th, max_abs_dev=worst, ok=worst < 1e-12)
    # ---- T5
    pc, pr = 0.07, 0.04
    worst = 0.0
    for d in (2, 7):
        ops = tgt[d]
        A = P.law(ops, "K-median", P.PhysExtra(p_init_c=pc, p_init_r=pr))
        B = np.zeros((16, 16))
        for bits in itertools.product((0, 1), repeat=5):
            w = 1.0
            pre = []
            for q, b in enumerate(bits):
                p = pc if q == C else pr
                w *= p if b else 1 - p
                if b:
                    pre.append(("x", q))
            # x at t=0 must be error-free and take no time to match an ideal initial flip: use e1=0 for the
            # prepended gates by simulating them as a separate exact state preparation
            sim = dmsim.BranchDM(P.noise("K-median"))
            for (_, q) in pre:
                Xs = dmsim.unitary_sop_1q(np.array([[0, 1], [1, 0]], dtype=complex))
                sim.R = sim._apply1(sim.R, Xs, q)
            sim.run_ops(ops)
            B += w * P.p256_to_uv(sim.probs256())
        worst = max(worst, float(np.abs(A - B).max()))
    res["T5_init_equals_mixture"] = dict(p_init_c=pc, p_init_r=pr, max_abs_dev=worst, ok=worst < 1e-13)
    # ---- T6 leakage through a CZ and decay
    pl = 0.03
    ops = [("x", C), ("cz", C, 0), ("measure", C, ("ca", 0)), ("if", ("ca", 0), [("x", C)]),
           ("measure", C, ("ca", 1)), ("if", ("ca", 1), [("x", C)])]
    ex = P.PhysExtra(pL_cz=pl, p21=1.0, T_L=math.inf, e01=0.0, e10=0.0)
    A, sim = P.law(ops, "K-median", ex, noise_override=zero, return_sim=True)
    # healthy: rec ca0 = 1, reset, ca1 = 0 -> u = 1; leaked: ca0 = ca1 = 1 -> u = 3
    t6a = dict(P_u1=float(A[1, 0]), P_u3=float(A[3, 0]), expect_u3=pl, leaked_mass=sim.leaked_mass())
    ok6a = abs(A[3, 0] - pl) < 1e-14 and abs(A[1, 0] - (1 - pl)) < 1e-14
    # decay: leak with prob 1 at the first measurement of |1>, then 50 sx on qubit 0 (1.6 us), then cz(c, 0)
    TL = 2e-6
    ops = [("x", C), ("measure", C, ("ca", 0)), ("if", ("ca", 0), [("x", C)])] + [("sx", 0)] * 50 + \
          [("cz", C, 0), ("measure", C, ("ca", 1)), ("if", ("ca", 1), [("x", C)])]
    ex = P.PhysExtra(pL_meas=1.0, p21=1.0, T_L=TL, e01=0.0, e10=0.0)
    A, sim = P.law(ops, "K-median", ex, noise_override=zero, return_sim=True)
    # timeline: x (32 ns), measure at 32 ns, t_meas 0.6 us -> 0.632 us, cond at +t_ff -> 1.232 us, x takes 32 ns on
    # record-1 branch (time advanced in both), so control at 1.264 us; qubit 0 finishes its 50 sx at 1.6 us ->
    # cz at 1.6 us -> decay over dt = 1.6 us - 1.264 us since the last control event (the conditional at 1.232 us).
    # Decay is first evaluated at the conditional (t = 1.232 us, dt from 0.032 us)
    t_meas0 = 32e-9
    t_cond = t_meas0 + 0.6e-6 + 0.6e-6
    t_cz = 50 * 32e-9
    p_dec1 = 1 - math.exp(-(t_cond - t_meas0) / TL)   # decayed before the conditional x -> reset to |0>
    p_dec2 = (1 - p_dec1) * (1 - math.exp(-(t_cz - t_cond) / TL))  # decayed before the cz -> |1>, read 1, reset
    # record ca1: healthy-reset (p_dec1) -> 0; decayed before cz -> |1> -> 1; still leaked -> 1 (p21 = 1)
    exp_u1 = p_dec1
    exp_u3 = 1 - p_dec1
    ok6b = abs(A[1, 0] - exp_u1) < 1e-12 and abs(A[3, 0] - exp_u3) < 1e-12
    t6b = dict(T_L=TL, P_u1=float(A[1, 0]), expect_u1=exp_u1, P_u3=float(A[3, 0]), expect_u3=exp_u3,
               p_decay_before_cond=p_dec1, p_decay_before_cz=p_dec2)
    res["T6_leakage"] = dict(cz=t6a, decay=t6b, ok=bool(ok6a and ok6b))
    # ---- T7 crosstalk
    kap = 0.02
    out = {}
    ok7 = True
    for nb in range(4):
        pre = [("x", q) for q in P.NEIGHBOURS[:nb]]
        ops = pre + [("measure", C, ("ca", 0)), ("if", ("ca", 0), [("x", C)])]
        A = P.law(ops, "K-median", P.PhysExtra(kappa=kap), noise_override=dict(zero, e_ro=0.01))
        out[nb] = float(A[1, 0])
        ok7 &= abs(A[1, 0] - (0.01 + nb * kap)) < 1e-14
    res["T7_crosstalk"] = dict(kappa=kap, P_rec1_given_ctrl0_by_n_excited=out, ok=bool(ok7))
    # ---- T8 trace and positivity under stress
    stress = [P.PhysExtra(q0=0.2, q1=0.3), P.PhysExtra(q1=0.5, qnd_bits=(3,)),
              P.PhysExtra(e01=0.02, e10=0.1), P.PhysExtra(pL_cz=3e-3, pL_meas=1e-2, p21=0.9),
              P.PhysExtra(pL_cz=3e-3, pL_meas=1e-2, p21=1.0, T_L=math.inf, leak_cz=("phase", 1.0)),
              P.PhysExtra(kappa=0.05), P.PhysExtra(stark=0.3), P.PhysExtra(p_init_c=0.05, p_init_r=0.05),
              P.PhysExtra(q0=0.01, q1=0.02, pL_cz=1e-3, pL_meas=1e-3, kappa=0.01, stark=0.1, p_init_c=0.02,
                          p_init_r=0.02)]
    tr_dev, pmin = 0.0, 1.0
    for ex in stress:
        for ops in (tgt[1], tgt[6], kf, kf0):
            A = P.law(ops, "K-median", ex)
            tr_dev = max(tr_dev, abs(A.sum() - 1))
            pmin = min(pmin, float(A.min()))
    res["T8_trace_positivity"] = dict(n=len(stress) * 4, max_trace_dev=tr_dev, min_prob=pmin,
                                      ok=bool(tr_dev < 1e-12 and pmin > -1e-14))
    # timing
    t1 = time.time()
    P.law(tgt[3], "K-median", P.PhysExtra(pL_cz=1e-3, pL_meas=1e-3))
    res["timing_s"] = dict(one_leak_law=time.time() - t1, total=time.time() - t0)
    res["all_ok"] = bool(all(v["ok"] for k, v in res.items() if isinstance(v, dict) and "ok" in v))
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "p1_selftest.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
