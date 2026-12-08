"""Wave2-B independent B4: naive 3x16=48-dim Kronecker/Kraus density-matrix reference (dict rec -> 48x48 rho), own Lindblad
construction of the qutrit relaxation, Choi-PSD checks, parity vs qutrit_dm.QutritLeakageDM on real H-direct/L-direct circuits,
and independent FC / margin recomputation on laws produced by the NAIVE reference (not by qutrit_dm).
Usage: .venv/bin/python -B verify_b4.py sim|analyze|choi"""
import sys, json, math, time
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np
from scipy.linalg import expm
ROOT=Path(__file__).resolve().parents[5]; R=ROOT/'research'; HERE=Path(__file__).resolve().parent
QL=R/'r10_physics_closure/qutrit_leakage'
for p in (QL,R/'r1_qasm_audit',R/'r6_m4_redesign/kf_gap/physics',R/'r6_m4_redesign/w8_hdirect',R/'r6_m4_redesign/w6_ldirect',R/'r6_m4_redesign/w2_decoder',R/'r6_m4_redesign/w10_tools/analyst',R/'r6_m4_redesign/w18_campaign_v4_4/analyst'):
    sys.path.insert(0,str(p))
import dmsim, physlib
import run_qutrit as RQ
from qutrit_dm import QutritLeakageDM
OUT=HERE/'b4_laws'; 

# ---------------- channel utilities (own code)
def choi_from_sop(S):  # S[a,c,b,d]: rho'_{ac}=sum S rho_{bd}  -> J[(a,b),(c,d)]
    d=S.shape[0]; return S.transpose(0,2,1,3).reshape(d*d,d*d)
def kraus_from_sop(S,tol=1e-12):
    d=S.shape[0]; J=choi_from_sop(S); J=0.5*(J+J.conj().T); w,v=np.linalg.eigh(J)
    assert w.min()>=-tol,('Choi not PSD',w.min())
    tr=np.einsum('abad->bd',J.reshape(d,d,d,d)); assert np.abs(tr-np.eye(d)).max()<=tol,'not TP'
    return [math.sqrt(max(l,0))*v[:,k].reshape(d,d) for k,l in enumerate(w) if l>1e-15]
def kraus_from_sop2(S,d0,d1,tol=1e-12):
    n=d0*d1; M=S.transpose(0,1,4,5,2,3,6,7).reshape(n*n,n*n); M=0.5*(M+M.conj().T); w,v=np.linalg.eigh(M)
    assert w.min()>=-tol,('Choi2 not PSD',w.min())
    tr=np.einsum('abad->bd',M.reshape(n,n,n,n)); assert np.abs(tr-np.eye(n)).max()<=tol
    return [math.sqrt(max(l,0))*v[:,k].reshape(n,n) for k,l in enumerate(w) if l>1e-15]
def kraus_ctrl_sop_check(Ks,dim):
    return float(np.abs(sum(K.conj().T@K for K in Ks)-np.eye(dim)).max())
# --- independent qutrit relaxation via Lindblad exponential
def lind_relax(t,T1,T2,TL):
    g1=1/T1; gL=1/TL if math.isfinite(TL) else 0.0; g2=1/T2; k1=max(0.0,2*(g2-0.5*g1)); k2=2*k1
    def E(i,j): m=np.zeros((3,3),complex); m[i,j]=1; return m
    Ls=[math.sqrt(g1)*E(0,1)]+([math.sqrt(gL)*E(1,2)] if gL>0 else [])+([math.sqrt(k1)*E(1,1),math.sqrt(k2)*E(2,2)] if k1>0 else [])
    I=np.eye(3); Lm=np.zeros((9,9),complex)   # row-major vec: vec(A rho B)=kron(A,B^T) vec(rho)
    for L in Ls: Lm+=np.kron(L,L.conj())-0.5*np.kron(L.conj().T@L,I)-0.5*np.kron(I,(L.conj().T@L).T)
    return expm(Lm*t).reshape(3,3,3,3)   # S[a,c,b,d]
