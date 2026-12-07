"""hwmodel.py -- SYNTHETIC 156-qubit Heron-r2-like heavy-hex backends with random calibration snapshots, the T5
placement rule, and the operator's transpile step.  TEST FIXTURES ONLY: not ibm_kingston data.

Heavy-hex (own construction): 8 rows of 16 qubits (row r: 20 r .. 20 r + 15, linear chain), 4 bridge qubits between
consecutive rows (20 r + 16 .. 20 r + 19), bridge j joins column c_j of row r to column c_j of row r + 1, with
c = (3, 7, 11, 15) below even rows and (1, 5, 9, 13) below odd rows.  156 qubits, 176 edges, max degree 3.

Calibration snapshot (random, seeded): CZ / sx / readout errors (log-normal, with a few bad outliers), T1 / T2,
durations, 1-3 faulty qubits and 1-4 faulty edges REMOVED from the coupling map (as IBM targets drop faulty parts).
The values are written into a qiskit GenericBackendV2 target and READ BACK from backend.target by the layout rule
(same path the user's session would take with the real backend object).

T5 placement rule (w11_campaign_v4/RESULTS.md section 12 item 4, the v4 operator checklist; NOT in campaign_v4.json):
  hub (degree 3) = control = local 1; exclude qubits / edges that are faulty, whose CZ error exceeds 5e-3, or whose
  control (hub) readout error exceeds 3e-2.  Among the rest we rank by an independent-error ESP score weighted by the
  delivered circuits' CZ use per local edge, 1q use per local qubit, 8 control measurements and idle decay (the
  W5/W7 heuristic, re-implemented).  Rank 1 = chosen placement.
"""
from __future__ import annotations

import itertools
import math

import numpy as np

T5_LOCAL_EDGES = [(0, 1), (1, 2), (1, 3), (3, 4)]
CONTROL = 1
PINNED_PHYS = [2, 3, 4, 16, 23]
CZ_ERR_MAX = 5e-3
RO_ERR_MAX = 3e-2


def heavy_hex_156():
    E = []
    for r in range(8):
        base = 20 * r
        E += [(base + c, base + c + 1) for c in range(15)]
        if r < 7:
            cols = (3, 7, 11, 15) if r % 2 == 0 else (1, 5, 9, 13)
            for j, c in enumerate(cols):
                b = base + 16 + j
                E += [(base + c, b), (b, base + 20 + c)]
    return sorted(tuple(sorted(e)) for e in E)


def graph_props(edges, n=156):
    adj = {q: set() for q in range(n)}
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    deg = [len(adj[q]) for q in range(n)]
    # connectivity (BFS)
    seen, todo = {0}, [0]
    while todo:
        q = todo.pop()
        for p in adj[q]:
            if p not in seen:
                seen.add(p)
                todo.append(p)
    # bipartite check
    col = {}
    bip = True
    for s in range(n):
        if s in col:
            continue
        col[s] = 0
        st = [s]
        while st:
            q = st.pop()
            for p in adj[q]:
                if p not in col:
                    col[p] = 1 - col[q]
                    st.append(p)
                elif col[p] == col[q]:
                    bip = False
    return dict(n=n, edges=len(edges), max_degree=max(deg), n_degree3=sum(d == 3 for d in deg),
                connected=len(seen) == n, bipartite=bip)


