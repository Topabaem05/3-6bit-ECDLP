"""L-merged (W1b, STRUCTURE-EXPOSING; SPEC s1 disclosure applies): every stage block is the SAME minimal inner core K
(exact optimum of the core model) acting in a per-stage frame; consecutive frames are linked by uncontrolled relabelings.

Frames (state f <-> lexicographic label), with E = cycle of D_K (E(m+1) = D_K(E(m))), mask = X-shift so that state 0
is O in the very first frame:
  stage s with constant C_s (a-stages: [2^j]G built from G only; b-stages: [2^j]Q built from Q only):
     frame_in_s[E(i + r_s) ^ mask] = label([i] C_s)        (multiples of C_s enumerated from C_s alone)
     frame_out_s = frame_in_s o A_K^-1                       (the c=0 branch of K applies A_K)
  relabel between stages s -> s+1:  R = frame_in_{s+1}^-1 o frame_out_s  (tables only; dc free)
     inside one register this table only depends on delta = r_{s+1} - 2 r_s, so the same optimal R* is reused;
  transition (last a-stage -> first b-stage): T = frame_in_b^-1 o frame_out_a  (tables only; NO log_G(Q), no d);
     it equals "multiply by d^-1" in the encoding, i.e. d is readable from the circuit (Smolin-Smith-Vargo class).
Each relabeling is merged as a prefix into the following stage block (block frame_in = previous frame_out).

usage: s4_lmerged.py <layout> select|final
"""
import itertools, json, os, sys, time, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1b_common as W  # noqa: E402
import models as MD  # noqa: E402

LAY = sys.argv[1]; PHASE = sys.argv[2]
CFG = {
    "T5": {"models": {"T5_hub": (44, 18), "T5_leaf0": (30, 14), "T5_leaf4": (28, 12)}, "select_model": ("T5_leaf4", 28, 10)},
    "path5": {"models": {"P5_center": (54, 18), "P5_end4": (30, 14)}, "select_model": ("P5_end4", 30, 10)},
}[LAY]
CONFIGS = [(2, 2), (2, 3), (3, 2), (3, 3), (3, 4), (4, 3), (4, 4)]


def load_core(idx):
    cores = json.load(open(os.path.join(W.OUT, f"core_{LAY}.json")))
    return W.reconstruct_core(cores["goals"][idx])


def enc_of(core):
    D = core["D"]; E = [core["S"][0]]
    for _ in range(10):
        E.append(D[E[-1]])
    return E


def R_table(core, delta):
    E = enc_of(core); A = core["A"]; t = [-1] * 16
    for m in range(11):
        t[A[E[m]]] = E[(2 * m + delta) % 11]
    return t


def run_queries(model, S, Eb, queries, nocirc=False):
    inp = "".join(f"Q {n} " + " ".join(map(str, t)) + "\n" for n, t in queries)
    args = [W.WBFS4, f"costs/reg_{model}.txt", str(S), str(Eb), "12"] + (["nocirc"] if nocirc else [])
    p = subprocess.run(args, input=inp, capture_output=True, text=True, cwd=W.ROOT)
    if p.returncode:
        raise RuntimeError(p.stderr[-3000:])
    d = json.loads(p.stdout)
    return d, {r["name"]: r for r in d["results"]}


def best_over_models(names_tables):
    """run all register models on the given tables; return name -> best option dict."""
    allres = {}
    for model, (S, Eb) in CFG["models"].items():
        d, res = run_queries(model, S, Eb, names_tables)
        allres[model] = (d["decides_up_to"], res)
    out = {}
    for n, _ in names_tables:
        opts = []; lbs = []
        for model, (dec, res) in allres.items():
            r = res[n]; ov = MD.REGMODELS[model]["overhead"]
            if r.get("cost") is not None:
                opts.append((r["cost"] + ov, model, r))
                lbs.append(r["cost"] + ov if r.get("exact") else dec + 1 + ov)
            else:
                lbs.append(r["lower_bound"] + ov)
        opts.sort(key=lambda o: o[0])
        if not opts:
            out[n] = None; continue
        c, model, r = opts[0]
        out[n] = {"cost_eff": c, "model": model, "model_cost": r["cost"], "exact_in_model": r.get("exact"),
                  "lower_bound_eff": min(lbs), "circuit": r.get("circuit")}
    return out


