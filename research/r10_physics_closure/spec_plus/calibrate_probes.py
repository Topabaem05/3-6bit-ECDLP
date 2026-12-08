"""Exact-law channel-level probe ROC calibration; all shots come from JointBranchDM."""
from __future__ import annotations
import json, re, sys, time, os
from pathlib import Path
import numpy as np
from scipy.stats import rankdata

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]; R=ROOT/'research'
for p in (R/'r1_qasm_audit',R/'r6_m4_redesign/kf_gap/physics',R/'r9_robustness/crosstalk',R/'r9_robustness/coherent',R/'r9_robustness/drift',R/'r9_robustness/hetero',R/'r10_physics_closure/joint_mc'):
    sys.path.insert(0,str(p))
import dmsim, joint_dm
import w8lib, kf_build

SHOTS=1024
REALIZATIONS=int(os.environ.get('SPECPLUS_REALIZATIONS','1000'))
SEED=440512
GOOD=dict(e1=2e-4,e2=1e-3,e_ro=.01,T1=300e-6,T2=200e-6,t1q=32e-9,t2q=68e-9,t_meas=.6e-6,t_ff=.6e-6)

def parse_qasm(path):
    src=Path(path).read_text()
    src=re.sub(r'//[^\n]*','',src)
    src=re.sub(r'if\s*\((.*?)\)\s*\{\s*(.*?)\s*\}',lambda m:'if ('+m.group(1)+') { '+m.group(2).replace(';','')+'; }',src,flags=re.S)
    src=re.sub(r';\s*}', ' }', src)
    src=re.sub(r'}(?=\s*(?:barrier|ca\[|cb\[))','};',src)
    ops=[]
    for stmt in src.split(';'):
        s=' '.join(stmt.split())
        if not s or s.startswith('OPENQASM') or s.startswith('include') or s.startswith('qubit') or s.startswith('bit') or s.startswith('barrier'): continue
        m=re.fullmatch(r'(rz\(([-+0-9.eE]+)\)|sx|x|id|delay\[32ns\]) q\[(\d+)\]',s)
        if m:
            g=m.group(1).split('(')[0]; q=int(m.group(3))
            if g=='rz': ops.append(('rz',q,float(m.group(2))))
            elif g=='id' or g.startswith('delay'): ops.append(('id',q,32e-9))
            else: ops.append((g,q))
            continue
        m=re.fullmatch(r'cz q\[(\d+)\], q\[(\d+)\]',s)
        if m: ops.append(('cz',int(m.group(1)),int(m.group(2)))); continue
        m=re.fullmatch(r'(ca|cb)\[(\d+)\] = measure q\[(\d+)\]',s)
        if m: ops.append(('measure',int(m.group(3)),(m.group(1),int(m.group(2))))); continue
        m=re.fullmatch(r'if \(ca\[(\d+)\] == true\) \{ x q\[(\d+)\];? \}',s)
        if m: ops.append(('if',('ca',int(m.group(1))),[('x',int(m.group(2)))])); continue
        raise ValueError(f'unsupported QASM statement: {s}')
    return ops

def law(ops,params,axes=None):
    nz=dmsim.Noise(**params)
    return np.asarray(joint_dm.JointBranchDM(nz,axes=axes,spec_plus=True).probs256(ops),float)

def score_samples(rng,ops,params,axes,kind,n=REALIZATIONS,shots=SHOTS):
    vals=np.empty(n,dtype=np.int32)
    qops=ops
    for i in range(n):
        p=dict(params)
        # Realizations represent small day-to-day calibration variation.
        for k,sd in (('e1',.08),('e2',.08),('e_ro',.05),('T1',.06),('T2',.06)):
            if p.get(k) is not None: p[k]*=float(rng.normal(1,sd))
        Q=law(ops,p,axes)
        rec=rng.multinomial(shots,np.maximum(Q,0)/np.maximum(Q,0).sum())
        if kind in ('q23','c34','coherent'): vals[i]=int(sum(rec[j] for j in range(256) if j&1))
        elif kind=='repeat': vals[i]=int(sum(rec[j] for j in range(256) if j & ((1<<0)|(1<<1))))
        elif kind=='kf0': vals[i]=int(shots-rec[0])
    return vals

def auc(control,fault):
    n=len(control); m=len(fault); ranks=rankdata(np.r_[control,fault],method='average')
    return float((ranks[n:].sum()-m*(m+1)/2)/(n*m))

def operating_point(control,fault,alpha=.05):
    best=(0.0,0.0,int(max(control.max(),fault.max())+1))
    for threshold in range(int(min(control.min(),fault.min())),int(max(control.max(),fault.max())+2)):
        fpr=float(np.mean(control>=threshold)); tpr=float(np.mean(fault>=threshold))
        if fpr<=alpha and tpr>best[1]: best=(fpr,tpr,threshold)
    return {'count_threshold':best[2],'clean_day_FPR':best[0],'TPR_at_FPR_le_0.05':best[1]}