# --- embedding in 48-dim space; axes order: ctrl(3) then work qubits (4,3,2,0)
Q_ORDER=(1,4,3,2,0); DIMS=(3,2,2,2,2)
_EMB={}
def embed(K,targets):
    pos=[Q_ORDER.index(q) for q in targets]; rest=[p for p in range(5) if p not in pos]
    order=pos+rest; dts=[DIMS[p] for p in order]; nt=len(pos)
    Kt=np.kron(K,np.eye(int(np.prod([DIMS[p] for p in rest])) if rest else 1)).reshape(*dts,*dts)
    inv=np.argsort(order); perm=list(inv)+[5+i for i in inv]
    return Kt.transpose(perm).reshape(48,48)
P2=np.diag([0,0,1.0]).astype(complex)
s_PAULI={'I':np.eye(2),'X':np.array([[0,1],[1,0]]),'Y':np.array([[0,-1j],[1j,0]]),'Z':np.diag([1,-1])}
def pad3(P): M=np.zeros((3,3),complex); M[:2,:2]=P; return M
def U1(op):
    if op[0]=='id': return np.eye(2,dtype=complex)
    import r1lib; return np.asarray(r1lib.op_matrix_1q(op),complex)
def _bitpos(x): return x if isinstance(x,int) else int(x[1])+(4 if x[0]=='cb' else 0)
def leakK(p):
    K=np.zeros((3,3),complex); K[2,1]=math.sqrt(p); return [np.diag([1,math.sqrt(1-p),1.0]).astype(complex),K]
