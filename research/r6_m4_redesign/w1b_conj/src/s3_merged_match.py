"""L-merged step 1: for each cheap inner core g (encoding E_g = cycle of D_g), find cheap inner cores h whose D_h equals
D_g^k (k = 2, 4, 8) up to free symmetries (X-mask conjugation, layout automorphism).  Only public data involved
(no curve data at all here)."""
import json, sys, itertools
sys.path.insert(0, "src")
import w1b_common as W
lay = sys.argv[1]
AUT = {"T5": [(0, 1, 2, 3), (1, 0, 2, 3)], "path5": [(0, 1, 2, 3), (3, 2, 1, 0)]}[lay]   # model-bit automorphisms
cores = json.load(open(f"out/core_{lay}.json"))
rec = []
for gi, g in enumerate(cores["goals"]):
    if g.get("reconstruct_failed"):
        continue
    c = W.reconstruct_core(g); c["idx"] = gi; rec.append(c)
print("reconstructed", len(rec), "cost range", min(c["cost"] for c in rec), max(c["cost"] for c in rec))
def cyc11(D):
    return [c for c in W.cycles(D) if len(c) == 11][0]
def cyc_key(D):
    """canonical form of the 11-cycle (as a cyclic sequence) of D: rotate to start at min element."""
    c = cyc11(D); i = c.index(min(c)); return tuple(c[i:] + c[:i])
def power(D, k):
    out = list(range(16))
    for _ in range(k): out = W.compose(D, out)
    return out
def sym_variants(D):
    """all (Y, D') with D' = Y D Y^-1 for Y in X-masks x automorphisms; Y given as (aut, mask)."""
    out = []
    for a in AUT:
        P = W.bitperm(a)
        for m in range(16):
            Y = W.compose(W.xmask(m), P)
            out.append(((a, m), W.compose(Y, W.compose(D, W.inverse(Y)))))
    return out
index = {}
for c in rec:
    for (ym, Dv) in sym_variants(c["D"]):
        key = cyc_key(Dv)
        if key not in index or index[key][0] > c["cost"]:
            index[key] = (c["cost"], c["idx"], ym)
res = []
for g in rec:
    row = {"g": g["idx"], "cost": g["cost"]}
    tot = g["cost"]
    for k in (2, 4, 8, 10):
        key = cyc_key(power(g["D"], k))
        hit = index.get(key)
        row[f"k{k}"] = None if hit is None else {"cost": hit[0], "h": hit[1], "Y": hit[2]}
    res.append(row)
best = sorted(res, key=lambda r: sum((r[f"k{k}"]["cost"] if r[f"k{k}"] else 99) for k in (2, 4, 8)) + r["cost"])
for r in best[:10]:
    print(r)
print("n with all three powers matched:", sum(all(r[f"k{k}"] for k in (2, 4, 8)) for r in res))
json.dump(res, open(f"out/merged_match_{lay}.json", "w"))
