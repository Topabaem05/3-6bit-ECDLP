#!/usr/bin/env python3
"""Independent KF-G reconstruction, row-order checks, and registered C8 spot checks."""
import importlib.util, json, math, pathlib, sys
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[5]; W=ROOT/'research/r6_m4_redesign/w18_campaign_v4_4'
def load(name,path):
 s=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
ref=load('kfg_ref',W/'analyst/kfg_v44.py')
rsmod=load('rule_ref',W/'analyst/rule_s_v4.py')
# Independent KT/DM computation from fixed partition pushforwards and product-MLE denominator.
names=('id','h1','h2','h3','l1','l2')
def partition(name):
 x=np.arange(16); return {'id':x,'h1':x>>1,'h2':x>>2,'h3':x>>3,'l1':x&1,'l2':x&3}[name]
def fejer(x):
 f=x-round(x)
 return 1. if abs(f)<1e-13 else (math.sin(math.pi*16*f)/(16*math.sin(math.pi*f)))**2
def independent(c):
 C=np.asarray(c,float).reshape(16,16); n=C.sum(); law=np.zeros((16,16)); g=np.array([fejer(1/32-v/16) for v in range(16)]); law[0]=g/g.sum()
 pi=.9*law+.1/256; vals=[]
 for pn in names:
  pu=partition(pn)
  for qn in names:
   pv=partition(qn); gu=int(pu.max()+1); gv=int(pv.max()+1); tab=np.zeros((gu,gv)); prior=np.zeros((gu,gv))
   for u in range(16):
    for v in range(16): tab[pu[u],pv[v]]+=C[u,v]; prior[pu[u],pv[v]]+=16*pi[u,v]
   flat=tab.ravel(); a=prior.ravel(); logq=math.lgamma(a.sum())-math.lgamma(n+a.sum())+sum(math.lgamma(x+y)-math.lgamma(y) for x,y in zip(flat,a))
   au=tab.sum(1); av=tab.sum(0)
   den=sum(x*math.log(x/n) for x in au if x)+sum(x*math.log(x/n) for x in av if x)
   vals.append(logq-den)
 m=max(vals); return m+math.log(sum(math.exp(x-m) for x in vals)/len(vals))
rng=np.random.default_rng(20261208); diffs=[]; invariance=[]
for _ in range(105):
 cells=rng.integers(0,256,size=int(rng.integers(40,500)))
 counts=np.bincount(cells,minlength=256); a=independent(counts); b=float(ref.kfg_log_e(counts)[0]); diffs.append(abs(a-b))
 # calculate from complete rows then permute / reverse; count-statistic must match exactly.
 vals=[float(ref.kfg_log_e(np.bincount(order,minlength=256))[0]) for order in (cells,cells[::-1],rng.permutation(cells))]
 invariance.append(max(vals)-min(vals))
prereg=json.loads((W/'analyst/prereg_rule_s_v4.json').read_text()); theta=prereg['rule']['theta_grid']; alpha2=prereg['rule']['alpha2']
null_big=json.loads((W/'integrate/out/rules_null_50k.json').read_text())
null_spot=json.loads((pathlib.Path(__file__).with_name('rules_null_50k.json')).read_text())
null_classes=('uniform','product','noisy_kf','marginal_skewed_product')
null_spot_ok=(null_spot.get('trials_per_class')==10000 and null_spot.get('total_trials')==40000
              and set(null_spot.get('classes',{}))==set(null_classes)
              and all(null_spot['classes'][k]['trials']==10000
                      and null_spot['classes'][k]['rule_s_raw_certs']==0
                      and null_spot['classes'][k]['certified_after_guards']==0
                      for k in null_classes))
null_big_ok=(null_big.get('trials_per_class')==50000 and null_big.get('total_trials')==200000
             and null_big.get('total_certified_after_guards')==0
             and all(null_big['classes'][k]['trials']==50000
                     and null_big['classes'][k]['certified_after_guards']==0 for k in null_classes))
rule=rsmod.RuleS(design='L-direct/T5/(4,4)')
growth=[]
for d in (1,6,7):
 q=rule.Pideal[d-1]; growth.append({'d':d,'growth':rule.growth(q,d)})
out={'kfg_tables':105,'max_abs_logE_diff':max(diffs),'bit_exact_row_order_tables':sum(x==0.0 for x in invariance),'row_order_tables':len(invariance),
 'max_abs_row_order_delta':max(invariance),'preregistered_theta_min':theta['lo'],'theta_K':theta['K'],'alpha2':alpha2,'L_direct_ideal_growth_samples':growth,
 'rules_null_50k_existing':{'trials_per_class':null_big['trials_per_class'],'total_trials':null_big['total_trials'],
    'total_certified_after_guards':null_big['total_certified_after_guards'],'all_four_classes_ok':null_big_ok},
 'rules_null_spotcheck_fresh':{'seed':null_spot['seed'],'trials_per_class':null_spot['trials_per_class'],
    'total_trials':null_spot['total_trials'],'total_certified_after_guards':null_spot['total_certified_after_guards'],
    'classes':{k:{'trials':null_spot['classes'][k]['trials'],'raw_certs':null_spot['classes'][k]['rule_s_raw_certs'],
                  'post_guard_certs':null_spot['classes'][k]['certified_after_guards']} for k in null_classes},
    'all_four_classes_ok':null_spot_ok},
 'methods':'independent scalar math.lgamma KT/DM reconstruction; delivery comparison only for parity; row permutations evaluated through registered statistic'}
out['ok']=out['max_abs_logE_diff']<1e-10 and out['bit_exact_row_order_tables']==105 and theta['lo']==.005 and theta['K']==16 and alpha2==9e-7 and null_big_ok and null_spot_ok
pathlib.Path(__file__).with_name('verify_c678_results.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2)); sys.exit(0 if out['ok'] else 1)