class Naive:
    def __init__(s,nz,p_leak,e01,e10,p21,p_res,TL,phi):
        s.nz=nz;s.pl=p_leak;s.e01=e01;s.e10=e10;s.p21=p21;s.pr=p_res;s.TL=TL;s.phi=phi
        rho=np.zeros((48,48),complex); rho[0,0]=1; s.br={0:rho}; s.time=[0.0]*5; s.bt={}; s.cache={}
        s.p1=1.5*nz.e1; s.p2=1.25*nz.e2
    def kr(s,key,fn):
        if key not in s.cache: s.cache[key]=fn()
        return s.cache[key]
    def app(s,Ks,qs,keys=None,only=None):
        F=[embed(K,qs) for K in Ks]
        for r in (s.br if only is None else only):
            rho=s.br[r]; s.br[r]=sum(K@rho@K.conj().T for K in F)
    def work_relax(s,t): return s.kr(('wr',round(t*1e12)),lambda:kraus_from_sop(dmsim.relax_sop(t,s.nz.T1,s.nz.T2)))
    def ctrl_relax(s,t): return s.kr(('cr',round(t*1e12)),lambda:kraus_from_sop(lind_relax(t,s.nz.T1,s.nz.T2,s.TL)))
    def D1c(s): return [math.sqrt(1-s.p1)*np.diag([1,1,0.0]).astype(complex)+P2]+[math.sqrt(s.p1/3)*pad3(s_PAULI[k]) for k in 'XYZ']
    def D1w(s): return [math.sqrt(1-s.p1)*np.eye(2,dtype=complex)]+[math.sqrt(s.p1/3)*s_PAULI[k] for k in 'XYZ']
    def idle(s,q,t):
        dt=t-s.time[q]
        if dt>1e-15:
            s.app(s.ctrl_relax(dt) if q==1 else s.work_relax(dt),[q]); s.time[q]=t
    def gate(s,op):
        q=op[1]; U=U1(op)
        if q==1: big=np.eye(3,dtype=complex); big[:2,:2]=U
        else: big=U
        s.app([big],[q])
        if op[0]=='rz': return
        if q==1: s.app(s.D1c(),[1]); s.app(s.ctrl_relax(s.nz.t1q),[1])
        else: s.app(s.D1w(),[q]); s.app(s.work_relax(s.nz.t1q),[q])
        s.time[q]+=s.nz.t1q
    def cz(s,a,b):
        t0=max(s.time[a],s.time[b]); s.idle(a,t0); s.idle(b,t0)
        if 1 in (a,b):
            w=b if a==1 else a
            s.app([np.diag([1,1,1,-1,1,np.exp(1j*s.phi)]).astype(complex)],[1,w])
            Ks=[math.sqrt(1-s.p2)*np.kron(np.diag([1,1,0.0]),np.eye(2))+np.kron(P2,np.eye(2))]
            for x in 'IXYZ':
                for y in 'IXYZ':
                    if x+y!='II': Ks.append(math.sqrt(s.p2/15)*np.kron(pad3(s_PAULI[x]),s_PAULI[y]))
            s.app(Ks,[1,w]); s.app(s.ctrl_relax(s.nz.t2q),[1]); s.app(s.work_relax(s.nz.t2q),[w])
            if s.pl>0: s.app(leakK(s.pl),[1])
        else:
            s.app([np.diag([1,1,1,-1]).astype(complex)],[a,b]); Ks=[]
            for x in 'IXYZ':
                for y in 'IXYZ':
                    Ks.append(math.sqrt((1-s.p2) if x+y=='II' else s.p2/15)*np.kron(s_PAULI[x],s_PAULI[y]))
            s.app(Ks,[a,b]); s.app(s.work_relax(s.nz.t2q),[a]); s.app(s.work_relax(s.nz.t2q),[b])
        s.time[a]=s.time[b]=t0+s.nz.t2q
    def measure(s,q,b):
        Pk=[]
        for k in range(3 if q==1 else 2):
            P=np.zeros((3 if q==1 else 2,)*2,complex); P[k,k]=1; Pk.append(embed(P,[q]))
        new={}
        for r,rho in s.br.items():
            bl=[P@rho@P for P in Pk]
            if q==1: r0=(1-s.e01)*bl[0]+s.e10*bl[1]+(1-s.p21)*bl[2]; r1=s.e01*bl[0]+(1-s.e10)*bl[1]+s.p21*bl[2]
            else: r0=(1-s.e01)*bl[0]+s.e10*bl[1]; r1=s.e01*bl[0]+(1-s.e10)*bl[1]
            new[r]=r0; new[r|(1<<b)]=r1
        s.br=new
        if q==1:
            p=1-math.exp(-s.nz.t_meas/s.TL) if (math.isfinite(s.TL) and s.nz.t_meas>0) else 0.0
            if p>0: s.app([np.diag([1,1,math.sqrt(1-p)]).astype(complex),math.sqrt(p)*np.array([[0,0,0],[0,0,1],[0,0,0]],complex)],[1])
        s.time[q]+=s.nz.t_meas; s.bt[b]=s.time[q]
    def cond(s,b,body):
        q=body[0][1]; bt=s.bt[b]; fresh=abs(bt-s.time[q])<1e-15
        t0=max(s.time[q],bt+s.nz.t_ff) if fresh else s.time[q]+s.nz.t_if_old
        s.idle(q,t0); d=3 if q==1 else 2; steps=[]; dur=0.0
        for o in body:
            U=U1(o); big=np.eye(d,dtype=complex); big[:2,:2]=U; steps.append(([big],))
            if o[0]!='rz':
                if q==1: steps+= [(s.D1c(),),(s.ctrl_relax(s.nz.t1q),)]
                else: steps+= [(s.D1w(),),(s.work_relax(s.nz.t1q),)]
                dur+=s.nz.t1q
        setk=[r for r in s.br if (r>>b)&1]; unsetk=[r for r in s.br if not (r>>b)&1]
        idle_K=(s.ctrl_relax(dur) if q==1 else s.work_relax(dur)) if dur>0 else None
        isreset=fresh and any(o[0] in('sx','x') for o in body)
        if q==1 and isreset and s.pr>0:
            old={r:s.br[r].copy() for r in setk}
            for (K,) in steps: s.app(K,[q],only=setk)
            res={r:s.br[r] for r in setk}
            for r in setk: s.br[r]=old[r]
            if idle_K is not None: s.app(idle_K,[q],only=setk)
            for r in setk: s.br[r]=(1-s.pr)*res[r]+s.pr*s.br[r]
        else:
            for (K,) in steps: s.app(K,[q],only=setk)
        if idle_K is not None: s.app(idle_K,[q],only=unsetk)
        s.time[q]=t0+dur
    def step(s,op):
        k=op[0]
        if k=='cz': s.cz(op[1],op[2])
        elif k in('rz','sx','x','id'): s.gate(op)
        elif k=='measure': s.measure(op[1],_bitpos(op[2]))
        elif k=='if': s.cond(_bitpos(op[1]),op[2])
        else: raise ValueError(op)
