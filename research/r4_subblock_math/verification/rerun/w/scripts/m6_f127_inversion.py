#!/usr/bin/env python3
"""R4 / Goal 4 - M6 F_127 Fermat inversion claims.

Executed / proved here:
  (a) the addition chain 1->2->4->5->10->20->25->50->100->125 (classify each step as squaring or multiplication),
      x^125 == x^-1 for all 126 nonzero x (plus 0 -> 0), and the optimal addition-chain length l(125) by exhaustive search.
  (b) the roadmap claim "x^(2^k) mod 127 is free rewiring by bit rotation":
      - doubling x -> 2x mod 127 IS a 7-bit cyclic rotation (checked on all 127 residues, with 127 == '1111111' == 0)
      - squaring x -> x^2 mod 127: injectivity, popcount preservation, GF(2)-linearity, bit-permutation search over 7! perms
      - x -> x^(2^k) for k=1..6: same tests.
  (c) consequence: squaring is 2-to-1 on F_127^*, so it can only be done out-of-place. Reversible cost of the chain is
      computed EXACTLY as a reversible pebble game on the chain DAG (each pebble move = one out-of-place modular
      multiplication or its inverse; each pebble = one 7-qubit register): Pareto frontier (registers, multiplications).
Run: .venv/bin/python -I m6_f127_inversion.py      (writes out/m6_f127.json)
"""
from __future__ import annotations

import itertools
import json
import pathlib
from collections import deque

HERE = pathlib.Path(__file__).resolve().parent
P = 127
N = 7
CHAIN = [1, 2, 4, 5, 10, 20, 25, 50, 100, 125]


def chain_steps(chain):
    steps = []
    for i in range(1, len(chain)):
        e = chain[i]
        found = None
        for a in range(i):
            for b in range(a, i):
                if chain[a] + chain[b] == e:
                    found = (chain[a], chain[b])
                    break
            if found:
                break
        steps.append({"e": e, "from": found, "kind": "square" if found and found[0] == found[1] else "multiply"})
    return steps


def shortest_addition_chain(n, max_len=12):
    """Iterative deepening DFS over star/non-star addition chains (exact for small n)."""
    best = None

    def dfs(ch, L):
        nonlocal best
        if ch[-1] == n:
            best = list(ch)
            return True
        if len(ch) - 1 >= L:
            return False
        # bound: even doubling every step cannot reach n
        if ch[-1] << (L - (len(ch) - 1)) < n:
            return False
        cands = sorted({a + b for i, a in enumerate(ch) for b in ch[i:] if ch[-1] < a + b <= n}, reverse=True)
        for c in cands:
            ch.append(c)
            if dfs(ch, L):
                return True
            ch.pop()
        return False

    for L in range(1, max_len + 1):
        if dfs([1], L):
            return L, best
    return None, None


def rotl7(x, k=1):
    return ((x << k) | (x >> (N - k))) & 0x7F


def bits(x):
    return [(x >> i) & 1 for i in range(N)]


def is_gf2_linear(f):
    # f defined on 0..127 where 127 represents 0 as well (two encodings of zero); test on 7-bit strings 0..126
    for a in range(127):
        for b in range(127):
            c = a ^ b
            if c == 127:
                continue
            if f(c) != (f(a) ^ f(b)):
                return False
    return True


def find_bit_permutation(f):
    """Is f (on 0..126) equal to some permutation of the 7 bit positions? exhaustive over 7! = 5040."""
    for perm in itertools.permutations(range(N)):
        ok = True
        for x in range(127):
            y = 0
            for i in range(N):
                if (x >> i) & 1:
                    y |= 1 << perm[i]
            if y % 127 != f(x) % 127:
                ok = False
                break
        if ok:
            return perm
    return None


