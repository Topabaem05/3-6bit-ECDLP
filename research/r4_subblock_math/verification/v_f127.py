#!/usr/bin/env python3
"""Independent check of the R4 M6 / F_127 findings (R4-13, R4-14, R4-15).

(1) chain 1->2->4->5->10->20->25->50->100->125 and x^125 = x^-1.
(2) squaring vs doubling in F_127 on 7-bit strings: injectivity, image size, bit-permutation match
    (all 7! wire permutations, also allowing a constant XOR mask = any "rewiring + NOT" circuit), GF(2)-affinity.
(3) reversible pebble game on the chain DAG, re-implemented with a different search (Dijkstra over
    frozensets), in two models:
      A  out-of-place only (R4's model): a node may be (un)pebbled iff all its predecessors are pebbled;
      B  idealized: A + in-place multiplication u <- u*w (pebble moves from u to v=u*w, w stays), legal as a
         bijection only on the nonzero domain (x != 0) -- an optimistic lower-resource model.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v_f127.py   (writes v_f127.json)
"""
from __future__ import annotations
import heapq, itertools, json, pathlib

HERE = pathlib.Path(__file__).resolve().parent
P = 127
CHAIN = [1, 2, 4, 5, 10, 20, 25, 50, 100, 125]


def chain_preds(chain):
    preds = {}
    for i in range(1, len(chain)):
        e = chain[i]
        found = None
        for a in range(i):
            for b in range(a, i):
                if chain[a] + chain[b] == e:
                    found = (a, b); break
            if found: break
        assert found, e
        preds[i] = found
    return preds


def bits(x):
    return [(x >> i) & 1 for i in range(7)]


def is_affine_gf2(f):
    # f: list of 128 ints. affine iff f(x)^f(0) is linear: f(x^y)^f(0) = (f(x)^f(0)) ^ (f(y)^f(0))
    f0 = f[0]
    lin = [v ^ f0 for v in f]
    return all(lin[x ^ y] == lin[x] ^ lin[y] for x in range(128) for y in range(128))


def matches_rewire_not(f):
    # does there exist a wire permutation pi and mask c with f(x) = permute(x) ^ c for all 128 bit strings?
    hits = 0
    for pi in itertools.permutations(range(7)):
        def perm(x):
            y = 0
            for i in range(7):
                if (x >> i) & 1:
                    y |= 1 << pi[i]
            return y
        c = f[0] ^ perm(0)
        if all(f[x] == perm(x) ^ c for x in range(128)):
            hits += 1
    return hits


def pebble(preds, nn, cap, inplace):
    """Dijkstra (unit weights) over pebble sets; returns min #moves from {} to {nn}, cap = max work pebbles."""
    start, goal = frozenset(), frozenset([nn])
    dist = {start: 0}
    pq = [(0, 0, start)]
    cnt = 0
    def peb(s, v):
        return v == 0 or v in s
    while pq:
        d, _, s = heapq.heappop(pq)
        if s == goal:
            return d
        if d > dist.get(s, 1 << 30):
            continue
        moves = []
        for v in range(1, nn + 1):
            a, b = preds[v]
            if peb(s, a) and peb(s, b):
                t = s ^ {v}
                if len(t) <= cap:
                    moves.append(t)
            if inplace and a != b:
                # in-place: u <- u*w turns pebble on u into pebble on v (and back). u must not be the input.
                for u, w in ((a, b), (b, a)):
                    if u == 0:
                        continue
                    if u in s and peb(s, w) and v not in s:
                        moves.append((s - {u}) | {v})
                    if v in s and peb(s, w) and u not in s:
                        moves.append((s - {v}) | {u})
        for t in moves:
            t = frozenset(t)
            if d + 1 < dist.get(t, 1 << 30):
                dist[t] = d + 1
                cnt += 1
                heapq.heappush(pq, (d + 1, cnt, t))
    return None


def main():
    res = {}
    preds = chain_preds(CHAIN)
    kinds = {CHAIN[i]: ("square" if a == b else "multiply") for i, (a, b) in preds.items()}
    res["chain_kinds"] = kinds
    res["n_square"] = sum(1 for k in kinds.values() if k == "square")
    res["n_multiply"] = sum(1 for k in kinds.values() if k == "multiply")
    res["inverse_ok_nonzero"] = sum(1 for x in range(1, P) if (pow(x, 125, P) * x) % P == 1)
    res["zero_maps_to"] = pow(0, 125, P)

    # doubling / squaring on 7-bit strings (127 = 1111111 represents 0)
    dbl = [(2 * x) % P for x in range(128)]
    rot = [((x << 1) | (x >> 6)) & 127 for x in range(128)]
    res["doubling_equals_rotl_mod127"] = all(dbl[x] == rot[x] % P for x in range(128))
    sq = {}
    for k in range(1, 7):
        f = [pow(x, 2 ** k, P) for x in range(128)]
        sq[k] = {"image_size_on_F127": len({pow(x, 2 ** k, P) for x in range(P)}),
                 "injective_on_F127": len({pow(x, 2 ** k, P) for x in range(P)}) == P,
                 "gf2_affine": is_affine_gf2(f),
                 "rewire_plus_NOT_matches": matches_rewire_not(f)}
    res["x^(2^k)"] = sq
    res["example_5_to_25"] = [format(5, "07b"), format(25, "07b")]

    # parity of the in-place 7-bit inversion map (0->0, 127 (=0 mod p) -> 127, x -> x^-1 otherwise)
    inv = [0] + [pow(x, -1, P) for x in range(1, P)] + [127]
    seen = [False] * 128; sw = 0
    for i in range(128):
        if not seen[i]:
            c, L = i, 0
            while not seen[c]:
                seen[c] = True; c = inv[c]; L += 1
            sw += L - 1
    res["inplace_inversion_7bit_is_permutation"] = sorted(inv) == list(range(128))
    res["inplace_inversion_7bit_transpositions"] = sw
    res["inplace_inversion_7bit_even"] = sw % 2 == 0
    res["note_inplace"] = ("x->x^-1 is a bijection on 7-bit strings and an even permutation, so an ancilla-free "
                           "in-place NCT/MCT inverter exists in principle (exact synthesis, cost unknown); the "
                           "register lower bounds above apply to the Fermat-chain construction only")

    nn = len(CHAIN) - 1
    for model, inplace in (("A_out_of_place", False), ("B_idealized_inplace_mult", True)):
        tab = {}
        for cap in range(1, nn + 1):
            tab[cap] = pebble(preds, nn, cap, inplace)
        res[f"pebble_{model}"] = {str(c): m for c, m in tab.items()}
        front, best = [], None
        for c in sorted(tab):
            m = tab[c]
            if m is not None and (best is None or m < best):
                best = m
                front.append({"work_regs": c, "regs_incl_input": c + 1, "register_qubits": 7 * (c + 1), "moves": m})
        res[f"pareto_{model}"] = front
    (HERE / "v_f127.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
