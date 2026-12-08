"""probe_recalib_2048.py -- v4.4 recalibration (CONTROL-ONLY variants of PRE_Q23 / PRE_CPOR from ../probe_src; PRE_ZZ as shipped) of the spec_plus R5-R7 probes at 2,048 shots per PUB (PRE = 7 x 2,048) and of R4.
Adapted from research/r10_physics_closure/spec_plus/calibrate_probes.py (read-only source; same exact-law JointBranchDM channel
model with spec_plus=True, same fault set, same QASMs) with: SHOTS = 2048, 2000 realizations per class, clean single count
count thresholds at clean-day FPR <= 0.01 (PRE_Q23 ctrl0, PRE_CPOR ctrl0, PRE_ZZ nz_nonzero), R4 count_min from the exact binomial at the SPEC+ corners.
Output: ../out/probe_calibration_2048.json.  Run: PYTHONDONTWRITEBYTECODE=1 python -I -B probe_recalib_2048.py"""
from __future__ import annotations
import json, math, re, sys, time, os
from pathlib import Path
import numpy as np
from scipy.stats import rankdata

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]; R=ROOT/'research'
SP=R/'r10_physics_closure/spec_plus'
OUTD=HERE.parent/'out'
PS=HERE.parent/'probe_src'
for p in (R/'r1_qasm_audit',R/'r6_m4_redesign/kf_gap/physics',R/'r9_robustness/crosstalk',R/'r9_robustness/coherent',R/'r9_robustness/drift',R/'r9_robustness/hetero',R/'r10_physics_closure/joint_mc',R/'r10_physics_closure/spec_plus'):
    sys.path.insert(0,str(p))
import dmsim, joint_dm

SHOTS=2048
REALIZATIONS=int(os.environ.get('SPECPLUS_REALIZATIONS','2000'))
SEED=440512
GOOD=dict(e1=2e-4,e2=1e-3,e_ro=.01,T1=300e-6,T2=200e-6,t1q=32e-9,t2q=68e-9,t_meas=.6e-6,t_ff=.6e-6)

def parse_qasm(path):
    src=Path(path).read_text()
    src=re.sub(r'//[^\n]*','',src)
    src=re.sub(r';\s*}', ' }', src)
    src=re.sub(r'}(?=\s*(?:barrier|ca\[|cb\[))','};',src)
    ops=[]; tq=[0.0]*5; bt={}
    t1q,t2q,t_meas,t_ff=GOOD['t1q'],GOOD['t2q'],GOOD['t_meas'],GOOD['t_ff']
    for stmt in src.split(';'):
        s=' '.join(stmt.split())
        if not s or s.startswith('OPENQASM') or s.startswith('include') or s.startswith('qubit') or s.startswith('bit'): continue
        if s.startswith('barrier'):
            m_t=max(tq)
            for qi in range(5):
                dt=m_t-tq[qi]
                if dt>1e-15:
                    ops.append(('id',qi,dt))
                    tq[qi]=m_t
            continue
        m=re.fullmatch(r'(rz\(([-+0-9.eE]+)\)|sx|x|id) q\[(\d+)\]',s)
        if m:
            g=m.group(1).split('(')[0]; q=int(m.group(3))
            if g=='rz': ops.append(('rz',q,float(m.group(2))))
            elif g=='id': ops.append(('id',q,32e-9)); tq[q]+=32e-9
            else: ops.append((g,q)); tq[q]+=t1q
            continue
        m=re.fullmatch(r'cz q\[(\d+)\], q\[(\d+)\]',s)
        if m:
            a,b=int(m.group(1)),int(m.group(2))
            st=max(tq[a],tq[b]); tq[a]=tq[b]=st+t2q
            ops.append(('cz',a,b)); continue
        m=re.fullmatch(r'(ca|cb)\[(\d+)\] = measure q\[(\d+)\]',s)
        if m:
            reg,bi,q=m.group(1),int(m.group(2)),int(m.group(3))
            tq[q]+=t_meas; bt[(reg,bi)]=tq[q]
            ops.append(('measure',q,(reg,bi))); continue
        m=re.fullmatch(r'if \(ca\[(\d+)\] == true\) \{ x q\[(\d+)\];? \}',s)
        if m:
            bi,q=int(m.group(1)),int(m.group(2))
            fbt=bt[('ca',bi)]
            tq[q]=max(tq[q],fbt+t_ff)+t1q
            ops.append(('if',('ca',bi),[('x',q)])); continue
        raise ValueError(f'unsupported QASM statement: {s}')
    return ops

def law(ops,params,axes=None):
    nz=dmsim.Noise(**params)
    return np.asarray(joint_dm.JointBranchDM(nz,axes=axes,spec_plus=True).probs256(ops),float)

