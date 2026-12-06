"""probe: typical exact cost of L-conj relabelings in each register model (sample)."""
import json, sys, random
sys.path.insert(0, "src")
import w1b_common as W
cores = json.load(open("out/core_T5.json"))
mincost = cores["min_cost"]
g = [x for x in cores["goals"] if x["cost"] == mincost][0]
core = W.reconstruct_core(g)
print("core cost", core["cost"], "S'", core["S"], "A", core["A"])
D = core["D"]; s0 = core["S"][0]
enc = [s0]
for j in range(10): enc.append(D[enc[-1]])
qs = []
random.seed(1)
for k in range(1, 11):
    C = W.ec_mul(k, W.G)
    logC = W.log_table(C); mult = W.multiples_labels(C)
    for pi in [(0, 1, 2, 3), (2, 3, 0, 1)]:
        P = W.bitperm(pi)
        for rho in range(0, 11, 5):
            sig = [-1] * 16
            for l in range(11):
                sig[P[l]] = enc[(logC[l] + rho) % 11]
            tau = [-1] * 16
            for j in range(11):
                tau[core["A"][enc[j]]] = P[mult[(j - rho) % 11]]
            qs.append((f"sig_k{k}_pi{''.join(map(str,pi))}_r{rho}", sig))
            qs.append((f"tau_k{k}_pi{''.join(map(str,pi))}_r{rho}", tau))
model = sys.argv[1]; S = int(sys.argv[2])
d, res = W.run_wbfs4(f"costs/reg_{model}.txt", S, 0, qs, threads=8)
vals = [r["cost"] for r in res.values()]
vals2=sorted(v for v in vals if v is not None); print(vals2)
print(model, "decides", d["decides_up_to"], "found", sum(v is not None for v in vals), "of", len(vals),
      "min/med/max", min(v for v in vals if v is not None), sorted(v for v in vals if v is not None)[len(vals)//2 if all(v is not None for v in vals) else 0], max(v for v in vals if v is not None))
