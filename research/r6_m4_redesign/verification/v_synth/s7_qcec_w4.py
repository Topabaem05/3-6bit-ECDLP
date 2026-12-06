"""V-synth step 7: mqt.qcec on the blocks W4 uses (second code path for s6).
(A) all 480 blocks of w4_eval/out/lib_w1a_cache.json, (B) every unique stage block cut out of the W4 circuits
(out/w4_stage_blocks.json written by s6).  Same reference construction as s2.  Output: out/qcec_w4.json"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vs_lib as V
import s2_qcec as S2

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
W4 = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval"


def full(blk):
    U = V.unitary([tuple(o) for o in blk["ops"]])
    C = V.as_point(blk["constant"]["point"])
    sc = V.spec_check(U, C, blk["control"], blk["register_qubits"], blk["frame_in"], blk["frame_out"])
    comp0 = [sc["completion"][0][l] for l in range(11, 16)]
    comp1 = [sc["completion"][1][l] for l in range(11, 16)]
    perm = S2.full_perm(C, blk["control"], blk["register_qubits"], blk["frame_in"], blk["frame_out"], comp0, comp1)
    return S2.verify(S2.ops_circuit(blk["ops"]), S2.perm_circuit(perm))


def domain(blk, D, k):
    C = V.as_point(blk["constant"]["point"])
    ctl, rq = blk["control"], blk["register_qubits"]
    enc = S2.perm_circuit(S2.encoder_perm(ctl, rq, D))
    c1 = S2.ops_circuit(blk["ops"], qc=enc.copy())
    c2 = S2.perm_circuit(S2.domain_perm(C, ctl, rq, set(D)), qc=enc.copy())
    return S2.verify(c1, c2, [rq[i] for i in range(k, 4)])


t0 = time.time()
res = {"lib": {}, "stages": {}}
for b in json.load(open(f"{W4}/out/lib_w1a_cache.json")):
    res["lib"][f"{b['layout']}|{b['constant']['point']}|{b['register_qubits']}"] = full(b)
for u in json.load(open(os.path.join(OUT, "w4_stage_blocks.json"))):
    blk = u["block"]
    res["stages"][u["where"]] = domain(blk, u["domain"], u["stage_k"]) if u["domain"] is not None else full(blk)
cnt = {}
for part in ("lib", "stages"):
    for v in res[part].values():
        cnt[(part, v)] = cnt.get((part, v), 0) + 1
res["counts"] = {f"{a}:{b}": n for (a, b), n in cnt.items()}
res["bad"] = [k for part in ("lib", "stages") for k, v in res[part].items() if v not in S2.GOOD]
res["elapsed_s"] = time.time() - t0
json.dump(res, open(os.path.join(OUT, "qcec_w4.json"), "w"), indent=1)
print(res["counts"], "bad:", res["bad"][:5], "elapsed", round(res["elapsed_s"], 1))