# ---------------------------------------------------------------- frames (public tables only)
def frame_in_table(core, C, r, mask):
    """frame_in[f] = label; uses only the stage constant C (multiples of C)."""
    E = enc_of(core); mult = W.multiples_labels(C)
    fr = [None] * 16
    for i in range(11):
        fr[E[(i + r) % 11] ^ mask] = mult[i]
    dc = [s for s in range(16) if fr[s] is None]
    for n, s in enumerate(sorted(dc)):
        fr[s] = 11 + n
    return fr


def frame_out_table(core, fin, mask):
    A = core["A"]; Ainv = W.inverse(A)
    # state f (after the block) = X_mask A X_mask (f0)  ->  frame_out[f] = frame_in[f0]
    return [fin[Ainv[f ^ mask] ^ mask] for f in range(16)]


def relabel_table(fout_prev, fin_next):
    """uncontrolled relabel (model states): f -> g with fin_next[g] = fout_prev[f] for used labels; dc -> -1."""
    inv = {lab: g for g, lab in enumerate(fin_next)}
    return [inv[fout_prev[f]] if fout_prev[f] <= 10 else -1 for f in range(16)]


def compile_run(core, mask, delta, Gpt, Qpt, ma, mb, rb_choice):
    """stage list for one run: constants from G (a) and Q (b) by EC doubling; frames; relabel tables.
    Only G and Q are inputs (no d).  rb_choice: rotation of the first b-frame."""
    stages = []
    consts_a = [W.ec_mul(2 ** j, Gpt) for j in range(ma - 1, -1, -1)]
    consts_b = [W.ec_mul(2 ** j, Qpt) for j in range(mb - 1, -1, -1)]
    r = 0
    prev_out = None
    for reg, consts in (("a", consts_a), ("b", consts_b)):
        for jj, C in enumerate(consts):
            if reg == "a" and jj == 0:
                r = 0
            elif reg == "b" and jj == 0:
                r = rb_choice
            else:
                r = (2 * r + delta) % 11
            fin = frame_in_table(core, C, r, mask)
            fout = frame_out_table(core, fin, mask)
            rel = None if prev_out is None else relabel_table(prev_out, fin)
            stages.append({"reg": reg, "j": len(consts) - 1 - jj, "C": C, "r": r, "frame_in_core": fin, "frame_out": fout,
                           "relabel_in": rel, "frame_in_block": prev_out if prev_out is not None else fin})
            prev_out = fout
    return stages


def key_instances():
    """INSTANCE GENERATOR (campaign side, not compiler): Q = [d]G for the 10 keys.  The compiler only receives Q."""
    return {d: W.ec_mul(d, W.G) for d in range(1, 11)}


if __name__ == "__main__" and PHASE == "select":
    cores = json.load(open(os.path.join(W.OUT, f"core_{LAY}.json")))
    mins = [i for i, g in enumerate(cores["goals"]) if g["cost"] == cores["min_cost"]][:12]
    model, S, Eb = CFG["select_model"]
    qs = []
    for ci in mins:
        core = load_core(ci)
        for dl in range(11):
            qs.append((f"c{ci}_d{dl}", R_table(core, dl)))
    d, res = run_queries(model, S, Eb, qs, nocirc=True)
    big = d["decides_up_to"] + 31
    sc = []
    for ci in mins:
        vals = [(big if res[f"c{ci}_d{dl}"]["cost"] is None else res[f"c{ci}_d{dl}"]["cost"], dl) for dl in range(11)]
        sc.append((min(vals), ci))
    sc.sort()
    print("best (R cost, delta), core:", sc[:6])
    json.dump({"ranked": [[v[0][0], v[0][1], v[1]] for v in sc], "model": model}, open(os.path.join(W.OUT, f"lmerged_{LAY}_select.json"), "w"))

