"""c1_float_repro.py -- does the frozen rule S v3 give bit-identical decode floats under different BLAS thread counts?
Reads only the frozen rule module + prereg (read-only import, no bytecode).  Synthetic tables only; no sealed file."""
import hashlib, json, os, sys, importlib.util
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("rs3", os.path.join(R6, "w9_rules3/rule_s_v3.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
import numpy as np
rs = m.RuleS(os.path.join(R6, "w9_rules3/prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)")
rng = np.random.default_rng(12345)
out = []
for k in range(40):
    d = 1 + k % 10
    # visibility-model law of key d mixed with uniform (synthetic)
    P = rs.components[0]["_laws"][d - 1] * 0.6 + 0.4 / 256
    cells = rng.choice(256, size=8192, p=P / P.sum())
    r = rs.decide_cells(cells)
    out.append([r["d_hat"], r["cert_key"], repr(r["log_EI"]), repr(r["pair_margin"]), repr(r["indep_margin"])])
blob = json.dumps(out).encode()
print(os.environ.get("OMP_NUM_THREADS"), os.environ.get("OPENBLAS_NUM_THREADS"), os.environ.get("VECLIB_MAXIMUM_THREADS"), hashlib.sha256(blob).hexdigest())
json.dump(out, open(sys.argv[1], "w"))
