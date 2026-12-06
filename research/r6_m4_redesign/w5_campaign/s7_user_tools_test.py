"""s7_user_tools_test.py -- end-to-end test of user_tools/campaign_tools.py (nothing is submitted).
 (a) synthetic Heron-r2-like backend: layout() ranking, prepare() for the best layout (opt level 1), all 12 ISA
     circuits verified exactly;
 (b) Aer SamplerV2 (noiseless) for Job A (2 KATs x 4,096) and Job B (12 x N_T): export_tables -> analyze (blind,
     commitment) -> referee (unseal, verdicts, N_T);
 (c) table-level dry runs with NOISY data sampled from the s2 distributions of the final files: K-layered
     (A -> N_T -> B), K-median-x1.5 (A not certified -> A2 -> N_T), K-median-x2.5 (A, A2 not certified -> STOP),
     and an a/b record transposition injected into Job A (-> SWAP_ALARM -> STOP).
Output: out/s7_user_tools_test.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s7_user_tools_test.py
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "user_tools"))
import numpy as np  # noqa: E402
import w5lib as V  # noqa: E402
import campaign_tools as CT  # noqa: E402
from qiskit_aer.primitives import SamplerV2  # noqa: E402

t0 = time.time()
OUT = os.path.join(HERE, "out")
SEALED = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
KAT_IDS = sorted(SEALED["kats"])
T_IDS = sorted(SEALED["targets"])
tmp = tempfile.mkdtemp(prefix="w5_s7_", dir=os.environ.get("TMPDIR", "/tmp"))
res = {}

# (a) layout + prepare
bk = CT.synthetic_backend()
lay = CT.layout(bk, top=3)
phys = lay["ranked"][0]["phys_local0to4"]
isa, summ, rows = CT.prepare(bk, phys, out_dir=os.path.join(tmp, "isa"))
res["a_layout_prepare"] = dict(n_embeddings=lay["n_embeddings"], chosen=phys, prepare_summary=summ,
                               max_dP=max(max(r["max_abs_dP_dmsim"], r["max_abs_dP_own"]) for r in rows))
print("prepare", summ, flush=True)


def flow_aer(ids, shots, stage, tag):
    pr = SamplerV2(seed=11).run([(isa[c],) for c in ids], shots=shots).result()
    tp = os.path.join(tmp, f"{tag}_tables.json")
    CT.export_tables(pr, ids, 4, 4, tp)
    dp = os.path.join(tmp, f"{tag}_decode.json")
    dec = CT.analyze(tp, dp, n_perm=200)
    d = json.load(open(dp))
    tabs = json.load(open(tp))["tables"]
    ref = CT.referee_kat(d, stage, tabs) if stage != "B" else dict(kat=CT.referee_kat(d, "B", tabs), targets=CT.referee_targets(d))
    return dict(commitment=dec["commitment_sha256"], perm_null=dec["permutation_null_certifications"], referee=ref)


# (b) noiseless Aer
rA = flow_aer(KAT_IDS, 4096, "A", "aerA")
NT = rA["referee"]["decision"].get("N_T")
rB = flow_aer(T_IDS + KAT_IDS, NT or 4096, "B", "aerB")
res["b_aer_noiseless"] = dict(jobA=rA, N_T=NT, jobB=dict(commitment=rB["commitment"], perm_null=rB["perm_null"],
                                                         kat=rB["referee"]["kat"]["decision"],
                                                         n_certified_correct=rB["referee"]["targets"]["n_certified_correct"],
                                                         n_false=rB["referee"]["targets"]["n_false"]))
print("aer A", rA["referee"]["decision"], "B", res["b_aer_noiseless"]["jobB"], flush=True)

# (c) noisy table-level dry runs
Z = np.load(os.path.join(OUT, "s2_dists.npz"))
key_of = {**{c: v["d"] for c, v in SEALED["targets"].items()}, **{c: v["k"] for c, v in SEALED["kats"].items()}}
rng = np.random.default_rng(2026)


def flow_tables(ids, N, scen, stage, tag, transform=None):
    tabs = {}
    for c in ids:
        P = Z[f"primary_m44|{key_of[c]}|{scen}"]
        t = rng.multinomial(N, P.ravel() / P.sum()).reshape(16, 16)
        tabs[c] = (t.T if transform == "transpose" else t).tolist()
    tp = os.path.join(tmp, f"{tag}_tables.json")
    json.dump(dict(ma=4, mb=4, tables=tabs), open(tp, "w"))
    dp = os.path.join(tmp, f"{tag}_decode.json")
    dec = CT.analyze(tp, dp, n_perm=200)
    d = json.load(open(dp))
    ref = CT.referee_kat(d, stage, tabs) if stage != "B" else dict(kat=CT.referee_kat(d, "B", tabs), targets=CT.referee_targets(d))
    return dict(perm_null_total=sum(dec["permutation_null_certifications"].values()), referee=ref)


runs = {}
for scen in ("K-layered", "K-median-x1.5", "K-median-x2.5"):
    path = []
    a = flow_tables(KAT_IDS, CT.N_A, scen, "A", f"{scen}_A")
    path.append(("A", a["referee"]["decision"]))
    dec = a["referee"]["decision"]
    if dec["action"] == "RUN_A2":
        a2 = flow_tables(KAT_IDS, CT.N_A2, scen, "A2", f"{scen}_A2")
        path.append(("A2", a2["referee"]["decision"]))
        dec = a2["referee"]["decision"]
    if dec["action"] == "RUN_B":
        b = flow_tables(T_IDS + KAT_IDS, dec["N_T"], scen, "B", f"{scen}_B")
        path.append(("B", dict(kat=b["referee"]["kat"]["decision"], n_certified_correct=b["referee"]["targets"]["n_certified_correct"],
                               n_false=b["referee"]["targets"]["n_false"], perm_null_total=b["perm_null_total"])))
    runs[scen] = path
    print(scen, path, flush=True)
sw = flow_tables(KAT_IDS, CT.N_A, "K-median", "A", "swap_A", transform="transpose")
runs["K-median + injected ca/cb transposition"] = [("A", sw["referee"]["decision"], {c: v["verdict"] for c, v in sw["referee"]["kats"].items()})]
print("swap", runs["K-median + injected ca/cb transposition"])
res["c_noisy_table_runs"] = runs
res["tmpdir"] = tmp
res["sec"] = time.time() - t0
V.dumpj(res, os.path.join(OUT, "s7_user_tools_test.json"))
print("sec", res["sec"])
