# Orchestrator spot re-check for M4H (same-code, different-seed): rule S v3 on delivered H-direct laws at N = 8,192.
# Keys identified by minimum TVD to the ideal law; the KF circuit by mutual information < 1e-4; calibration circuits (max cell > 0.5) are skipped (no sealed file opened). Only aggregates are written.
import sys, json, numpy as np
R = '/Users/topamini/code/양자연구/research/r6_m4_redesign'
sys.path.insert(0, R + '/w9_rules3'); sys.path.insert(0, R + '/w2_decoder')
import rule_s_v3 as S
import decoder as D
pre = R + '/w9_rules3/prereg_rule_s_v3.json'
sha = open(R + '/w9_rules3/prereg_rule_s_v3.sha256').read().split()[0]
rs = S.RuleS(prereg=pre, design="H-direct/T5/(4,4)", expected_sha256=sha)
z = np.load(R + '/w8_hdirect/out/laws_dmsim.npz')
ids = sorted({k.split('|')[0] for k in z.files})
IDEAL = {d: np.asarray(D.ideal_joint(d, 4, 4)).reshape(256) for d in range(1, 11)}
def key_of(Q):
    t = {d: 0.5 * np.abs(Q - IDEAL[d]).sum() for d in IDEAL}; d = min(t, key=t.get)
    return d, t[d]
def mutual_info(Q):
    P = Q.reshape(16, 16); pa = P.sum(1, keepdims=True); pb = P.sum(0, keepdims=True)
    m = P > 0
    return float((P[m] * np.log(P[m] / (pa @ pb)[m])).sum())
rng = np.random.default_rng(20261207)
out = {"note": "same rule_s_v3 and laws as producers; different seed; keys by TVD", "N": 8192, "trials_per_file": 1000, "scenarios": {}}
for sc in ['K-median', 'K-layered', 'K-median-x1.5', 'K-median-x2']:
    pmin, falses, kf_cert, kf_ei = 1.0, 0, 0, -1e9
    for i in ids:
        Q = z[i + '|' + sc].reshape(256); Q = Q / Q.sum()
        d, tv = key_of(Q)
        full, d0, d1 = S.sample_split(Q, 8192, 1000, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        ck = np.asarray(r['cert_key'])
        if Q.max() > 0.5:   # calibration/canary circuits (near-deterministic pattern): not part of the key check
            continue
        if mutual_info(Q) < 1e-4:   # KF (product law, no key information): count any certification
            kf_cert += int((ck != 0).sum()); kf_ei = max(kf_ei, float(np.max(r['log_EI']))); continue
        pmin = min(pmin, float((ck == d).mean())); falses += int(((ck != 0) & (ck != d)).sum())
    out["scenarios"][sc] = {"min_P_cert_keyed": pmin, "false_cert": falses, "KF_certifications": kf_cert, "KF_max_logEI": kf_ei}
    print(sc, out["scenarios"][sc])
json.dump(out, open('recheck.json', 'w'), indent=1)
