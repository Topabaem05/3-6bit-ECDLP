"""faults.py -- fault injection for the ISA audit tests (simulation only).

ISA-level edits work on the parsed ISA program (isa_audit.Program, physical qubits) and are re-emitted as
OpenQASM 3 (isa_audit.emit_qasm3; its exactness is checked in t0 / t1).  Compile-level faults go through the pinned
W8 compiler functions (read-only) and are then transpiled exactly like the delivered circuits.
Every generator returns (program_or_ops, applied: bool, note).
"""
from __future__ import annotations

import copy
import math

import isa_audit as A

DIAG = {"rz", "z", "s", "sdg", "t", "tdg", "p", "id"}


# ============================================================================================== ISA program helpers
def measurements(prog):
    return [(i, o) for i, o in enumerate(prog.ops) if o[0] == "m"]


def reset_ifs(prog):
    """{measurement number k: index of the conditional-reset if-op that follows measurement k}."""
    out = {}
    ms = measurements(prog)
    for k, (i, m) in enumerate(ms):
        for j in range(i + 1, len(prog.ops)):
            o = prog.ops[j]
            if o[0] == "m":
                break
            if o[0] == "if" and o[1][0] == "bit" and (o[1][1], o[1][2]) == m[2] and o[1][3] == 1 \
                    and not all(g[0] == "g" and g[1] in DIAG for g in o[2]):
                out[k] = j
                break
    return out


def phase_ifs(prog):
    """Indices of phase-correction if-ops (block = diagonal gates only)."""
    return [i for i, o in enumerate(prog.ops)
            if o[0] == "if" and o[2] and all(g[0] == "g" and g[1] in DIAG for g in o[2]) and not o[3]]


def _copy(prog):
    return A.Program(copy.deepcopy(prog.ops), list(prog.cregs))


def drop_reset(prog, k):
    p = _copy(prog)
    r = reset_ifs(p)
    if k not in r:
        return p, False, "no reset"
    del p.ops[r[k]]
    return p, True, f"drop conditional reset after measurement {k}"


def _measured_before(prog, idx):
    return [o[2] for o in prog.ops[:idx] if o[0] == "m"]


def phase_fault(prog, j, mode, control_phys):
    """mode: sign | drop | double | wrongbit | wrongreg | wrongqubit."""
    p = _copy(prog)
    ids = phase_ifs(p)
    if j >= len(ids):
        return p, False, "no such correction"
    i = ids[j]
    o = p.ops[i]
    cond, blk = o[1], o[2]
    if mode == "drop":
        del p.ops[i]
        return p, True, "drop"
    if mode in ("sign", "double"):
        f = -1.0 if mode == "sign" else 2.0
        nb = [("g", g[1], tuple(f * x for x in g[2]), g[3]) if g[1] in ("rz", "p") else g for g in blk]
        if nb == blk:
            return p, False, "no angle"
        p.ops[i] = ("if", cond, nb, None)
        return p, True, mode
    if mode == "wrongbit":
        if cond[0] != "bit":
            return p, False, "register condition"
        reg, t = cond[1], cond[2]
        before = [b for b in _measured_before(p, i) if b[0] == reg and b[1] != t]
        if not before:
            return p, False, "no other measured bit of the register"
        alt = sorted(before, key=lambda b: (abs(b[1] - t), b[1]))[0]
        p.ops[i] = ("if", ("bit", alt[0], alt[1], cond[3]), blk, None)
        return p, True, "wrongbit"
    if mode == "wrongreg":
        if cond[0] != "bit":
            return p, False, "register condition"
        other = {"ca": "cb", "cb": "ca"}[cond[1]]
        if (other, cond[2]) not in _measured_before(p, i):
            return p, False, "other register bit not yet measured"
        p.ops[i] = ("if", ("bit", other, cond[2], cond[3]), blk, None)
        return p, True, "wrongreg"
    if mode == "wrongqubit":
        return p, False, "not used"
    raise ValueError(mode)


def clbit_perm(prog, perm):
    """Consistent relabelling of record bits everywhere (measure targets and conditions): (reg, idx) -> (reg, idx)."""
    p = _copy(prog)

    def mp(ops):
        out = []
        for o in ops:
            if o[0] == "m":
                out.append(("m", o[1], perm.get(o[2], o[2])))
            elif o[0] == "if":
                c = o[1]
                if c[0] == "bit":
                    nb = perm.get((c[1], c[2]), (c[1], c[2]))
                    c = ("bit", nb[0], nb[1], c[3])
                out.append(("if", c, mp(o[2]), mp(o[3]) if o[3] else None))
            else:
                out.append(o)
        return out
    p.ops = mp(p.ops)
    return p, True, "clbit relabel"


def meas_swap(prog, k1, k2):
    """Swap the record targets of measurements k1 and k2 only (conditions unchanged)."""
    p = _copy(prog)
    ms = measurements(p)
    (i1, m1), (i2, m2) = ms[k1], ms[k2]
    p.ops[i1] = ("m", m1[1], m2[2])
    p.ops[i2] = ("m", m2[1], m1[2])
    return p, True, "measurement target swap"


