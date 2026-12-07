import sys, time, os
sys.dont_write_bytecode = True
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r9_robustness/crosstalk_check"); sys.path.insert(0, "/Users/topamini/code/양자연구/research/r1_qasm_audit")
import numpy as np
import xclib as X, xccirc as XC
import dmsim
circ = XC.all_circuits()
for n, ops in circ.items():
    print(n, len(ops), sum(1 for o in ops if o[0]=='cz'))
for f in (1.0, 2.0):
    nz = X.setting(f)
    mx = 0
    for n, ops in circ.items():
        t = time.time(); P = X.simulate(ops, nz); t1 = time.time()-t
        D = dmsim.BranchDM(dmsim.Noise(**{k: nz[k] for k in ('e1','e2','e_ro','T1','T2','t1q','t2q','t_meas','t_ff')})).run_ops(ops)
        Pd = D.probs256()
        dd = np.abs(P-Pd).max(); mx = max(mx, dd)
        print(f, n, 'maxdiff %.2e' % dd, 'time %.2f' % t1, 'sum', P.sum())
    print('f', f, 'MAX', mx)
nz = X.setting(1.0)
t = time.time(); P = X.simulate(circ['T7'], nz, dict(zz={e: 30e3 for e in X.EDGES})); print('zz time', time.time()-t)
