"""s6_kf_power.py -- why the KF gate sees (or does not see) each key-free dependence: population-level growth of the
FROZEN rule-S v3 independence e-value on the KF law (kf_gap / stress, part 2).

SIMULATION ONLY (exact laws, no sampling).  For a law Q with marginals pa, pb:
  * MI(Q) = E_Q log(Q / (pa x pb)): the best possible expected log-growth per shot of ANY numerator against the product
    law (so n1 * MI bounds the expected gain of every independence test that evaluates on n1 shots);
  * G_c = max over the D0-selected key j and eta of E_Q log(Qhat_c(x) / (pa(u) pb(v))), Qhat_c = 0.99 (B_c + eta (m_j -
    B_c)) + 0.01/256 with the registered candidate laws m_j (vis model, H-direct visibilities) and background B_c
    (component 1: uniform; component 2: product of the D0 marginals, population limit pa x pb).  The key j is chosen as
    rule S v3 does in the population limit (largest D0 profile log-likelihood).  n1 * max_c G_c - ln 2 - (15 + 15)/2 is
    the large-sample approximation of E[log E_I]: the denominator is the product ML law fitted on D1 (15 + 15 free
    parameters, Wilks offset ~ 15 nats).  The KF gate needs log E_I >= ln(1/alpha2) = 16.1, i.e. n1 * G >~ 32 nats.
Reported for KF (and, for contrast, the targets) under every family variant on the main eps grid, K-median and K-layered.
Output: out/s6_kf_power.json.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B s6_kf_power.py
"""
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import stresslib as S  # noqa: E402

SETTINGS = ["K-median", "K-layered"]
ETAS = np.linspace(0.0, 1.0, 2001)


def indep_growth(Q):
    rs = S.rule()
    Q = S.norm(Q)
    pa, pb = S.marg_u(Q), S.marg_v(Q)
    prod = np.outer(pa, pb).ravel()
    m = Q > 0
    lp = np.where(prod > 0, np.log(np.where(prod > 0, prod, 1.0)), 0.0)
    out = {}
    for ci, comp in enumerate(rs.components):
        B = np.full(256, 1.0 / 256) if comp.get("background") == "uniform" else prod
        Pm = comp["_laws"]                                                    # (10, 256)
        eps_c = float(comp.get("eps", 0.01))
        best = None
        for j in range(10):
            mix = B[None, :] + ETAS[:, None] * (Pm[j] - B)[None, :]            # (E, 256)
            with np.errstate(divide="ignore"):
                prof = (Q[None, m] * np.log(np.maximum(mix[:, m], 1e-300))).sum(1)   # D0 profile objective
            k = int(np.argmax(prof))
            qh = (1 - eps_c) * mix[k] + eps_c / 256
            G = float((Q[m] * (np.log(qh[m]) - lp[m])).sum())
            if best is None or prof[k] > best[0]:
                best = (float(prof[k]), j + 1, float(ETAS[k]), G)
        out[f"comp{ci + 1}"] = dict(d0_key=best[1], eta=best[2], G=best[3])
    G = max(v["G"] for v in out.values())
    n0, n1 = rs.split_sizes(S.N_T)
    mi = S.mutual_information(Q)
    return dict(components=out, G_best=G, n1=n1, n1_G=n1 * G, n1_MI=n1 * mi, MI=mi,
                approx_E_log_EI=n1 * G - math.log(2) - 15.0, thr2=rs.thr2)


def main():
    res = {}
    for st in SETTINGS:
        res[st] = {}
        for spec in S.family_specs():
            v = spec["variant"]
            res[st][v] = {}
            for e in [0.0] + S.EPS_GRID:
                nl = S.NoisyLaws(spec, e, st)
                kf = indep_growth(nl.law("kf", None))
                tg = [indep_growth(nl.law("target", d))["n1_G"] for d in S.KEYS]
                res[st][v][S.eps_tag(e)] = dict(kf=kf, target_n1_G_key_order=tg, target_n1_G_min=min(tg))
            print(st, v, " ".join(f"{S.eps_tag(e)}:KF n1G={res[st][v][S.eps_tag(e)]['kf']['n1_G']:.1f}/n1MI="
                                  f"{res[st][v][S.eps_tag(e)]['kf']['n1_MI']:.1f}" for e in [0.0] + S.EPS_GRID), flush=True)
    S.dumpj(dict(results=res, note="population-level quantities; per-key lists in KEY order; no file IDs"),
            os.path.join(S.OUT, "s6_kf_power.json"))


if __name__ == "__main__":
    main()
