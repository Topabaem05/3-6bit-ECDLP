"""w6lib.py -- R6 / W6b shared helpers written for this track (verification side, NOT used by compile_strict.py).

Independent code paths (do not import w4lib / w5lib / vlib for these):
  * own_unitary(ops)      -- 32x32 block unitary by applying gates to the identity column-by-column
                             (einsum on a (2,)*5 tensor; little-endian: basis bit q = qubit q)
  * ec_* / curve tables   -- own EC arithmetic for the VERIFIER (referee side); compile_strict has its own copy
  * load_qasm_ops(path)   -- qiskit.qasm3.loads -> own walker -> ops (record bits ca[i] -> i, cb[i] -> 4+i)
  * sv_records(ops)       -- own noiseless branch state-vector simulator (256-record probabilities)
  * cut_stages(ops)       -- cuts the 8 stage blocks out of a full dynamic circuit (template check included)
  * spec_check(U, table16_c0, table16_c1, control, rq) -- SPEC section 2 check on all 32 basis states
Conventions: SPEC sections 0-3 (local qubits 0..4, T5 edges (0,1)(1,2)(1,3)(3,4), control = local 1).
"""
from __future__ import annotations

import hashlib
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.dirname(HERE)
ROOT = os.path.dirname(R6)
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
T5_PHYS = [2, 3, 4, 16, 23]
T5_EDGES = {(0, 1), (1, 2), (1, 3), (3, 4)}
CONTROL = 1
NATIVE = {"rz", "sx", "x", "cz"}
P_MOD, A_COEF, B_COEF = 7, 2, 6
G = (1, 3)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    with open(p, "rb") as fh:
        return sha256_bytes(fh.read())


def dumpj(obj, path):
    def conv(o):
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, tuple):
            return list(o)
        raise TypeError(type(o))
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, default=conv)


# ------------------------------------------------------------------ verifier-side EC arithmetic (own code)
def v_points():
    pts = sorted((x, y) for x in range(P_MOD) for y in range(P_MOD)
                 if (y * y - (x ** 3 + A_COEF * x + B_COEF)) % P_MOD == 0)
    return pts


V_PTS = v_points()
V_LABEL = {None: 0}
V_LABEL.update({p: i + 1 for i, p in enumerate(V_PTS)})
V_POINT = {v: k for k, v in V_LABEL.items()}


def v_add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % P_MOD == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_COEF) * pow(2 * y1, -1, P_MOD) % P_MOD
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P_MOD) % P_MOD
    x3 = (lam * lam - x1 - x2) % P_MOD
    return (x3, (lam * (x1 - x3) - y1) % P_MOD)


def v_mul(k, P):
    """Referee/verifier only (never used by compile_strict)."""
    R = None
    for _ in range(k):
        R = v_add(R, P)
    return R


def v_table(C):
    """pi_C on lexicographic labels 0..10."""
    return [V_LABEL[v_add(V_POINT[l], C)] for l in range(11)]


def v_stage_points(Q, ma=4, mb=4):
    def chain(P, m):
        out = [P]
        for _ in range(m - 1):
            out.append(v_add(out[-1], out[-1]))
        return out[::-1]
    return chain(G, ma) + chain(Q, mb)


# ------------------------------------------------------------------ ops helpers
def to_ops(lst):
    out = []
    for o in lst:
        k = o[0]
        if k == "rz":
            out.append(("rz", int(o[1]), float(o[2])))
        elif k == "cz":
            out.append(("cz", int(o[1]), int(o[2])))
        elif k in ("sx", "x"):
            out.append((k, int(o[1])))
        elif k == "measure":
            out.append(("measure", int(o[1]), (o[2][0], int(o[2][1]))))
        elif k == "if":
            out.append(("if", (o[1][0], int(o[1][1])), to_ops(o[2])))
        else:
            raise ValueError(o)
    return out


