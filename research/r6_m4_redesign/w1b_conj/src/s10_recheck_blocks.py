"""Read back every block file in blocks/ and re-verify it independently of the builder:
SPEC s2 map (one global phase, frames, dc stays dc), native gate set, cz on layout edges, cz/cz_depth fields, frame chaining
inside each L-merged run (frame_out of block s == frame_in of block s+1; first frame maps state 0 to label 0)."""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1b_common as W  # noqa
import lowering as LW  # noqa
bad = []; n = 0; worst = 0.0
for p in sorted(glob.glob(os.path.join(W.ROOT, "blocks", "*.json"))):
    obj = json.load(open(p)); blocks = obj if isinstance(obj, list) else [obj]
    for i, b in enumerate(blocks):
        ops = [tuple(o) for o in b["ops"]]
        assert all(o[0] in ("rz", "sx", "x", "cz") for o in ops)
        C = tuple(b["constant"]["point"]) if b["constant"]["point"] else None
        v = LW.verify_block(ops, b["control"], b["register_qubits"], b["frame_in"], b["frame_out"], C)
        ok = v["ok"] and LW.check_edges(ops, b["layout"]) and LW.cz_count(ops) == b["cz"] and LW.cz_depth(ops) == b["cz_depth"]
        if isinstance(obj, list):
            if i == 0:
                ok &= b["frame_in"][0] == 0
            else:
                ok &= blocks[i - 1]["frame_out"] == b["frame_in"]
        else:
            ok &= b["frame_in"] == list(range(16)) and b["frame_out"] == list(range(16))
        worst = max(worst, v["max_abs_dev"]); n += 1
        if not ok:
            bad.append((os.path.basename(p), i))
res = {"blocks_checked": n, "failures": bad, "max_abs_dev": worst}
json.dump(res, open(os.path.join(W.OUT, "recheck_blocks.json"), "w"), indent=1)
print(res)
