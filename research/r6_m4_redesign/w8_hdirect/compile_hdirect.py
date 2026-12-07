"""compile_hdirect.py -- R6 / W8 coordinate-only, permutation-table-keyed public compiler for the campaign-v4
primary design H-direct / T5 / (4,4)  (MILESTONE_H decision H-D1, criterion H1).

INPUTS (the only ones): the public curve y^2 = x^3 + a x + b over F_p (p, a, b), the public base point G and the
public point Q, all as coordinates.  Nothing else about the key is passed in or computed.

What it does:
  1. enumerates the curve points from the equation, sorts them lexicographically by (x, y), labels O -> 0, then 1..10;
  2. stage constants by EC DOUBLING only (stage order of W4/W5):
        a-stages: [8]G, [4]G, [2]G, [1]G        b-stages: [8]Q, [4]Q, [2]Q, [1]Q      (3 + 3 doublings);
  3. for every stage point C the translation table  x -> label(P_x + C), x = 0..10 (EC addition over the
     enumerated points; 8 x 11 = 88 additions);
  4. reachable register domains of the a-stages (SPEC section 8) from the a-stage TABLES only:
        D_0 = {label(O)},  D_{s+1} = D_s  union  t_s(D_s)
     (the register support before a-stage s; depends on G only, never on Q);
  5. library lookup KEYED BY (table, domain, placement) in lib/lib_hdirect_T5_by_table.json (sha256 pinned below;
     built offline by s0_build_lib.py from W4's verified W1a cache and W1c's R-variant blocks):
        a-stage s : the block exact on D_s  (key (t_s, 'D_s', placement)) if the library has one for that
                    placement, otherwise the full-domain block (t_s, 'full', placement)     [W4's rule]
        b-stage   : the full-domain block (t, 'full', placement)  (b-stages see the whole group, SPEC section 8)
  6. ONE register placement per circuit, a public function of the stage tables:
        rule 'a-only' (DEFAULT): argmin over the placements of (sum CZ, sum CZ depth) of the 4 a-stage blocks, ties
                    broken by the placement tuple.  Depends on the a-stage tables (i.e. on G) only, so no quantity
                    derived from Q is ever combined with one derived from G.
        rule 'total' (W4 / W6b rule, for comparison only): argmin of (total CZ, total CZ depth) over all 8 blocks.
     For this curve both rules select the same placement for every Q (shown in s1_compile_deliver.py).
  7. assembles the dynamic circuit with the package / W4 stage template and emits OpenQASM 3.
It never computes or uses d = log_G(Q), never compares Q, [2^j]Q or their tables with anything derived from G,
never calls scalar multiplication other than doubling, never names multiples of G, and opens no file other than
the library.  Standard library only (no numpy, no other track's modules).
CLI: /Users/topamini/code/양자연구/.venv/bin/python -I compile_hdirect.py QX QY [out.qasm]
"""
import hashlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB_PATH = os.path.join(HERE, "lib", "lib_hdirect_T5_by_table.json")
LIB_SHA256 = "0b67e786543747f25f43b86ca943d74587df5860f6bf220a226db80a925687ae"
PHYS = [2, 3, 4, 16, 23]       # package T5 subgraph, local 0..4
CONTROL = 1                    # local control qubit (physical $3)
MA, MB = 4, 4
O = None                       # point at infinity
FULL = "full"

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
    return [O] + pts                         # label -> point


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


def reachable_domains(tables_a, origin):
    """Register support before each a-stage: D_0 = {origin}, D_{s+1} = D_s | t_s(D_s).  Input: a-stage tables only."""
    doms = []
    cur = [origin]
    for t in tables_a:
        doms.append(sorted(cur))
        cur = sorted(set(cur) | {t[x] for x in cur})
    return doms, sorted(cur)


# ------------------------------------------------------------------ library (table-keyed)
_LIB = None


def load_library(path=LIB_PATH):
    global _LIB
    if _LIB is None:
        with open(path, "rb") as fh:
            raw = fh.read()
        sha = hashlib.sha256(raw).hexdigest()
        if sha != LIB_SHA256:
            raise RuntimeError("library sha256 mismatch: " + sha)
        _LIB = json.loads(raw.decode())
    return _LIB


def table_key(table):
    return ",".join(str(t) for t in table)


def domain_key(dom):
    return ",".join(str(x) for x in dom)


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


def lookup_a(lib, table, dom):
    """placement -> (domain key used, entry) for an a-stage: domain-exact block preferred, else the full block."""
    COUNTS["lib_lookup"] += 1
    tk = table_key(table)
    if tk not in lib["entries"]:
        raise KeyError("no library blocks for translation table " + tk)
    slot = lib["entries"][tk]
    dk = domain_key(dom)
    out = {}
    if FULL in slot:
        for pk, e in slot[FULL].items():
            out[pk] = (FULL, e)
    if dk in slot:
        for pk, e in slot[dk].items():
            out[pk] = (dk, e)
    return out


