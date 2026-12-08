"""Exact 3-level control qutrit x 4-qubit work-register density branching (48x48 per record).

Supports:
  1. Legacy 8-stage representative mode `QutritLeakageDM(...).run_eight()`.
  2. Full 5-qubit circuit-level `48 x 48` superoperator branch execution `run_ops()` / `run_ops_staged()`
     over native dynamic-circuit ops (`rz`, `sx`, `x`, `id`, `cz`, `measure`, `if`, `reset`, `barrier`)
     with:
       - `K-median` baseline noise (`dmsim.Noise`: 1Q/2Q depolarizing, ASAP idle/gate T1/T2 relaxation,
         feed-forward latency `t_ff`)
       - Control qubit qutrit `{|0>, |1>, |2>}`: CZ leakage `p_leak` (`|1> -> |2>`), configurable
         leaked-CZ partner interaction (`('phase', phi)`, `'dephase'`, `'none'`), `|2> -> |1>` decay
         (`T_L`, default `T1 / 2`) during idle, gates, feed-forward, and `t_meas`
       - Asymmetric measurement assignment (`e01`, `e10`, `p21`) + optional `pL_meas`
       - Conditional reset `|1>` residue (`p_residue`)
       - Exact work-register reduced density matrix `rho_work` (`16 x 16`) and `D_k^c` occupancy.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

_ROOT = Path(__file__).resolve().parents[3]
_R1_DIR = str(_ROOT / "research" / "r1_qasm_audit")
if _R1_DIR not in sys.path:
    sys.path.insert(0, _R1_DIR)

import dmsim  # noqa: E402
import r1lib as RL1  # noqa: E402

N_QUBITS = 5
DEFAULT_CONTROL = 1
DEFAULT_REGISTER_QUBITS = (0, 2, 3, 4)

_I2 = np.eye(2, dtype=complex)
_I3 = np.eye(3, dtype=complex)

_PAULI_2 = {
    "I": np.eye(2, dtype=complex),
    "X": np.array([[0, 1], [1, 0]], dtype=complex),
    "Y": np.array([[0, -1j], [1j, 0]], dtype=complex),
    "Z": np.array([[1, 0], [0, -1]], dtype=complex),
}

# Embed 2x2 Pauli operators into {|0>, |1>} inside the 3x3 qutrit space.
_PAULI_3 = {}
for _k, _P in _PAULI_2.items():
    _M = np.zeros((3, 3), dtype=complex)
    _M[:2, :2] = _P
    _PAULI_3[_k] = _M
_PROJ_2 = np.diag([0.0, 0.0, 1.0]).astype(complex)
_PROJ_01 = np.diag([1.0, 1.0, 0.0]).astype(complex)


def bitpos(reg_i) -> int:
    if isinstance(reg_i, int):
        return reg_i
    reg, i = reg_i
    return int(i) + (4 if reg == "cb" else 0)


def op_matrix_1q(op) -> np.ndarray:
    kind = op[0]
    if kind == "id":
        return _I2.copy()
    return RL1.op_matrix_1q(op)


def sop_from_kraus_1q_dim(Ks, dim: int) -> np.ndarray:
    S = np.zeros((dim, dim, dim, dim), dtype=complex)
    for K in Ks:
        K = np.asarray(K, dtype=complex)
        S += np.einsum("ab,cd->acbd", K, K.conj())
    return S


def sop_from_kraus_2q_dims(Ks, d0: int, d1: int) -> np.ndarray:
    S = np.zeros((d0, d1, d0, d1, d0, d1, d0, d1), dtype=complex)
    for K in Ks:
        K4 = np.asarray(K, dtype=complex).reshape(d0, d1, d0, d1)
        S += np.einsum("abef,cdgh->abcdefgh", K4, K4.conj())
    return S


def compose1(S2: np.ndarray, S1: np.ndarray) -> np.ndarray:
    d = S1.shape[0]
    d2 = d * d
    return (S2.reshape(d2, d2) @ S1.reshape(d2, d2)).reshape(d, d, d, d)


def compose2(S2: np.ndarray, S1: np.ndarray) -> np.ndarray:
    d0, d1 = S1.shape[0], S1.shape[1]
    d2 = (d0 * d1) ** 2
    return (S2.reshape(d2, d2) @ S1.reshape(d2, d2)).reshape(d0, d1, d0, d1, d0, d1, d0, d1)


def kron_sop(Sa: np.ndarray, Sb: np.ndarray) -> np.ndarray:
    return np.einsum("aceg,bdfh->abcdefgh", Sa, Sb)


ID1_2 = sop_from_kraus_1q_dim([_I2], 2)
ID1_3 = sop_from_kraus_1q_dim([_I3], 3)


def qutrit_unitary_1q(U2: np.ndarray) -> np.ndarray:
    U3 = np.eye(3, dtype=complex)
    U3[:2, :2] = U2
    return U3


def dep1_ctrl_sop(p_pauli: float) -> np.ndarray:
    if p_pauli <= 0.0:
        return ID1_3.copy()
    Ks = [math.sqrt(1.0 - p_pauli) * _PROJ_01 + _PROJ_2]
    s = math.sqrt(p_pauli / 3.0)
    for k in ("X", "Y", "Z"):
        Ks.append(s * _PAULI_3[k])
    return sop_from_kraus_1q_dim(Ks, 3)


def dep2_cw_sop(p_pauli: float) -> np.ndarray:
    """CPTP 2Q depolarizing on (control in {0,1,2}) x (work in {0,1}): acts on {|0>,|1>}x{|0>,|1>} and fixes |2>."""
    if p_pauli <= 0.0:
        return sop_from_kraus_2q_dims([np.eye(6, dtype=complex)], 3, 2)
    Ks = []
    for a in ("I", "X", "Y", "Z"):
        for b in ("I", "X", "Y", "Z"):
            if a == "I" and b == "I":
                K = math.sqrt(1.0 - p_pauli) * np.kron(_PROJ_01, _I2) + np.kron(_PROJ_2, _I2)
            else:
                K = math.sqrt(p_pauli / 15.0) * np.kron(_PAULI_3[a], _PAULI_2[b])
            Ks.append(K)
    return sop_from_kraus_2q_dims(Ks, 3, 2)


def relax_ctrl_sop(t: float, T1: float | None, T2: float | None, T_L: float | None) -> np.ndarray:
    """Exact GKSL dynamical semigroup e^{t L} for qutrit {|0>, |1>, |2>} relaxation.

    - |1> -> |0> at rate gamma_1 = 1/T1; coherence (0,1) damps at 1/T2.
    - |2> -> |1> at rate gamma_L = 1/T_L (cascading |2> -> |1> -> |0>).
    - Pure dephasing kappa_1 = max(0, 2*(1/T2 - 1/(2*T1))), kappa_2 = 2*kappa_1.
    When |2> is unpopulated, restricts identically to dmsim.relax_sop(t, T1, T2).
    """
    if t <= 0.0:
        return ID1_3.copy()
    g1 = (1.0 / T1) if (T1 is not None and math.isfinite(T1) and T1 > 0) else 0.0
    gL = (1.0 / T_L) if (T_L is not None and math.isfinite(T_L) and T_L > 0) else 0.0
    g2 = (1.0 / T2) if (T2 is not None and math.isfinite(T2) and T2 > 0) else 0.0
    if g1 == 0.0 and gL == 0.0 and g2 == 0.0:
        return ID1_3.copy()

    kappa1 = max(0.0, 2.0 * (g2 - 0.5 * g1))
    kappa2 = 2.0 * kappa1

    e1 = math.exp(-g1 * t)
    eL = math.exp(-gL * t)
    p11 = e1
    p01 = -math.expm1(-g1 * t)
    p22 = eL
    if gL == 0.0:
        p12 = 0.0
    elif abs(gL - g1) > 1e-12 * max(gL, g1, 1.0):
        p12 = (gL / (gL - g1)) * (e1 - eL)
    else:
        p12 = gL * t * eL
    p12 = max(0.0, min(1.0 - p22, p12))
    p02 = max(0.0, 1.0 - p22 - p12)

    coh01 = math.exp(-g2 * t) if g2 > 0.0 else math.exp(-0.5 * g1 * t)
    coh02 = math.exp(-0.5 * (gL + kappa2) * t)
    coh12 = math.exp(-0.5 * (g1 + gL + kappa1 + kappa2) * t)

    S = np.zeros((3, 3, 3, 3), dtype=complex)
    S[0, 0, 0, 0] = 1.0
    S[0, 0, 1, 1] = p01
    S[1, 1, 1, 1] = p11
    S[0, 0, 2, 2] = p02
    S[1, 1, 2, 2] = p12
    S[2, 2, 2, 2] = p22

    S[0, 1, 0, 1] = coh01
    S[1, 0, 1, 0] = coh01
    S[0, 2, 0, 2] = coh02
    S[2, 0, 2, 0] = coh02
    S[1, 2, 1, 2] = coh12
    S[2, 1, 2, 1] = coh12
    return S


def leak_ctrl_sop(p_leak: float) -> np.ndarray:
    if p_leak <= 0.0:
        return ID1_3.copy()
    K0 = np.diag([1.0, math.sqrt(1.0 - p_leak), 1.0]).astype(complex)
    K1 = np.zeros((3, 3), dtype=complex)
    K1[2, 1] = math.sqrt(p_leak)
    return sop_from_kraus_1q_dim([K0, K1], 3)


def decay2_ctrl_sop(p_decay: float) -> np.ndarray:
    if p_decay <= 0.0:
        return ID1_3.copy()
    K0 = np.diag([1.0, 1.0, math.sqrt(1.0 - p_decay)]).astype(complex)
    K1 = np.zeros((3, 3), dtype=complex)
    K1[1, 2] = math.sqrt(p_decay)
    return sop_from_kraus_1q_dim([K0, K1], 3)


def cz_cw_unitary_sop(leak_cz="dephase") -> np.ndarray:
    """Ideal CZ on {|0>,|1>}x{|0>,|1>} plus specified |2>_c x partner interaction."""
    if leak_cz == "none":
        U = np.diag([1.0, 1.0, 1.0, -1.0, 1.0, 1.0]).astype(complex)
        return sop_from_kraus_2q_dims([U], 3, 2)
    if leak_cz == "dephase":
        U = np.diag([1.0, 1.0, 1.0, -1.0, 1.0, 1.0]).astype(complex)
        K0 = (np.kron(_PROJ_01, _I2) + math.sqrt(0.5) * np.kron(_PROJ_2, _I2)) @ U
        K1 = (math.sqrt(0.5) * np.kron(_PROJ_2, _PAULI_2["Z"])) @ U
        return sop_from_kraus_2q_dims([K0, K1], 3, 2)
    if isinstance(leak_cz, tuple) and len(leak_cz) == 2 and leak_cz[0] == "phase":
        phi = float(leak_cz[1])
        U = np.diag([1.0, 1.0, 1.0, -1.0, 1.0, np.exp(1j * phi)]).astype(complex)
        return sop_from_kraus_2q_dims([U], 3, 2)
    raise ValueError(f"unsupported leak_cz mode: {leak_cz!r}")


def reset_ctrl_sop(p_residue: float = 0.0) -> np.ndarray:
    """CPTP unconditional reset on 3-level control: |0>->|0>, |1>->(1-pr)|0> + pr|1>, |2>->|2>."""
    pr = float(p_residue)
    K0 = np.array([[1, 0, 0], [0, 0, 0], [0, 0, 0]], dtype=complex)
    K1 = np.array([[0, math.sqrt(1.0 - pr), 0], [0, 0, 0], [0, 0, 0]], dtype=complex)
    K3 = np.array([[0, 0, 0], [0, 0, 0], [0, 0, 1]], dtype=complex)
    Ks = [K0, K1, K3]
    if pr > 0.0:
        K2 = np.array([[0, 0, 0], [0, math.sqrt(pr), 0], [0, 0, 0]], dtype=complex)
        Ks.append(K2)
    return sop_from_kraus_1q_dim(Ks, 3)


def reset_work_sop(p_residue: float = 0.0) -> np.ndarray:
    """CPTP unconditional reset on 2-level work qubit: |0>->|0>, |1>->(1-pr)|0> + pr|1>."""
    pr = float(p_residue)
    K0 = np.array([[1, 0], [0, 0]], dtype=complex)
    K1 = np.array([[0, math.sqrt(1.0 - pr)], [0, 0]], dtype=complex)
    Ks = [K0, K1]
    if pr > 0.0:
        K2 = np.array([[0, 0], [0, math.sqrt(pr)]], dtype=complex)
        Ks.append(K2)
    return sop_from_kraus_1q_dim(Ks, 2)


class QutritLeakageDM:
    DIM = 48
    WORK = 16

    def __init__(
        self,
        p_leak: float = 0.0,
        e01: float | None = 0.0,
        e10: float | None = 0.0,
        p21: float = 0.9,
        p_residue: float = 0.0,
        p2_decay: float = 0.0,
        dephase: float = 0.0,
        *,
        noise: dmsim.Noise | None = None,
        T_L: float | None = None,
        pL_meas: float = 0.0,
        leak_cz: object = "dephase",
        control: int = DEFAULT_CONTROL,
        relax_01_during_meas: bool = False,
    ):
        if noise is None:
            noise = dmsim.Noise(e_ro=0.0 if e01 is None else float(e01))
        e01_val = noise.e_ro if e01 is None else float(e01)
        e10_val = noise.e_ro if e10 is None else float(e10)
        for name, x in (
            ("p_leak", p_leak),
            ("e01", e01_val),
            ("e10", e10_val),
            ("p21", p21),
            ("p_residue", p_residue),
            ("p2_decay", p2_decay),
            ("dephase", dephase),
            ("pL_meas", pL_meas),
        ):
            if not 0.0 <= x <= 1.0:
                raise ValueError(f"channel probability {name}={x} must lie in [0,1]")

        self.nz = noise
        self.control = int(control)
        self.work_qubits = tuple(q for q in range(N_QUBITS - 1, -1, -1) if q != self.control)  # (4, 3, 2, 0)
        self.q_order = (self.control,) + self.work_qubits
        self.q_pos = {q: idx for idx, q in enumerate(self.q_order)}

        self.p_leak = float(p_leak)
        self.e01 = e01_val
        self.e10 = e10_val
        self.p21 = float(p21)
        self.p_residue = float(p_residue)
        self.p2_decay = float(p2_decay)
        self.dephase = float(dephase)
        self.pL_meas = float(pL_meas)
        self.leak_cz = leak_cz
        self.relax_01_during_meas = bool(relax_01_during_meas)

        if T_L is None:
            self.T_L = (noise.T1 / 2.0) if (noise.T1 is not None) else math.inf
        else:
            self.T_L = float(T_L)

        self.params = dict(
            p_leak=self.p_leak,
            e01=self.e01,
            e10=self.e10,
            p21=self.p21,
            p_residue=self.p_residue,
            p2_decay=self.p2_decay,
            dephase=self.dephase,
            pL_meas=self.pL_meas,
            T_L=self.T_L,
            leak_cz=self.leak_cz,
        )

        # Tensor state R: shape (B, 3, 2, 2, 2, 2, 3, 2, 2, 2, 2)
        # First quantum index is control (dim 3), followed by work_qubits (4,3,2,0).
        # Reshaping (B, 48, 48) puts |0>,|1>,|2> of control in blocks [0:16], [16:32], [32:48].
        self.R = np.zeros((1, 3, 2, 2, 2, 2, 3, 2, 2, 2, 2), dtype=complex)
        self.R[(0,) * 11] = 1.0
        self.rec = np.zeros(1, dtype=np.int64)

        self.pend = [ID1_3.copy() if q == self.control else ID1_2.copy() for q in range(N_QUBITS)]
        self.time = [0.0] * N_QUBITS
        self.bit_time: dict[int, float] = {}
        self.unreachable: list[float] = []
        self.stats = dict(n2q=0, n1q=0, n_cz_ctrl=0, idle_time=[0.0] * N_QUBITS)

        self._relax_work_cache: dict[int, np.ndarray] = {}
        self._relax_ctrl_cache: dict[int, np.ndarray] = {}

        # Baseline noise superoperators
        r1 = dmsim.relax_avg_infidelity(noise.t1q, noise.T1, noise.T2) if noise.relax_on else 0.0
        r2 = 2.0 * dmsim.relax_avg_infidelity(noise.t2q, noise.T1, noise.T2) if noise.relax_on else 0.0
        e1 = max(0.0, noise.e1 - r1) if noise.budget_relax else noise.e1
        e2 = max(0.0, noise.e2 - r2) if noise.budget_relax else noise.e2
        self.p1 = 1.5 * e1
        self.p2 = 1.25 * e2

        self.D1_work = dmsim.dep1_sop(self.p1)
        self.D1_ctrl = dep1_ctrl_sop(self.p1)
        self.D2_work = dmsim.dep2_sop(self.p2)
        self.D2_cw = dep2_cw_sop(self.p2)

        self.RL1_work = self.relax_work(noise.t1q)
        self.RL1_ctrl = self.relax_ctrl(noise.t1q)
        self.RL2_work = self.relax_work(noise.t2q)
        self.RL2_ctrl = self.relax_ctrl(noise.t2q)

        self.LEAK_CZ = leak_ctrl_sop(self.p_leak)
        self.LEAK_MEAS = leak_ctrl_sop(self.pL_meas)
        self.DECAY_MEAS = (
            self.relax_ctrl(noise.t_meas)
            if self.relax_01_during_meas
            else decay2_ctrl_sop(1.0 - math.exp(-noise.t_meas / self.T_L) if math.isfinite(self.T_L) and noise.t_meas > 0 else 0.0)
        )

        # Precomposed 2Q CZ superoperators
        self.CZN_ww = compose2(compose2(kron_sop(self.RL2_work, self.RL2_work), self.D2_work), dmsim.CZ_SOP)
        cz_cw_base = compose2(
            compose2(kron_sop(self.RL2_ctrl, self.RL2_work), self.D2_cw),
            cz_cw_unitary_sop(self.leak_cz),
        )
        self.CZN_cw = compose2(kron_sop(self.LEAK_CZ, ID1_2), cz_cw_base)

    # ------------------------------------------------------------------ legacy compatibility
    @property
    def branches(self) -> dict[int, np.ndarray]:
        out: dict[int, np.ndarray] = {}
        R48 = self.R.reshape(len(self.rec), self.DIM, self.DIM)
        for i, rec_val in enumerate(self.rec):
            r = int(rec_val)
            out[r] = out[r] + R48[i] if r in out else R48[i].copy()
        return out

    def _run_eight_dephase_channel(self, p_deph: float) -> np.ndarray:
        if p_deph <= 0.0:
            return ID1_3.copy()
        Z = np.diag([1.0, -1.0, 1.0]).astype(complex)
        return sop_from_kraus_1q_dim([math.sqrt(1.0 - p_deph) * _I3, math.sqrt(p_deph) * Z], 3)

    def measure_reset(self, bit: int) -> float:
        """Legacy single-stage measure+conditional-reset step for q0_selftest compatibility."""
        self.flush(self.control)
        S_pre = compose1(
            self._run_eight_dephase_channel(self.dephase),
            compose1(decay2_ctrl_sop(self.p2_decay), leak_ctrl_sop(self.p_leak)),
        )
        self.R = self._apply1(self.R, S_pre, self.control)
        R48 = self.R.reshape(len(self.rec), 3, 16, 3, 16)
        leak_mass = float(np.einsum("bii->", R48[:, 2, :, 2, :]).real)
        self.unreachable.append(leak_mass)

        self._measure_control_collapse_only(bit)
        if self.p_residue > 0.0:
            X3 = np.array([[0, 1, 0], [1, 0, 0], [0, 0, 1]], dtype=complex)
            S_rst = sop_from_kraus_1q_dim([math.sqrt(1.0 - self.p_residue) * X3, math.sqrt(self.p_residue) * _I3], 3)
        else:
            X3 = np.array([[0, 1, 0], [1, 0, 0], [0, 0, 1]], dtype=complex)
            S_rst = sop_from_kraus_1q_dim([X3], 3)
        m = ((self.rec >> bit) & 1) == 1
        if m.any():
            self.R[m] = self._apply1(self.R[m], S_rst, self.control)
        return leak_mass

    def run_eight(self):
        for b in range(8):
            self.measure_reset(b)
        return self

    # ------------------------------------------------------------------ tensor helpers
    def _ax(self, q: int) -> tuple[int, int]:
        p = self.q_pos[q]
        return 1 + p, 1 + N_QUBITS + p

    def _apply1(self, R: np.ndarray, S: np.ndarray, q: int) -> np.ndarray:
        ar, ac = self._ax(q)
        T = np.tensordot(S, R, axes=([2, 3], [ar, ac]))
        return np.moveaxis(T, [0, 1], [ar, ac])

    def _apply2(self, R: np.ndarray, S: np.ndarray, a: int, b: int) -> np.ndarray:
        ara, aca = self._ax(a)
        arb, acb = self._ax(b)
        T = np.tensordot(S, R, axes=([4, 5, 6, 7], [ara, arb, aca, acb]))
        return np.moveaxis(T, [0, 1, 2, 3], [ara, arb, aca, acb])

    def relax_work(self, t: float) -> np.ndarray:
        if not self.nz.relax_on or t <= 0.0:
            return ID1_2
        key = round(t * 1e12)
        S = self._relax_work_cache.get(key)
        if S is None:
            S = dmsim.relax_sop(t, self.nz.T1, self.nz.T2)
            self._relax_work_cache[key] = S
        return S

    def relax_ctrl(self, t: float) -> np.ndarray:
        if t <= 0.0:
            return ID1_3
        has_01 = self.nz.relax_on
        has_L = math.isfinite(self.T_L) and self.T_L > 0.0
        if not has_01 and not has_L:
            return ID1_3
        key = round(t * 1e12)
        S = self._relax_ctrl_cache.get(key)
        if S is None:
            T1 = self.nz.T1 if has_01 else None
            T2 = self.nz.T2 if has_01 else None
            S = relax_ctrl_sop(t, T1, T2, self.T_L)
            self._relax_ctrl_cache[key] = S
        return S

    def idle_to(self, q: int, t: float):
        dt = t - self.time[q]
        if dt > 1e-15:
            if self.nz.idle_relax or (q == self.control and math.isfinite(self.T_L)):
                if q == self.control:
                    # Respect idle_relax flag on {0,1}; |2> -> |1> still decays over dt if T_L finite.
                    T1 = self.nz.T1 if (self.nz.idle_relax and self.nz.relax_on) else None
                    T2 = self.nz.T2 if (self.nz.idle_relax and self.nz.relax_on) else None
                    S = relax_ctrl_sop(dt, T1, T2, self.T_L)
                    self.pend[q] = compose1(S, self.pend[q])
                elif self.nz.idle_relax:
                    self.pend[q] = compose1(self.relax_work(dt), self.pend[q])
            self.stats["idle_time"][q] += dt
            self.time[q] = t

    def flush(self, q: int):
        eye = ID1_3 if q == self.control else ID1_2
        if not np.allclose(self.pend[q], eye, atol=0.0, rtol=0.0):
            self.R = self._apply1(self.R, self.pend[q], q)
            self.pend[q] = eye.copy()

    def flush_all(self):
        for q in range(N_QUBITS):
            self.flush(q)

    # ------------------------------------------------------------------ circuit operations
    def gate1(self, op):
        q = int(op[1])
        U2 = op_matrix_1q(op)
        if q == self.control:
            S = sop_from_kraus_1q_dim([qutrit_unitary_1q(U2)], 3)
            if op[0] == "rz":
                self.pend[q] = compose1(S, self.pend[q])
                return
            S = compose1(self.RL1_ctrl, compose1(self.D1_ctrl, S))
            self.pend[q] = compose1(S, self.pend[q])
        else:
            S = dmsim.unitary_sop_1q(U2)
            if op[0] == "rz":
                self.pend[q] = compose1(S, self.pend[q])
                return
            S = compose1(self.RL1_work, compose1(self.D1_work, S))
            self.pend[q] = compose1(S, self.pend[q])
        self.time[q] += self.nz.t1q
        self.stats["n1q"] += 1

    def cz(self, a: int, b: int):
        a, b = int(a), int(b)
        if a == b:
            raise ValueError("cz qubits must differ")
        t0 = max(self.time[a], self.time[b])
        self.idle_to(a, t0)
        self.idle_to(b, t0)
        if self.control in (a, b):
            w = b if a == self.control else a
            S = compose2(self.CZN_cw, kron_sop(self.pend[self.control], self.pend[w]))
            self.R = self._apply2(self.R, S, self.control, w)
            self.pend[self.control] = ID1_3.copy()
            self.pend[w] = ID1_2.copy()
            self.stats["n_cz_ctrl"] += 1
        else:
            S = compose2(self.CZN_ww, kron_sop(self.pend[a], self.pend[b]))
            self.R = self._apply2(self.R, S, a, b)
            self.pend[a] = ID1_2.copy()
            self.pend[b] = ID1_2.copy()
        self.time[a] = self.time[b] = t0 + self.nz.t2q
        self.stats["n2q"] += 1

    def _measure_control_collapse_only(self, b: int):
        ar, ac = self._ax(self.control)
        s00 = [slice(None)] * 11
        s11 = [slice(None)] * 11
        s22 = [slice(None)] * 11
        s00[ar] = 0; s00[ac] = 0
        s11[ar] = 1; s11[ac] = 1
        s22[ar] = 2; s22[ac] = 2
        R0 = np.zeros_like(self.R)
        R1 = np.zeros_like(self.R)
        R2 = np.zeros_like(self.R)
        R0[tuple(s00)] = self.R[tuple(s00)]
        R1[tuple(s11)] = self.R[tuple(s11)]
        R2[tuple(s22)] = self.R[tuple(s22)]
        rec0 = (1.0 - self.e01) * R0 + self.e10 * R1 + (1.0 - self.p21) * R2
        rec1 = self.e01 * R0 + (1.0 - self.e10) * R1 + self.p21 * R2
        self.R = np.concatenate([rec0, rec1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << b)])

    def measure(self, q: int, b: int):
        q = int(q)
        self.flush(q)
        t0 = self.time[q]
        if q == self.control:
            self._measure_control_collapse_only(b)
            if self.pL_meas > 0.0:
                self.R = self._apply1(self.R, self.LEAK_MEAS, q)
            if not np.allclose(self.DECAY_MEAS, ID1_3, atol=0.0, rtol=0.0):
                self.R = self._apply1(self.R, self.DECAY_MEAS, q)
        else:
            ar, ac = self._ax(q)
            s00 = [slice(None)] * 11
            s11 = [slice(None)] * 11
            s00[ar] = 0; s00[ac] = 0
            s11[ar] = 1; s11[ac] = 1
            R0 = np.zeros_like(self.R)
            R1 = np.zeros_like(self.R)
            R0[tuple(s00)] = self.R[tuple(s00)]
            R1[tuple(s11)] = self.R[tuple(s11)]
            rec0 = (1.0 - self.e01) * R0 + self.e10 * R1
            rec1 = self.e01 * R0 + (1.0 - self.e10) * R1
            self.R = np.concatenate([rec0, rec1], axis=0)
            self.rec = np.concatenate([self.rec, self.rec | (1 << b)])
            if self.relax_01_during_meas and self.nz.relax_on and self.nz.t_meas > 0:
                self.R = self._apply1(self.R, self.relax_work(self.nz.t_meas), q)
        self.time[q] = t0 + self.nz.t_meas
        self.bit_time[b] = self.time[q]

    def cond(self, b: int, body):
        if not body:
            return
        qs = {int(op[1]) for op in body}
        if len(qs) != 1 or not all(op[0] in ("rz", "sx", "x", "id") for op in body):
            raise ValueError(f"unsupported conditional body: {body!r}")
        q = qs.pop()
        self.flush(q)
        bt = self.bit_time[b]
        fresh = abs(bt - self.time[q]) < 1e-15
        t0 = max(self.time[q], bt + self.nz.t_ff) if fresh else self.time[q] + self.nz.t_if_old
        self.idle_to(q, t0)
        self.flush(q)

        is_reset = fresh and any(op[0] in ("sx", "x") for op in body)
        dur = 0.0
        if q == self.control:
            S_body = ID1_3.copy()
            for op in body:
                S = sop_from_kraus_1q_dim([qutrit_unitary_1q(op_matrix_1q(op))], 3)
                if op[0] != "rz":
                    S = compose1(self.RL1_ctrl, compose1(self.D1_ctrl, S))
                    dur += self.nz.t1q
                S_body = compose1(S, S_body)
            S_idle = self.relax_ctrl(dur)
            if is_reset and self.p_residue > 0.0:
                # Failed reset leaves |1> residue (only relaxation over dur happens).
                S_body = (1.0 - self.p_residue) * S_body + self.p_residue * S_idle
        else:
            S_body = ID1_2.copy()
            for op in body:
                S = dmsim.unitary_sop_1q(op_matrix_1q(op))
                if op[0] != "rz":
                    S = compose1(self.RL1_work, compose1(self.D1_work, S))
                    dur += self.nz.t1q
                S_body = compose1(S, S_body)
            S_idle = self.relax_work(dur)

        m = ((self.rec >> b) & 1) == 1
        if m.any():
            self.R[m] = self._apply1(self.R[m], S_body, q)
        if (~m).any() and dur > 0.0:
            self.R[~m] = self._apply1(self.R[~m], S_idle, q)
        self.time[q] = t0 + dur

    def reset(self, q: int):
        """CPTP unconditional reset on q: |0>->|0>, |1>->(1-pr)|0> + pr|1>; leaves |2> untouched (+ t_meas decay)."""
        q = int(q)
        self.flush(q)
        if q == self.control:
            S = reset_ctrl_sop(self.p_residue)
            if self.nz.t_meas > 0:
                S = compose1(self.DECAY_MEAS, S)
                self.time[q] += self.nz.t_meas
        else:
            S = reset_work_sop(self.p_residue)
            if self.nz.t_meas > 0:
                self.time[q] += self.nz.t_meas
        self.R = self._apply1(self.R, S, q)

    def barrier(self, qubits=None):
        qs = list(range(N_QUBITS)) if not qubits else [int(q) for q in qubits]
        t0 = max(self.time[q] for q in qs)
        for q in qs:
            self.idle_to(q, t0)

    def step_op(self, op):
        k = op[0]
        if k == "cz":
            self.cz(op[1], op[2])
        elif k in ("rz", "sx", "x", "id"):
            self.gate1(op)
        elif k == "measure":
            self.measure(op[1], bitpos(op[2]))
        elif k == "if":
            self.cond(bitpos(op[1]), op[2])
        elif k == "reset":
            self.reset(op[1])
        elif k == "barrier":
            self.barrier(op[1] if len(op) > 1 else None)
        else:
            raise ValueError(f"unsupported op: {op!r}")

    def run_ops(self, ops):
        for op in ops:
            self.step_op(op)
        self.flush_all()
        return self

    def run_ops_staged(self, ops, register_qubits=DEFAULT_REGISTER_QUBITS, reachable_domains=None):
        """Execute ops and record exact rho_work, control populations, and D_k^c occupancy at every stage boundary."""
        if reachable_domains is None:
            doms = [[0], [0, 10], [0, 1, 6, 10], [0, 1, 2, 3, 6, 8, 9, 10], list(range(11))]
        else:
            doms = [list(d) for d in reachable_domains]

        # Initial D_0 occupancy before stage a0
        self.flush_all()
        init_rho = self.work_reduced_dm(register_qubits)
        init_diag = np.real(np.diag(init_rho))
        init_d0c = float(1.0 - init_diag[doms[0]].sum())

        stages = []
        stage_idx = 0
        i = 0
        while i < len(ops):
            op = ops[i]
            self.step_op(op)
            if op[0] == "measure":
                if i + 1 < len(ops) and ops[i + 1][0] == "if":
                    i += 1
                    self.step_op(ops[i])
                self.flush_all()
                rho_w = self.work_reduced_dm(register_qubits)
                diag = np.real(np.diag(rho_w))
                p0, p1, p2 = self.control_populations()
                reg_name = "a" if stage_idx < 4 else "b"
                sub_idx = stage_idx if stage_idx < 4 else stage_idx - 4
                dom_after = doms[min(stage_idx + 1, len(doms) - 1)]
                occ_after = float(1.0 - diag[dom_after].sum())
                non_curve = float(1.0 - diag[list(range(11))].sum())
                stages.append(
                    dict(
                        stage=f"{reg_name}{sub_idx}",
                        stage_idx=stage_idx,
                        p_ctrl_0=p0,
                        p_ctrl_1=p1,
                        p_ctrl_2=p2,
                        domain_after=dom_after,
                        Dk_plus_1_c_occ=occ_after,
                        non_curve_occ=non_curve,
                        work_diag=diag.tolist(),
                    )
                )
                stage_idx += 1
            i += 1
        self.flush_all()
        return dict(
            init_D0c_occ=init_d0c,
            stages=stages,
            probs256=self.probs256(),
            uv_law=self.uv_law(),
        )

    # ------------------------------------------------------------------ observables
    def _work_perm(self, register_qubits=DEFAULT_REGISTER_QUBITS) -> np.ndarray:
        """Map circuit register label f in 0..15 (bit j on qubit rq[j]) -> raw work index in (4,3,2,0) order."""
        rq = tuple(int(q) for q in register_qubits)
        if len(rq) != 4 or self.control in rq:
            raise ValueError(f"invalid register_qubits={rq} for control={self.control}")
        wpos = {q: 3 - idx for idx, q in enumerate(self.work_qubits)}
        perm = np.zeros(16, dtype=np.int64)
        for f in range(16):
            w = 0
            for j in range(4):
                if (f >> j) & 1:
                    w |= 1 << wpos[rq[j]]
            perm[f] = w
        return perm

    def work_reduced_dm(self, register_qubits=DEFAULT_REGISTER_QUBITS) -> np.ndarray:
        """Exact 16x16 reduced density matrix on the 4-qubit work register (control traced out)."""
        R48 = self.R.reshape(len(self.rec), 3, 16, 3, 16)
        rho_raw = np.einsum("bcick->ik", R48)
        perm = self._work_perm(register_qubits)
        return rho_raw[np.ix_(perm, perm)]

    def work_unreachable_occupancy(self, domain, register_qubits=DEFAULT_REGISTER_QUBITS) -> float:
        rho_w = self.work_reduced_dm(register_qubits)
        diag = np.real(np.diag(rho_w))
        return float(1.0 - diag[list(domain)].sum())

    def control_populations(self) -> tuple[float, float, float]:
        R48 = self.R.reshape(len(self.rec), 3, 16, 3, 16)
        pop = np.real(np.einsum("bcici->c", R48))
        return float(pop[0]), float(pop[1]), float(pop[2])

    def leaked_mass(self) -> float:
        return self.control_populations()[2]

    def probs256(self) -> np.ndarray:
        B = len(self.rec)
        R48 = self.R.reshape(B, self.DIM, self.DIM)
        tr = np.real(np.einsum("bii->b", R48))
        P = np.zeros(256, dtype=float)
        np.add.at(P, self.rec, tr)
        return P

    def probabilities(self) -> np.ndarray:
        return self.probs256()

    def uv_law(self) -> np.ndarray:
        """16x16 joint probability P[u, v] (u = ca bits 0..3, v = cb bits 4..7); ravel() gives cell = 16*u + v."""
        p = self.probs256()
        P = np.zeros((16, 16), dtype=float)
        r = np.arange(256)
        np.add.at(P, (r & 15, r >> 4), p)
        return P

    def trace_error(self) -> float:
        return abs(float(self.probs256().sum()) - 1.0)

    def minimum_eigenvalue(self) -> float:
        R48 = self.R.reshape(len(self.rec), self.DIM, self.DIM)
        eigs = []
        for i in range(len(self.rec)):
            r = R48[i]
            if np.trace(r).real > 1e-14:
                eigs.append(float(np.linalg.eigvalsh(0.5 * (r + r.conj().T)).min()))
        return min(eigs) if eigs else 0.0
