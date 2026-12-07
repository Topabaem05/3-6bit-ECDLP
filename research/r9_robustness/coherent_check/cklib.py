"""cklib.py -- r9 / coherent_check: INDEPENDENT checker's own density-matrix simulator with coherent errors.

Simulation only.  Nothing is sent to IBM; no credentials; no git.  Written from SPEC section 6 semantics
(not a subclass of R1 dmsim; different method):
  * state: one 32x32 density matrix per classical record (branch), array R[B, 32, 32], basis index i = sum_q bit_q 2^q
  * depolarizing channels applied through the twirl identity
        sum_{P in Pauli(n)} P rho P = 2^n Tr_S(rho) (x) I_S,
    i.e. dep1(rho) = (1 - 4p/3) rho + (2p/3) Tr_q(rho) (x) I_q,  dep2 = (1 - 16p/15) rho + (4p/15) Tr_ab(rho) (x) I_ab
    with p1 = 1.5 e1, p2 = 1.25 e2 (average infidelity -> uniform Pauli probability)
  * T1/T2 relaxation (rho00 += g rho11, rho11 *= 1 - g, coherences *= exp(-t/T2), g = 1 - exp(-t/T1)) during every
    sx/x (t1q), after every CZ on both qubits (t2q), in idle gaps (ASAP), feed-forward latency t_ff before a
    conditional on a bit just measured on the same qubit; no relaxation on the measured qubit during t_meas
  * readout: projective, the record is flipped with prob e_ro, the state keeps the true outcome
  * 1Q channels between multi-qubit events are fused per qubit as 4x4 matrices on (rho00, rho01, rho10, rho11)
Coherent errors (this track):
  OR  sx -> Rx(eps) SX,  x -> Rx(xmult * eps) X  (xmult = 2 by default), on every sx / x incl. conditional resets
  CP  cz -> diag(1, 1, 1, -exp(i phi))
  RB  measurement in the basis {R(theta)|0>, R(theta)|1>}, R = Ry (default) or Rx: implemented as
      R(-theta), Z-projective measurement (with record flip e_ro), R(+theta)
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
R9 = os.path.dirname(HERE)
RESEARCH = os.path.dirname(R9)
R6 = os.path.join(RESEARCH, "r6_m4_redesign")
W8 = os.path.join(R6, "w8_hdirect")
PHYS = [2, 3, 4, 16, 23]
CONTROL = 1

# ------------------------------------------------------------------------------------------ noise settings
KMED = dict(e1=2.5e-4, e2=2.0e-3, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t1q=32e-9, t2q=68e-9, t_meas=0.6e-6,
            t_ff=0.6e-6)


def setting(name="K-median", f=1.0, **over):
    """Incoherent base.  name: K-median / K-layered / K-mcm3 / zero.  f: K-median x f (e1, e2, e_ro times f,
    e_ro capped at 0.5; T1, T2 divided by f).  over: explicit overrides."""
    s = dict(KMED)
    if name == "K-layered":
        s["e2"] = 3.35e-3
    elif name == "K-mcm3":
        s["e_ro"] = 3e-2
    elif name == "K-good":
        s.update(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6)
    elif name == "zero":
        s.update(e1=0.0, e2=0.0, e_ro=0.0, T1=None, T2=None)
    if f != 1.0:
        s.update(e1=s["e1"] * f, e2=s["e2"] * f, e_ro=min(0.5, s["e_ro"] * f), T1=s["T1"] / f, T2=s["T2"] / f)
    s.update(over)
    return s


# ------------------------------------------------------------------------------------------ gates
def rzm(t):
    return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]], dtype=complex)


SXM = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=complex)
XM = np.array([[0, 1], [1, 0]], dtype=complex)
I2 = np.eye(2, dtype=complex)


def rxm(a):
    return math.cos(a / 2) * I2 - 1j * math.sin(a / 2) * XM


def rym(a):
    c, s = math.cos(a / 2), math.sin(a / 2)
    return np.array([[c, -s], [s, c]], dtype=complex)


def u_sop(U):
    """4x4 matrix of rho -> U rho U^dag on row-major vec (rho00, rho01, rho10, rho11)."""
    return np.kron(U, U.conj())


ID4 = np.eye(4, dtype=complex)


def dep1_sop(p):
    M = (1 - 4 * p / 3) * ID4.copy()
    M[0, 0] += 2 * p / 3
    M[0, 3] += 2 * p / 3
    M[3, 0] += 2 * p / 3
    M[3, 3] += 2 * p / 3
    return M


def relax_sop(t, T1, T2):
    if T1 is None or T2 is None or t <= 0:
        return ID4.copy()
    g = 1.0 - math.exp(-t / T1)
    c = math.exp(-t / T2)
    M = np.zeros((4, 4), dtype=complex)
    M[0, 0] = 1.0
    M[0, 3] = g
    M[3, 3] = 1.0 - g
    M[1, 1] = c
    M[2, 2] = c
    return M


# ------------------------------------------------------------------------------------------ simulator
class CkDM:
    def __init__(self, s, eps=0.0, xmult=2.0, phi=0.0, theta=0.0, rb_axis="y"):
        self.s = s
        self.p1 = 1.5 * s["e1"]
        self.p2 = 1.25 * s["e2"]
        self.relax_on = s["T1"] is not None and s["T2"] is not None
        self.D1 = dep1_sop(self.p1)
        self.RL1 = self.rl(s["t1q"])
        self.RL2 = self.rl(s["t2q"])
        self.U = dict(sx=rxm(eps) @ SXM, x=rxm(xmult * eps) @ XM)
        self.CH = {k: self.RL1 @ self.D1 @ u_sop(v) for k, v in self.U.items()}   # gate, then dep, then relax
        dcz = np.array([1, 1, 1, -np.exp(1j * phi)], dtype=complex)                 # index 2 bit_a + bit_b
        self.dcz = dcz
        self.theta = theta
        R = rym if rb_axis == "y" else rxm
        self.pre_meas = u_sop(R(-theta)) if theta != 0 else None
        self.post_meas = u_sop(R(theta)) if theta != 0 else None
        self.R = np.zeros((1, 32, 32), dtype=complex)
        self.R[0, 0, 0] = 1.0
        self.rec = np.zeros(1, dtype=np.int64)
        self.pend = [ID4.copy() for _ in range(5)]
        self.t = [0.0] * 5
        self.bit_t = {}

    def rl(self, dt):
        return relax_sop(dt, self.s["T1"], self.s["T2"]) if self.relax_on else ID4.copy()

    # ---- primitive actions on R (selected branches)
    @staticmethod
    def _apply1(R, M, q):
        B = R.shape[0]
        H, L = 32 >> (q + 1), 1 << q
        T = R.reshape(B, H, 2, L, H, 2, L)
        M4 = M.reshape(2, 2, 2, 2)                     # [r_out, c_out, r_in, c_in]
        out = np.tensordot(M4, T, axes=([2, 3], [2, 5]))  # (ro, co, B, H, L, H, L)
        out = out.transpose(2, 3, 0, 4, 5, 1, 6)
        return np.ascontiguousarray(out).reshape(B, 32, 32)

    def flush(self, q):
        M = self.pend[q]
        if not np.array_equal(M, ID4):
            self.R = self._apply1(self.R, M, q)
        self.pend[q] = ID4.copy()

    def idle(self, q, t_to):
        dt = t_to - self.t[q]
        if dt > 1e-15:
            self.pend[q] = self.rl(dt) @ self.pend[q]
            self.t[q] = t_to

    def _dep2(self, a, b):
        p = self.p2
        if p == 0:
            return
        B = self.R.shape[0]
        T = self.R.reshape((B,) + (2,) * 10)
        ra, rb_ = 1 + (4 - a), 1 + (4 - b)
        ca, cb = 6 + (4 - a), 6 + (4 - b)
        # partial trace over a and b
        def sl(ia, ib):
            idx = [slice(None)] * 11
            idx[ra], idx[ca], idx[rb_], idx[cb] = ia, ia, ib, ib
            return tuple(idx)
        tr = sum(T[sl(ia, ib)] for ia in (0, 1) for ib in (0, 1))
        T *= (1 - 16 * p / 15)
        for ia in (0, 1):
            for ib in (0, 1):
                T[sl(ia, ib)] += (4 * p / 15) * tr
        self.R = T.reshape(B, 32, 32)

    # ---- ops
    def gate1(self, op):
        q = op[1]
        if op[0] == "rz":
            self.pend[q] = u_sop(rzm(op[2])) @ self.pend[q]
            return
        self.pend[q] = self.CH[op[0]] @ self.pend[q]
        self.t[q] += self.s["t1q"]

    def cz(self, a, b):
        t0 = max(self.t[a], self.t[b])
        self.idle(a, t0)
        self.idle(b, t0)
        self.flush(a)
        self.flush(b)
        i = np.arange(32)
        d = self.dcz[2 * ((i >> a) & 1) + ((i >> b) & 1)]
        self.R *= d[None, :, None] * d.conj()[None, None, :]
        self._dep2(a, b)
        self.pend[a] = self.RL2.copy()
        self.pend[b] = self.RL2.copy()
        self.t[a] = self.t[b] = t0 + self.s["t2q"]

    def measure(self, q, bit):
        if self.pre_meas is not None:
            self.pend[q] = self.pre_meas @ self.pend[q]
        self.flush(q)
        i = np.arange(32)
        z = ((i >> q) & 1)
        m0 = (z == 0)
        R0 = self.R * (m0[:, None] & m0[None, :])[None]
        R1 = self.R * ((~m0)[:, None] & (~m0)[None, :])[None]
        e = self.s["e_ro"]
        self.R = np.concatenate([(1 - e) * R0 + e * R1, e * R0 + (1 - e) * R1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << bit)])
        if self.post_meas is not None:
            self.pend[q] = self.post_meas.copy()
        self.t[q] += self.s["t_meas"]
        self.bit_t[bit] = self.t[q]

    def cond(self, bit, body):
        qs = {o[1] for o in body}
        assert len(qs) == 1
        q = qs.pop()
        self.flush(q)
        bt = self.bit_t[bit]
        if abs(bt - self.t[q]) < 1e-15:
            t0 = max(self.t[q], bt + self.s["t_ff"])
        else:
            t0 = self.t[q]
        self.idle(q, t0)
        self.flush(q)
        M = ID4.copy()
        dur = 0.0
        for o in body:
            if o[0] == "rz":
                M = u_sop(rzm(o[2])) @ M
            else:
                M = self.CH[o[0]] @ M
                dur += self.s["t1q"]
        sel = ((self.rec >> bit) & 1) == 1
        if sel.any():
            self.R[sel] = self._apply1(self.R[sel], M, q)
        if dur > 0 and self.relax_on and (~sel).any():
            self.R[~sel] = self._apply1(self.R[~sel], self.rl(dur), q)
        self.t[q] = t0 + dur

    def run(self, ops):
        for o in ops:
            k = o[0]
            if k == "cz":
                self.cz(o[1], o[2])
            elif k in ("rz", "sx", "x"):
                self.gate1(o)
            elif k == "measure":
                self.measure(o[1], bitpos(o[2]))
            elif k == "if":
                self.cond(bitpos(o[1]), o[2])
            else:
                raise ValueError(o)
        return self

    def law(self):
        """256-cell law, cell x = 16 u + v, u = ca bits (ca[i] -> bit i), v = cb bits."""
        tr = np.real(np.einsum("bii->b", self.R))
        P = np.zeros(256)
        cells = 16 * (self.rec & 15) + (self.rec >> 4)
        np.add.at(P, cells, tr)
        return P


def bitpos(r):
    return int(r[1]) + (4 if r[0] == "cb" else 0)


def law(ops, s, **coh):
    P = CkDM(s, **coh).run(ops).law()
    P = np.clip(P, 0, None)
    return P / P.sum()


# ------------------------------------------------------------------------------------------ circuits
P_MOD, A_COEF, B_COEF, G = 7, 2, 6, (1, 3)


def ec_add(P, Q):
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


def ec_mul(k, P):
    R = None
    for _ in range(k):
        R = ec_add(R, P)
    return R


def parse_qasm(path):
    """Own minimal OpenQASM 3 reader for the delivered native-gate files -> ops (local qubits 0..4)."""
    loc = {p: i for i, p in enumerate(PHYS)}
    ops, stack = [], []
    cur = ops
    for raw in open(path):
        ln = raw.split("//")[0].strip()
        if not ln or ln.startswith(("OPENQASM", "include", "bit[")):
            continue
        m = re.match(r"if \((ca|cb)\[(\d)\] == true\) \{$", ln)
        if m:
            body = []
            cur.append(("if", (m.group(1), int(m.group(2))), body))
            stack.append(cur)
            cur = body
            continue
        if ln == "}":
            cur = stack.pop()
            continue
        m = re.match(r"rz\(([^)]+)\) \$(\d+);$", ln)
        if m:
            cur.append(("rz", loc[int(m.group(2))], float(m.group(1))))
            continue
        m = re.match(r"(sx|x) \$(\d+);$", ln)
        if m:
            cur.append((m.group(1), loc[int(m.group(2))]))
            continue
        m = re.match(r"cz \$(\d+), \$(\d+);$", ln)
        if m:
            cur.append(("cz", loc[int(m.group(1))], loc[int(m.group(2))]))
            continue
        m = re.match(r"measure \$(\d+) -> (ca|cb)\[(\d)\];$", ln)
        if m:
            cur.append(("measure", loc[int(m.group(1))], (m.group(2), int(m.group(3)))))
            continue
        raise ValueError(f"unparsed line: {ln}")
    assert not stack
    return ops


_CIRC = {}


def circuits():
    """My own circuit set, keyed by MY labels (no file IDs):
    T<d> (d = 1..10, target for Q = [d]G), KAT<k> (k = 2, 3: the same public compile of Q = [k]G), KF (delivered
    key-free control: kf_build.build_kf() default), CALA..CALD (registered canary QASM), KF0, CALZ, CALT, CALZXT
    (registered pre-job QASM)."""
    if _CIRC:
        return _CIRC
    sys.path.insert(0, W8)
    import compile_hdirect as C  # noqa: E402  (pinned table-keyed compiler; keyed by Q coordinates)
    import kf_build as K  # noqa: E402
    for d in range(1, 11):
        Q = ec_mul(d, G)
        _CIRC[f"T{d}"] = [tuple(o) if o[0] != "if" else o for o in C.compile_public(7, 2, 6, G, Q)["ops"]]
    _CIRC["KAT2"] = _CIRC["T2"]
    _CIRC["KAT3"] = _CIRC["T3"]
    _CIRC["KF"] = K.build_kf()[0]
    for nm, rel in (("CALA", "w7_campaign/circuits/CALA.qasm"), ("CALB", "w7_campaign/circuits/CALB.qasm"),
                    ("CALC", "w11_campaign_v4/circuits/CALC.qasm"), ("CALD", "w11_campaign_v4/circuits/CALD.qasm"),
                    ("KF0", "w13_campaign_v4_1/protocol/circuits/KF0.qasm"),
                    ("CALZ", "w13_campaign_v4_1/protocol/circuits/CALZ.qasm"),
                    ("CALT", "w13_campaign_v4_1/protocol/circuits/CALT.qasm"),
                    ("CALZXT", "w13_campaign_v4_1/protocol/circuits/CALZXT.qasm")):
        _CIRC[nm] = parse_qasm(os.path.join(R6, rel))
    return _CIRC


CAMPAIGN_CIRCS = [f"T{d}" for d in range(1, 11)] + ["KF", "CALA", "CALB", "CALC", "CALD"]   # KAT2/3 = T2/T3
PREJOB_CIRCS = ["KF0", "CALZ", "CALT", "CALZXT"]


def all_laws(s, coh, names=None):
    C = circuits()
    names = names or (CAMPAIGN_CIRCS + PREJOB_CIRCS)
    out = {nm: law(C[nm], s, **coh) for nm in names}
    if "T2" in out:
        out["KAT2"] = out["T2"]
    if "T3" in out:
        out["KAT3"] = out["T3"]
    return out


# ------------------------------------------------------------------------------------------ misc
def avg_infid_1q(U, V):
    """average gate infidelity of U relative to V (2x2)."""
    f = abs(np.trace(V.conj().T @ U) / 2) ** 2
    return (2 / 3) * (1 - f)


def tag_of(d):
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]


def dumpj(obj, path):
    def cv(o):
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.bool_):
            return bool(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        raise TypeError(type(o).__name__)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, default=cv, ensure_ascii=False)
