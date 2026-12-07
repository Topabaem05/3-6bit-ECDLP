"""s4_synth.py -- FR-C step 4: CZ estimates for controlled-translation blocks c-pi_C (policy L-direct, SPEC section 2)
with L = 4 (calibration on the R6 reference curve r = 11 against the measured W1a blocks; r = 13) and L = 5
(sample of constants for r = 17, 19, 23, 29, 31 on the canonical curves of s1).

Pipeline (own heuristic, one fixed recipe for every L so that the L = 4 calibration is meaningful):
  1. high-level candidates: random don't-care completion, uncontrolled XOR frame a (X gates, 0 CZ), bit-position
     relabelling sigma, forward or inverse direction (inverse circuit reversed), bidirectional or unidirectional
     transformation-based synthesis (MMD 2003) with early stop at the last used label;
  2. control lifting: choose the set of gates left UNcontrolled by meet-in-the-middle over a window of <= 32 gates
     so that the ordered product of uncontrolled gates is the identity on the used labels (c = 0 branch) -- the
     W1a/splitlib rule generalised to L bits; cost proxy = qiskit 2.6.3 all-to-all CZ count of each MCX;
  3. lowering: qiskit transpile(opt 3, qubits_initially_zero=False, basis rz/sx/x/cz) on the layout (control at the
     hub), several placements and seeds; the routing permutation is undone with explicit CX-triples (exact BFS swap
     sequence on the tree) followed by a routing-free opt-3 pass; final 2^(L+1) unitary verified exactly
     (one global phase on all used columns, unused labels only permuted among themselves).
No relative-phase Toffolis and no exact NCT search (W1a's two biggest gains) -> the L = 5 numbers are UPPER
estimates; the W1a/this-pipeline ratio at L = 4 gives the optimistic (W1a-level) estimate.

Output: out/s4_synth.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s4_synth.py [workers]
"""
import hashlib
import itertools
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fc_lib as F  # noqa: E402

BASIS = ["cz", "rz", "sx", "x"]
LAYOUTS = {
    # local edges; control = hub
    "T5": dict(n=5, edges=[(0, 1), (1, 2), (1, 3), (3, 4)], ctrl=1),
    "T6": dict(n=6, edges=[(0, 3), (0, 4), (1, 4), (1, 5), (2, 4)], ctrl=4),      # spider S(1,2,2), hub 4
    "T6b": dict(n=6, edges=[(0, 4), (1, 4), (2, 5), (3, 4), (3, 5)], ctrl=4),     # spider S(1,1,3), hub 4
}
N_HL = int(os.environ.get("FC_NHL", "300"))
K_LOW = int(os.environ.get("FC_KLOW", "8"))
N_PLACE = int(os.environ.get("FC_NPLACE", "4"))
N_SEED = int(os.environ.get("FC_NSEED", "2"))
WINDOW = 32


