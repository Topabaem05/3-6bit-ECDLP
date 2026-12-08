"""Wave2-B independent A2 check. Own law construction + own data generator + own seeds; reads producer/verifier libs read-only.
Run: PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B verify_a2.py [reps]"""
import sys, json, math, time
from pathlib import Path
import numpy as np
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[5]
sys.path.insert(0,str(ROOT/'research/r8_followup/reeval_geoalpine')); sys.path.insert(0,str(ROOT/'research/r8_followup/verification_f1b'))
import geo_lib as G, vgeo_lib as VG, vrs
n,t,M=7,6,64; keys=list(range(1,7)); idx=np.round(np.arange(M)*n/M).astype(int)%n
# --- independent law: P(u,v) = sum_r |FFT2(1[(j+dk)%n==r])|^2 / M^4 (own code)
def my_law(d):
    jj,kk=np.meshgrid(np.arange(M),np.arange(M),indexing='ij'); lab=(jj+d*kk)%n
    P=sum(np.abs(np.fft.fft2((lab==r).astype(float)))**2 for r in range(n)); return P/P.sum()
def push(P):
    o=np.zeros(n*n)
    np.add.at(o,(idx[:,None]*n+idx[None,:]).ravel(),P.ravel()); return o
mine=np.array([push(my_law(d)) for d in keys])
laws_p=np.array([np.bincount((idx[:,None]*n+idx[None,:]).ravel(),weights=G.exact_law_uv(n,t,d).ravel(),minlength=n*n) for d in keys])
laws_v=np.array([VG.pushforward_index(VG.exact_law_uvr(n,d,t).sum(axis=2),n,M).ravel() for d in keys])
law_dev={'prod_vs_mine':float(np.abs(laws_p-mine).max()),'ver_vs_mine':float(np.abs(laws_v-mine).max()),'prod_vs_ver':float(np.abs(laws_p-laws_v).max())}
# wrong argument order check: G.exact_law_uv(n,d,t) with t<->d swapped must differ (confirms ordering matters)
try: sw=float(np.abs(np.array([np.bincount((idx[:,None]*n+idx[None,:]).ravel(),weights=G.exact_law_uv(n,d,t).ravel(),minlength=n*n) for d in [6]])-mine[5]).max())
except Exception as e: sw=repr(e)
law_dev['swapped_arg_order_dev']=sw
a=2.5e-7/5
prod=G.RuleSGeo(laws_p,keys,n,n,a,a)
refa=laws_v.reshape(6,7,7).sum(2).mean(0); refb=laws_v.reshape(6,7,7).sum(1).mean(0)
ver=vrs.RuleS(laws_v,7,7,keys=keys,alpha1=5e-8,alpha2=5e-8,ref_marg=(refa,refb))
def run(reps,seed,law,eps,shared_split=False):
    rng=np.random.default_rng(seed); c=dict(pw=0,vw=0,pany=0,vany=0,ptrue=0,vtrue=0,agree=0,pnl=0,vnl=0)
    for r in range(reps):
        u=rng.integers(0,M,512); v=rng.integers(0,M,512); m=rng.random(512)<eps
        v=np.where(m,u if law=='N4' else (M-u)%M,v); cells=idx[u]*n+idx[v]
        sp=1100000+r
        dp,_,_=prod.decide(cells,sp)
        if shared_split:  # verifier uses the identical permutation as the producer
            p=np.random.default_rng(sp).permutation(512); mk=np.zeros(512,bool); mk[p[:128]]=1
        else:
            p=np.random.default_rng(3300000+r).permutation(512); mk=np.zeros(512,bool); mk[p[:128]]=1
        full=np.bincount(cells,minlength=49); c0=np.bincount(cells[mk],minlength=49)
        dv=ver.decide(full,c0,full-c0)
        kp=dp['certified_key']; kv=dv['certified']
        c['pany']+=kp is not None; c['vany']+=kv is not None
        c['pw']+=(kp is not None and kp!=6); c['vw']+=(kv is not None and kv!=6)   # certified_other
        c['ptrue']+=(kp==6); c['vtrue']+=(kv==6); c['agree']+=(kp==kv)
    return c
if __name__=='__main__':
    reps=int(sys.argv[1]) if len(sys.argv)>1 else 20000; out={'reps':reps,'law_dev':law_dev,'seed_base':777001}
    print(law_dev,flush=True); t0=time.time()
    for name,law,eps,sh in [('N4_0.20_indepsplit','N4',.2,False),('N4_0.20_sharedsplit','N4',.2,True),('N5_0.20','N5',.2,False),('N4_0.10','N4',.1,False)]:
        cc=run(reps if name.startswith('N4_0.20') else reps//4,777001,law,eps,sh); nn=reps if name.startswith('N4_0.20') else reps//4
        cc['n']=nn; cc['prod_wrong_rate']=cc['pw']/nn; cc['ver_wrong_rate']=cc['vw']/nn; cc['agree_rate']=cc['agree']/nn
        out[name]=cc; print(name,cc,flush=True)
    out['elapsed']=time.time()-t0
    Path(__file__).with_name('verify_a2_results.json').write_text(json.dumps(out,indent=1))
