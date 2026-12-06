#!/usr/bin/env python3
"""R4 / Goal 2 (a), (c), (d) - M3 4-bit ancilla-free inverters over gate library {X, CX, CCX}.

Executed checks:
  * truth tables + gate-type counts of F11^-1 12G (pillar1), F13^-1 17G (pillar1), F13^-1 16G (workbench HTML, read as data)
  * (d) parity theorem: every X/CX/CCX on 4 wires is an even permutation of 16 states; the 28 gates generate A_16
        (sympy group order); sign of the F13 'fixed {13,14,15}' completion and of each circuit's actual completion
  * (a) pillar's ANF non-affine-rank lower bound recomputed independently over ALL completions
        + a randomized sanity test of the lemma "k CCX => non-affine rank <= k"
  * (a)/(c) INDEPENDENT exact method: circuits with exactly k CCX = A_k T A_{k-1} ... T A_0 with A_i in AGL(4,2)
        (CX generate GL(4,2), X give translations, every CCX is a wire-permutation conjugate of T=CCX(0,1->2)).
        Encoded as SAT with invertible A_i (explicit inverse matrices), constraining ONLY the care inputs,
        so one query covers every don't-care completion at once. Solved with CaDiCaL 1.9.5 (pysat) on our own
        Tseitin CNF, and cross-checked with z3 on an independent high-level encoding.
        Positive/negative controls are included.
Run: .venv/bin/python -I m3_inverters_ccx_bounds.py     (writes out/m3_ccx_bounds.json)
"""
from __future__ import annotations

import ast
import itertools
import json
import pathlib
import random
import re
import time

HERE = pathlib.Path(__file__).resolve().parent
ORIG = HERE.parent.parent / "original" / "shor_ecdlp_m1_m9_carbon_verified"

F11_INV_12G = [("X",1),("X",2),("CCX",1,2,3),("CX",0,1),("X",3),("CCX",1,3,0),("CX",3,2),("CX",0,1),("CCX",1,2,3),("X",1),("X",2),("X",3)]
F13_INV_4CCX = [("CX",0,2),("CX",0,3),("CX",1,0),("X",3),("CCX",2,3,1),("CX",3,0),("CCX",0,1,2),("CX",2,1),("X",3),("CCX",1,3,0),("CX",1,3),("X",3),("CCX",2,3,1),("CX",0,2),("CX",2,3),("X",0),("X",2)]
F13_INV_16G = [("X",0),("X",3),("CCX",3,0,2),("X",0),("CX",1,0),("CX",0,3),("X",2),("CCX",3,2,1),
               ("X",3),("CCX",2,1,3),("CCX",3,0,2),("X",1),("CCX",2,1,0),("X",1),("CX",0,3),("CX",3,2)]


def load_py_list(fname, var):
    tree = ast.parse((ORIG / fname).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == var for t in node.targets):
            return [tuple(x) for x in ast.literal_eval(node.value)]
    raise KeyError(var)


def load_js_list(fname, var):
    s = (ORIG / fname).read_text(encoding="utf-8")
    m = re.search(r"const\s+" + var + r"\s*=\s*(\[.*?\]);", s, re.S)
    return [tuple(x) for x in json.loads(m.group(1))]


# ------------------------------------------------------------------ permutations of 16 states
def gate_perm(g):
    out = []
    for x in range(16):
        y = x
        if g[0] == "X":
            y ^= 1 << g[1]
        elif g[0] == "CX":
            y ^= ((x >> g[1]) & 1) << g[2]
        elif g[0] == "CCX":
            y ^= (((x >> g[1]) & 1) & ((x >> g[2]) & 1)) << g[3]
        out.append(y)
    return out


def circuit_perm(gates):
    p = list(range(16))
    for g in gates:
        gp = gate_perm(g)
        p = [gp[v] for v in p]
    return p


def sign(perm):
    seen, sw = [False] * len(perm), 0
    for i in range(len(perm)):
        if not seen[i]:
            c, L = i, 0
            while not seen[c]:
                seen[c] = True; c = perm[c]; L += 1
            sw += L - 1
    return 1 if sw % 2 == 0 else -1


def cycles(perm):
    seen, cyc = [False] * len(perm), []
    for i in range(len(perm)):
        if not seen[i]:
            c, cy = i, []
            while not seen[c]:
                seen[c] = True; cy.append(c); c = perm[c]
            cyc.append(tuple(cy))
    return cyc


ALL_GATES = ([("X", q) for q in range(4)] + [("CX", c, t) for c in range(4) for t in range(4) if c != t]
             + [("CCX", a, b, t) for t in range(4) for a in range(4) for b in range(a + 1, 4) if t not in (a, b)])


