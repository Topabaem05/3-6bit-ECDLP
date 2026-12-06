"""compile_strict.py -- R6 / W6b literal-compliant public compiler for the milestone design L-direct / T5 / (4,4).

INPUTS (the only ones): the public curve y^2 = x^3 + a x + b over F_p (p, a, b), the public base point G and the
public point Q, all as coordinates.  Nothing else about the key is passed in or computed.

What it does (MILESTONE criterion A, strict reading):
  1. enumerates the curve points from the equation, sorts them lexicographically by (x, y) and labels them
     O -> 0, then 1..10;
  2. stage constants by EC DOUBLING only (same stage order as W4/W5):
        a-stages: [8]G, [4]G, [2]G, [1]G      b-stages: [8]Q, [4]Q, [2]Q, [1]Q
     (G -> 2G -> 4G -> 8G and Q -> 2Q -> 4Q -> 8Q: 3 + 3 doublings);
  3. for every stage point C the translation table  x -> label(P_x + C), x = 0..10, by EC addition over the
     enumerated points;
  4. looks the block up in a synthesis library KEYED BY THAT PERMUTATION TABLE (lib/lib_ldirect_T5_by_table.json,
     sha256 pinned below; built offline by s0_build_lib.py from W4's verified W1a block cache).  The SPEC section 2
     completion on the never-populated labels 11..15 is the one stored with the library block (as in W1a);
  5. chooses ONE register assignment per circuit by a public function of the 8 stage tables:
        argmin over the 24 assignments of (total CZ, total CZ depth), ties broken by the assignment tuple
     (this is W4's rule; with the table-keyed library it reproduces W4's L-direct ops);
  6. assembles the dynamic circuit with the package/W4 stage template and emits OpenQASM 3.
It never computes or uses d = log_G(Q), never compares Q or [2^j]Q with any [k]G or with a list of multiples of G,
never calls scalar multiplication other than doubling, and opens no file other than the library.
Standard library only (no numpy, no other track's modules).
CLI: /Users/topamini/code/양자연구/.venv/bin/python -I compile_strict.py QX QY [out.qasm]
"""
import hashlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB_PATH = os.path.join(HERE, "lib", "lib_ldirect_T5_by_table.json")
LIB_SHA256 = "61dfe6e51cc11d72cf94dd37ae083b2bae7ea1125da2780a4b467e78f04a071c"
PHYS = [2, 3, 4, 16, 23]       # package T5 subgraph, local 0..4
CONTROL = 1                    # local control qubit (physical $3)
MA, MB = 4, 4
O = None                       # point at infinity

COUNTS = {"ec_add": 0, "ec_double": 0, "label_lookup": 0, "lib_lookup": 0}


# ------------------------------------------------------------------ hooks (identity by default; used by the A-trace)
def mkpt(x, y):
    return (x, y)


def public_point(P, role):
    """role is only a name ('G' or 'Q') for the instrumentation hook; the default returns the coordinates."""
    return mkpt(int(P[0]), int(P[1]))


# ------------------------------------------------------------------ curve arithmetic (public data only)
def enumerate_points(p, a, b):
    pts = [mkpt(x, y) for x in range(p) for y in range(p) if (y * y - (x * x * x + a * x + b)) % p == 0]
    pts.sort()
    points = [O] + pts                      # label -> point
    return points


def _add_core(p, a, P, R):
    if P is O:
        return R
    if R is O:
        return P
    x1, y1 = P
    x2, y2 = R
    if x1 == x2 and (y1 + y2) % p == 0:
        return O
    if x1 == x2 and y1 == y2:
        lam = (3 * x1 * x1 + a) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return mkpt(x3, (lam * (x1 - x3) - y1) % p)


def ec_add(p, a, P, R):
    COUNTS["ec_add"] += 1
    return _add_core(p, a, P, R)


def ec_double(p, a, P):
    COUNTS["ec_double"] += 1
    return _add_core(p, a, P, P)


def doubling_chain(p, a, P, m):
    """[2^(m-1)]P, ..., [2]P, [1]P by m-1 doublings."""
    chain = [P]
    for _ in range(m - 1):
        chain.append(ec_double(p, a, chain[-1]))
    return chain[::-1]


def label_of(labels, P):
    COUNTS["label_lookup"] += 1
    return labels[P]


def translation_table(p, a, points, labels, C):
    return [label_of(labels, ec_add(p, a, points[l], C)) for l in range(len(points))]


# ------------------------------------------------------------------ library (table-keyed)
_LIB = None


def load_library(path=LIB_PATH):
    global _LIB
    if _LIB is None:
        with open(path, "rb") as fh:
            raw = fh.read()
        sha = hashlib.sha256(raw).hexdigest()
        if sha != LIB_SHA256:
            raise RuntimeError(f"library sha256 mismatch: {sha}")
        _LIB = json.loads(raw.decode())
    return _LIB


def _ops(lst):
    out = []
    for o in lst:
        if o[0] == "rz":
            out.append(("rz", int(o[1]), float(o[2])))
        elif o[0] == "cz":
            out.append(("cz", int(o[1]), int(o[2])))
        elif o[0] in ("sx", "x"):
            out.append((o[0], int(o[1])))
        else:
            raise ValueError(o)
    return out


