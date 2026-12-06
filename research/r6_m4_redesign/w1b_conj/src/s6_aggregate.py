"""Aggregate W1b results: per-stage tables and per-run totals for every (m_a, m_b) and key d; writes out/aggregate.json.
The run compiler for L-conj only receives (G, Q): constants [2^j]G, [2^j]Q by EC doubling, block looked up by POINT.
key d appears only in the instance generator (Q = [d]G) used to enumerate the campaign."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1b_common as W  # noqa: E402

CONFIGS = [(2, 2), (2, 3), (3, 2), (3, 3), (3, 4), (4, 3), (4, 4)]
BLK = os.path.join(W.ROOT, "blocks")


def lconj_library(lay):
    lib = {}
    for k in range(1, 11):
        p = os.path.join(BLK, f"lconj_{lay}_C{k}.json")
        if os.path.exists(p):
            b = json.load(open(p)); lib[tuple(b["constant"]["point"])] = b
    return lib


def compile_lconj_run(lib, Gpt, Qpt, ma, mb):
    """d-agnostic: constants by doubling G and Q; blocks looked up by point."""
    consts = [W.ec_mul(2 ** j, Gpt) for j in range(ma - 1, -1, -1)] + [W.ec_mul(2 ** j, Qpt) for j in range(mb - 1, -1, -1)]
    return [lib[tuple(C)] for C in consts]


def main():
    inst = {d: W.ec_mul(d, W.G) for d in range(1, 11)}   # instance generator (campaign side)
    agg = {"lconj": {}, "lmerged": {}}
    for lay in ("T5", "path5"):
        lib = lconj_library(lay)
        if len(lib) == 10:
            per_stage = {f"[{k}]G": {"point": list(W.ec_mul(k, W.G)), "cz": lib[tuple(W.ec_mul(k, W.G))]["cz"],
                                     "cz_depth": lib[tuple(W.ec_mul(k, W.G))]["cz_depth"],
                                     "parts": lib[tuple(W.ec_mul(k, W.G))]["parts_cz"]} for k in range(1, 11)}
            runs = {}
            for (ma, mb) in CONFIGS:
                for d, Q in inst.items():
                    bl = compile_lconj_run(lib, W.G, Q, ma, mb)
                    runs[f"{ma}{mb}_d{d}"] = {"m_a": ma, "m_b": mb, "key_d": d, "total_cz": sum(b["cz"] for b in bl),
                                              "sum_block_cz_depth": sum(b["cz_depth"] for b in bl), "per_stage_cz": [b["cz"] for b in bl]}
            agg["lconj"][lay] = {"per_stage": per_stage, "runs": runs}
        p = os.path.join(W.OUT, f"blocks_lmerged_{lay}_summary.json")
        if os.path.exists(p):
            agg["lmerged"][lay] = {"runs": json.load(open(p))}
    # config summaries (min / mean / max over keys)
    for pol in ("lconj", "lmerged"):
        for lay, v in agg[pol].items():
            cs = {}
            for (ma, mb) in CONFIGS:
                vals = [v["runs"][f"{ma}{mb}_d{d}"]["total_cz"] for d in range(1, 11)]
                deps = [v["runs"][f"{ma}{mb}_d{d}"]["sum_block_cz_depth"] for d in range(1, 11)]
                cs[f"{ma}{mb}"] = {"min": min(vals), "mean": sum(vals) / 10, "max": max(vals), "per_key": vals,
                                   "depth_min": min(deps), "depth_max": max(deps)}
            v["config_summary"] = cs
    json.dump(agg, open(os.path.join(W.OUT, "aggregate.json"), "w"), indent=1)
    for pol in ("lconj", "lmerged"):
        for lay, v in agg[pol].items():
            print(pol, lay, {k: (x["min"], round(x["mean"], 1), x["max"]) for k, x in v["config_summary"].items()})


if __name__ == "__main__":
    main()