def ops_exact_equal(a, b):
    """Bit-exact equality (floats compared with ==)."""
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x[0] != y[0]:
            return False
        if x[0] == "if":
            if tuple(x[1]) != tuple(y[1]) or not ops_exact_equal(x[2], y[2]):
                return False
        elif x[0] == "measure":
            if x[1] != y[1] or tuple(x[2]) != tuple(y[2]):
                return False
        elif tuple(x) != tuple(y):
            return False
    return True


def cz_count(ops):
    n = 0
    for o in ops:
        if o[0] == "cz":
            n += 1
        elif o[0] == "if":
            n += cz_count(o[2])
    return n


def cz_depth(ops, nq=5):
    lvl = [0] * nq
    for o in ops:
        if o[0] == "cz":
            m = max(lvl[o[1]], lvl[o[2]]) + 1
            lvl[o[1]] = lvl[o[2]] = m
    return max(lvl)


def n_sx_x(ops):
    n = 0
    for o in ops:
        if o[0] in ("sx", "x"):
            n += 1
        elif o[0] == "if":
            n += n_sx_x(o[2])
    return n


# ------------------------------------------------------------------ own unitary builder (column tensor einsum)
_M_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=complex)
_M_X = np.array([[0, 1], [1, 0]], dtype=complex)


def _m1(o):
    if o[0] == "rz":
        t = o[2]
        return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]], dtype=complex)
    if o[0] == "sx":
        return _M_SX
    if o[0] == "x":
        return _M_X
    raise ValueError(o)


_LET = "abcde"


def own_unitary(ops, n=5):
    """U[:, j] = block applied to basis state j.  Tensor axes: axis 0 = column index, axes 1..n = qubits n-1..0."""
    T = np.eye(1 << n, dtype=complex).T.reshape((1 << n,) + (2,) * n)  # T[j, b_{n-1}, ..., b_0] = <b|j>
    sub_in = "z" + _LET[:n]
    for o in ops:
        if o[0] == "cz":
            ax1, ax2 = 1 + (n - 1 - o[1]), 1 + (n - 1 - o[2])
            idx = [slice(None)] * (n + 1)
            idx[ax1] = 1
            idx[ax2] = 1
            T[tuple(idx)] *= -1.0
        else:
            q = o[1]
            ch = _LET[n - 1 - q]
            sub_out = sub_in.replace(ch, "y")
            # output subscripts = input subscripts with the qubit letter renamed to y: axis order is unchanged
            T = np.ascontiguousarray(np.einsum(f"y{ch},{sub_in}->{sub_out}", _m1(o), T))
    return T.reshape(1 << n, 1 << n).T


def basis_index(c, f, control, rq):
    return (c << control) | sum(((f >> j) & 1) << rq[j] for j in range(4))


def spec_check(U, table_c0, table_c1, control, rq, tol=1e-9):
    """SPEC section 2 on ALL 32 basis states with identity frames.
    table_cX: 16-entry permutation of register labels for control value X (used labels 0..10 must follow the EC table
    (identity for c=0); 11..15 must map into 11..15).  Requirement: U e_{c,f} = e^{i phi} e_{c, table_c[f]} with ONE phi.
    Returns dict(max_abs_dev, phase, n_cols=32, perm_ok)."""
    perm_ok = sorted(table_c0) == list(range(16)) and sorted(table_c1) == list(range(16))
    perm_ok &= all(table_c0[l] == l for l in range(11))
    perm_ok &= all(table_c0[l] >= 11 for l in range(11, 16)) and all(table_c1[l] >= 11 for l in range(11, 16))
    j0 = basis_index(0, 0, control, rq)
    ph = U[j0, j0] / abs(U[j0, j0]) if abs(U[j0, j0]) > 0.5 else 1.0
    dev = 0.0
    for c in (0, 1):
        tab = table_c1 if c else table_c0
        for f in range(16):
            j = basis_index(c, f, control, rq)
            e = np.zeros(32, complex)
            e[basis_index(c, tab[f], control, rq)] = ph
            dev = max(dev, float(np.abs(U[:, j] - e).max()))
    return dict(max_abs_dev=dev, ok=bool(perm_ok and dev < tol), perm_ok=bool(perm_ok), phase=complex(ph))


