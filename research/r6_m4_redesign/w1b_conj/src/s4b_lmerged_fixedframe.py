"""L-merged, task-literal FIXED-FRAME variant (for comparison): one frame per register
   F_a: state E(i)^mask <-> label([i]G)   (G only),   F_b: state E(i+r_b)^mask <-> label([i]Q)   (Q only)
with complete controlled cores c-(+2^j) = W^-1 A^-1 . K . W  (W conjugates D_K to D_K^(2^j) on the encoding,
rotation and don't-care completion free), and the transition T = F_b^-1 o F_a (tables only).
Costs are register-model costs (verified circuits from wbfs4, effective = incl. control-move overhead) + the core.
usage: s4b_lmerged_fixedframe.py <layout>"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_argv = sys.argv; sys.argv = [_argv[0], _argv[1], "none"]
import s4_lmerged as LM  # noqa: E402
sys.argv = _argv
import w1b_common as W  # noqa: E402
import lowering as LW  # noqa: E402
import models as MD  # noqa: E402

LAY = sys.argv[1]
fin = json.load(open(os.path.join(W.OUT, f"lmerged_{LAY}_final.json")))
core = LM.load_core(fin["core_index"]); E = LM.enc_of(core); A = core["A"]; mask = fin["mask"]
qs = []
for k in (1, 2, 4, 8):
    for r in range(11):
        # W: E(i) -> E(k*i + r) conjugates D (E(i)->E(i+1)) to ... we need D_target = D^k in frame E:
        # complete core c-D^k = Wout . K . Win with Win^-1 D Win = D^k  <=>  Win(E(k i + r')) = E(i + r'')  (any rotation)
        # choose Win: E(k*i) -> E(i + r)  (on S), dc free
        Win = [-1] * 16
        for i in range(11):
            Win[E[(k * i) % 11] ^ mask] = E[(i + r) % 11] ^ mask
        # with the X-mask conjugated core K' = X K X: A' = X A X
        Ap = [A[f ^ mask] ^ mask for f in range(16)]
        Winv = W.inverse([x if x >= 0 else 0 for x in Win])  # only used on used states below
        Wout = [-1] * 16
        for i in range(11):
            s_in = E[(k * i) % 11] ^ mask           # frame state
            s_core = E[(i + r) % 11] ^ mask         # after Win
            Wout[Ap[s_core]] = s_in                 # c=0 branch must return to s_in
        qs.append((f"k{k}_r{r}_in", Win)); qs.append((f"k{k}_r{r}_out", Wout))
best = LM.best_over_models(qs)
res = {}
for k in (1, 2, 4, 8):
    opts = []
    for r in range(11):
        bi, bo = best[f"k{k}_r{r}_in"], best[f"k{k}_r{r}_out"]
        if bi is None or bo is None:
            continue
        opts.append((bi["cost_eff"] + bo["cost_eff"], r, bi["cost_eff"], bo["cost_eff"], bi["lower_bound_eff"] + bo["lower_bound_eff"]))
    opts.sort()
    tot, r, ci, co, lb = opts[0]
    res[k] = {"complete_core_upper": tot + core["cost"], "Win": ci, "Wout": co, "relabel_lower_bound": lb, "rotation": r}
    print("k", k, res[k], flush=True)
# transition per key (fixed frames): T: E(i)^m (F_a, [i]G) -> E(i' + r_b)^m with [i']Q = [i]G ; tables only
inst = LM.key_instances()
tq = []
for d, Q in inst.items():
    fa = LM.frame_in_table(core, W.G, 0, mask)
    for rb in range(11):
        fb = LM.frame_in_table(core, Q, rb, mask)
        tq.append((f"d{d}_rb{rb}", LM.relabel_table(fa, fb)))
tb = LM.best_over_models(tq)
T = {}
for d in inst:
    o = min((tb[f"d{d}_rb{rb}"]["cost_eff"], rb) for rb in range(11) if tb[f"d{d}_rb{rb}"])
    T[d] = {"cost": o[0], "rb": o[1]}
print("T", T)
runs = {}
for (ma, mb) in LM.CONFIGS:
    for d in inst:
        tot = sum(res[2 ** j]["complete_core_upper"] for j in range(ma)) + sum(res[2 ** j]["complete_core_upper"] for j in range(mb)) + T[d]["cost"]
        runs[f"{ma}{mb}_d{d}"] = tot
json.dump({"layout": LAY, "core_index": fin["core_index"], "complete_cores": res, "T": T, "runs_total_model_cost": runs,
           "note": "model costs of verified register-model circuits + proved-minimal inner core; not lowered/cleaned"},
          open(os.path.join(W.OUT, f"lmerged_fixedframe_{LAY}.json"), "w"), indent=1)
