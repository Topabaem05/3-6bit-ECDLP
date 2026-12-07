"""c3_power.py -- fixed-N campaign power by Monte-Carlo (own code).
Campaign (v4.1 PUB composition generalised to r): Job A = KAT k=2, KAT k=3, KF (N each) + CAL; Job B = r-1 targets +
replica KAT 2, 3 + KF replica (N each) + canaries.  Honest i.i.d. shots; D0 ~ Mult(n0, Q), D1 ~ Mult(n1, Q) with the
registered index split.  Per PUB:
  target / KAT d : success = rule certifies exactly d (KAT PASS; SWAP / PIPELINE alarms are wrong certifications);
  KF             : fine = not certified AND log E_I < ln(1/alpha2) AND KF-G log E < ln(1000).
P(success) = p_KF^2 * p_2^3 * p_3^3 * prod_{d != 2,3} p_d (independent PUBs).  Canaries and the order guard are bounded
separately (c4).  Lower bound: 5 % quantile of the product under independent Jeffreys posteriors of the p's.
Usage: python -I c3_power.py <point spec> ...   point spec = design|factor|N|T   (design = c2 design key or r11_delivered)
Output: out/c3_power.json (resumable; key = design|x<f>|N|T|tag)
"""
import json
import math
import os
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ck_lib as CL  # noqa: E402
import numpy as np  # noqa: E402
import rule_g as G  # noqa: E402

PATH = os.path.join(CL.OUT, os.environ.get("CK_C3OUT", "c3_power.json"))
KFG_THR = math.log(1000.0)
_CACHE = {}


def design_rule_and_laws(design, f):
    key = (design, f)
    if key in _CACHE:
        return _CACHE[key]
    import c2_margins as C2
    if design == "r11_delivered":
        pre = json.load(open(os.path.join(CL.R6, "w9_rules3", "prereg_rule_s_v3.json")))["rule"]["designs"]["H-direct/T5/(4,4)"]
        rule = G.RuleG(11, 4, 4, pre["Va"], pre["Vb"])
        st = {1.0: "K-median", 1.5: "K-median-x1.5", 2.0: "K-median-x2"}[f]
        laws = C2.delivered_r11()[st]
        laws = {k: v for k, v in laws.items() if not str(k).startswith("_")}
    else:
        c2 = json.load(open(os.path.join(CL.OUT, "c2_margins.json")))["designs"][design]
        rule = G.RuleG(c2["r"], c2["m"], c2["m"], c2["Va"], c2["Vb"])
        laws = C2.load_group(CL.group_name(c2["r"], c2["m"], c2["setting"], f, c2["B"]))
    _CACHE[key] = (rule, laws)
    return rule, laws


def one_law(args):
    design, f, N, T, lk, tag = args
    rule, laws = design_rule_and_laws(design, f)
    Q = np.clip(laws[lk], 0, None)
    Q = Q / Q.sum()
    n0, n1 = rule.sizes(N)
    rng = np.random.default_rng(CL.seed_of(f"{design}|x{f:g}|N{N}|{lk}|{tag}"))
    ok = false = 0
    kf_cert = kf_ind = kf_g = kf_fine = 0
    done = 0
    chunk = 250 if rule.nc <= 256 else 100
    while done < T:
        m = min(chunk, T - done)
        d0 = rng.multinomial(n0, Q, size=m)
        d1 = rng.multinomial(n1, Q, size=m)
        res = rule.decide(d0 + d1, d0, d1)
        if lk == "KF":
            lg = G.kfg_log_e(d0, d1, rule.Ma, rule.Mb)
            c = res["cert"]
            ind = res["LI"] >= rule.thr2
            al = lg >= KFG_THR
            kf_cert += int(c.sum())
            kf_ind += int(ind.sum())
            kf_g += int(al.sum())
            kf_fine += int((~c & ~ind & ~al).sum())
        else:
            ok += int((res["cert"] & (res["dhat"] == lk)).sum())
            false += int((res["cert"] & (res["dhat"] != lk)).sum())
        done += m
    if lk == "KF":
        return lk, dict(T=T, fine=kf_fine, cert=kf_cert, indep_reject=kf_ind, kfg_alarm=kf_g)
    return lk, dict(T=T, ok=ok, false=false)


def combine(r, per):
    """point estimate and Jeffreys-posterior 5 % quantile of P(success)."""
    expo = {d: (3 if d in (2, 3) else 1) for d in range(1, r)}
    lp = 2 * math.log(max(per["KF"]["fine"] / per["KF"]["T"], 1e-300))
    for d in range(1, r):
        p = per[d]["ok"] / per[d]["T"]
        lp += expo[d] * math.log(max(p, 1e-300))
    rng = np.random.default_rng(CL.seed_of(f"combine|{r}|{json.dumps({str(k): v for k, v in per.items()}, sort_keys=True)}"))
    S = 20000
    acc = 2 * np.log(np.clip(rng.beta(per["KF"]["fine"] + 0.5, per["KF"]["T"] - per["KF"]["fine"] + 0.5, S), 1e-300, None))
    for d in range(1, r):
        k, T = per[d]["ok"], per[d]["T"]
        acc += expo[d] * np.log(np.clip(rng.beta(k + 0.5, T - k + 0.5, S), 1e-300, None))
    lo = float(np.exp(np.quantile(acc, 0.05)))
    return math.exp(lp), lo


def run_point(pool, design, f, N, T, tag="main"):
    res = json.load(open(PATH)) if os.path.exists(PATH) else {}
    key = f"{design}|x{f:g}|N{N}|T{T}|{tag}"
    if key in res:
        return res[key]
    rule, laws = design_rule_and_laws(design, f)
    r = rule.r
    lks = list(range(1, r)) + ["KF"]
    t0 = time.time()
    per = {}
    for lk, v in pool.imap_unordered(one_law, [(design, f, N, T, lk, tag) for lk in lks]):
        per[lk] = v
    P, lo = combine(r, per)
    worst = min(range(1, r), key=lambda d: per[d]["ok"])
    row = dict(design=design, factor=f, N=N, T=T, tag=tag, P_success=P, P_lo5=lo,
               p_key={str(d): per[d]["ok"] / T for d in range(1, r)}, worst_key=worst,
               p_worst=per[worst]["ok"] / T, false_cert=int(sum(per[d]["false"] for d in range(1, r))),
               kf=per["KF"], p_kf_fine=per["KF"]["fine"] / T, sec=time.time() - t0)
    res = json.load(open(PATH)) if os.path.exists(PATH) else {}
    res[key] = row
    json.dump(res, open(PATH, "w"), indent=1)
    print(f"{key}: P={P:.4f} (lo5 {lo:.4f}) worst key {worst} p={row['p_worst']:.4f} false {row['false_cert']} "
          f"KF fine {row['p_kf_fine']:.4f} ({row['sec']:.0f}s)", flush=True)
    return row


def main():
    specs = sys.argv[1:]
    with Pool(int(os.environ.get("CK_WORKERS", "2"))) as pool:
        for s in specs:
            parts = s.split("|")
            design, f, N, T = parts[0], float(parts[1]), int(parts[2]), int(parts[3])
            tag = parts[4] if len(parts) > 4 else "main"
            run_point(pool, design, f, N, T, tag)


if __name__ == "__main__":
    main()