def reg_swap(prog, ma=4):
    perm = {("ca", i): ("cb", i) for i in range(ma)}
    perm.update({("cb", i): ("ca", i) for i in range(ma)})
    return clbit_perm(prog, perm)


def drop_cz(prog, j):
    p = _copy(prog)
    n = -1
    for i, o in enumerate(p.ops):
        if o[0] == "g" and o[1] == "cz":
            n += 1
            if n == j:
                del p.ops[i]
                return p, True, "drop CZ"
    return p, False, "no such CZ"


def insert_x_before_measure(prog, k, control_phys):
    """CAL pattern error: an extra X on the control just before measurement k (flips pattern bit k)."""
    p = _copy(prog)
    i, _ = measurements(p)[k]
    p.ops.insert(i, ("g", "x", (), (control_phys,)))
    return p, True, "extra x before measurement"


def x_on_register(prog, local_q, placement, before_measure=4):
    """Stray X on one register qubit just before measurement `before_measure` (a dangerous logical change)."""
    p = _copy(prog)
    i, _ = measurements(p)[before_measure]
    p.ops.insert(i, ("g", "x", (), (placement[local_q],)))
    return p, True, "stray x on register"


# ============================================================================================== benign ISA edits
def benign(prog, kind, placement, rng):
    """Identity edits (exact same instrument and CZ skeleton): returns (program, applied, note)."""
    p = _copy(prog)
    ctrl = placement[1]
    top_g = [i for i, o in enumerate(p.ops) if o[0] == "g" and len(o[3]) == 1]
    rz_i = [i for i, o in enumerate(p.ops) if o[0] == "g" and o[1] == "rz"]
    x_i = [i for i, o in enumerate(p.ops) if o[0] == "g" and o[1] == "x"]
    if kind == "x_pair":
        for _ in range(5):
            i = int(rng.choice(top_g))
            q = p.ops[i][3][0]
            p.ops[i + 1:i + 1] = [("g", "x", (), (q,)), ("g", "x", (), (q,))]
        return p, True, "5 x;x pairs inserted"
    if kind == "sx4":
        i = int(rng.choice(top_g))
        q = p.ops[i][3][0]
        p.ops[i + 1:i + 1] = [("g", "sx", (), (q,))] * 4
        return p, True, "sx^4 inserted"
    if kind in ("rz_split", "rz_plus_4pi", "rz_plus_2pi") and not rz_i:
        return p, False, "no rz"
    if kind == "rz_split":
        for i in sorted(rng.choice(rz_i, size=min(10, len(rz_i)), replace=False).tolist(), reverse=True):
            g = p.ops[i]
            p.ops[i:i + 1] = [("g", "rz", (g[2][0] / 2,), g[3]), ("g", "rz", (g[2][0] / 2,), g[3])]
        return p, True, "10 rz split in two halves"
    if kind == "rz_plus_4pi":
        for i in rz_i:
            g = p.ops[i]
            p.ops[i] = ("g", "rz", (g[2][0] + 4 * math.pi,), g[3])
        return p, True, "all rz + 4 pi"
    if kind == "rz_plus_2pi":
        for i in rz_i[::3]:
            g = p.ops[i]
            p.ops[i] = ("g", "rz", (g[2][0] + 2 * math.pi,), g[3])
        return p, True, "every third rz + 2 pi (global phase -1)"
    if kind == "rz0":
        for _ in range(5):
            i = int(rng.choice(top_g))
            p.ops.insert(i, ("g", "rz", (0.0,), (ctrl,)))
        return p, True, "rz(0) inserted"
    if kind == "id":
        for _ in range(5):
            i = int(rng.choice(top_g))
            p.ops.insert(i, ("g", "id", (), (ctrl,)))
        return p, True, "id inserted"
    if kind == "x_to_sx2":
        if not x_i:
            return p, False, "no x"
        for i in sorted(x_i[:10], reverse=True):
            g = p.ops[i]
            p.ops[i:i + 1] = [("g", "sx", (), g[3]), ("g", "sx", (), g[3])]
        return p, True, "x -> sx sx (10)"
    if kind == "barrier":
        for _ in range(5):
            i = int(rng.integers(0, len(p.ops)))
            p.ops.insert(i, ("barrier", tuple(placement)))
        return p, True, "barriers inserted"
    if kind == "delay":
        for _ in range(5):
            i = int(rng.integers(0, len(p.ops)))
            p.ops.insert(i, ("delay", (ctrl,), "160dt"))
        p.ops.insert(0, ("delay", tuple(placement), "1000dt"))
        return p, True, "delays inserted"
    if kind == "creg_order":
        p.cregs = list(reversed(p.cregs))
        return p, True, "cb declared before ca"
    if kind == "cz_pair":
        czs = [i for i, o in enumerate(p.ops) if o[0] == "g" and o[1] == "cz"]
        if not czs:
            return p, False, "no cz"
        i = int(rng.choice(czs))
        g = p.ops[i]
        p.ops[i + 1:i + 1] = [g, g]
        return p, True, "cz;cz identity pair inserted (law-benign, changes the CZ count)"
    raise ValueError(kind)