# ------------------------------------------------------------------ ANF non-affine rank
def anf(f):
    f = f[:]
    for i in range(4):
        for s in range(16):
            if s & (1 << i):
                f[s] ^= f[s ^ (1 << i)]
    return f


def gf2_rank(rows):
    rows = [int("".join(map(str, r)), 2) if r else 0 for r in rows]
    rank = 0
    rows = [r for r in rows if r]
    while rows:
        piv = max(rows)
        rows.remove(piv)
        rank += 1
        hb = piv.bit_length() - 1
        rows = [r ^ piv if (r >> hb) & 1 else r for r in rows]
        rows = [r for r in rows if r]
    return rank


def nonaffine_rank(table):
    rows = []
    for j in range(4):
        a = anf([(table[x] >> j) & 1 for x in range(16)])
        rows.append([a[m] for m in range(16) if bin(m).count("1") >= 2])
    return gf2_rank(rows)


def completions(p):
    base = [0] + [pow(x, p - 2, p) for x in range(1, p)]
    dc = list(range(p, 16))
    for c in itertools.permutations(dc):
        yield base + list(c)


# ------------------------------------------------------------------ SAT: k CCX with affine layers
class CNF:
    def __init__(self):
        self.n = 0
        self.clauses = []

    def new(self):
        self.n += 1
        return self.n

    # literals: int (var or -var) or Python bool constants
    def AND(self, a, b):
        if a is False or b is False:
            return False
        if a is True:
            return b
        if b is True:
            return a
        z = self.new()
        self.clauses += [[-z, a], [-z, b], [z, -a, -b]]
        return z

    def XOR(self, a, b):
        if isinstance(a, bool) and isinstance(b, bool):
            return a != b
        if a is False:
            return b
        if b is False:
            return a
        if a is True:
            return -b
        if b is True:
            return -a
        z = self.new()
        self.clauses += [[-z, a, b], [-z, -a, -b], [z, -a, b], [z, a, -b]]
        return z

    def XORN(self, lits):
        acc = False
        for l in lits:
            acc = self.XOR(acc, l)
        return acc

    def EQ(self, a, val: bool):
        if isinstance(a, bool):
            if a != val:
                self.clauses.append([])  # contradiction
            return
        self.clauses.append([a] if val else [-a])


def build_kccx_cnf(spec: dict[int, int], k: int, invertible=True):
    cnf = CNF()
    layers = []
    for i in range(k + 1):
        M = [[cnf.new() for _ in range(4)] for _ in range(4)]
        c = [cnf.new() for _ in range(4)]
        layers.append((M, c))
        if invertible:
            N = [[cnf.new() for _ in range(4)] for _ in range(4)]
            for j in range(4):
                for l in range(4):
                    e = cnf.XORN([cnf.AND(M[j][m], N[m][l]) for m in range(4)])
                    cnf.EQ(e, j == l)
    for x, y in spec.items():
        v = [bool((x >> b) & 1) for b in range(4)]
        for i, (M, c) in enumerate(layers):
            v = [cnf.XORN([cnf.AND(M[j][l], v[l]) for l in range(4)] + [c[j]]) for j in range(4)]
            if i < k:  # T = CCX(0,1 -> 2)
                v[2] = cnf.XOR(v[2], cnf.AND(v[0], v[1]))
        for b in range(4):
            cnf.EQ(v[b], bool((y >> b) & 1))
    return cnf, layers


CAP_SEC = 900.0  # wall-clock cap per solver call (~15 min); a timeout is reported as INCONCLUSIVE, never as proof


def _solve_worker(clauses, q):
    from pysat.solvers import Solver as _S
    with _S(name="cadical195", bootstrap_with=clauses) as S_:
        r_ = S_.solve()
        q.put((r_, S_.get_model() if r_ else None))


def solve_capped(clauses, cap):
    """CaDiCaL 1.9.5 in a forked child process; the parent enforces the wall-clock cap by terminating the child
    (the in-process interrupt timer does not fire because the binding holds the GIL). Returns (True/False/None, model)."""
    import multiprocessing as mp
    import queue as _queue
    ctx = mp.get_context("fork")
    q = ctx.Queue()
    pr = ctx.Process(target=_solve_worker, args=(clauses, q))
    pr.start()
    try:
        r_, model = q.get(timeout=cap)
    except _queue.Empty:
        pr.terminate()
        pr.join()
        return None, None
    pr.join()
    return r_, model