def extract_completion(U, control, rq):
    """For a block that is a controlled permutation up to one phase: the 16-entry images for c = 0 and c = 1."""
    tabs = {}
    for c in (0, 1):
        t = []
        for f in range(16):
            col = U[:, basis_index(c, f, control, rq)]
            o = int(np.argmax(np.abs(col)))
            cc = (o >> control) & 1
            ff = sum(((o >> rq[j]) & 1) << j for j in range(4))
            t.append(ff if cc == c else -1)
        tabs[c] = t
    return tabs[0], tabs[1]


# ------------------------------------------------------------------ QASM3 -> own ops (qiskit loader + own walker)
def load_qasm_ops(path_or_text, phys=T5_PHYS):
    from qiskit import qasm3
    txt = open(path_or_text).read() if "\n" not in path_or_text else path_or_text
    qc = qasm3.loads(txt)
    lmap = {p: i for i, p in enumerate(phys)}

    def recname(cl, circ):
        loc = circ.find_bit(cl)
        (reg, i), = loc.registers
        assert reg.name in ("ca", "cb"), reg.name
        return (reg.name, i)

    def gate(op, qs):
        nm = op.name
        if nm == "rz":
            return ("rz", qs[0], float(op.params[0]))
        if nm in ("sx", "x"):
            return (nm, qs[0])
        if nm == "cz":
            return ("cz", qs[0], qs[1])
        raise ValueError(f"non-native gate {nm}")

    ops = []
    for ci in qc.data:
        op = ci.operation
        qs = [lmap[qc.find_bit(q).index] for q in ci.qubits]
        if op.name == "measure":
            ops.append(("measure", qs[0], recname(ci.clbits[0], qc)))
        elif op.name == "if_else":
            cl, val = op.condition
            assert val in (True, 1)
            assert len(op.blocks) == 1 or op.blocks[1] is None or len(op.blocks[1].data) == 0
            body = op.blocks[0]
            inner = {body.qubits[j]: qs[j] for j in range(len(qs))}
            ops.append(("if", recname(cl, qc), [gate(b.operation, [inner[q] for q in b.qubits]) for b in body.data]))
        elif op.name == "barrier":
            continue
        else:
            ops.append(gate(op, qs))
    return ops, qc


# ------------------------------------------------------------------ own noiseless branch simulator
def _rb(reg):
    return reg[1] + (4 if reg[0] == "cb" else 0)


def sv_records(ops):
    psi = np.zeros((1, 32), complex)
    psi[0, 0] = 1.0
    rec = np.zeros(1, np.int64)
    idx = np.arange(32)

    def ap1(P, o):
        M = _m1(o)
        q = o[1]
        B = P.shape[0]
        t = P.reshape(B, 1 << (4 - q), 2, 1 << q)
        t = np.einsum("ij,bajc->baic", M, t)
        return t.reshape(B, 32)

    for o in ops:
        k = o[0]
        if k == "cz":
            s = np.where(((idx >> o[1]) & 1) & ((idx >> o[2]) & 1), -1.0, 1.0)
            psi = psi * s[None, :]
        elif k in ("rz", "sx", "x"):
            psi = ap1(psi, o)
        elif k == "measure":
            m1 = ((idx >> o[1]) & 1).astype(bool)
            psi = np.concatenate([psi * (~m1)[None, :], psi * m1[None, :]], axis=0)
            rec = np.concatenate([rec, rec | (1 << _rb(o[2]))])
            keep = (np.abs(psi) ** 2).sum(1) > 1e-30
            psi, rec = psi[keep], rec[keep]
        elif k == "if":
            sel = ((rec >> _rb(o[1])) & 1) == 1
            if sel.any():
                sub = psi[sel]
                for g in o[2]:
                    sub = ap1(sub, g)
                psi[sel] = sub
        else:
            raise ValueError(o)
    p = np.zeros(256)
    np.add.at(p, rec, (np.abs(psi) ** 2).sum(1))
    return p


