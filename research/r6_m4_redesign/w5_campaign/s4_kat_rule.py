"""s4_kat_rule.py -- the KAT-gated, pre-registered shot rule of campaign v2 and its operating characteristic (OC).

Protocol (decided BEFORE any data; d-independent, so the rule-R false-certification guarantee of the targets is
unchanged -- W2 section 6.1 item 7):
  Job A  : KATs K01, K02 (k = 3, 2; sealed) at N_A = 4,096 shots each; blind rule-R decode; referee unseals k.
           any k^-1 certified -> SWAP_ALARM -> STOP;  any other wrong key -> PIPELINE_ERROR -> STOP.
           both PASS -> eta_hat = min of the two profiled eta of the certified keys -> N_T = RULE(eta_hat).
           otherwise (not certified) -> Job A' once: fresh KATs at 16,384 shots (never pooled with A) with the
           same verdict logic; both PASS -> N_T = max(16,384, RULE(eta_hat)); else STOP (visibility below plan).
  Job B  : 10 targets + 2 in-job KAT replicas at N_T each (one look, pre-registered N_T).
  RULE(eta) = smallest N in {4,096, 8,192, 16,384, 32,768} with N >= C * N99_GD(eta), else STOP;
           N99_GD(eta) = worst-key N99 (rule R, Monte Carlo) of the global-depolarising model eta P_d + (1-eta) U.
The OC is computed on the simulated noisy distributions of the FINAL files (s2) for every scenario: probability of
STOP / of each N_T, probability that all 10 targets certify, expected and worst QPU seconds (R5 model).
Output: out/s4_kat_rule.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s4_kat_rule.py [workers]
"""
import hashlib
import json
import math
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w5lib as V  # noqa: E402

OUT = os.path.join(V.HERE, "out")
MA = MB = 4
N_A, N_A2 = 4096, 16384
NT_LEVELS = [4096, 8192, 16384, 32768]
ETA_GRID = [0.5, 0.4, 0.3, 0.25, 0.2, 0.17, 0.15, 0.13, 0.11, 0.1, 0.09, 0.08, 0.07, 0.06, 0.05, 0.045, 0.04, 0.035, 0.03]
C_LIST = [1.0, 1.5, 2.0]
C_CHOSEN = 1.5
TRIALS_OC = 2000


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def gd_job(args):
    eta, d = args
    P = V.D.gd_proxy(d, MA, MB, eta)
    r = V.D.n90(P, d, MA, MB, target=0.99, trials=1000, rng=np.random.default_rng(seed(f"GD|{eta}|{d}")), n_max=4e6)
    return eta, d, r["n90"]


def n99_gd_interp(table, eta):
    """log-log interpolation of the worst-key N99 of the GD model (table: sorted by eta descending)."""
    et = np.array([t[0] for t in table])
    nn = np.array([t[1] for t in table], float)
    if eta >= et[0]:
        return nn[0]
    for i in range(len(et) - 1):
        if et[i] >= eta >= et[i + 1]:
            a, b = nn[i], nn[i + 1]
            if not (np.isfinite(a) and np.isfinite(b)):
                return float("inf")
            w = (math.log(et[i]) - math.log(eta)) / (math.log(et[i]) - math.log(et[i + 1]))
            return math.exp((1 - w) * math.log(a) + w * math.log(b))
    return float("inf")


def rule_NT(table, eta, C):
    need = C * n99_gd_interp(table, eta)
    for N in NT_LEVELS:
        if N >= need:
            return N
    return None


