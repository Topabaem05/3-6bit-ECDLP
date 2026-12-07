"""c3_summary.py -- independent checker: aggregate own OC chunks, H3 thresholds, product (factorised) estimates and a
comparison with the producer's s4_summary.json (read ONLY to compare).

Product estimate: every table of a campaign is independent (i.i.d. shots, independent PUBs), and success <=> all 14
key tables (KAT k=2,3 in A; replica KATs in B; 10 targets) certify their own key AND no KF alarm (A, B) AND every
canary passes (order-guard flags are ~impossible, c4_checks.py).  So P(success) = prod_d p_d^{m_d} * q_KF^2 * q_cal,
m_2 = m_3 = 3, other m_d = 1, with p_d estimated from ALL tables of key d (pooled over roles).  Delta-method 95 % CI.
Output: out/c3_summary.json
"""
import glob
import json
import math
import os
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402
from scipy.stats import fisher_exact  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
PROD = "/Users/topamini/code/양자연구/research/r9_robustness/ldirect_backup/out/s4_summary.json"
THR_KFG = math.log(1000.0)
KEYS = list(range(1, 11))
H3 = {"K-median": 0.99, "K-layered": 0.95, "K-median-x1.5": 0.90}


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def verdict(ck, k):
    kinv = pow(k, -1, 11)
    return dict(PASS=ck == k, SWAP=(ck == kinv) & (ck != k), PIPE=(ck != 0) & (ck != k) & (ck != kinv),
                NOT=ck == 0)


def load(design, N, setting):
    fs = sorted(glob.glob(os.path.join(OUT, "chunks", f"{design}_N{N}_{setting}_*.npz")))
    fs = [f for f in fs if not f.endswith(".tmp.npz")]
    if not fs:
        return None
    zs = [np.load(f) for f in fs]
    return {k: np.concatenate([z[k] for z in zs]) for k in zs[0].files}


