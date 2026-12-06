#!/usr/bin/env python3
"""R4 / Goal 1 - M1 F_7 adder (pillar1 M1_ADDER_8Q) with REAL gates.

What this script does (all executed, exact linear algebra, no sampling):
  1. Reads the M1_ADDER_8Q gate list from the original pillar1 file as DATA (ast.literal_eval,
     no code execution) and checks it equals the embedded copy.
  2. Counts gates by type and translates to CZ with standard costs
     (CX = 1 CZ, Margolus = 3 CX, Peres = 5 CZ; see peres section for the proof of 5).
  3. Compares several concrete 3-CX "Margolus" implementations with the pillar's abstract MARG model
     (Toffoli with -1 phase exactly on |c1=0,c2=1,t=1>): Qiskit RCCXGate (both control orders) and
     the real-valued Barenco et al. (1995) Ry(+-pi/4) construction (all sign/order variants).
  4. Builds the full 8-qubit adder as an exact 256x256 unitary for each MARG implementation and checks:
     truth table on the 49 canonical inputs, ancilla return to |00>, and a single common phase.
  5. Verifies a concrete 5-CZ Peres decomposition numerically and checks the b=7 precondition.
Run:  .venv/bin/python -I m1_adder_real_gates.py      (writes out/m1_adder.json)
"""
from __future__ import annotations

import ast
import itertools
import json
import math
import pathlib

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ORIG = HERE.parent.parent / "original" / "shor_ecdlp_m1_m9_carbon_verified"

M1_ADDER_8Q = [
    ("X",0),("X",3),("MARG",0,3,6),("X",6),("X",0),("X",3),
    ("CX",1,4),("CX",1,6),("MARG",6,4,1),("CX",2,5),("CX",2,1),("MARG",5,1,7),
    ("CX",2,7),("CX",2,1),("CX",1,5),("MARG",6,4,1),("CX",1,6),("CX",6,4),
    ("X",0),("X",3),("X",6),("MARG",0,3,6),("X",0),("X",3),("CX",0,3),("X",3),
    ("X",7),("X",3),("X",4),("MARG",7,3,6),("PERES",6,4,5),("MARG",7,3,6),("CX",7,3),("X",7),("X",5),
    ("MARG",0,3,6),("CX",1,4),("CX",1,6),("MARG",6,4,1),("CX",2,5),("CX",2,1),("CX",2,7),
    ("MARG",5,1,7),("CX",2,1),("CX",2,5),("MARG",6,4,1),("CX",1,6),("CX",1,4),("MARG",0,3,6),("X",3),("X",4),("X",5),
]


def load_list_from_original(fname: str, var: str):
    """Parse a top-level list literal from an original file WITHOUT executing it."""
    src = (ORIG / fname).read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == var for t in node.targets):
            return [tuple(x) for x in ast.literal_eval(node.value)]
    raise KeyError(var)


# ---------------------------------------------------------------- local 1/2/3-qubit matrices
# Little-endian: bit q of a basis index is qubit q.
I2 = np.eye(2, dtype=complex)
X = np.array([[0, 1], [1, 0]], dtype=complex)
H = np.array([[1, 1], [1, -1]], dtype=complex) / math.sqrt(2)


def ry(t):
    c, s = math.cos(t / 2), math.sin(t / 2)
    return np.array([[c, -s], [s, c]], dtype=complex)


def rz(t):
    return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])


def embed(U_local: np.ndarray, qubits: tuple[int, ...], n: int) -> np.ndarray:
    """Full 2^n matrix of U_local acting on `qubits` (qubits[0] = local bit0)."""
    k = len(qubits)
    N = 1 << n
    M = np.zeros((N, N), dtype=complex)
    others = [q for q in range(n) if q not in qubits]
    for rest in range(1 << (n - k)):
        base = 0
        for i, q in enumerate(others):
            if (rest >> i) & 1:
                base |= 1 << q
        idx = []
        for loc in range(1 << k):
            v = base
            for i, q in enumerate(qubits):
                if (loc >> i) & 1:
                    v |= 1 << q
            idx.append(v)
        idx = np.array(idx)
        M[np.ix_(idx, idx)] = U_local
    return M


def perm_matrix(f, n):
    N = 1 << n
    M = np.zeros((N, N), dtype=complex)
    for x in range(N):
        M[f(x), x] = 1
    return M


def cx_local():  # local (c, t)
    return perm_matrix(lambda x: x ^ (((x >> 0) & 1) << 1), 2)


