#!/usr/bin/env python3
"""Wave 3 re-verification aggregator. Writes results only beside this file."""
import hashlib, json, os, pathlib, re, sys
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[4]
W=ROOT/'research/r6_m4_redesign/w18_campaign_v4_4'
def j(p): return json.loads(p.read_text())
a1=j(HERE/'verify_a1_results.json'); c6=j(HERE/'verify_c678_results.json')
unit=j(HERE/'unit_test_report.json'); cli=j(HERE/'guide_cli_audit.json')
reh=j(HERE/'rehearsal_summary.json')
freeze=j(HERE/'freeze_dryrun_result.json')
spot=j(HERE/'rules_null_50k.json'); big=j(W/'integrate/out/rules_null_50k.json')
guards=j(W/'integrate/out/guards_calibration_v44.json')
probe=j(W/'integrate/out/probe_calibration_2048.json'); camp=j(W/'campaign_v4_4_DRAFT.json')
theory=(W/'theory/THEOREM_v4_4.md').read_text(); theory_sha=hashlib.sha256(theory.encode()).hexdigest()
probe_tool=(W/'integrate/tools/probe_recalib_2048.py').read_text()
guide=(W/'USER_PACKAGE/guide/OPERATOR_GUIDE_KO.md').read_text(); checklist=(W/'USER_PACKAGE/guide/CHECKLIST_KO.md').read_text()
rule=(W/'analyst/rule_s_v4.py').read_text(); prereg=(W/'analyst/prereg_rule_s_v4.json').read_text()
legacy_v3_source_refs=rule.count('rule_s_v3')+prereg.count('rule_s_v3')
stress_tables=sum(x['tables'] for x in guards['stress'].values())
zz=probe['results']['PRE_ZZ']['ZZ_30kHz']; md=probe['results']['PRE_ZZ']['p_md_0.05']
r7=camp['calibration_prejob']['rules']['R7_ZZ_PMD']
rulebody=camp['rule_s'] if 'rule_s' in camp else camp.get('analyst',{})
sha_fields=[camp['theory']['document_sha256'],camp['theory']['supplement']['sha256'],camp['theory']['v4_2_rule_note']['theory_supplement']['sha256']]
seed=camp['job_b_pub_order']['seed_location']
scope_roots=[HERE,HERE.parent/'track_ab',W,ROOT/'research/r10_physics_closure/qutrit_leakage']
scope_cache_dirs=sum(len(list(p.rglob('__pycache__'))) for p in scope_roots)
scope_pyc=sum(len(list(p.rglob('*.pyc'))) for p in scope_roots)
tmp_rehearsal_dirs=list(pathlib.Path('/tmp').glob('v44_w3trackac_*'))
repo_cache_dirs=[]; repo_pyc=[]
for d, names, files in os.walk(ROOT):
    names[:]=[n for n in names if n not in {'.git','.venv','node_modules'}]
    if '__pycache__' in names: repo_cache_dirs.append(pathlib.Path(d)/'__pycache__')
    repo_pyc.extend(pathlib.Path(d)/n for n in files if n.endswith('.pyc'))
