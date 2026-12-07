"""isafaults.py -- OWN fault operators on ISA circuits (simulating a faulty prepare / transpile step) and OWN harm
classification (own exact noiseless law + own structural placement rules).  No producer code.

A variant is written CONSISTENTLY (qasm + qpy + the workspace manifest rows and set digest), i.e. as if s4b_prepare /
s3c_calib build had produced it, so the only line of defence exercised is the referee audit (registered + hardened).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ownsim as S  # noqa: E402

LOCAL = [2, 3, 4, 16, 23]
LOCAL_EDGES = [(2, 3), (3, 4), (3, 16), (16, 23)]
CONTROL_LOCAL = 3
NATIVE = {"rz", "sx", "x", "cz", "measure", "if_else", "barrier"}


def sha_text(t):
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def load_isa(path_qpy):
    from qiskit import qpy
    with open(path_qpy, "rb") as fh:
        return qpy.load(fh)[0]


def placement_info(emb):
    m = dict(zip(LOCAL, emb))
    edges = {tuple(sorted((m[a], m[b]))) for a, b in LOCAL_EDGES}
    return m, edges, m[CONTROL_LOCAL]


# ------------------------------------------------------------------------------------------- structure (own)
def structure(circ, emb):
    m, edges, ctrl = placement_info(emb)
    st = dict(qubits=set(), bad_ops=set(), cz=0, cz_bad=0, meas_bad=0)

    def walk(c, qmap):
        for ci in c.data:
            qs = [qmap[c.find_bit(q).index] for q in ci.qubits]
            nm = ci.operation.name
            st["qubits"].update(qs)
            if nm not in NATIVE:
                st["bad_ops"].add(nm)
            if nm == "cz":
                st["cz"] += 1
                if tuple(sorted(qs)) not in edges:
                    st["cz_bad"] += 1
            if nm == "measure" and qs[0] != ctrl:
                st["meas_bad"] += 1
            for blk in getattr(ci.operation, "blocks", ()) or ():
                walk(blk, {i: qs[i] for i in range(len(qs))})
    walk(circ, {i: i for i in range(circ.num_qubits)})
    st["outside"] = sorted(st["qubits"] - set(emb))
    return st


def harm(orig, faulty, emb):
    """(harmful, why): law change (own exact law, TVD > 1e-9) or a structural violation of the registered rules
    (qubit outside the placement, CZ off the placed T5 edges, measurement off the control, CZ count change,
    non-native operation)."""
    why = []
    try:
        P0, P1 = S.law_of(orig), S.law_of(faulty)
        tv = S.tvd(P0, P1)
        if tv > 1e-9:
            why.append(f"law_change_tvd={tv:.3g}")
    except S.Unsupported as exc:
        why.append(f"law_unsupported:{exc}")
        tv = None
    a, b = structure(orig, emb), structure(faulty, emb)
    if b["outside"]:
        why.append("qubit_outside_placement")
    if b["cz_bad"]:
        why.append("cz_off_placed_edges")
    if b["meas_bad"]:
        why.append("measure_off_control")
    if a["cz"] != b["cz"]:
        why.append("cz_count_changed")
    if b["bad_ops"]:
        why.append("non_native_op")
    return bool(why), why, tv


# ------------------------------------------------------------------------------------------- operators
def _rebuild(circ, edit):
    """edit(index, ci) -> list of (op, qubits, clbits) to place instead of ci (top level)."""
    new = circ.copy_empty_like()
    for i, ci in enumerate(circ.data):
        for op, qs, cs in edit(i, ci):
            new.append(op, qs, cs)
    return new


def _first(circ, name, k=0, pred=None):
    n = 0
    for i, ci in enumerate(circ.data):
        if ci.operation.name == name and (pred is None or pred(ci)):
            if n == k:
                return i
            n += 1
    return None


def op_del(name, k=0):
    def f(circ, emb):
        idx = _first(circ, name, k)
        if idx is None:
            return None
        return _rebuild(circ, lambda i, ci: [] if i == idx else [(ci.operation, ci.qubits, ci.clbits)])
    return f


def op_ins_x_placed(circ, emb):
    from qiskit.circuit.library import XGate
    m, _e, ctrl = placement_info(emb)
    q = circ.qubits[m[4]]
    mid = len(circ.data) // 2
    return _rebuild(circ, lambda i, ci: ([(XGate(), [q], [])] if i == mid else []) +
                    [(ci.operation, ci.qubits, ci.clbits)])


def op_rz_shift(circ, emb):
    from qiskit.circuit.library import RZGate
    idx = _first(circ, "rz")
    if idx is None:
        return None
    def e(i, ci):
        if i == idx:
            return [(RZGate(float(ci.operation.params[0]) + 0.3), ci.qubits, [])]
        return [(ci.operation, ci.qubits, ci.clbits)]
    return _rebuild(circ, e)


def op_ins_czpair(circ, emb):
    from qiskit.circuit.library import CZGate
    m, _e, ctrl = placement_info(emb)
    qa, qb = circ.qubits[m[3]], circ.qubits[m[16]]
    mid = len(circ.data) // 2
    return _rebuild(circ, lambda i, ci: ([(CZGate(), [qa, qb], []), (CZGate(), [qa, qb], [])] if i == mid else []) +
                    [(ci.operation, ci.qubits, ci.clbits)])


def op_xx_outside(circ, emb):
    from qiskit.circuit.library import XGate
    q = next(i for i in range(circ.num_qubits) if i not in emb)
    qq = circ.qubits[q]
    return _rebuild(circ, lambda i, ci: ([(XGate(), [qq], []), (XGate(), [qq], [])] if i == 0 else []) +
                    [(ci.operation, ci.qubits, ci.clbits)])


def op_cz_nonT5(coupling_edges):
    def f(circ, emb):
        from qiskit.circuit.library import CZGate
        m, edges, ctrl = placement_info(emb)
        cand = [e for e in coupling_edges if (e[0] in emb) != (e[1] in emb)]
        if not cand:
            return None
        a, b = cand[0]
        mid = len(circ.data) // 2
        return _rebuild(circ, lambda i, ci: ([(CZGate(), [circ.qubits[a], circ.qubits[b]], [])] if i == mid else [])
                        + [(ci.operation, ci.qubits, ci.clbits)])
    return f


def op_swap_meas(circ, emb):
    i0 = _first(circ, "measure", 0)
    i1 = _first(circ, "measure", 1)
    if i0 is None or i1 is None:
        return None
    c0, c1 = circ.data[i0].clbits, circ.data[i1].clbits
    def e(i, ci):
        if i == i0:
            return [(ci.operation, ci.qubits, c1)]
        if i == i1:
            return [(ci.operation, ci.qubits, c0)]
        return [(ci.operation, ci.qubits, ci.clbits)]
    return _rebuild(circ, e)


def op_meas_other(circ, emb):
    m, _e, ctrl = placement_info(emb)
    idx = _first(circ, "measure", 0)
    if idx is None:
        return None
    q = circ.qubits[m[2]]
    return _rebuild(circ, lambda i, ci: [(ci.operation, [q] if i == idx else ci.qubits, ci.clbits)])


def op_flip_if(circ, emb):
    idx = _first(circ, "if_else", 0)
    if idx is None:
        return None
    def e(i, ci):
        if i != idx:
            return [(ci.operation, ci.qubits, ci.clbits)]
        op = ci.operation
        cond = op.condition
        if isinstance(cond, tuple):
            newc = (cond[0], 1 - int(cond[1]))
        else:
            from qiskit.circuit.classical import expr as E
            newc = E.logic_not(cond)
        from qiskit.circuit import IfElseOp
        new = IfElseOp(newc, op.blocks[0], op.blocks[1] if len(op.blocks) > 1 else None)
        return [(new, ci.qubits, ci.clbits)]
    return _rebuild(circ, e)


def op_neg_rz_in_if(circ, emb):
    from qiskit.circuit import IfElseOp
    from qiskit.circuit.library import RZGate
    changed = [False]

    def negate_block(b):
        nb = b.copy_empty_like()
        for ci in b.data:
            if ci.operation.name == "rz":
                nb.append(RZGate(-float(ci.operation.params[0])), ci.qubits, ci.clbits)
                changed[0] = True
            else:
                nb.append(ci.operation, ci.qubits, ci.clbits)
        return nb

    def e(i, ci):
        op = ci.operation
        if op.name != "if_else":
            return [(op, ci.qubits, ci.clbits)]
        blocks = [negate_block(b) for b in op.blocks]
        new = IfElseOp(op.condition, blocks[0], blocks[1] if len(blocks) > 1 else None)
        return [(new, ci.qubits, ci.clbits)]
    out = _rebuild(circ, e)
    return out if changed[0] else None


def remap(circ, perm):
    """physical relabelling: qubit q -> perm.get(q, q) (a placement change)."""
    return _rebuild(circ, lambda i, ci: [(ci.operation, [circ.qubits[perm.get(circ.find_bit(q).index,
                                                                                circ.find_bit(q).index)]
                                                         for q in ci.qubits], ci.clbits)])


def op_local_swap(la, lb):
    def f(circ, emb):
        m, _e, _c = placement_info(emb)
        return remap(circ, {m[la]: m[lb], m[lb]: m[la]})
    return f


def t5_embeddings(edges):
    G = {}
    for a, b in edges:
        G.setdefault(a, set()).add(b)
        G.setdefault(b, set()).add(a)
    out = []
    for h, nb in G.items():
        if len(nb) < 3:
            continue
        for c in sorted(nb):
            for d in sorted(G[c] - {h}):
                rest = sorted(nb - {c, d})
                for a in rest:
                    for b in rest:
                        if a != b and len({a, h, b, c, d}) == 5:
                            out.append((a, h, b, c, d))
    return out


def op_other_placement(coupling_edges):
    def f(circ, emb):
        others = [e for e in t5_embeddings(coupling_edges) if not set(e) & set(emb)]
        if not others:
            return None
        o = others[0]
        return remap(circ, {emb[i]: o[i] for i in range(5)})
    return f


def ops(coupling_edges):
    return {
        "del_cz": op_del("cz"), "del_x": op_del("x"), "del_sx": op_del("sx"), "ins_x_placed": op_ins_x_placed,
        "rz_shift": op_rz_shift, "ins_cz_pair": op_ins_czpair, "xx_outside": op_xx_outside,
        "cz_off_T5": op_cz_nonT5(coupling_edges), "swap_meas_bits": op_swap_meas, "measure_other_qubit": op_meas_other,
        "del_if": op_del("if_else"), "flip_if_condition": op_flip_if, "neg_rz_in_if": op_neg_rz_in_if,
        "local_swap_2_4": op_local_swap(2, 4), "local_swap_2_23": op_local_swap(2, 23),
        "other_placement": op_other_placement(coupling_edges)}


# ------------------------------------------------------------------------------------------- writing a variant
def write_variant(ws, cid, circ, kind):
    """kind 'campaign' (operator/isa + isa_manifest.json) or 'PRE' (operator/calib/isa + calib_plan.json)."""
    import qiskit.qasm3 as Q3
    from qiskit import qpy
    if kind == "campaign":
        d = os.path.join(ws, "operator", "isa")
        man_p = os.path.join(d, "isa_manifest.json")
    else:
        d = os.path.join(ws, "operator", "calib", "isa")
        man_p = os.path.join(ws, "operator", "calib", "calib_plan.json")
    txt = Q3.dumps(circ)
    with open(os.path.join(d, f"{cid}.qasm"), "w") as fh:
        fh.write(txt)
    buf = io.BytesIO()
    qpy.dump(circ, buf)
    with open(os.path.join(d, f"{cid}.qpy"), "wb") as fh:
        fh.write(buf.getvalue())
    # QPY must reproduce the QASM text (as the producer's prepare requires)
    with open(os.path.join(d, f"{cid}.qpy"), "rb") as fh:
        back = qpy.load(fh)[0]
    same = Q3.dumps(back) == txt
    man = json.load(open(man_p))
    row = man["circuits"][cid]
    row["isa_qasm_sha256"] = sha_text(txt)
    row["qpy_sha256"] = hashlib.sha256(buf.getvalue()).hexdigest()
    dig = sha_text("\n".join(sorted(r["isa_qasm_sha256"] for r in man["circuits"].values())))
    if kind == "campaign":
        man["isa_set_digest"] = dig
    else:
        man["isa_digest"] = dig
    with open(man_p, "w") as fh:
        json.dump(man, fh, indent=1, sort_keys=True)
        fh.write("\n")
    return dict(qpy_roundtrip_same=same, qasm_parses=_parses(txt))


def _parses(txt):
    import qiskit.qasm3 as Q3
    try:
        Q3.loads(txt)
        return True
    except Exception:
        return False
