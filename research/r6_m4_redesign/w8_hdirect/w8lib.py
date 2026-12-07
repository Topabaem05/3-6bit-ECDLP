"""w8lib.py -- R6 / W8 (track X1, H-direct campaign-v4 delivery): shared helpers for the VERIFICATION side.

NOT used by compile_hdirect.py (the compiler is standard-library only and self-contained).

Own code paths written for this track (other tracks' modules are imported only where stated, for comparison):
  * full_unitary(ops)        -- 32x32 block unitary as an ordered product of dense 32x32 gate matrices built with
                                np.kron (little-endian: basis bit q = local qubit q).  Different method from
                                W4 (column-wise application) and W6b (einsum tensor).
  * check_full / check_domain -- SPEC section 2 / section 8 checks of a block unitary against an EC translation table
  * load_qasm_ops            -- qiskit.qasm3.loads -> own walker -> ops (record bits ca[i] -> i, cb[i] -> 4+i)
  * sv_law                   -- own noiseless branch state-vector simulator (dense matrices) -> 16x16 law [u, v]
  * cut_stages               -- cuts the 8 stage blocks out of a full dynamic circuit, checking the stage template
  * fejer_joint              -- own ideal law P(u, v | d) (Fejer kernel formula of SPEC section 0)
  * referee EC arithmetic    -- v_* functions (referee side only)
  * schedule / aer_circuit   -- own ASAP schedule with the SPEC section 6 semantics and an explicit qiskit-aer
                                circuit (readout error = noiseless ancilla coin + CX, never NoiseModel ReadoutError)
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
ROOT = os.path.dirname(R6)                      # .../research
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
T5_PHYS = [2, 3, 4, 16, 23]
T5_EDGES = {(0, 1), (1, 2), (1, 3), (3, 4)}
CONTROL = 1
NATIVE = {"rz", "sx", "x", "cz"}
P_MOD, A_COEF, B_COEF = 7, 2, 6
G = (1, 3)
R_ORDER = 11


# ------------------------------------------------------------------ io helpers
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    with open(p, "rb") as fh:
        return sha256_bytes(fh.read())


def _conv(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (tuple, set, frozenset)):
        return list(o)
    if isinstance(o, complex):
        return [o.real, o.imag]
    raise TypeError(type(o))


def dumpj(obj, path, indent=1):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=indent, default=_conv)


# ------------------------------------------------------------------ referee-side EC arithmetic (own code)
def v_points():
    return sorted((x, y) for x in range(P_MOD) for y in range(P_MOD)
                  if (y * y - (x ** 3 + A_COEF * x + B_COEF)) % P_MOD == 0)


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
    """REFEREE / VERIFIER ONLY (never used by compile_hdirect.py)."""
    R = None
    for _ in range(k % R_ORDER):
        R = v_add(R, P)
    return R


def v_table(C):
    """pi_C on lexicographic labels 0..10."""
    return [V_LABEL[v_add(V_POINT[l], C)] for l in range(11)]


def v_reachable_domains(ma=4):
    """D_k = {[j * 2^(ma-k)] G : j < 2^k} as sorted lexicographic labels (SPEC section 8; referee-side formula)."""
    return [sorted({V_LABEL[v_mul(j * 2 ** (ma - k), G)] for j in range(2 ** k)}) for k in range(ma)]


def v_stage_points(Q, ma=4, mb=4):
    def chain(P, m):
        out = [P]
        for _ in range(m - 1):
            out.append(v_add(out[-1], out[-1]))
        return out[::-1]
    return chain(G, ma) + chain(Q, mb)


def inv_mod(k):
    return pow(k, -1, R_ORDER)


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
            out.append(("measure", int(o[1]), (str(o[2][0]), int(o[2][1]))))
        elif k == "if":
            out.append(("if", (str(o[1][0]), int(o[1][1])), to_ops(o[2])))
        else:
            raise ValueError(o)
    return out


def ops_json(ops):
    out = []
    for o in ops:
        if o[0] == "if":
            out.append(["if", [o[1][0], o[1][1]], ops_json(o[2])])
        elif o[0] == "measure":
            out.append(["measure", o[1], [o[2][0], o[2][1]]])
        else:
            out.append(list(o))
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


# ------------------------------------------------------------------ own unitary builder (kron products)
_I2 = np.eye(2, dtype=complex)
_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=complex)
_X = np.array([[0, 1], [1, 0]], dtype=complex)


def m1(o):
    if o[0] == "rz":
        t = float(o[2])
        return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]], dtype=complex)
    if o[0] == "sx":
        return _SX
    if o[0] == "x":
        return _X
    raise ValueError(o)


_IDX32 = np.arange(32)


def gate_matrix(o, n=5):
    """Dense 2^n x 2^n matrix of one native gate (little-endian: index bit q = qubit q)."""
    if o[0] == "cz":
        a, b = o[1], o[2]
        assert a != b
        dia = np.where(((np.arange(1 << n) >> a) & 1) & ((np.arange(1 << n) >> b) & 1), -1.0, 1.0)
        return np.diag(dia.astype(complex))
    M = None
    for q in range(n - 1, -1, -1):          # kron(M_{n-1}, ..., M_0)
        f = m1(o) if q == o[1] else _I2
        M = f if M is None else np.kron(M, f)
    return M


def full_unitary(ops, n=5):
    U = np.eye(1 << n, dtype=complex)
    for o in ops:
        U = gate_matrix(o, n) @ U
    return U


def basis_index(c, f, control, rq):
    return (c << control) | sum(((f >> j) & 1) << rq[j] for j in range(4))


def check_columns(U, cols, targets, tol=1e-9):
    """U e_j = e^{i phi} e_{targets[j]} for every j in cols with ONE phase phi."""
    j0 = cols[0]
    a = U[targets[0], j0]
    ph = a / abs(a) if abs(a) > 0.5 else 1.0
    dev = 0.0
    for j, t in zip(cols, targets):
        e = np.zeros(U.shape[0], complex)
        e[t] = ph
        dev = max(dev, float(np.abs(U[:, j] - e).max()))
    return dict(max_abs_dev=dev, ok=bool(dev < tol), phase=complex(ph), n_cols=len(cols))


def check_full(U, table11, comp0, comp1, control, rq, tol=1e-9):
    """SPEC section 2 on ALL 32 basis states: c=0 identity on 0..10, c=1 the EC table on 0..10; labels 11..15 go to
    comp_c (images of 11..15, must lie in 11..15 and form a permutation); one global phase."""
    full0 = list(range(11)) + list(comp0)
    full1 = list(table11) + list(comp1)
    perm_ok = sorted(full0) == list(range(16)) and sorted(full1) == list(range(16))
    perm_ok &= all(x >= 11 for x in comp0) and all(x >= 11 for x in comp1)
    cols, tg = [], []
    for c, tab in ((0, full0), (1, full1)):
        for f in range(16):
            cols.append(basis_index(c, f, control, rq))
            tg.append(basis_index(c, tab[f], control, rq))
    r = check_columns(U, cols, tg, tol)
    r["perm_ok"] = bool(perm_ok)
    r["ok"] = bool(r["ok"] and perm_ok)
    return r


def check_domain(U, table11, domain, control, rq, tol=1e-9):
    """SPEC section 8: only the 2 |domain| columns |c>|l>, l in domain, must map to e^{i phi}|c>|pi_C^c(l)>."""
    cols, tg = [], []
    for c in (0, 1):
        for l in domain:
            cols.append(basis_index(c, l, control, rq))
            tg.append(basis_index(c, table11[l] if c else l, control, rq))
    return check_columns(U, cols, tg, tol)


def extract_completion(U, control, rq):
    """Images of the 16 register labels for c = 0 and c = 1 (argmax per column); -1 if the control flips."""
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


def edges_ok(ops, edges=T5_EDGES):
    return all(tuple(sorted(o[1:])) in edges for o in ops if o[0] == "cz")


def native_ok(ops):
    return all(o[0] in NATIVE for o in ops)


# ------------------------------------------------------------------ QASM3 -> ops (qiskit loader + own walker)
def load_qasm_ops(path, phys=T5_PHYS):
    from qiskit import qasm3
    with open(path) as fh:
        txt = fh.read()
    qc = qasm3.loads(txt)
    lmap = {p: i for i, p in enumerate(phys)}

    def rec(cl):
        loc = qc.find_bit(cl)
        (reg, i), = loc.registers
        if reg.name not in ("ca", "cb"):
            raise ValueError("unexpected classical register " + reg.name)
        return (reg.name, int(i))

    def gate(op, qs):
        nm = op.name
        if nm == "rz":
            return ("rz", qs[0], float(op.params[0]))
        if nm in ("sx", "x"):
            return (nm, qs[0])
        if nm == "cz":
            return ("cz", qs[0], qs[1])
        raise ValueError("non-native gate " + nm)

    ops = []
    for ci in qc.data:
        op = ci.operation
        qs = [lmap[qc.find_bit(q).index] for q in ci.qubits]
        if op.name == "measure":
            ops.append(("measure", qs[0], rec(ci.clbits[0])))
        elif op.name == "if_else":
            cl, val = op.condition
            if val not in (True, 1):
                raise ValueError("condition value")
            if len(op.blocks) > 1 and op.blocks[1] is not None and len(op.blocks[1].data):
                raise ValueError("else branch")
            body = op.blocks[0]
            inner = {body.qubits[j]: qs[j] for j in range(len(qs))}
            ops.append(("if", rec(cl), [gate(b.operation, [inner[q] for q in b.qubits]) for b in body.data]))
        elif op.name == "barrier":
            continue
        else:
            ops.append(gate(op, qs))
    return ops, qc


# ------------------------------------------------------------------ own noiseless branch simulator (dense matrices)
def _rb(reg):
    return reg[1] + (4 if reg[0] == "cb" else 0)


_GM_CACHE = {}


def _gm(o):
    k = tuple(o)
    M = _GM_CACHE.get(k)
    if M is None:
        M = gate_matrix(o)
        if len(_GM_CACHE) < 200000:
            _GM_CACHE[k] = M
    return M


def sv_p256(ops):
    psi = np.zeros((1, 32), complex)
    psi[0, 0] = 1.0
    rec = np.zeros(1, np.int64)
    for o in ops:
        k = o[0]
        if k in ("rz", "sx", "x", "cz"):
            psi = psi @ _gm(o).T
        elif k == "measure":
            m1_ = ((_IDX32 >> o[1]) & 1).astype(bool)
            psi = np.concatenate([psi * (~m1_)[None, :], psi * m1_[None, :]], axis=0)
            rec = np.concatenate([rec, rec | (1 << _rb(o[2]))])
            keep = (np.abs(psi) ** 2).sum(1) > 1e-30
            psi, rec = psi[keep], rec[keep]
        elif k == "if":
            sel = ((rec >> _rb(o[1])) & 1) == 1
            if sel.any():
                sub = psi[sel]
                for g in o[2]:
                    sub = sub @ _gm(g).T
                psi[sel] = sub
        else:
            raise ValueError(o)
    p = np.zeros(256)
    np.add.at(p, rec, (np.abs(psi) ** 2).sum(1))
    return p


def p256_to_uv(p256, tol=1e-9):
    """record r = ca bits 0..3 | cb bits 4..7  ->  P[u, v] (u = r & 15, v = r >> 4)."""
    P = np.zeros((16, 16))
    for r in range(256):
        P[r & 15, r >> 4] += p256[r]
    return P


def tvd(a, b):
    return 0.5 * float(np.abs(np.asarray(a, float) - np.asarray(b, float)).sum())


def fejer(M, x):
    x = np.asarray(x, float)
    s = np.sin(np.pi * x)
    out = np.empty_like(x)
    small = np.abs(s) < 1e-12
    out[small] = 1.0
    out[~small] = (np.sin(np.pi * M * x[~small]) / (M * s[~small])) ** 2
    return out


def fejer_joint(d, ma=4, mb=4, r=R_ORDER):
    Ma, Mb = 2 ** ma, 2 ** mb
    u = np.arange(Ma)[:, None]
    v = np.arange(Mb)[None, :]
    P = np.zeros((Ma, Mb))
    for k in range(r):
        P += fejer(Ma, k / r - u / Ma) * fejer(Mb, (k * d % r) / r - v / Mb)
    return P / r


def fejer_marginal(M=16, r=R_ORDER):
    u = np.arange(M)
    return sum(fejer(M, k / r - u / M) for k in range(r)) / r


def mutual_information(P):
    P = np.asarray(P, float)
    P = P / P.sum()
    pa, pb = P.sum(1), P.sum(0)
    Q = np.outer(pa, pb)
    m = P > 0
    return float(np.sum(P[m] * np.log(P[m] / Q[m])))


def product_tvd(P):
    P = np.asarray(P, float)
    P = P / P.sum()
    return tvd(P, np.outer(P.sum(1), P.sum(0)))


# ------------------------------------------------------------------ stage cutting
H_SEQ = [("rz", CONTROL, math.pi / 2), ("sx", CONTROL), ("rz", CONTROL, math.pi / 2)]


def _is_h(seg):
    return len(seg) == 3 and all(tuple(a) == tuple(b) for a, b in zip(seg, H_SEQ))


def cut_stages(ops, ma=4, mb=4):
    """Template of stage i of register reg (package / W4 pattern):
    H(ctrl) ; block ; [if (reg[t]) rz(-pi/2^(i-t)) ctrl, t < i] ; H(ctrl) ; measure ctrl -> reg[i] ; if (reg[i]) x ctrl.
    Returns (stages, problems); stages[j] = dict(stage='a0'.., ops=block ops)."""
    stages, problems = [], []
    pos = 0
    order = [("ca", i) for i in range(ma)] + [("cb", i) for i in range(mb)]
    for reg, i in order:
        m = next((j for j in range(pos, len(ops)) if ops[j][0] == "measure"), None)
        if m is None or tuple(ops[m][2]) != (reg, i) or ops[m][1] != CONTROL:
            problems.append(f"{reg}{i}: measure missing or wrong")
            break
        seg = ops[pos:m]
        if not _is_h(seg[:3]):
            problems.append(f"{reg}{i}: leading H mismatch")
        if not _is_h(seg[-3:]):
            problems.append(f"{reg}{i}: trailing H mismatch")
        inner = seg[3:-3]
        body = list(inner)
        while body and body[-1][0] == "if":
            body.pop()
        corr = inner[len(body):]
        exp_corr = [("if", (reg, t), [("rz", CONTROL, -math.pi / 2 ** (i - t))]) for t in range(i)]
        if not ops_exact_equal(corr, exp_corr):
            problems.append(f"{reg}{i}: phase corrections differ")
        if any(o[0] in ("if", "measure") for o in body):
            problems.append(f"{reg}{i}: non-unitary op inside block")
        reset = ops[m + 1] if m + 1 < len(ops) else None
        if reset is None or not ops_exact_equal([reset], [("if", (reg, i), [("x", CONTROL)])]):
            problems.append(f"{reg}{i}: conditional reset missing")
        stages.append(dict(stage=f"{'a' if reg == 'ca' else 'b'}{i}", ops=body))
        pos = m + 2
    if pos != len(ops):
        problems.append(f"trailing ops after the last stage: {len(ops) - pos}")
    return stages, problems


# ------------------------------------------------------------------ noise settings (SPEC 6/8 + W5 degradation)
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
for _f in (1.5, 2.0, 2.5):  # x_f: e1, e2, e_ro times f (e_ro capped at 0.5); T1, T2 divided by f
    SETTINGS[f"K-median-x{_f:g}"] = dict(_KM, e1=_KM["e1"] * _f, e2=_KM["e2"] * _f, e_ro=min(0.5, _KM["e_ro"] * _f),
                                         T1=_KM["T1"] / _f, T2=_KM["T2"] / _f)
SETTING_ORDER = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
                 "K-median-x1.5", "K-median-x2", "K-median-x2.5"]


def dm_noise(setting):
    import sys
    p = os.path.join(ROOT, "r1_qasm_audit")
    if p not in sys.path:
        sys.path.insert(0, p)
    import dmsim
    s = SETTINGS[setting]
    return dmsim.Noise(e1=s["e1"], e2=s["e2"], e_ro=s["e_ro"], T1=s["T1"], T2=s["T2"], t1q=s["t1q"], t2q=s["t2q"],
                       t_meas=s["t_meas"], t_ff=s["t_ff"])


def dm_law(ops, setting):
    """Exact law with R1 dmsim.BranchDM (additive SPEC section 6 model).  Returns (P_uv 16x16, duration_s)."""
    import sys
    p = os.path.join(ROOT, "r1_qasm_audit")
    if p not in sys.path:
        sys.path.insert(0, p)
    import dmsim
    sim = dmsim.BranchDM(dm_noise(setting)).run_ops(ops)
    return p256_to_uv(sim.probs256()), max(sim.time)


# ------------------------------------------------------------------ own ASAP schedule (SPEC section 6 semantics)
def schedule(ops, prm):
    """Event list with the dmsim semantics (read from SPEC section 6 and the R1 dmsim documentation):
      ('g1', op)            sx / x: gate, then 1Q depolarizing (lambda = 2 e1), then T1/T2 for t1q; rz: virtual
      ('cz', a, b)          both qubits first wait (idle relaxation) to the later of the two clocks; gate, then 2Q
                            depolarizing (lambda = 4/3 e2), then T1/T2 for t2q on both qubits
      ('idle', q, dt)       relaxation while a qubit waits (partner of a cz, or feed-forward latency)
      ('meas', q, b)        projective; the RECORD is flipped with prob e_ro, the state keeps the true outcome;
                            the measured qubit is busy t_meas (no relaxation on it during t_meas, as in dmsim)
      ('if', b, body)       body on the recorded bit; a conditional on the bit just measured on the same qubit waits
                            until meas_end + t_ff; older bits: no latency.  sx/x in the body: 1Q depolarizing in the
                            executed branch; ('relax', q, dur) for the body duration in both branches.
    Returns (events, duration_s)."""
    t = [0.0] * 5
    bt = {}
    ev = []
    for o in ops:
        k = o[0]
        if k == "rz":
            ev.append(("g1", o))
        elif k in ("sx", "x"):
            ev.append(("g1", o))
            t[o[1]] += prm["t1q"]
        elif k == "cz":
            a, b = o[1], o[2]
            t0 = max(t[a], t[b])
            for q in (a, b):
                if t0 - t[q] > 1e-15:
                    ev.append(("idle", q, t0 - t[q]))
            ev.append(("cz", a, b))
            t[a] = t[b] = t0 + prm["t2q"]
        elif k == "measure":
            q, b = o[1], _rb(o[2])
            ev.append(("meas", q, b))
            t[q] += prm["t_meas"]
            bt[b] = t[q]
        elif k == "if":
            b, body = _rb(o[1]), o[2]
            qs = {g[1] for g in body}
            assert len(qs) == 1
            q = qs.pop()
            fresh = abs(bt[b] - t[q]) < 1e-15
            t0 = max(t[q], bt[b] + prm["t_ff"]) if fresh else t[q]
            if t0 - t[q] > 1e-15:
                ev.append(("idle", q, t0 - t[q]))
            nreal = sum(1 for g in body if g[0] != "rz")
            ev.append(("if", b, body))
            dur = nreal * prm["t1q"]
            if dur > 0:
                ev.append(("relax", q, dur))
            t[q] = t0 + dur
        else:
            raise ValueError(o)
    return ev, max(t)


def aer_circuit(ops, prm, readout="anc_coin"):
    """6-qubit qiskit circuit: local 0..4 + ancilla 5 (readout coin).  All noise as explicit qiskit-aer instructions
    at the positions of schedule(); NO NoiseModel, NO ReadoutError.
    readout = 'anc_coin': reset(anc); X error with prob e_ro on anc (pauli_error); CX(anc -> q); measure q -> rec[b];
              CX(anc -> q).  Record = true outcome XOR coin, post-measurement state = true outcome (SPEC semantics);
              the conditional reset and the phase corrections act on the recorded bit.
    readout = 'wrong_post' (NEGATIVE CONTROL): the second CX is omitted, so the post-measurement state equals the
              recorded bit (wrong semantics), used to show the test detects a wrong readout model."""
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    from qiskit_aer.noise import depolarizing_error, pauli_error, thermal_relaxation_error
    qr = QuantumRegister(6, "q")
    rec = ClassicalRegister(8, "rec")
    qc = QuantumCircuit(qr, rec)
    ev, dur = schedule(ops, prm)
    T1, T2 = prm["T1"], prm["T2"]
    dep1 = depolarizing_error(2.0 * prm["e1"], 1) if prm["e1"] > 0 else None
    dep2 = depolarizing_error(4.0 / 3.0 * prm["e2"], 2) if prm["e2"] > 0 else None
    coin = pauli_error([("X", prm["e_ro"]), ("I", 1.0 - prm["e_ro"])]) if prm["e_ro"] > 0 else None
    cache = {}

    def rl(dt):
        key = round(dt * 1e14)
        if key not in cache:
            cache[key] = thermal_relaxation_error(T1, T2, dt)
        return cache[key]

    def g(c, o):
        if o[0] == "rz":
            c.rz(o[2], o[1])
        elif o[0] == "sx":
            c.sx(o[1])
        else:
            c.x(o[1])

    for e in ev:
        k = e[0]
        if k == "g1":
            g(qc, e[1])
            if e[1][0] != "rz":
                if dep1 is not None:
                    qc.append(dep1, [e[1][1]])
                qc.append(rl(prm["t1q"]), [e[1][1]])
        elif k == "cz":
            qc.cz(e[1], e[2])
            if dep2 is not None:
                qc.append(dep2, [e[1], e[2]])
            qc.append(rl(prm["t2q"]), [e[1]])
            qc.append(rl(prm["t2q"]), [e[2]])
        elif k in ("idle", "relax"):
            qc.append(rl(e[2]), [e[1]])
        elif k == "meas":
            q, b = e[1], e[2]
            if coin is not None:
                qc.reset(5)
                qc.append(coin, [5])
                qc.cx(5, q)
                qc.measure(q, rec[b])
                if readout == "anc_coin":
                    qc.cx(5, q)
            else:
                qc.measure(q, rec[b])
        elif k == "if":
            with qc.if_test((rec[e[1]], 1)):
                for gg in e[2]:
                    g(qc, gg)
                    if gg[0] != "rz" and dep1 is not None:
                        qc.append(dep1, [gg[1]])
        else:
            raise ValueError(e)
    return qc, dur


def counts_to_uv(counts):
    """qiskit counts over the 8-bit 'rec' register (string MSB first = rec[7]..rec[0]) -> 16x16 integer table."""
    T = np.zeros((16, 16), np.int64)
    for s, n in counts.items():
        r = int(s.replace(" ", ""), 2)
        T[r & 15, r >> 4] += n
    return T
