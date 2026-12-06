"""s7_recommend.py -- recommended shot count N_S for the milestone design (L-direct / T5 / (4,4)) under the FROZEN
rule S, confirmation at N_S with 10^4 trials per key, and an eta_hat -> N table for a KAT-gated protocol.

eta_hat: W2 blind decode (D.decode, rule-independent nuisance estimate: profile eta of the KNOWN KAT key k, product
background) on KAT data of N_KAT shots.  KAT circuits: L-direct keys k = 2 and 3 (W5's KAT keys).  For each noise
scenario we record the KAT eta_hat distribution (Monte Carlo, 400 KAT tables per key) and the worst-target N90 / N99
of rule S (out/s5_power.json).  Table rule (pre-registered here, before any data): N_T(eta_hat) = the smallest grid
value >= 1.15 x N99_fit(eta_lcb), eta_lcb = eta_hat - 2 sd(eta_hat | N_KAT), N99_fit = power law fitted to
(eta_KAT, N99_worst) over the scenarios; STOP if N_T > N_MAX_BUDGET.
QPU time: R5 model usage = n_subjobs x 2 s + sum shots x (250 us + circuit duration) (ASSUMPTION; W5 s5_budget).
Output: out/s7_recommend.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s7_recommend.py [workers]
"""
import hashlib
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_s as S  # noqa: E402

D = S.D
DESIGN = "L-direct/T5/(4,4)"
LNPZ = os.path.join(HERE, "out", "s4_ldirect_laws.npz")
SCEN = ["K-good", "K-median", "K-mcm3", "K-mcm5", "K-slow", "K-layered", "K-median-x1.5", "K-median-x2"]
KAT_KEYS = (2, 3)
N_KAT = 8192
GRID = [4096, 6144, 8192, 10240, 12288, 16384, 20480, 24576, 32768, 40960, 49152, 65536]
CONFIRM_TRIALS = 10000
REP, OVH = 250e-6, 2.0


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def law(sc, d):
    z = np.load(LNPZ)
    Q = z[f"L-direct|T5|4,4|{d}|{sc}"].ravel()
    return Q / Q.sum()


