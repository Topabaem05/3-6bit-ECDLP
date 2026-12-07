# Orchestrator spot re-check of iteration-2 key numbers (independent sampling seeds).
import sys, json, numpy as np
R='/Users/topamini/code/양자연구/research/r6_m4_redesign'
sys.path.insert(0, R+'/w6_rigorous'); sys.path.insert(0, R+'/w2_decoder')
import rule_s as S
import decoder as D
rs = S.RuleS(design="L-direct/T5/(4,4)")
z = np.load(R+'/w6_ldirect/out/laws_dmsim.npz')
labels = sorted({k.split('|')[0] for k in z.files})
# key map: identify each file's key by best ideal-law match (noiseless law is not stored; use margins argmax)
def key_of(Q):
    best=None
    for d in range(1,11):
        m,_=rs.margins(Q,d)
        if best is None or m>best[0]: best=(m,d)
    return best
rng=np.random.default_rng(20261207)
out={}
T=2000
for N in (5120,6144):
    rows=[]
    for lab in labels:
        if lab.startswith('LK'): continue
        Q=z[lab+'|K-median'].reshape(256); Q=Q/Q.sum()
        m,d=key_of(Q)
        full,d0,d1=S.sample_split(Q,N,T,rng,rs.split_num,rs.split_den)
        r=rs.decide_batch(full,d0,d1)
        ck=np.asarray(r['cert_key'])
        rows.append(dict(file=lab,key=d,margin=float(m),p_cert=float((ck==d).mean()),false=int(((ck!=0)&(ck!=d)).sum())))
    out[N]=rows
    print(N,'min P(cert)=%.4f'%min(x['p_cert'] for x in rows),'false=',sum(x['false'] for x in rows),
          'keys=',sorted(x['key'] for x in rows))
# nulls: uniform, product of marginals, other-key data (K-median) -> count certifications of wrong keys
Tn=20000
for N in (8192,):
    U=np.full(256,1/256)
    full,d0,d1=S.sample_split(U,N,Tn,rng,rs.split_num,rs.split_den)
    r=rs.decide_batch(full,d0,d1); print('uniform N=%d certs=%d/%d maxlogEI=%.2f'%(N,(np.asarray(r['cert_key'])!=0).sum(),Tn,np.max(r['log_EI'])))
    tot=0; n=0
    for lab in labels[:10]:
        Q=z[lab+'|K-median']; pa=Q.sum(1); pb=Q.sum(0); P=np.outer(pa,pb).reshape(256)
        full,d0,d1=S.sample_split(P,N,Tn//10,rng,rs.split_num,rs.split_den)
        r=rs.decide_batch(full,d0,d1); tot+=(np.asarray(r['cert_key'])!=0).sum(); n+=Tn//10
    print('product N=%d certs=%d/%d'%(N,tot,n))
print('margins K-median min over files:',min(x['margin'] for x in out[6144]))
json.dump(out,open('/private/tmp/claude-501/s/460337186513/scratchpad/orch_recheck.json','w'),indent=1)
