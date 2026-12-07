"""s0c_second_attempt.py -- PRE-FREEZE screen: does an optional post-STOP second attempt help H3 and fit H4?

Simulation only; no target data exist.  Task item 1: "optional post-STOP attempt (only if it helps H3 and fits H4;
otherwise omit)".  A second attempt can only change campaigns whose Job A stops for KAT NOT_CERTIFIED without alarms.
  (a) H3 scenarios (K-median, K-layered, K-median x1.5) at N = 8,192: P(both KATs PASS) and P(KF alarm) of the gate
      (count-level, X1 dmsim laws, rule S v3).  If P(gate pass) ~ 1, a second attempt cannot raise P(success).
  (b) Where it could matter (x2, x2.5): P(all 10 targets certified) and P(KAT pair PASS) at N2 = 16,384 / 24,576 /
      32,768, and the hard-cap sum of the path A -> A2 -> B2 with caps = 1.5 x pessimistic per-PUB cost.
Output: out/s0c_second_attempt.json (aggregates; per-key values in KEY order only)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I s0c_second_attempt.py [workers] [trials]
"""
import math
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w11lib as L  # noqa: E402

MODEL = {"base": dict(overhead_s=2.0, rep_delay_s=250e-6), "pess": dict(overhead_s=5.0, rep_delay_s=500e-6)}
DUR = {"target": {"base": 42.7, "pess": 86.2}, "kat": {"base": 42.7, "pess": 86.2}, "kf": {"base": 42.7, "pess": 86.2},
       "cal": {"base": 10.0, "pess": 29.2}}


def cert_rates(args):
    setting, N, T = args
    S, rs = L.rule()
    tg, kt, kf = L.key_laws(setting)
    rng = np.random.default_rng(L.seed_of(f"s0c|{setting}|{N}"))
    out = {}

    def run(P):
        full, d0, d1 = S.sample_split(P, N, T, rng, rs.split_num, rs.split_den)
        return rs.decide_batch(full, d0, d1, return_pairs=False)
    r2, r3, rk = run(kt[2]), run(kt[3]), run(kf)
    gate = (r2["cert_key"] == 2) & (r3["cert_key"] == 3)
    alarm = np.isin(r2["cert_key"], [6, 1, 3, 4, 5, 7, 8, 9, 10]) | np.isin(r3["cert_key"], [4, 1, 2, 5, 6, 7, 8, 9, 10]) | \
        rk["certified"] | rk["indep_reject"]
    allok = np.ones(T, bool)
    pk, fc = [], 0
    for d in range(1, 11):
        r = run(tg[d])
        ok = r["cert_key"] == d
        fc += int(((r["cert_key"] != 0) & (r["cert_key"] != d)).sum())
        pk.append(float(ok.mean()))
        allok &= ok
    out = dict(setting=setting, N=N, trials=T, p_kat_pair_pass=float(gate.mean()), p_any_alarm=float(alarm.mean()),
               p_kf_alarm=float((rk["certified"] | rk["indep_reject"]).mean()),
               p_all10_targets=float(allok.mean()), p_gate_and_all10=float((gate & ~alarm & allok).mean()),
               p_cert_by_key_in_key_order=pk, false_certifications=fc)
    return out


def cost(pubs, var, mode):
    m = MODEL[var]
    ns = 1 if mode == "per_job" else len(pubs)
    return ns * m["overhead_s"] + sum(n * (m["rep_delay_s"] + DUR[r][var] * 1e-6) for r, n in pubs)


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    T = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    t0 = time.time()
    jobs = [(s, 8192, T) for s in ["K-median", "K-layered", "K-median-x1.5", "K-median-x2", "K-median-x2.5"]]
    jobs += [(s, n, T) for s in ["K-median-x2", "K-median-x2.5"] for n in (16384, 24576, 32768)]
    with Pool(nw) as pool:
        rows = pool.map(cert_rates, jobs)
    A = [("kat", 8192)] * 2 + [("kf", 8192)] + [("cal", 8192)] * 2 + [("cal", 2048)] * 2
    caps = {}
    for n2 in (16384, 24576, 32768):
        A2 = [("kat", n2)] * 2 + [("kf", 8192)] + [("cal", 8192)] * 2 + [("cal", 2048)] * 2
        B2 = [("target", n2)] * 10 + [("kat", n2)] * 2 + [("kf", 8192)] + [("cal", 2048)] * 4
        cA, cA2, cB2 = (math.ceil(1.5 * cost(x, "pess", "per_pub")) for x in (A, A2, B2))
        caps[str(n2)] = dict(cap_A=cA, cap_A2=cA2, cap_B2=cB2, sum_A_A2_B2=cA + cA2 + cB2,
                             within_480=bool(cA + cA2 + cB2 <= 480))
    h3 = [r for r in rows if r["N"] == 8192 and r["setting"] in ("K-median", "K-layered", "K-median-x1.5")]
    helps_h3 = any(r["p_kat_pair_pass"] < 0.999 for r in h3)
    out = dict(purpose="pre-freeze: is an optional second attempt useful for H3 and within H4?",
               rows=rows, caps_with_second_attempt_1p5x_pess=caps,
               decision=("OMIT the second attempt" if not helps_h3 else "consider a second attempt"),
               reason=("in the three H3 scenarios the gate passes in ~all trials at N = 8,192, so a post-STOP attempt "
                       "cannot raise P(success); where it could matter (x2: all-10 0.32 / 0.97 / 1.0 at N2 = 16,384 / "
                       "24,576 / 32,768) no N2 fits the hard cap (A + A2 + B2 caps 511-712 s > 480 s with CALC/CALD and "
                       "the KF replica); omitting it lets the two caps use the budget"),
               sec=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, "s0c_second_attempt.json"))
    for r in rows:
        print(r["setting"], r["N"], "gate", r["p_kat_pair_pass"], "alarm", r["p_any_alarm"], "all10", r["p_all10_targets"],
              "fc", r["false_certifications"], flush=True)
    print(caps)
    print(out["decision"], "| sec", out["sec"])


if __name__ == "__main__":
    main()
