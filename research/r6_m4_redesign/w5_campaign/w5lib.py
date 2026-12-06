"""w5lib.py -- R6/W5: campaign v2 helpers (circuit export, independent verification, noise scenarios, blind analysis,
KAT rule, QPU-time arithmetic, T5 layout search, qiskit pipeline checks).

Reuses (read-only, via sys.path): W4 w4lib (d-agnostic compiler compile_stage_blocks, assemble, noise settings),
W2 decoder (rule R), R1 dmsim (exact branch statevector / density matrix).  Nothing here edits another track.

Independent code paths written here (not shared with W4/R1):
  * parse_qasm_text  -- minimal OpenQASM 3 text parser for the emitted subset
  * branch_sim       -- own branch statevector simulator (5 qubits, little-endian, record bit ca[i]->i, cb[i]->4+i)
  * fejer_ideal      -- own ideal P(u,v|d)
  * qiskit_to_ops    -- own qiskit-circuit -> ops converter (handles if_else, measure_2, physical qubit indices)
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import os
import re
import sys

import numpy as np

ROOT = "/Users/topamini/code/양자연구/research"
R6 = os.path.join(ROOT, "r6_m4_redesign")
HERE = os.path.join(R6, "w5_campaign")
W4DIR = os.path.join(R6, "w4_eval")
if W4DIR not in sys.path:
    sys.path.insert(0, W4DIR)
import w4lib as W  # noqa: E402  (adds r1_qasm_audit and w2_decoder to sys.path)

D = W.D
dmsim = W.dmsim
G = W.G
R_ORDER = 11

PRIMARY = dict(policy="H-direct", layout="T5", ma=4, mb=4)
BACKUP = dict(policy="H-direct", layout="T5", ma=4, mb=3)
KAT_KEYS = (3, 2)          # W2: lowest-KL keys with k != k^-1, from different inverse pairs {3,4}, {2,6}
T5_PHYS = [2, 3, 4, 16, 23]  # package T5 subgraph, local 0..4
T5_EDGES = [(0, 1), (1, 2), (1, 3), (3, 4)]
CONTROL_LOCAL = 1
REP_DELAY = 250e-6
SUBJOB_OVERHEAD = 2.0
BUDGET_S = 600.0
E_LIMIT_S = 480.0          # MILESTONE E: <= 80 % of 600 s under the one-sub-job-per-job assumption


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def dumpj(obj, path):
    W.dumpj(obj, path)


# ===================================================================== compiler front end (public data only)
def referee_points():
    """Referee side ONLY: the 10 campaign inputs Q = [d]G.  The compiler below receives Q, never d."""
    return {d: W.ec_mul(d, G) for d in range(1, 11)}


def compile_public(Q, design):
    """d-agnostic compilation (W4 compile_stage_blocks: blocks looked up by the public stage-constant points)."""
    ab, bb, a = W.compile_stage_blocks(design["policy"], design["layout"], Q, design["ma"], design["mb"])
    assert W.check_frames(ab, bb)
    ops, info = W.assemble(ab, bb, design["layout"])
    return ops, info, list(a)


# ===================================================================== OpenQASM 3 emission (arbitrary physical map)
def _f(x):
    return repr(float(x))


def emit_qasm3(ops, phys, header_lines=()):
    out = ["OPENQASM 3.0;", 'include "stdgates.inc";']
    out += [f"// {h}" for h in header_lines]
    out += ["bit[4] ca;", "bit[4] cb;"]

    def em(o, ind=""):
        if o[0] == "rz":
            return [f"{ind}rz({_f(o[2])}) ${phys[o[1]]};"]
        if o[0] in ("sx", "x"):
            return [f"{ind}{o[0]} ${phys[o[1]]};"]
        if o[0] == "cz":
            return [f"{ind}cz ${phys[o[1]]}, ${phys[o[2]]};"]
        if o[0] == "measure":
            return [f"{ind}measure ${phys[o[1]]} -> {o[2][0]}[{o[2][1]}];"]
        if o[0] == "if":
            lines = [f"{ind}if ({o[1][0]}[{o[1][1]}] == true) {{"]
            for oo in o[2]:
                lines += em(oo, ind + "  ")
            return lines + [f"{ind}}}"]
        raise ValueError(o)
    for o in ops:
        out += em(o)
    return "\n".join(out) + "\n"


# ===================================================================== independent text parser
_RE_RZ = re.compile(r"^rz\(([^)]+)\)\s+\$(\d+);$")
_RE_1Q = re.compile(r"^(sx|x)\s+\$(\d+);$")
_RE_CZ = re.compile(r"^cz\s+\$(\d+),\s*\$(\d+);$")
_RE_ME = re.compile(r"^measure\s+\$(\d+)\s*->\s*(ca|cb)\[(\d)\];$")
_RE_IF = re.compile(r"^if\s*\(\s*(ca|cb)\[(\d)\]\s*(==\s*true|==\s*1)?\s*\)\s*\{$")


def parse_qasm_text(text):
    """Parse the emitted OpenQASM 3 subset; returns ops with PHYSICAL qubit numbers."""
    ops = []
    stack = [ops]
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("//") or s.startswith("OPENQASM") or s.startswith("include"):
            continue
        if s in ("bit[4] ca;", "bit[4] cb;"):
            continue
        m = _RE_RZ.match(s)
        if m:
            stack[-1].append(("rz", int(m.group(2)), float(m.group(1))))
            continue
        m = _RE_1Q.match(s)
        if m:
            stack[-1].append((m.group(1), int(m.group(2))))
            continue
        m = _RE_CZ.match(s)
        if m:
            stack[-1].append(("cz", int(m.group(1)), int(m.group(2))))
            continue
        m = _RE_ME.match(s)
        if m:
            stack[-1].append(("measure", int(m.group(1)), (m.group(2), int(m.group(3)))))
            continue
        m = _RE_IF.match(s)
        if m:
            body = []
            stack[-1].append(("if", (m.group(1), int(m.group(2))), body))
            stack.append(body)
            continue
        if s == "}":
            stack.pop()
            continue
        raise ValueError(f"unparsed line: {s!r}")
    assert len(stack) == 1, "unbalanced braces"
    return ops


def localize(ops, phys):
    idx = {p: i for i, p in enumerate(phys)}

    def m(o):
        if o[0] == "rz":
            return ("rz", idx[o[1]], o[2])
        if o[0] in ("sx", "x"):
            return (o[0], idx[o[1]])
        if o[0] == "cz":
            return ("cz", idx[o[1]], idx[o[2]])
        if o[0] == "measure":
            return ("measure", idx[o[1]], tuple(o[2]))
        if o[0] == "if":
            return ("if", tuple(o[1]), [m(x) for x in o[2]])
        raise ValueError(o)
    return [m(o) for o in ops]


def used_physical(ops):
    s = set()
    for o in ops:
        if o[0] == "if":
            s |= used_physical(o[2])
        elif o[0] == "cz":
            s |= {o[1], o[2]}
        else:
            s.add(o[1])
    return s


def cz_edges(ops):
    out = {}
    for o in ops:
        if o[0] == "cz":
            e = tuple(sorted((o[1], o[2])))
            out[e] = out.get(e, 0) + 1
        elif o[0] == "if":
            for e, n in cz_edges(o[2]).items():
                out[e] = out.get(e, 0) + n
    return out


def oneq_counts(ops, n=5):
    c = [0] * n
    for o in ops:
        if o[0] in ("sx", "x"):
            c[o[1]] += 1
        elif o[0] == "if":
            for i, v in enumerate(oneq_counts(o[2], n)):
                c[i] += v
    return c


# ===================================================================== independent branch statevector simulator
_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=complex)
_X = np.array([[0, 1], [1, 0]], dtype=complex)


def _rzm(t):
    return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])


def _ap1(psi, U, q, n=5):
    B = psi.shape[1]
    T = psi.reshape(1 << (n - 1 - q), 2, 1 << q, B)
    T = np.einsum("ij,ajbk->aibk", U, T)
    return T.reshape(1 << n, B)


def _apcz(psi, a, b, n=5):
    idx = np.arange(1 << n)
    mask = (((idx >> a) & 1) & ((idx >> b) & 1)).astype(bool)
    psi = psi.copy()
    psi[mask] *= -1
    return psi


def _apply(psi, o):
    if o[0] == "cz":
        return _apcz(psi, o[1], o[2])
    if o[0] == "rz":
        return _ap1(psi, _rzm(o[2]), o[1])
    if o[0] == "sx":
        return _ap1(psi, _SX, o[1])
    if o[0] == "x":
        return _ap1(psi, _X, o[1])
    raise ValueError(o)


def _recbit(ri):
    reg, i = ri
    return i + (4 if reg == "cb" else 0)


def branch_sim(ops, n=5):
    """Own branch simulator. Returns length-256 record probabilities (record bit ca[i]->i, cb[i]->4+i)."""
    psi = np.zeros((1 << n, 1), dtype=complex)
    psi[0, 0] = 1.0
    rec = np.zeros(1, dtype=np.int64)
    for o in ops:
        if o[0] == "measure":
            q, b = o[1], _recbit(o[2])
            bitq = (np.arange(1 << n) >> q) & 1
            p0 = psi * (bitq == 0)[:, None]
            p1 = psi * (bitq == 1)[:, None]
            psi = np.concatenate([p0, p1], axis=1)
            rec = np.concatenate([rec & ~(1 << b), rec | (1 << b)])
            keep = np.sum(np.abs(psi) ** 2, axis=0) > 1e-30
            psi, rec = psi[:, keep], rec[keep]
        elif o[0] == "if":
            b = _recbit(o[1])
            sel = ((rec >> b) & 1) == 1
            if sel.any():
                sub = psi[:, sel]
                for x in o[2]:
                    sub = _apply(sub, x)
                psi[:, sel] = sub
        else:
            psi = _apply(psi, o)
    P = np.zeros(256)
    np.add.at(P, rec, np.sum(np.abs(psi) ** 2, axis=0))
    return P


def fejer_ideal(d, ma, mb, r=R_ORDER):
    """Own ideal P(u,v|d) = (1/r) sum_k F_Ma(k/r - u/Ma) F_Mb(k d / r - v/Mb)."""
    def F(M, x):
        f = x - np.round(x)
        out = np.ones_like(f)
        nz = np.abs(f) > 1e-15
        out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
        return out
    Ma, Mb = 1 << ma, 1 << mb
    u = np.arange(Ma)[:, None]
    v = np.arange(Mb)[None, :]
    P = np.zeros((Ma, Mb))
    for k in range(r):
        P += F(Ma, k / r - u / Ma + 0 * v) * F(Mb, (k * d % r) / r - v / Mb + 0 * u)
    return P / r


def rec_to_uv(P256, ma, mb):
    """Own record -> (u, v) map with strict check (no weight outside (ma, mb))."""
    P = np.zeros((1 << ma, 1 << mb))
    bad = 0.0
    for rec in range(256):
        a, b = rec & 15, rec >> 4
        if (a >> ma) or (b >> mb):
            bad += P256[rec]
            continue
        P[a, b] += P256[rec]
    return P, bad


def tvd(P, Q):
    return 0.5 * float(np.abs(np.asarray(P, float) - np.asarray(Q, float)).sum())


# ===================================================================== qiskit circuit -> ops (own converter)
def _clbit_loc(circ, cb):
    loc = circ.find_bit(cb)
    for reg, i in loc.registers:
        if reg.name in ("ca", "cb"):
            return (reg.name, int(i))
    raise ValueError("clbit not in ca/cb")


def _cond_bit(circ, cond):
    """Return (reg, i) for a condition 'reg[i] == 1/true' in tuple or expr form."""
    if isinstance(cond, tuple):
        bit, val = cond
        if int(val) != 1:
            raise ValueError(f"unsupported condition value {val}")
        return _clbit_loc(circ, bit)
    from qiskit.circuit.classical import expr
    if isinstance(cond, expr.Var):
        return _clbit_loc(circ, cond.var)
    if isinstance(cond, expr.Binary) and cond.op == expr.Binary.Op.EQUAL:
        a, b = cond.left, cond.right
        if isinstance(a, expr.Value):
            a, b = b, a
        while isinstance(a, expr.Cast):
            a = a.operand
        if isinstance(a, expr.Var) and isinstance(b, expr.Value) and int(bool(b.value)) == 1 and int(b.value) == 1:
            return _clbit_loc(circ, a.var)
    raise ValueError(f"unsupported condition {cond!r}")


def qiskit_to_ops(qc, phys):
    """Translate a qiskit circuit (qasm3.loads result or a transpiled ISA circuit; qubit index = physical qubit)
    into local ops for the 5 physical qubits `phys` (local i = phys[i]).  measure_2 counts as measure.
    Any gate on a qubit outside `phys` raises."""
    idx = {p: i for i, p in enumerate(phys)}
    gph = [0.0]

    def conv(circ, data, qmap):
        out = []
        for inst in data:
            op = inst.operation
            name = op.name
            qs = [qmap[circ.find_bit(q).index] for q in inst.qubits]
            if name in ("barrier", "delay", "id"):
                continue
            if name == "global_phase":
                continue
            if name == "rz":
                out.append(("rz", idx[qs[0]], float(op.params[0])))
            elif name in ("sx", "x"):
                out.append((name, idx[qs[0]]))
            elif name == "cz":
                out.append(("cz", idx[qs[0]], idx[qs[1]]))
            elif name in ("measure", "measure_2"):
                out.append(("measure", idx[qs[0]], _clbit_loc(qc, inst.clbits[0])))
            elif name == "if_else":
                reg_i = _cond_bit(qc, op.condition)
                tb = op.blocks[0]
                inner_map = {tb.find_bit(q).index: qs[j] for j, q in enumerate(tb.qubits)}
                body = conv(tb, tb.data, inner_map)
                if len(op.blocks) > 1 and op.blocks[1] is not None and len(op.blocks[1].data) > 0:
                    raise ValueError("else branch not supported")
                out.append(("if", reg_i, body))
            else:
                raise ValueError(f"unsupported op {name}")
        return out
    top = {i: i for i in range(qc.num_qubits)}
    return conv(qc, qc.data, top)


def ops_equal(a, b, tol=1e-12):
    return W.ops_equal(a, b, tol)


# ===================================================================== verification of one QASM file
def verify_qasm_text(text, phys, d, ma, mb, layout_edges_local=T5_EDGES, expected_ops=None):
    """Three-way verification (SPEC criterion C style):
       (A) qiskit.qasm3.loads -> own converter -> R1 dmsim.run_statevector_branches -> W2 records_to_uv(strict)
           -> TVD to W2 ideal_joint
       (B) own text parser -> own branch simulator -> own record map -> TVD to own Fejer ideal
       (C) structural: native gates only, every CZ on a layout edge, only the 5 layout qubits, ops from (A) == (B)
           (== expected_ops if given)."""
    import qiskit.qasm3
    r = {}
    qc = qiskit.qasm3.loads(text)
    r["qiskit_loaded"] = True
    cnt = {k: int(v) for k, v in qc.count_ops().items()}
    r["qiskit_count_ops"] = cnt
    ops_q = qiskit_to_ops(qc, phys)
    ops_t = localize(parse_qasm_text(text), phys)
    r["qiskit_ops_equal_text_ops"] = ops_equal(ops_q, ops_t)
    if expected_ops is not None:
        r["equal_expected_ops"] = ops_equal(ops_q, expected_ops)
    up = used_physical(parse_qasm_text(text))
    r["physical_qubits_used"] = sorted(up)
    r["only_layout_qubits"] = up <= set(phys)
    edges = cz_edges(ops_t)
    allowed = {tuple(sorted(e)) for e in layout_edges_local}
    r["cz"] = int(sum(edges.values()))
    r["cz_per_local_edge"] = {f"{a}-{b}": n for (a, b), n in sorted(edges.items())}
    r["cz_on_layout_edges"] = set(edges) <= allowed
    r["native_only"] = set(cnt) <= {"rz", "sx", "x", "cz", "measure", "if_else"}
    P256a = dmsim.run_statevector_branches(ops_q)
    Pa = D.records_to_uv(P256a, ma, mb, strict=True)
    r["tvd_A_qiskit_dmsim_vs_W2ideal"] = tvd(Pa, D.ideal_joint(d, ma, mb))
    P256b = branch_sim(ops_t)
    Pb, bad = rec_to_uv(P256b, ma, mb)
    r["weight_outside_config_B"] = float(bad)
    r["tvd_B_ownparser_ownsim_vs_ownideal"] = tvd(Pb, fejer_ideal(d, ma, mb))
    r["max_abs_diff_A_B_records"] = float(np.abs(P256a - P256b).max())
    r["ideal_W2_vs_own_max_abs"] = float(np.abs(D.ideal_joint(d, ma, mb) - fejer_ideal(d, ma, mb)).max())
    r["ok"] = bool(r["qiskit_ops_equal_text_ops"] and r["only_layout_qubits"] and r["cz_on_layout_edges"]
                   and r["native_only"] and r["tvd_A_qiskit_dmsim_vs_W2ideal"] <= 1e-12
                   and r["tvd_B_ownparser_ownsim_vs_ownideal"] <= 1e-12 and bad <= 1e-12
                   and r.get("equal_expected_ops", True))
    return r


# ===================================================================== noise scenarios (ASSUMPTIONS, SPEC 6/8 + W5 degradation)
SCENARIOS = {
    "K-good": ("K-good", 1.0),
    "K-median": ("K-median", 1.0),
    "K-layered": ("K-layered", 1.0),
    "K-slow": ("K-slow", 1.0),
    "K-mcm5": ("K-mcm5", 1.0),
    "K-median-x1.5": ("K-median", 1.5),
    "K-median-x2": ("K-median", 2.0),
    "K-median-x2.5": ("K-median", 2.5),
    "K-median-x3": ("K-median", 3.0),
}
SCEN_ORDER = list(SCENARIOS)


def scenario_override(name):
    """'K-median-xf': every error channel of K-median multiplied by f (e1, e2, e_ro) and T1, T2 divided by f.
    A crude stand-in for unmodelled error (crosstalk, leakage, drift ...); ASSUMPTION, not a device model."""
    base, f = SCENARIOS[name]
    s = W.SETTINGS[base]
    if f == 1.0:
        return base, {}
    return base, dict(e1=s["e1"] * f, e2=s["e2"] * f, e_ro=min(0.5, s["e_ro"] * f), T1=s["T1"] / f, T2=s["T2"] / f)


def noisy_uv(ops, ma, mb, scenario):
    base, ov = scenario_override(scenario)
    Q, P256, T = W.noisy(ops, ma, mb, base, **ov)
    return Q, T


# ===================================================================== blind analysis helpers
def uv_counts_from_bitstrings(ca_strings, cb_strings, ma, mb):
    """Per-shot join of the two registers.  qiskit BitArray.get_bitstrings() is MSB-first per register
    (leftmost char = highest index), so int(s, 2) = sum reg[i] 2^i = the R1/W2 LSB-first integer."""
    if len(ca_strings) != len(cb_strings):
        raise ValueError("ca and cb have different shot counts (shots must be joined per shot)")
    out = np.zeros((1 << ma, 1 << mb), dtype=np.int64)
    for sa, sb in zip(ca_strings, cb_strings):
        a, b = int(sa, 2), int(sb, 2)
        if (a >> ma) or (b >> mb):
            raise ValueError("record bit outside (m_a, m_b): bookkeeping / register-mapping error")
        out[a, b] += 1
    return out


def uv_counts_from_pub_result(pub_result, ma, mb):
    """SamplerV2 PubResult -> (Ma, Mb) integer counts, joined PER SHOT by register NAME (never by position)."""
    data = pub_result.data
    return uv_counts_from_bitstrings(data.ca.get_bitstrings(), data.cb.get_bitstrings(), ma, mb)


def blind_decode_tables(tables, ma, mb):
    """tables: {opaque_id: (Ma, Mb) int counts}.  Rule R (W2 default).  Returns per-id results and a sha256
    commitment over the canonical JSON (to be published BEFORE the referee unseals anything)."""
    res = {}
    for cid in sorted(tables):
        r = D.decode(np.asarray(tables[cid]), ma, mb, rule="R")
        res[cid] = dict(d_hat=r["d_hat"], certified=r["certified"], gap=r["gap"], z_min=r["z_min"],
                        threshold=r["threshold"], shots=r["shots"], eta_hat_dhat=r["eta_hat"][r["d_hat"]],
                        eta_hat=r["eta_hat"])
    blob = json.dumps(res, sort_keys=True, default=float).encode()
    return res, sha256_bytes(blob)


def kat_verdict(dec, k):
    """W2 section 6.1 rule 6."""
    kinv = D.inverse_mod(k)
    if dec["certified"] and dec["d_hat"] == k:
        return "PASS"
    if dec["certified"] and dec["d_hat"] == kinv:
        return "SWAP_ALARM"
    if dec["certified"]:
        return "PIPELINE_ERROR"
    return "NOT_CERTIFIED"


# ===================================================================== QPU-time arithmetic (R5 / IBM estimate; ASSUMPTION)
def qpu_seconds(pubs, n_subjobs, rep_delay=REP_DELAY, overhead=SUBJOB_OVERHEAD):
    """pubs: iterable of (shots, circuit_duration_s).  usage ~ n_subjobs * overhead + sum shots (rep_delay + T)."""
    return n_subjobs * overhead + sum(s * (rep_delay + t) for s, t in pubs)


# ===================================================================== layouts: synthetic Heron-r2-like coupling map
def heron_r2_like_edges():
    """SYNTHETIC 156-qubit heavy-hex graph in the Heron r2 numbering pattern (8 rows of 16, 4 bridge qubits between
    rows; bridge columns 3,7,11,15 below even rows and 1,5,9,13 below odd rows).  It contains the package T5 edges
    (2,3) (3,4) (3,16) (16,23).  TEST FIXTURE ONLY: the real map must come from backend.target / coupling_map."""
    E = []
    for r in range(8):
        base = 20 * r
        E += [(base + c, base + c + 1) for c in range(15)]
        if r < 7:
            cols = [3, 7, 11, 15] if r % 2 == 0 else [1, 5, 9, 13]
            for j, c in enumerate(cols):
                b = base + 16 + j
                E += [(base + c, b), (b, base + 20 + c)]
    return E


def t5_embeddings(edges):
    """All injective maps local 0..4 -> physical preserving the T5 edges (0,1) (1,2) (1,3) (3,4)."""
    adj = {}
    for a, b in edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    out = []
    for h, nb in adj.items():
        if len(nb) < 3:
            continue
        for p0, p2, p3 in itertools.permutations(sorted(nb), 3):
            for p4 in sorted(adj[p3] - {h, p0, p2}):
                out.append((p0, h, p2, p3, p4))
    return out


def circuit_usage(ops_list):
    """Max over circuits of CZ per local edge, 1q (sx/x) per local qubit, measurements on the control, duration."""
    cz, oq = {}, [0] * 5
    for ops in ops_list:
        for e, n in cz_edges(ops).items():
            cz[e] = max(cz.get(e, 0), n)
        for i, v in enumerate(oneq_counts(ops)):
            oq[i] = max(oq[i], v)
    return cz, oq


def score_embedding(emb, cz_use, oq_use, err_cz, err_1q, err_ro, t1, t2, duration_s, n_meas=8):
    """-log(estimated success) of one embedding (independent-error ESP, plus idle decay of 5 qubits over the
    circuit duration).  Lower is better.  Ranking heuristic only."""
    s = 0.0
    for (a, b), n in cz_use.items():
        e = err_cz.get(tuple(sorted((emb[a], emb[b]))))
        if e is None:
            return float("inf")
        s += -n * math.log(max(1e-12, 1 - e))
    for i, n in enumerate(oq_use):
        s += -n * math.log(max(1e-12, 1 - err_1q.get(emb[i], 1e-3)))
    s += -n_meas * math.log(max(1e-12, 1 - err_ro.get(emb[CONTROL_LOCAL], 0.02)))
    for i in range(5):
        T1, T2 = t1.get(emb[i]), t2.get(emb[i])
        if T1 and T2:
            s += duration_s * (0.5 / T1 + 0.5 / T2)
    return s


def target_calibration(target):
    """Extract error/T1/T2 dictionaries from a qiskit Target (BackendV2.target)."""
    err_cz, err_1q, err_ro, t1, t2 = {}, {}, {}, {}, {}
    names = set(target.operation_names)
    two_q = "cz" if "cz" in names else ("ecr" if "ecr" in names else None)
    if two_q:
        for qargs, p in target[two_q].items():
            if p is not None and p.error is not None and qargs is not None:
                e = tuple(sorted(qargs))
                err_cz[e] = min(err_cz.get(e, 1.0), float(p.error))
    for q1 in ("sx",):
        if q1 in names:
            for qargs, p in target[q1].items():
                if p is not None and p.error is not None:
                    err_1q[qargs[0]] = float(p.error)
    mname = "measure_2" if "measure_2" in names else "measure"
    for nm in (mname, "measure"):
        if nm in names:
            for qargs, p in target[nm].items():
                if p is not None and p.error is not None and qargs[0] not in err_ro:
                    err_ro[qargs[0]] = float(p.error)
    qp = getattr(target, "qubit_properties", None) or []
    for i, prop in enumerate(qp):
        if prop is not None:
            if getattr(prop, "t1", None):
                t1[i] = float(prop.t1)
            if getattr(prop, "t2", None):
                t2[i] = float(prop.t2)
    return err_cz, err_1q, err_ro, t1, t2


def rank_t5_layouts(target, edges, ops_list, duration_s, top=10):
    cz_use, oq_use = circuit_usage(ops_list)
    cal = target_calibration(target)
    rows = []
    for emb in t5_embeddings(edges):
        s = score_embedding(emb, cz_use, oq_use, *cal, duration_s)
        if math.isfinite(s):
            rows.append((s, emb))
    rows.sort()
    return [dict(phys_local0to4=list(e), neg_log_esp=s, est_success=math.exp(-s)) for s, e in rows[:top]], len(rows)