def pebble_frontier(chain, max_regs=12):
    """Reversible pebble game on the chain DAG. Node 0 (= x) is the input and is always pebbled.
    A pebble may be placed on / removed from node v iff all its predecessors are pebbled.
    Start: only input. Goal: only input and final node pebbled. Cost = #moves (= #out-of-place mults incl. inverses).
    Registers = input + max simultaneously pebbled non-input nodes (each a 7-qubit register)."""
    preds = {}
    steps = chain_steps(chain)
    idx = {e: i for i, e in enumerate(chain)}
    for i, s in enumerate(steps, start=1):
        a, b = s["from"]
        preds[i] = sorted({idx[a], idx[b]})
    nn = len(chain) - 1  # non-input nodes 1..nn
    goal = 1 << (nn - 1)  # only final node (bit nn-1 for node nn)
    out = {}
    for R in range(1, nn + 1):  # max simultaneous non-input pebbles
        start = 0
        dist = {start: 0}
        dq = deque([start])
        while dq:
            s = dq.popleft()
            if s == goal:
                break
            for v in range(1, nn + 1):
                ok = all(p == 0 or (s >> (p - 1)) & 1 for p in preds[v])
                if not ok:
                    continue
                t = s ^ (1 << (v - 1))
                if bin(t).count("1") > R:
                    continue
                if t not in dist:
                    dist[t] = dist[s] + 1
                    dq.append(t)
        out[R] = dist.get(goal)
    frontier = []
    best = None
    for R in sorted(out):
        if out[R] is not None and (best is None or out[R] < best):
            best = out[R]
            frontier.append({"work_registers_incl_output": R, "registers_total_incl_input": R + 1,
                             "logical_qubits_in_registers": (R + 1) * N, "multiplications": out[R]})
    return out, frontier


def main():
    res = {}
    # (a)
    steps = chain_steps(CHAIN)
    res["chain"] = CHAIN
    res["chain_steps"] = steps
    res["n_square"] = sum(1 for s in steps if s["kind"] == "square")
    res["n_multiply"] = sum(1 for s in steps if s["kind"] == "multiply")
    res["exponent_is_p_minus_2"] = CHAIN[-1] == P - 2
    ok = all((pow(x, 125, P) * x) % P == 1 for x in range(1, P)) and pow(0, 125, P) == 0
    res["x^125_is_inverse_all_126_nonzero_and_0->0"] = ok
    L, best = shortest_addition_chain(125)
    res["optimal_addition_chain_length_125"] = L
    res["an_optimal_chain"] = best
    # (b) doubling vs squaring
    dbl_is_rot = all((2 * x) % P == rotl7(x) % P for x in range(128))
    res["doubling_is_rotl7_on_all_128_bitstrings"] = dbl_is_rot
    tests = {}
    for k in range(1, N):
        e = 1 << k
        f = (lambda e_: (lambda x: pow(x, e_, P)))(e)
        img = [f(x) for x in range(P)]
        tests[f"x^(2^{k})"] = {
            "injective_on_F127": len(set(img)) == P,
            "image_size_on_F127": len(set(img)),
            "popcount_preserved": all(bin(x).count("1") == bin(f(x)).count("1") for x in range(1, P)),
            "gf2_linear": is_gf2_linear(f),
            "bit_permutation_found": find_bit_permutation(f),
        }
    res["power_maps"] = tests
    res["squaring_counterexample"] = {"x": 5, "x_bits": format(5, "07b"), "x^2": 25, "x^2_bits": format(25, "07b"),
                                      "note": "popcount 2 -> 3, impossible for any rewiring"}
    res["squaring_collision_example"] = {"x": 1, "-x": 126, "both_square_to": pow(126, 2, P)}
    # (c) reversible pebbling on the chain DAG
    table, frontier = pebble_frontier(CHAIN)
    res["pebble_moves_by_max_work_registers"] = {str(k): v for k, v in table.items()}
    res["pebble_pareto_frontier"] = frontier
    res["bennett_reference"] = {"multiplications": 2 * (len(CHAIN) - 1) - 1, "registers_total_incl_input": len(CHAIN)}
    res["claimed"] = {"squarings_free_by_rotation": True, "multiplications": 3, "logical_qubits_M6_total": 16}
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "m6_f127.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