def solve_cadical(cnf, layers, k, cap=CAP_SEC):
    t0 = time.time()
    sat, model_list = solve_capped(cnf.clauses, cap)
    model = set(l for l in model_list if l > 0) if sat else None
    dt = time.time() - t0
    circ = None
    if sat:
        circ = []
        for (M, c) in layers:
            circ.append(([[int(M[j][l] in model) for l in range(4)] for j in range(4)], [int(cj in model) for cj in c]))
    return sat, dt, circ


def eval_affine_circuit(circ, x):
    v = [(x >> b) & 1 for b in range(4)]
    for i, (M, c) in enumerate(circ):
        v = [(sum(M[j][l] & v[l] for l in range(4)) + c[j]) & 1 for j in range(4)]
        if i < len(circ) - 1:
            v[2] ^= v[0] & v[1]
    return sum(b << i for i, b in enumerate(v))


def solve_z3(spec, k, cap=CAP_SEC):
    import z3
    t0 = time.time()
    s = z3.Solver()
    s.set("timeout", int(cap * 1000))
    layers = []
    for i in range(k + 1):
        M = [[z3.Bool(f"M{i}_{j}_{l}") for l in range(4)] for j in range(4)]
        N = [[z3.Bool(f"N{i}_{j}_{l}") for l in range(4)] for j in range(4)]
        c = [z3.Bool(f"c{i}_{j}") for j in range(4)]
        for j in range(4):
            for l in range(4):
                terms = [z3.And(M[j][m], N[m][l]) for m in range(4)]
                e = terms[0]
                for t in terms[1:]:
                    e = z3.Xor(e, t)
                s.add(e == z3.BoolVal(j == l))
        layers.append((M, c))
    for x, y in spec.items():
        v = [z3.BoolVal(bool((x >> b) & 1)) for b in range(4)]
        for i, (M, c) in enumerate(layers):
            nv = []
            for j in range(4):
                e = c[j]
                for l in range(4):
                    e = z3.Xor(e, z3.And(M[j][l], v[l]))
                nv.append(e)
            v = nv
            if i < k:
                v[2] = z3.Xor(v[2], z3.And(v[0], v[1]))
        for b in range(4):
            s.add(v[b] == z3.BoolVal(bool((y >> b) & 1)))
    r = s.check()
    r = str(r)
    return ("INCONCLUSIVE(timeout)" if r == "unknown" else r), time.time() - t0


def inv_spec(p):
    return {x: (0 if x == 0 else pow(x, p - 2, p)) for x in range(p)}


