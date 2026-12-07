"""p3_gate_mc.py -- Monte Carlo of the frozen rule S v3 decisions (N = 8,192, registered split) on the exact laws of
p2 / p2b: targets (keys 1..10), KATs (keys 2, 3), KF (delivered) and KF0 (diagnostic, not a campaign circuit).

Per law configuration:
  * target key d: P(certified correct), P(false certification) (+ which wrong key), T_TGT tables per key;
  * KAT k in {2, 3}: P(PASS) = P(certified correct), T_KAT tables (independent draws);
  * KF: P(alarm) = P(rule S certifies some key OR log E_I >= ln 1e7), T_KF tables;  KF0 likewise (diagnostic);
  * composite (independent shots, same laws in Job A and Job B, canaries / order guard / pipeline not modelled):
        g = P(KAT2 PASS) P(KAT3 PASS) (1 - P(KF alarm))         (Job A gate; Job B validity has the same factors)
        P(reported false certification of key d) = P(FC_d) * g^2
        P(campaign success) ~= g^2 * prod_d P(CC_d)
Usage: python -I p3_gate_mc.py <group> ...   groups: base, leak, nq, combo, copy, robust   ('all')
Output: out/p3_<group>.json
"""
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import physlib as P  # noqa: E402

N_T = 8192
T_TGT, T_KAT, T_KF = 600, 1000, 2000


def seed(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:12], 16)


def load(npzname):
    return np.load(os.path.join(HERE, "out", npzname))


def groups():
    g = {}
    g["base"] = [("p2_base_laws.npz", f"base|{s}") for s in ("K-median", "K-layered", "K-mcm5", "K-median-x2.5")]
    leak = []
    for pl in ("0.0001", "0.0003", "0.001", "0.003", "0.005", "0.007", "0.01", "0.015"):
        leak.append(("p2_leak_laws.npz", f"leak_cz_def|pL={pl}"))
        leak.append(("p2_leak_laws.npz", f"leak_cz_worst|pL={pl}"))
    for pm in ("0.001", "0.01", "0.03", "0.1"):
        leak.append(("p2_leak_laws.npz", f"leak_meas_worst|pLm={pm}"))
    g["leak"] = leak
    g["nq"] = [("p2_nq_all_laws.npz", "nq_all|q0=0.2,q1=0.2"), ("p2_nq_all_laws.npz", "nq_all|q0=0.033,q1=0.063"),
               ("p2_nq_ab_laws.npz", "nq_ab|q0=0.5,q1=0.5"), ("p2_nq_ab_laws.npz", "nq1_ab|q1=0.5"),
               ("p2_nq_ab_laws.npz", "nq0_ab|q0=0.5"), ("p2_xt_laws.npz", "xt|kappa=0.03"),
               ("p2_stark_laws.npz", "stark|theta=0.3"), ("p2_init_laws.npz", "init|p=0.05"),
               ("p2_ro_laws.npz", "ro_asym|e01=0.03,e10=0.1")]
    g["combo"] = [("p2_combo_laws.npz", f"combo_{n}|{s}") for n in ("plausible", "pessimistic", "extreme")
                  for s in ("K-median", "K-mcm3", "K-median-x2")]
    g["copy"] = [("p2b_reference_laws.npz", f"copy|eps={e}") for e in ("0.02", "0.05", "0.1", "0.2", "0.3")]
    g["drift"] = [("p2b_reference_laws.npz", f"drift|{a}+{b}") for a, b in
                  (("K-good", "K-median-x2.5"), ("K-median", "K-median-x2"), ("K-median", "K-mcm5"), ("K-good", "K-mcm5"))]
    rp = os.path.join(HERE, "out", "p2_robust.json")
    rob = json.load(open(rp)) if os.path.exists(rp) else dict(configs=[])
    g["robust"] = [("p2_robust_laws.npz", c["name"]) for c in rob["configs"] if c["summary"]["max_wrong_adv"] > -0.03
                   or "robust_leak3e-3w" in c["name"]]
    return g


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def decide(rs, S3, L, T, rng):
    full, d0, d1 = S3.sample_split(np.asarray(L, float).ravel(), N_T, T, rng, rs.split_num, rs.split_den)
    return rs.decide_batch(full, d0, d1, return_pairs=False)