def ccx_local():  # local (c1, c2, t)
    return perm_matrix(lambda x: x ^ ((((x >> 0) & 1) & ((x >> 1) & 1)) << 2), 3)


def cz_local():
    return np.diag([1, 1, 1, -1]).astype(complex)


def pillar_marg_local():
    """Pillar1 model: Toffoli, plus phase -1 exactly on |c1=0, c2=1, t=1>."""
    U = ccx_local().copy()
    idx = 0 | (1 << 1) | (1 << 2)  # c1=0, c2=1, t=1
    U[:, idx] *= -1  # basis state idx is not moved by CCX (c1=0)
    return U


def peres_local():
    """Pillar1 PERES(c1, c2, t): CCX(c1,c2->t) then CX(c1->c2)."""
    return embed(cx_local(), (0, 1), 3) @ ccx_local()


def qiskit_rccx_local(order: str):
    from qiskit.circuit.library import RCCXGate
    from qiskit.quantum_info import Operator
    U = Operator(RCCXGate()).data  # qiskit q0,q1 controls, q2 target, little-endian
    if order == "c1c2":  # qiskit q0 = c1, q1 = c2
        return U
    # qiskit q0 = c2, q1 = c1: permute local bits 0<->1
    P = perm_matrix(lambda x: (x & 4) | ((x & 1) << 1) | ((x >> 1) & 1), 3)
    return P @ U @ P.T


def barenco_margolus_local(first: str, signs: tuple[int, int, int, int]):
    """Ry(s0 a) CX(ca,t) Ry(s1 a) CX(cb,t) Ry(s2 a) CX(ca,t) Ry(s3 a), a = pi/4 (time order)."""
    a = math.pi / 4
    ca, cb = (0, 1) if first == "c1" else (1, 0)
    U = np.eye(8, dtype=complex)
    seq = [("ry", signs[0]), ("cx", ca), ("ry", signs[1]), ("cx", cb), ("ry", signs[2]), ("cx", ca), ("ry", signs[3])]
    for kind, v in seq:
        if kind == "ry":
            G = embed(ry(v * a), (2,), 3)
        else:
            G = embed(cx_local(), (v, 2), 3)
        U = G @ U
    return U


def toffoli_relative_phase(U: np.ndarray):
    """If U = CCX . D with D diagonal (|d|=1), return D's diagonal, else None."""
    D = ccx_local().conj().T @ U
    if np.allclose(D, np.diag(np.diag(D)), atol=1e-12):
        return np.diag(D)
    return None


def fmt_phase(z: complex) -> str:
    for val, s in [(1, "+1"), (-1, "-1"), (1j, "+i"), (-1j, "-i")]:
        if abs(z - val) < 1e-9:
            return s
    return f"{z:.4f}"


# ---------------------------------------------------------------- adder
def build_adder(marg_local: np.ndarray, peres: np.ndarray, gates=M1_ADDER_8Q, n=8) -> np.ndarray:
    U = np.eye(1 << n, dtype=complex)
    Xf = {q: embed(X, (q,), n) for q in range(n)}
    for g in gates:
        op = g[0]
        if op == "X":
            G = Xf[g[1]]
        elif op == "CX":
            G = embed(cx_local(), (g[1], g[2]), n)
        elif op == "MARG":
            G = embed(marg_local, (g[1], g[2], g[3]), n)
        elif op == "PERES":
            G = embed(peres, (g[1], g[2], g[3]), n)
        else:
            raise ValueError(op)
        U = G @ U
    return U


def check_adder(U: np.ndarray):
    """Canonical domain a,b in 0..6, ancilla (q6,q7) = 0."""
    phases, ok_truth, ok_anc, max_offbasis = [], True, True, 0.0
    for a in range(7):
        for b in range(7):
            idx = a | (b << 3)
            col = U[:, idx]
            out = int(np.argmax(np.abs(col)))
            amp = col[out]
            max_offbasis = max(max_offbasis, float(np.linalg.norm(np.delete(col, out))))
            if abs(abs(amp) - 1) > 1e-9:
                ok_truth = False
            if (out & 7) != a or ((out >> 3) & 7) != (a + b) % 7:
                ok_truth = False
            if (out >> 6) & 3:
                ok_anc = False
            phases.append(amp)
    phases = np.array(phases)
    rel = phases / phases[0]
    max_rel_phase = float(np.max(np.abs(np.angle(rel))))
    distinct = sorted({fmt_phase(z) for z in rel})
    return {
        "truth_table_49": ok_truth,
        "ancilla_00_all_49": ok_anc,
        "max_offbasis_norm": max_offbasis,
        "max_relative_phase_rad": max_rel_phase,
        "distinct_relative_phases": distinct,
        "common_phase": fmt_phase(phases[0]),
    }