def observables(s,rq):
    P=np.zeros(256)
    for r,rho in s.br.items(): P[r]+=np.trace(rho).real
    uv=np.zeros((16,16))
    for r in range(256): uv[r&15,r>>4]+=P[r]
    tot=sum(s.br.values()); t4=tot.reshape(3,16,3,16); rawW=np.einsum('cick->ik',t4)
    wpos={q:3-i for i,q in enumerate((4,3,2,0))}
    perm=[sum(((f>>j)&1)<<wpos[rq[j]] for j in range(4)) for f in range(16)]
    return dict(uv=uv,probs=P,rho_w=rawW[np.ix_(perm,perm)],pops=np.real(np.einsum('cici->c',t4)))
def run(nz,ops,rq,doms,p_leak,TL=None,phi=math.pi/2,e01=0.015,e10=0.015,p21=0.9,p_res=0.01):
    s=Naive(nz,p_leak,e01,e10,p21,p_res,nz.T1/2 if TL is None else TL,phi); stages=[]; i=0; sidx=0
    while i<len(ops):
        s.step(ops[i])
        if ops[i][0]=='measure':
            if i+1<len(ops) and ops[i+1][0]=='if': i+=1; s.step(ops[i])
            o=observables(s,rq); dg=np.real(np.diag(o['rho_w'])); dom=doms[min(sidx+1,len(doms)-1)]
            stages.append(dict(occ=float(1-dg[dom].sum()),p2=float(o['pops'][2]))); sidx+=1
        i+=1
    o=observables(s,rq); o['stages']=stages; o['trace_err']=abs(o['probs'].sum()-1)
    o['min_eig']=min(float(np.linalg.eigvalsh(0.5*(r+r.conj().T)).min()) for r in s.br.values() if np.trace(r).real>1e-14)
    return o
