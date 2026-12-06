"""Negative controls for the block verifier (lowering.verify_block): a correct block must pass, and
(a) the same block checked against a different constant, (b) one CZ removed, (c) an extra relative phase rz(0.1) on one
register qubit, (d) the register qubit order swapped, (e) frames shifted by one label  must all FAIL."""
import json, os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1b_common as W  # noqa: E402
import lowering as LW  # noqa: E402

res = {}
for path in sorted(glob.glob(os.path.join(W.ROOT, "blocks", "lconj_T5_C1.json")) + glob.glob(os.path.join(W.ROOT, "blocks", "lmerged_T5_m22_d3.json"))):
    blk = json.load(open(path))
    blocks = blk if isinstance(blk, list) else [blk]
    for b in blocks[:2]:
        ops = [tuple(o) for o in b["ops"]]; C = tuple(b["constant"]["point"]) if b["constant"]["point"] else None
        ctrl, rq, fi, fo = b["control"], b["register_qubits"], b["frame_in"], b["frame_out"]
        name = os.path.basename(path) + ":" + b["stage"]
        ok = LW.verify_block(ops, ctrl, rq, fi, fo, C)["ok"]
        wrongC = W.ec_add(C, W.G) if C is not None else W.G
        a = LW.verify_block(ops, ctrl, rq, fi, fo, wrongC)["ok"]
        i = [k for k, o in enumerate(ops) if o[0] == "cz"][len([o for o in ops if o[0] == "cz"]) // 2]
        bops = ops[:i] + ops[i + 1:]
        bb = LW.verify_block(bops, ctrl, rq, fi, fo, C)["ok"]
        c = LW.verify_block(ops + [("rz", rq[0], 0.1)], ctrl, rq, fi, fo, C)["ok"]
        rq2 = [rq[1], rq[0]] + rq[2:]
        dd = LW.verify_block(ops, ctrl, rq2, fi, fo, C)["ok"]
        fo2 = [(x + 1) % 11 if x <= 10 else x for x in fo]
        e = LW.verify_block(ops, ctrl, rq, fi, fo2, C)["ok"]
        res[name] = {"correct_passes": ok, "wrong_constant_fails": not a, "cz_removed_fails": not bb,
                     "relative_phase_fails": not c, "qubit_order_swapped_fails": not dd, "frame_shift_fails": not e}
        print(name, res[name])
json.dump(res, open(os.path.join(W.OUT, "verifier_negative_controls.json"), "w"), indent=1)
print("ALL_OK", all(all(v.values()) for v in res.values()))