def classical_perm(gates=M1_ADDER_8Q):
    st = np.arange(256, dtype=np.int64)
    for g in gates:
        op = g[0]
        if op == "X":
            st ^= 1 << g[1]
        elif op == "CX":
            st ^= ((st >> g[1]) & 1) << g[2]
        elif op == "MARG":
            st ^= (((st >> g[1]) & 1) & ((st >> g[2]) & 1)) << g[3]
        elif op == "PERES":
            st ^= (((st >> g[1]) & 1) & ((st >> g[2]) & 1)) << g[3]
            st ^= ((st >> g[1]) & 1) << g[2]
    return st


def peres_5cz_decomposition():
    """Nielsen-Chuang 6-CNOT Toffoli (last gate CX(c1,c2)) followed by Peres' CX(c1,c2): the two CX cancel.
    Returns the 5-CNOT circuit as list and its unitary on local (c1=0,c2=1,t=2)."""
    T = np.diag([1, np.exp(1j * math.pi / 4)])
    Td = T.conj().T
    a, b, t = 0, 1, 2
    seq = [("H", t), ("CX", b, t), ("Td", t), ("CX", a, t), ("T", t), ("CX", b, t), ("Td", t), ("CX", a, t),
           ("T", b), ("T", t), ("H", t), ("CX", a, b), ("T", a), ("Td", b)]  # final CX(a,b) of NC removed
    U = np.eye(8, dtype=complex)
    for g in seq:
        if g[0] == "CX":
            G = embed(cx_local(), (g[1], g[2]), 3)
        else:
            G = embed({"H": H, "T": T, "Td": Td}[g[0]], (g[1],), 3)
        U = G @ U
    ncx = sum(1 for g in seq if g[0] == "CX")
    return seq, U, ncx


