"""h8lib.py -- independent verifier H8 (M4H, campaign v4.1): own library.

Own code (written for this verification from the registration text, not copied from producer code):
  * registration loading + sha256 / pin checks
  * own KF-G e-value (registration kf_g.statistic text)
  * own Job B PUB-order derivation (registration job_b_pub_order.algorithm text)
  * own order guard, canary, gate / Job B validity / outcome rules (registration gate / job_b_validity / outcome_table)
  * own noiseless dynamic-circuit simulator (branch statevector) for qiskit circuits, own ideal key law (brute-force sum)
Producer modules are loaded only as systems under test (SUT), always after a sha256 check against the registration.
Nothing here writes an ID -> key pairing.  Simulation only; nothing is submitted anywhere.
"""
from __future__ import annotations

import hashlib
import hmac
import importlib.util
import json
import math
import os
import sys

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
REG_REL = "w13_campaign_v4_1/campaign_v4_1.json"
REG_PATH = os.path.join(R6, REG_REL)
REG_SHA_START = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"   # read at 18:54 KST
SCRATCH = "/private/tmp/claude-501/s/460337186513/scratchpad/h8v41"
R = 11
KEYS = list(range(1, 11))


# ============================================================================================ io
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def _jd(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, tuple, frozenset)):
        return list(o)
    raise TypeError(type(o).__name__)


def dumpj(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, default=_jd, ensure_ascii=False)


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def seed_of(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:15], 16)


def registration():
    with open(REG_PATH, "rb") as fh:
        raw = fh.read()
    sha = sha256_bytes(raw)
    if sha != REG_SHA_START:
        raise RuntimeError(f"registration sha256 changed: {sha}")
    return json.loads(raw.decode("utf-8")), sha


def load_sut(rel, name, sha=None):
    """Load a producer module as SUT after a sha256 check (sha from the registration pins unless given)."""
    path = os.path.join(R6, rel)
    with open(path, "rb") as fh:
        raw = fh.read()
    got = sha256_bytes(raw)
    if sha is None:
        c, _ = registration()
        sha = c["pins"][rel]
    if got != sha:
        raise RuntimeError(f"{rel}: sha256 {got} != expected {sha}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def upper95_zero(n):
    return 1.0 - 0.05 ** (1.0 / n) if n > 0 else 1.0


# ============================================================================================ geometry / ideal laws
def pattern_cell(bits):
    b = [int(c) for c in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def cell_bits(x):
    """cell -> record bits [ca0..ca3, cb0..cb3]."""
    u, v = x >> 4, x & 15
    return [(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)]


BITS = np.array([cell_bits(x) for x in range(256)], dtype=np.int64)


def ideal_key_law(d, M=16, r=R):
    """Own brute force: uniform (a, b) in [0, M)^2, point register a + d b (mod r) measured, QFT on a and b.
    P(u, v) = sum_c |sum_{(a,b) in S_c} w^{a u + b v}|^2 / M^4."""
    a = np.arange(M)[:, None]
    b = np.arange(M)[None, :]
    res = (a + d * b) % r
    P = np.zeros((M, M))
    for c in range(r):
        F = np.fft.fft2((res == c).astype(float))
        P += np.abs(F) ** 2
    P /= float(M) ** 4
    return P.ravel()


def ideal_kf_law():
    """delta(u = 0) x F16(1/32 - v/16) (THEOREM_v4 proposition 2 correction, H-D6 item 5)."""
    v = np.arange(16)
    x = 1.0 / 32 - v / 16.0
    with np.errstate(invalid="ignore", divide="ignore"):
        f = np.where(np.abs(np.sin(np.pi * x)) < 1e-15, 16.0 ** 2,
                     (np.sin(16 * np.pi * x) / np.sin(np.pi * x)) ** 2) / 16.0 ** 2
    P = np.zeros((16, 16))
    P[0, :] = f / f.sum()
    return P.ravel()


def tvd(P, Q):
    return 0.5 * float(np.abs(np.asarray(P, float).ravel() - np.asarray(Q, float).ravel()).sum())


def product_tvd(P):
    M = np.asarray(P, float).reshape(16, 16)
    return tvd(M, np.outer(M.sum(1), M.sum(0)))


# ============================================================================================ own noiseless simulator
_SQ2 = 1 / math.sqrt(2)


def gate_mat(name, params):
    if name == "x":
        return np.array([[0, 1], [1, 0]], complex)
    if name == "sx":
        return 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    if name == "rz":
        t = float(params[0])
        return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]])
    if name in ("id", "i"):
        return np.eye(2, dtype=complex)
    if name == "y":
        return np.array([[0, -1j], [1j, 0]])
    if name == "z":
        return np.array([[1, 0], [0, -1]], complex)
    if name == "h":
        return _SQ2 * np.array([[1, 1], [1, -1]], complex)
    if name == "s":
        return np.array([[1, 0], [0, 1j]])
    if name == "sdg":
        return np.array([[1, 0], [0, -1j]])
    if name == "t":
        return np.array([[1, 0], [0, np.exp(0.25j * np.pi)]])
    if name == "tdg":
        return np.array([[1, 0], [0, np.exp(-0.25j * np.pi)]])
    if name == "p":
        return np.array([[1, 0], [0, np.exp(1j * float(params[0]))]])
    raise ValueError(f"own simulator: unsupported gate {name}")


