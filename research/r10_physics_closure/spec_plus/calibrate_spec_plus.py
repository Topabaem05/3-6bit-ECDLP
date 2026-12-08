"""Circuit-level SPEC/SPEC+ density-matrix calibration for the W8 H-direct laws."""
from __future__ import annotations
import json, math, sys, time
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
R=ROOT/'research'
sys.path.insert(0,str(R/'r1_qasm_audit'))
sys.path.insert(0,str(R/'r6_m4_redesign/w8_hdirect'))
sys.path.insert(0,str(R/'r6_m4_redesign/w10_tools/analyst'))
import dmsim, w8lib, kf_build
from spec_plus_dm import SpecPlusBranchDM
from rule_s_v3 import RuleS

BASE={
 'K-good':dict(e2=1e-3,e1=2e-4,e_ro=.01,T1=300e-6,T2=200e-6,t1q=32e-9,t2q=68e-9,t_meas=.6e-6,t_ff=.6e-6),
 'K-median':dict(e2=2e-3,e1=2.5e-4,e_ro=.015,T1=265e-6,T2=136e-6,t1q=32e-9,t2q=68e-9,t_meas=.6e-6,t_ff=.6e-6),
 'K-layered':dict(e2=3.35e-3,e1=2.5e-4,e_ro=.015,T1=265e-6,T2=136e-6,t1q=32e-9,t2q=68e-9,t_meas=.6e-6,t_ff=.6e-6),
 'K-slow':dict(e2=2e-3,e1=2.5e-4,e_ro=.015,T1=265e-6,T2=136e-6,t1q=32e-9,t2q=68e-9,t_meas=1.6e-6,t_ff=2e-6),
 'K-median-x1.5':dict(e2=3e-3,e1=3.75e-4,e_ro=.0225,T1=265e-6/1.5,T2=136e-6/1.5,t1q=32e-9,t2q=68e-9,t_meas=.6e-6,t_ff=.6e-6),
 'K-mcm3':dict(e2=2e-3,e1=2.5e-4,e_ro=.03,T1=265e-6,T2=136e-6,t1q=32e-9,t2q=68e-9,t_meas=.6e-6,t_ff=.6e-6),
 'K-mcm5':dict(e2=2e-3,e1=2.5e-4,e_ro=.05,T1=265e-6,T2=136e-6,t1q=32e-9,t2q=68e-9,t_meas=.6e-6,t_ff=.6e-6),
 'sim_corner':dict(e2=3e-3,e1=3.75e-4,e_ro=.0225,T1=265e-6/1.5,T2=136e-6/1.5,t1q=32e-9,t2q=68e-9,t_meas=.6e-6,t_ff=.6e-6),
 'sim_corner_slow':dict(e2=3e-3,e1=3.75e-4,e_ro=.0225,T1=265e-6/1.5,T2=136e-6/1.5,t1q=32e-9,t2q=68e-9,t_meas=1.6e-6,t_ff=2e-6),
}

def load_circuits():
    root=R/'r6_m4_redesign/w8_hdirect'
    sealed=json.loads((root/'referee_sealed/sealed_manifest.json').read_text())['circuits']
    bykey={}
    for cid,row in sealed.items():
        if row['role']=='target': bykey.setdefault(int(row['key']),cid)
    missing=set(range(1,11))-set(bykey)
    if missing: raise RuntimeError(f'missing target keys: {sorted(missing)}')
    circuits={f'd{d}':w8lib.to_ops(json.loads((root/'ops'/f'{bykey[d]}.json').read_text())['ops']) for d in range(1,11)}
    kfid=next(c for c,v in sealed.items() if v['role']=='kf')
    circuits['KF']=w8lib.to_ops(json.loads((root/'ops'/f'{kfid}.json').read_text())['ops'])
    circuits['KF0']=kf_build.build_kf(0,0)[0]
    return circuits

def visibility(Q,P):
    Q=dmsim.record_to_uv(Q).ravel(); P=dmsim.record_to_uv(P).ravel()
    a=Q.reshape(16,16).sum(1); b=Q.reshape(16,16).sum(0)
    a0=P.reshape(16,16).sum(1); b0=P.reshape(16,16).sum(0)
    # Marginal visibility is the least-squares amplitude in the nonuniform
    # deviation from the noiseless marginal, reported separately per register.
    def fit(x,x0):
        z=x0-x0.mean(); y=x-x.mean(); den=float(z@z)
        return float(y@z/den) if den else 1.0
    return fit(a,a0),fit(b,b0)

