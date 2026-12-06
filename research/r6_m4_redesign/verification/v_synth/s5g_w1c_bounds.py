"""V-synth step 5g: rigorous lower bounds for the W1c R-variant blocks, compared with W1c's 'min' labels.

For a tree layout and any input operator restricted to the domain: U P_D = e^{i phi} W_D (W_D = SPEC map on the
domain columns, zero elsewhere).  OSR is submultiplicative, so OSR_e(U) >= OSR_e(W_D) / OSR_e(P_D) and
#CZ(e) >= ceil(log2(OSR_e(W_D) / OSR_e(P_D))).  Summed over the tree edges this is a valid lower bound for every
circuit over {rz, sx, x, cz} on the layout.  For a0 (domain {O}) it equals the size of the Steiner tree joining the
control with the qubits that must flip.
Output: out/w1c_bounds.json
"""
import json, math, os, sys
from collections import Counter
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vs_lib as V

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
EL = {"T5": [(0, 1), (1, 2), (1, 3), (3, 4)], "path5": [(0, 1), (1, 2), (2, 3), (3, 4)]}


def side(edges, e):
    adj = {q: set() for q in range(5)}
    for x, y in edges:
        if (x, y) != e:
            adj[x].add(y); adj[y].add(x)
    comp, st = {e[0]}, [e[0]]
    while st:
        z = st.pop()
        for w in adj[z]:
            if w not in comp:
                comp.add(w); st.append(w)
    return sorted(comp)


def osr(M, sideq):
    other = [q for q in range(5) if q not in sideq]
    T = M.reshape((2,) * 10)
    oa = lambda q: 4 - q
    ia = lambda q: 9 - q
    perm = [oa(q) for q in sideq] + [ia(q) for q in sideq] + [oa(q) for q in other] + [ia(q) for q in other]
    return int(np.linalg.matrix_rank(np.transpose(T, perm).reshape(1 << (2 * len(sideq)), -1)))


s1 = json.load(open(os.path.join(OUT, "blocks_check.json")))
rows = []
for rel, r in s1["w1c"].items():
    ma, k, lay, rq = r["m_a"], r["stage"], r["layout"], r["register_qubits"]
    ctl = 1 if lay == "T5" else 2
    D = V.domain_D(ma, k)
    pi = V.translation(V.a_constant(ma, k))
    W = np.zeros((32, 32)); P = np.zeros((32, 32))
    for c in (0, 1):
        for l in D:
            x = V.basis_index(c, l, ctl, rq)
            y = V.basis_index(c, pi[l] if c else l, ctl, rq)
            W[y, x] = 1; P[x, x] = 1
    lb = 0
    for e in EL[lay]:
        s = side(EL[lay], e)
        ratio = osr(W, s) / osr(P, s)
        lb += max(0, math.ceil(math.log2(ratio) - 1e-12))
    claimed_min = (r["search_status"] or "").startswith("min")
    rows.append({"file": rel, "m_a": ma, "stage": k, "layout": lay, "rq": rq, "cz": r["cz"], "rigorous_lb": lb,
                 "claimed_min": claimed_min, "lb_matches_cz": lb == r["cz"]})
summary = Counter()
for x in rows:
    summary[(x["m_a"] if x["stage"] else "any", f"a{x['stage']}", x["claimed_min"], x["lb_matches_cz"])] += 1
out = {"rows": rows, "summary": {str(k): v for k, v in sorted(summary.items(), key=str)}}
json.dump(out, open(os.path.join(OUT, "w1c_bounds.json"), "w"), indent=1)
for k, v in sorted(summary.items(), key=str):
    print("(m_a, stage, W1c says min, rigorous LB == CZ):", k, v)
a0 = [x for x in rows if x["stage"] == 0]
print("a0 blocks: CZ vs rigorous LB distribution:", Counter((x["cz"], x["rigorous_lb"]) for x in a0))
best = {}
for x in rows:
    key = (x["m_a"], x["stage"], x["layout"])
    if key not in best or x["cz"] < best[key]["cz"]:
        best[key] = x
for key, x in sorted(best.items()):
    print("best", key, "cz", x["cz"], "rigorous LB at that assignment", x["rigorous_lb"],
          "| min LB over all 24 assignments", min(y["rigorous_lb"] for y in rows if (y["m_a"], y["stage"], y["layout"]) == key))
