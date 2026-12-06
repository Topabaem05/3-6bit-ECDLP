"""End-to-end noiseless check (W1b): assemble full semiclassical-QPE dynamic circuits from the W1b blocks (package
pattern: H, block, rz(-pi/2^(s-t)) corrections, H, measure, conditional X reset; ca[i] -> record bit i, cb[i] -> bit 4+i)
and compare the exact outcome distribution (dmsim.run_statevector_branches) with the ideal P(u,v|d).
usage: s7_sanity_qpe.py  (runs every available policy/layout for all 7 configs and 10 keys)"""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r1_qasm_audit")
import w1b_common as W  # noqa: E402
import models as MD  # noqa: E402
import dmsim  # noqa: E402
import s6_aggregate as AG  # noqa: E402

PI = math.pi
CONFIGS = AG.CONFIGS


def Hc(q):
    return [("rz", q, PI / 2), ("sx", q), ("rz", q, PI / 2)]


def assemble(blocks, ma, mb, ctrl):
    ops = []
    for idx, b in enumerate(blocks):
        reg, s = ("ca", idx) if idx < ma else ("cb", idx - ma)
        ops += Hc(ctrl)
        ops += [tuple(o) for o in b["ops"]]
        for t in range(s):
            ops.append(("if", (reg, t), [("rz", ctrl, -PI / 2 ** (s - t))]))
        ops += Hc(ctrl)
        ops.append(("measure", ctrl, (reg, s)))
        ops.append(("if", (reg, s), [("x", ctrl)]))
    return ops


def duration(ops, t1q=32e-9, t2q=68e-9, t_meas=0.6e-6, t_ff=0.6e-6):
    """ASAP schedule time (same rules as dmsim.BranchDM: rz virtual, conditional after a fresh bit waits t_ff)."""
    t = [0.0] * 5; bit_t = {}
    for o in ops:
        if o[0] == "cz":
            s0 = max(t[o[1]], t[o[2]]) + t2q; t[o[1]] = t[o[2]] = s0
        elif o[0] in ("sx", "x"):
            t[o[1]] += t1q
        elif o[0] == "rz":
            pass
        elif o[0] == "measure":
            t[o[1]] += t_meas; bit_t[o[2]] = t[o[1]]
        elif o[0] == "if":
            q = o[2][0][1]; bt = bit_t[o[1]]
            fresh = abs(bt - t[q]) < 1e-15
            t0 = max(t[q], bt + t_ff) if fresh else t[q]
            t[q] = t0 + sum(t1q for b in o[2] if b[0] != "rz")
    return max(t)


def fejer(M, x):
    f = x - round(x)
    if abs(f) < 1e-15:
        return 1.0
    return (math.sin(math.pi * M * f) / (M * math.sin(math.pi * f))) ** 2


def ideal(d, ma, mb):
    Ma, Mb = 2 ** ma, 2 ** mb
    P = np.zeros((16, 16))
    for k in range(11):
        fu = np.array([fejer(Ma, k / 11 - u / Ma) for u in range(Ma)])
        fv = np.array([fejer(Mb, (k * d % 11) / 11 - v / Mb) for v in range(Mb)])
        P[:Ma, :Mb] += np.outer(fu, fv) / 11
    return P


def main():
    inst = {d: W.ec_mul(d, W.G) for d in range(1, 11)}
    out = {}
    durs = {}
    for lay in ("T5", "path5"):
        ctrl = MD.LAYOUTS[lay]["control"]
        lib = AG.lconj_library(lay)
        for pol in ("lconj", "lmerged"):
            worst = 0.0; n = 0
            for (ma, mb) in CONFIGS:
                for d, Q in inst.items():
                    if pol == "lconj":
                        if len(lib) < 10:
                            continue
                        blocks = AG.compile_lconj_run(lib, W.G, Q, ma, mb)
                    else:
                        p = os.path.join(AG.BLK, f"lmerged_{lay}_m{ma}{mb}_d{d}.json")
                        if not os.path.exists(p):
                            continue
                        blocks = json.load(open(p))
                    ops = assemble(blocks, ma, mb, ctrl)
                    probs = dmsim.run_statevector_branches(ops)
                    P = dmsim.record_to_uv(probs)
                    tvd = 0.5 * float(np.abs(P - ideal(d, ma, mb)).sum())
                    worst = max(worst, tvd); n += 1
                    durs.setdefault(f"{pol}_{lay}", {})[f"{ma}{mb}_d{d}"] = {"K_median_timing_us": duration(ops) * 1e6,
                                                                            "K_slow_timing_us": duration(ops, t_meas=1.6e-6, t_ff=2.0e-6) * 1e6}
            if n:
                out[f"{pol}_{lay}"] = {"runs_checked": n, "max_tvd_vs_ideal": worst}
                print(pol, lay, n, "runs, max TVD vs ideal", worst, flush=True)
    # negative control: circuit of key d compared against the ideal of key d+1 (must NOT match)
    neg = []
    for lay in ("T5",):
        ctrl = MD.LAYOUTS[lay]["control"]
        for (ma, mb) in [(4, 4), (2, 2)]:
            for d in (3, 7):
                p = os.path.join(AG.BLK, f"lmerged_{lay}_m{ma}{mb}_d{d}.json")
                if os.path.exists(p):
                    P = dmsim.record_to_uv(dmsim.run_statevector_branches(assemble(json.load(open(p)), ma, mb, ctrl)))
                    neg.append({"layout": lay, "m": [ma, mb], "circuit_key": d, "compared_key": d % 10 + 1,
                                "tvd": 0.5 * float(np.abs(P - ideal(d % 10 + 1, ma, mb)).sum())})
    out["negative_control_wrong_key"] = neg
    out["durations"] = durs
    print("negative control (should be large):", [round(x["tvd"], 3) for x in neg])
    json.dump(out, open(os.path.join(W.OUT, "sanity_qpe.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
