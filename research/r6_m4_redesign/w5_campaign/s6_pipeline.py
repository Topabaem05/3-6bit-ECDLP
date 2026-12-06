"""s6_pipeline.py -- dry run of the user's submission/analysis pipeline WITHOUT IBM (nothing is submitted):
  1. synthetic 156-qubit Heron-r2-like heavy-hex backend (qiskit GenericBackendV2, random calibration, control flow)
     -- a TEST FIXTURE standing in for backend.target of ibm_kingston;
  2. T5 layout search on that target (w5lib.rank_t5_layouts) and QASM remapping to the chosen physical qubits;
  3. transpile (initial_layout = identity on the loaded physical indices, qubits_initially_zero=False,
     optimization_level 0 and 1); checks: same CZ count, every 2q gate on a coupling edge of the chosen 5 qubits,
     no other qubit touched; EXACT re-simulation of the ISA circuit (own converter -> R1 dmsim, and own simulator)
     -> TVD to the ideal <= 1e-12; qasm3.dumps -> loads round trip of the ISA circuit re-verified the same way;
  4. qiskit-aer SamplerV2 (noiseless) on the ISA circuits of all 12 campaign IDs, 4,096 shots each; per-shot join of
     data.ca / data.cb by register NAME (w5lib.uv_counts_from_pub_result); blind rule-R decode of the 12 tables with
     opaque IDs; sha256 commitment; then the referee unseals and scores (targets: d_hat == d; KATs: verdict).
     Also checks the bit-order convention on a tiny known circuit and the agreement of join_data() keys.
Output: out/s6_pipeline.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s6_pipeline.py
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w5lib as V  # noqa: E402
import qiskit  # noqa: E402
import qiskit.qasm3  # noqa: E402
from qiskit import transpile  # noqa: E402
from qiskit.providers.fake_provider import GenericBackendV2  # noqa: E402
from qiskit_aer.primitives import SamplerV2  # noqa: E402

t0 = time.time()
OUT = os.path.join(V.HERE, "out")
SEALED = json.load(open(os.path.join(V.HERE, "referee_sealed", "sealed_manifest.json")))
QD = os.path.join(V.HERE, "qasm", "primary_m44")
EDGES = V.heron_r2_like_edges()
res = dict(note="synthetic backend; nothing submitted")

# ---------------------------------------------------------------- 0. bit-order convention on a known circuit
from qiskit.circuit import ClassicalRegister, QuantumCircuit, QuantumRegister  # noqa: E402
q = QuantumRegister(2)
ca, cb = ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb")
qc = QuantumCircuit(q, ca, cb)
qc.x(0)
qc.measure(0, ca[0])
qc.measure(0, ca[1])           # ca = 0b0011 -> u = 3
qc.x(1)
qc.measure(1, cb[2])           # cb = 0b0100 -> v = 4
r0 = SamplerV2(seed=1).run([qc], shots=16).result()[0]
c0 = V.uv_counts_from_pub_result(r0, 4, 4)
jk = list(r0.join_data().get_counts())[0]
res["bit_order_check"] = dict(expected_u_v=[3, 4], got_nonzero=[list(map(int, x)) for x in np.argwhere(c0)],
                              join_data_key=jk, join_key_int_equals_record=int(jk, 2) == (3 | (4 << 4)),
                              ok=bool(c0[3, 4] == 16 and int(jk, 2) == (3 | (4 << 4))))

# ---------------------------------------------------------------- 1. synthetic backend
bk = GenericBackendV2(156, basis_gates=["cz", "id", "rz", "sx", "x"], coupling_map=[list(e) for e in EDGES] + [[b, a] for a, b in EDGES],
                      control_flow=True, seed=20261207)
res["backend"] = dict(num_qubits=bk.num_qubits, n_edges_undirected=len(EDGES), operation_names=sorted(bk.target.operation_names),
                      measure_2_supported="measure_2" in bk.target.operation_names,
                      package_T5_edges_present=all(tuple(sorted(e)) in {tuple(sorted(x)) for x in EDGES}
                                                   for e in [(2, 3), (3, 4), (3, 16), (16, 23)]))

# ---------------------------------------------------------------- 2. layout search
ids = sorted(SEALED["targets"]) + sorted(SEALED["kats"])
key_of = {**{c: v["d"] for c, v in SEALED["targets"].items()}, **{c: v["k"] for c, v in SEALED["kats"].items()}}
texts = {cid: open(os.path.join(QD, f"{cid}.qasm")).read() for cid in ids}
ops_local = {cid: V.localize(V.parse_qasm_text(t), V.T5_PHYS) for cid, t in texts.items()}
top, n_emb = V.rank_t5_layouts(bk.target, EDGES, list(ops_local.values()), 43e-6, top=5)
pkg = V.score_embedding(V.T5_PHYS, *V.circuit_usage(list(ops_local.values())), *V.target_calibration(bk.target), 43e-6)
res["layout_search"] = dict(n_embeddings=n_emb, top5=top, package_T5_score=pkg, package_T5_est_success=float(np.exp(-pkg)))
best = top[0]["phys_local0to4"]
print("layouts", n_emb, "best", best, top[0]["est_success"], "package", np.exp(-pkg), flush=True)

# ---------------------------------------------------------------- 3. remap, transpile, exact verification
def check_isa(isa, phys, d, ncz_expected):
    act = set()
    def walk(circ, data, qmap):
        for inst in data:
            qs = [qmap[circ.find_bit(x).index] for x in inst.qubits]
            if inst.operation.name in ("barrier",):
                continue
            act.update(qs)
            if inst.operation.name == "if_else":
                tb = inst.operation.blocks[0]
                walk(tb, tb.data, {tb.find_bit(x).index: qs[j] for j, x in enumerate(tb.qubits)})
    walk(isa, isa.data, {i: i for i in range(isa.num_qubits)})
    ops = V.qiskit_to_ops(isa, phys)
    e = V.cz_edges(ops)
    phys_edges = {tuple(sorted((phys[a], phys[b]))) for (a, b) in e}
    cm = {tuple(sorted(x)) for x in EDGES}
    P = V.D.records_to_uv(V.dmsim.run_statevector_branches(ops), 4, 4)
    Pb, bad = V.rec_to_uv(V.branch_sim(ops), 4, 4)
    out = dict(active_qubits=sorted(act), only_chosen_qubits=act <= set(phys), cz=int(sum(e.values())),
               cz_unchanged=int(sum(e.values())) == ncz_expected, cz_on_coupling_edges=phys_edges <= cm,
               count_ops={k: int(v) for k, v in isa.count_ops().items()},
               tvd_dmsim=V.tvd(P, V.D.ideal_joint(d, 4, 4)), tvd_own=V.tvd(Pb, V.fejer_ideal(d, 4, 4)))
    out["ok"] = bool(out["only_chosen_qubits"] and out["cz_unchanged"] and out["cz_on_coupling_edges"]
                     and max(out["tvd_dmsim"], out["tvd_own"]) <= 1e-12)
    return out


rows = []
isa_best = {}
for phys, tag in ((best, "best_ranked"), (V.T5_PHYS, "package_T5")):
    for cid in ids:
        d = key_of[cid]
        txt = V.emit_qasm3(ops_local[cid], phys, [f"{cid} remapped to {phys} (dry run)"])
        ver = V.verify_qasm_text(txt, phys, d, 4, 4, expected_ops=ops_local[cid])
        qc = qiskit.qasm3.loads(txt)
        ncz = ver["cz"]
        for lvl in (0, 1):
            isa = transpile(qc, backend=bk, initial_layout=list(range(qc.num_qubits)), optimization_level=lvl,
                            qubits_initially_zero=False, seed_transpiler=7)
            c = check_isa(isa, phys, d, ncz)
            rt = qiskit.qasm3.loads(qiskit.qasm3.dumps(isa))
            c2 = check_isa(rt, phys, d, ncz)
            rows.append(dict(layout=tag, phys=phys, id=cid, opt_level=lvl, remap_verify_ok=ver["ok"], isa=c,
                             isa_qasm3_roundtrip_ok=c2["ok"], ok=bool(ver["ok"] and c["ok"] and c2["ok"])))
            if tag == "best_ranked" and lvl == 1:
                isa_best[cid] = isa
print("transpile rows", len(rows), "ok", sum(r["ok"] for r in rows), round(time.time() - t0, 1), flush=True)
res["transpile"] = dict(n=len(rows), n_ok=sum(r["ok"] for r in rows),
                        max_tvd=max(max(r["isa"]["tvd_dmsim"], r["isa"]["tvd_own"]) for r in rows),
                        cz_change_opt1=sorted({r["isa"]["cz"] - V.verify_qasm_text(V.emit_qasm3(ops_local[r["id"]], r["phys"]), r["phys"], key_of[r["id"]], 4, 4)["cz"]
                                               for r in rows if r["opt_level"] == 1 and r["id"] == ids[0]}),
                        example_count_ops={f"opt{r['opt_level']}": r["isa"]["count_ops"] for r in rows if r["id"] == ids[0] and r["layout"] == "best_ranked"},
                        rows=rows)

# ---------------------------------------------------------------- 4. Aer sampling + blind analysis dry run
sampler = SamplerV2(seed=20261207)
pubs = [(isa_best[cid],) for cid in ids]
job = sampler.run(pubs, shots=4096)
result = job.result()
tables = {}
gof = {}
for cid, pr in zip(ids, result):
    tables[cid] = V.uv_counts_from_pub_result(pr, 4, 4)
    P = V.D.ideal_joint(key_of[cid], 4, 4)
    gof[cid] = dict(tvd_empirical_vs_ideal=V.tvd(tables[cid] / 4096, P))
dec, commit = V.blind_decode_tables(tables, 4, 4)       # analyst: counts + IDs only
score = {}
for cid in ids:                                          # referee: unseal afterwards
    if cid in SEALED["targets"]:
        score[cid] = dict(role="target", certified=dec[cid]["certified"], correct=dec[cid]["d_hat"] == SEALED["targets"][cid]["d"])
    else:
        score[cid] = dict(role="KAT", verdict=V.kat_verdict(dec[cid], SEALED["kats"][cid]["k"]))
# sampling-noise reference for the TVD of 4,096 multinomial shots from the ideal
rng = np.random.default_rng(5)
ref = [V.tvd(rng.multinomial(4096, V.D.ideal_joint(5, 4, 4).ravel()).reshape(16, 16) / 4096, V.D.ideal_joint(5, 4, 4)) for _ in range(200)]
res["aer_dry_run"] = dict(shots=4096, commitment_sha256=commit, all_targets_certified_correct=all(
    s.get("correct", True) and s.get("certified", True) for s in score.values() if s["role"] == "target"),
    kat_verdicts={c: s["verdict"] for c, s in score.items() if s["role"] == "KAT"}, score=score,
    tvd_empirical_max=max(g["tvd_empirical_vs_ideal"] for g in gof.values()),
    tvd_sampling_reference_q95=float(np.quantile(ref, 0.95)), decode=dec)
res["sec"] = time.time() - t0
V.dumpj(res, os.path.join(OUT, "s6_pipeline.json"))
print(json.dumps({k: v for k, v in res.items() if k not in ("transpile", "aer_dry_run", "layout_search")}, indent=1, default=str))
print("transpile", res["transpile"]["n"], res["transpile"]["n_ok"], res["transpile"]["max_tvd"], res["transpile"]["cz_change_opt1"])
print("aer", {k: v for k, v in res["aer_dry_run"].items() if k not in ("decode", "score")})
