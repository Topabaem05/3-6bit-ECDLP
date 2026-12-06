"""V-synth step 3b: resolution of both paths for tiny relative-phase errors (documenting tolerances)."""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vs_lib as V, s1_check_blocks as S1, s2_qcec as S2
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
blk0 = json.load(open(f"{R6}/w1a_direct/blocks/block_k1_T5.json"))
s1 = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "blocks_check.json")))
r0 = s1["w1a"]["w1a_direct/blocks/block_k1_T5.json"]
P = V.mul(1, V.G)
rows = []
for eps in (1e-3, 1e-6, 1e-8, 1e-10, 1e-12):
    b = copy.deepcopy(blk0)
    b["ops"].append(["rz", b["register_qubits"][0], eps])
    a = S1.check_block(b, expect_point=P, identity_frames=True)
    perm = S2.full_perm(P, b["control"], b["register_qubits"], b["frame_in"], b["frame_out"], r0["completion_c0"], r0["completion_c1"])
    q = S2.verify(S2.ops_circuit(b["ops"]), S2.perm_circuit(perm))
    rows.append({"rz_eps": eps, "builder_accepts(tol 1e-9)": a["ok"], "builder_dev": a.get("max_abs_dev"), "qcec": q})
    print(rows[-1])
json.dump(rows, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "sensitivity.json"), "w"), indent=1)
