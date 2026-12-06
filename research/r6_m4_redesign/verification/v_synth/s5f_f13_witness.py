"""V-synth step 5f: check W1b's F13^-1 witness (cost 31 = 4 CCX x 6 + 7 CX x 1, X free) with own code."""
import json, os
r = json.load(open("/Users/topamini/code/양자연구/research/r6_m4_redesign/w1b_conj/out/f13inv_exact.json"))["results"][0]
circ = r["circuit"]


def run(x):
    for g in circ:
        if g[0] == "X":
            x ^= 1 << g[1]
        elif g[0] == "CX":
            if (x >> g[1]) & 1:
                x ^= 1 << g[2]
        elif g[0] == "CCX":
            a, b, t, pa, pb = g[1:]
            if ((x >> a) & 1) == pa and ((x >> b) & 1) == pb:
                x ^= 1 << t
    return x


img = [run(x) for x in range(16)]
want = [0] + [pow(x, -1, 13) for x in range(1, 13)]
ok = img[:13] == want and sorted(img[13:]) == [13, 14, 15]
cost = sum(6 if g[0] == "CCX" else 1 if g[0] == "CX" else 0 for g in circ)
out = {"implements_f13_inverse": ok, "image": img, "cost_cx1_ccx6": cost,
       "n_ccx": sum(g[0] == "CCX" for g in circ), "n_cx": sum(g[0] == "CX" for g in circ)}
print(out)
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "f13_witness.json"), "w"), indent=1)