def rec_to_uv(p256, ma=4, mb=4):
    P = np.zeros((1 << ma, 1 << mb))
    for r in range(256):
        a, b = r & 15, r >> 4
        if (a >> ma) or (b >> mb):
            assert p256[r] < 1e-9
            continue
        P[a, b] += p256[r]
    return P


def tvd(a, b):
    return 0.5 * float(np.abs(np.asarray(a, float) - np.asarray(b, float)).sum())


# ------------------------------------------------------------------ stage cutting
H_SEQ = [("rz", CONTROL, math.pi / 2), ("sx", CONTROL), ("rz", CONTROL, math.pi / 2)]


def _is_h(seg):
    return len(seg) == 3 and all(tuple(a) == tuple(b) for a, b in zip(seg, H_SEQ))


def cut_stages(ops, ma=4, mb=4):
    """Return list of dicts (stage, block_ops) and a template report.  Template of stage i of register reg:
    H(ctrl) ; block ; [if (reg[t]) rz(-pi/2^(i-t)) ctrl for t < i] ; H(ctrl) ; measure ctrl -> reg[i] ; if (reg[i]) x ctrl."""
    stages = []
    pos = 0
    problems = []
    order = [("ca", i) for i in range(ma)] + [("cb", i) for i in range(mb)]
    for reg, i in order:
        # find the measure of this stage
        m = None
        for j in range(pos, len(ops)):
            if ops[j][0] == "measure":
                m = j
                break
        if m is None or tuple(ops[m][2]) != (reg, i) or ops[m][1] != CONTROL:
            problems.append(f"stage {reg}{i}: measure missing/wrong {ops[m] if m is not None else None}")
            break
        seg = ops[pos:m]
        if not _is_h(seg[:3]):
            problems.append(f"{reg}{i}: leading H mismatch")
        if not _is_h(seg[-3:]):
            problems.append(f"{reg}{i}: trailing H mismatch")
        body = seg[3:-3]
        ncorr = 0
        while body and body[-1][0] == "if":
            ncorr += 1
            body = body[:-1]
        corr = seg[3 + len(body):-3]
        exp_corr = [("if", (reg, t), [("rz", CONTROL, -math.pi / 2 ** (i - t))]) for t in range(i)]
        if len(corr) != len(exp_corr) or not ops_exact_equal(corr, exp_corr):
            problems.append(f"{reg}{i}: phase corrections differ")
        if any(o[0] in ("if", "measure") for o in body):
            problems.append(f"{reg}{i}: non-unitary op inside block")
        reset = ops[m + 1] if m + 1 < len(ops) else None
        if reset is None or not ops_exact_equal([reset], [("if", (reg, i), [("x", CONTROL)])]):
            problems.append(f"{reg}{i}: conditional reset missing")
        stages.append(dict(stage=f"{'a' if reg == 'ca' else 'b'}{i}", ops=body))
        pos = m + 2
    if pos != len(ops):
        problems.append(f"trailing ops after last stage: {len(ops) - pos}")
    return stages, problems


# ------------------------------------------------------------------ settings (SPEC 6/8 + W5 degradation definition)
_KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
SETTINGS = {
    "K-median": dict(_KM),
    "K-layered": dict(_KM, e2=3.35e-3),
    "K-good": dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6,
                   t_ff=0.6e-6),
    "K-slow": dict(_KM, t_meas=1.6e-6, t_ff=2.0e-6),
    "K-mcm3": dict(_KM, e_ro=3e-2),
    "K-mcm5": dict(_KM, e_ro=5e-2),
}
for _f in (1.5, 2.0, 2.5):  # W5 scenario_override: e1, e2, e_ro x f (e_ro capped at 0.5), T1, T2 / f
    SETTINGS[f"K-median-x{_f:g}"] = dict(_KM, e1=_KM["e1"] * _f, e2=_KM["e2"] * _f, e_ro=min(0.5, _KM["e_ro"] * _f),
                                         T1=_KM["T1"] / _f, T2=_KM["T2"] / _f)
SETTING_ORDER = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
                 "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
