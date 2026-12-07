import json, os, glob
for f in sorted(glob.glob('out/c3_*.json')):
    d = json.load(open(f))
    print(d['scenario'], d['n'], 'RUNB', d['P_RUN_B'], 'succ', round(d['P_success'], 3), 'raw', d['raw_wrong_tables'],
          'rep41', d['reported_fc_tables_v41'], d['reported_fc_campaigns_v41'], 'rep42', d['reported_fc_tables_v42a'],
          'tOG', d['target_og_alarms'], 'kfg', d['kfg_alarms_A'], d['kfg_alarms_B'], 'inv', d['jobB_invalid'],
          d['invalid_reasons'], 'byKey41', d['reported_fc_by_key_v41'])
