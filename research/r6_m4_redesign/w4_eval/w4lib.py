"""w4lib.py -- R6/W4: block libraries, d-agnostic circuit assembly, exact verification, noise settings, QASM3 I/O.

Conventions (SPEC sections 0-3, R1-verified):
  * local qubits 0..4, little-endian (basis index bit q = qubit q); ops tuples as in r1lib/dmsim:
    ('rz', q, th) ('sx', q) ('x', q) ('cz', a, b) ('measure', q, (reg, i)) ('if', (reg, i), [ops]).
  * record bit: ca[i] -> bit i, cb[i] -> bit 4+i (always, for every (m_a, m_b)).
  * stage template (package QASM pattern): H(ctrl) = rz(pi/2) sx rz(pi/2); controlled-translation block;
    for every earlier bit t of the SAME register: if (reg[t]) rz(-pi/2^(i-t)) ctrl; H(ctrl); measure ctrl -> reg[i];
    if (reg[i]) x ctrl  (conditional reset).
  * a-register constants [2^(m_a-1-s)]G, b-register constants [2^(m_b-1-s)]Q, obtained by EC doubling of the PUBLIC
    points G and Q.  The compiler functions below receive Q as a point and never see d.  The key d appears only in the
    evaluation harness (to form the public input Q = [d]G and to compare with the ideal distribution).

Block sources (read-only imports of other tracks):
  W1a (L-direct, full domain): every lowered candidate of w1a_direct (cand/*.json) via its own s4_assemble.collect(),
                               best per (constant, layout, register assignment), inverses materialised exactly as W1a does.
  W1b (L-conj, full domain):   w1b_conj/blocks/lconj_{layout}_C{k}.json (one assignment per layout).
  W1c (R-variant a-stages):    w1c_reachable/blocks/R_ma{m}_a{k}_{layout}_rq{....}.json (SPEC section 8, domain-exact).
  W1b L-merged (structure-exposing, lower bound only): w1b_conj/blocks/lmerged_{layout}_m{ma}{mb}_d{d}.json.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sys
from functools import lru_cache

import numpy as np

ROOT = "/Users/topamini/code/양자연구/research"
R6 = os.path.join(ROOT, "r6_m4_redesign")
HERE = os.path.join(R6, "w4_eval")
for p in (os.path.join(ROOT, "r1_qasm_audit"), os.path.join(R6, "w2_decoder")):
    if p not in sys.path:
        sys.path.insert(0, p)
import r1lib as L  # noqa: E402
import dmsim  # noqa: E402
import decoder as D  # noqa: E402

PY = "/Users/topamini/code/양자연구/.venv/bin/python"
G = (1, 3)
R_ORDER = 11
CONFIGS = [(2, 2), (2, 3), (3, 2), (3, 3), (3, 4), (4, 3), (4, 4)]
FOCUS = [(3, 3), (3, 4), (4, 3), (4, 4)]
LAYOUTS = {
    "T5": {"edges": [(0, 1), (1, 2), (1, 3), (3, 4)], "control": 1, "reg_pos": [0, 2, 3, 4], "phys": [2, 3, 4, 16, 23]},
    "path5": {"edges": [(0, 1), (1, 2), (2, 3), (3, 4)], "control": 2, "reg_pos": [0, 1, 3, 4], "phys": [0, 1, 2, 3, 4]},
}
for _l in LAYOUTS.values():
    _l["edgeset"] = {tuple(sorted(e)) for e in _l["edges"]}
NATIVE = {"rz", "sx", "x", "cz"}

# ------------------------------------------------------------------ noise settings (SPEC sections 6 and 8; ASSUMPTIONS)
_KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
SETTINGS = {
    "K-median": dict(_KM),
    "K-layered": dict(_KM, e2=3.35e-3),
    "K-good": dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6),
    "K-slow": dict(_KM, t_meas=1.6e-6, t_ff=2.0e-6),
    "K-mcm3": dict(_KM, e_ro=3e-2),
    "K-mcm5": dict(_KM, e_ro=5e-2),
}
SETTING_ORDER = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5"]


def noise_of(setting, **override):
    s = dict(SETTINGS[setting])
    s.update(override)
    return dmsim.Noise(e1=s["e1"], e2=s["e2"], e_ro=s["e_ro"], T1=s["T1"], T2=s["T2"], t1q=s["t1q"], t2q=s["t2q"],
                       t_meas=s["t_meas"], t_ff=s["t_ff"])


# ------------------------------------------------------------------ curve helpers (public data only)
def ec_add(P, Q):
    return L.ec_add(P, Q)


def ec_mul(k, P):
    return L.ec_mul(k, P)


LABEL = dict(L.LABEL_OF)
POINT = dict(L.POINT_OF)


def pt(p):
    return None if p is None else (int(p[0]), int(p[1]))


def pi_table(C):
    """pi_C on lexicographic labels 0..10."""
    return [LABEL[ec_add(POINT[l], C)] for l in range(11)]


def stage_constants(Q, ma, mb):
    """Public stage constants from G and Q by doubling (no d)."""
    def dbl_chain(P, m):
        pts = [P]
        for _ in range(m - 1):
            pts.append(ec_add(pts[-1], pts[-1]))
        return pts[::-1]  # [2^(m-1)]P, ..., [2]P, [1]P
    return dbl_chain(G, ma), dbl_chain(Q, mb)


def point_name_G(P):
    """Name of a G-multiple for reports only (enumeration of the 11-element group; not used for compilation)."""
    for k in range(1, 11):
        if ec_mul(k, G) == P:
            return k
    raise ValueError(P)


# ------------------------------------------------------------------ ops utilities
def cz_count(ops):
    n = 0
    for o in ops:
        if o[0] == "cz":
            n += 1
        elif o[0] == "if":
            n += cz_count(o[2])
    return n


def cz_depth(ops, nq=5):
    lvl = [0] * nq
    for o in ops:
        if o[0] == "cz":
            m = max(lvl[o[1]], lvl[o[2]]) + 1
            lvl[o[1]] = lvl[o[2]] = m
    return max(lvl)


def n1q(ops):
    n = 0
    for o in ops:
        if o[0] in ("sx", "x"):
            n += 1
        elif o[0] == "if":
            n += n1q(o[2])
    return n


def to_ops(lst):
    out = []
    for o in lst:
        if o[0] == "rz":
            out.append(("rz", int(o[1]), float(o[2])))
        elif o[0] == "cz":
            out.append(("cz", int(o[1]), int(o[2])))
        elif o[0] in ("sx", "x"):
            out.append((o[0], int(o[1])))
        elif o[0] == "measure":
            out.append(("measure", int(o[1]), (o[2][0], int(o[2][1]))))
        elif o[0] == "if":
            out.append(("if", (o[1][0], int(o[1][1])), to_ops(o[2])))
        else:
            raise ValueError(o)
    return out


def ops_jsonable(ops):
    out = []
    for o in ops:
        if o[0] == "if":
            out.append(["if", [o[1][0], o[1][1]], ops_jsonable(o[2])])
        elif o[0] == "measure":
            out.append(["measure", o[1], [o[2][0], o[2][1]]])
        else:
            out.append(list(o))
    return out


_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=complex)
_X = np.array([[0, 1], [1, 0]], dtype=complex)


def unitary_indep(ops, n=5):
    """Block unitary built WITHOUT r1lib (independent code path; little-endian: basis bit q = qubit q)."""
    U = np.eye(1 << n, dtype=complex).reshape([2] * n + [1 << n])
    for o in ops:
        if o[0] == "cz":
            a, b = n - 1 - o[1], n - 1 - o[2]
            idx = [slice(None)] * (n + 1)
            idx[a] = 1
            idx[b] = 1
            U[tuple(idx)] *= -1
            continue
        if o[0] == "rz":
            M = np.diag([np.exp(-0.5j * o[2]), np.exp(0.5j * o[2])])
        elif o[0] == "sx":
            M = _SX
        elif o[0] == "x":
            M = _X
        else:
            raise ValueError(o)
        ax = n - 1 - o[1]
        U = np.moveaxis(np.tensordot(M, U, axes=([1], [ax])), 0, ax)
    return U.reshape(1 << n, 1 << n)


def unitary(ops):
    return unitary_indep(ops)


# ------------------------------------------------------------------ exact block verification (independent of producers)
def sidx(c, f, control, rq):
    return (c << control) | sum(((f >> j) & 1) << rq[j] for j in range(4))


def verify_block(blk, tol=1e-9):
    """SPEC section 2 (full domain) or section 8 (blk['domain'] given: only domain columns constrained).
    Checks: native gates, cz on layout edges, qubit range, one global phase on all constrained columns,
    for full-domain blocks: labels >= 11 stay among themselves (permutation, same c), same global phase."""
    lay = LAYOUTS[blk["layout"]]
    ops = blk["ops"]
    control = blk["control"]
    rq = blk["register_qubits"]
    assert control == lay["control"], (control, blk["layout"])
    assert sorted(rq + [control]) == [0, 1, 2, 3, 4]
    for o in ops:
        if o[0] not in NATIVE:
            return dict(ok=False, why=f"non-native {o}")
        if o[0] == "cz" and tuple(sorted((o[1], o[2]))) not in lay["edgeset"]:
            return dict(ok=False, why=f"off-edge {o}")
    U = unitary(ops)
    C = pt(blk["constant"]["point"])
    pi = pi_table(C)
    fin, fout = blk["frame_in"], blk["frame_out"]
    finv_out = {lab: f for f, lab in enumerate(fout)}
    dom = blk.get("domain")
    cols = []
    for c in (0, 1):
        for f in range(16):
            lab = fin[f]
            if lab > 10:
                continue
            if dom is not None and lab not in dom:
                continue
            tgt = pi[lab] if c else lab
            cols.append((sidx(c, f, control, rq), sidx(c, finv_out[tgt], control, rq)))
    i0, o0 = cols[0]
    ph = U[o0, i0] / abs(U[o0, i0])
    dev = 0.0
    for i, o in cols:
        e = np.zeros(32, complex)
        e[o] = ph
        dev = max(dev, float(np.abs(U[:, i] - e).max()))
    if dom is None:  # unused labels: permutation among themselves, same c, same phase
        unused_out = {sidx(c, f, control, rq) for c in (0, 1) for f in range(16) if fout[f] > 10}
        for c in (0, 1):
            for f in range(16):
                if fin[f] <= 10:
                    continue
                col = U[:, sidx(c, f, control, rq)]
                o = int(np.argmax(np.abs(col)))
                e = np.zeros(32, complex)
                e[o] = ph
                dev_u = float(np.abs(col - e).max())
                ok_u = (o in unused_out) and (((o >> control) & 1) == c)
                if not ok_u:
                    dev_u = max(dev_u, 1.0)
                dev = max(dev, dev_u)
    dU = float(np.abs(U - L.unitary_of(ops)).max())  # cross-check of the two unitary builders (W4 numpy vs R1 r1lib)
    return dict(ok=dev < tol, max_abs_dev=dev, n_constrained_cols=len(cols), cz=cz_count(ops), cz_depth=cz_depth(ops),
                domain=dom, unitary_builder_diff=dU)


# ------------------------------------------------------------------ block libraries
def _blk(ops, C, layout, rq, policy, source, frame_in=None, frame_out=None, domain=None, extra=None):
    b = dict(ops=ops, constant={"point": list(C)}, layout=layout, control=LAYOUTS[layout]["control"],
             register_qubits=list(rq), frame_in=frame_in or list(range(16)), frame_out=frame_out or list(range(16)),
             policy=policy, source=source, cz=cz_count(ops), cz_depth=cz_depth(ops))
    if domain is not None:
        b["domain"] = list(domain)
    if extra:
        b.update(extra)
    return b


LIB_W1A_CACHE = os.path.join(HERE, "out", "lib_w1a_cache.json")


@lru_cache(maxsize=None)
def lib_w1a():
    """(layout, point, assign) -> best W1a L-direct block (full domain).  Reuses W1a's own collect()/inverse logic.
    Cached in out/lib_w1a_cache.json (delete it to rebuild from W1a's candidate files)."""
    if os.path.exists(LIB_W1A_CACHE):
        raw = json.load(open(LIB_W1A_CACHE))
        out = {}
        for b in raw:
            b["ops"] = to_ops(b["ops"])
            out[(b["layout"], pt(b["constant"]["point"]), tuple(b["register_qubits"]))] = b
        return out
    out = _build_lib_w1a()
    os.makedirs(os.path.dirname(LIB_W1A_CACHE), exist_ok=True)
    dumpj([dict(b, ops=ops_jsonable(b["ops"])) for b in out.values()], LIB_W1A_CACHE)
    return out


def _build_lib_w1a():
    sys.path.insert(0, os.path.join(R6, "w1a_direct"))
    import s4_assemble as S  # noqa: E402  (W1a module; read-only import)
    rows = S.collect()
    best = {}
    for r in rows:
        ops = S.to_ops(r["ops"])
        a = tuple(r["assign"])
        c = (S.cz_count(ops), S.cz_depth(ops))
        for kk, inv in ((r["k"], False), (11 - r["k"], True)):
            key = (kk, r["layout"], a)
            if key not in best or c < best[key][0]:
                best[key] = (c, r, inv)
    out = {}
    for (k, layout, a), (c, r, inv) in best.items():
        ops = S.to_ops(r["ops"])
        if inv:
            ops = S.inverse_ops(ops)
        ops = S.simplify_1q(ops)  # as W1a's emit(): 1q runs re-optimised, CZs untouched
        C = ec_mul(k, G)
        out[(layout, C, a)] = _blk(ops, C, layout, a, "L-direct", "W1a", extra=dict(
            w1a_method=r["method"], w1a_cid=r["cid"], w1a_origin=r["origin"], w1a_inverse_of=(r["k"] if inv else None)))
    return out


@lru_cache(maxsize=None)
def lib_w1b():
    out = {}
    for f in glob.glob(os.path.join(R6, "w1b_conj/blocks/lconj_*_C*.json")):
        b = json.load(open(f))
        C = pt(b["constant"]["point"])
        ops = to_ops(b["ops"])
        out[(b["layout"], C, tuple(b["register_qubits"]))] = _blk(
            ops, C, b["layout"], b["register_qubits"], "L-conj", "W1b", b["frame_in"], b["frame_out"],
            extra=dict(file=os.path.relpath(f, R6), producer_cz=b["cz"]))
    return out


@lru_cache(maxsize=None)
def lib_w1c():
    """(layout, m_a, stage k, assign) -> R-variant a-stage block (domain-exact)."""
    out = {}
    for f in glob.glob(os.path.join(R6, "w1c_reachable/blocks/R_ma*_a*_*_rq*.json")):
        b = json.load(open(f))
        C = pt(b["constant"]["point"])
        ops = to_ops(b["ops"])
        k = int(b["stage"][1:])
        out[(b["layout"], int(b["m_a"]), k, tuple(b["register_qubits"]))] = _blk(
            ops, C, b["layout"], b["register_qubits"], "L-direct R-variant", "W1c", b["frame_in"], b["frame_out"],
            domain=b["domain"], extra=dict(file=os.path.relpath(f, R6), producer_cz=b["cz"]))
    return out


def lmerged_blocks(layout, ma, mb, d):
    """W1b L-merged block list (structure-exposing; loaded by key for the LOWER-BOUND evaluation only)."""
    f = os.path.join(R6, f"w1b_conj/blocks/lmerged_{layout}_m{ma}{mb}_d{d}.json")
    bl = json.load(open(f))
    out = []
    for b in bl:
        C = pt(b["constant"]["point"])
        out.append(_blk(to_ops(b["ops"]), C, b["layout"], b["register_qubits"], "L-merged", "W1b", b["frame_in"],
                        b["frame_out"], extra=dict(file=os.path.relpath(f, R6), stage=b["stage"], contains=b.get("contains"))))
    return out


def assignments(layout):
    import itertools
    return [tuple(p) for p in itertools.permutations(LAYOUTS[layout]["reg_pos"])]


# ------------------------------------------------------------------ d-agnostic compilers (input: public points only)
POLICIES = ["L-direct", "L-conj", "H-direct", "H-conj", "L-merged"]
POLICY_TEXT = {
    "L-direct": "L-direct (W1a full-domain blocks)",
    "L-conj": "L-conj (W1b full-domain blocks)",
    "H-direct": "hybrid: R-variant a-stages (W1c, SPEC 8) + L-direct full-domain (W1a) b-stages / missing a3",
    "H-conj": "hybrid: R-variant a-stages (W1c, SPEC 8) + L-conj full-domain (W1b) b-stages / missing a3",
    "L-merged": "L-merged (W1b; STRUCTURE-EXPOSING lower bound, d readable from the transition block)",
}


def _cost(blocks):
    return (sum(b["cz"] for b in blocks), sum(b["cz_depth"] for b in blocks))


def compile_stage_blocks(policy, layout, Q, ma, mb, assign=None):
    """Return (a_blocks, b_blocks, assign).  Uses only G, Q (public points) and the producers' libraries.
    For L-direct / H-direct the register assignment is chosen per run to minimise (total CZ, CZ-depth sum)."""
    A, B = stage_constants(Q, ma, mb)
    if policy in ("L-direct", "H-direct"):
        la = lib_w1a()
        lc = lib_w1c()
        cands = []
        for a in ([tuple(assign)] if assign is not None else assignments(layout)):
            if policy == "H-direct":
                ab = [lc.get((layout, ma, k, a)) or la[(layout, A[k], a)] for k in range(ma)]
            else:
                ab = [la[(layout, A[k], a)] for k in range(ma)]
            bb = [la[(layout, C, a)] for C in B]
            cands.append((_cost(ab + bb), a, ab, bb))
        cands.sort(key=lambda t: (t[0], t[1]))
        _, a, ab, bb = cands[0]
        return ab, bb, a
    if policy in ("L-conj", "H-conj"):
        lb = lib_w1b()
        lc = lib_w1c()
        (a,) = {k[2] for k in lb if k[0] == layout}
        if policy == "H-conj":
            ab = [lc.get((layout, ma, k, a)) or lb[(layout, A[k], a)] for k in range(ma)]
        else:
            ab = [lb[(layout, A[k], a)] for k in range(ma)]
        bb = [lb[(layout, C, a)] for C in B]
        return ab, bb, a
    raise ValueError(policy)


def H_ops(q):
    return [("rz", q, math.pi / 2), ("sx", q), ("rz", q, math.pi / 2)]


def pad_ops(layout, kpairs):
    """k adjacent identical CZ pairs on existing edges (cycled over the layout edges): logical identity."""
    es = LAYOUTS[layout]["edges"]
    out = []
    for j in range(kpairs):
        a, b = es[j % len(es)]
        out += [("cz", a, b), ("cz", a, b)]
    return out


def assemble(a_blocks, b_blocks, layout, pad=0):
    """Full dynamic circuit (SPEC section 0 template, package correction/reset pattern)."""
    ctrl = LAYOUTS[layout]["control"]
    ops = []
    stage_info = []
    for reg, blocks in (("ca", a_blocks), ("cb", b_blocks)):
        for i, b in enumerate(blocks):
            assert b["control"] == ctrl and b["layout"] == layout
            ops += H_ops(ctrl)
            ops += list(b["ops"])
            if pad:
                ops += pad_ops(layout, pad)
            for t in range(i):
                ops.append(("if", (reg, t), [("rz", ctrl, -math.pi / 2 ** (i - t))]))
            ops += H_ops(ctrl)
            ops.append(("measure", ctrl, (reg, i)))
            ops.append(("if", (reg, i), [("x", ctrl)]))
            stage_info.append(dict(stage=f"{'a' if reg == 'ca' else 'b'}{i}", source=b["source"], policy=b["policy"],
                                   constant=b["constant"]["point"], cz=b["cz"], cz_depth=b["cz_depth"],
                                   register_qubits=b["register_qubits"], domain=b.get("domain")))
    return ops, stage_info


def check_frames(a_blocks, b_blocks):
    """Frames must chain (frame_out of stage s == frame_in of stage s+1); the first frame_in maps state 0 to label 0;
    all blocks share the register assignment."""
    bl = list(a_blocks) + list(b_blocks)
    ok = bl[0]["frame_in"][0] == 0
    for x, y in zip(bl, bl[1:]):
        ok &= list(x["frame_out"]) == list(y["frame_in"])
        ok &= list(x["register_qubits"]) == list(y["register_qubits"])
    return bool(ok)


def build(policy, layout, d, ma, mb, pad=0, assign=None):
    """Evaluation harness: forms the public input Q = [d]G, then calls the d-agnostic compiler (or loads L-merged)."""
    Q = ec_mul(d, G)
    if policy == "L-merged":
        bl = lmerged_blocks(layout, ma, mb, d)
        ab, bb = bl[:ma], bl[ma:]
        a = tuple(bl[0]["register_qubits"])
    else:
        ab, bb, a = compile_stage_blocks(policy, layout, Q, ma, mb, assign=assign)
    assert check_frames(ab, bb), "frame/assignment chain broken"
    ops, info = assemble(ab, bb, layout, pad=pad)
    return dict(policy=policy, layout=layout, d=d, ma=ma, mb=mb, pad=pad, register_qubits=list(a), ops=ops, stages=info,
                cz=cz_count(ops), cz_depth=cz_depth(ops), n_sx_x=n1q(ops), blocks=ab + bb)


# ------------------------------------------------------------------ simulation
def noiseless_uv(ops, ma, mb):
    P256 = dmsim.run_statevector_branches(ops)
    return D.records_to_uv(P256, ma, mb, strict=True), P256


def noisy(ops, ma, mb, setting="K-median", **override):
    sim = dmsim.BranchDM(noise_of(setting, **override)).run_ops(ops)
    P256 = sim.probs256()
    return D.records_to_uv(P256, ma, mb, strict=True, tol=1e-9), P256, max(sim.time)


def tvd(P, Q):
    return 0.5 * float(np.abs(np.asarray(P) - np.asarray(Q)).sum())


def fit_eta_uniform(Q, P):
    """eta of eta*P + (1-eta)*U (oracle on the true key; R1 convention, diagnostic only)."""
    from scipy.optimize import minimize_scalar
    q = np.asarray(Q).ravel()
    p = np.asarray(P).ravel()
    q = q / q.sum()

    def f(eta):
        m = eta * p + (1 - eta) / p.size
        return float(np.sum(q * (np.log(np.maximum(q, 1e-300)) - np.log(m))))
    return float(minimize_scalar(f, bounds=(0.0, 1.0), method="bounded", options=dict(xatol=1e-10)).x)


# ------------------------------------------------------------------ OpenQASM 3 export / import
def _fmt(x):
    return repr(float(x))


def to_qasm3(ops, layout, header_lines=()):
    phys = LAYOUTS[layout]["phys"]
    out = ["OPENQASM 3.0;", 'include "stdgates.inc";']
    out += [f"// {h}" for h in header_lines]
    out += ["bit[4] ca;", "bit[4] cb;"]

    def emit(o, ind=""):
        if o[0] == "rz":
            return [f"{ind}rz({_fmt(o[2])}) ${phys[o[1]]};"]
        if o[0] in ("sx", "x"):
            return [f"{ind}{o[0]} ${phys[o[1]]};"]
        if o[0] == "cz":
            return [f"{ind}cz ${phys[o[1]]}, ${phys[o[2]]};"]
        if o[0] == "measure":
            return [f"{ind}measure ${phys[o[1]]} -> {o[2][0]}[{o[2][1]}];"]
        if o[0] == "if":
            lines = [f"{ind}if ({o[1][0]}[{o[1][1]}] == true) {{"]
            for oo in o[2]:
                lines += emit(oo, ind + "  ")
            lines.append(f"{ind}}}")
            return lines
        raise ValueError(o)
    for o in ops:
        out += emit(o)
    return "\n".join(out) + "\n"


def parse_qasm3_r1(path, layout):
    """Re-parse with R1's restricted parser (r1lib.parse_qasm), physical -> local map of the layout."""
    phys = LAYOUTS[layout]["phys"]
    old = L.IDX
    try:
        L.IDX = {q: i for i, q in enumerate(phys)}
        ops, _ = L.parse_qasm(path)
    finally:
        L.IDX = old
    return ops


def qiskit_to_ops(qc, layout):
    """Translate a qiskit circuit (from qasm3.loads) back to dmsim ops (independent of the text parser)."""
    phys = LAYOUTS[layout]["phys"]

    def qidx(qc_, q):
        i = qc_.find_bit(q).index
        return i

    # qasm3 loader with physical qubits creates a circuit whose qubit i corresponds to $i
    def conv(circ, data):
        ops = []
        for inst in data:
            op = inst.operation
            qs = [circ.find_bit(q).index for q in inst.qubits]
            name = op.name
            if name == "rz":
                ops.append(("rz", phys.index(qs[0]), float(op.params[0])))
            elif name in ("sx", "x"):
                ops.append((name, phys.index(qs[0])))
            elif name == "cz":
                ops.append(("cz", phys.index(qs[0]), phys.index(qs[1])))
            elif name == "measure":
                cb = inst.clbits[0]
                loc = circ.find_bit(cb)
                reg, idx = loc.registers[0]
                ops.append(("measure", phys.index(qs[0]), (reg.name, idx)))
            elif name == "if_else":
                cond = op.condition
                bit, val = cond
                assert val in (1, True)
                loc = circ.find_bit(bit)
                reg, idx = loc.registers[0]
                body = op.blocks[0]
                # body qubits map to outer qubits in order
                sub = []
                for bi in body.data:
                    bq = [qs[body.find_bit(q).index] for q in bi.qubits]
                    nm = bi.operation.name
                    if nm == "rz":
                        sub.append(("rz", phys.index(bq[0]), float(bi.operation.params[0])))
                    elif nm in ("sx", "x"):
                        sub.append((nm, phys.index(bq[0])))
                    else:
                        raise ValueError(nm)
                assert len(op.blocks) == 1 or op.blocks[1] is None or len(op.blocks[1].data) == 0
                ops.append(("if", (reg.name, idx), sub))
            elif name == "barrier":
                continue
            else:
                raise ValueError(name)
        return ops
    return conv(qc, qc.data)


def ops_equal(a, b, tol=1e-12):
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x[0] != y[0]:
            return False
        if x[0] == "rz":
            if x[1] != y[1] or abs(x[2] - y[2]) > tol:
                return False
        elif x[0] == "if":
            if tuple(x[1]) != tuple(y[1]) or not ops_equal(x[2], y[2], tol):
                return False
        elif x[0] == "measure":
            if x[1] != y[1] or tuple(x[2]) != tuple(y[2]):
                return False
        elif tuple(x) != tuple(y):
            return False
    return True


def dumpj(obj, path):
    def conv(o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, tuple):
            return list(o)
        raise TypeError(type(o))
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, default=conv)
