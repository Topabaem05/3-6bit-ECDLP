"""Build, clean up (qiskit opt3 on the fixed layout, accepted only if exactly verified and cheaper), verify (SPEC s2)
and write stage blocks for L-conj and L-merged.

usage: s5_blocks.py lconj <layout>      -> blocks/lconj_<layout>_C<k>.json  (key-independent, one per constant [k]G)
       s5_blocks.py lmerged <layout>    -> blocks/lmerged_<layout>_m<ma><mb>_d<d>.json (list of stage blocks per run)
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1b_common as W  # noqa: E402
import models as MD  # noqa: E402
import lowering as LW  # noqa: E402

POLICY, LAY = sys.argv[1], sys.argv[2]
GEN = os.path.abspath(__file__)
BLK = os.path.join(W.ROOT, "blocks")
os.makedirs(BLK, exist_ok=True)
CTRL = MD.LAYOUTS[LAY]["control"]
HOME = MD.REGMODELS[MD.COREMODELS[LAY]["regmodel"]]["REG"]
IDF = list(range(16))
_CLEAN = {}


def finish(ops, regq, fin, fout, C):
    """verify raw ops; try qiskit cleanup; keep the cheaper verified version."""
    v = LW.verify_block(ops, CTRL, regq, fin, fout, C)
    assert v["ok"], ("raw block failed verification", v)
    assert LW.check_edges(ops, LAY)
    best, bv, how = ops, v, "templates"
    key = tuple(ops)
    if key not in _CLEAN:
        try:
            _CLEAN[key] = LW.qiskit_cleanup(ops, LAY, seeds=range(3))
        except Exception as e:  # noqa
            _CLEAN[key] = None
    o2 = _CLEAN[key]
    if o2 is not None and LW.check_edges(o2, LAY):
        v2 = LW.verify_block(o2, CTRL, regq, fin, fout, C)
        if v2["ok"] and (LW.cz_count(o2), LW.cz_depth(o2)) < (LW.cz_count(ops), LW.cz_depth(ops)):
            best, bv, how = o2, v2, "templates + qiskit opt3 cleanup (fixed layout, qubits_initially_zero=False)"
    return best, bv, how, LW.cz_count(ops)


def model_ops_to_state_frame(circ, model):
    return LW.lower_regcircuit(circ, model) if circ else []


if POLICY == "lconj":
    R = json.load(open(os.path.join(W.OUT, f"lconj_{LAY}_final.json")))
    cores = json.load(open(os.path.join(W.OUT, f"core_{LAY}.json")))
    core = W.reconstruct_core(cores["goals"][R["core_index"]])
    core_ops = LW.lower_core(core["ops"], LAY)
    pi = R["pi"]; regq = [HOME[pi[i]] for i in range(4)]
    summary = {}
    for k in range(1, 11):
        pc = R["per_constant"][str(k)]
        C = tuple(pc["C"])
        s_ops = model_ops_to_state_frame(pc["sigma"]["circuit"], pc["sigma"]["model"])
        t_ops = model_ops_to_state_frame(pc["tau"]["circuit"], pc["tau"]["model"])
        ops = s_ops + core_ops + t_ops
        best, v, how, raw = finish(ops, regq, IDF, IDF, C)
        blk = LW.block_json("L-conj", None, f"C=[{k}]G", C, f"[{k}]G", LAY, regq, IDF, IDF, best, v, GEN, extra={
            "parts_cz": {"sigma": LW.cz_count(s_ops), "core": LW.cz_count(core_ops), "tau": LW.cz_count(t_ops), "raw_total": raw},
            "parts_model": {"sigma_model": pc["sigma"]["model"], "tau_model": pc["tau"]["model"], "rho": pc["rho"],
                            "sigma_lower_bound_eff": pc["sigma"]["lower_bound_eff"], "tau_lower_bound_eff": pc["tau"]["lower_bound_eff"],
                            "sigma_exact_in_model": pc["sigma"]["exact"], "tau_exact_in_model": pc["tau"]["exact"],
                            "core_cost_model_proved_min": core["cost"]},
            "lowering": how, "note": "key-independent: the block depends only on its constant C (log_C by enumerating multiples of C)"})
        json.dump(blk, open(os.path.join(BLK, f"lconj_{LAY}_C{k}.json"), "w"))
        summary[k] = {"cz": blk["cz"], "cz_depth": blk["cz_depth"], "raw": raw, "dev": v["max_abs_dev"], "parts": blk["parts_cz"]}
        print(k, summary[k], flush=True)
    json.dump(summary, open(os.path.join(W.OUT, f"blocks_lconj_{LAY}_summary.json"), "w"), indent=1)

elif POLICY == "lmerged":
    _argv = sys.argv; sys.argv = [_argv[0], LAY, 'none']
    import s4_lmerged as LM  # noqa: E402
    sys.argv = _argv
    R = json.load(open(os.path.join(W.OUT, f"lmerged_{LAY}_final.json")))
    cores = json.load(open(os.path.join(W.OUT, f"core_{LAY}.json")))
    core = W.reconstruct_core(cores["goals"][R["core_index"]])
    mask = R["mask"]; delta = R["delta"]
    mx = [("x", HOME[q]) for q in range(4) if mask >> q & 1]
    core_ops = mx + LW.lower_core(core["ops"], LAY) + mx
    regq = HOME[:]  # model bit k on HOME[k]; frames are tables in model-state coordinates
    R_ops = LW.lower_regcircuit(R["R"]["circuit"], R["R"]["model"])
    inst = LM.key_instances()
    cache = {}
    summary = {}
    for (ma, mb) in LM.CONFIGS:
        for d, Q in inst.items():
            run = R["runs"][f"{ma}{mb}_d{d}"]
            stages = LM.compile_run(core, mask, delta, W.G, Q, ma, mb, run["rb"])   # compiler sees G, Q only
            blocks = []
            for st in stages:
                if st["relabel_in"] is None:
                    pre = []; kind = "core"
                elif st["reg"] == "b" and st["j"] == mb - 1:
                    pre = LW.lower_regcircuit(run["T"]["circuit"], run["T"]["model"]); kind = "T+core"
                else:
                    pre = R_ops; kind = "R+core"
                fin = st["frame_in_block"]; fout = st["frame_out"]
                ops = pre + core_ops
                ck = (kind, tuple(fin), tuple(fout), tuple(st["C"]))
                if ck not in cache:
                    cache[ck] = finish(ops, regq, fin, fout, st["C"])
                best, v, how, raw = cache[ck]
                Cname = f"[{2 ** st['j']}]{'G' if st['reg'] == 'a' else 'Q'}"
                blk = LW.block_json("L-merged", d if kind == "T+core" or st["reg"] == "b" else None, f"{st['reg']}{ma - 1 - st['j'] if st['reg'] == 'a' else mb - 1 - st['j']}",
                                    st["C"], Cname, LAY, regq, fin, fout, best, v, GEN, extra={
                                        "contains": kind, "parts_cz": {"prefix_relabel": LW.cz_count(pre), "core": LW.cz_count(core_ops), "raw_total": raw},
                                        "lowering": how,
                                        "disclosure": "L-merged is structure-exposing: the a->b transition equals multiplication by d^-1 in the encoding; d is readable from the circuit (compiled-Shor class). Not a cryptanalytic demonstration."})
                blocks.append(blk)
            json.dump(blocks, open(os.path.join(BLK, f"lmerged_{LAY}_m{ma}{mb}_d{d}.json"), "w"))
            tot = sum(b["cz"] for b in blocks)
            summary[f"{ma}{mb}_d{d}"] = {"m_a": ma, "m_b": mb, "key_d": d, "total_cz": tot,
                                         "sum_block_cz_depth": sum(b["cz_depth"] for b in blocks),
                                         "per_stage_cz": [b["cz"] for b in blocks], "T_cz": blocks[ma]["parts_cz"]["prefix_relabel"],
                                         "max_dev": max(b["verified"]["max_abs_dev"] for b in blocks)}
            print(ma, mb, d, tot, [b["cz"] for b in blocks], flush=True)
    json.dump(summary, open(os.path.join(W.OUT, f"blocks_lmerged_{LAY}_summary.json"), "w"), indent=1)