def confirm(args):
    sc, d, N = args
    rs = S.RuleS(design=DESIGN)
    rng = np.random.default_rng(seed(f"s7|{sc}|{d}|{N}"))
    ok = false = 0
    for a in range(0, CONFIRM_TRIALS, 2500):
        m = min(2500, CONFIRM_TRIALS - a)
        full, d0, d1 = S.sample_split(law(sc, d), N, m, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        ok += int((r["cert_key"] == d).sum())
        false += int(((r["cert_key"] > 0) & (r["cert_key"] != d)).sum())
    return dict(scenario=sc, d=d, N=N, trials=CONFIRM_TRIALS, p_cert=ok / CONFIRM_TRIALS,
                wilson=S.wilson(ok, CONFIRM_TRIALS), false=false)


def kat_eta(args):
    sc, k = args
    rng = np.random.default_rng(seed(f"s7kat|{sc}|{k}"))
    Q = law(sc, k)
    C = rng.multinomial(N_KAT, Q, size=400).reshape(400, 16, 16)
    dec = D.decode_batch(C, 4, 4)
    eta = np.asarray(dec["eta"])[:, k - 1]
    pr = D.projection(Q.reshape(16, 16), 4, 4)
    return dict(scenario=sc, k=k, eta_mean=float(eta.mean()), eta_sd=float(eta.std(ddof=1)),
                eta_star=float(pr["eta_star"][k]))


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    P5 = json.load(open(os.path.join(HERE, "out", "s5_power.json")))
    summ = P5["summary"]
    km = summ[f"{DESIGN}|K-median"]
    n90w, n99w = km["N90_worst"], km["N99_worst"]
    N_S = int(math.ceil(n99w / 1024.0) * 1024)
    with Pool(nw) as pool:
        conf = pool.map(confirm, [(sc, d, N_S) for sc in ("K-median", "K-layered") for d in range(1, 11)]
                        + [("K-layered", d, int(math.ceil(summ[f"{DESIGN}|K-layered"]["N99_worst"] / 1024.0) * 1024))
                           for d in range(1, 11)])
        kat = pool.map(kat_eta, [(sc, k) for sc in SCEN for k in KAT_KEYS])
    rows = []
    for sc in SCEN:
        s = summ.get(f"{DESIGN}|{sc}")
        kk = [r for r in kat if r["scenario"] == sc]
        rows.append(dict(scenario=sc, eta_kat_mean=float(np.mean([r["eta_mean"] for r in kk])),
                         eta_kat_sd=float(max(r["eta_sd"] for r in kk)),
                         eta_star_kat=float(np.mean([r["eta_star"] for r in kk])),
                         N90_worst=s["N90_worst"] if s else None, N99_worst=s["N99_worst"] if s else None,
                         margin_min=s["margin_min"] if s else None))
    fit = [(r["eta_kat_mean"], r["N99_worst"]) for r in rows if r["N99_worst"] and math.isfinite(r["N99_worst"])]
    x = np.log([f[0] for f in fit])
    y = np.log([f[1] for f in fit])
    p, logA = np.polyfit(x, y, 1)
    sd_by_eta = np.interp
    etas_sorted = sorted((r["eta_kat_mean"], r["eta_kat_sd"]) for r in rows)
    table = []
    for eta_hat in [0.30, 0.25, 0.20, 0.17, 0.15, 0.13, 0.12, 0.11, 0.10, 0.09, 0.08, 0.07, 0.06, 0.05, 0.045, 0.04,
                    0.035, 0.03]:
        sd = float(sd_by_eta(eta_hat, [e for e, _ in etas_sorted], [s for _, s in etas_sorted]))
        lcb = eta_hat - 2 * sd
        if lcb <= 0:
            table.append(dict(eta_hat=eta_hat, sd=sd, eta_lcb=lcb, N_T="STOP"))
            continue
        need = 1.15 * math.exp(logA + p * math.log(lcb))
        NT = next((g for g in GRID if g >= need), None)
        table.append(dict(eta_hat=eta_hat, sd=sd, eta_lcb=lcb, N99_fit=math.exp(logA + p * math.log(lcb)),
                          N_T=NT if NT is not None else "STOP"))
    # QPU time (R5 model) for the fixed-N campaign at N_S and for each table value
    rowsL = [r for r in P5["rows"] if r["design"] == DESIGN]
    z = json.load(open(os.path.join(HERE, "out", "s4_degraded.json")))
    dur = max(r["duration_us"] for r in z["rows"] if r["scenario"] == "K-median") * 1e-6

    def qpu(n_t, n_kat=N_KAT, subjobs_one=True):
        shots = 10 * n_t + 2 * n_t + 2 * n_kat           # 10 targets + 2 KAT replicas in job B, KAT gate job A
        sub = 2 if subjobs_one else (12 + 2)
        return sub * OVH + shots * (REP + dur)
    out = dict(design=DESIGN, prereg_sha256=S.file_sha256(S.PREREG_PATH),
               K_median=dict(N90_worst=n90w, N99_worst=n99w, N90_by_key=km["N90_by_key"], N99_by_key=km["N99_by_key"]),
               N_S=N_S, confirm=conf,
               confirm_summary={sc: dict(N=max(c["N"] for c in conf if c["scenario"] == sc and
                                                c["N"] == (N_S if sc == "K-median" else c["N"])),
                                         min_p=min(c["p_cert"] for c in conf if c["scenario"] == sc and c["N"] == N_S),
                                         all10=float(np.prod([c["p_cert"] for c in conf if c["scenario"] == sc
                                                              and c["N"] == N_S])),
                                         false=sum(c["false"] for c in conf if c["scenario"] == sc))
                                for sc in ("K-median", "K-layered")},
               kat=kat, scenario_rows=rows, powerlaw=dict(p=float(p), A=float(math.exp(logA))), table=table,
               circuit_duration_us=dur * 1e6,
               qpu_seconds=dict(fixed_N_S_one_subjob_per_job=qpu(N_S), fixed_N_S_subjob_per_pub=qpu(N_S, subjobs_one=False),
                                by_table={str(t["N_T"]): (qpu(t["N_T"]), qpu(t["N_T"], subjobs_one=False))
                                          for t in table if t["N_T"] != "STOP"}),
               alpha_1e8_note="campaign-wise 1e-6 would need alpha1 = alpha2 = 1e-8 (threshold +2.30 nats)",
               sec=time.time() - t0)
    # extra: Klayered confirmation at its own N99
    with open(os.path.join(HERE, "out", "s7_recommend.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    print("N90w", n90w, "N99w", n99w, "N_S", N_S)
    for c in out["confirm_summary"].items():
        print(c)
    for r in rows:
        print(r)
    print("powerlaw", p, math.exp(logA))
    for t in table:
        print(t)
    print(out["qpu_seconds"])
    print("sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
