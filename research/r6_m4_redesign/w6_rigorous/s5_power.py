"""s5_power.py -- power of the FROZEN rule S (prereg_rule_s.json) on exact laws.  Fresh seeds (independent of the
pre-registration tables).

Designs: L-direct / T5 / (4,4) (milestone design; laws out/s4_ldirect_laws.npz = W4 laws + own dmsim degradations)
         H-direct / T5 / (4,4) (record only; W4 laws for the 6 SPEC settings, W5 out/s2_dists.npz for the
         degradations K-median-x1.5 / -x2 / -x2.5 / -x3, primary_m44 = H-direct T5 (4,4)).
Per (design, scenario, key d):
  class-(ii) margin min_j E_Q[f_d - f_j] (exact) and its argmin, expected log-growth of the weakest true-key pair;
  P(certified & correct) at N in NGRID with TRIALS tables each (false certifications counted);
  N90 and N99 by Monte-Carlo log-bisection (TRIALS tables per point, relative tolerance 3 %, n_max 2^22);
  P(all 10 certified) = product over keys.
Output: out/s5_power.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s5_power.py [workers] [designs...]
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

LNPZ = os.path.join(HERE, "out", "s4_ldirect_laws.npz")
W4NPZ = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval/out/s2_noise.npz"
W5NPZ = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w5_campaign/out/s2_dists.npz"
NGRID = [4096, 8192, 12288, 16384, 24576, 32768]
TRIALS = 2000
N_MAX = 1 << 22
SPEC_SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5"]
DEGR = ["K-median-x1.5", "K-median-x2", "K-median-x2.5"]
DESIGNS = {
    "L-direct/T5/(4,4)": SPEC_SETTINGS + DEGR,
    "H-direct/T5/(4,4)": SPEC_SETTINGS + DEGR + ["K-median-x3"],
}


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


_RS = {}
_LAWS = {}


def rule(design):
    if design not in _RS:
        _RS[design] = S.RuleS(design=design)
    return _RS[design]


def law(design, scen, d):
    if design.startswith("L-direct"):
        if "L" not in _LAWS:
            _LAWS["L"] = np.load(LNPZ)
        Q = _LAWS["L"][f"L-direct|T5|4,4|{d}|{scen}"]
    else:
        if scen in SPEC_SETTINGS:
            if "W4" not in _LAWS:
                _LAWS["W4"] = np.load(W4NPZ)
            Q = _LAWS["W4"][f"H-direct|T5|4,4|{d}|{scen}"]
        else:
            if "W5" not in _LAWS:
                _LAWS["W5"] = np.load(W5NPZ)
            Q = _LAWS["W5"][f"primary_m44|{d}|{scen}"]
    Q = np.asarray(Q, float).ravel()
    return Q / Q.sum()


def pcert(rs, Q, d, N, trials, tag):
    rng = np.random.default_rng(seed(tag))
    ok = false = indep = pair = 0
    done = 0
    while done < trials:
        m = min(2000, trials - done)
        full, d0, d1 = S.sample_split(Q, N, m, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        ok += int((r["cert_key"] == d).sum())
        false += int(((r["cert_key"] > 0) & (r["cert_key"] != d)).sum())
        indep += int(r["indep_reject"].sum())
        pair += int(r["passes"][:, d - 1].sum())
        done += m
    return ok, false, indep, pair


def nq(rs, Q, d, target, start_hist, tagbase):
    """log-bisection for the smallest N with P(cert & correct) >= target; returns (N, history, false)."""
    hist = list(start_hist)
    false = 0
    lo = max([N for N, p in hist if p < target], default=None)
    hi = min([N for N, p in hist if p >= target], default=None)
    if lo is None:
        lo = 256
        ok, f, _, _ = pcert(rs, Q, d, lo, TRIALS, f"{tagbase}|{lo}")
        false += f
        hist.append((lo, ok / TRIALS))
        if ok / TRIALS >= target:
            return lo, hist, false
    while hi is None:
        n = min(N_MAX, max(lo * 2, 1))
        ok, f, _, _ = pcert(rs, Q, d, n, TRIALS, f"{tagbase}|{n}")
        false += f
        hist.append((n, ok / TRIALS))
        if ok / TRIALS >= target:
            hi = n
        else:
            lo = n
            if n >= N_MAX:
                return math.inf, hist, false
    while hi / lo > 1.03:
        n = int(round(math.sqrt(lo * hi)))
        ok, f, _, _ = pcert(rs, Q, d, n, TRIALS, f"{tagbase}|{n}")
        false += f
        hist.append((n, ok / TRIALS))
        if ok / TRIALS >= target:
            hi = n
        else:
            lo = n
    return hi, hist, false


def job(args):
    design, scen, d = args
    rs = rule(design)
    Q = law(design, scen, d)
    marg, argj = rs.margins(Q, d)
    Ef = rs.f @ Q
    row = dict(design=design, scenario=scen, d=d, margin=marg, margin_argmin=argj,
               margins_all={j + 1: float(Ef[d - 1] - Ef[j]) for j in range(10) if j != d - 1},
               growth_weakest_pair=rs.growth(Q, d), grid={}, false_total=0)
    hist = []
    for N in NGRID:
        ok, f, ind, pa = pcert(rs, Q, d, N, TRIALS, f"pc|{design}|{scen}|{d}|{N}")
        row["grid"][N] = dict(p_cert=ok / TRIALS, false=f, p_indep=ind / TRIALS, p_pair=pa / TRIALS)
        row["false_total"] += f
        hist.append((N, ok / TRIALS))
    for tgt, name in ((0.9, "N90"), (0.99, "N99")):
        if marg <= 0:
            row[name] = math.inf
            continue
        n, h, f = nq(rs, Q, d, tgt, hist, f"nq|{design}|{scen}|{d}|{tgt}")
        row[name] = n
        row[name + "_hist"] = h
        row["false_total"] += f
    return row


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    sel = sys.argv[2:] or list(DESIGNS)
    t0 = time.time()
    tasks = [(ds, sc, d) for ds in sel for sc in DESIGNS[ds] for d in range(1, 11)]
    with Pool(nw) as pool:
        rows = pool.map(job, tasks, chunksize=1)
    summ = {}
    for ds in sel:
        for sc in DESIGNS[ds]:
            rr = [r for r in rows if r["design"] == ds and r["scenario"] == sc]
            s = dict(margin_min=min(r["margin"] for r in rr), all_class_ii=all(r["margin"] > 0 for r in rr),
                     growth_min=min(r["growth_weakest_pair"] for r in rr),
                     N90_by_key={r["d"]: r["N90"] for r in rr}, N99_by_key={r["d"]: r["N99"] for r in rr},
                     N90_worst=max(r["N90"] for r in rr), N99_worst=max(r["N99"] for r in rr),
                     false_total=sum(r["false_total"] for r in rr))
            for N in NGRID:
                p = [r["grid"][N]["p_cert"] for r in rr]
                s[f"N{N}"] = dict(min=min(p), all10=float(np.prod(p)),
                                  min_indep=min(r["grid"][N]["p_indep"] for r in rr),
                                  min_pair=min(r["grid"][N]["p_pair"] for r in rr))
            summ[f"{ds}|{sc}"] = s
            print(ds, sc, "margin_min %.4f" % s["margin_min"], "N90w", s["N90_worst"], "N99w", s["N99_worst"],
                  {N: round(s[f"N{N}"]["min"], 3) for N in NGRID}, "false", s["false_total"], flush=True)
    out = dict(prereg_sha256=S.file_sha256(S.PREREG_PATH), ngrid=NGRID, trials=TRIALS, rows=rows, summary=summ,
               sec=time.time() - t0)
    name = "s5_power.json" if len(sel) == len(DESIGNS) else "s5_power_" + "_".join(s.split("/")[0] for s in sel) + ".json"
    with open(os.path.join(HERE, "out", name), "w") as fh:
        json.dump(out, fh, indent=0, default=float)
    print("sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
