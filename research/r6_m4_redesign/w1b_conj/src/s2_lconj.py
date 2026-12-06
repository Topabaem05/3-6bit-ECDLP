"""L-conj (W1b): stage block for constant C = tau_C . K . sigma_C with
   K       = a minimal inner controlled core (exact Dijkstra in the core model, out/core_<layout>.json),
   sigma_C = relabeling lex label l -> E(log_C(P_l) + rho)   (E = cycle of D = A^-1 B of K, rho free, completion free)
   tau_C   = sigma_C^-1 A^-1 on used states (completion free).
Each block uses only its own constant C (log_C by enumerating multiples of C).  Frames are lexicographic (identity).
Relabelings are synthesised exactly in register cost models (wbfs4: Dijkstra ball + meet-in-the-middle); values above
the decided radius are verified upper bounds with the stated lower bound.

usage: s2_lconj.py <layout> <phase>   phase = select | final
"""
import itertools, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1b_common as W  # noqa: E402
import models as MD  # noqa: E402

LAY = sys.argv[1]; PHASE = sys.argv[2]
CFG = {
    "T5": {"models": {"T5_hub": (44, 18), "T5_leaf0": (30, 14), "T5_leaf4": (28, 12)}, "select_model": ("T5_leaf4", 28, 10)},
    "path5": {"models": {"P5_center": (54, 18), "P5_end4": (30, 14)}, "select_model": ("P5_end4", 30, 10)},
}[LAY]
HOME = MD.REGMODELS[MD.COREMODELS[LAY]["regmodel"]]["REG"]
OUTF = os.path.join(W.OUT, f"lconj_{LAY}_{PHASE}.json")


def load_core(idx):
    cores = json.load(open(os.path.join(W.OUT, f"core_{LAY}.json")))
    return W.reconstruct_core(cores["goals"][idx])


def tables(core, pi, k, rho):
    """sigma and tau query tables (model-bit coordinates) for constant [k]G (only C is used)."""
    D = core["D"]; s0 = core["S"][0]; E = [s0]
    for _ in range(10):
        E.append(D[E[-1]])
    C = W.ec_mul(k, W.G)
    logC = W.log_table(C); mult = W.multiples_labels(C)
    P = W.bitperm(pi)
    sig = [-1] * 16
    for l in range(11):
        sig[P[l]] = E[(logC[l] + rho) % 11]
    tau = [-1] * 16
    for j in range(11):
        tau[core["A"][E[j]]] = P[mult[(j - rho) % 11]]
    return sig, tau


def run_queries(model, S, E, queries, nocirc=False):
    import subprocess
    inp = "".join(f"Q {n} " + " ".join(map(str, t)) + "\n" for n, t in queries)
    args = [W.WBFS4, f"costs/reg_{model}.txt", str(S), str(E), "12"] + (["nocirc"] if nocirc else [])
    p = subprocess.run(args, input=inp, capture_output=True, text=True, cwd=W.ROOT)
    if p.returncode:
        raise RuntimeError(p.stderr[-3000:])
    d = json.loads(p.stdout)
    return d, {r["name"]: r for r in d["results"]}


def eff(r, model):
    """effective cost incl. control-move overhead; (upper, lower)."""
    ov = MD.REGMODELS[model]["overhead"]
    if r.get("cost") is None:
        return (None, r["lower_bound"] + ov)
    lo = r["cost"] if r.get("exact") else None
    return (r["cost"] + ov, lo)


if PHASE == "select":
    # rank (core, pi) by sum over constants of min_rho (sigma + tau) in ONE register model with small E (upper bounds)
    model, S, E = CFG["select_model"]
    cores = json.load(open(os.path.join(W.OUT, f"core_{LAY}.json")))
    mins = [i for i, g in enumerate(cores["goals"]) if g["cost"] == cores["min_cost"]]
    core_ids = mins[:int(os.environ.get("W1B_NCORES", "2"))]
    ks = [int(x) for x in os.environ.get("W1B_KS", "1,2,3").split(",")]
    qs = []; meta = {}
    for ci in core_ids:
        core = load_core(ci)
        for pi in itertools.permutations(range(4)):
            for k in ks:
                for rho in range(11):
                    s, t = tables(core, pi, k, rho)
                    n = f"c{ci}_p{''.join(map(str, pi))}_k{k}_r{rho}"
                    qs.append((n + "_s", s)); qs.append((n + "_t", t))
    t0 = time.time()
    d, res = run_queries(model, S, E, qs, nocirc=True)
    print("queries", len(qs), "sec", round(time.time() - t0, 1), "decides", d["decides_up_to"])
    big = d["decides_up_to"] + 1 + 30
    score = {}
    for ci in core_ids:
        for pi in itertools.permutations(range(4)):
            tot = 0
            for k in ks:
                best = 10 ** 9
                for rho in range(11):
                    n = f"c{ci}_p{''.join(map(str, pi))}_k{k}_r{rho}"
                    a = big if res[n + "_s"]["cost"] is None else res[n + "_s"]["cost"]; b = big if res[n + "_t"]["cost"] is None else res[n + "_t"]["cost"]
                    best = min(best, a + b)
                tot += best
            score[(ci, pi)] = tot
    ranked = sorted(score.items(), key=lambda kv: kv[1])
    print("best (core, pi):", ranked[:8])
    json.dump({"model": model, "S": S, "E": E, "ks": ks, "ranked": [[list(map(str, k)), v] for k, v in ranked]}, open(OUTF, "w"), indent=0)

