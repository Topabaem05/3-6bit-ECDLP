#!/usr/bin/env python3
"""s6_e2e_check.py - end-to-end noiseless check of the common-assignment block sets (policy L-direct).

For every (m_a, m_b) of SPEC section 4, every key d = 1..10 and both layouts, a full semiclassical dynamic circuit is
assembled exactly like the package QASM (R1-verified pattern): per stage H on the control, the block for the stage
constant, conditional rz(-pi/2^(i-t)) on the control for every earlier bit t of the same register, H, measure into
ca[i] / cb[i], conditional X reset.  a-stage i uses [2^(m_a-1-i)]G, b-stage i uses [2^(m_b-1-i)]Q; blocks are picked
by the constant POINT (Q's multiples are computed by EC doubling of Q; d is not used to build the circuit - it is used
only to produce Q and to score against the ideal distribution).
The exact 256-branch statevector (dmsim.run_statevector_branches, record ca[i] -> bit i, cb[i] -> bit 4+i) is compared
with the ideal P(u,v|d) = (1/r) sum_k F_{M_a}(k/r - u/M_a) F_{M_b}(k d/r - v/M_b)."""
import json, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *  # noqa
import dmsim  # noqa  (R1)

CONFIGS = [(2, 2), (2, 3), (3, 2), (3, 3), (3, 4), (4, 3), (4, 4)]


def fejer(M, x):
    f = x - round(x)
    if abs(f) < 1e-15:
        return 1.0
    return (math.sin(math.pi * M * f) / (M * math.sin(math.pi * f))) ** 2


def ideal(d, ma, mb, r=11):
    Ma, Mb = 1 << ma, 1 << mb
    P = np.zeros((16, 16))
    for k in range(r):
        fu = np.array([fejer(Ma, k / r - u / Ma) for u in range(Ma)])
        fv = np.array([fejer(Mb, (k * d % r) / r - v / Mb) for v in range(Mb)])
        P[:Ma, :Mb] += np.outer(fu, fv) / r
    return P


def H(q):
    return [("rz", q, math.pi / 2), ("sx", q), ("rz", q, math.pi / 2)]


def build(blocks_by_point, ctrl, ma, mb, Q):
    ops = []
    for reg, m, base in (("ca", ma, G), ("cb", mb, Q)):
        for i in range(m):
            C = CURVE.mul(1 << (m - 1 - i), base)      # public: repeated doubling of G or Q
            ops += H(ctrl)
            ops += blocks_by_point[tuple(C)]
            for t in range(i):
                ops.append(("if", (reg, t), [("rz", ctrl, -math.pi / 2 ** (i - t))]))
            ops += H(ctrl)
            ops.append(("measure", ctrl, (reg, i)))
            ops.append(("if", (reg, i), [("x", ctrl)]))
    return ops


def main():
    t0 = time.time()
    out = {}
    for layout in ("T5", "path5"):
        bl = {}
        for k in range(1, 11):
            b = json.load(open(os.path.join(HERE, "blocks", f"common_{layout}", f"block_k{k}.json")))
            bl[tuple(b["constant"]["point"])] = load_block_ops(b)
            assert b["control"] == LAYOUTS[layout]["control"]
        ctrl = LAYOUTS[layout]["control"]
        worst = 0.0
        for (ma, mb) in CONFIGS:
            for d in range(1, 11):
                Q = CURVE.mul(d, G)
                ops = build(bl, ctrl, ma, mb, Q)
                probs = dmsim.run_statevector_branches(ops)
                P = dmsim.record_to_uv(probs)
                tvd = 0.5 * float(np.abs(P - ideal(d, ma, mb)).sum())
                out[f"{layout}|{ma},{mb}|d={d}"] = tvd
                worst = max(worst, tvd)
        print(layout, "max TVD over 7 configs x 10 keys:", worst, round(time.time() - t0, 1), flush=True)
    # negative control: swap two stage blocks (wrong constant) must give a large TVD
    layout = "T5"
    bl = {}
    for k in range(1, 11):
        b = json.load(open(os.path.join(HERE, "blocks", f"common_{layout}", f"block_k{k}.json")))
        bl[tuple(b["constant"]["point"])] = load_block_ops(b)
    p1, p2 = tuple(kG(1)), tuple(kG(2))
    bad = dict(bl)
    bad[p1], bad[p2] = bl[p2], bl[p1]
    ops = build(bad, LAYOUTS[layout]["control"], 4, 4, CURVE.mul(7, G))
    P = dmsim.record_to_uv(dmsim.run_statevector_branches(ops))
    neg = 0.5 * float(np.abs(P - ideal(7, 4, 4)).sum())
    print("negative control (blocks for [1]G and [2]G swapped), T5 (4,4) d=7: TVD =", neg)
    json.dump({"tvd": out, "max_tvd": max(out.values()), "negative_control_tvd": neg, "sec": time.time() - t0},
              open(os.path.join(HERE, "out/s6_e2e_check.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
