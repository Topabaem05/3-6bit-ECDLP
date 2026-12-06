#!/usr/bin/env python3
"""R4 / Goal 5 - curves and parameters (exact integer arithmetic, exhaustive point counting).

  * E(F_7): y^2 = x^3+2x+6, G=(1,3): multiples, [7]G vs roadmap Q=(5,6); lexicographic P_k labels;
    which points the QASM stage headers add for d=7 vs d=8; which point each pillar2 P7_ORACLES[k] really adds.
  * M3: workbench presets E(F_11): y^2=x^3+x+6, G=(2,4), d*=9 and E(F_13): y^2=x^3+2x+4, G=(0,2), d*=11;
    all (a,b) with #E = 13 over F_11 and #E = 17 over F_13.
  * M5: presets p=17, 31, 61 and the roadmap data (p=61, r=59, d*=37, Q=(25,53)): all (a,b) with (25,53) on the curve
    and #E=59; consistency of the workbench preset (a,b,G)=(2,5,(0,26)).
  * M6..M9 re-check (#E prime = r, G order r, [d*]G = Q).
Run: .venv/bin/python -I curves_parameters.py      (writes out/curves.json)
"""
from __future__ import annotations

import ast
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ORIG = HERE.parent.parent / "original" / "shor_ecdlp_m1_m9_carbon_verified"
O = None  # point at infinity


def add(P1, P2, a, p):
    if P1 is O:
        return P2
    if P2 is O:
        return P1
    x1, y1 = P1
    x2, y2 = P2
    if x1 == x2 and (y1 + y2) % p == 0:
        return O
    if P1 == P2:
        lam = (3 * x1 * x1 + a) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def mul(k, P, a, p):
    R, Q = O, P
    while k:
        if k & 1:
            R = add(R, Q, a, p)
        Q = add(Q, Q, a, p)
        k >>= 1
    return R


def order(P, a, p, bound):
    Q, k = P, 1
    while Q is not O:
        Q = add(Q, P, a, p)
        k += 1
        if k > bound + 1:
            return None
    return k


def count_points(a, b, p):
    sq = [0] * p
    for y in range(p):
        sq[y * y % p] += 1
    return 1 + sum(sq[(x * x * x + a * x + b) % p] for x in range(p))


def nonsingular(a, b, p):
    return (4 * a ** 3 + 27 * b ** 2) % p != 0


def on_curve(P, a, b, p):
    x, y = P
    return (y * y - (x ** 3 + a * x + b)) % p == 0


def affine_points(a, b, p):
    return sorted((x, y) for x in range(p) for y in range(p) if (y * y - x ** 3 - a * x - b) % p == 0)


def check_curve(label, p, a, b, G, r, d, Q=None):
    e = {"label": label, "p": p, "a": a, "b": b, "G": G, "r_claimed": r, "d_claimed": d,
         "nonsingular": nonsingular(a, b, p), "G_on_curve": on_curve(G, a, b, p), "#E": count_points(a, b, p)}
    e["#E_equals_r"] = e["#E"] == r
    e["ord_G"] = order(G, a, p, 2 * p + 2)
    e["dG"] = mul(d, G, a, p)
    if Q is not None:
        e["Q_claimed"] = Q
        e["dG_equals_Q"] = tuple(e["dG"]) == tuple(Q)
        e["Q_on_curve"] = on_curve(Q, a, b, p)
        # true discrete log of claimed Q
        Pk, k = O, 0
        while True:
            Pk = add(Pk, G, a, p)
            k += 1
            if Pk == tuple(Q):
                e["dlog_of_claimed_Q"] = k
                break
            if Pk is O or k > 2 * p + 2:
                e["dlog_of_claimed_Q"] = None
                break
    return e


