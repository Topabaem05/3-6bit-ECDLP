"""Shared helpers for W1b (L-conj / L-merged).  d-agnostic by construction:
  * every relabeling of an L-conj stage is computed from that stage's constant point C only (log_C by enumerating
    multiples of C);
  * L-merged frames: F_a from G only, F_b from Q only; the transition table is F_b^-1 o F_a (tables only).
No function in this module takes the key d as input or computes log_G(Q).
"""
import json, math, os, subprocess, sys
import numpy as np

sys.path.insert(0, "/Users/topamini/code/양자연구/research/r1_qasm_audit")
import r1lib as R1  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "out")
WBFS4 = os.path.join(OUT, "wbfs4")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

# ------------------------------------------------------------------ curve, labels (public data)
G = R1.G_PT
R = R1.R_ORDER
LABEL = dict(R1.LABEL_OF)          # point -> lexicographic label (O=None -> 0)
POINT = dict(R1.POINT_OF)          # label -> point


def ec_add(P, Q):
    return R1.ec_add(P, Q)


def ec_mul(k, P):
    return R1.ec_mul(k, P)


def pi_C(C):
    """translation table on labels 0..10: pi_C(l) = label(P_l + C)."""
    return [LABEL[ec_add(POINT[l], C)] for l in range(R)]


def log_table(C):
    """{label(P): j} with P = [j]C, computed by enumerating multiples of C (uses C only)."""
    tab = {}
    P = None
    for j in range(R):
        tab[LABEL[P]] = j
        P = ec_add(P, C)
    assert P is None and len(tab) == R
    return tab


def multiples_labels(C):
    """[label([j]C) for j in 0..10]  (uses C only)."""
    out = []; P = None
    for j in range(R):
        out.append(LABEL[P]); P = ec_add(P, C)
    return out


def point_name(C):
    return f"({C[0]},{C[1]})"


# ------------------------------------------------------------------ permutations on 16 states
def compose(F, B):  # (F o B)[i] = F[B[i]]
    return [F[B[i]] for i in range(16)]


def inverse(P):
    q = [0] * 16
    for i, v in enumerate(P):
        q[v] = i
    return q


def xmask(m):
    return [i ^ m for i in range(16)]


def cycles(P):
    seen = [False] * 16; cyc = []
    for i in range(16):
        if not seen[i]:
            c = []; j = i
            while not seen[j]:
                seen[j] = True; c.append(j); j = P[j]
            cyc.append(c)
    return cyc


def bitperm(pi):
    """state permutation induced by sending logical bit i to model bit pi[i]."""
    out = []
    for x in range(16):
        y = 0
        for i in range(4):
            if x >> i & 1:
                y |= 1 << pi[i]
        out.append(y)
    return out


def unpack_hex(h):
    v = int(h, 16)
    return [(v >> (4 * i)) & 15 for i in range(16)]


def canon_xconj(P):
    """same canonical form as coresearch.cpp: min over m of X_m P X_m, compared as little-endian 128-bit integer."""
    best = None
    for m in range(16):
        q = [P[i ^ m] ^ m for i in range(16)]
        key = tuple(reversed(q))
        if best is None or key < best[0]:
            best = (key, q)
    return best[1]


# ------------------------------------------------------------------ core moves (logical model, model bits)
def parse_move(desc):
    """'U:CX(2,3)' / "U:CCX(0',1',2)" / "C1:CCX(c,3',2)" / 'C0:CX(c,1)' -> dict."""
    kind, g = desc.split(":")
    name, args = g.split("(")
    args = args.rstrip(")").split(",")
    pol = lambda a: (int(a.rstrip("'")), 0 if a.endswith("'") else 1)
    if kind == "U":
        if name == "CX":
            return {"kind": "U", "gate": "CX", "c": int(args[0]), "t": int(args[1])}
        (a, pa), (b, pb) = pol(args[0]), pol(args[1])
        return {"kind": "U", "gate": "CCX", "a": a, "pa": pa, "b": b, "pb": pb, "t": int(args[2])}
    side = 1 if kind == "C1" else 0
    if name == "CX":
        return {"kind": "C", "side": side, "gate": "CX_C", "t": int(args[1])}
    if name == "CCX":
        a, pa = pol(args[1])
        return {"kind": "C", "side": side, "gate": "CCX_C", "a": a, "pa": pa, "t": int(args[2])}
    raise ValueError(desc)


def move_table(mv):
    t = []
    for x in range(16):
        if mv["gate"] == "CX":
            y = x ^ (((x >> mv["c"]) & 1) << mv["t"])
        elif mv["gate"] == "CCX":
            y = x ^ (((((x >> mv["a"]) & 1) == mv["pa"]) and (((x >> mv["b"]) & 1) == mv["pb"])) << mv["t"])
        elif mv["gate"] == "CX_C":
            y = x ^ (1 << mv["t"])
        elif mv["gate"] == "CCX_C":
            y = x ^ ((((x >> mv["a"]) & 1) == mv["pa"]) << mv["t"])
        t.append(y)
    return t


def apply_move_M(mv, M):
    g = move_table(mv)
    if mv["kind"] == "U":
        return compose(g, compose(M, g))
    if mv["side"] == 1:
        return compose(g, M)
    return compose(M, g)


def reconstruct_core(goal):
    """Replay a coresearch witness: returns explicit op list (logical, model bits) + (A_f, B_f).
    ops entries: ('X', mask) uncontrolled free X; ('U', mv); ('C', mv)."""
    chain = [unpack_hex(h) for h in goal["chain"]]
    moves = [parse_move(d) for d in goal["moves"]]
    ident = list(range(16))
    A = ident[:]; B = ident[:]; ops = []
    for i, mv in enumerate(moves):
        M = compose(B, inverse(A))
        ok = False
        for m in range(16):
            Mx = compose(xmask(m), compose(M, xmask(m)))
            if canon_xconj(apply_move_M(mv, Mx)) == chain[i + 1]:
                if m:
                    ops.append(("X", m)); A = compose(xmask(m), A); B = compose(xmask(m), B)
                g = move_table(mv)
                if mv["kind"] == "U":
                    A = compose(g, A); B = compose(g, B)
                elif mv["side"] == 1:
                    B = compose(g, B)
                else:
                    A = compose(g, A)
                ops.append((mv["kind"], mv)); ok = True
                break
        assert ok, "replay failed"
    D = compose(inverse(A), B)
    cyc = [c for c in cycles(D) if len(c) == 11]
    assert len(cyc) == 1
    return {"ops": ops, "A": A, "B": B, "D": D, "S": sorted(cyc[0]), "cost": goal["cost"]}


def run_wbfs4(costfile, S, E, queries, threads=14, timeout=1800):
    """queries: list of (name, table16 with -1 for dc). Returns dict name -> result."""
    inp = "".join(f"Q {n} " + " ".join(str(v) for v in t) + "\n" for n, t in queries)
    p = subprocess.run([WBFS4, costfile, str(S), str(E), str(threads)], input=inp, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-2000:])
    d = json.loads(p.stdout)
    return d, {r["name"]: r for r in d["results"]}
