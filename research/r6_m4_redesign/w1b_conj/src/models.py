"""Gate-cost models (W1b).  ALL costs are CZ counts of explicit native templates that are built and verified in
nativelib.py (no cost here is claimed to be the native optimum; minimality claims are always 'within the model').

Physical layouts (local qubits 0..4):
  T5    edges (0,1) (1,2) (1,3) (3,4), control at 1 (hub)
  path5 edges (0,1) (1,2) (2,3) (3,4), control at 2

Register models (uncontrolled 4-bit relabelings).  Model bit k <-> physical qubit REG[k] *while the relabeling runs*.
Some models first move the control qubit away with SWAPs (overhead counted, the SWAPs are undone afterwards):
  T5_hub      control stays on 1 (used as dirty helper)            REG = [0,2,3,4]
  T5_leaf0    SWAP(0,1) first: control -> 0, register on 1,2,3,4    REG = [1,2,3,4]   overhead 6 (3+3)
  T5_leaf4    SWAP(1,3),SWAP(3,4): control -> 4, register on 0..3   REG = [0,1,2,3]   overhead 12
  P5_center   control stays on 2                                     REG = [0,1,3,4]
  P5_end4     SWAP(2,3),SWAP(3,4): control -> 4, register on 0..3    REG = [0,1,2,3]   overhead 12
For the moved models the HOME register position of model bit k is HOME[k] (where the bit lives between blocks).

Template CZ costs used below
  CX on an edge 1; long-range CX over a path of length L with dirty intermediates 4(L-1) (exact for linear circuits,
  checked by BFS: L=2,3,4 -> 4,8,12).
  CCX on a 3-node path (any target): 7  (7-CZ CCX with target in the middle from qiskit, H-conjugated for other targets).
  CCX whose 3 qubits share a common neighbour h (dirty): 8  = RCCX(a,b->h) CX(h->t) RCCX^dag(a,b->h) CX(h->t).
  Other CCX: SWAP the odd qubit next to the other two (3 CZ per SWAP, undone afterwards) + 7.
"""
import itertools, json, os

LAYOUTS = {
    "T5": {"edges": [(0, 1), (1, 2), (1, 3), (3, 4)], "control": 1},
    "path5": {"edges": [(0, 1), (1, 2), (2, 3), (3, 4)], "control": 2},
}

def adj(layout):
    A = {q: set() for q in range(5)}
    for a, b in LAYOUTS[layout]["edges"]:
        A[a].add(b); A[b].add(a)
    return A

def dist(layout, u, v, avoid=()):
    from collections import deque
    A = adj(layout); D = {u: 0}; dq = deque([u])
    while dq:
        x = dq.popleft()
        for y in A[x]:
            if y not in D and y not in avoid:
                D[y] = D[x] + 1; dq.append(y)
    return D.get(v, 99)

# ---------------------------------------------------------------- register models
REGMODELS = {
    "T5_hub":    {"layout": "T5", "ctrl_pos": 1, "REG": [0, 2, 3, 4], "HOME": [0, 2, 3, 4], "overhead": 0,
                  "move_in": [], "move_out": []},
    "T5_leaf0":  {"layout": "T5", "ctrl_pos": 0, "REG": [1, 2, 3, 4], "HOME": [0, 2, 3, 4], "overhead": 6,
                  "move_in": [("swap", 0, 1)], "move_out": [("swap", 0, 1)]},
    "T5_leaf4":  {"layout": "T5", "ctrl_pos": 4, "REG": [0, 2, 1, 3], "HOME": [0, 2, 3, 4], "overhead": 12,
                  "move_in": [("swap", 1, 3), ("swap", 3, 4)], "move_out": [("swap", 3, 4), ("swap", 1, 3)]},
    "P5_center": {"layout": "path5", "ctrl_pos": 2, "REG": [0, 1, 3, 4], "HOME": [0, 1, 3, 4], "overhead": 0,
                  "move_in": [], "move_out": []},
    "P5_end4":   {"layout": "path5", "ctrl_pos": 4, "REG": [0, 1, 2, 3], "HOME": [0, 1, 3, 4], "overhead": 12,
                  "move_in": [("swap", 2, 3), ("swap", 3, 4)], "move_out": [("swap", 3, 4), ("swap", 2, 3)]},
}
# note T5_leaf4: after SWAP(1,3),SWAP(3,4) the bit from home 3 sits on 1 and the bit from home 4 sits on 3,
# so model bit k (home HOME[k]) sits on REG[k]: home0->0, home2->2, home3->1, home4->3.


def cx_cost(layout, u, v):
    L = dist(layout, u, v)
    return 1 if L == 1 else 4 * (L - 1)


CCX_PATH = 8  # permutation-free CCX/CCZ on a 3-node path (CNOT+phase optimum; 7 only with a residual SWAP)


def is_path(layout, s):
    A = adj(layout)
    return any(all(z in A[m] for z in set(s) - {m}) for m in s)


