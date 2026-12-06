import sys, time, json
sys.path.insert(0, '/Users/topamini/code/양자연구/research/r6_m4_redesign/w1c_reachable/src')
import w1c_lib as L, nat, s1_search as S
layout, rqs, width, quick = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
rq=[int(c) for c in rqs]
st = L.stages(4)[3]
cols = nat.problem_columns(st, layout, rq)
sub = S.load(3, 2, layout, rq); sj = S.best_sol(sub); s0 = S.sol_from_json(sj)
t=time.time()
sols, info = nat.beam(cols, layout, width=width, nmax=200, tlimit=900, quick=quick, skel=s0['skel'], gates=s0['gates'], restarts=2, maxsweeps=600, nthreads=8, timeout=2000)
print("start", sj['n'], [i for i in info if 'start' in i], info[-2:], time.time()-t, flush=True)
if sols:
    s=min(sols,key=lambda s:s['n'])
    t=time.time()
    ps, pinfo = nat.prune(cols, layout, s['skel'], s['gates'], tlimit=900, restarts=3, maxsweeps=1000, nthreads=8, timeout=2000)
    print('beam', s['n'], 'pruned', ps[0]['n'] if ps else None, time.time()-t, flush=True)
    if ps:
        ops, ver = nat.realise(ps[0], cols, st, layout, rq); print(L.cz_count(ops), L.cz_depth(ops), ver['ok'], ver['max_abs_dev'])
        json.dump(S.sol_to_json(ps[0]), open('/private/tmp/claude-501/s/460337186513/scratchpad/a3_%s_%s.json'%(layout,rqs),'w'))