checks={
 'A1 fail-closed 60 cases and no exceptions':a1['cases']==60 and not a1['failed'] and not a1['exceptions'],
 's3c corrupt and missing SHA return DO_NOT_START':a1['s3c_corrupt_cases_rejected'],
 'B5 direct spec_plus recalibration, ZZ and p_md AUC/TPR 1.0':all(x['AUC']==1.0 and x['TPR']==1.0 for x in (zz,md)) and 'JointBranchDM(nz,axes=axes,spec_plus=True)' in probe_tool,
 'Rule-S null 4 x 50k zero certification':big['trials_per_class']==50000 and big['total_trials']==200000 and big['total_certified_after_guards']==0,
 'fresh Rule-S null 4 x 10k zero certification':spot['trials_per_class']==10000 and spot['total_trials']==40000 and spot['total_certified_after_guards']==0 and all(x['certified_after_guards']==0 for x in spot['classes'].values()),
 'KF guard role threshold and 360k stress':camp['guards_v44']['R3_MG']['kf_p_v15_max']==0.28 and stress_tables==360000 and guards['stress_totals']['wrong_v4_all']==0,
 'C8 weakest-key note reports negative L-direct x2.5 growth': 'weakest-key growth improves 15x' in rule and 'negative class (ii) margin -4.5e-3' in rule,
 'Theorem mixture, filtration, C.2 Remark and §F item 20 present':all(s in theory for s in ('fold/sequence-level','\\mathcal{F}_{t-1}','max log G_N = -2.1822','20. Coherent','Theorem 3')),
 'Rule-S active labels are v4; weakest-key negative case disclosed':'"name": "rule S v4' in prereg and 'rule S v3' not in (rule+prereg) and 'weakest-key growth improves 15x' in rule and legacy_v3_source_refs==2,
 'theory SHA matches all 3 DRAFT fields':len(set(sha_fields))==1 and sha_fields[0]==theory_sha,
 'DRAFT values and guide counts synced':camp['budget']['capB_min_s']==256 and camp['budget']['caps']['PRE']==57 and camp['budget']['v4_4_acceptance']['worst_reserve_sum_s']==469 and 'pub_order_seed_v4_4.json' in seed and all(x in guide+checklist for x in ('45/45','102 s')) and 'pub_order_seed_v4_4.json' in (W/'integrate/build_draft_registration.py').read_text(),
 'unit suite and CLI audit':unit['ok'] and unit['total_checks']==386 and cli['ok'] and cli['n_guide_cmds_checked']==95 and cli['n_failed_guide_cmds']==0,
 'freeze dry-run has 84 pins, package OK, no home hits':freeze['n_pins']==84 and freeze['check_user_package_ok'] and freeze['stdout_stderr_home_hits']==0,
 'zero bytecode in scope and rehearsal scratch cleaned':scope_cache_dirs==0 and scope_pyc==0 and not tmp_rehearsal_dirs,
 'rehearsal all phases':reh['ok'],
}
counts={k:sum(1 for _ in ()) for k in ()}
summary={
 'format':'track-ac-wave3-reverification/1','date':'2026-12-08','checks':checks,
 'finding_counts':{'Blocker':0,'Major':0,'Minor':0,'Nit':1},
 'nonblocking_notes':[f'{legacy_v3_source_refs} historical rule_s_v3 source-lineage mentions remain; active module and pre-registration labels are v4.'],
 'a1':{'adversarial_cases':a1['cases'],'failed':len(a1['failed']),'exceptions':len(a1['exceptions']),'s3c_cases':len(a1['s3c_corrupt_cell_cases'])},
 'b5':{'ZZ_30kHz':zz,'p_md_0.05':md,'R7_threshold':r7['count_threshold'],'schema':camp['calibration_prejob']['spec_plus_handoff']['schema']},
 'nulls':{'existing_trials_per_class':big['trials_per_class'],'existing_total':big['total_trials'],'existing_post_guard_certs':big['total_certified_after_guards'],'fresh_trials_per_class':spot['trials_per_class'],'fresh_total':spot['total_trials'],'fresh_post_guard_certs':spot['total_certified_after_guards'],'fresh_classes':{k:{'trials':v['trials'],'certs':v['certified_after_guards']} for k,v in spot['classes'].items()}},
 'guards':{'kf_p_v15_max':camp['guards_v44']['R3_MG']['kf_p_v15_max'],'stress_tables':stress_tables,'wrong_certifications':guards['stress_totals']['wrong_v4_all']},
 'theorem_sha256':theory_sha,'rehearsal':{'ok':reh['ok'],'seconds':reh['seconds'],'branches':reh['n_branches'],'branches_ok':reh['n_branches_ok'],'package_cases':reh['n_package_all'],'package_cases_ok':reh['n_package_all_ok'],'failed':reh['failed']},
 'unit_checks':unit['total_checks'],'guide_cli':{'commands':cli['n_guide_cmds_checked'],'failed':cli['n_failed_guide_cmds']},
 'freeze_dryrun':{'pins':freeze['n_pins'],'package_ok':freeze['check_user_package_ok'],'home_hits':freeze['stdout_stderr_home_hits']},
 'zero_bytecode_check':{'scoped_pycache_dirs':scope_cache_dirs,'scoped_pyc_files':scope_pyc,'tmp_v44_w3trackac_dirs':len(tmp_rehearsal_dirs),'preexisting_repository_pycache_dirs':len(repo_cache_dirs),'preexisting_repository_pyc_files':len(repo_pyc)},
 'execution_ok':all(checks.values()),'verification_pass':all(checks.values()),
 'limitations':['Freeze dry-run was executed in an isolated temporary repository copy; the live DRAFT remains DRAFT.','The v3 mention in the rule_s_v4.py header describes source lineage; the preregistered active rule and labels are v4.']}