def cell(design, N, setting):
    z = load(design, N, setting)
    if z is None:
        return None
    T = len(z["A_kat2"])
    vA = {k: verdict(z[f"A_kat{k}"], k) for k in (2, 3)}
    vB = {k: verdict(z[f"B_kat{k}"], k) for k in (2, 3)}
    kfA = (z["A_kf_cert"] != 0) | z["A_kf_ind"]
    kfB = (z["B_kf_cert"] != 0) | z["B_kf_ind"]
    kfgA = z["A_kfg"] >= THR_KFG
    kfgB = z["B_kfg"] >= THR_KFG
    swap = vA[2]["SWAP"] | vA[3]["SWAP"]
    pipe = vA[2]["PIPE"] | vA[3]["PIPE"]
    stop_alarm = ~z["A_canary_ok"] | swap | pipe | kfA | kfgA
    run_b = ~stop_alarm & vA[2]["PASS"] & vA[3]["PASS"]
    rep_wrong = vB[2]["SWAP"] | vB[2]["PIPE"] | vB[3]["SWAP"] | vB[3]["PIPE"]
    rep_not = vB[2]["NOT"] | vB[3]["NOT"]
    invalid = ~z["B_canary_ok"] | rep_wrong | rep_not | kfB | kfgB
    tg = z["B_targets"].astype(int)
    ok = tg == np.arange(1, 11)[None, :]
    false = (tg != 0) & ~ok
    n_ok, n_false = ok.sum(1), false.sum(1)
    rep = run_b & ~invalid
    oc = np.full(T, "no-conclusion", dtype=object)
    oc[rep & (n_false > 0)] = "failure-false-certification"
    oc[rep & (n_false == 0) & (n_ok == 10)] = "success"
    oc[rep & (n_false == 0) & (n_ok > 0) & (n_ok < 10)] = "partial"
    ns = int((oc == "success").sum())
    # pooled per-key certification rates (all roles), raw false certifications in every drawn table
    pooled = {}
    for d in KEYS:
        cols = [ok[:, d - 1]]
        fcols = [false[:, d - 1]]
        if d in (2, 3):
            for job in ("A", "B"):
                v = verdict(z[f"{job}_kat{d}"], d)
                cols.append(v["PASS"])
                fcols.append(v["SWAP"] | v["PIPE"])
        a = np.concatenate(cols)
        pooled[d] = dict(n=int(a.size), k=int(a.sum()), p=float(a.mean()), false=int(np.concatenate(fcols).sum()))
    # product estimate
    logp, var = 0.0, 0.0
    zero = False
    for d in KEYS:
        m = 3 if d in (2, 3) else 1
        k, n = pooled[d]["k"], pooled[d]["n"]
        if k == 0:
            zero = True
            continue
        p = k / n
        logp += m * math.log(p)
        var += m * m * (1 - p) / (n * p)
    qkf = 1.0 - float(np.concatenate([kfA | kfgA, kfB | kfgB]).mean())
    qcal = float((z["A_canary_ok"] & z["B_canary_ok"]).mean())
    if zero:
        prod = dict(point=0.0, note="some key never certified")
    else:
        pt = math.exp(logp) * qkf ** 2 * qcal
        se = math.sqrt(var)
        prod = dict(point=pt, ci95=[pt * math.exp(-1.96 * se), min(1.0, pt * math.exp(1.96 * se))],
                    excl_kf_cal=math.exp(logp))
    # upper bound on P(success) from the KAT k=2 gate alone (both A and B need it): p_2^2 with a Wilson upper end
    k2 = pooled[2]
    ub2 = wilson(k2["k"], k2["n"])[1] ** 3
    res = dict(trials=T, n_success=ns, p_success=ns / T, wilson95=wilson(ns, T),
               outcomes={o: int((oc == o).sum()) for o in ("success", "partial", "failure-false-certification",
                                                            "no-conclusion")},
               n_stop_at_A=int((~run_b).sum()),
               stop_reasons_A=dict(canary=int((~z["A_canary_ok"]).sum()), swap=int(swap.sum()), pipeline=int(pipe.sum()),
                                   kf_frozen=int(kfA.sum()), kf_g=int(kfgA.sum()),
                                   kat_not_certified_only=int((~stop_alarm & ~run_b).sum())),
               n_run_B=int(run_b.sum()), n_invalid_B_in_run=int((run_b & invalid).sum()),
               invalid_reasons_in_run=dict(canary=int((run_b & ~z["B_canary_ok"]).sum()),
                                           replica_wrong=int((run_b & rep_wrong).sum()),
                                           replica_not_certified=int((run_b & rep_not).sum()),
                                           kf_frozen=int((run_b & kfB).sum()), kf_g=int((run_b & kfgB).sum())),
               gate_kat_pass_rate={str(k): float(vA[k]["PASS"].mean()) for k in (2, 3)},
               raw_target_cert_rate_by_key=[float(ok[:, d - 1].mean()) for d in KEYS],
               raw_all10_correct=int((n_ok == 10).sum()),
               pooled_cert_rate_by_key=[pooled[d]["p"] for d in KEYS],
               false_cert_reported_campaigns=int((oc == "failure-false-certification").sum()),
               false_cert_raw_tables=int(sum(pooled[d]["false"] for d in KEYS)),
               n_key_tables=int(sum(pooled[d]["n"] for d in KEYS)),
               kf_tables=2 * T, kf_frozen_alarms=int(kfA.sum() + kfB.sum()), kf_g_alarms=int(kfgA.sum() + kfgB.sum()),
               kfg_logE_max=float(max(z["A_kfg"].max(), z["B_kfg"].max())),
               product_estimate=prod, upper_bound_from_k2_cubed=ub2)
    if setting in H3:
        res["h3_threshold"] = H3[setting]
        res["h3_pass_point"] = ns / T >= H3[setting]
        res["h3_pass_wilson_lower"] = wilson(ns, T)[0] >= H3[setting]
    return res