def oc_job(args):
    sc, C, table, PK, pc, dur_s = args
    rng = np.random.default_rng(seed(f"OC|{sc}|{C}"))
    k1, k2 = V.KAT_KEYS
    out = dict(scenario=sc, C=C, trials=TRIALS_OC, stop_alarm=0, stop_lowvis=0, stop_rule=0, NT={}, p_all10_sum=0.0,
               qpu1=[], qpuP=[], escalated=0)

    def kat_round(N, t):
        r = {}
        for k in (k1, k2):
            c = V.D.sample_counts(PK[k], N, t, rng)
            res = V.D.decode_batch(c, MA, MB)
            dh = res["d_hat"]
            cert = res["certified_R"]
            eta = res["eta"][np.arange(t), dh - 1]
            r[k] = (cert, dh, eta)
        return r

    A = kat_round(N_A, TRIALS_OC)
    A2 = kat_round(N_A2, TRIALS_OC)
    for t in range(TRIALS_OC):
        pubs1, nsub1, nsubP = [], 0, 0
        pubs1 += [(N_A, dur_s[k1]), (N_A, dur_s[k2])]
        nsub1 += 1
        nsubP += 2
        verdict = []
        for k in (k1, k2):
            cert, dh, eta = A[k][0][t], A[k][1][t], A[k][2][t]
            verdict.append(("PASS" if cert and dh == k else "ALARM" if cert else "NC", eta))
        NT = None
        if any(v[0] == "ALARM" for v in verdict):
            out["stop_alarm"] += 1
        elif all(v[0] == "PASS" for v in verdict):
            NT = rule_NT(table, min(v[1] for v in verdict), C)
            if NT is None:
                out["stop_rule"] += 1
        else:
            out["escalated"] += 1
            pubs1 += [(N_A2, dur_s[k1]), (N_A2, dur_s[k2])]
            nsub1 += 1
            nsubP += 2
            verdict = []
            for k in (k1, k2):
                cert, dh, eta = A2[k][0][t], A2[k][1][t], A2[k][2][t]
                verdict.append(("PASS" if cert and dh == k else "ALARM" if cert else "NC", eta))
            if any(v[0] == "ALARM" for v in verdict):
                out["stop_alarm"] += 1
            elif all(v[0] == "PASS" for v in verdict):
                NT = rule_NT(table, min(v[1] for v in verdict), C)
                if NT is None:
                    out["stop_rule"] += 1
                else:
                    NT = max(NT, N_A2)
            else:
                out["stop_lowvis"] += 1
        if NT is not None:
            out["NT"][NT] = out["NT"].get(NT, 0) + 1
            out["p_all10_sum"] += float(np.prod([pc[(d, NT)] for d in range(1, 11)]))
            pubs1 += [(NT, dur_s[d]) for d in range(1, 11)] + [(NT, dur_s[k1]), (NT, dur_s[k2])]
            nsub1 += 1
            nsubP += 12
        out["qpu1"].append(V.qpu_seconds(pubs1, nsub1))
        out["qpuP"].append(V.qpu_seconds(pubs1, nsubP))
    q1, qP = np.array(out.pop("qpu1")), np.array(out.pop("qpuP"))
    n_go = sum(out["NT"].values())
    out.update(p_proceed=n_go / TRIALS_OC, p_campaign_success=out["p_all10_sum"] / TRIALS_OC,
               p_all10_given_proceed=(out["p_all10_sum"] / n_go if n_go else None),
               qpu_one_subjob_mean=float(q1.mean()), qpu_one_subjob_max=float(q1.max()),
               qpu_per_pub_mean=float(qP.mean()), qpu_per_pub_max=float(qP.max()))
    out.pop("p_all10_sum")
    return out


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    with Pool(nw) as pool:
        g = pool.map(gd_job, [(e, d) for e in ETA_GRID for d in range(1, 11)])
    gd = {}
    for e, d, n in g:
        gd.setdefault(e, {})[d] = n
    table = sorted([(e, max(gd[e].values())) for e in gd], key=lambda t: -t[0])
    print("GD table", table, flush=True)
    s2 = json.load(open(os.path.join(OUT, "s2_noise_shots.json")))
    Z = np.load(os.path.join(OUT, "s2_dists.npz"))
    pcs = {}
    for r in s2["mc"]:
        if r["kind"] == "pc" and r["set"] == "primary_m44":
            pcs[(r["scenario"], r["d"], r["N"])] = r["p_cert"]
    durs = {(r["scenario"], r["d"]): r["duration_us"] * 1e-6 for r in s2["rows"] if r["set"] == "primary_m44"}
    jobs = []
    for sc in V.SCEN_ORDER:
        PK = {k: Z[f"primary_m44|{k}|{sc}"] for k in V.KAT_KEYS}
        pc = {(d, N): pcs[(sc, d, N)] for d in range(1, 11) for N in NT_LEVELS}
        dur_s = {d: durs[(sc, d)] for d in range(1, 11)}
        for C in C_LIST:
            jobs.append((sc, C, table, PK, pc, dur_s))
    with Pool(nw) as pool:
        oc = pool.map(oc_job, jobs)
    # fixed (non-adaptive) plans for comparison: 2 KAT + 10 targets in ONE job at N (no Job A)
    fixed = []
    for sc in V.SCEN_ORDER:
        dur_s = {d: durs[(sc, d)] for d in range(1, 11)}
        for N in (4096, 16384):
            p = [pcs[(sc, d, N)] for d in range(1, 11)]
            pubs = [(N, dur_s[d]) for d in range(1, 11)] + [(N, dur_s[k]) for k in V.KAT_KEYS]
            fixed.append(dict(scenario=sc, N=N, p_all10=float(np.prod(p)), min_p_cert=min(p),
                              p_kat_both_pass=pcs[(sc, 3, N)] * pcs[(sc, 2, N)],
                              qpu_one_subjob=V.qpu_seconds(pubs, 1), qpu_per_pub=V.qpu_seconds(pubs, 12)))
    # projection eta* of the KAT circuits per scenario (what the rule sees on average)
    eta_k = {sc: {k: next(r["eta_star"] for r in s2["rows"] if r["set"] == "primary_m44" and r["scenario"] == sc and r["d"] == k)
                  for k in V.KAT_KEYS} for sc in V.SCEN_ORDER}
    rule_at_eta_star = {sc: rule_NT(table, min(eta_k[sc].values()), C_CHOSEN) for sc in V.SCEN_ORDER}
    out = dict(protocol=dict(N_A=N_A, N_A2=N_A2, NT_levels=NT_LEVELS, C_chosen=C_CHOSEN, C_list=C_LIST,
                             cap=NT_LEVELS[-1], kat_keys=list(V.KAT_KEYS)),
               gd_table_worst_key_N99=table, gd_by_key={str(e): v for e, v in gd.items()},
               rule_table={str(e): rule_NT(table, e, C_CHOSEN) for e in ETA_GRID},
               kat_eta_star=eta_k, rule_at_eta_star=rule_at_eta_star, oc=oc, fixed_plans=fixed, sec=time.time() - t0)
    V.dumpj(out, os.path.join(OUT, "s4_kat_rule.json"))
    for r in oc:
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
    for f in fixed:
        print(f)
    print("sec", time.time() - t0)


if __name__ == "__main__":
    main()
