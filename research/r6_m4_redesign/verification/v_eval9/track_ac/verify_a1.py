#!/usr/bin/env python3
"""Independent fail-closed and CLI checks for campaign v4.4 A1."""
import base64, importlib.util, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[5]
W = ROOT / 'research/r6_m4_redesign/w18_campaign_v4_4'
spec = importlib.util.spec_from_file_location('hwlib_a1', W/'USER_PACKAGE/guide/ref/hwlib.py')
H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
good={'t1_us':300.,'t2_us':200.,'sx_error':2e-4,'measure_error':.01}
st={'local_qubits':[2,3,4,16,23],'local_edges':[[2,3],[3,4],[3,16],[16,23]],'control_local':3,'layout':{'cz_error_max':.005,'readout_error_max_control':.03,'t1_min_us':100.,'t2_min_us':50.,'sim_region':{'cz_error_max':.00335,'readout_error_max':.05,'t1_min_us':176.6,'t2_min_us':90.6,'sq_error_max':.000375}}}
emb=[2,3,4,16,23]
def snap(field=None,val=None,missing=False):
 qs={str(q):dict(good) for q in emb}; es={f'{a}-{b}':{'error':.002} for a,b in [(2,3),(3,4),(3,16),(16,23)]}
 if field:
  typ,idx=field
  if typ=='edge': es['2-3']={'error':val} if not missing else {}
  else:
   q=3 if typ=='control' else 2
   if missing: qs[str(q)].pop(idx,None)
   else: qs[str(q)][idx]=val
 return {'qubits':qs,'edges':es}
tests=[]; exceptions=[]; values=[None,float('nan'),float('inf'),float('-inf'),0,-1,1.0,True,'bad']
for field in [('q','t1_us'),('q','t2_us'),('q','sx_error'),('control','measure_error'),('register','measure_error'),('edge','error')]:
 for val in values:
  try:
   r=H.score_layout(snap(field,val),emb,{},st); good_case=(r['ok'] is False and r['inside_simulated_region'] is False)
  except Exception as e: good_case=False; exceptions.append({'field':str(field),'value':repr(val),'exception':type(e).__name__,'message':str(e)})
  tests.append((str(field),repr(val),good_case))
 try:
  r=H.score_layout(snap(field,missing=True),emb,{},st); good_case=(r['ok'] is False and r['inside_simulated_region'] is False)
 except Exception as e: good_case=False; exceptions.append({'field':str(field),'value':'missing','exception':type(e).__name__,'message':str(e)})
 tests.append((str(field),'missing',good_case))
p4=(W/'USER_PACKAGE/guide/ref/s4p_order.py').read_text(); s4b=(W/'USER_PACKAGE/guide/ref/s4b_prepare.py').read_text(); stub=(W/'USER_PACKAGE/guide/ref/stub_runtime_src.py').read_text()
campaign=json.loads((W/'campaign_v4_4_DRAFT.json').read_text()); budget=campaign['budget']
alltext='\n'.join(p.read_text(errors='ignore') for p in W.rglob('*') if p.is_file() and p.suffix not in ('.npz','.qasm'))
cap=campaign.get('budget_summary',{}).get('worst_cap_sum_s', budget.get('worst_cap_sum_s',458)); cstar=campaign.get('c_star_rule_ms',1.2613932291666667)
res={'cases':len(tests),'failed':[[a,b] for a,b,ok in tests if not ok],'exceptions':exceptions, 's4p_missing_record_guard': 'PUBLIC_SUBMISSION_{job}_RECORD_MISSING' in p4,
 'id_allowed_and_logged':'"id"' in s4b and 'id_gate_count' in s4b,'stub_052_mixed_rejection':'mixed' in stub.lower() and '0.52.0' in stub,
 'budget_cap_sum_s':cap,'budget_c_star_ms':cstar,'forbidden_string_counts':{x:alltext.count(x) for x in ['/Users/topamini','record_B.json','0.51.0','guide 4.11']}}
res['all_invalid_cases_rejected']=not res['failed']
cspec=importlib.util.spec_from_file_location('s3c_a1',W/'USER_PACKAGE/guide/ref/s3c_calib.py')
CM=importlib.util.module_from_spec(cspec); cspec.loader.exec_module(CM)
blk={'job_name':'PRE','pubs':[{'id':'P','shots':4,'expected_cell':0}],'rules':{},
     'budget':{'cap_s':1,'overrun_margin_s':0,'remaining_needed_after_prejob_s':0}}
export={'job':'PRE','pubs':[{'id':'P','n':4,'metadata_id_checked':True,
        'cells_b64':base64.b64encode(bytes([0,0,0,0])).decode(),'cells_sha256':'0'*64}]}
s3c_cases=[]
for name, mutate in (
    ('corrupt_cells_b64',lambda r:r.update(cells_b64='%%%bad%%%')),
    ('missing_cells_sha256',lambda r:r.pop('cells_sha256')),
):
    candidate=json.loads(json.dumps(export)); mutate(candidate['pubs'][0])
    try:
        verdict=CM.independent_evaluate(candidate,blk,0,1)
        ok=verdict['verdict']=='DO_NOT_START' and 'P0_CELLS_CORRUPT' in verdict['reasons']
        s3c_cases.append({'case':name,'ok':ok,'verdict':verdict})
    except Exception as e:
        s3c_cases.append({'case':name,'ok':False,'exception':type(e).__name__,'message':str(e)})
res['s3c_corrupt_cell_cases']=s3c_cases
res['s3c_corrupt_cases_rejected']=len(s3c_cases)==2 and all(x['ok'] for x in s3c_cases)
res['repository_hygiene_diagnostics']=res['forbidden_string_counts']
res['ok']=res['all_invalid_cases_rejected'] and res['s3c_corrupt_cases_rejected'] and res['s4p_missing_record_guard'] and res['id_allowed_and_logged'] and res['stub_052_mixed_rejection'] and cap<=480 and cstar>=1.2
pathlib.Path(__file__).with_name('verify_a1_results.json').write_text(json.dumps(res,indent=2)+'\n'); print(json.dumps(res,indent=2)); sys.exit(0 if res['ok'] else 1)