elif PHASE == "final":
    sel = json.load(open(os.path.join(W.OUT, f"lconj_{LAY}_select.json")))
    (ci_s, pi_s), _ = sel["ranked"][0]
    ci = int(ci_s); pi = tuple(int(x) for x in pi_s.strip("()").split(","))
    core = load_core(ci)
    print("chosen core", ci, "cost", core["cost"], "pi", pi)
    qs = []
    for k in range(1, 11):
        for rho in range(11):
            s, t = tables(core, pi, k, rho)
            qs.append((f"k{k}_r{rho}_s", s)); qs.append((f"k{k}_r{rho}_t", t))
    allres = {}
    for model, (S, E) in CFG["models"].items():
        t0 = time.time()
        d, res = run_queries(model, S, E, qs)
        allres[model] = {"decides_up_to": d["decides_up_to"], "S": S, "E": E, "res": res}
        print(model, "done", round(time.time() - t0, 1), "s, decides", d["decides_up_to"])
    out = {"layout": LAY, "core_index": ci, "core_cost_model": core["cost"], "pi": pi,
           "register_qubits": [HOME[pi[i]] for i in range(4)], "per_constant": {}}
    for k in range(1, 11):
        C = W.ec_mul(k, W.G)
        best = None
        for rho in range(11):
            cand = {}
            for part in ("s", "t"):
                opts = []
                for model in CFG["models"]:
                    r = allres[model]["res"][f"k{k}_r{rho}_{part}"]
                    up, lo = eff(r, model)
                    opts.append((up if up is not None else 10 ** 6, model, r, lo))
                opts.sort(key=lambda o: o[0])
                # lower bound over all models = min over models of their individual lower bounds
                lbs = []
                for model in CFG["models"]:
                    r = allres[model]["res"][f"k{k}_r{rho}_{part}"]
                    ov = MD.REGMODELS[model]["overhead"]
                    if r.get("cost") is not None and r.get("exact"):
                        lbs.append(r["cost"] + ov)
                    elif r.get("cost") is not None:
                        lbs.append(allres[model]["decides_up_to"] + 1 + ov)
                    else:
                        lbs.append(r["lower_bound"] + ov)
                cand[part] = (opts[0], min(lbs))
            tot = cand["s"][0][0] + cand["t"][0][0]
            if best is None or tot < best[0]:
                best = (tot, rho, cand)
        tot, rho, cand = best
        out["per_constant"][str(k)] = {
            "C": list(C), "rho": rho, "relabel_upper": tot,
            "sigma": {"model": cand["s"][0][1], "cost_eff": cand["s"][0][0], "lower_bound_eff": cand["s"][1],
                      "circuit": cand["s"][0][2].get("circuit"), "model_cost": cand["s"][0][2].get("cost"), "exact": cand["s"][0][2].get("exact")},
            "tau": {"model": cand["t"][0][1], "cost_eff": cand["t"][0][0], "lower_bound_eff": cand["t"][1],
                    "circuit": cand["t"][0][2].get("circuit"), "model_cost": cand["t"][0][2].get("cost"), "exact": cand["t"][0][2].get("exact")},
        }
        print(k, C, "rho", rho, "sigma", cand["s"][0][0], cand["s"][0][1], "tau", cand["t"][0][0], cand["t"][0][1], "stage model total", tot + core["cost"])
    out["models"] = {m: {"S": v["S"], "E": v["E"], "decides_up_to": v["decides_up_to"]} for m, v in allres.items()}
    json.dump(out, open(OUTF, "w"), indent=1)
