"""Wave2-B B5: does PRE_ZZ see ZZ>=30kHz in the UNMODIFIED simulators used by w18/B3 (xtlib.XtBranchDM / joint_dm.JointBranchDM)?"""
import sys, json, math
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[5]; JM=ROOT/'research/r10_physics_closure/joint_mc'; SP=ROOT/'research/r10_physics_closure/spec_plus'
sys.path.insert(0,str(JM)); sys.path.insert(0,str(SP))
import run_joint_mc as RJ, joint_dm, dmsim, xtlib, physlib
C=RJ._load_all_circuits(); ops=C['PRE_ZZ']
print('PRE_ZZ ops head:',ops[:4],'n_id=',sum(1 for o in ops if o[0]=='id'),'len',len(ops))
nz=dmsim.Noise(**physlib.SETTINGS['K-median'])
def repeat_err(P):   # record bits: ca0 = bit0 (first measure of q1), ca1 = bit1 (repeat); expected: both 0 ideally
    r=np.arange(256); return float(P[(r&3)!=0].sum())
res={}
for zz in (0.0,30.0,100.0,300.0):
    # xt axes with ONLY internal edge ZZ (no spectator, p_th=0, p_md=0)
    xt=dict(zz_khz=zz,zz_spec_khz=0.0,p_th=0.0,p_md=0.0,p_md_far=0.0,spill_c=0.0,drive_phase=0.0,kappa=0.0)
    Pj=joint_dm.JointBranchDM(nz,{'crosstalk':xt}).probs256(ops,tol=0.0)
    x2=dict(xt); x2.pop('kappa'); cfg=xtlib.XT(**x2)
    try:
        Px=xtlib.law256(ops,'K-median',cfg,extra=physlib.PhysExtra(kappa=0.0),nz=nz); xe=repeat_err(Px)
    except Exception as e: xe='xtlib raises '+repr(e)
    res[str(zz)]={'joint_repeat_err':repeat_err(Pj),'xtlib_repeat_err':xe,'joint_p0':float(Pj[0])}
    print(zz,res[str(zz)],flush=True)
# what does xtlib.insert_xt do to the ops list for an id gate?
cfg=xtlib.XT(zz_khz=30.0,zz_spec_khz=0.0,p_th=0.0)
try:
    o2=xtlib.insert_xt(ops,nz,cfg,{}); print('insert_xt len',len(ops),'->',len(o2))
except Exception as e: print('insert_xt on PRE_ZZ raises',repr(e)); res['insert_xt']=repr(e)
# producer's custom hook: spec_plus_dm 'id' op with explicit phase
import spec_plus_dm as SPD
ops_hook=[('id',o[1],32e-9,2*math.pi*30e3*32e-9) if o[0]=='id' else o for o in ops]
hook=SPD.SpecPlusBranchDM(nz).run_ops(ops_hook).probs256(); nohook=SPD.SpecPlusBranchDM(nz).run_ops(ops).probs256()
res['custom_hook']={'with_phase_repeat_err':repeat_err(hook),'no_phase_repeat_err':repeat_err(nohook)}
print(res['custom_hook'])
Path(__file__).with_name('verify_b5_zz_results.json').write_text(json.dumps(res,indent=1))
