import os, sys, time, json
sys.dont_write_bytecode = True
sys.path.insert(0, '/Users/topamini/code/양자연구/research/r8_followup/frontier_std')
import fs_lib as FS
FS.limit_threads(1)
import t4_power as T4
T4.T_SCAN, T4.T_REFINE, T4.T_FINAL = 60, 100, 150
sp = [s for s in T4.specs() if s['name'] in ('r11_m44_K-good_B66', 'r17_m44_K-good_B201')]
for s in sp:
    t0 = time.time()
    res = T4.run_design(s)
    print(s['name'], res['mode'], res.get('N_sel'), res.get('n_max'), {k: v['p_success'] for k, v in res.get('final', {}).items()}, round(time.time()-t0,1))
    print([ (t['stage'], t['N'], t['ok'], round(t['p15'],3)) for t in res['trace']])