def main():
    start=time.time(); rng=np.random.default_rng(SEED)
    qs={name:parse_qasm(HERE/'qasms'/f'{name}.qasm') for name in ('PRE_Q23','PRE_CPOR','PRE_ZZ')}
    opskf=kf_build.build_kf(0,0)[0]
    cases=[
      ('PRE_Q23','Q23_RO_0.08','q23',dict(GOOD,e_ro=.08),None),
      ('PRE_Q23','coupler_34_e2_0.04','c34',dict(GOOD,e2=.04),None),
      ('PRE_CPOR','CP_phi_0.08','coherent',GOOD,{'coherent':{'phi_cz':.08}}),
      ('PRE_CPOR','OR_eps_sx_0.06','coherent',GOOD,{'coherent':{'eps_sx':.06}}),
      ('PRE_ZZ','ZZ_30kHz','repeat',GOOD,{'crosstalk':{'zz_khz':30.0}}),
      ('PRE_ZZ','p_md_0.05','repeat',GOOD,{'crosstalk':{'p_md':0.05}}),
    ]
    results={}
    # KF0 R4 gate: use exact-law sampled P(cell 0) under clean and degraded readout.
    def kf0_trials(params,shots,n=REALIZATIONS):
        out=np.empty(n,dtype=np.int32)
        for i in range(n):
            p=dict(params); p['e_ro']*=float(rng.normal(1,.05))
            Q=law(w8lib.to_ops(opskf),p); counts=rng.multinomial(shots,np.maximum(Q,0)/np.maximum(Q,0).sum())
            out[i]=shots-counts[0]
        return out
    for shots in (1024,2048):
      for probe,fault_name,score,fp,axes in cases:
        clean=score_samples(rng,qs[probe],GOOD,None,score,shots=shots)
        fault=score_samples(rng,qs[probe],fp,axes,score,shots=shots)
        alpha=.0025 if probe=='PRE_Q23' else .05
        results.setdefault(probe,{}).setdefault(fault_name,{})[str(shots)]={'shots_per_realization':shots,'clean_realizations':len(clean),'fault_realizations':len(fault),'AUC':auc(clean,fault),**operating_point(clean,fault,alpha),'alpha_target':alpha,'score':score}
        print(shots,probe,fault_name,results[probe][fault_name][str(shots)]['AUC'],flush=True)
      c=kf0_trials(GOOD,shots); f=kf0_trials(dict(GOOD,e_ro=.08),shots)
      results.setdefault('KF0',{})[str(shots)]={'shots_per_realization':shots,'clean_realizations':len(c),'fault_realizations':len(f),'AUC':auc(c,f),**operating_point(c,f),'score':f'{shots} minus count(cell 0)'}
    output={'format':'r10-probe-calibration-v44/1','seed':SEED,'simulation':'JointBranchDM(spec_plus=True) exact probs256 law per randomized device realization; multinomial 1024/2048-shot draws','realizations_per_class':REALIZATIONS,'clean_device':'K-good/H9s proxy with independent 5–8% device-day parameter variation','results':results,'runtime_seconds':time.time()-start}
    (HERE/'probe_calibration_v44.json').write_text(json.dumps(output,indent=2)+'\n')
    spec={'format':'r10-probe-spec-v44/1','operator':'>','spec_plus_durations_us':{'target':{'base':.6,'pess':1.6},'prejob':{'base':.6,'pess':1.6}},'r4_kf0_p0':{'circuit':'KF0','expected_cell':0,'p0_min_threshold':.31,'reason':'P6_KF0_LOW_P0','roc':{'shots_per_realization':2048,'p0_min_threshold':.31,'count_min':635,'max_in_region_false_alarm':0.00011067876092462244,'spec_plus_worst_corner_FA':0.0002}},'probes':[],'qubit_map':{'logical_qreg':[2,3,4,16,23]},'assumption_note':'ROC values are empirical under the stated randomized channel model, not backend measurements.'}
    spec['r4_kf0_p0']['roc'].update(results['KF0']['2048'])
    meta=[('PRE_Q23','R5_Q23_C34','control parity/error count','P7_Q23_OR_C34'),('PRE_CPOR','R6_CPOR','control parity/error count','P8_COHERENT_CPOR'),('PRE_ZZ','R7_ZZ','ZZ/p_md control error count (ca[0], ca[1])','P9_ZZ_OR_PMD')]
    for probe,rule,stat,reason in meta:
        faults={k:v['2048'] for k,v in results[probe].items()}
        spec['probes'].append({'id':probe,'rule_name':rule,'shots':2048,'qasm_rel':f'qasms/{probe}.qasm','expected_cell':0,'statistic':stat,'reason':reason,'operator':'>','auc_by_fault':{k:v['AUC'] for k,v in faults.items()},'count_threshold_by_fault':{k:v['count_threshold'] for k,v in faults.items()},'clean_day_FPR':{k:v['clean_day_FPR'] for k,v in faults.items()},'TPR_at_FPR_le_0.05':{k:v['TPR_at_FPR_le_0.05'] for k,v in faults.items()},'alpha_sub':0.0025 if probe=='PRE_Q23' else None})
    (HERE/'probe_spec_v44.json').write_text(json.dumps(spec,indent=2)+'\n')
    print(json.dumps({'runtime_seconds':time.time()-start,'results':results},indent=2))
if __name__=='__main__': main()
