"""s9_background_variants: power comparison of background / eta handling on GD proxies (rule-M style gap >= TAU only):
   oracle (known lam, uniform background), profile eta + fixed uniform background, profile eta + product of empirical
   marginals (W2), profile eta + EM-fitted product background.  Prints P(certified correct), P(false) per N.
   Output: out/s9.log (stdout)."""
import sys; sys.path.insert(0,'/Users/topamini/code/양자연구/research/r6_m4_redesign/w2_decoder')
import numpy as np, decoder as D, math
rng=np.random.default_rng(3)
def dec_variant(c, ma, mb, mode, lam=None):
    T=c.shape[0]; n=c.reshape(T,-1).astype(float); P=D.models(ma,mb)
    X=n.shape[1]
    if mode=='oracle':
        M=lam*P+(1-lam)/X
        LL=n@np.log(M).T
        s=np.sort(LL,1); return np.argmax(LL,1)+1, s[:,-1]-s[:,-2]
    if mode=='profU':
        B=np.full((T,X),1/X)
    elif mode=='prodB':
        B=D.background_product(c)
    elif mode=='EM':
        B=D.background_product(c)
    eta,L=D._profile_eta(n,B,P)
    if mode=='EM':
        # per candidate EM refine of product background
        Ma,Mb=1<<ma,1<<mb
        best=np.empty_like(L)
        for j in range(P.shape[0]):
            e=eta[:,j].copy(); pa=n.reshape(T,Ma,Mb).sum(2)/n.sum(1)[:,None]; pb=n.reshape(T,Ma,Mb).sum(1)/n.sum(1)[:,None]
            for it in range(200):
                Bj=(pa[:,:,None]*pb[:,None,:]).reshape(T,-1)
                m=e[:,None]*P[j][None]+(1-e[:,None])*Bj
                wsig=e[:,None]*P[j][None]/m
                cs=n*wsig; cb=n-cs
                e=cs.sum(1)/n.sum(1)
                cbm=cb.reshape(T,Ma,Mb); tot=cb.sum(1)+1e-300
                pa=cbm.sum(2)/tot[:,None]; pb=cbm.sum(1)/tot[:,None]
            Bj=(pa[:,:,None]*pb[:,None,:]).reshape(T,-1)
            m=e[:,None]*P[j][None]+(1-e[:,None])*Bj
            best[:,j]=(n*np.log(np.maximum(m,1e-300))).sum(1)
        L=best
    s=np.sort(L,1); return np.argmax(L,1)+1, s[:,-1]-s[:,-2]
def pcert(Q,d,ma,mb,N,mode,lam,T=600):
    c=D.sample_counts(Q,N,T,rng); dh,g=dec_variant(c,ma,mb,mode,lam)
    return np.mean((dh==d)&(g>=D.TAU)), np.mean((dh!=d)&(g>=D.TAU))
for (ma,mb,lam,Ns) in [(4,4,0.1,[500,700,900,1100]),(3,3,0.1,[2000,3000,4000]),(4,4,1.0,[6,10,14,20]),(3,3,0.3,[200,300,450])]:
    Q=D.gd_proxy(7,ma,mb,lam)
    for mode in ['oracle','profU','prodB','EM']:
        if mode=='EM' and ma==4 and lam<1: Tm=200
        else: Tm=600
        print(ma,mb,lam,mode,[ (N,)+tuple(round(x,3) for x in pcert(Q,7,ma,mb,N,mode,lam,Tm)) for N in Ns],flush=True)