def lookup_b(lib, table):
    COUNTS["lib_lookup"] += 1
    tk = table_key(table)
    if tk not in lib["entries"] or FULL not in lib["entries"][tk]:
        raise KeyError("no full-domain library blocks for translation table " + tk)
    return {pk: (FULL, e) for pk, e in lib["entries"][tk][FULL].items()}


def choose_placement(entries, rule="a-only"):
    """Public function of the stage tables (through the library entries they key).  rule 'a-only' receives the
    4 a-stage entries only; rule 'total' (comparison) receives all 8."""
    if rule not in ("a-only", "total"):
        raise ValueError(rule)
    common = None
    for e in entries:
        common = set(e) if common is None else common & set(e)
    cands = []
    for pk in sorted(common):
        cost = (sum(e[pk][1]["cz"] for e in entries), sum(e[pk][1]["cz_depth"] for e in entries))
        cands.append((cost, tuple(int(q) for q in pk.split(",")), pk))
    cands.sort()
    return cands[0]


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
def compile_public(p, a, b, G, Q, placement_rule="a-only"):
    """Returns dict(ops, register_qubits, stages=[...]).  'stages' holds stage tables / domain keys / block hashes for
    the referee-side verification; the b-stage tables encode Q, so they must never be placed in delivered files."""
    Gp = public_point(G, "G")
    Qp = public_point(Q, "Q")
    points = enumerate_points(p, a, b)
    labels = {P: i for i, P in enumerate(points)}
    for P in (Gp, Qp):
        x, y = P
        if (y * y - (x * x * x + a * x + b)) % p != 0:
            raise ValueError("input point is not on the curve")
    consts_a = doubling_chain(p, a, Gp, MA)
    consts_b = doubling_chain(p, a, Qp, MB)
    tables_a = [translation_table(p, a, points, labels, C) for C in consts_a]
    tables_b = [translation_table(p, a, points, labels, C) for C in consts_b]
    doms, final_support = reachable_domains(tables_a, labels[O])
    lib = load_library()
    ent_a = [lookup_a(lib, t, D) for t, D in zip(tables_a, doms)]
    ent_b = [lookup_b(lib, t) for t in tables_b]
    if placement_rule == "a-only":
        cost, assign, pk = choose_placement(ent_a, "a-only")
    else:
        cost, assign, pk = choose_placement(ent_a + ent_b, placement_rule)
    for e in ent_b:
        if pk not in e:
            raise KeyError("no b-stage block for the chosen placement " + pk)
    stages, blocks = [], []
    for s, (t, e) in enumerate(zip(tables_a + tables_b, ent_a + ent_b)):
        dk, blk = e[pk]
        if dk == FULL:
            full_c1 = list(t) + list(blk["completion_c1"])          # SPEC section 2 completion (stored with block)
            full_c0 = list(range(len(t))) + list(blk["completion_c0"])
            if sorted(full_c1) != list(range(16)) or sorted(full_c0) != list(range(16)):
                raise RuntimeError("completion does not give a permutation of the 16 register states")
        blocks.append(_ops(blk["ops"]))
        stages.append(dict(stage=("a%d" % s) if s < MA else ("b%d" % (s - MA)), table=list(t), domain=dk,
                           cz=blk["cz"], cz_depth=blk["cz_depth"], ops_sha256=blk["ops_sha256"]))
    ops = assemble(blocks[:MA], blocks[MA:])
    return dict(ops=ops, register_qubits=list(assign), placement_cost=list(cost), placement_rule=placement_rule,
                stages=stages, final_a_support=list(final_support), library_sha256=LIB_SHA256, policy="H-direct",
                layout="T5", ma=MA, mb=MB)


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


HEADER = ["R6 campaign v4 circuit: H-direct / T5 / (4,4) dynamic circuit, record ca[0..3] cb[0..3]",
          "physical qubits $2,$3,$4,$16,$23 (control $3); native gates rz sx x cz"]

if __name__ == "__main__":
    qx, qy = int(sys.argv[1]), int(sys.argv[2])
    res = compile_public(7, 2, 6, (1, 3), (qx, qy))
    txt = emit_qasm3(res["ops"], HEADER)
    if len(sys.argv) > 3:
        with open(sys.argv[3], "w") as fh:
            fh.write(txt)
    print("placement", res["register_qubits"], "cost(a-stages)", res["placement_cost"], "counts", COUNTS)