def main():
    res = {}
    orig = load_list_from_original("verification_pillars/pillar1_exhaustive_audit.py", "M1_ADDER_8Q")
    res["gate_list_matches_original"] = orig == M1_ADDER_8Q
    counts = {}
    for g in M1_ADDER_8Q:
        counts[g[0]] = counts.get(g[0], 0) + 1
    res["gate_counts"] = counts
    res["total_gates"] = len(M1_ADDER_8Q)
    cz = counts.get("CX", 0) * 1 + counts.get("MARG", 0) * 3 + counts.get("PERES", 0) * 5
    res["logical_cz_CX1_MARG3_PERES5"] = cz
    res["logical_cz_if_MARG_were_full_toffoli_6"] = counts.get("CX", 0) + 6 * counts.get("MARG", 0) + 5 * counts.get("PERES", 0)
    res["claimed_logical_cz"] = 61

    # ---- Peres
    seq, Up, ncx = peres_5cz_decomposition()
    Pt = peres_local()
    ov = np.trace(Pt.conj().T @ Up) / 8
    res["peres_5cz"] = {
        "cx_count": ncx,
        "abs_overlap": float(abs(ov)),
        "global_phase_rad": float(np.angle(ov)),
        "frobenius_err_up_to_phase": float(np.linalg.norm(Up - ov * Pt)),
        "lower_bound_proof": ("If Peres = CX(c1,c2).CCX had a <=4-CNOT circuit, then CCX = CX(c1,c2).Peres would have "
                              "a <=5-CNOT circuit, contradicting Shende-Markov (2009): Toffoli needs 6 CNOTs. "
                              "CZ and CNOT differ only by single-qubit H, so min CZ(Peres) = 5 exactly."),
    }

    # ---- Margolus variants
    target = pillar_marg_local()
    variants = {}
    variants["pillar_model"] = target
    variants["qiskit_RCCX(c1,c2->t)"] = qiskit_rccx_local("c1c2")
    variants["qiskit_RCCX(c2,c1->t)"] = qiskit_rccx_local("c2c1")
    barenco_exact = []
    barenco_all = {}
    for first in ("c1", "c2"):
        for signs in itertools.product((1, -1), repeat=4):
            U = barenco_margolus_local(first, signs)
            d = toffoli_relative_phase(U)
            key = f"barenco_first={first}_signs={''.join('+' if s > 0 else '-' for s in signs)}"
            if d is not None:
                barenco_all[key] = [fmt_phase(z) for z in d]
                if np.allclose(U, target, atol=1e-12):
                    barenco_exact.append(key)
                    variants[key] = U
    marg_info = {}
    labels = [f"|c1={i & 1},c2={(i >> 1) & 1},t={(i >> 2) & 1}>" for i in range(8)]
    for name, U in variants.items():
        d = toffoli_relative_phase(U)
        if d is None:
            # describe action on c1=c2=1 block
            marg_info[name] = {"is_CCX_times_diagonal": False}
            blk = U[np.ix_([3, 7], [3, 7])]
            marg_info[name]["block_c1c2=11_(t=0,t=1)"] = [[fmt_phase(z) if abs(z) > 1e-9 else "0" for z in row] for row in blk]
            diag_other = {labels[i]: fmt_phase(U[i, i]) for i in (0, 1, 2, 4, 5, 6)}
            marg_info[name]["diagonal_on_other_states"] = diag_other
        else:
            marg_info[name] = {"is_CCX_times_diagonal": True,
                               "relative_phases": {labels[i]: fmt_phase(d[i]) for i in range(8)}}
        marg_info[name]["equals_pillar_model_exactly"] = bool(np.allclose(U, target, atol=1e-12))
        ov = np.trace(target.conj().T @ U) / 8
        marg_info[name]["equals_pillar_model_up_to_global_phase"] = bool(abs(abs(ov) - 1) < 1e-12)
    res["margolus_variants"] = marg_info
    res["barenco_variants_equal_to_CCXxdiag"] = barenco_all
    res["barenco_variants_exactly_equal_pillar_model"] = barenco_exact

    # ---- full adder with each MARG implementation
    adders = {}
    for name, U in variants.items():
        Ufull = build_adder(U, Pt)
        assert np.allclose(Ufull.conj().T @ Ufull, np.eye(256), atol=1e-10)
        adders[name] = check_adder(Ufull)
    # Barenco variants that are CCX x diag but NOT equal to the model (to show which ones break)
    for first in ("c1", "c2"):
        for signs in itertools.product((1, -1), repeat=4):
            key = f"barenco_first={first}_signs={''.join('+' if s > 0 else '-' for s in signs)}"
            if key in barenco_all and key not in variants:
                adders[key] = check_adder(build_adder(barenco_margolus_local(first, signs), Pt))
    # plain Toffoli (no relative phase) as a reference
    adders["plain_CCX_reference"] = check_adder(build_adder(ccx_local(), Pt))
    res["full_adder_256x256"] = adders

    # ---- precondition b = 7 (non-canonical) and a = 7
    st = classical_perm()
    pre = {"canonical_49_ancilla_clean": all(((int(st[a | (b << 3)]) >> 6) & 3) == 0 for a in range(7) for b in range(7))}
    rows = []
    for a in range(8):
        for b in range(8):
            if a < 7 and b < 7:
                continue
            o = int(st[a | (b << 3)])
            rows.append({"a": a, "b": b, "out_a": o & 7, "out_b": (o >> 3) & 7, "q6": (o >> 6) & 1, "q7": (o >> 7) & 1,
                         "expected_(a+b)%7": (a + b) % 7})
    pre["noncanonical_rows"] = rows
    pre["b7_rows_with_q7_1"] = sum(1 for r in rows if r["b"] == 7 and r["a"] < 7 and r["q7"] == 1)
    pre["b7_rows_with_any_ancilla_dirty"] = sum(1 for r in rows if r["b"] == 7 and r["a"] < 7 and (r["q6"] or r["q7"]))
    pre["a7_rows_with_any_ancilla_dirty"] = sum(1 for r in rows if r["a"] == 7 and r["b"] < 7 and (r["q6"] or r["q7"]))
    res["precondition_noncanonical"] = pre

    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "m1_adder.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    # console summary
    print("gate list matches original:", res["gate_list_matches_original"])
    print("gate counts:", counts, "total", len(M1_ADDER_8Q))
    print("logical CZ (CX=1, MARG=3, PERES=5):", cz, "(claimed 61)")
    print("Peres 5-CZ decomposition: |overlap| =", res["peres_5cz"]["abs_overlap"], "err", res["peres_5cz"]["frobenius_err_up_to_phase"])
    for k, v in marg_info.items():
        print("MARG", k, v)
    print("Barenco variants equal to pillar model:", barenco_exact)
    for k, v in adders.items():
        print("ADDER", k, v)
    print("precondition:", {k: v for k, v in pre.items() if k != "noncanonical_rows"})
    for r in rows:
        if r["b"] == 7 and r["a"] < 7:
            print("  b=7 row", r)


if __name__ == "__main__":
    main()