def score_samples(rng,ops,params,axes,kind,n=REALIZATIONS):
    vals=np.empty(n,dtype=np.int32)
    for i in range(n):
        p=dict(params)
        # Realizations represent small day-to-day calibration variation.
        for k,sd in (('e1',.08),('e2',.08),('e_ro',.05),('T1',.06),('T2',.06)):
            if p.get(k) is not None: p[k]*=float(rng.normal(1,sd))
        Q=law(ops,p,axes)
        rec=rng.multinomial(SHOTS,np.maximum(Q,0)/np.maximum(Q,0).sum())
        if kind=='q23': vals[i]=int(sum(rec[j] for j in range(256) if (j>>4)&1))
        elif kind=='c34': vals[i]=int(sum(rec[j] for j in range(256) if j&17))
        elif kind=='ctrl0': vals[i]=int(sum(rec[j] for j in range(256) if j&1))
        elif kind=='coherent': vals[i]=int(sum(rec[j] for j in range(256) if j&19))
        elif kind=='repeat': vals[i]=int(sum(rec[j] for j in range(256) if ((j>>0)^(j>>1))&1))
        elif kind=='nz_nonzero': vals[i]=int(sum(rec[j] for j in range(256) if (j&3)!=0))
        elif kind=='kf0': vals[i]=int(SHOTS-rec[0])
    return vals

def auc(control,fault):
    n=len(control); m=len(fault); ranks=rankdata(np.r_[control,fault],method='average')
    return float((ranks[n:].sum()-m*(m+1)/2)/(n*m))

def operating_point(control,fault,alpha=0.01):
    # smallest integer threshold t with clean FPR P(count > t) <= alpha  (rule: DO_NOT_START iff count > t)
    for t in range(int(control.min()),int(max(control.max(),fault.max())+2)):
        fpr=float(np.mean(control>t))
        if fpr<=alpha:
            return {'count_threshold':t,'clean_day_FPR':fpr,'TPR':float(np.mean(fault>t)),'alpha_target':alpha}
    return {'count_threshold':int(control.max()),'clean_day_FPR':0.0,'TPR':float(np.mean(fault>control.max())),'alpha_target':alpha}

def main():
    start=time.time(); rng=np.random.default_rng(SEED)
    qs={name:parse_qasm(PS/f'{name}.qasm') for name in ('PRE_Q23','PRE_CPOR','PRE_ZZ')}
    cases=[
      ('PRE_Q23','Q23_RO_0.08','ctrl0',dict(GOOD,e_ro=.08),None),
      ('PRE_Q23','coupler_34_e2_0.04','ctrl0',dict(GOOD,e2=.04),None),
      ('PRE_CPOR','CP_phi_0.08','ctrl0',GOOD,{'coherent':{'phi_cz':.08}}),
      ('PRE_CPOR','OR_eps_sx_0.06','ctrl0',GOOD,{'coherent':{'eps_sx':.06}}),
      ('PRE_ZZ','ZZ_30kHz','nz_nonzero',GOOD,{'crosstalk':{'zz_khz':30.0}}),
      ('PRE_ZZ','p_md_0.05','nz_nonzero',GOOD,{'crosstalk':{'p_md':0.05}}),
    ]
    results={}; cache={}
    for probe,fault_name,score,fp,axes in cases:
        cp=(probe,score)
        if cp not in cache: cache[cp]=score_samples(rng,qs[probe],GOOD,None,score)
        clean=cache[cp]
        fault=score_samples(rng,qs[probe],fp,axes,score)
        results.setdefault(probe,{})[fault_name]={'shots_per_realization':SHOTS,'clean_realizations':len(clean),'fault_realizations':len(fault),'AUC':auc(clean,fault),**operating_point(clean,fault,0.01),'score':score}
        print(probe,fault_name,results[probe][fault_name]['AUC'],flush=True)
    # R4: registered rule = count(cell 0) >= count_min; threshold from exact binomial at the in-region SPEC+ corners
    from scipy.stats import binom
    rr=json.loads((SP/'results.json').read_text())
    p0={n:v['circuits']['KF0']['SPEC_plus_P_cell0'] for n,v in rr['corners'].items()}
    pmin=min(p0.values())
    r4={'p0_by_corner_SPEC_plus':p0,'worst_in_region_p0':pmin,'shots':SHOTS,'candidates':{}}
    for thr in (0.30,0.31,0.32,0.33,0.34,0.35):
        cmin=int(math.ceil(thr*SHOTS))
        # rule: DO_NOT_START iff count(cell 0) < count_min.  Exact false-alarm at each in-region corner:
        r4['candidates'][str(thr)]={'count_min':cmin,'false_alarm_by_corner':{n:float(binom.cdf(cmin-1,SHOTS,p)) for n,p in p0.items()},
                                    'max_false_alarm':max(float(binom.cdf(cmin-1,SHOTS,p)) for p in p0.values())}
    results['R4']=r4
    output={'format':'w18-probe-calibration-2048/1','seed':SEED,'shots':SHOTS,'realizations_per_class':REALIZATIONS,'results':results,'runtime_seconds':time.time()-start}
    OUTD.mkdir(exist_ok=True)
    (OUTD/'probe_calibration_2048.json').write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps({'runtime_seconds':time.time()-start,'results':results},indent=2))
if __name__=='__main__': main()