class OwnSim:
    """Batched branch statevector simulator of a dynamic circuit (qiskit QuantumCircuit with IfElseOp).
    Branch = one record history; record = 8-bit int (ca[i] -> bit i, cb[i] -> bit 4 + i)."""

    def __init__(self, qc, max_qubits=12):
        self.qc = qc
        used = set()
        self._collect(qc, list(qc.qubits), used)
        self.phys = sorted(used)
        if len(self.phys) > max_qubits:
            raise ValueError("too many qubits")
        self.loc = {q: i for i, q in enumerate(self.phys)}
        self.n = max(1, len(self.phys))
        self.bitpos = {}
        for creg in qc.cregs:
            if creg.name in ("ca", "cb"):
                for i, b in enumerate(creg):
                    self.bitpos[b] = i + (4 if creg.name == "cb" else 0)

    def _collect(self, circ, qmap_list, used):
        for ins in circ.data:
            op = ins.operation
            qs = [qmap_list[circ.find_bit(q).index] for q in ins.qubits]
            if op.name in ("barrier", "delay"):
                continue
            if op.name == "if_else":
                for blk in op.blocks:
                    if blk is not None:
                        self._collect(blk, qs, used)
                continue
            for q in qs:
                used.add(self.qc.find_bit(q).index)

    def run(self):
        S = np.zeros((1, 1 << self.n), complex)
        S[0, 0] = 1.0
        rec = np.zeros(1, np.int64)
        S, rec = self._run(self.qc, list(self.qc.qubits), list(self.qc.clbits), S, rec)
        P = np.zeros(256)
        np.add.at(P, self._cells(rec), (np.abs(S) ** 2).sum(1))
        return P

    def _cells(self, rec):
        u = rec & 15
        v = (rec >> 4) & 15
        return 16 * u + v

    def _apply1(self, S, m, q):
        B = S.shape[0]
        T = S.reshape(B, 1 << q, 2, -1)
        T = np.einsum("ij,bajc->baic", m, T)
        return T.reshape(B, -1)

    def _apply_cz(self, S, q1, q2):
        idx = np.arange(S.shape[1])
        mask = ((idx >> (self.n - 1 - q1)) & 1) & ((idx >> (self.n - 1 - q2)) & 1)
        S = S.copy()
        S[:, mask.astype(bool)] *= -1
        return S

    def _cond(self, cond, rec, circ, clmap):
        tgt, val = cond
        if hasattr(tgt, "size") or hasattr(tgt, "__len__"):     # register
            bits = list(tgt)
            got = np.zeros_like(rec)
            for i, b in enumerate(bits):
                ob = clmap[circ.find_bit(b).index]
                got |= ((rec >> self.bitpos[ob]) & 1) << i
            return got == int(val)
        ob = clmap[circ.find_bit(tgt).index]
        return ((rec >> self.bitpos[ob]) & 1) == int(bool(val))

    def _run(self, circ, qmap_list, clmap, S, rec):
        for ins in circ.data:
            op = ins.operation
            name = op.name
            qs = [qmap_list[circ.find_bit(q).index] for q in ins.qubits]
            cs = [clmap[circ.find_bit(c).index] for c in ins.clbits]
            if name in ("barrier", "delay"):
                continue
            if name == "if_else":
                m = self._cond(op.condition, rec, circ, clmap)
                tb, fb = op.blocks[0], (op.blocks[1] if len(op.blocks) > 1 else None)
                outS, outR = [], []
                for blk, sel in ((tb, m), (fb, ~m)):
                    if not sel.any():
                        continue
                    s2, r2 = S[sel], rec[sel]
                    if blk is not None:
                        s2, r2 = self._run(blk, qs, cs, s2, r2)
                    outS.append(s2)
                    outR.append(r2)
                S = np.concatenate(outS) if outS else S[:0]
                rec = np.concatenate(outR) if outR else rec[:0]
                continue
            lq = [self.loc[self.qc.find_bit(q).index] for q in qs]
            if name == "measure":
                q = lq[0]
                pos = self.bitpos[cs[0]]
                idx = np.arange(S.shape[1])
                one = ((idx >> (self.n - 1 - q)) & 1).astype(bool)
                S0, S1 = S.copy(), S.copy()
                S0[:, one] = 0
                S1[:, ~one] = 0
                r0 = rec & ~np.int64(1 << pos)
                r1 = rec | np.int64(1 << pos)
                keep0 = (np.abs(S0) ** 2).sum(1) > 1e-30
                keep1 = (np.abs(S1) ** 2).sum(1) > 1e-30
                S = np.concatenate([S0[keep0], S1[keep1]])
                rec = np.concatenate([r0[keep0], r1[keep1]])
                continue
            if name == "reset":
                raise ValueError("own simulator: reset not expected")
            if name == "cz":
                S = self._apply_cz(S, lq[0], lq[1])
                continue
            if len(lq) != 1:
                raise ValueError(f"own simulator: unsupported multi-qubit gate {name}")
            S = self._apply1(S, gate_mat(name, op.params), self.n - 1 - lq[0])
        return S, rec