def swap_plan(layout, trip):
    """min number of edge SWAPs after which the qubits initially on `trip` sit on a 3-node path.
    Returns (nswaps, swaps, final positions of the trip qubits in the given order)."""
    from collections import deque
    trip = list(trip)
    start = tuple(trip)
    E = LAYOUTS[layout]["edges"]
    seen = {start: []}; dq = deque([start])
    while dq:
        st = dq.popleft()
        if is_path(layout, st):
            return len(seen[st]), seen[st], list(st)
        for (a, b) in E:
            nst = tuple(b if q == a else a if q == b else q for q in st)
            if nst not in seen:
                seen[nst] = seen[st] + [(a, b)]; dq.append(nst)
    return None


def ccx_options(layout, trip):
    """all template options (cost, descriptor) for an exact CCX on the unordered physical triple `trip`
    (any target: CCZ symmetry + H conjugation).  Every qubit outside the triple is a dirty helper."""
    A = adj(layout); trip = list(trip); opts = []
    if is_path(layout, trip):
        opts.append((CCX_PATH, ("path",)))
    for h in range(5):
        if h in trip:
            continue
        nb = [x for x in trip if x in A[h]]
        if len(nb) == 3:
            opts.append((8, ("hub", h)))
        elif len(nb) == 2:
            tp = [x for x in trip if x not in nb][0]
            opts.append((6 + 2 * cx_cost(layout, h, tp), ("hubbridge", h, tuple(nb), tp)))
    ns, sw, fin = swap_plan(layout, trip)
    opts.append((CCX_PATH + 6 * ns, ("swap", tuple(sw))))
    opts.sort(key=lambda o: o[0])
    return opts


def ccx_cost(layout, trip, ctrl_pos=None):
    return ccx_options(layout, trip)[0]


def regmodel_costs(name):
    m = REGMODELS[name]; lay = m["layout"]; R = m["REG"]
    cx = {}
    for i in range(4):
        for j in range(4):
            if i != j:
                cx[(i, j)] = cx_cost(lay, R[i], R[j])
    ccx = {}
    for a, b in itertools.combinations(range(4), 2):
        for t in range(4):
            if t in (a, b):
                continue
            c, how = ccx_cost(lay, (R[a], R[b], R[t]), m["ctrl_pos"])
            ccx[(a, b, t)] = c
    return cx, ccx


def write_regmodel(name, path):
    cx, ccx = regmodel_costs(name)
    with open(path, "w") as f:
        f.write(f"# register model {name}: model bit k on physical {REGMODELS[name]['REG']}\n")
        for (i, j), c in sorted(cx.items()):
            f.write(f"CX {i} {j} {c}\n")
        for (a, b, t), c in sorted(ccx.items()):
            f.write(f"CCX {a} {b} {t} {c}\n")


# ---------------------------------------------------------------- core models (control at home, register at HOME)
COREMODELS = {"T5": {"regmodel": "T5_hub"}, "path5": {"regmodel": "P5_center"}}


def controlled_costs(layout):
    """costs of controlled gates on the register (model bits = REG of the home register model)."""
    rm = REGMODELS[COREMODELS[layout]["regmodel"]]; R = rm["REG"]; c = LAYOUTS[layout]["control"]
    cxc = {k: cx_cost(layout, c, R[k]) for k in range(4)}
    ccxc = {}
    for i in range(4):
        for j in range(4):
            if i != j:
                ccxc[(i, j)] = ccx_cost(layout, (c, R[i], R[j]), c)[0]
    return cxc, ccxc


C3X_COST = {"T5": 18, "path5": 22}  # qiskit upper bounds (opt3, 30 seeds); only used if they help (they did not)


def write_coremodel(layout, path, with_c3x=True):
    rmname = COREMODELS[layout]["regmodel"]
    cx, ccx = regmodel_costs(rmname)
    cxc, ccxc = controlled_costs(layout)
    with open(path, "w") as f:
        f.write(f"# core model {layout}: register model {rmname}, control at {LAYOUTS[layout]['control']}\n")
        for (i, j), c in sorted(cx.items()):
            f.write(f"CX {i} {j} {c}\n")
        for (a, b, t), c in sorted(ccx.items()):
            f.write(f"CCX {a} {b} {t} {c}\n")
        for k, c in cxc.items():
            f.write(f"CX_C {k} {c}\n")
        for (i, j), c in ccxc.items():
            f.write(f"CCX_C {i} {j} {c}\n")
        if with_c3x:
            for a, b in itertools.combinations(range(4), 2):
                for t in range(4):
                    if t not in (a, b):
                        f.write(f"C3X_C {a} {b} {t} {C3X_COST[layout] + (0 if layout == 'T5' and 3 not in (a, b, t) else 6)}\n")


if __name__ == "__main__":
    os.makedirs("costs", exist_ok=True)
    summary = {}
    for n in REGMODELS:
        write_regmodel(n, f"costs/reg_{n}.txt")
        cx, ccx = regmodel_costs(n)
        summary[n] = {"cx": {f"{i}{j}": c for (i, j), c in cx.items()}, "ccx": {f"{a}{b}->{t}": c for (a, b, t), c in ccx.items()}}
    for lay in COREMODELS:
        write_coremodel(lay, f"costs/core_{lay}.txt")
        cxc, ccxc = controlled_costs(lay)
        summary["core_" + lay] = {"cx_c": cxc, "ccx_c": {f"{i}->{j}": c for (i, j), c in ccxc.items()}}
    print(json.dumps(summary, indent=0, default=str))