def make_snapshot(seed):
    """Random calibration snapshot (dict of python values)."""
    rng = np.random.default_rng(seed)
    E = heavy_hex_156()
    nq = 156
    faulty_q = set(int(q) for q in rng.choice(nq, size=int(rng.integers(1, 4)), replace=False))
    cand = [e for e in E if e[0] not in faulty_q and e[1] not in faulty_q]
    fe_idx = rng.choice(len(cand), size=int(rng.integers(1, 5)), replace=False)
    faulty_e = {cand[i] for i in fe_idx}
    edges = [e for e in E if e not in faulty_e and e[0] not in faulty_q and e[1] not in faulty_q]
    cz_err = {e: float(min(0.2, 2.6e-3 * math.exp(0.45 * rng.standard_normal()))) for e in edges}
    for e in edges:                                    # ~4 % bad couplers
        if rng.random() < 0.04:
            cz_err[e] = float(rng.uniform(6e-3, 3e-2))
    sx_err = {q: float(2.5e-4 * math.exp(0.5 * rng.standard_normal())) for q in range(nq)}
    ro_err = {q: float(min(0.3, 1.3e-2 * math.exp(0.5 * rng.standard_normal()))) for q in range(nq)}
    for q in range(nq):                                # ~5 % bad readout
        if rng.random() < 0.05:
            ro_err[q] = float(rng.uniform(3.5e-2, 1.5e-1))
    t1 = {q: float(rng.uniform(120e-6, 350e-6)) for q in range(nq)}
    t2 = {q: float(min(2 * t1[q], rng.uniform(60e-6, 300e-6))) for q in range(nq)}
    return dict(seed=int(seed), edges=edges, faulty_qubits=sorted(faulty_q), faulty_edges=sorted(faulty_e),
                cz_err=cz_err, sx_err=sx_err, ro_err=ro_err, t1=t1, t2=t2,
                dur=dict(cz=68e-9, sx=32e-9, x=32e-9, measure=1.56e-6))


def backend_from_snapshot(snap):
    """GenericBackendV2 (156 q, cz/id/rz/sx/x, control flow) with the snapshot written into its target."""
    from qiskit.providers import QubitProperties
    from qiskit.providers.fake_provider import GenericBackendV2
    from qiskit.transpiler import InstructionProperties
    E = snap["edges"]
    be = GenericBackendV2(156, basis_gates=["cz", "id", "rz", "sx", "x"],
                          coupling_map=[list(e) for e in E] + [[b, a] for a, b in E], control_flow=True,
                          seed=snap["seed"] % (2 ** 31))
    t = be.target
    d = snap["dur"]
    for (a, b), e in snap["cz_err"].items():
        for qa in ((a, b), (b, a)):
            t.update_instruction_properties("cz", qa, InstructionProperties(duration=d["cz"], error=e))
    for q in range(156):
        t.update_instruction_properties("sx", (q,), InstructionProperties(duration=d["sx"], error=snap["sx_err"][q]))
        t.update_instruction_properties("x", (q,), InstructionProperties(duration=d["x"], error=snap["sx_err"][q]))
        t.update_instruction_properties("measure", (q,), InstructionProperties(duration=d["measure"],
                                                                               error=snap["ro_err"][q]))
    t.qubit_properties = [QubitProperties(t1=snap["t1"][q], t2=snap["t2"][q], frequency=5e9) for q in range(156)]
    be._w12_faulty_qubits = set(snap["faulty_qubits"])
    return be


def read_calibration(backend, faulty_qubits=()):
    """Errors / T1 / T2 READ BACK from backend.target (the path a user session takes)."""
    t = backend.target
    cz, sx, ro, t1, t2 = {}, {}, {}, {}, {}
    for qargs, p in t["cz"].items():
        if p is not None and p.error is not None:
            e = tuple(sorted(qargs))
            cz[e] = max(cz.get(e, 0.0), float(p.error))
    for qargs, p in t["sx"].items():
        if p is not None and p.error is not None:
            sx[qargs[0]] = float(p.error)
    mname = "measure_2" if "measure_2" in t.operation_names else "measure"
    for qargs, p in t[mname].items():
        if p is not None and p.error is not None:
            ro[qargs[0]] = float(p.error)
    for i, qp in enumerate(t.qubit_properties or []):
        if qp is not None:
            t1[i], t2[i] = qp.t1, qp.t2
    edges = sorted({tuple(sorted(e)) for e in backend.coupling_map.get_edges()})
    return dict(cz=cz, sx=sx, ro=ro, t1=t1, t2=t2, edges=edges, faulty=set(faulty_qubits))


