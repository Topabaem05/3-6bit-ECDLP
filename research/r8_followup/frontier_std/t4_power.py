"""t4_power.py -- fixed-N campaign power of the r = 11 hardware standard, generalised to prime r, on ALL r-1 keys.

Campaign (fs_budget.py): Job A = KAT k=2, KAT k=3, KF (N each) + CALA/CALB/CALC/CALD; Job B = r-1 targets, replica KAT
k=2, k=3, KF replica (N each) + 4 canaries.  Gate (v4.1 `gate.rules`): RUN_B iff both KATs PASS (rule S-g v3 certifies
exactly k), no SWAP / PIPELINE alarm, KF not certified, KF independence e-value < 1/alpha2, KF-G log E < ln(1/1e-3),
canaries and order guard clean.  Job B valid (v4.1 `job_b_validity`, strict replica): both replica KATs PASS, KF replica
clean (same three KF conditions), canaries and order guard clean.  SUCCESS: gate RUN_B, Job B valid, all r-1 targets
CERTIFIED_CORRECT, no false certification.
Simulation: every PUB is an independent table of i.i.d. shots from its exact proxy law, split by the registered index
rule (D0 ~ Mult(n0, Q), D1 ~ Mult(n1, Q), n0 = 2 N / 8), so
    P(SUCCESS) = p_KF^2 * p_2^3 * p_3^3 * prod_{d != 2, 3} p_d        (p_d = P(rule certifies exactly d on a d table);
                                                                       keys 2 and 3 appear as KAT, replica KAT, target)
estimated per PUB by Monte-Carlo.  Canary and order-guard failures are not simulated (honest i.i.d. rows; their honest
failure probability is negligible, see RESULTS.md); both are blocking-only.
Fixed-N rule ("survive x1.5" as N_T = 8,192 at r = 11): N = smallest multiple of 1,024 with
    P(SUCCESS | setting x1.5) >= 0.90  and  P(SUCCESS | setting x1) >= 0.99           (H3 thresholds of MILESTONE_H)
found by a geometric grid scan (T_SCAN tables per PUB), bisection on the 1,024 grid (T_REFINE) and confirmation at the
chosen N (T_FINAL; if the confirmation misses, N is raised by 1,024 and confirmed again).  The power-of-two rounding
of N is reported as the conservative variant.  Infeasible designs (first passing grid N above 2 x the H4 budget
limit) are not refined; the bracket and P(SUCCESS) at the budget limit are reported.
Output: out/t4_parts/<group>.json, merged by t5_feasibility.py
Run: /Users/topamini/code/양자연구/.venv/bin/python -I t4_power.py [workers=2] [group-substring ...]
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fs_lib as FS  # noqa: E402

FS.limit_threads(1)
import json  # noqa: E402
import math  # noqa: E402
import time  # noqa: E402
from multiprocessing import Pool  # noqa: E402

import numpy as np  # noqa: E402

import fs_budget as BU  # noqa: E402
import kfg_g as KGG  # noqa: E402
import rule_sg_v3 as RG  # noqa: E402

T_SCAN, T_REFINE, T_FINAL = 300, 800, 3000
P15, P10 = 0.90, 0.99
GRID = [1024, 2048, 3072, 4096, 5120, 6144, 8192, 10240, 12288, 16384, 20480, 24576, 32768, 40960, 49152, 65536,
        81920, 98304, 131072, 163840, 196608, 262144]
N_CAP = 262144
KAT_KEYS = (2, 3)
CHUNK = 200
PARTS = os.path.join(FS.OUT, "t4_parts")


def pub_counts(rule, Q, role, d, N, T, tag):
    """Monte-Carlo of one PUB law: dict of counts over T tables."""
    rng = np.random.default_rng(FS.seed_of(tag))
    Q = np.clip(np.asarray(Q, float).ravel(), 0, None)
    Q = Q / Q.sum()
    n0, n1 = rule.split_sizes(N)
    c = dict(T=0, ok=0, false=0, swap=0, cert=0, indep=0, kfg=0, alarm=0)
    thr_kfg = KGG.threshold()
    done = 0
    while done < T:
        m = min(CHUNK, T - done)
        d0 = rng.multinomial(n0, Q, size=m).astype(float)
        d1 = rng.multinomial(n1, Q, size=m).astype(float)
        full = d0 + d1
        LE = rule.pair_log_e(full)
        Lm = np.where(np.isnan(LE), np.inf, LE).min(2)
        passes = Lm >= rule.thr1
        npass = passes.sum(1)
        d_hat = np.argmax(Lm, axis=1) + 1
        cand = (npass == 1) & passes[np.arange(m), d_hat - 1]
        LI = np.full(m, -np.inf)
        need = np.ones(m, bool) if role == "kf" else cand
        if need.any():
            LI[need] = rule.log_e_indep(d0[need], d1[need])
        indep = LI >= rule.thr2
        cert = cand & indep
        c["T"] += m
        c["cert"] += int(cert.sum())
        if role == "kf":
            kg = KGG.kfg_log_e(d0, d1, rule.ma, rule.mb) >= thr_kfg
            c["indep"] += int(indep.sum())
            c["kfg"] += int(kg.sum())
            c["alarm"] += int((cert | indep | kg).sum())
        else:
            c["ok"] += int((cert & (d_hat == d)).sum())
            c["false"] += int((cert & (d_hat != d)).sum())
            c["swap"] += int((cert & (d_hat == pow(int(d), -1, rule.r)) & (d_hat != d)).sum())
        done += m
    return c


def p_good(c, role):
    return (c["T"] - c["alarm"]) / c["T"] if role == "kf" else c["ok"] / c["T"]


def multiplicity(d):
    return 3 if d in KAT_KEYS else 1


def campaign(rule, laws, N, T, tag, order, early=None):
    """P(SUCCESS) estimate at N.  laws: {'d1'..., 'KF'}; order: list of (role, d) evaluated in this order;
    early: stop when the running product < early (returns partial, flagged)."""
    prod = 1.0
    per = {}
    false = 0
    for role, d in order:
        key = "KF" if role == "kf" else f"d{d}"
        c = pub_counts(rule, laws[key], role, d, N, T, f"{tag}|{key}|{N}|{T}")
        p = p_good(c, role)
        mult = 2 if role == "kf" else multiplicity(d)
        prod *= p ** mult
        per[key] = c
        false += c.get("false", 0) if role != "kf" else 0
        if early is not None and prod < early:
            return dict(p=prod, complete=False, per=per, false=false)
    return dict(p=prod, complete=True, per=per, false=false)


def eval_order(rule, laws, r):
    """weakest PUBs first (expected log-growth of the weakest pair test at the given law), KF last."""
    g = [(rule.growth(laws[f"d{d}"], d)[0], d) for d in range(1, r)]
    g.sort()
    return [("target", d) for _, d in g] + [("kf", "KF")]


def crit(rule, L15, L10, r, N, T, tag, o15, o10, early=True):
    a = campaign(rule, L15, N, T, tag + "|x1.5", o15, early=(0.75 if early else None))
    if not (a["complete"] and a["p"] >= P15):
        return False, dict(p15=a["p"], p15_complete=a["complete"], p10=None, false=a["false"])
    b = campaign(rule, L10, N, T, tag + "|x1", o10, early=(0.95 if early else None))
    ok = b["complete"] and b["p"] >= P10
    return ok, dict(p15=a["p"], p15_complete=True, p10=b["p"], p10_complete=b["complete"], false=a["false"] + b["false"])


def summarize_final(rule, laws, r, N, tag, scale_label):
    order = [("target", d) for d in range(1, r)] + [("kf", "KF")]
    a = campaign(rule, laws, N, T_FINAL, tag + "|final|" + scale_label, order)
    per_key_p = [p_good(a["per"][f"d{d}"], "target") for d in range(1, r)]
    lo = 1.0
    for d in range(1, r):
        c = a["per"][f"d{d}"]
        lo *= FS.wilson(c["ok"], c["T"])[0] ** multiplicity(d)
    ck = a["per"]["KF"]
    lo *= FS.wilson(ck["T"] - ck["alarm"], ck["T"])[0] ** 2
    return dict(N=N, T_per_pub=T_FINAL, p_success=a["p"], p_success_wilson_product_lower=lo,
                per_key_p_cert_correct_in_key_order=per_key_p, min_key_p=float(min(per_key_p)),
                argmin_key=int(np.argmin(per_key_p)) + 1,
                false_cert_tables=int(sum(a["per"][f"d{d}"]["false"] for d in range(1, r))),
                swap_tables=int(sum(a["per"][f"d{d}"]["swap"] for d in range(1, r))),
                kf=dict(alarm=ck["alarm"], cert=ck["cert"], indep=ck["indep"], kfg=ck["kfg"], T=ck["T"]))


def run_design(spec):
    t0 = time.time()
    name = spec["name"]
    r, ma, mb = spec["r"], spec["ma"], spec["mb"]
    rule = RG.RuleSgV3(r, ma, mb, spec["Va"], spec["Vb"])
    laws = {sc: dict(np.load(p)) if isinstance(p, str) else p for sc, p in spec["laws"].items()}
    L10, L15 = laws.get("x1"), laws.get("x1.5")
    base_us = spec["base_us"]
    nmax = {t: BU.n_max(r, base_us, ma, mb, "P", t) for t in ("h4", "c1.28", "c1.5")}
    out = dict(name=name, r=r, cfg=[ma, mb], setting=spec["setting"], B=spec["B"], base_us=base_us, n_max=nmax,
               Va=list(spec["Va"]), Vb=list(spec["Vb"]), trace=[])
    if L15 is None:                       # nominal-only design (B_cons r >= 17): P(SUCCESS | x1) at the budget limit
        o10 = eval_order(rule, L10, r)
        Nb = max(nmax["h4"], 1024)
        a = campaign(rule, L10, Nb, T_REFINE, f"{name}|nomonly|x1", o10)
        out.update(mode="nominal_only", N_eval=Nb, p_success_x1_at_h4_limit=a["p"],
                   per_key_p_x1=[p_good(a["per"][f"d{d}"], "target") for d in range(1, r)],
                   false_cert_tables=a["false"], sec=time.time() - t0)
        return out
    o15 = eval_order(rule, L15, r)
    o10 = eval_order(rule, L10, r)
    g15 = min(rule.growth(L15[f"d{d}"], d)[0] for d in range(1, r))
    out["min_growth_x1.5"] = g15
    if g15 <= 0:
        out.update(mode="infeasible_nonpositive_growth", N_req=math.inf, sec=time.time() - t0)
        return out
    n_start = rule.thr1 / g15
    grid = [n for n in GRID if n >= min(n_start, N_CAP)] or [N_CAP]
    lo_fail = max([n for n in GRID if n < grid[0]], default=0)
    hi_pass = None
    for N in grid:
        ok, info = crit(rule, L15, L10, r, N, T_SCAN, f"{name}|scan", o15, o10)
        out["trace"].append(dict(stage="scan", N=N, ok=ok, **info))
        if ok:
            hi_pass = N
            break
        lo_fail = N
    if hi_pass is None:
        a = campaign(rule, L15, max(nmax["h4"], 1024), T_REFINE, f"{name}|atlimit|x1.5", o15)
        b = campaign(rule, L10, max(nmax["h4"], 1024), T_REFINE, f"{name}|atlimit|x1", o10)
        out.update(mode="not_reached", N_req=f">{N_CAP}", p15_at_h4_limit=a["p"], p10_at_h4_limit=b["p"],
                   sec=time.time() - t0)
        return out
    if hi_pass > 2 * nmax["h4"]:
        Nl = max(nmax["h4"], 1024)
        a = campaign(rule, L15, Nl, T_REFINE, f"{name}|atlimit|x1.5", o15)
        b = campaign(rule, L10, Nl, T_REFINE, f"{name}|atlimit|x1", o10)
        out.update(mode="bracket_only", N_req_bracket=[lo_fail, hi_pass], p15_at_h4_limit=a["p"],
                   p10_at_h4_limit=b["p"], per_key_p15_at_h4_limit=[
                       p_good(a["per"][f"d{d}"], "target") if f"d{d}" in a["per"] else None for d in range(1, r)],
                   sec=time.time() - t0)
        return out
    lo, hi = lo_fail, hi_pass
    while hi - lo > 1024:
        mid = (lo + hi) // 2 // 1024 * 1024
        if mid <= lo:
            mid = lo + 1024
        ok, info = crit(rule, L15, L10, r, mid, T_REFINE, f"{name}|refine", o15, o10)
        out["trace"].append(dict(stage="refine", N=mid, ok=ok, **info))
        if ok:
            hi = mid
        else:
            lo = mid
    N = hi
    for _ in range(6):
        ok, info = crit(rule, L15, L10, r, N, T_FINAL, f"{name}|confirm", o15, o10, early=False)
        out["trace"].append(dict(stage="confirm", N=N, ok=ok, **info))
        if ok:
            break
        N += 1024
    out["N_sel"] = N
    out["N_sel_confirmed"] = bool(ok)
    out["N_pow2"] = 1 << int(math.ceil(math.log2(N)))
    fin = {}
    for sc in ("x1", "x1.5", "x2"):
        if sc in laws:
            fin[sc] = summarize_final(rule, laws[sc], r, N, name, sc)
    out["final"] = fin
    if out["N_pow2"] != N:
        fin2 = {}
        for sc in ("x1", "x1.5", "x2"):
            if sc in laws:
                fin2[sc] = summarize_final(rule, laws[sc], r, out["N_pow2"], name + "|pow2", sc)
        out["final_pow2"] = fin2
    out["mode"] = "selected"
    out["sec"] = time.time() - t0
    return out


def specs():
    idx = FS.loadj(os.path.join(FS.OUT, "t2_laws_index.json"))
    mg = FS.loadj(os.path.join(FS.OUT, "t3_margins.json"))
    out = []
    for gk, g in mg["groups"].items():
        r, (ma, mb), st, B = g["r"], g["cfg"], g["setting"], g["B"]
        laws = {sc: os.path.join(FS.LAWS, v["law_group"] + ".npz") for sc, v in g["scales"].items()}
        # circuit length for the budget: K-median-kappa proxy length x 0.94 (FR-C real/proxy ratio), x1 group
        km = [v for v in idx.values() if v["r"] == r and v["cfg"] == [ma, mb] and v["B"] == B
              and v["setting"] == "K-median" and v["scale"] == 1.0][0]
        base_us = 0.94 * km["dur_us_mean_keys"]
        name = f"r{r}_m{ma}{mb}_{st}_B{B:g}"
        out.append(dict(name=name, r=r, ma=ma, mb=mb, setting=st, B=B, Va=g["Va"], Vb=g["Vb"], laws=laws,
                        base_us=base_us))
    return out


def r11_delivered_spec():
    """r = 11 anchor: delivered dmsim laws (K-median x1 / x1.5 / x2), registered visibilities, registered length."""
    sys.path.insert(0, FS.HERE)
    import t3_margins as T3
    anchor, laws_by = T3.r11_delivered()
    laws = {"x1": laws_by["K-median"], "x1.5": laws_by["K-median-x1.5"], "x2": laws_by["K-median-x2"]}
    return dict(name="r11_delivered_K-median", r=11, ma=4, mb=4, setting="K-median", B="delivered",
                Va=anchor["visibilities"]["Va"], Vb=anchor["visibilities"]["Vb"], laws=laws, base_us=42.7)


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    filt = sys.argv[2:]
    os.makedirs(PARTS, exist_ok=True)
    todo = specs()
    if not filt or any("delivered" in f for f in filt):
        todo.append(r11_delivered_spec())
    if filt:
        todo = [s for s in todo if any(f in s["name"] for f in filt)]
    todo = [s for s in todo if not os.path.exists(os.path.join(PARTS, s["name"] + ".json"))]
    prio = lambda s: (0 if s["B"] in ("delivered",) else 1, s["r"] > 19, s["ma"] == 5, s["B"] if isinstance(s["B"], float) else 0)  # noqa: E731
    todo.sort(key=prio)
    print("designs", [s["name"] for s in todo], flush=True)
    with Pool(workers) as pool:
        for res in pool.imap_unordered(run_design, todo):
            FS.dumpj(res, os.path.join(PARTS, res["name"] + ".json"))
            brief = {k: res.get(k) for k in ("mode", "N_sel", "N_pow2", "N_req", "N_req_bracket", "n_max", "sec")}
            if "final" in res:
                brief["p"] = {sc: round(v["p_success"], 4) for sc, v in res["final"].items()}
            print(res["name"], json.dumps(brief, default=str), flush=True)


if __name__ == "__main__":
    main()
