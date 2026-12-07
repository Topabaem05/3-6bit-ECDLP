import sys, collections
sys.dont_write_bytecode = True
W8 = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w8_hdirect"
sys.path.insert(0, W8)
import compile_hdirect as C, w8lib as L, kf_build as K
for d in range(1, 11):
    r = C.compile_public(7, 2, 6, (1, 3), L.v_mul(d, L.G))
    ops = r["ops"]
    cnt = collections.Counter(tuple(sorted(o[1:])) for o in ops if o[0] == "cz")
    n1 = collections.Counter(o[1] for o in ops if o[0] in ("sx", "x"))
    print(d, r["register_qubits"], dict(cnt), dict(n1))
ops, _ = K.build_kf()
print("KF", dict(collections.Counter(tuple(sorted(o[1:])) for o in ops if o[0] == "cz")))
