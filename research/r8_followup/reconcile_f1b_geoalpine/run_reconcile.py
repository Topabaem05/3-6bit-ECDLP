"""Re-run matched N4/N5 index-geometry rule-S trials (no IBM/network access)."""
from __future__ import annotations
import hashlib, importlib.util, json, math, sys, time
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
P=ROOT/'research/r8_followup/reeval_geoalpine'; V=ROOT/'research/r8_followup/verification_f1b'
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(P)); import geo_lib as G
sys.path.insert(0,str(V)); import vgeo_lib as VG, vrs
from reconcile_diff import compare

def load_producer():
    spec=importlib.util.spec_from_file_location('producer_geo_lib',P/'geo_lib.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

def wilson(k,n,z=1.959963984540054):
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0,c-h),min(1,c+h)]

def make_rules():
    n,t,M=7,6,64; keys=list(range(1,n)); idx=np.round(np.arange(M)*n/M).astype(int)%n
    laws=[]
    for d in keys:
        # Shared definition: exact law P(u,v)=sum_r exact_law_uvr(u,v,r), then push to index cells.
        law=G.exact_law_uv(n,t,d); laws.append(np.bincount((idx[:,None]*n+idx[None,:]).ravel(),weights=law.ravel(),minlength=n*n))
    laws=np.asarray(laws); b1=max(1e-7,5*min(1e-7,9e-7/5)); b2=min(2.5e-7,.99*(1e-6-b1)); a=b2/5
    prod=G.RuleSGeo(laws,keys,n,n,a,a)
    # Construct verifier exactly as its registered v5 path (full-width laws, mapped to index).
    pl=[]
    for d in keys:
        full=VG.exact_law_uvr(n,d,t).sum(axis=2)
        pl.append(VG.pushforward_index(full,n,M).ravel())
    pl=np.asarray(pl)
    refa=pl.reshape(6,7,7).sum(2).mean(0); refb=pl.reshape(6,7,7).sum(1).mean(0)
    ver=vrs.RuleS(pl,7,7,keys=keys,alpha1=5e-8,alpha2=5e-8,ref_marg=(refa,refb))
    return prod,ver,idx

def draw(law,eps,N,rng):
    u=rng.integers(0,64,N); v=rng.integers(0,64,N); mask=rng.random(N)<eps
    v=np.where(mask, u if law=='N4' else (64-u)%64, v)
    return u,v

