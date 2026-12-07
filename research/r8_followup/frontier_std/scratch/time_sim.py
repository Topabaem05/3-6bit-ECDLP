import sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, '/Users/topamini/code/양자연구/research/r8_followup/frontier_std')
import fs_lib as FS
FS.limit_threads(1)
import numpy as np
import fs_sim as SS
kap = FS.kappas()
for (r, B, cfg) in [(13, 80.5, (4,4)), (17, 201.0, (4,4))]:
    for d in [5, 'KF']:
        t0 = time.time(); Qf, durf, _ = SS.simulate_law(r, cfg[0], cfg[1], d, B, kap['K-median'], 'K-median', 1.0, fast=True); tf = time.time()-t0
        t0 = time.time(); Qs, durs, _ = SS.simulate_law(r, cfg[0], cfg[1], d, B, kap['K-median'], 'K-median', 1.0, fast=False); ts = time.time()-t0
        print(r, d, 'fast', round(tf,1), 'slow', round(ts,1), 'maxdiff', float(np.abs(Qf-Qs).max()), 'dur', durf*1e6, durs*1e6, 'sum', Qf.sum())
    if r == 13:
        print('KF ideal vs noiseless check later')
