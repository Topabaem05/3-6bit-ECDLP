"""Wave2-B independent B3 differential: FastJointDM/JointBranchDM vs unoptimized reference DMs on real campaign circuits,
over realizations drawn by the producer's own regime sampler. Read-only on targets.
Usage: PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B verify_b3.py NDAYS_PER_REGIME [circuits comma]"""
import sys, json, time, math
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[5]; JM=ROOT/'research/r10_physics_closure/joint_mc'
sys.path.insert(0,str(JM))
import run_joint_mc as RJ, j0_selftest as J0, joint_dm
import dmsim, hlib, cohlib, xtlib, driftlib, physlib
ndays=int(sys.argv[1]); circs=(sys.argv[2] if len(sys.argv)>2 else 'd3,KF,CALB').split(',')
only=int(sys.argv[3]) if len(sys.argv)>3 else None
C=RJ._load_all_circuits()
def nz_from(hn): return dmsim.Noise(e1=hn.e1[0],e2=0.0025,e_ro=0.5*(hn.e01[0]+hn.e10[0]),T1=hn.T1[0],T2=hn.T2[0],t1q=hn.t1q,t2q=hn.t2q,t_meas=hn.t_meas,t_ff=hn.t_ff)
res={}; worst={}
def upd(k,v): worst[k]=max(worst.get(k,0.0),v)
t0=time.time()
for ri,reg in enumerate(RJ.REGIMES):
    if only is not None and ri!=only: continue
    for day in range(ndays):
        rng=np.random.default_rng([987654,ri,day]); d=RJ._draw_regime_day(reg,rng)
        hn=RJ._cand_to_hnoise(d['cands'][0]); nz=nz_from(hn)
        xt=dict(d['xt_a']); coh=d['coh_a']; det=d['det_a']
        for cn in circs:
            ops=C[cn]; tag=f'{reg}'
            # hetero
            P=joint_dm.JointBranchDM(hn).probs256(ops); upd(tag+'|hetero',float(np.abs(P-hlib.HBranchDM(hn).run_ops(ops).probs256()).max()))
            # coherent
            P=joint_dm.JointBranchDM(nz,{'coherent':coh}).probs256(ops); upd(tag+'|coh',float(np.abs(P-cohlib.CohBranchDM(nz,**coh).run_ops(ops).probs256()).max()))
            # xt (tol=0)
            x2=dict(xt); kap=x2.pop('kappa'); P=joint_dm.JointBranchDM(nz,{'crosstalk':xt}).probs256(ops,tol=0.0)
            ref=xtlib.law256(ops,'K-median',xtlib.XT(**x2),extra=physlib.PhysExtra(kappa=kap),nz=nz) if False else None
            # drift
            dk={'det':det,'e01':0.03,'e10':0.02}
            P=joint_dm.JointBranchDM(nz,{'drift':dk}).probs256(ops)
            ref=driftlib.DriftDM({**nz.__dict__,**dk}).run_ops(ops).probs256(); upd(tag+'|drift',float(np.abs(P-ref).max()))
            # 4-axis vs producer naive ref + C-vs-numpy kernel + CPTP
            ax={'crosstalk':xt,'coherent':coh,'drift':{'det':det}}
            P4=joint_dm.JointBranchDM(hn,ax).probs256(ops,tol=0.0)
            upd(tag+'|sum_err',abs(float(P4.sum())-1)); upd(tag+'|neg',float(max(0,-P4.min())))
            if day<max(3,ndays//10):
                upd(tag+'|4axis_vs_naive',float(np.abs(P4-J0.naive_4axis_ref(ops,hn,xt,coh,det)).max()))
            if day<max(3,ndays//10) and joint_dm._CKERNEL is not None:
                k=joint_dm._CKERNEL; joint_dm._CKERNEL=None
                try: Pn=joint_dm.JointBranchDM(hn,ax).probs256(ops,tol=0.0)
                finally: joint_dm._CKERNEL=k
                upd(tag+'|C_vs_numpy',float(np.abs(P4-Pn).max()))
            # xt-only vs xtlib
        # xt-only single check on first circuit
        ops=C[circs[0]]; x2=dict(xt); kap=x2.pop('kappa')
        P=joint_dm.JointBranchDM(nz,{'crosstalk':xt}).probs256(ops,tol=0.0)
        ref=xtlib.law256(ops,'K-median',xtlib.XT(**x2),extra=physlib.PhysExtra(kappa=kap),nz=nz)
        upd(reg+'|xt',float(np.abs(P-ref).max()))
    print(reg,'done',round(time.time()-t0,1),flush=True)
out={'ndays_per_regime':ndays,'circuits':circs,'c_kernel_active':joint_dm._CKERNEL is not None,'worst_abs_dev':worst,'max_over_all':max(v for k,v in worst.items() if not k.endswith(('sum_err','neg'))),'elapsed':time.time()-t0}
Path(__file__).with_name(f'verify_b3_parity_{ndays}_r{only}.json').write_text(json.dumps(out,indent=1)); print(json.dumps(out,indent=1))
