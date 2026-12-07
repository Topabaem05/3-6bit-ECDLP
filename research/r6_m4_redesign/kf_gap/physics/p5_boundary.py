"""p5_boundary.py -- per-stage-boundary quantities that turn the literature magnitudes into the parameters of p2:

 * CZ count per stage and CZ count touching the control, per key (key order) and for KF;
 * the leaked control mass at the a -> b boundary (just before the first b-stage measurement is irrelevant; we stop
   right after the ca[3] conditional reset) and at the end, for the CZ / measurement leakage grid (K-median);
   this is the per-shot probability of the copy-like 'sticky 1' record pattern that starts in the a-register;
 * the probability that the control does NOT start the next stage in |0> (the carry epsilon of a boundary) in the
   dmsim model and with each added mechanism, from the exact state right after each conditional reset (KF0 and one
   target, so that the control's pre-measurement state is realistic).
Output: out/p5_boundary.json.  Run: python -I p5_boundary.py
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import physlib as P  # noqa: E402

C = P.CONTROL
E = P.PhysExtra
INF = math.inf


def stage_slices(ops):
    """indices of the ops of each stage (stage ends after its conditional reset)."""
    ends = [i for i, o in enumerate(ops) if o[0] == "if" and o[2] == [("x", C)]]
    starts = [0] + [e + 1 for e in ends[:-1]]
    return list(zip(starts, ends))


def cz_counts(ops):
    out = []
    for a, b in stage_slices(ops):
        seg = ops[a:b + 1]
        out.append(dict(cz=sum(1 for o in seg if o[0] == "cz"), cz_ctrl=sum(1 for o in seg if o[0] == "cz" and C in o[1:3])))
    return out


def carry_eps(ops, setting, extra):
    """P(control in |1> or |2>) right after each conditional reset, from the exact branch state."""
    sl = stage_slices(ops)
    eps = []
    for s, (a, b) in enumerate(sl):
        sim = P.PhysBranchDM(P.noise(setting), extra)
        sim.run_ops(ops[:b + 1])
        B = sim.R.shape[0]
        R = sim.R.reshape((B,) + (2,) * 10)
        ar, ac = sim._ax(C)
        idx = [slice(None)] * 11
        idx[ar] = 1
        idx[ac] = 1
        p1 = float(np.real(np.einsum("b...->b", R[tuple(idx)].reshape(B, 16, 16)[:, np.arange(16), np.arange(16)]
                                     [..., None]).sum()))
        tot = float(np.real(np.einsum("bii->b", sim.R.reshape(B, 32, 32)).sum()))
        leak = sim.leaked_mass()
        eps.append(dict(stage=s, P_ctrl_1=p1 / (tot + leak), P_leaked=leak / (tot + leak)))
    return eps


def main():
    res = {}
    tgt = {d: P.target_ops(d) for d in range(1, 11)}
    kf = P.kf_ops("KF")
    kf0 = P.kf_ops("KF0")
    res["cz_per_stage_in_key_order"] = [dict(key=d, stages=cz_counts(tgt[d])) for d in range(1, 11)]
    res["cz_per_stage_KF"] = cz_counts(kf)
    a_ctrl = [sum(s["cz_ctrl"] for s in r["stages"][:4]) for r in res["cz_per_stage_in_key_order"]]
    all_ctrl = [sum(s["cz_ctrl"] for s in r["stages"]) for r in res["cz_per_stage_in_key_order"]]
    res["control_cz_a_register"] = dict(min=min(a_ctrl), max=max(a_ctrl), KF=sum(s["cz_ctrl"] for s in res["cz_per_stage_KF"][:4]))
    res["control_cz_total"] = dict(min=min(all_ctrl), max=max(all_ctrl), KF=sum(s["cz_ctrl"] for s in res["cz_per_stage_KF"]))
    # leaked mass after the a-register and at the end
    lk = []
    for name, ex in [(f"cz {p:g} def", E(pL_cz=p)) for p in (1e-4, 3e-4, 1e-3, 3e-3, 1e-2)] + \
                    [(f"cz {p:g} worst", E(pL_cz=p, p21=1.0, T_L=INF)) for p in (1e-4, 3e-4, 1e-3, 3e-3, 1e-2)] + \
                    [(f"meas {p:g} worst", E(pL_meas=p, p21=1.0, T_L=INF)) for p in (1e-3, 1e-2)]:
        row = dict(name=name)
        for lab, ops in (("target_key7", tgt[7]), ("target_key2", tgt[2]), ("KF", kf)):
            sl = stage_slices(ops)
            sim = P.PhysBranchDM(P.noise("K-median"), ex)
            sim.run_ops(ops[:sl[3][1] + 1])
            row[f"{lab}_after_a"] = sim.leaked_mass()
            sim2 = P.PhysBranchDM(P.noise("K-median"), ex).run_ops(ops)
            row[f"{lab}_end"] = sim2.leaked_mass()
        lk.append(row)
        print(row, flush=True)
    res["leaked_mass"] = lk
    # carry epsilon per boundary
    ce = {}
    for name, ex in [("base (dmsim)", E()), ("nq P-mid", E(q0=0.005, q1=0.01)), ("nq P-high", E(q0=0.01, q1=0.02)),
                     ("nq Rudinger", E(q0=0.033, q1=0.063)), ("ro_asym P-high", E(e01=0.01, e10=0.03)),
                     ("leak_cz 1e-3", E(pL_cz=1e-3))]:
        ce[name] = dict(KF0=carry_eps(kf0, "K-median", ex), target_key7=carry_eps(tgt[7], "K-median", ex))
        print(name, [round(x["P_ctrl_1"] + x["P_leaked"], 4) for x in ce[name]["target_key7"]],
              [round(x["P_ctrl_1"] + x["P_leaked"], 4) for x in ce[name]["KF0"]], flush=True)
    res["carry_eps_after_reset"] = ce
    for s in ("K-slow", "K-mcm5"):
        ce2 = dict(KF0=carry_eps(kf0, s, E()), target_key7=carry_eps(tgt[7], s, E()))
        res["carry_eps_after_reset"][f"base {s}"] = ce2
        print(s, [round(x["P_ctrl_1"], 4) for x in ce2["target_key7"]], flush=True)
    with open(os.path.join(HERE, "out", "p5_boundary.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: res[k] for k in ("control_cz_a_register", "control_cz_total")}, indent=1))


if __name__ == "__main__":
    main()