def main():
    prod = json.load(open(PROD))["cells"]
    cells = {}
    for f in sorted(glob.glob(os.path.join(OUT, "chunks", "*.npz"))):
        if f.endswith(".tmp.npz"):
            continue
        b = os.path.basename(f)[:-4]
        design, nn, rest = b.split("_", 2)
        setting = rest.rsplit("_", 1)[0]
        cells.setdefault((design, int(nn[1:]), setting), None)
    out = {}
    for (design, N, setting) in sorted(cells):
        r = cell(design, N, setting)
        key = f"{design}|{N}|{setting}"
        p = prod.get(key)
        if p is not None:
            tab = [[r["n_success"], r["trials"] - r["n_success"]], [p["n_success"], p["trials"] - p["n_success"]]]
            r["producer"] = dict(trials=p["trials"], n_success=p["n_success"], p_success=p["p_success"],
                                 n_stop_at_A=p["n_stop_at_A"], outcomes=p["outcomes"],
                                 gate_kat_pass_rate=p.get("gate_kat_pass_rate_by_k"),
                                 raw_B_p_cert_correct_by_key=p.get("raw_B_p_cert_correct_by_key"),
                                 n_invalid_B=p.get("n_invalid_B"))
            r["fisher_p_vs_producer"] = float(fisher_exact(tab)[1])
            stp = [[r["n_stop_at_A"], r["trials"] - r["n_stop_at_A"]], [p["n_stop_at_A"], p["trials"] - p["n_stop_at_A"]]]
            r["fisher_p_stopA_vs_producer"] = float(fisher_exact(stp)[1])
        out[key] = r
        pe = r["product_estimate"]
        print(f"{key:28s} T={r['trials']:6d} succ={r['n_success']:6d} p={r['p_success']:.4f} "
              f"W=[{r['wilson95'][0]:.4f},{r['wilson95'][1]:.4f}] stopA={r['n_stop_at_A']} invB={r['n_invalid_B_in_run']} "
              f"prod={pe.get('point', 0):.4g} kat2={r['gate_kat_pass_rate']['2']:.4f} false={r['false_cert_raw_tables']} "
              f"kfal={r['kf_frozen_alarms']}/{r['kf_g_alarms']} "
              + (f"| producer {p['n_success']}/{p['trials']} Fisher p={r['fisher_p_vs_producer']:.3g}" if p else ""))
    tot = dict(campaigns={d: sum(v["trials"] for k, v in out.items() if k.startswith(d + "|")) for d in ("L", "H")},
               false_cert_reported={d: sum(v["false_cert_reported_campaigns"] for k, v in out.items()
                                           if k.startswith(d + "|")) for d in ("L", "H")},
               false_cert_raw_tables={d: sum(v["false_cert_raw_tables"] for k, v in out.items()
                                             if k.startswith(d + "|")) for d in ("L", "H")},
               key_tables={d: sum(v["n_key_tables"] for k, v in out.items() if k.startswith(d + "|")) for d in ("L", "H")},
               kf_tables={d: sum(v["kf_tables"] for k, v in out.items() if k.startswith(d + "|")) for d in ("L", "H")},
               kf_alarms={d: [sum(v["kf_frozen_alarms"] for k, v in out.items() if k.startswith(d + "|")),
                              sum(v["kf_g_alarms"] for k, v in out.items() if k.startswith(d + "|"))] for d in ("L", "H")},
               kfg_logE_max={d: max([v["kfg_logE_max"] for k, v in out.items() if k.startswith(d + "|")] or [None])
                             for d in ("L", "H")})
    # smallest scanned N meeting each H3 threshold (L-direct)
    scan = {}
    for s, thr in H3.items():
        ns = sorted(int(k.split("|")[1]) for k in out if k.startswith("L|") and k.endswith("|" + s))
        ok_pt = [n for n in ns if out[f"L|{n}|{s}"]["p_success"] >= thr]
        ok_wl = [n for n in ns if out[f"L|{n}|{s}"]["wilson95"][0] >= thr]
        scan[s] = dict(scanned=ns, smallest_point=(min(ok_pt) if ok_pt else None),
                       smallest_wilson_lower=(min(ok_wl) if ok_wl else None),
                       p_by_N={n: out[f"L|{n}|{s}"]["p_success"] for n in ns})
    res = dict(note="independent checker; key order d = 1..10; no file IDs", cells=out, totals=tot, ldirect_scan=scan)
    with open(os.path.join(OUT, "c3_summary.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else
                  (bool(o) if isinstance(o, np.bool_) else str(o)))
    print(json.dumps(tot))
    print(json.dumps(scan))


if __name__ == "__main__":
    main()
