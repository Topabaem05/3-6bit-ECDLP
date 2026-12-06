"""V-synth step 4: recompute per-run CZ totals from the emitted block files with a d-free assembler.

The assembler receives only the public points G and Q, derives [2^j]G and [2^j]Q by EC doubling and selects the
block whose constant point matches (the key d is used here ONLY to generate the instance Q = [d]G and to label rows).
Also checks whether W1a's reported 'best run assignment' totals are backed by emitted block files.
Output: out/run_totals.json
"""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vs_lib as V

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
CONFIGS = [(2, 2), (2, 3), (3, 2), (3, 3), (3, 4), (4, 3), (4, 4)]


def lib_from(paths):
    lib = {}
    for p in paths:
        b = json.load(open(p))
        key = V.as_point(b["constant"]["point"])
        assert key not in lib, p
        lib[key] = b
    return lib


def compile_run(lib, Gp, Qp, ma, mb):
    consts = [V.double_n(Gp, ma - 1 - j) for j in range(ma)] + [V.double_n(Qp, mb - 1 - j) for j in range(mb)]
    return [lib[C] for C in consts]


res = {}
libs = {
    "W1a_common_T5": lib_from(glob.glob(f"{R6}/w1a_direct/blocks/common_T5/block_k*.json")),
    "W1a_common_path5": lib_from(glob.glob(f"{R6}/w1a_direct/blocks/common_path5/block_k*.json")),
    "W1b_lconj_T5": lib_from(glob.glob(f"{R6}/w1b_conj/blocks/lconj_T5_C*.json")),
    "W1b_lconj_path5": lib_from(glob.glob(f"{R6}/w1b_conj/blocks/lconj_path5_C*.json")),
}
for name, lib in libs.items():
    rqs = {tuple(b["register_qubits"]) for b in lib.values()}
    assert len(rqs) == 1, (name, rqs)
    tab = {}
    for ma, mb in CONFIGS:
        vals, deps = [], []
        for d in range(1, 11):
            Q = V.mul(d, V.G)  # instance generator only
            bl = compile_run(lib, V.G, Q, ma, mb)
            vals.append(sum(b["cz"] for b in bl))
            deps.append(sum(b["cz_depth"] for b in bl))
        tab[f"{ma},{mb}"] = {"cz_per_key": vals, "min": min(vals), "max": max(vals), "cz_depth_sum_min": min(deps),
                             "cz_depth_sum_max": max(deps)}
    res[name] = {"register_qubits": list(rqs.pop()), "runs": tab}
# L-merged totals from run files
for lay in ("T5", "path5"):
    tab = {}
    for ma, mb in CONFIGS:
        vals = []
        for d in range(1, 11):
            bl = json.load(open(f"{R6}/w1b_conj/blocks/lmerged_{lay}_m{ma}{mb}_d{d}.json"))
            vals.append(sum(b["cz"] for b in bl))
        tab[f"{ma},{mb}"] = {"cz_per_key": vals, "min": min(vals), "max": max(vals)}
    res[f"W1b_lmerged_{lay}"] = {"runs": tab}
# W1a reported best-run-assignment backed by files?
w1a = json.load(open(f"{R6}/w1a_direct/results.json"))
files = {}
for p in glob.glob(f"{R6}/w1a_direct/blocks/**/*.json", recursive=True):
    b = json.load(open(p))
    files.setdefault((b["layout"], tuple(b["register_qubits"])), set()).add(V.as_point(b["constant"]["point"]))
unbacked = []
for key, r in w1a["run_totals"].items():
    need = {V.mul(k, V.G) for k in r["a_consts_k"] + r["b_consts_k"]}
    have = files.get((r["layout"], tuple(r["run_assignment"])), set())
    if not need <= have:
        unbacked.append({"run": key, "run_assignment": r["run_assignment"], "reported_cz": r["cz_best_run_assignment"],
                         "common_assignment_cz": r["cz_common_assignment"]})
res["W1a_best_run_assignment_unbacked_by_files"] = {"count": len(unbacked), "of": len(w1a["run_totals"]),
                                                    "examples": unbacked[:8]}
# compare W1a reported common-assignment totals with recomputation
mism = []
for key, r in w1a["run_totals"].items():
    lay = r["layout"]; ma, mb, d = r["m_a"], r["m_b"], r["d"]
    mine = res[f"W1a_common_{lay}"]["runs"][f"{ma},{mb}"]["cz_per_key"][d - 1]
    if mine != r["cz_common_assignment"]:
        mism.append((key, mine, r["cz_common_assignment"]))
res["W1a_common_total_mismatches"] = mism
json.dump(res, open(os.path.join(OUT, "run_totals.json"), "w"), indent=1)
for name in list(libs) + ["W1b_lmerged_T5", "W1b_lmerged_path5"]:
    print(name, res[name].get("register_qubits"), {k: (v["min"], v["max"]) for k, v in res[name]["runs"].items()})
print("W1a best-run-assignment rows not backed by emitted files:", res["W1a_best_run_assignment_unbacked_by_files"]["count"],
      "of", len(w1a["run_totals"]))
print("examples", res["W1a_best_run_assignment_unbacked_by_files"]["examples"][:3])
print("W1a common total mismatches:", mism[:5])