def law_of_qc(qc):
    return OwnSim(qc).run()


def load_qasm3(text):
    import qiskit.qasm3 as Q3
    return Q3.loads(text)


def law_of_text(text):
    return law_of_qc(load_qasm3(text))


# ============================================================================================ own KF-G
def own_kfg_log_e(cells, lams=(0.1, 0.3, 0.5, 0.8), num=2, den=8):
    """Registration kf_g.statistic: Qhat_l = l Emp + (1 - l) Prod (D0 only), Emp = (c0 + 1/2)/(n0 + 128),
    Prod = D0 marginal product, each marginal (+1/2 per cell, n0 + 8); E = mean_l prod_{D1} Qhat_l / prod_{D1} pa pb
    with D1 marginal MLEs.  Plain loop implementation (independent of the vectorised SUT)."""
    x = np.asarray(cells, dtype=np.int64)
    t = np.arange(x.size)
    m0 = (t % den) < num
    x0, x1 = x[m0], x[~m0]
    n0, n1 = x0.size, x1.size
    c0 = np.zeros(256)
    for c in x0:
        c0[c] += 1
    ua = np.zeros(16)
    vb = np.zeros(16)
    for c in x0:
        ua[c >> 4] += 1
        vb[c & 15] += 1
    pa0 = (ua + 0.5) / (n0 + 8)
    pb0 = (vb + 0.5) / (n0 + 8)
    emp = (c0 + 0.5) / (n0 + 128)
    prod = np.array([pa0[c >> 4] * pb0[c & 15] for c in range(256)])
    c1 = np.bincount(x1, minlength=256).astype(float)
    u1 = np.bincount(x1 >> 4, minlength=16).astype(float)
    v1 = np.bincount(x1 & 15, minlength=16).astype(float)
    den_ll = sum(k * math.log(k / n1) for k in u1 if k > 0) + sum(k * math.log(k / n1) for k in v1 if k > 0)
    terms = []
    for lam in lams:
        q = lam * emp + (1 - lam) * prod
        terms.append(float((c1 * np.log(q)).sum()))
    m = max(terms)
    return m + math.log(sum(math.exp(a - m) for a in terms) / len(terms)) - den_ll