def run_config(rs, S3, Z, name):
    rng = np.random.default_rng(seed("p3|" + name))
    per = []
    for d in range(1, 11):
        r = decide(rs, S3, Z[f"{name}|key{d}"], T_TGT, rng)
        ck = r["cert_key"]
        cc = int((ck == d).sum())
        fc = int(((ck != 0) & (ck != d)).sum())
        hist = {int(k): int((ck == k).sum()) for k in np.unique(ck[(ck != 0) & (ck != d)])}
        per.append(dict(key=d, T=T_TGT, n_cc=cc, n_fc=fc, fc_keys=hist, P_cc=cc / T_TGT, P_fc=fc / T_TGT,
                        P_fc_wilson=wilson(fc, T_TGT)))
    kat = {}
    for k in (2, 3):
        r = decide(rs, S3, Z[f"{name}|key{k}"], T_KAT, rng)
        n = int((r["cert_key"] == k).sum())
        kat[k] = dict(T=T_KAT, n_pass=n, P_pass=n / T_KAT, n_wrong=int(((r["cert_key"] != 0) & (r["cert_key"] != k)).sum()))
    kfr = {}
    for v, T in (("KF", T_KF), ("KF0", 1000)):
        r = decide(rs, S3, Z[f"{name}|{v}"], T, rng)
        cert = r["certified"]
        ind = r["indep_reject"]
        alarm = cert | ind
        hist = {int(k): int((r["cert_key"] == k).sum()) for k in np.unique(r["cert_key"][cert])}
        npass1 = {int(j + 1): int(r["passes"][:, j].sum()) for j in range(10) if r["passes"][:, j].sum() > 0}
        kfr[v] = dict(T=T, n_alarm=int(alarm.sum()), P_alarm=float(alarm.mean()), n_cert=int(cert.sum()),
                      cert_keys=hist, n_indep_reject=int(ind.sum()), pair_pass_counts=npass1,
                      logEI_median=float(np.median(r["log_EI"])), logEI_max=float(np.max(r["log_EI"])),
                      P_alarm_wilson=wilson(int(alarm.sum()), T))
    g = kat[2]["P_pass"] * kat[3]["P_pass"] * (1 - kfr["KF"]["P_alarm"])
    comp = dict(g_jobA=g, g_squared=g * g,
                P_reported_fc_by_key=[p["P_fc"] * g * g for p in per],
                P_reported_fc_max=max(p["P_fc"] for p in per) * g * g,
                P_success_approx=g * g * float(np.prod([p["P_cc"] for p in per])))
    return dict(name=name, targets_in_key_order=per, KAT=kat, KF=kfr["KF"], KF0=kfr["KF0"], composite=comp)


def main(gs):
    rs, S3 = P.import_rule()
    G = groups()
    if gs == ["all"]:
        gs = list(G)
    for gname in gs:
        t0 = time.time()
        out = dict(group=gname, N_T=N_T, T=dict(target=T_TGT, kat=T_KAT, kf=T_KF), rule_prereg_sha256=rs.prereg_sha256,
                   configs=[])
        cache = {}
        for npz, name in G[gname]:
            if npz not in cache:
                cache[npz] = load(npz)
            t1 = time.time()
            r = run_config(rs, S3, cache[npz], name)
            r["seconds"] = time.time() - t1
            out["configs"].append(r)
            fcs = sum(p["n_fc"] for p in r["targets_in_key_order"])
            ccmin = min(p["P_cc"] for p in r["targets_in_key_order"])
            print(f"{name:46s} FC {fcs:4d}/{10 * T_TGT} (max key {max(p['P_fc'] for p in r['targets_in_key_order']):.3f}) "
                  f"minCC {ccmin:.3f} | KAT2 {r['KAT'][2]['P_pass']:.3f} KAT3 {r['KAT'][3]['P_pass']:.3f} | "
                  f"KF alarm {r['KF']['P_alarm']:.3f} (cert {r['KF']['n_cert']} {r['KF']['cert_keys']}, ind "
                  f"{r['KF']['n_indep_reject']}) KF0 alarm {r['KF0']['P_alarm']:.3f} | g {r['composite']['g_jobA']:.3f} "
                  f"P_repFC_max {r['composite']['P_reported_fc_max']:.2e} Psucc {r['composite']['P_success_approx']:.3f} "
                  f"| {r['seconds']:.0f}s", flush=True)
        out["seconds"] = time.time() - t0
        with open(os.path.join(HERE, "out", f"p3_{gname}.json"), "w") as f:
            json.dump(out, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:] or ["all"])