if __name__ == "__main__" and PHASE == "final":
    sel = json.load(open(os.path.join(W.OUT, f"lmerged_{LAY}_select.json")))
    cands = sel["ranked"][:3]
    # exact-ish R* for the top candidates across all models and all delta
    qs = []
    for (_, _, ci) in cands:
        core = load_core(ci)
        for dl in range(11):
            qs.append((f"c{ci}_d{dl}", R_table(core, dl)))
    best = best_over_models(qs)
    choice = None
    for (_, _, ci) in cands:
        for dl in range(11):
            b = best[f"c{ci}_d{dl}"]
            if b is not None and (choice is None or b["cost_eff"] < choice[0]):
                choice = (b["cost_eff"], ci, dl, b)
    Rcost, ci, delta, Rbest = choice
    core = load_core(ci)
    E = enc_of(core)
    mask = E[0]  # first a-frame uses r = 0: state E(0)^mask = 0 <-> O
    print("chosen core", ci, "delta", delta, "R*", Rcost, Rbest["model"])
    # transitions for every (config, key): choose r_b (11) minimising T cost (tables only)
    inst = key_instances()
    tq = []
    for (ma, mb) in CONFIGS:
        for d, Q in inst.items():
            for rb in range(11):
                st = compile_run(core, mask, delta, W.G, Q, ma, mb, rb)
                first_b = [s for s in st if s["reg"] == "b"][0]
                tq.append((f"T_{ma}{mb}_d{d}_rb{rb}", first_b["relabel_in"]))
    # stage 1 (choice of r_b, tables only): fast model, no circuits
    uniq = {}
    for n, t in tq:
        uniq.setdefault(tuple(t), []).append(n)
    tq_u = [(f"u{i}", list(t)) for i, t in enumerate(uniq)]
    print("transition tables", len(tq), "unique", len(tq_u), flush=True)
    smodel, sS, sE = CFG["select_model"]
    dsel, rsel = run_queries(smodel, sS, sE, tq_u, nocirc=True)
    big = dsel["decides_up_to"] + 31
    fast = {}
    for i, (t, names) in enumerate(uniq.items()):
        for n in names:
            fast[n] = big if rsel[f"u{i}"]["cost"] is None else rsel[f"u{i}"]["cost"]
    chosen = {}
    for (ma, mb) in CONFIGS:
        for d in inst:
            rb = min(range(11), key=lambda r: (fast[f"T_{ma}{mb}_d{d}_rb{r}"], r))
            chosen[(ma, mb, d)] = rb
    # stage 2: chosen transitions in all register models with circuits
    tq2 = {}
    for (ma, mb, d), rb in chosen.items():
        n = f"T_{ma}{mb}_d{d}_rb{rb}"
        tq2[tuple(dict(tq)[n])] = tq2.get(tuple(dict(tq)[n]), []) + [n]
    tq2_u = [(f"v{i}", list(t)) for i, t in enumerate(tq2)]
    print("stage-2 unique transitions", len(tq2_u), flush=True)
    tb2 = best_over_models(tq2_u)
    tbest = {}
    for i, (t, names) in enumerate(tq2.items()):
        for n in names:
            tbest[n] = tb2[f"v{i}"]
    # also the R relabel inside registers must use the chosen delta (same table for every boundary): check identity
    out = {"layout": LAY, "core_index": ci, "core_cost_model": core["cost"], "delta": delta, "mask": mask,
           "encoding_E": E, "A_core": core["A"], "R": {k: v for k, v in Rbest.items()}, "runs": {}}
    for (ma, mb) in CONFIGS:
        for d, Q in inst.items():
            rb = chosen[(ma, mb, d)]
            out["runs"][f"{ma}{mb}_d{d}"] = {"m_a": ma, "m_b": mb, "key_d": d, "rb": rb, "T": tbest[f"T_{ma}{mb}_d{d}_rb{rb}"]}
    json.dump(out, open(os.path.join(W.OUT, f"lmerged_{LAY}_final.json"), "w"), indent=1)
    print("saved")