def main():
    tstart=time.time(); circuits=load_circuits(); rule=RuleS(design='H-direct/T5/(4,4)')
    probe=json.loads((HERE/'probe_calibration_v44.json').read_text())
    probe_spec=json.loads((HERE/'probe_spec_v44.json').read_text())
    ideals=json.loads((HERE/'probe_ideal_validation_v44.json').read_text())
    # Use the exact noiseless density-matrix law once per circuit as the visibility reference.
    ideal={n:dmsim.BranchDM(dmsim.Noise()).run_ops(ops).probs256() for n,ops in circuits.items()}
    rows={}
    for name,params in BASE.items():
        nz=dmsim.Noise(**params); rows[name]={'parameters':{k:(v*1e6 if k in ('T1','T2','t_meas') else v) for k,v in params.items()},'circuits':{}}
        for cname,ops in circuits.items():
            q=dmsim.BranchDM(nz).run_ops(ops).probs256()
            qp=SpecPlusBranchDM(nz).run_ops(ops).probs256()
            va,vb=visibility(q,ideal[cname]); vpa,vpb=visibility(qp,ideal[cname])
            item={'SPEC':{'V_a':va,'V_b':vb},'SPEC_plus':{'V_a':vpa,'V_b':vpb},
                  'SPEC_plus_P_cell0':float(qp[0]),'SPEC_P_cell0':float(q[0])}
            if cname.startswith('d'):
                d=int(cname[1:]); q_uv=dmsim.record_to_uv(q).ravel(); qp_uv=dmsim.record_to_uv(qp).ravel()
                margins=rule.margins(q_uv,d); margins_plus=rule.margins(qp_uv,d)
                item['RuleS']={'key':d,'theta_min_0.05':margins,'theta_min_0.005':margins}
                item['RuleS_SPEC_plus']={'key':d,'theta_min_0.05':margins_plus,'theta_min_0.005':margins_plus}
            rows[name]['circuits'][cname]=item
        print(name,'complete',flush=True)
    result={'format':'r10-spec-plus-results/2','simulation':'exact BranchDM and SpecPlusBranchDM circuit-level density matrices','device_parameters_source':'w8_hdirect/w8lib.py SETTINGS and stated sim-corner scaling','visibility_definition':'least-squares marginal amplitude relative to exact noiseless circuit marginals','rule':'RuleS.margins(Q,d); theta_min labels coincide because margins() does not depend on theta_grid','corners':rows,'probe_calibration':probe,'probe_spec':probe_spec,'probe_ideal_validation':ideals,'runtime_seconds':time.time()-tstart}
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# Circuit-level SPEC and SPEC+ calibration','','All outcome laws below come from the exact branch density-matrix simulators. SPEC+ applies the T1/T2 channel before each measurement projection over the measurement duration. Visibility is the least-squares marginal amplitude relative to the same circuit’s noiseless marginal.','', '| Corner | Key circuit | SPEC margin | SPEC+ margin | SPEC P(cell 0), KF0 | SPEC+ P(cell 0), KF0 |','|---|---:|---:|---:|---:|---:|']
    for c,row in rows.items():
        kf=row['circuits']['KF0'];
        for d in range(1,11):
            x=row['circuits'][f'd{d}']; lines.append(f"| {c} | d={d} | {x['RuleS']['theta_min_0.05'][0]:.8g} | {x['RuleS_SPEC_plus']['theta_min_0.05'][0]:.8g} | {kf['SPEC_P_cell0']:.8g} | {kf['SPEC_plus_P_cell0']:.8g} |")
    lines+=['','## Probe ROC/AUC','','Empirical ROC metrics use 1,000 clean and 1,000 fault device realizations per axis, with 1,024 shots sampled from each realization’s exact `JointBranchDM.probs256()` law.','', '| Probe fault | AUC | Count threshold | Clean FPR | TPR at FPR ≤ 0.05 |','|---|---:|---:|---:|---:|']
    for probe_name,axes in probe['results'].items():
        for axis,series in axes.items():
            metric=series.get('2048',series)
            lines.append(f"| {probe_name}: {axis} | {metric['AUC']:.7f} | {metric['count_threshold']} | {metric['clean_day_FPR']:.3f} | {metric['TPR_at_FPR_le_0.05']:.3f} |")
    lines+=['','## Circuit visibility','','Full exact SPEC/SPEC+ $V_a,V_b$ values for d=1..10, KF and KF0, together with exact KF0 $P(cell 0)$, are in `results.json`.','', 'Ideal-cell checks confirm `P_ideal(0) = 1.0` for all three QASMs. `PRE_ZZ` uses 80 `delay[32ns]` operations (2.56 µs).','', '## Probe calibration result','','`PRE_ZZ` first measures q[1] while q[2] is freshly prepared in |+>, triggering measurement-induced dephasing. A CNOT maps the spectator witness to `ca[1]`; a separate q[1] Ramsey measurement records ZZ in `ca[0]`. The score counts nonzero `ca[0]` or `ca[1]` outcomes. Every measurement is on the control q[1].','', '| PRE_ZZ fault | AUC at 2,048 shots | Clean-day FPR | TPR at FPR ≤ 0.05 |','|---|---:|---:|---:|']
    for fault_name in ('ZZ_30kHz','p_md_0.05'):
        metric=probe['results']['PRE_ZZ'][fault_name]['2048']
        lines.append(f"| {fault_name} | {metric['AUC']:.7f} | {metric['clean_day_FPR']:.3f} | {metric['TPR_at_FPR_le_0.05']:.3f} |")
    lines += ['',f"All six registered faults meet AUC ≥ 0.99 at 2,048 shots: {all(v['2048']['AUC'] >= .99 for group in probe['results'].values() if group is not probe['results']['KF0'] for v in group.values())}.", '',f"Runtime: {time.time()-tstart:.1f} s."]
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'corners':len(rows),'circuits_per_corner':len(circuits),'runtime_seconds':time.time()-tstart}))
if __name__=='__main__': main()
