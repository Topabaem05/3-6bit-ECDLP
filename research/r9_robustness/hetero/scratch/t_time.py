import sys, time, os
sys.dont_write_bytecode = True
W8 = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w8_hdirect"
sys.path.insert(0, W8)
import compile_hdirect as C
import w8lib as L
P = L.v_mul(5, L.G) if hasattr(L, "v_mul") else None
print("Q5", P)
res = C.compile_public(7, 2, 6, (1, 3), P)
ops = res["ops"]
print("nops", len(ops), "cz", L.cz_count(ops))
t = time.time(); law, dur = L.dm_law(ops, "K-median"); print("dm_law sec", time.time() - t, "dur us", dur * 1e6)