BENIGN_IN_PROTOCOL = ["x_pair", "sx4", "rz_split", "rz_plus_4pi", "rz_plus_2pi", "rz0", "id", "x_to_sx2", "barrier",
                      "delay", "creg_order"]
BENIGN_OUT_OF_PROTOCOL = ["cz_pair"]


# ============================================================================================== compile-level faults
def scalar(CH, m, C):
    R = C
    for _ in range(m - 1):
        R = CH.ec_add(7, 2, R, C)
    return R


def build_ops(CH, consts_a, consts_b, placement_choice=0, mixed=None):
    """A (possibly buggy) compile with the W8 compiler functions.  placement_choice: rank of the a-only placement
    (0 = the compiler's choice); mixed = (stage s, rank) takes stage s's block from another placement rank."""
    p, a, b = 7, 2, 6
    points = CH.enumerate_points(p, a, b)
    labels = {P: i for i, P in enumerate(points)}
    tables_a = [CH.translation_table(p, a, points, labels, C) for C in consts_a]
    tables_b = [CH.translation_table(p, a, points, labels, C) for C in consts_b]
    doms, _ = CH.reachable_domains(tables_a, labels[CH.O])
    lib = CH.load_library()
    ent_a = [CH.lookup_a(lib, t, D) for t, D in zip(tables_a, doms)]
    ent_b = [CH.lookup_b(lib, t) for t in tables_b]
    ranked = ranked_placements(ent_a, ent_b)
    if placement_choice >= len(ranked):
        raise KeyError("no such placement rank")
    pk = ranked[placement_choice]
    blocks = []
    for s, e in enumerate(ent_a + ent_b):
        key = pk
        if mixed is not None and mixed[0] == s:
            alt = ranked[mixed[1]]
            if alt not in e:
                raise KeyError("no block for the mixed placement")
            key = alt
        blocks.append(CH._ops(e[key][1]["ops"]))
    return CH.assemble(blocks[:4], blocks[4:]), pk


def ranked_placements(ent_a, ent_b):
    """Placements available for all 8 stages, ordered like the a-only rule (cost of the 4 a-stage blocks)."""
    common = None
    for e in ent_a + ent_b:
        common = set(e) if common is None else common & set(e)
    cands = []
    for pk in sorted(common):
        cost = (sum(e[pk][1]["cz"] for e in ent_a), sum(e[pk][1]["cz_depth"] for e in ent_a))
        cands.append((cost, tuple(int(q) for q in pk.split(",")), pk))
    cands.sort()
    return [c[2] for c in cands]


def consts(CH, G, Q):
    return CH.doubling_chain(7, 2, CH.mkpt(*G), 4), CH.doubling_chain(7, 2, CH.mkpt(*Q), 4)


def stage_const_ops(CH, G, Q, s, m):
    ca, cb = (list(x) for x in consts(CH, G, Q))
    if s < 4:
        ca[s] = scalar(CH, m, ca[s])
    else:
        cb[s - 4] = scalar(CH, m, cb[s - 4])
    return build_ops(CH, ca, cb)[0]


def gq_swap_ops(CH, G, Q):
    return CH.compile_public(7, 2, 6, Q, G)["ops"]


def regplace_ops(CH, G, Q, rank=1, mixed_stage=None):
    ca, cb = consts(CH, G, Q)
    if mixed_stage is None:
        return build_ops(CH, ca, cb, placement_choice=rank)[0]
    return build_ops(CH, ca, cb, placement_choice=0, mixed=(mixed_stage, rank))[0]


def kf_variant_ops(KB, CH, kind, G=None, Q_other=None):
    """KF variants: kf0 (no kick), kfsym (kick in both registers), kick3 (phi_b = 3/32), realb (b-stage 0 block of a
    real key circuit instead of the timing-matched identity block)."""
    if kind == "kf0":
        return KB.build_kf(0.0, 0.0)[0]
    if kind == "kfsym":
        return KB.build_kf(1 / 32, 1 / 32)[0]
    if kind == "kick3":
        return KB.build_kf(0.0, 3 / 32)[0]
    if kind == "realb":
        ops, blocks = KB.build_kf()
        tgt = CH.compile_public(7, 2, 6, G, Q_other)
        # rebuild with the real b0 block of another circuit (its first b-stage block)
        stg = tgt["ops"]
        cut = _blocks_of(stg)
        blocks = list(blocks)
        blocks[4] = cut[4]
        return CH.assemble(blocks[:4], blocks[4:])
    raise ValueError(kind)


def _blocks_of(ops):
    """Split template ops into the 8 oracle blocks (between the H on the control and the corrections)."""
    H3 = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2)]
    blocks, i = [], 0
    n = len(ops)
    while i < n and len(blocks) < 8:
        if ops[i:i + 3] == H3:
            j = i + 3
            blk = []
            while j < n and ops[j][0] not in ("if",) and ops[j:j + 3] != H3:
                blk.append(ops[j])
                j += 1
            blocks.append(blk)
            # skip corrections, H, measure, reset
            while j < n and ops[j][0] != "measure":
                j += 1
            i = j + 2
        else:
            i += 1
    return blocks