# ============================================================================================ own PUB order
DOMAIN = b"r6-campaign-v4.1|job-B-pub-order|v1"


def own_commitment(seed_hex, ids):
    s = bytes.fromhex(seed_hex)
    dig = hashlib.sha256(json.dumps([str(i) for i in ids], separators=(",", ":")).encode()).hexdigest()
    return hashlib.sha256(DOMAIN + b"|commit|" + dig.encode() + b"|" + s).hexdigest()


def own_derive_order(seed_hex, ids):
    key = bytes.fromhex(seed_hex)
    out = [str(i) for i in ids]
    n = len(out)
    for i in range(n - 1, 0, -1):
        m = i + 1
        lim = (1 << 64) - ((1 << 64) % m)
        ctr, j = 0, None
        while j is None:
            w = hmac.new(key, DOMAIN + b"|draw|" + str(i).encode() + b"|" + str(ctr).encode(), hashlib.sha256).digest()
            for k in range(4):
                val = int.from_bytes(w[8 * k:8 * k + 8], "big")
                if val < lim:
                    j = val % m
                    break
            ctr += 1
        out[i], out[j] = out[j], out[i]
    return out


# ============================================================================================ own analyst-side checks
def own_order_guard(cells, z=8.0, frac=0.01):
    """Registration order_guard.rule: flag iff A > E + z sqrt(E+1) + frac N for x, u or v.
    A = adjacent equal rows; E = exact expectation of A under a uniformly random order of the observed multiset."""
    x = np.asarray(cells, dtype=np.int64)
    N = x.size
    flag = False
    for arr in (x, x >> 4, x & 15):
        A = int((arr[1:] == arr[:-1]).sum())
        c = np.bincount(arr).astype(float)
        E = float((c * (c - 1)).sum() / N)        # (N-1) * sum c(c-1) / (N(N-1))
        if A > E + z * math.sqrt(E + 1.0) + frac * N:
            flag = True
    return flag


def own_order_guard_batch(cells, z=8.0, frac=0.01):
    """(T, N) int cells -> (T,) bool."""
    x = np.asarray(cells, dtype=np.int64)
    T, N = x.shape
    flag = np.zeros(T, bool)
    for arr, M in ((x, 256), (x >> 4, 16), (x & 15, 16)):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1)
        c = counts_rows(arr, M)
        E = (c * (c - 1)).sum(1) / N
        flag |= A > E + z * np.sqrt(E + 1.0) + frac * N
    return flag


def counts_rows(x, M=256):
    x = np.asarray(x, dtype=np.int64)
    T = x.shape[0]
    off = (np.arange(T) * M)[:, None]
    return np.bincount((x + off).ravel(), minlength=T * M).reshape(T, M).astype(float)


def own_canary_ok_batch(cells, pattern_bits):
    """modal cell == pattern cell (ties: argmax -> first; same convention for analyst and referee)."""
    c = counts_rows(cells)
    return c.argmax(1) == pattern_cell(pattern_bits)


def inverse_mod(k, r=R):
    return pow(int(k), -1, r)


def own_kat_verdict(cert_key, k):
    if cert_key == k:
        return "PASS"
    if cert_key and cert_key == inverse_mod(k):
        return "SWAP_ALARM"
    if cert_key:
        return "PIPELINE_ERROR"
    return "NOT_CERTIFIED"


def draw_cells(P, N, T, rng):
    """T i.i.d. tables of N rows from law P (256,) -> (T, N) int16."""
    P = np.clip(np.asarray(P, float).ravel(), 0, None)
    P = P / P.sum()
    cdf = np.cumsum(P)
    cdf[-1] = 1.0
    u = rng.random((T, N))
    return np.searchsorted(cdf, u, side="right").astype(np.int16).clip(0, 255)
