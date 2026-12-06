"""Lowering of W1b logical circuits to native ops + exact SPEC section-2 verification + block JSON."""
import json, math, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import models as MD  # noqa: E402
import nativelib as NL  # noqa: E402
import w1b_common as W  # noqa: E402

BASIS = ["cz", "rz", "sx", "x"]


def lower_regcircuit(circ, regmodel):
    """wbfs4 circuit (model bits) -> native ops (incl. move_in/move_out SWAPs of the register model)."""
    m = MD.REGMODELS[regmodel]; lay = m["layout"]; Rg = m["REG"]
    ops = []
    for (_, a, b) in m["move_in"]:
        ops += NL.SWAPn(a, b)
    for g in circ:
        if g[0] == "X":
            ops.append(("x", Rg[g[1]]))
        elif g[0] == "CX":
            ops += NL.CX_any(lay, Rg[g[1]], Rg[g[2]])
        elif g[0] == "CCX":
            a, b, t, pa, pb = g[1:]
            flips = [Rg[a]] * (1 - pa) + [Rg[b]] * (1 - pb)
            ops += [("x", q) for q in flips]
            ops += NL.CCX_template(lay, (Rg[a], Rg[b]), Rg[t])
            ops += [("x", q) for q in flips]
        else:
            raise ValueError(g)
    for (_, a, b) in m["move_out"]:
        ops += NL.SWAPn(a, b)
    return ops


def lower_core(core_ops, layout):
    """reconstructed core ops (W.reconstruct_core) -> native ops. Model bits = REG of the home register model."""
    rm = MD.REGMODELS[MD.COREMODELS[layout]["regmodel"]]; Rg = rm["REG"]; c = MD.LAYOUTS[layout]["control"]
    ops = []
    for kind, mv in core_ops:
        if kind == "X":
            ops += [("x", Rg[q]) for q in range(4) if mv >> q & 1]
        elif kind == "U":
            if mv["gate"] == "CX":
                ops += NL.CX_any(layout, Rg[mv["c"]], Rg[mv["t"]])
            else:
                flips = [Rg[mv["a"]]] * (1 - mv["pa"]) + [Rg[mv["b"]]] * (1 - mv["pb"])
                ops += [("x", q) for q in flips]
                ops += NL.CCX_template(layout, (Rg[mv["a"]], Rg[mv["b"]]), Rg[mv["t"]])
                ops += [("x", q) for q in flips]
        else:  # controlled
            pre = [("x", c)] if mv["side"] == 0 else []
            if mv["gate"] == "CX_C":
                body = NL.CX_any(layout, c, Rg[mv["t"]])
            else:
                fl = [("x", Rg[mv["a"]])] if mv["pa"] == 0 else []
                body = fl + NL.CCX_template(layout, (c, Rg[mv["a"]]), Rg[mv["t"]]) + fl
            ops += pre + body + pre
    return ops


def cz_count(ops):
    return sum(1 for o in ops if o[0] == "cz")


def cz_depth(ops):
    t = [0] * 5; d = 0
    for o in ops:
        if o[0] == "cz":
            v = max(t[o[1]], t[o[2]]) + 1; t[o[1]] = t[o[2]] = v; d = max(d, v)
    return d


def check_edges(ops, layout):
    E = set(MD.LAYOUTS[layout]["edges"]); E |= {(b, a) for a, b in E}
    return all((o[1], o[2]) in E for o in ops if o[0] == "cz")


def qiskit_cleanup(ops, layout, seeds=range(6)):
    """optional peephole/resynthesis with qiskit opt3 on the fixed layout; result accepted only if verified later.
    qubits_initially_zero=False (blocks act on arbitrary states)."""
    from qiskit import QuantumCircuit, transpile
    from qiskit.transpiler import CouplingMap
    qc = QuantumCircuit(5)
    for o in ops:
        if o[0] == "cz":
            qc.cz(o[1], o[2])
        elif o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
        elif o[0] == "x":
            qc.x(o[1])
    E = MD.LAYOUTS[layout]["edges"]
    cm = CouplingMap([list(e) for e in E] + [[b, a] for a, b in E])
    best = None
    for s in seeds:
        tq = transpile(qc, basis_gates=BASIS, coupling_map=cm, optimization_level=3, seed_transpiler=s,
                       initial_layout=list(range(5)), layout_method="trivial", qubits_initially_zero=False)
        if tq.layout is not None and tq.layout.final_layout is not None and list(tq.layout.final_index_layout()) != list(range(5)):
            continue
        o2 = NL.qiskit_to_ops(tq)
        if best is None or (cz_count(o2), cz_depth(o2)) < (cz_count(best), cz_depth(best)):
            best = o2
    return best


def expected_perm(ctrl, regq, frame_in, frame_out, C):
    """SPEC section 2: target map on used states; dc states left as None (free)."""
    pic = W.pi_C(C) if C is not None else list(range(11))
    finv = {v: i for i, v in enumerate(frame_out)}
    tgt = [None] * 32
    for x in range(32):
        c = x >> ctrl & 1
        f = sum(((x >> regq[i]) & 1) << i for i in range(4))
        lab = frame_in[f]
        if lab > 10:
            continue
        lab2 = pic[lab] if c else lab
        f2 = finv[lab2]
        y = x & ~((1 << ctrl) | sum(1 << q for q in regq))
        y |= c << ctrl
        for i in range(4):
            if f2 >> i & 1:
                y |= 1 << regq[i]
        tgt[x] = y
    return tgt


def verify_block(ops, ctrl, regq, frame_in, frame_out, C):
    """exact 32x32 check: one global phase for ALL 32 basis states; dc states (frame_in >= 11) must map to dc states
    (frame_out >= 11) with the same control value.  Returns dict."""
    U = NL.unitary(ops)
    tgt = expected_perm(ctrl, regq, frame_in, frame_out, C)
    perm = [None] * 32
    for x in range(32):
        col = U[:, x]
        y = int(np.argmax(np.abs(col)))
        perm[x] = y
    ok_perm = True
    for x in range(32):
        if tgt[x] is not None:
            ok_perm &= perm[x] == tgt[x]
        else:
            y = perm[x]
            c_in, c_out = x >> ctrl & 1, y >> ctrl & 1
            f_out = sum(((y >> regq[i]) & 1) << i for i in range(4))
            ok_perm &= (c_in == c_out) and frame_out[f_out] > 10
            # other (non-register, non-control) qubits: none (5 qubits total)
    ok_perm &= len(set(perm)) == 32
    dev, phi = NL.perm_unitary_check(U, perm)
    return {"ok": bool(ok_perm and dev < 1e-9), "max_abs_dev": dev, "global_phase": phi,
            "method": "exact 32x32 unitary (numpy, r1lib.unitary_of) vs SPEC s2 map with one global phase; dc states checked to stay dc"}


def block_json(policy, key_d, stage, C, Cname, layout, regq, frame_in, frame_out, ops, ver, generator, extra=None):
    ctrl = MD.LAYOUTS[layout]["control"]
    d = {"policy": policy, "key_d": key_d, "stage": stage,
         "constant": {"name": Cname, "point": list(C) if C is not None else None},
         "layout": layout, "control": ctrl, "register_qubits": list(regq),
         "frame_in": list(map(int, frame_in)), "frame_out": list(map(int, frame_out)),
         "ops": [list(o) for o in ops], "cz": cz_count(ops), "cz_depth": cz_depth(ops),
         "verified": {"max_abs_dev": ver["max_abs_dev"], "method": ver["method"], "ok": ver["ok"]},
         "generator": generator}
    if extra:
        d.update(extra)
    return d
