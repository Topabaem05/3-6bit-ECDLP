"""probe (exact MITM) the cost of L-conj relabelings sigma_C for C=[k]G, all rotations, one core, pi=id."""
import json, sys, time
sys.path.insert(0, "src")
import w1b_common as W
lay, model, S, E, k = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
cores = json.load(open(f"out/core_{lay}.json"))
g = [x for x in cores["goals"] if x["cost"] == cores["min_cost"]][0]
core = W.reconstruct_core(g)
D = core["D"]; s0 = core["S"][0]; enc = [s0]
for j in range(10): enc.append(D[enc[-1]])
C = W.ec_mul(k, W.G); logC = W.log_table(C); mult = W.multiples_labels(C)
P = W.bitperm((0, 1, 2, 3)); qs = []
for rho in range(11):
    sig = [-1] * 16
    for l in range(11): sig[P[l]] = enc[(logC[l] + rho) % 11]
    tau = [-1] * 16
    for j in range(11): tau[core["A"][enc[j]]] = P[mult[(j - rho) % 11]]
    qs.append((f"sig_r{rho}", sig)); qs.append((f"tau_r{rho}", tau))
t = time.time()
d, res = W.run_wbfs4(f"costs/reg_{model}.txt", S, E, qs, threads=12)
print(model, "decides", d["decides_up_to"], "build", d["build_sec"], "wall", round(time.time() - t, 1))
for n, r in res.items(): print(n, r.get("cost"), r.get("lower_bound"), r.get("sec"))
