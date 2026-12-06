"""s1_verify_assemble.py -- (a) independent exact re-verification of every block in the four libraries,
(b) d-agnostic assembly of every policy x layout x (m_a, m_b) x key circuit, frame-chain checks, noiseless dmsim
record distribution vs W2 ideal_joint (TVD <= 1e-12 required), (c) hybrid assignment table, (d) negative controls,
(e) save ops JSON circuits for d* = 7 (all designs) and for all keys of the focus designs.

Output: out/s1_blocks.json, out/s1_noiseless.json, out/s1_assign_table.json, circuits/ops/*.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s1_verify_assemble.py
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w4lib as W  # noqa: E402

t0 = time.time()
OUT = os.path.join(W.HERE, "out")
CIRC = os.path.join(W.HERE, "circuits", "ops")
os.makedirs(CIRC, exist_ok=True)

# ---------------------------------------------------------------- (a) blocks
blk_res = {}
worst = {}
for name, lib in (("W1a", W.lib_w1a()), ("W1b", W.lib_w1b()), ("W1c", W.lib_w1c())):
    devs, fails, dus = [], [], []
    for key, b in lib.items():
        v = W.verify_block(b)
        devs.append(v["max_abs_dev"])
        dus.append(v["unitary_builder_diff"])
        if not v["ok"]:
            fails.append(str(key))
    blk_res[name] = dict(n=len(lib), max_abs_dev=float(max(devs)), n_fail=len(fails), fails=fails[:20],
                         max_unitary_builder_diff=float(max(dus)))
# L-merged lists
devs, fails, n = [], [], 0
for lay in W.LAYOUTS:
    for (ma, mb) in W.CONFIGS:
        for d in range(1, 11):
            for b in W.lmerged_blocks(lay, ma, mb, d):
                v = W.verify_block(b)
                n += 1
                devs.append(v["max_abs_dev"])
                if not v["ok"]:
                    fails.append(f"{lay}|{ma}{mb}|d{d}|{b['stage']}")
blk_res["W1b-L-merged"] = dict(n=n, max_abs_dev=float(max(devs)), n_fail=len(fails), fails=fails[:20])
# verifier negative controls
b0 = W.lib_w1a()[("T5", W.ec_mul(1, W.G), (4, 2, 3, 0))]
neg = {}
bad = dict(b0, ops=[o for i, o in enumerate(b0["ops"]) if not (o[0] == "cz" and i == next(j for j, x in enumerate(b0["ops"]) if x[0] == "cz"))])
neg["drop_first_cz"] = W.verify_block(bad)["max_abs_dev"]
bad = dict(b0, constant={"point": list(W.ec_mul(2, W.G))})
neg["wrong_constant"] = W.verify_block(bad)["max_abs_dev"]
bad = dict(b0, ops=b0["ops"] + [("rz", b0["register_qubits"][0], 0.3)])
neg["extra_relative_phase_rz0.3"] = W.verify_block(bad)["max_abs_dev"]
c0 = W.lib_w1c()[("T5", 4, 3, (0, 2, 3, 4))]
bad = dict(c0, domain=list(range(11)))
neg["R_block_checked_on_full_domain"] = W.verify_block(bad)["max_abs_dev"]
blk_res["verifier_negative_controls"] = neg
print("blocks", json.dumps(blk_res, indent=0)[:1500], flush=True)

# ---------------------------------------------------------------- (b) assembly + noiseless
FOCUS_ALLKEYS = {("H-direct", "T5"), ("H-direct", "path5"), ("L-direct", "T5")}
rows = []
maxtvd = 0.0
for pol in W.POLICIES:
    for lay in W.LAYOUTS:
        for (ma, mb) in W.CONFIGS:
            for d in range(1, 11):
                c = W.build(pol, lay, d, ma, mb)
                Puv, P256 = W.noiseless_uv(c["ops"], ma, mb)
                tv = W.tvd(Puv, W.D.ideal_joint(d, ma, mb))
                maxtvd = max(maxtvd, tv)
                r = dict(policy=pol, layout=lay, ma=ma, mb=mb, d=d, cz=c["cz"], cz_depth=c["cz_depth"], n_sx_x=c["n_sx_x"],
                         register_qubits=c["register_qubits"], stage_cz=[s["cz"] for s in c["stages"]],
                         stage_src=[s["source"] for s in c["stages"]], tvd_noiseless_vs_ideal=tv,
                         total_prob=float(P256.sum()))
                rows.append(r)
                save = (d == 7) or ((pol, lay) in FOCUS_ALLKEYS and (ma, mb) in W.FOCUS)
                if save:
                    fn = f"{pol}_{lay}_m{ma}{mb}_d{d}.json"
                    meta = dict(policy=pol, policy_text=W.POLICY_TEXT[pol], layout=lay, m_a=ma, m_b=mb,
                                public_input={"G": list(W.G), "Q": list(W.ec_mul(d, W.G))},
                                key_d_for_evaluation_only=d, register_qubits=c["register_qubits"],
                                control=W.LAYOUTS[lay]["control"], cz=c["cz"], cz_depth=c["cz_depth"], stages=c["stages"],
                                record_convention="ca[i] -> record bit i, cb[i] -> record bit 4+i",
                                noiseless_tvd_vs_ideal=tv, generator="research/r6_m4_redesign/w4_eval/s1_verify_assemble.py",
                                ops=W.ops_jsonable(c["ops"]))
                    if pol == "L-merged":
                        meta["disclosure"] = ("L-merged is STRUCTURE-EXPOSING: the a->b transition block equals multiplication "
                                              "by d^-1 mod 11 in the encoding, so d is readable from the circuit (compiled-Shor "
                                              "class, SPEC section 1). Lower bound only, not a cryptanalytic demonstration.")
                    with open(os.path.join(CIRC, fn), "w") as fh:
                        json.dump(meta, fh, separators=(",", ":"))
print("assembled", len(rows), "max TVD", maxtvd, flush=True)
assert maxtvd <= 1e-12, maxtvd

# ---------------------------------------------------------------- (c) hybrid assignment table (H-direct), per config/key
assign_tab = {}
la, lc = W.lib_w1a(), W.lib_w1c()
for lay in W.LAYOUTS:
    for (ma, mb) in W.CONFIGS:
        for d in range(1, 11):
            Q = W.ec_mul(d, W.G)
            A, B = W.stage_constants(Q, ma, mb)
            tab = []
            for a in W.assignments(lay):
                ab = [lc.get((lay, ma, k, a)) or la[(lay, A[k], a)] for k in range(ma)]
                bb = [la[(lay, C, a)] for C in B]
                tab.append(dict(assign=list(a), cz=sum(b["cz"] for b in ab + bb), a_cz=[b["cz"] for b in ab],
                                a_src=[b["source"] for b in ab], b_cz=[b["cz"] for b in bb]))
            tab.sort(key=lambda t: t["cz"])
            assign_tab[f"{lay}|{ma},{mb}|d={d}"] = dict(best=tab[0], worst=tab[-1], n=len(tab),
                                                        common_W1a_T5=[t for t in tab if t["assign"] in ([4, 2, 3, 0], [4, 0, 3, 1])])

# ---------------------------------------------------------------- (d) circuit-level negative controls
negc = {}
c = W.build("H-direct", "T5", 7, 4, 4)
# wrong b-stage constant (use the block of [1]G for every b-stage)
ab = c["blocks"][:4]
bb = [W.lib_w1a()[("T5", W.ec_mul(1, W.G), tuple(c["register_qubits"]))]] * 4
ops, _ = W.assemble(ab, bb, "T5")
negc["wrong_b_constants_tvd"] = W.tvd(W.noiseless_uv(ops, 4, 4)[0], W.D.ideal_joint(7, 4, 4))
# R-variant a1 replaced by the m_a=3 a1 block (other domain/constant)
ab2 = list(ab)
ab2[1] = W.lib_w1c()[("T5", 3, 1, tuple(c["register_qubits"]))]
ops, _ = W.assemble(ab2, c["blocks"][4:], "T5")
negc["wrong_R_block_tvd"] = W.tvd(W.noiseless_uv(ops, 4, 4)[0], W.D.ideal_joint(7, 4, 4))
# compile-time G<->Q swap: equals P_{d^-1}
Q = W.ec_mul(7, W.G)
A, B = W.stage_constants(Q, 4, 4)
lib = W.lib_w1a()
a = tuple(c["register_qubits"])
ops, _ = W.assemble([lib[("T5", C, a)] for C in B], [lib[("T5", C, a)] for C in A], "T5")
Pswap = W.noiseless_uv(ops, 4, 4)[0]
negc["GQ_swap_tvd_vs_P7"] = W.tvd(Pswap, W.D.ideal_joint(7, 4, 4))
negc["GQ_swap_tvd_vs_P_dinv(8)"] = W.tvd(Pswap, W.D.ideal_joint(W.D.inverse_mod(7), 4, 4))
# MSB-first misreading
P256 = W.noiseless_uv(c["ops"], 4, 4)[1]
negc["msb_first_misread_tvd"] = W.tvd(W.dmsim.record_to_uv(P256, lsb_first=False), W.D.ideal_joint(7, 4, 4))
# missing correction
ops_nc = [o for o in c["ops"] if not (o[0] == "if" and o[2][0][0] == "rz")]
negc["no_phase_corrections_tvd"] = W.tvd(W.noiseless_uv(ops_nc, 4, 4)[0], W.D.ideal_joint(7, 4, 4))
print("negative controls", negc, flush=True)

summary = dict(n_circuits=len(rows), max_tvd=maxtvd, by_design={})
for r in rows:
    k = f"{r['policy']}|{r['layout']}|{r['ma']},{r['mb']}"
    s = summary["by_design"].setdefault(k, dict(cz=[], cz_depth=[], tvd=0.0, assign=[]))
    s["cz"].append(r["cz"])
    s["cz_depth"].append(r["cz_depth"])
    s["assign"].append(r["register_qubits"])
    s["tvd"] = max(s["tvd"], r["tvd_noiseless_vs_ideal"])
for k, s in summary["by_design"].items():
    s["cz_min"], s["cz_max"], s["cz_d7"] = min(s["cz"]), max(s["cz"]), s["cz"][6]
    s["cz_depth_d7"] = s["cz_depth"][6]
W.dumpj(dict(blocks=blk_res, sec=time.time() - t0), os.path.join(OUT, "s1_blocks.json"))
W.dumpj(dict(summary=summary, rows=rows, negative_controls=negc), os.path.join(OUT, "s1_noiseless.json"))
W.dumpj(assign_tab, os.path.join(OUT, "s1_assign_table.json"))
for k, s in summary["by_design"].items():
    print(f"{k:28s} CZ d7 {s['cz_d7']:5d}  range {s['cz_min']}-{s['cz_max']}  depth d7 {s['cz_depth_d7']}  tvd {s['tvd']:.1e}")
print("sec", time.time() - t0)
