"""xb2_negctl_samecheck.py -- does the ACTUAL check() of B/b1_dup_block.py detect a wrong rule?  The draft says the
negative control was put 'into the same check'; B/b1b_negative.py re-implements its own check instead.  Here the
check() function of b1_dup_block.py is imported read-only and its block() is replaced by (i) the 'repair' variant and
(ii) a 'keep the first of each duplicate group' variant.  n = 5 exhaustive.  Usage: python -I -B xb2... OUT.json"""
import importlib.util, itertools, json, os, sys
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("b1", os.path.join(HERE, "..", "B", "b1_dup_block.py"))
B1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(B1)
n = 5
S = np.array(list(itertools.permutations(range(1, n + 1))), dtype=np.int16)
allC = np.array(list(itertools.product(range(n + 1), repeat=n)), dtype=np.int16)

def repair_rows(C):
    out = C.copy()
    for r in range(C.shape[0]):
        c = list(C[r]); o = list(c); seen = set()
        for i, k in enumerate(c):
            if k and k in seen: o[i] = -1
            elif k: seen.add(k)
        used = {k for k in o if k > 0}
        free = [k for k in range(1, n + 1) if k not in used]
        for i, k in enumerate(o):
            if k == -1: o[i] = free.pop(0)
        out[r] = o
    return out

def keep_first_rows(C):
    out = C.copy()
    for r in range(C.shape[0]):
        seen = set()
        for i in range(C.shape[1]):
            k = int(C[r, i])
            if k and k in seen: out[r, i] = 0
            elif k: seen.add(k)
    return out

res = {}
orig = B1.block
for name, f in (("correct_block", orig), ("repair", repair_rows), ("keep_first", keep_first_rows)):
    B1.block = f
    v, s = B1.check(allC, S)
    res[name] = dict(violations=v, detected=any(x > 0 for x in v.values()))
B1.block = orig
json.dump(res, open(sys.argv[1], "w"), indent=1)
print(res)