def table_key(table):
    return ",".join(str(t) for t in table)


# ------------------------------------------------------------------ circuit template (package / W4 pattern)
def H_ops(q):
    return [("rz", q, math.pi / 2), ("sx", q), ("rz", q, math.pi / 2)]


def assemble(blocks_a, blocks_b):
    ops = []
    for reg, blocks in (("ca", blocks_a), ("cb", blocks_b)):
        for i, blk in enumerate(blocks):
            ops += H_ops(CONTROL)
            ops += blk
            for t in range(i):
                ops.append(("if", (reg, t), [("rz", CONTROL, -math.pi / 2 ** (i - t))]))
            ops += H_ops(CONTROL)
            ops.append(("measure", CONTROL, (reg, i)))
            ops.append(("if", (reg, i), [("x", CONTROL)]))
    return ops


# ------------------------------------------------------------------ compiler
def compile_public(p, a, b, G, Q):
    """Returns dict(ops, register_qubits, stages=[...]).  'stages' holds the stage tables and block hashes for the
    referee-side verification; the b-stage tables encode Q, so they must never be placed in delivered files."""
    Gp = public_point(G, "G")
    Qp = public_point(Q, "Q")
    points = enumerate_points(p, a, b)
    labels = {P: i for i, P in enumerate(points)}
    for P in (Gp, Qp):
        x, y = P
        if (y * y - (x * x * x + a * x + b)) % p != 0:
            raise ValueError("input point is not on the curve")
    consts = doubling_chain(p, a, Gp, MA) + doubling_chain(p, a, Qp, MB)
    tables = [translation_table(p, a, points, labels, C) for C in consts]
    lib = load_library()
    ent = []
    for t in tables:
        COUNTS["lib_lookup"] += 1
        k = table_key(t)
        if k not in lib["entries"]:
            raise KeyError("no library block for translation table " + k)
        ent.append(lib["entries"][k])
    common = set(ent[0])
    for e in ent[1:]:
        common &= set(e)
    cands = []
    for akey in common:
        cost = (sum(e[akey]["cz"] for e in ent), sum(e[akey]["cz_depth"] for e in ent))
        cands.append((cost, tuple(int(q) for q in akey.split(",")), akey))
    cands.sort()
    cost, assign, akey = cands[0]
    stages = []
    blocks = []
    for s, (t, e) in enumerate(zip(tables, ent)):
        blk = e[akey]
        full_c1 = list(t) + list(blk["completion_c1"])          # SPEC section 2 completion (stored with the block)
        full_c0 = list(range(len(t))) + list(blk["completion_c0"])
        if sorted(full_c1) != list(range(16)) or sorted(full_c0) != list(range(16)):
            raise RuntimeError("completion does not give a permutation of the 16 register states")
        blocks.append(_ops(blk["ops"]))
        stages.append(dict(stage=("a%d" % s) if s < MA else ("b%d" % (s - MA)), table=list(t), full_table_c1=full_c1,
                           full_table_c0=full_c0, cz=blk["cz"], cz_depth=blk["cz_depth"], ops_sha256=blk["ops_sha256"]))
    ops = assemble(blocks[:MA], blocks[MA:])
    return dict(ops=ops, register_qubits=list(assign), assignment_cost=list(cost), stages=stages,
                library_sha256=LIB_SHA256, policy="L-direct", layout="T5", ma=MA, mb=MB)


# ------------------------------------------------------------------ OpenQASM 3 emission
def _f(x):
    return repr(float(x))


def emit_qasm3(ops, header_lines=()):
    out = ["OPENQASM 3.0;", 'include "stdgates.inc";']
    out += ["// " + h for h in header_lines]
    out += ["bit[4] ca;", "bit[4] cb;"]

    def em(o, ind=""):
        if o[0] == "rz":
            return [f"{ind}rz({_f(o[2])}) ${PHYS[o[1]]};"]
        if o[0] in ("sx", "x"):
            return [f"{ind}{o[0]} ${PHYS[o[1]]};"]
        if o[0] == "cz":
            return [f"{ind}cz ${PHYS[o[1]]}, ${PHYS[o[2]]};"]
        if o[0] == "measure":
            return [f"{ind}measure ${PHYS[o[1]]} -> {o[2][0]}[{o[2][1]}];"]
        if o[0] == "if":
            lines = [f"{ind}if ({o[1][0]}[{o[1][1]}] == true) {{"]
            for oo in o[2]:
                lines += em(oo, ind + "  ")
            return lines + [f"{ind}}}"]
        raise ValueError(o)
    for o in ops:
        out += em(o)
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    qx, qy = int(sys.argv[1]), int(sys.argv[2])
    res = compile_public(7, 2, 6, (1, 3), (qx, qy))
    txt = emit_qasm3(res["ops"], ["R6/W6b L-direct / T5 / (4,4); compiled from public (curve, G, Q) only"])
    if len(sys.argv) > 3:
        open(sys.argv[3], "w").write(txt)
    print("register assignment", res["register_qubits"], "cost", res["assignment_cost"], "counts", COUNTS)
