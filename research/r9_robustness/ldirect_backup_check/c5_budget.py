"""c5_budget.py -- independent checker: caps, cap sums, R5 QPU cost and per-shot break-even (own arithmetic, exact
rationals where it matters).

Structure (v4.1 registration, the same for both designs; N = shots of every KAT / KF / target PUB):
  Job A: KAT, KAT, KF @ N; CALA, CALB @ 8,192; CALC, CALD @ 2,048                         (7 PUBs)
  Job B: 10 targets, 2 replica KATs, KF replica @ N; CALA..CALD @ 2,048                    (17 PUBs)
Cap rule (v4.1 registration budget.caps_rule): c* = (470 - 5 (n_A + n_B)) / (S_A + S_B); cap_j = floor(5 n_j + S_j c*).
v4.2 variant S (w14 caps RESULTS): c* = (480 - 10 - 80 - 5 * 24) / (S_A + S_B).
R5 model (SPEC section 6; registration budget.models): usage = sub-jobs x overhead + sum shots x (rep_delay + duration);
  base 2 s, 250 us; pessimistic 5 s, 500 us; per_job = 1 sub-job, per_pub = one sub-job per PUB.
Durations (us, base / pess): H-direct (registration) 42.7 / 86.2; L-direct (W7 section 1, max over keys) 62.5 / 106.0
  (own dmsim K-median ASAP: 61.21 - 62.52 us, c1_laws.json); KF as its design's targets; CAL 10.0 / 29.2.
Per-job break-even c*_j (pessimistic overhead 5 s per PUB): (cap_j - 5 n_j) / S_j.
Output: out/c5_budget.json
"""
import json
import math
import os
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
DUR = {"L": {"base": 62.5, "pess": 106.0}, "H": {"base": 42.7, "pess": 86.2}}
CAL = {"base": 10.0, "pess": 29.2}
MODEL = {"base": (2.0, 250e-6), "pess": (5.0, 500e-6)}
NS = [8192, 16384, 24576, 32768, 36864, 40960]


def jobs(N):
    A = [("kat", N), ("kat", N), ("kf", N), ("cal", 8192), ("cal", 8192), ("cal", 2048), ("cal", 2048)]
    B = [("target", N)] * 10 + [("kat", N), ("kat", N), ("kf", N)] + [("cal", 2048)] * 4
    return {"A": A, "B": B}


def cost(pubs, design, var, mode):
    ov, rd = MODEL[var]
    ns = 1 if mode == "per_job" else len(pubs)
    s = ns * ov
    for role, n in pubs:
        dur = CAL[var] if role == "cal" else DUR[design][var]
        s += n * (rd + dur * 1e-6)
    return s


def caps(J, total=470, reserve=0):
    nA, nB = len(J["A"]), len(J["B"])
    SA, SB = sum(n for _, n in J["A"]), sum(n for _, n in J["B"])
    cs = F(total - reserve - 5 * (nA + nB)) / (SA + SB)
    cA = math.floor(5 * nA + SA * cs)
    cB = math.floor(5 * nB + SB * cs)
    return dict(c_star_ms=float(cs) * 1e3, A=cA, B=cB, shots=dict(A=SA, B=SB), pubs=dict(A=nA, B=nB),
                break_even_ms=dict(A=float(F(cA - 5 * nA, SA)) * 1e3, B=float(F(cB - 5 * nB, SB)) * 1e3))


def main():
    res = {}
    for N in NS:
        J = jobs(N)
        cp = caps(J)
        row = dict(caps=cp, cap_sums=dict(path_A=cp["A"], path_A_B=cp["A"] + cp["B"]))
        for design in ("L", "H"):
            c = {}
            for var in ("base", "pess"):
                for mode in ("per_job", "per_pub"):
                    a = cost(J["A"], design, var, mode)
                    b = cost(J["B"], design, var, mode)
                    c[f"{var}_{mode}"] = dict(A=round(a, 4), B=round(b, 4), path_A_B=round(a + b, 4))
            pp = c["pess_per_pub"]
            c["pess_per_pub_over_cap"] = dict(A=pp["A"] / cp["A"], B=pp["B"] / cp["B"])
            c["caps_cover_all_R5"] = all(c[k]["A"] <= cp["A"] and c[k]["B"] <= cp["B"]
                                         for k in ("base_per_job", "base_per_pub", "pess_per_job", "pess_per_pub"))
            row[design] = c
        res[str(N)] = row
    J = jobs(8192)
    s = caps(J, total=470, reserve=80)
    res["v42_variant_S_N8192"] = dict(caps=dict(A=s["A"], B=s["B"]), c_star_ms=s["c_star_ms"],
                                      covers_L=all(cost(J[j], "L", v, m) <= s[j] for j in ("A", "B")
                                                   for v in ("base", "pess") for m in ("per_job", "per_pub")),
                                      covers_H=all(cost(J[j], "H", v, m) <= s[j] for j in ("A", "B")
                                                   for v in ("base", "pess") for m in ("per_job", "per_pub")))
    res["plan_600s_worst"] = dict(campaign_caps=res["8192"]["cap_sums"]["path_A_B"], safety=10, prejob_cap=30,
                                  probes=20 + 10 + 13.7,
                                  total=res["8192"]["cap_sums"]["path_A_B"] + 10 + 30 + 20 + 10 + 13.7)
    with open(os.path.join(OUT, "c5_budget.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    for N in NS:
        r = res[str(N)]
        print(N, "caps", r["caps"]["A"], r["caps"]["B"], "sum", r["cap_sums"]["path_A_B"],
              "c*", round(r["caps"]["c_star_ms"], 4), "BE", {k: round(v, 4) for k, v in r["caps"]["break_even_ms"].items()},
              "| L pess/PUB", r["L"]["pess_per_pub"], "cover", r["L"]["caps_cover_all_R5"])
    for d in ("L", "H"):
        r = res["8192"][d]
        print(d, "N=8192 path A->B: base/job", r["base_per_job"]["path_A_B"], "base/PUB", r["base_per_pub"]["path_A_B"],
              "pess/job", r["pess_per_job"]["path_A_B"], "pess/PUB", r["pess_per_pub"]["path_A_B"],
              "path A pess/PUB", r["pess_per_pub"]["A"], "over cap", {k: round(v, 4) for k, v in r["pess_per_pub_over_cap"].items()})
    print("v4.2 S", res["v42_variant_S_N8192"], "600 s plan", res["plan_600s_worst"])


if __name__ == "__main__":
    main()