def load_pillar2_oracles():
    tree = ast.parse((ORIG / "verification_pillars/pillar2_qcec_qmdd_zx.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "P7_ORACLES" for t in node.targets):
            return {k: [tuple(g) for g in v] for k, v in ast.literal_eval(node.value).items()}


def oracle_perm(gates):
    out = []
    for s in range(32):
        v = s
        for g in gates:
            ctrls, tgt = g[1:-1], g[-1]
            if all((v >> c) & 1 for c in ctrls):
                v ^= 1 << tgt
        out.append(v)
    return out


def main():
    res = {}
    # ------------------------------------------------ E(F_7)
    a, b, p, G = 2, 6, 7, (1, 3)
    mults = {k: mul(k, G, a, p) for k in range(1, 12)}
    lex = [O] + affine_points(a, b, p)  # index 0 = O, P_1..P_10 lexicographic
    lab = {pt: i for i, pt in enumerate(lex)}
    e7 = check_curve("M2/M4 E(F_7)", 7, 2, 6, G, 11, 7, (5, 6))
    e7["multiples"] = {str(k): v for k, v in mults.items()}
    e7["lex_labels"] = {f"P_{i}": lex[i] for i in range(1, len(lex))}
    e7["[7]G"] = mults[7]
    e7["(5,6)_is_[k]G_k"] = [k for k, v in mults.items() if v == (5, 6)]
    for d in (7, 8):
        Qd = mults[d]
        ca = [mul(1 << (3 - s), G, a, p) for s in range(4)]
        cb = [mul(1 << (3 - s), Qd, a, p) for s in range(4)]
        e7[f"stage_points_if_d={d}"] = {"ca": [f"P_{lab[x]}{x}" for x in ca], "cb": [f"P_{lab[x]}{x}" for x in cb]}
    qasm = (ORIG / "quantum_circuits_and_decoders/heron_r2_gate_exact_ef7_d7.qasm").read_text(encoding="utf-8")
    hdr = [ln.strip() for ln in qasm.splitlines() if ln.startswith("// === Stage")]
    e7["qasm_stage_headers"] = hdr
    e7["qasm_header_line_Q"] = [ln for ln in qasm.splitlines()[:6] if "Q=" in ln]
    # pillar2 oracles: which point does each add?
    orc = {}
    for k, gates in load_pillar2_oracles().items():
        perm = oracle_perm(gates)
        # control = qubit 0, z = state >> 1 (0..10 index, 0=O) -- encoding of the workbench SAT miter
        mapping = {}
        for z in range(11):
            out = perm[(z << 1) | 1]
            mapping[z] = out >> 1
        added = []
        for j in range(1, 11):
            if all(lab[add(lex[z], lex[j], a, p)] == mapping[z] if lex[z] is not O else lab[lex[j]] == mapping[z] for z in range(11)):
                added.append(j)
        ctrl0_identity = all(perm[z << 1] == z << 1 for z in range(16))
        orc[f"P7_ORACLES[{k}]"] = {"adds_lex_point_index": added,
                                   "adds_point": [lex[j] for j in added],
                                   "as_multiple_of_G": [[m for m, v in mults.items() if v == lex[j]][0] for j in added],
                                   "control0_identity": ctrl0_identity}
    e7["pillar2_oracles"] = orc
    res["E_F7"] = e7

    # ------------------------------------------------ M3
    res["M3"] = [check_curve("M3 E(F_11) workbench preset", 11, 1, 6, (2, 4), 13, 9),
                 check_curve("M3 E(F_13) workbench preset", 13, 2, 4, (0, 2), 17, 11)]
    for p_, r_ in ((11, 13), (13, 17)):
        lst = [(a_, b_) for a_ in range(p_) for b_ in range(p_) if nonsingular(a_, b_, p_) and count_points(a_, b_, p_) == r_]
        res[f"all_(a,b)_p{p_}_#E{r_}"] = {"count": len(lst), "list": lst}

    # ------------------------------------------------ M5
    res["M5_presets"] = [check_curve("M5 E(F_17) preset", 17, 2, 2, (5, 1), 19, 13),
                         check_curve("M5 E(F_31) preset", 31, 1, 3, (1, 6), 41, 24),
                         check_curve("M5 E(F_61) preset", 61, 2, 5, (0, 26), 59, 37, (25, 53))]
    cands = []
    Qm5 = (25, 53)
    for a_ in range(61):
        b_ = (53 * 53 - 25 ** 3 - 25 * a_) % 61
        if not nonsingular(a_, b_, 61):
            continue
        n = count_points(a_, b_, 61)
        if n == 59:
            Gc = mul(pow(37, -1, 59), Qm5, a_, 61)
            cands.append({"a": a_, "b": b_, "#E": n, "G_with_[37]G=Q": Gc,
                          "check": mul(37, Gc, a_, 61) == Qm5})
    res["M5_all_(a,b)_with_(25,53)_and_#E59"] = cands
    res["M5_preset_curve_contains_(25,53)"] = on_curve(Qm5, 2, 5, 61)

    # ------------------------------------------------ M6..M9
    res["M6_M9"] = [check_curve("M6", 127, 5, 9, (0, 3), 113, 73, (34, 85)),
                    check_curve("M7", 251, 1, 25, (0, 5), 241, 173, (94, 12)),
                    check_curve("M8", 509, 506, 205, (2, 35), 499, 317, (412, 438)),
                    check_curve("M9", 1021, 1018, 31, (1, 143), 983, 619, (614, 959))]
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "curves.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
