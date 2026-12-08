"""Wave2-B B3: law-level KF P(v=15) under joint 4-axis vs single-axis drift vs hetero-only, vs w18 p_v15_max=0.1129."""
import sys, json
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[5]; sys.path.insert(0,str(ROOT/'research/r10_physics_closure/joint_mc'))
import run_joint_mc as RJ, joint_dm
C=RJ._load_all_circuits(); ndays=int(sys.argv[1]); out={}
def pv15(P): r=np.arange(256); return float(P[(r>>4)==15].sum()) if False else float(P[(r&15)==15].sum())
for ri,reg in enumerate(RJ.REGIMES):
    rows=[]
    for day in range(ndays):
        rng=np.random.default_rng([987654,ri,day]); d=RJ._draw_regime_day(reg,rng); hn=RJ._cand_to_hnoise(d['cands'][0])
        ax4={'crosstalk':d['xt_a'],'coherent':d['coh_a'],'drift':{'det':d['det_a']}}
        r={}
        for tag,ax in (('joint4',ax4),('hetero_only',None),('det_only',{'drift':{'det':d['det_a']}}),('xt_only',{'crosstalk':d['xt_a']}),('coh_only',{'coherent':d['coh_a']})):
            P=joint_dm.JointBranchDM(hn,ax,spec_plus=True).campaign_law256(C['KF'],tol=0.05)
            # cell = 16*(rec&15)+(rec>>4)  => u=ca bits, v=cb bits ; v = cell&15
            r[tag]=float(P[(np.arange(256)&15)==15].sum())
        rows.append(r)
    out[reg]={t:{'mean':float(np.mean([x[t] for x in rows])),'p95':float(np.percentile([x[t] for x in rows],95)),'max':float(np.max([x[t] for x in rows])),'frac_gt_0.1129':float(np.mean([x[t]>0.1129 for x in rows]))} for t in rows[0]}
    print(reg,json.dumps(out[reg]),flush=True)
Path(__file__).with_name('verify_b3_kf_results.json').write_text(json.dumps(out,indent=1))