def main():
    res = {}
    # ---------------- data provenance
    res["provenance"] = {
        "F11_12G_matches_pillar1": load_py_list("verification_pillars/pillar1_exhaustive_audit.py", "F11_INV_12G") == F11_INV_12G,
        "F13_17G_matches_pillar1": load_py_list("verification_pillars/pillar1_exhaustive_audit.py", "F13_INV_4CCX") == F13_INV_4CCX,
        "F13_16G_matches_workbench_html": load_js_list("workbench/ecdlp_quantum_lab.html", "F13_INV_16G") == F13_INV_16G,
    }
    # ---------------- truth tables / counts / completions
    circs = {"F11_12G": (11, F11_INV_12G), "F13_17G_4CCX": (13, F13_INV_4CCX), "F13_16G": (13, F13_INV_16G)}
    info = {}
    for name, (p, g) in circs.items():
        perm = circuit_perm(g)
        ok = perm[0] == 0 and all((x * perm[x]) % p == 1 for x in range(1, p))
        cnt = {}
        for gg in g:
            cnt[gg[0]] = cnt.get(gg[0], 0) + 1
        info[name] = {"truth_table_ok": ok, "gates": len(g), "counts": cnt,
                      "cz_cost_CCX6_CX1": 6 * cnt.get("CCX", 0) + cnt.get("CX", 0),
                      "t_count_CCX7": 7 * cnt.get("CCX", 0),
                      "dont_care_images": {x: perm[x] for x in range(p, 16)},
                      "completion_sign": sign(perm),
                      "nonaffine_rank_of_its_completion": nonaffine_rank(perm)}
    res["circuits"] = info

    # ---------------- (d) parity / A_16
    gate_signs = {f"{g}": sign(gate_perm(g)) for g in ALL_GATES}
    res["parity"] = {"n_library_gates": len(ALL_GATES), "all_gates_even": all(v == 1 for v in gate_signs.values())}
    from sympy.combinatorics import Permutation, PermutationGroup
    import math
    G = PermutationGroup([Permutation(gate_perm(g)) for g in ALL_GATES])
    res["parity"]["group_order"] = int(G.order())
    res["parity"]["half_16_factorial"] = math.factorial(16) // 2
    res["parity"]["generates_A16"] = int(G.order()) == math.factorial(16) // 2
    for p in (11, 13):
        fixed = [0] + [pow(x, p - 2, p) for x in range(1, p)] + list(range(p, 16))
        res["parity"][f"F{p}_fixed_completion"] = {"cycles_nontrivial": [c for c in cycles(fixed) if len(c) > 1],
                                                   "sign": sign(fixed)}
        signs = [sign(t) for t in completions(p)]
        res["parity"][f"F{p}_completions"] = {"total": len(signs), "even": signs.count(1), "odd": signs.count(-1)}

    # ---------------- (a)/(c) ANF non-affine rank over completions
    rk = {}
    for p in (11, 13):
        ranks_all, ranks_even = [], []
        for t in completions(p):
            r = nonaffine_rank(t)
            ranks_all.append(r)
            if sign(t) == 1:
                ranks_even.append(r)
        rk[f"F{p}"] = {"min_rank_all_completions": min(ranks_all), "min_rank_even_completions": min(ranks_even),
                       "rank_histogram_all": {str(v): ranks_all.count(v) for v in sorted(set(ranks_all))},
                       "rank_histogram_even": {str(v): ranks_even.count(v) for v in sorted(set(ranks_even))}}
    res["anf_rank"] = rk
    # lemma sanity test: random circuits with k CCX have non-affine rank <= k
    rnd = random.Random(12345)
    viol, tested = 0, 0
    for _ in range(20000):
        k = rnd.randint(0, 5)
        gl = []
        for _ in range(rnd.randint(0, 12)):
            gl.append(rnd.choice([g for g in ALL_GATES if g[0] != "CCX"]))
        pos = sorted(rnd.sample(range(len(gl) + k), k)) if len(gl) + k > 0 else []
        seq, it = [], iter(gl)
        ccx_list = [g for g in ALL_GATES if g[0] == "CCX"]
        for i in range(len(gl) + k):
            seq.append(rnd.choice(ccx_list) if i in pos else next(it))
        tested += 1
        if nonaffine_rank(circuit_perm(seq)) > k:
            viol += 1
    res["anf_rank_lemma_random_test"] = {"circuits": tested, "violations": viol}

    # ---------------- SAT: exact min #CCX with affine layers (care inputs only => all completions)
    sat = {}

    def run(label, spec, k, invertible=True, do_z3=True):
        cnf, layers = build_kccx_cnf(spec, k, invertible)
        s_c, dt_c, circ = solve_cadical(cnf, layers, k)
        entry = {"k_ccx": k, "invertible_layers": invertible, "cnf_vars": cnf.n, "cnf_clauses": len(cnf.clauses),
                 "cadical195": {True: "SAT", False: "UNSAT", None: "INCONCLUSIVE(timeout)"}[s_c], "cadical_sec": round(dt_c, 3)}
        if s_c and invertible:
            ok = all(eval_affine_circuit(circ, x) == y for x, y in spec.items())
            perm = [eval_affine_circuit(circ, x) for x in range(16)]
            entry["witness_verified_on_care_inputs"] = ok
            entry["witness_is_bijection"] = sorted(perm) == list(range(16))
            entry["witness_dont_care_images"] = {x: perm[x] for x in range(16) if x not in spec}
        if do_z3:
            r, dt = solve_z3(spec, k) if invertible else ("skipped", 0)
            entry["z3"] = r
            entry["z3_sec"] = round(dt, 3)
        sat[label] = entry
        print(label, entry)

    f11, f13 = inv_spec(11), inv_spec(13)
    for k in (0, 1, 2, 3):
        run(f"F11_k{k}", f11, k)
    run("F11_k2_relaxed_singular_allowed", f11, 2, invertible=False, do_z3=False)
    # F13: the ANF-rank bound already proves >= 4 CCX; SAT here is an independent, time-capped cross-check
    for k in (0, 1, 2):
        run(f"F13_k{k}", f13, k)
    run("F13_k3", f13, 3, do_z3=False)
    run("F13_k4", f13, 4, do_z3=False)
    # controls: a permutation with known structure CCX(0,1->2) then CCX(2,3->0) (non-affine rank 2)
    ctrl_perm = circuit_perm([("CCX", 0, 1, 2), ("CCX", 2, 3, 0)])
    ctrl_spec = {x: ctrl_perm[x] for x in range(16)}
    res["control_perm_nonaffine_rank"] = nonaffine_rank(ctrl_perm)
    for k in (1, 2):
        run(f"CONTROL_2ccx_perm_k{k}", ctrl_spec, k)
    res["sat_ccx"] = sat

    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "m3_ccx_bounds.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != "sat_ccx"}, indent=1))


if __name__ == "__main__":
    main()