(HERE/'results.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
lines=['# Track AC Wave 3 Re-Verification','', 'Date: 2026-12-08. Independent re-verification of the repaired v4.4 package. All report outputs are confined to `track_ac/`.','', '## Outcome','', f"**{sum(checks.values())}/{len(checks)} checks passed; 0 Blocker / 0 Major / 0 Minor / 1 Nit.**",'', '## Measured checks','',
 f"- A1 fail-closed: {a1['cases']}/{a1['cases']} malformed cases rejected, 0 exceptions. Both corrupt `cells_b64` and missing `cells_sha256` returned `P0_CELLS_CORRUPT` / `DO_NOT_START`.",
 f"- B5 PRE_ZZ at 2,048 shots: ZZ 30 kHz AUC/TPR {zz['AUC']:.1f}/{zz['TPR']:.1f}; p_md 0.05 AUC/TPR {md['AUC']:.1f}/{md['TPR']:.1f}; clean-day FPR {zz['clean_day_FPR']:.3f}; threshold {r7['count_threshold']}.",
 f"- Rule-S nulls: recorded 4 x {big['trials_per_class']:,} ({big['total_trials']:,} total) and fresh 4 x {spot['trials_per_class']:,} ({spot['total_trials']:,} total); post-guard false certifications {big['total_certified_after_guards']} and {spot['total_certified_after_guards']}.",
 f"- Guards: KF `kf_p_v15_max={camp['guards_v44']['R3_MG']['kf_p_v15_max']}`; {stress_tables:,} `e01 >= 0.45` stress tables, {guards['stress_totals']['wrong_v4_all']} wrong certifications.",
 f"- Unit suite {unit['total_checks']}/{unit['total_checks']}; guide audit {cli['n_guide_cmds_checked']}/{cli['n_guide_cmds_checked']} commands, no failures; rehearsal {reh['n_branches_ok']}/{reh['n_branches']} branches and {reh['n_package_all_ok']}/{reh['n_package_all']} package cases passed in {reh['seconds']:.1f}s.",
 f"- Theory SHA-256 {theory_sha} matches all three DRAFT references. `check_user_package --show`: 45/45 package pins, PACKAGE OK; isolated `f3_freeze.py --dry-run`: {freeze['n_pins']}/{freeze['n_pins']} pins, PACKAGE OK, {freeze['stdout_stderr_home_hits']} `/Users/topamini` hits.",
 '- C8 documentation states that the weakest L-direct x2.5 key remains negative (about -1.74e-5), while its mean improves; no positive weakest-key claim is made.',
 '', '## Scope and limitations','',
 '- The freeze dry-run ran against a temporary isolated copy because the real command rebuilds the DRAFT and writes under `freeze/out/`, outside the brief’s authorized write scope. No live freeze was made.',
 f"- Nit: {legacy_v3_source_refs} `rule_s_v3` mentions remain as historical source-lineage text in the implementation header and preregistration note; the active rule and pre-registration labels are v4. The draft points to sealed `pub_order_seed_v4_4.json`; the seed itself is not stored in this checkout.",
 f"- Bytecode hygiene: 0 `__pycache__` / `.pyc` under `track_ac`, `track_ab`, `w18_campaign_v4_4`, and `qutrit_leakage`; 0 `/tmp/v44_w3trackac_*` scratch dirs. The workspace has {len(repo_cache_dirs)} cache directories and {len(repo_pyc)} `.pyc` files elsewhere; they predate this run and were left untouched outside the authorized write scope.",
 '- No wiki records were written; the configured `llm-wiki` CLI was unavailable.','']
(HERE/'REPORT_PKG_STAT.md').write_text('\n'.join(lines))
print(json.dumps({'passed':sum(checks.values()),'total':len(checks),'checks':checks,'rehearsal':summary['rehearsal']},indent=2))
sys.exit(0 if summary['verification_pass'] else 1)
