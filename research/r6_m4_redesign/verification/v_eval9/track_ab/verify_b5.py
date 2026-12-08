"""Wave2-B B5 independent checks: (1) ideal P(0)=1 via Statevector/dmsim branches on my own prefix cut, (2) engine cross-check of SPEC vs SPEC+ KF0 P(cell0)/visibility
JointBranchDM(spec_plus) vs SpecPlusBranchDM/BranchDM, (3) R4 honest pass rate per corner vs threshold 0.35 (count>=717 of 2048), exact binomial."""
import sys, json, math, re
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[5]; R=ROOT/'research'
for p in (R/'r10_physics_closure/joint_mc',R/'r10_physics_closure/spec_plus'): sys.path.insert(0,str(p))
import run_joint_mc as RJ, joint_dm, dmsim, physlib, spec_plus_dm as SPD
from qiskit import qasm3
from qiskit.quantum_info import Statevector
from math import comb
rep={}
# (1) ideal
ideal={}
for nm in ('PRE_Q23','PRE_CPOR','PRE_ZZ'):
    src=(R/f'r10_physics_closure/spec_plus/qasms/{nm}.qasm').read_text()
    lines=src.splitlines(); first=next(i for i,l in enumerate(lines) if ' = measure ' in l)
    meas=sorted({int(m) for m in re.findall(r'=\s*measure\s+q\[(\d+)\]',src)})
    pre=[l for l in lines[:first] if not l.strip().startswith('barrier')]
    sv=Statevector.from_instruction(qasm3.loads('\n'.join(pre))); pr=sv.probabilities()
    p0_qiskit=float(sum(p for i,p in enumerate(pr) if all(((i>>q)&1)==0 for q in meas)))
    ops=RJ._parse_spec_qasm(R/f'r10_physics_closure/spec_plus/qasms/{nm}.qasm')
    P=dmsim.run_statevector_branches(ops); 
    pv=P[0] if isinstance(P,tuple) else P
    try: p0_dm=float(np.asarray(pv).ravel()[0]) if not isinstance(pv,dict) else float(pv.get(0,0.0))
    except Exception as e: p0_dm=repr(e)
    pj=float(joint_dm.JointBranchDM(dmsim.Noise()).campaign_law256(ops,tol=0.5)[0])
    ideal[nm]={'measured_qubits':meas,'P0_qiskit_prefix':p0_qiskit,'dmsim_statevector_first':p0_dm,'P0_joint_noiseless':pj,'n_ops':len(ops),'abs_dev_from_1':[abs(p0_qiskit-1),abs(pj-1)]}
rep['ideal']=ideal
# (2) engines
km=physlib.SETTINGS
corners=['K-good','K-median','K-layered','K-slow','K-median-x1.5','K-mcm3','K-mcm5']
ks=json.load(open(R/'r10_physics_closure/spec_plus/results.json'))
kf0=RJ.hlib.circuits()['KF0'] if hasattr(RJ,'hlib') else None
eng={}
for c in corners:
    nz=dmsim.Noise(**km[c]) if c in km else None
    if nz is None: continue
    j0=joint_dm.JointBranchDM(nz,spec_plus=False).campaign_law256(kf0,tol=0.5)[0]; j1=joint_dm.JointBranchDM(nz,spec_plus=True).campaign_law256(kf0,tol=0.5)[0]
    b0=SPD.dmsim.BranchDM(nz).run_ops(kf0).probs256()[0]; b1=SPD.SpecPlusBranchDM(nz).run_ops(kf0).probs256()[0]
    eng[c]={'joint_spec':float(j0),'branch_spec':float(b0),'joint_specplus':float(j1),'branch_specplus':float(b1)}
rep['kf0_p0_engines']=eng
# (3) R4 honest pass rates, count threshold: reject if count(cell0) < ceil(0.35*2048)=717
thr=math.ceil(0.35*2048); rep['R4_count_threshold']=thr
def binom_cdf(n,p,k): return sum(comb(n,i)*p**i*(1-p)**(n-i) for i in range(k+1))
def cdf_big(n,p,k):
    from math import lgamma,log,exp
    s=0.0
    for i in range(k+1): s+=exp(lgamma(n+1)-lgamma(i+1)-lgamma(n-i+1)+i*math.log(p)+(n-i)*math.log(1-p))
    return s
r4={}
for c,v in eng.items():
    p=v['joint_specplus']; r4[c]={'P0_specplus':p,'expected_count_2048':2048*p,'honest_reject_prob':cdf_big(2048,p,thr-1)}
for nm,p in (('sim_corner(=x1.5 per results)',ks.get('x',None)),):
    pass
rep['R4_honest_reject']=r4
Path(__file__).with_name('verify_b5_results.json').write_text(json.dumps(rep,indent=1,default=str)); print(json.dumps(rep,indent=1,default=str))
