"""V-synth step 5c: check W1a's 12-gate NCT witnesses for k = 1, 3, 8, 10 with own permutation code
(together with s5b, which proves no <= 11 gate circuit exists, this establishes the minimum 12)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vs_lib as V
W = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w1a_direct/cand/bfs_wit_s0_400.jsonl"


def run(gates, x):
    for g in gates:
        if g[0] == "X":
            x ^= 1 << g[1]
        elif g[0] == "CX":
            if (x >> g[1]) & 1:
                x ^= 1 << g[2]
        elif g[0] == "CCX":
            if (x >> g[1]) & 1 and (x >> g[2]) & 1:
                x ^= 1 << g[3]
        else:
            raise ValueError(g)
    return x


res = {}
for line in open(W):
    r = json.loads(line)
    if r.get("type") != "wit":
        continue
    k = int(r["name"][1:])
    pi = V.translation(V.mul(k, V.G))
    img = [run(r["gates"], x) for x in range(16)]
    ok = img[:11] == pi and sorted(img[11:]) == [11, 12, 13, 14, 15] and len(r["gates"]) == r["len"]
    d = res.setdefault(k, {"checked": 0, "valid": 0, "min_len_valid": None})
    d["checked"] += 1
    if ok:
        d["valid"] += 1
        if d["min_len_valid"] is None or r["len"] < d["min_len_valid"]:
            d["min_len_valid"] = r["len"]
print(json.dumps(res, indent=0))
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "nct_witness_check.json"), "w"), indent=1)