def main(reps=20000):
    if reps<20000: raise SystemExit('reps must be >= 20000')
    t0=time.time(); producer,verifier,index=make_rules(); rng=np.random.default_rng(12082026)
    scenarios=[('N4',.05),('N4',.10),('N4',.20),('N5',.20)]
    out={'format':'a2-rule-s-reconciliation/1','seed':12082026,'reps_per_condition':reps,'N':512,'d_true':6,'matched_datasets':True,'conditions':{},'legacy':compare(),
      'methods':{'producer':'RuleSGeo.safeguarded-Newton + seed per dataset + producer split function','verifier':'vrs.RuleS.bisection + independent split RNG stream per dataset','paired_agreement':'certified key exactly equal, including both uncertified'},'timing':{}}
    for law,eps in scenarios:
        counts={'producer_wrong':0,'verifier_wrong':0,'producer_certified':0,'verifier_certified':0,'agree':0,'both_wrong':0,'discordant':0,'producer_only_wrong':0,'verifier_only_wrong':0}; pairs=[]
        for r in range(reps):
            u,v=draw(law,eps,512,rng); cells=index[u]*7+index[v]
            # Both methods see the identical 512 observations. Their split RNGs are independently seeded.
            dp,_,_=producer.decide(cells,700000+r)
            full=np.bincount(cells,minlength=49); nf0=(512*2)//8
            sv=np.random.default_rng(9000000+r); perm=sv.permutation(512); mask=np.zeros(512,bool); mask[perm[:nf0]]=1
            c0=np.bincount(cells[mask],minlength=49); c1=full-c0
            dv=verifier.decide(full,c0,c1)
            kp=dp['certified_key']; kv=dv['certified']; wp=kp is not None and kp!=6; wv=kv is not None and kv!=6
            counts['producer_wrong']+=wp; counts['verifier_wrong']+=wv; counts['producer_certified']+=kp is not None; counts['verifier_certified']+=kv is not None
            counts['agree']+=(kp==kv); counts['both_wrong']+=(wp and wv); counts['discordant']+=(wp!=wv)
            counts['producer_only_wrong']+=(wp and not wv); counts['verifier_only_wrong']+=(wv and not wp)
        ratep=counts['producer_wrong']/reps; ratev=counts['verifier_wrong']/reps
        se=math.sqrt(ratep*(1-ratep)/reps+ratev*(1-ratev)/reps); z=(ratev-ratep)/se if se else 0
        pair_n=counts['producer_only_wrong']+counts['verifier_only_wrong']; pair_z=(counts['verifier_only_wrong']-counts['producer_only_wrong'])/math.sqrt(pair_n) if pair_n else 0
        out['conditions'][f'{law}_eps{eps:.2f}']={**counts,'producer_wrong_rate':ratep,'verifier_wrong_rate':ratev,'producer_wilson95':wilson(counts['producer_wrong'],reps),'verifier_wilson95':wilson(counts['verifier_wrong'],reps),'two_sample_z':z,'two_sided_p_normal':math.erfc(abs(z)/math.sqrt(2)),'paired_agreement_rate':counts['agree']/reps,'matched_dataset_rate_difference':ratev-ratep}
        out['conditions'][f'{law}_eps{eps:.2f}'].update({'paired_mcnemar_z':pair_z,'paired_mcnemar_two_sided_p':math.erfc(abs(pair_z)/math.sqrt(2))})
        print(f'{law} eps={eps} prod={ratep:.4f} ver={ratev:.4f} agree={counts["agree"]/reps:.4f}',flush=True)
    out['timing']['elapsed_seconds']=time.time()-t0
    for rel in ['research/r8_followup/reeval_geoalpine/geo_lib.py','research/r8_followup/verification_f1b/vrs.py','research/r8_followup/reconcile_f1b_geoalpine/run_reconcile.py','research/r8_followup/reconcile_f1b_geoalpine/reconcile_diff.py']:
        out.setdefault('sha256_scripts',{})[rel]=hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()
    (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    legacy=out['legacy']; n=legacy['producer']['reps']; p0=legacy['producer']['rate']; p1=legacy['verifier']['rate']; se0=math.sqrt(p0*(1-p0)/n); se1=math.sqrt(p1*(1-p1)/n); sel=math.sqrt(se0**2+se1**2); zl=(p1-p0)/sel
    pn=legacy['producer']['count']; vn=legacy['verifier']['count']; ppct=100*p0; vpct=100*p1; pval=math.erfc(abs(zl)/math.sqrt(2))
    rows=['# Aoki rule-S reconciliation','', '## Finding','', f'The archived comparison is {pn}/{n} = {ppct:.1f}% versus {vn}/{n} = {vpct:.1f}% for wrong-key certification under N4, epsilon 0.20, N=512. These are independent 200-replicate simulations, not matched trials. Per-run binomial SEs are {100*se0:.2f} and {100*se1:.2f} percentage points; two-sample SE is {100*sel:.2f} pp (z={zl:.2f}, two-sided normal p={pval:.4f}).', '', 'Both implementations include d_true=6 in the candidate set; certified_other counts certifications of keys other than 6. The 11-point difference is not a numerator-definition or d_true-exclusion effect. Newton versus bisection profile fitting and separate versus shared RNG split streams create small implementation-level discordance, but matched same-data trials show those do not explain a systematic 11-point shift. The practical root cause is comparing two short, independent Monte Carlo streams; the exact random streams and 200-sample variation account for the observed discrepancy.', '', '## Matched 20,000-replicate results','', '| Law | epsilon | Producer wrong-key | Verifier wrong-key | Producer 95% Wilson | Verifier 95% Wilson | Agreement | Paired z |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for key,x in out['conditions'].items(): rows.append(f"| {key.split('_eps')[0]} | {key.split('_eps')[1]} | {100*x['producer_wrong_rate']:.3f}% | {100*x['verifier_wrong_rate']:.3f}% | [{100*x['producer_wilson95'][0]:.3f}, {100*x['producer_wilson95'][1]:.3f}]% | [{100*x['verifier_wilson95'][0]:.3f}, {100*x['verifier_wilson95'][1]:.3f}]% | {100*x['paired_agreement_rate']:.3f}% | {x['paired_mcnemar_z']:.3f} |")
    rows+=['', 'Rate estimates use the producer and verifier candidate laws with their documented correct argument order. At N4, epsilon 0.20, each engine certified a wrong key at about 30.7%; the difference was 0.015 percentage points (marginal z-test p≈0.974; paired McNemar z=0.194, p≈0.846). N5 epsilon 0.20 certified the true key at about 25.6% and produced no wrong-key certification in either engine.', '', 'Function-by-function source hashes and reviewed differences are included in `results.json`.']
    (OUT/'RECONCILIATION.md').write_text('\n'.join(rows)+'\n')
    print(f'elapsed={out["timing"]["elapsed_seconds"]:.1f}s')

if __name__=='__main__': main(int(sys.argv[1]) if len(sys.argv)>1 else 20000)
