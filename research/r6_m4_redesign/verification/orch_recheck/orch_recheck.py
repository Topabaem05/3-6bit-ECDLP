# Orchestrator spot re-check of iteration-2 key numbers.
# Same rule-S implementation as W6a (rule_s.py) and the same delivered laws; only the random seed differs.
# This is a same-code, different-seed replication, not an independent implementation.
# Each file's key is identified by the smallest TVD between its K-median law and the ideal law P(.|d) (W2 ideal_joint),
# which does not use the rule-S statistic; the result is compared with the V-eval2 noiseless mapping below.
# REFEREE-SIDE FILE: the output contains the file-to-key mapping. Do not give it to the campaign analyst.
import sys, json, numpy as np
R = '/Users/topamini/code/양자연구/research/r6_m4_redesign'
OUT = R + '/verification/orch_recheck/orch_recheck.json'
sys.path.insert(0, R + '/w6_rigorous'); sys.path.insert(0, R + '/w2_decoder')
import rule_s as S
import decoder as D
rs = S.RuleS(design="L-direct/T5/(4,4)")
z = np.load(R + '/w6_ldirect/out/laws_dmsim.npz')
labels = sorted({k.split('|')[0] for k in z.files})
VEVAL2_MAP = {'L01': 7, 'L02': 5, 'L03': 2, 'L04': 8, 'L05': 3, 'L06': 6, 'L07': 9, 'L08': 4, 'L09': 10, 'L10': 1, 'LK1': 2, 'LK2': 3}
IDEAL = {d: np.asarray(D.ideal_joint(d, 4, 4)).reshape(256) for d in range(1, 11)}
def key_by_tvd(Q):
    t = {d: 0.5 * np.abs(Q - IDEAL[d]).sum() for d in IDEAL}
    return min(t, key=t.get), t
rng = np.random.default_rng(20261207)
out = {'note': 'same rule_s.py and laws as W6a/W6b; different seed; keys by TVD to ideal law', 'mapping_check': {}, 'power': {}, 'nulls': {}}
for lab in labels:
    Q = z[lab + '|K-median'].reshape(256); Q = Q / Q.sum()
    d, t = key_by_tvd(Q)
    out['mapping_check'][lab] = {'key_by_tvd': int(d), 'veval2_key': VEVAL2_MAP[lab], 'agree': int(d) == VEVAL2_MAP[lab],
                                 'tvd_best': float(t[d]), 'margin': float(rs.margins(Q, d)[0])}
print('mapping agrees with V-eval2:', all(v['agree'] for v in out['mapping_check'].values()))
T = 2000
for N in (5120, 6144):
    rows = []
    for lab in labels:
        if lab.startswith('LK'):
            continue
        Q = z[lab + '|K-median'].reshape(256); Q = Q / Q.sum()
        d = out['mapping_check'][lab]['key_by_tvd']
        full, d0, d1 = S.sample_split(Q, N, T, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1)
        ck = np.asarray(r['cert_key'])
        rows.append(dict(file=lab, key=d, trials=T, p_cert=float((ck == d).mean()), false=int(((ck != 0) & (ck != d)).sum())))
    out['power'][str(N)] = rows
    print(N, 'min P(cert)=%.4f' % min(x['p_cert'] for x in rows), 'false=', sum(x['false'] for x in rows))
Tn, N = 20000, 8192
U = np.full(256, 1 / 256)
full, d0, d1 = S.sample_split(U, N, Tn, rng, rs.split_num, rs.split_den)
r = rs.decide_batch(full, d0, d1)
out['nulls']['uniform'] = dict(N=N, trials=Tn, certifications=int((np.asarray(r['cert_key']) != 0).sum()),
                               max_log_EI=float(np.max(r['log_EI'])), threshold=float(np.log(1e7)))
tot, n, mx = 0, 0, -np.inf
for lab in labels[:10]:
    Q = z[lab + '|K-median']; P = np.outer(Q.sum(1), Q.sum(0)).reshape(256)
    full, d0, d1 = S.sample_split(P, N, Tn // 10, rng, rs.split_num, rs.split_den)
    r = rs.decide_batch(full, d0, d1)
    tot += int((np.asarray(r['cert_key']) != 0).sum()); n += Tn // 10; mx = max(mx, float(np.max(r['log_EI'])))
out['nulls']['product_of_marginals'] = dict(N=N, trials=n, certifications=tot, max_log_EI=mx, threshold=float(np.log(1e7)))
print('nulls:', out['nulls'])
out['min_margin_K_median'] = min(v['margin'] for v in out['mapping_check'].values())
json.dump(out, open(OUT, 'w'), indent=1)
print('wrote', OUT)