DOMS=[[0],[0,10],[0,1,6,10],[0,1,2,3,6,8,9,10],list(range(11))]
if __name__=='__main__':
    mode=sys.argv[1]; km=physlib.SETTINGS['K-median']; nz=dmsim.Noise(**km)
    h_t,h_kf,h_kf0,l_t=RQ.load_circuits(); import w8lib as W8
    doms=W8.v_reachable_domains(4)+[list(range(11))]
    assert [sorted(d) for d in doms[:4]]==[sorted(d) for d in DOMS[:4]]
    if mode=='sim':
        from multiprocessing import Pool
        OUT.mkdir(exist_ok=True)
        tasks=[]
        for pl in (0.0,5e-4,1e-3,3e-3):
            for k in range(1,11): tasks+= [('H',k,pl),('L',k,pl)]
            tasks+= [('KF',0,pl),('KF0',0,pl)]
        def job(t):
            des,k,pl=t; fn=OUT/f'{des}_{k}_{pl:g}.npz'
            if fn.exists(): return str(fn)
            c={'H':lambda:h_t[k],'L':lambda:l_t[k],'KF':lambda:h_kf,'KF0':lambda:h_kf0}[des]()
            t0=time.time(); o=run(nz,c['ops'],c['rq'],doms,pl)
            # parity vs producer
            sim=QutritLeakageDM(noise=nz,p_leak=pl,e01=.015,e10=.015,p21=.9,p_residue=.01,T_L=km['T1']/2,leak_cz=('phase',math.pi/2))
            st=sim.run_ops_staged(c['ops'],c['rq'],doms)
            par=dict(uv=float(np.abs(o['uv']-st['uv_law']).max()),probs=float(np.abs(o['probs']-st['probs256']).max()),
                     rho_w=float(np.abs(o['rho_w']-sim.work_reduced_dm(c['rq'])).max()),pops=float(np.abs(np.array(o['pops'])-np.array(sim.control_populations())).max()),
                     stage_occ=float(max(abs(a['occ']-b['Dk_plus_1_c_occ']) for a,b in zip(o['stages'],st['stages']))),
                     stage_p2=float(max(abs(a['p2']-b['p_ctrl_2']) for a,b in zip(o['stages'],st['stages']))),n_stage=(len(o['stages']),len(st['stages'])))
            np.savez(fn,uv=o['uv'],probs=o['probs'],par=json.dumps(par),trace_err=o['trace_err'],min_eig=o['min_eig'],secs=time.time()-t0)
            return str(fn)
        import multiprocessing as mp
        with mp.get_context('fork').Pool(int(sys.argv[2]) if len(sys.argv)>2 else 8) as pool:
            for f in pool.imap_unordered(job,tasks): print(f,flush=True)
    if mode=='choi':
        import qutrit_dm as Q
        rep={}
        # (1) my Lindblad vs producer relax_ctrl_sop
        dev=0.0
        for t in (32e-9,68e-9,0.6e-6,2.56e-6,20e-6):
            for TL in (km['T1']/2,math.inf,50e-6):
                mine=lind_relax(t,km['T1'],km['T2'],TL); prod=Q.relax_ctrl_sop(t,km['T1'],km['T2'],None if not math.isfinite(TL) else TL)
                dev=max(dev,float(np.abs(mine-prod).max())); kraus_from_sop(mine)  # PSD/TP assert
        rep['relax_ctrl_vs_lindblad_maxdev']=dev
        # (2) Choi PSD + TP of producer constituent channels
        def cp(S,dims=None):
            J=S.transpose(0,2,1,3).reshape(S.shape[0]**2,-1) if S.ndim==4 else S.transpose(0,1,4,5,2,3,6,7).reshape((S.shape[0]*S.shape[1])**2,-1)
            n=S.shape[0] if S.ndim==4 else S.shape[0]*S.shape[1]; w=np.linalg.eigvalsh(0.5*(J+J.conj().T)).min()
            tr=np.einsum('abad->bd',J.reshape(n,n,n,n)); return float(w),float(np.abs(tr-np.eye(n)).max())
        chans={'dep1_ctrl':Q.dep1_ctrl_sop(3.75e-4),'dep2_cw':Q.dep2_cw_sop(2.5e-3),'leak':Q.leak_ctrl_sop(3e-3),'decay2':Q.decay2_ctrl_sop(0.004),
               'cz_phase':Q.cz_cw_unitary_sop(('phase',math.pi/2)),'cz_dephase':Q.cz_cw_unitary_sop('dephase'),'cz_none':Q.cz_cw_unitary_sop('none')}
        for k,S in chans.items(): rep['choi_'+k]=dict(zip(('min_eig','tp_err'),cp(S)))
        # (3) circuit-level reset op on a superposition (work qubit and control) -- real method QutritLeakageDM.reset
        for tag,q in (('work_q0',0),('control_q1',1)):
            for pr in (0.0,0.01):
                s=QutritLeakageDM(noise=nz,p_leak=0,e01=0,e10=0,p21=1,p_residue=pr,T_L=math.inf,leak_cz='none')
                s.step_op(('sx',q)); s.flush_all(); tr0=s.trace_error(); s.reset(q); s.flush_all()
                rep[f'reset_{tag}_pres{pr}']=dict(trace_before=1-tr0 if False else float(s.probs256().sum()),min_eig=s.minimum_eigenvalue())
        K0=np.array([[1,math.sqrt(.99)],[0,0]]);K1=np.array([[0,0],[0,math.sqrt(.01)]]); rep['reset_kraus_completeness_err_work']=float(np.abs(K0.T@K0+K1.T@K1-np.eye(2)).max())
        # circuits using 'reset' op?
        used=[ (d,k) for d,tt in (('H',h_t),('L',l_t)) for k,c in tt.items() if any(o[0]=='reset' for o in c['ops'])]; rep['real_circuits_with_reset_op']=used+[('KF',any(o[0]=='reset' for o in h_kf['ops'])),('KF0',any(o[0]=='reset' for o in h_kf0['ops']))]
        (HERE/'verify_b4_choi.json').write_text(json.dumps(rep,indent=1,default=str)); print(json.dumps(rep,indent=1,default=str))
    if mode=='analyze':
        import rule_s_v3 as RS3, rule_s_v4 as RS4, decoder as DEC
        rep={'parity':{},'levels':{}}; rng=np.random.default_rng(20261208)
        rs={'H':(RS3.RuleS(design='H-direct/T5/(4,4)'),RS4.RuleS(design='H-direct/T5/(4,4)')),'L':(RS3.RuleS(design='L-direct/T5/(4,4)'),RS4.RuleS(design='L-direct/T5/(4,4)'))}
        worst={}
        for f in sorted(OUT.glob('*.npz')):
            z=np.load(f,allow_pickle=True); par=json.loads(str(z['par']))
            for k in ('uv','probs','rho_w','pops','stage_occ','stage_p2'): worst[k]=max(worst.get(k,0),par[k])
            worst['trace_err']=max(worst.get('trace_err',0),float(z['trace_err'])); worst['min_eig_min']=min(worst.get('min_eig_min',1),float(z['min_eig']))
            assert par['n_stage'][0]==par['n_stage'][1]
        rep['parity']=dict(n_files=len(list(OUT.glob('*.npz'))),worst=worst)
        for pl in (0.0,5e-4,1e-3,3e-3):
            lv={}
            for des in ('H','L'):
                laws={k:np.load(OUT/f'{des}_{k}_{pl:g}.npz')['uv'] for k in range(1,11)}
                etas=[float(DEC.projection(laws[k],4,4)['eta_star'][k]) for k in range(1,11)]
                m3=[rs[des][0].margins(laws[k].ravel(),k)[0] for k in range(1,11)]; m4=[rs[des][1].margins(laws[k].ravel(),k)[0] for k in range(1,11)]
                fc3=fc4=cc3=cc4=0; tabs=0
                for k in range(1,11):
                    Q=np.clip(laws[k].ravel(),0,None); Q/=Q.sum()
                    full,d0,d1,folds=RQ.sample_paired_tables(Q,1000,rng)
                    r3=rs[des][0].decide_batch(full,d0,d1,return_pairs=False); r4=rs[des][1].decide_batch(folds,return_pairs=False)
                    c3,c4=r3['cert_key'],r4['cert_key']; fc3+=int(((c3!=0)&(c3!=k)).sum()); fc4+=int(((c4!=0)&(c4!=k)).sum()); cc3+=int((c3==k).sum()); cc4+=int((c4==k).sum()); tabs+=1000
                lv[des]=dict(eta_mean=float(np.mean(etas)),m432_min=float(np.min(m3)),m432_mean=float(np.mean(m3)),m44_min=float(np.min(m4)),m44_mean=float(np.mean(m4)),tables=tabs,FC_v432=fc3,FC_v44=fc4,CC_v432=cc3,CC_v44=cc4)
            rep['levels'][f'{pl:g}']=lv; print(pl,json.dumps(lv),flush=True)
        res=json.load(open(QL/'results.json'))
        cmp={}
        for pl,lv in rep['levels'].items():
            ag=res['levels'][pl]['designs'] if 'levels' in res else None
        rep['producer_keys']=list(res.keys())[:10]
        (HERE/'verify_b4_analyze.json').write_text(json.dumps(rep,indent=1)); print(json.dumps(rep['parity'],indent=1))