def t5_embeddings(edges):
    """All ordered maps local 0..4 -> physical preserving the T5 edges (0,1) (1,2) (1,3) (3,4); hub = local 1."""
    adj = {}
    for a, b in edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    out = []
    for h in sorted(adj):
        nb = adj[h]
        if len(nb) < 3:
            continue
        for p0, p2, p3 in itertools.permutations(sorted(nb), 3):
            for p4 in sorted(adj[p3] - {h, p0, p2}):
                out.append((p0, h, p2, p3, p4))
    return out


def circuit_usage(progs, pinned_phys=PINNED_PHYS):
    """Summed CZ per local edge and 1q gates per local qubit over the delivered circuits (pinned placement)."""
    loc = {p: i for i, p in enumerate(pinned_phys)}
    cz = {e: 0 for e in T5_LOCAL_EDGES}
    oq = [0] * 5
    for prog in progs:
        for o in prog.flat():
            if o[0] == "g" and o[1] == "cz":
                a, b = sorted((loc[o[3][0]], loc[o[3][1]]))
                cz[(a, b)] += 1
            elif o[0] == "g" and o[1] in ("sx", "x") and o[3][0] in loc:
                oq[loc[o[3][0]]] += 1
    return cz, oq


def layout_rule(cal, usage, duration_s=42.7e-6, n_meas=8):
    """Apply the T5 rule.  Returns (ranked list of dict(phys, score), n_embeddings, n_excluded_by_reason)."""
    cz_use, oq_use = usage
    rows, excl = [], dict(faulty=0, cz_error=0, readout=0, missing=0)
    for emb in t5_embeddings(cal["edges"]):
        if any(q in cal["faulty"] for q in emb):
            excl["faulty"] += 1
            continue
        errs = [cal["cz"].get(tuple(sorted((emb[a], emb[b])))) for a, b in T5_LOCAL_EDGES]
        if any(e is None for e in errs):
            excl["missing"] += 1
            continue
        if max(errs) > CZ_ERR_MAX:
            excl["cz_error"] += 1
            continue
        if cal["ro"].get(emb[CONTROL], 1.0) > RO_ERR_MAX:
            excl["readout"] += 1
            continue
        s = 0.0
        for (a, b), n in cz_use.items():
            s += -n * math.log1p(-cal["cz"][tuple(sorted((emb[a], emb[b])))])
        for i, n in enumerate(oq_use):
            s += -n * math.log1p(-cal["sx"].get(emb[i], 1e-3))
        s += -n_meas * math.log1p(-cal["ro"][emb[CONTROL]])
        for q in emb:
            if q in cal["t1"] and q in cal["t2"]:
                s += duration_s * (0.5 / cal["t1"][q] + 0.5 / cal["t2"][q])
        rows.append((s, emb))
    rows.sort()
    return [dict(phys=list(e), score=float(s)) for s, e in rows], len(t5_embeddings(cal["edges"])), excl


def initial_layout_for(qc, phys, pinned_phys=PINNED_PHYS, n_physical=156):
    """Virtual qubit k of a delivered circuit ($k) -> physical; pinned qubit pinned_phys[i] -> phys[i]; the other
    (unused) virtual qubits go to the lowest free physical qubits."""
    m = {pinned_phys[i]: int(phys[i]) for i in range(len(phys))}
    free = iter(q for q in range(n_physical) if q not in set(m.values()))
    return [m[k] if k in m else next(free) for k in range(qc.num_qubits)]


def transpile_to(qc, backend, phys, level=1, seed=11, routing_method=None, use_initial_layout=True,
                 layout_method=None):
    from qiskit import transpile
    kw = dict(backend=backend, optimization_level=level, qubits_initially_zero=False, seed_transpiler=seed)
    if use_initial_layout:
        kw["initial_layout"] = initial_layout_for(qc, phys)
    if routing_method:
        kw["routing_method"] = routing_method
    if layout_method:
        kw["layout_method"] = layout_method
    return transpile(qc, **kw)