def seed_of(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


_COST = {}


def mcx_costs(n):
    """all-to-all CZ cost of an MCX with k controls on an n-qubit register (other qubits may serve as dirty
    ancillas): measured with the same transpiler settings."""
    if n in _COST:
        return _COST[n]
    from qiskit import QuantumCircuit, transpile
    from qiskit.circuit.library import MCXGate
    from qiskit.transpiler import CouplingMap
    cm = CouplingMap.from_full(n)
    c = {0: 0}
    for k in range(1, n):
        qc = QuantumCircuit(n)
        qc.append(MCXGate(k), list(range(k)) + [n - 1])
        best = min(transpile(qc, basis_gates=BASIS, coupling_map=cm, optimization_level=3,
                             qubits_initially_zero=False, seed_transpiler=s).count_ops().get("cz", 0) for s in range(3))
        c[k] = best
    _COST[n] = c
    return c


# ------------------------------------------------------------------ high-level candidates
def bitperm_int(x, s, L):
    """move bit i of x to position s[i]."""
    y = 0
    for i in range(L):
        if (x >> i) & 1:
            y |= 1 << s[i]
    return y


def make_candidate(pi_used, r, L, rng):
    N = 1 << L
    comp = rng.permutation(np.arange(r, N))
    f = np.concatenate([pi_used, comp]).astype(np.int64)
    a = int(rng.integers(N))
    s = list(rng.permutation(L))
    inv_dir = bool(rng.integers(2))
    bidir = bool(rng.random() < 0.75)
    # frame: register value y represents label y ^ a ... we synthesise pi' = X^a pi X^a, then relabel bits by s
    fa = np.array([f[x ^ a] ^ a for x in range(N)])
    sinv = [0] * L
    for i in range(L):
        sinv[s[i]] = i
    used_frame = sorted({x ^ a for x in range(r)})                       # frame values of used labels
    # relabel: g(x) = s(fa(s^-1 x))
    g = np.array([bitperm_int(fa[bitperm_int(x, sinv, L)], s, L) for x in range(N)])
    used = sorted(bitperm_int(x, s, L) for x in used_frame)
    target = g if not inv_dir else np.argsort(g)
    # MMD needs the used set to be {0..r-1}: relabel values by an order-preserving map? Not allowed (labels are
    # fixed).  Instead synthesise with full row processing when the used set is not an initial segment.
    init_seg = used == list(range(r))
    gates = F.mmd(target, L, r if init_seg else N, bidirectional=bidir)
    perm = F.circuit_perm(gates, L)
    ok = np.array_equal(perm[used], target[used]) and set(perm[used].tolist()) == set(used)
    if not ok:
        gates = F.mmd(target, L, N, bidirectional=bidir)
        perm = F.circuit_perm(gates, L)
        ok = np.array_equal(perm[used], target[used])
        assert ok
    if inv_dir:
        gates = list(reversed(gates))
    # map gates back to original bit positions: wire w -> s^-1(w)
    gates_orig = []
    for (cm, t) in gates:
        cm2 = 0
        for w in range(L):
            if (cm >> w) & 1:
                cm2 |= 1 << sinv[w]
        gates_orig.append((cm2, sinv[t]))
    return dict(gates=gates_orig, xor=a, completion=comp.tolist(), sigma=s, inverse=inv_dir, bidir=bidir,
                init_segment=init_seg)


def frame_perm_check(gates, a, pi_used, r, L):
    """X^a C X^a must equal pi on used labels."""
    N = 1 << L
    P = F.circuit_perm(gates, L)
    full = np.array([P[x ^ a] ^ a for x in range(N)])
    return np.array_equal(full[:r], pi_used)


def best_lift(gates, L, r, a, costs_u, costs_c):
    """MITM over a window of <= WINDOW gates: bit i of mask = gate i uncontrolled.  The c = 0 branch applies
    X^a (uncontrolled gates) X^a; identity on used labels <=> uncontrolled product identity on frame-used values."""
    m = len(gates)
    N = 1 << L
    used = np.array(sorted({x ^ a for x in range(r)}))
    tabs = [F.mct_table(cm, t, L) for (cm, t) in gates]
    sav = np.array([costs_c[F.popcount(cm) + 1] - costs_u[F.popcount(cm)] for (cm, t) in gates], dtype=np.int64)
    best = (0, 0)                                                       # (saving, mask)
    windows = [(0, min(m, WINDOW))]
    if m > WINDOW:
        windows += [(m - WINDOW, m), ((m - WINDOW) // 2, (m - WINDOW) // 2 + WINDOW)]
    for (lo, hi) in windows:
        h = (hi - lo) // 2
        mid = lo + h
        # left
        P = np.arange(N)[None, :]
        S = np.zeros(1, dtype=np.int64)
        for i in range(lo, mid):
            P = np.concatenate([P, tabs[i][P]])
            S = np.concatenate([S, S + sav[i]])
        Q = np.arange(N)[None, :]
        T = np.zeros(1, dtype=np.int64)
        for i in range(mid, hi):
            Q = np.concatenate([Q, tabs[i][Q]])
            T = np.concatenate([T, T + sav[i]])
        Qinv = np.argsort(Q, axis=1)
        kL = np.ascontiguousarray(P[:, used].astype(np.int8))
        kR = np.ascontiguousarray(Qinv[:, used].astype(np.int8))
        dR = {}
        bR = kR.view(np.dtype((np.void, kR.shape[1])))[:, 0]
        for idx in np.argsort(-T, kind="stable"):
            key = bR[idx].tobytes()
            if key not in dR:
                dR[key] = idx
        bL = kL.view(np.dtype((np.void, kL.shape[1])))[:, 0]
        for idx in np.argsort(-S, kind="stable"):
            key = bL[idx].tobytes()
            j = dR.get(key)
            if j is not None:
                tot = int(S[idx] + T[j])
                if tot > best[0]:
                    mask = 0
                    for b in range(mid - lo):
                        if (idx >> b) & 1:
                            mask |= 1 << (lo + b)
                    for b in range(hi - mid):
                        if (j >> b) & 1:
                            mask |= 1 << (mid + b)
                    best = (tot, mask)
                break  # S sorted descending: first match in this order is not necessarily best overall
        # full scan for the best combined saving (vectorised over left entries)
        keysR = np.array(list(dR.keys()), dtype=object)
        valsR = np.array([T[v] for v in dR.values()])
        lookup = dict(zip(dR.keys(), valsR))
        best_tot = best[0]
        best_pair = None
        for idx in range(len(S)):
            v = lookup.get(bL[idx].tobytes())
            if v is not None and S[idx] + v > best_tot:
                best_tot = int(S[idx] + v)
                best_pair = (idx, dR[bL[idx].tobytes()])
        if best_pair is not None:
            idx, j = best_pair
            mask = 0
            for b in range(mid - lo):
                if (idx >> b) & 1:
                    mask |= 1 << (lo + b)
            for b in range(hi - mid):
                if (j >> b) & 1:
                    mask |= 1 << (mid + b)
            best = (best_tot, mask)
    total_c = int(sum(costs_c[F.popcount(cm) + 1] for (cm, t) in gates))
    return total_c - best[0], best[1]


def lifted_check(gates, mask, a, pi_used, r, L):
    """simulate c-block on (L+1)-bit basis: control = bit L."""
    N = 1 << L
    for c in (0, 1):
        v = np.arange(N) ^ a
        for i, (cm, t) in enumerate(gates):
            if c == 1 or (mask >> i) & 1:
                v = F.mct_table(cm, t, L)[v]
        v = v ^ a
        want = pi_used if c == 1 else np.arange(r)
        if not np.array_equal(v[:r], want):
            return False
    return True


# ------------------------------------------------------------------ lowering
def swap_path(perm_cur, edges, n):
    """exact BFS: list of edges to swap so that qubit contents return to identity.  perm_cur[p] = virtual at p."""
    start = tuple(perm_cur)
    goal = tuple(range(n))
    if start == goal:
        return []
    from collections import deque
    prev = {start: None}
    dq = deque([start])
    while dq:
        s = dq.popleft()
        if s == goal:
            break
        for (x, y) in edges:
            t = list(s)
            t[x], t[y] = t[y], t[x]
            t = tuple(t)
            if t not in prev:
                prev[t] = (s, (x, y))
                dq.append(t)
    path = []
    s = goal
    while prev[s] is not None:
        s0, e = prev[s]
        path.append(e)
        s = s0
    return list(reversed(path))


def build_qc(gates, mask, a, L):
    from qiskit import QuantumCircuit
    from qiskit.circuit.library import MCXGate
    qc = QuantumCircuit(L + 1)
    for b in range(L):
        if (a >> b) & 1:
            qc.x(b)
    for i, (cm, t) in enumerate(gates):
        cs = [b for b in range(L) if (cm >> b) & 1]
        if not ((mask >> i) & 1):
            cs = cs + [L]
        if not cs:
            qc.x(t)
        else:
            qc.append(MCXGate(len(cs)), cs + [t])
    for b in range(L):
        if (a >> b) & 1:
            qc.x(b)
    return qc


def lower(qc, lay, placement, seed):
    from qiskit import QuantumCircuit, transpile
    from qiskit.transpiler import CouplingMap
    n = lay["n"]
    E = lay["edges"]
    cm = CouplingMap([list(e) for e in E] + [[b, a] for a, b in E])
    init = list(placement) + [lay["ctrl"]]          # virtual i -> physical
    tq = transpile(qc, basis_gates=BASIS, coupling_map=cm, optimization_level=3, initial_layout=init,
                   qubits_initially_zero=False, seed_transpiler=seed)
    final = tq.layout.final_index_layout() if tq.layout is not None else init
    phys = QuantumCircuit(n)
    for ins in tq.data:
        phys.append(ins.operation, [tq.find_bit(q).index for q in ins.qubits])
    # content map: physical p holds virtual v where final[v] = p ; we need virtual v back at init[v]
    cur = [None] * n
    for v in range(n):
        cur[final[v]] = init[v]                    # "token" = desired home position
    path = swap_path(cur, E, n)
    for (x, y) in path:
        phys.cx(x, y)
        phys.cx(y, x)
        phys.cx(x, y)
    if path:
        tq2 = transpile(phys, basis_gates=BASIS, coupling_map=cm, optimization_level=3,
                        initial_layout=list(range(n)), routing_method="none", qubits_initially_zero=False,
                        seed_transpiler=seed)
        if tq2.layout is not None and tq2.layout.final_index_layout() != list(range(n)):
            return None
        phys2 = QuantumCircuit(n)
        for ins in tq2.data:
            phys2.append(ins.operation, [tq2.find_bit(q).index for q in ins.qubits])
        phys = phys2
    return phys, len(path)


def verify(phys, lay, placement, pi_used, r, L):
    from qiskit.quantum_info import Operator
    U = Operator(phys).data
    n = lay["n"]
    ctrl = lay["ctrl"]

    def enc(c, l):
        idx = c << ctrl
        for i in range(L):
            if (l >> i) & 1:
                idx |= 1 << placement[i]
        return idx

    phase = None
    dev = 0.0
    for c in (0, 1):
        for l in range(1 << L):
            col = U[:, enc(c, l)]
            if l < r:
                want = enc(c, int(pi_used[l]) if c else l)
                if phase is None:
                    phase = col[want] / abs(col[want])
                e = np.zeros(1 << n, complex)
                e[want] = phase
                dev = max(dev, float(np.abs(col - e).max()))
            else:
                k = int(np.argmax(np.abs(col)))
                # must be an unused label with the same control value
                cc = (k >> ctrl) & 1
                ll = sum(((k >> placement[i]) & 1) << i for i in range(L))
                e = np.zeros(1 << n, complex)
                e[k] = phase
                bad = (cc != c) or (ll < r)
                dev = max(dev, float(np.abs(col - e).max()) + (1.0 if bad else 0.0))
    return dev


def cz_depth(phys):
    n = phys.num_qubits
    t = [0] * n
    for ins in phys.data:
        if ins.operation.name == "cz":
            a, b = [phys.find_bit(q).index for q in ins.qubits]
            m = max(t[a], t[b]) + 1
            t[a] = t[b] = m
    return max(t)


def job(args):
    tag, p, a_, b_, G, k, layout = args
    t0 = time.time()
    C = F.Curve(p, a_, b_, G)
    r = C.n
    L = (r - 1).bit_length()
    lay = LAYOUTS[layout]
    assert lay["n"] == L + 1
    pi_used = C.perm(C.mul(k))
    rng = np.random.default_rng(seed_of(f"{tag}|{k}|{layout}"))
    cu = mcx_costs(L)            # uncontrolled: register-only MCX (L qubits + the control as possible dirty anc.)
    cu = mcx_costs(L + 1)
    cc = mcx_costs(L + 1)
    hl = []
    for _ in range(N_HL):
        cand = make_candidate(pi_used, r, L, rng)
        assert frame_perm_check(cand["gates"], cand["xor"], pi_used, r, L)
        cost, mask = best_lift(cand["gates"], L, r, cand["xor"], cu, cc)
        assert lifted_check(cand["gates"], mask, cand["xor"], pi_used, r, L)
        nfull = int(sum(cc[F.popcount(cm) + 1] for (cm, t) in cand["gates"]))
        hl.append(dict(proxy=cost, proxy_fullcontrol=nfull, ngates=len(cand["gates"]), mask=mask, **cand))
    hl.sort(key=lambda d: d["proxy"])
    lows = []
    others = [q for q in range(lay["n"]) if q != lay["ctrl"]]
    places = [list(x) for x in itertools.permutations(others)]
    rng.shuffle(places)
    best = None
    for ci, cand in enumerate(hl[:K_LOW]):
        qc = build_qc(cand["gates"], cand["mask"], cand["xor"], L)
        for pl in places[:N_PLACE]:
            for s in range(N_SEED):
                res = lower(qc, lay, pl, s)
                if res is None:
                    continue
                phys, nsw = res
                ncz = phys.count_ops().get("cz", 0)
                lows.append(dict(cand=ci, placement=pl, seed=s, cz=ncz, restore_swaps=nsw))
                if best is None or ncz < best[0]:
                    best = (ncz, phys, pl, ci)
    dev = verify(best[1], lay, best[2], pi_used, r, L)
    czs = sorted(x["cz"] for x in lows)
    ops = best[1].count_ops()
    return dict(tag=tag, curve=dict(p=p, a=a_, b=b_, G=list(C.G)), r=r, L=L, k=k, constant=list(C.mul(k)),
                layout=layout, best_cz=best[0], best_cz_depth=cz_depth(best[1]), best_sx=int(ops.get("sx", 0)),
                best_x=int(ops.get("x", 0)), verify_max_dev=dev, verified=bool(dev < 1e-9),
                lowered_cz_quartiles=[czs[0], czs[len(czs) // 4], czs[len(czs) // 2], czs[3 * len(czs) // 4], czs[-1]],
                n_lowered=len(lows),
                proxy_best=hl[0]["proxy"], proxy_median=hl[len(hl) // 2]["proxy"],
                proxy_fullcontrol_best=min(h["proxy_fullcontrol"] for h in hl),
                ngates_best=hl[0]["ngates"], ngates_median=sorted(h["ngates"] for h in hl)[len(hl) // 2],
                mcx_cost_table={str(kk): v for kk, v in cc.items()}, sec=time.time() - t0)


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    cat = json.load(open(os.path.join(HERE, "out", "s1_catalog.json")))
    jobs = []
    for k in range(1, 6):
        jobs.append(("ref11", 7, 2, 6, (1, 3), k, "T5"))
    c13 = cat["canonical"]["13"]
    for k in range(1, 7):
        jobs.append(("can13", c13["p"], c13["a"], c13["b"], tuple(c13["G"]), k, "T5"))
    for r in (17, 19, 23, 29, 31):
        c = cat["canonical"][str(r)]
        for k in (1, 2, 3):
            jobs.append((f"can{r}", c["p"], c["a"], c["b"], tuple(c["G"]), k, "T6"))
    c31 = cat["canonical"]["31"]
    jobs.append(("can31", c31["p"], c31["a"], c31["b"], tuple(c31["G"]), 1, "T6b"))
    t0 = time.time()
    with Pool(workers) as pool:
        res = pool.map(job, jobs, chunksize=1)
    out = dict(settings=dict(N_HL=N_HL, K_LOW=K_LOW, N_PLACE=N_PLACE, N_SEED=N_SEED, WINDOW=WINDOW),
               layouts=LAYOUTS, results=res, sec=time.time() - t0)
    with open(os.path.join(HERE, "out", "s4_synth.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    for x in res:
        print(f"{x['tag']} k={x['k']} {x['layout']} L={x['L']} best={x['best_cz']} depth={x['best_cz_depth']} "
              f"q={x['lowered_cz_quartiles']} proxy={x['proxy_best']}/{x['proxy_median']} full={x['proxy_fullcontrol_best']} "
              f"ngates={x['ngates_best']}/{x['ngates_median']} ver={x['verified']} {x['sec']:.0f}s")


if __name__ == "__main__":
    main()
