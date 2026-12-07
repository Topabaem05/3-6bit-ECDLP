import sys, time, os
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_h7plus_check")
import numpy as np, cklib as K
t=time.time()
ops = {d: K.compile_key(d) for d in range(1, 11)}
print("compile", round(time.time()-t,2))
m = K.manifest()
roles = {}
for c in m["circuits"]:
    o = K.parse_qasm(os.path.join(K.W8, c["file"]))
    hits = [d for d in ops if K.ops_equal(o, ops[d])]
    roles.setdefault(c["role"], []).append(len(hits))
    if c["role"] in ("target", "kat"):
        assert len(hits) == 1
        roles.setdefault(c["role"] + "_keys", set()).add(hits[0])
print({k: (sorted(v) if isinstance(v, set) else v) for k, v in roles.items()})
kf = K.kf_ops()
print("kf ops", len(kf), sum(1 for o in kf if o[0]=='cz'), [sum(1 for o in ops[d] if o[0]=='cz') for d in range(1,11)])
