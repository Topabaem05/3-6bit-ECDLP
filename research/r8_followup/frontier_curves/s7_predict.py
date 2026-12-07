"""s7_predict.py -- FR-C step 5: first prediction of the certified frontier (simulation only, assumed noise models).

Inputs: s1 catalog, s3 identifiability, s4 synthesis, s6a proxy calibration, s6b proxy sweep, W1a/W1c/W4/W6a values.
Block cost per r (full-domain controlled translation, CZ):
  r = 11: measured W1a (T5, 55-72 per constant); circuits measured W4 (H-direct 323-337, L-direct 509-530 CZ).
  r = 13 and L = 5: upper estimate = this pipeline (s4, verified blocks); optimistic estimate = upper / rho4, rho4 =
  (pipeline / W1a) on the same r = 11 constants and layout ("W1a-level effort" extrapolation).
Totals: H-direct-like = a-stages (W1c L=4 [4,9,20,33]; L=5 [4,10,22,45,0.75 B] extrapolated) + m B; L-direct-like
  = 2 m B.  Common-placement overhead +4 % (W1a 522 vs 503) on optimistic totals.
Method A (W4 curve transfer, ignores the r-dependence of the law): W4 padded H-direct curve (rule R worst-key N90 vs
  total CZ) x (rule S / rule R ratio at the base point, W6a) evaluated at the total CZ; log-linear extrapolation
  beyond the last finite point.
Method B (r-specific proxy simulation, s6b): worst-key N90 of rule S-g on proxy laws vs B, log-linear interpolation in
  B; L-direct-like via the total-CZ equivalence with an r = 11 correction.
Budget (R5 model, as W7): usage = sub-jobs x overhead + shots x (rep_delay + duration); 480 s cap (80 % of 600 s).
  Base: 2 s, 250 us, duration from proxy (scaled to the real r = 11 duration); pessimistic: 5 s, 500 us, 1.7 x duration,
  one sub-job per PUB.  N_T = N99 ~ 1.33 x N90 (W6a ratio) rounded up to 1,024; targets = all r-1 keys or 10 keys;
  + 2 KAT x N_T + 2 x 2,048 calibration + 8,692 probe shots.
Output: out/s7_predict.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s7_predict.py
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RS = [11, 13, 17, 19, 23, 29, 31]
W1A_T5 = {1: 63, 2: 64, 3: 72, 4: 57, 5: 55, 6: 55, 7: 57, 8: 72, 9: 64, 10: 63}
W4BE = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval/results.json"
RHO_S_OVER_R = {"K-median": 1046 / 1364, "K-good": 413 / 502}       # W6a rule S / W4 breakeven k=0 rule R (H-direct)
N99_OVER_N90 = 1.33
CAP = 480.0


def J(name):
    return json.load(open(os.path.join(HERE, "out", name)))


def loginterp(x, xs, ys):
    """capped wrapper: values above 1e8 shots are reported as inf (unreachable for any plan)."""
    v, e = _loginterp(x, xs, ys)
    return (math.inf if v > 1e8 else v), e


def _loginterp(x, xs, ys):
    """log-linear interpolation of y(x); extrapolate with the end slopes; inf where y is inf beyond."""
    xs = np.asarray(xs, float)
    ys = np.asarray(ys, float)
    fin = np.isfinite(ys)
    if fin.sum() < 2:
        return math.inf, True
    xf, yf = xs[fin], np.log(ys[fin])
    if x <= xf[-1] and x >= xf[0]:
        return float(np.exp(np.interp(x, xf, yf))), False
    if x < xf[0]:
        s = (yf[1] - yf[0]) / (xf[1] - xf[0])
        return float(np.exp(yf[0] + s * (x - xf[0]))), True
    # beyond the last finite point
    if (~fin).any() and x >= xs[~fin].min():
        return math.inf, True
    s = (yf[-1] - yf[-2]) / (xf[-1] - xf[-2])
    return float(np.exp(yf[-1] + s * (x - xf[-1]))), True


def budget(r, n90, dur_us, n_targets, pess=False):
    if not math.isfinite(n90):
        return dict(N_T=None, seconds=math.inf, fits=False)
    NT = int(math.ceil(N99_OVER_N90 * n90 / 1024.0) * 1024)
    shots_main = (n_targets + 2) * NT + 2 * 2048
    probes = 8692
    if not pess:
        sec = 3 * 2.0 + (shots_main + probes) * (250e-6 + dur_us * 1e-6)
    else:
        n_pubs = n_targets + 2 + 2 + 3
        sec = n_pubs * 5.0 + (shots_main + probes) * (500e-6 + 1.7 * dur_us * 1e-6)
    return dict(N_T=NT, shots=shots_main + probes, seconds=sec, fits=bool(sec <= CAP))


def nt_max(r, dur_us, n_targets, pess=False):
    """largest N_T (multiple of 1024) that fits the cap."""
    if not pess:
        per = 250e-6 + dur_us * 1e-6
        rest = CAP - 6.0 - (2 * 2048 + 8692) * per
    else:
        per = 500e-6 + 1.7 * dur_us * 1e-6
        rest = CAP - (n_targets + 7) * 5.0 - (2 * 2048 + 8692) * per
    return int((rest / per) / (n_targets + 2) // 1024 * 1024)


def main():
    s4 = J("s4_synth.json")["results"]
    s6a = J("s6a_proxy_calib.json")
    s6b = J("s6b_proxy_sweep.json")
    meta = J("s6b_meta.json")
    global alt_rows, m44_rows, extra_rows
    extra_rows = (J("s6e_extra_keys.json") or {}).get("rows", {}) if os.path.exists(os.path.join(HERE, "out", "s6e_extra_keys.json")) else {}
    alt_rows = (J("s6c_stage_alternatives.json") or {}).get("rows", {}) if os.path.exists(os.path.join(HERE, "out", "s6c_stage_alternatives.json")) else {}
    m44_rows = (J("s6d_m44_sweep.json") or {}).get("rows", {}) if os.path.exists(os.path.join(HERE, "out", "s6d_m44_sweep.json")) else {}
    grid = s6b["grid"]
    out = dict(assumptions=[], blocks={}, rows={}, method_A={}, rho4={})
    # ---------------- block costs
    p11 = {x["k"]: x["best_cz"] for x in s4 if x["tag"] == "ref11"}
    rat = [p11[k] / W1A_T5[k] for k in p11]
    rho4 = float(np.mean(rat))
    out["rho4"] = dict(per_k={str(k): p11[k] / W1A_T5[k] for k in p11}, mean=rho4, min=min(rat), max=max(rat),
                       pipeline_r11=p11, w1a_r11={str(k): W1A_T5[k] for k in p11})
    for r in RS:
        tag = "ref11" if r == 11 else f"can{r}"
        xs = [x for x in s4 if x["tag"] == tag and x["layout"] in ("T5", "T6")]
        if r == 11:
            B_opt = float(np.mean(list(W1A_T5.values())))
            B_cons = B_opt
            src = "measured W1a (T5, per-constant best 55-72)"
        else:
            pm = float(np.mean([x["best_cz"] for x in xs]))
            B_cons = pm
            B_opt = pm / rho4
            src = "s4 pipeline (verified) / rho4"
        out["blocks"][str(r)] = dict(L=(r - 1).bit_length(), pipeline_best_by_k={str(x["k"]): x["best_cz"] for x in xs},
                                     pipeline_quartiles_by_k={str(x["k"]): x["lowered_cz_quartiles"] for x in xs},
                                     B_opt=B_opt, B_cons=B_cons, source=src,
                                     B_opt_range=[min(x["best_cz"] for x in xs) / out["rho4"]["max"],
                                                  max(x["best_cz"] for x in xs) / out["rho4"]["min"]] if r != 11 else [55, 72])
    t6b = [x for x in s4 if x["layout"] == "T6b"]
    out["blocks"]["31_T6b_vs_T6"] = dict(T6b=[x["best_cz"] for x in t6b],
                                         T6=[x["best_cz"] for x in s4 if x["tag"] == "can31" and x["k"] == 1 and x["layout"] == "T6"])
    # ---------------- method A curve
    be = json.load(open(W4BE))["breakeven"]["curves"]
    for st in ("K-median", "K-good"):
        pts = [p for p in be[st]["points"] if not p["emulated"]]
        xs = [p["cz_d7"] for p in pts]
        ys = [p["n90_worst"] if p["n90_worst"] is not None else math.inf for p in pts]
        ys = [math.inf if (isinstance(y, str) or y is None) else float(y) for y in ys]
        out["method_A"][st] = dict(cz=xs, n90_ruleR=ys, rho_S_over_R=RHO_S_OVER_R[st])
    # duration scaling: real r=11 H-direct 42.4 us (d=7, K-median) vs proxy at fitted kappa
    cal = [x for x in s6a["rows"] if x["design"] == "H-direct" and x["setting"] == "K-median"]
    dur_ratio = 42.4 / float(np.mean([x["dur_proxy_kfit_us"] for x in cal]))
    out["duration_ratio_real_over_proxy_r11"] = dur_ratio
    # ---------------- r = 11 consistency of the proxy sweep and L-direct correction
    chk = {}
    for st in ("K-median", "K-good"):
        Bs = grid["4"]
        n90s, tot = [], []
        for B in Bs:
            v = s6b["rows"].get(f"11|{st}|{B}")
            n = v["n90_worst"] if v else None
            n90s.append(math.inf if (n is None or not math.isfinite(float(n))) else float(n))
            kk = [q for q in meta if q.startswith(f"11|{st}|{B}|")]
            tot.append(meta[kk[0]]["budget_cz"])
        nH330, _ = loginterp(330.0, tot, n90s)
        nH522, _ = loginterp(522.0, tot, n90s)
        realH = 1046.0 if st == "K-median" else 413.0
        realL = 3370.0 if st == "K-median" else 843.0
        LCORR[st] = realL / nH522
        chk[st] = dict(sweep_N90_at_330=nH330, real_Hdirect_N90=realH, sweep_N90_at_522=nH522,
                       real_Ldirect_N90=realL, Ldirect_correction=LCORR[st])
    out["r11_sweep_consistency"] = chk
    print("r11 consistency", chk)
    # ---------------- per r
    for r in RS:
        L = (r - 1).bit_length()
        m = math.ceil(math.log2(r))
        blk = out["blocks"][str(r)]
        row = dict(L=L, qubits=L + 1, m=m, stages=2 * m, designs={})
        for st in ("K-median", "K-good"):
            Bs = grid[str(L)] if str(L) in grid else grid[L]
            n90s = []
            tot = []
            durs = []
            for B in Bs:
                k = f"{r}|{st}|{B}"
                v = s6b["rows"].get(k)
                n = v["n90_worst"] if v else None
                n90s.append(math.inf if (n is None or (isinstance(n, float) and not math.isfinite(n))) else float(n))
                kk = [kk for kk in meta if kk.startswith(k + "|")]
                tot.append(meta[kk[0]]["budget_cz"] if kk else None)
                durs.append(float(np.mean([meta[q]["dur_us"] for q in kk])) * dur_ratio if kk else None)
            row.setdefault("sweep", {})[st] = dict(B=Bs, n90_worst=n90s, total_budget_cz=tot, duration_us=durs)
            for des in ("H-direct-like", "L-direct-like"):
                for lvl, B in (("opt", blk["B_opt"] * (1.04 if r != 11 else 1.0)), ("cons", blk["B_cons"])):
                    if L == 4:
                        a = [4, 9, 20, 33][:m]
                        totH = sum(a) + m * B
                    else:
                        totH = 4 + 10 + 22 + 45 + 0.75 * B + m * B
                    totL = 2 * m * B
                    if r == 11:
                        totH = 330.0
                        totL = 522.0
                    total = totH if des == "H-direct-like" else totL
                    # method B
                    if des == "H-direct-like":
                        nB, extB = loginterp(B, Bs, n90s)
                    else:
                        tt = [t for t in tot]
                        nB, extB = loginterp(total, tt, n90s)
                        nB = nB * LCORR.get(st, 1.0) if math.isfinite(nB) else nB
                        extB = True
                    if r == 11 and des == "H-direct-like":
                        nB, extB = (1046.0 if st == "K-median" else 413.0), False
                    if r == 11 and des == "L-direct-like":
                        nB, extB = (3370.0 if st == "K-median" else 843.0), False
                    # method A
                    MA = out["method_A"][st]
                    nA_R, extA = loginterp(total, MA["cz"], MA["n90_ruleR"])
                    nA = nA_R * MA["rho_S_over_R"] if math.isfinite(nA_R) else math.inf
                    # duration: interpolate in total budget CZ
                    tf = [(t, d) for t, d in zip(tot, durs) if t is not None]
                    dur = float(np.interp(total, [t for t, _ in tf], [d for _, d in tf])) if tf else 60.0
                    if total > max(t for t, _ in tf):
                        s = (tf[-1][1] - tf[-2][1]) / (tf[-1][0] - tf[-2][0])
                        dur = tf[-1][1] + s * (total - tf[-1][0])
                    if r == 11:
                        dur = 42.7 if des == "H-direct-like" else 62.5
                    ent = dict(B=B, total_cz=total, duration_us=dur, n90_methodB=nB, methodB_extrapolated=extB,
                               n90_methodA=nA, methodA_extrapolated=extA)
                    for nt_name, nt in (("all_keys", r - 1), ("10_keys", min(10, r - 1))):
                        ent[f"budget_B_{nt_name}"] = budget(r, nB, dur, nt)
                        ent[f"budget_B_{nt_name}_pess"] = budget(r, nB, dur, nt, pess=True)
                        ent[f"budget_A_{nt_name}"] = budget(r, nA, dur, nt)
                        ent[f"NTmax_{nt_name}"] = nt_max(r, dur, nt)
                        ent[f"NTmax_{nt_name}_pess"] = nt_max(r, dur, nt, pess=True)
                    row["designs"].setdefault(des, {}).setdefault(st, {})[lvl] = ent
            # break-even block cost for H-direct-like: largest B with N99 <= NTmax(all keys)
            dmid = float(np.nanmean([d for d in durs if d is not None]))
            ntm = nt_max(r, dmid, r - 1)
            Bstar = None
            fine = np.linspace(min(Bs), max(Bs) * 1.5, 400)
            for b in fine:
                n, _ = loginterp(b, Bs, n90s)
                if math.isfinite(n) and N99_OVER_N90 * n <= ntm:
                    Bstar = float(b)
            row.setdefault("breakeven_B_Hlike_allkeys", {})[st] = dict(B_star=Bstar, NTmax=ntm, beyond_grid=(Bstar is not None and Bstar > max(Bs)))
            # ---- (4,4) alternative for L = 5 (s6c + s6d)
            if L == 5:
                pts = {}
                for src in (alt_rows, m44_rows, extra_rows):
                    for kk, v in src.items():
                        if kk.startswith(f"{r}|4,4|{st}|"):
                            if v["B"] in pts:
                                a0 = float(pts[v["B"]]["n90_worst"])
                                a1 = float(v["n90_worst"])
                                if not (a1 > a0 or (a1 != a1)):
                                    continue
                            pts[v["B"]] = dict(v)
                B44 = sorted(pts)
                n44 = [math.inf if not math.isfinite(float(pts[b]["n90_worst"])) else float(pts[b]["n90_worst"]) for b in B44]
                tot44 = [pts[b]["budget_cz"] for b in B44]
                dur44 = [pts[b]["dur_us"] * dur_ratio for b in B44]
                row.setdefault("sweep44", {})[st] = dict(B=B44, n90_worst=n44, total_budget_cz=tot44, duration_us=dur44)
                for lvl, B in ((("opt", blk["B_opt"] * 1.04), ("cons", blk["B_cons"])) if len(B44) >= 2 else ()):
                    total = 4 + 10 + 22 + 45 + 4 * B
                    nB, extB = loginterp(B, B44, n44) if len(B44) >= 2 else (math.nan, True)
                    MA = out["method_A"][st]
                    nA_R, extA = loginterp(total, MA["cz"], MA["n90_ruleR"])
                    nA = nA_R * MA["rho_S_over_R"] if math.isfinite(nA_R) else math.inf
                    dur = float(np.interp(total, tot44, dur44)) if total <= max(tot44) else \
                        dur44[-1] + (dur44[-1] - dur44[-2]) / (tot44[-1] - tot44[-2]) * (total - tot44[-1])
                    ent = dict(B=B, total_cz=total, duration_us=dur, n90_methodB=nB, methodB_extrapolated=extB,
                               n90_methodA=nA, methodA_extrapolated=extA, ma=4, mb=4)
                    for nt_name, nt in (("all_keys", r - 1), ("10_keys", min(10, r - 1))):
                        ent[f"budget_B_{nt_name}"] = budget(r, nB, dur, nt)
                        ent[f"budget_B_{nt_name}_pess"] = budget(r, nB, dur, nt, pess=True)
                        ent[f"budget_A_{nt_name}"] = budget(r, nA, dur, nt)
                        ent[f"NTmax_{nt_name}"] = nt_max(r, dur, nt)
                        ent[f"NTmax_{nt_name}_pess"] = nt_max(r, dur, nt, pess=True)
                    row["designs"].setdefault("H-direct-like-(4,4)", {}).setdefault(st, {})[lvl] = ent
                if len(B44) >= 2:
                    ntm44 = nt_max(r, float(np.mean(dur44)), r - 1)
                    Bs44 = None
                    for b in np.linspace(min(B44), max(B44) * 1.5, 400):
                        n, _ = loginterp(b, B44, n44)
                        if math.isfinite(n) and N99_OVER_N90 * n <= ntm44:
                            Bs44 = float(b)
                    row.setdefault("breakeven_B_Hlike44_allkeys", {})[st] = dict(B_star=Bs44, NTmax=ntm44,
                                                                                beyond_grid=(Bs44 is not None and Bs44 > max(B44)))
        out["rows"][str(r)] = row
    with open(os.path.join(HERE, "out", "s7_predict.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    # print summary
    print("rho4", out["rho4"]["mean"], out["rho4"]["min"], out["rho4"]["max"], "dur ratio", dur_ratio)
    for r in RS:
        row = out["rows"][str(r)]
        b = out["blocks"][str(r)]
        print(f"r={r} L={row['L']} B_opt={b['B_opt']:.0f} B_cons={b['B_cons']:.0f} Bstar={row['breakeven_B_Hlike_allkeys']} Bstar44={row.get('breakeven_B_Hlike44_allkeys')}")
        for des in row["designs"]:
            for st in ("K-median", "K-good"):
                for lvl in ("opt", "cons"):
                    e = row["designs"][des][st][lvl]
                    print(f"   {des:20s} {st:8s} {lvl:4s} CZ={e['total_cz']:.0f} dur={e['duration_us']:.0f} "
                          f"N90B={e['n90_methodB']:.0f}{'*' if e['methodB_extrapolated'] else ''} "
                          f"N90A={e['n90_methodA']:.0f}{'*' if e['methodA_extrapolated'] else ''} "
                          f"fitB(all)={e['budget_B_all_keys']['fits']} {e['budget_B_all_keys']['seconds']:.0f}s "
                          f"fitB(10)={e['budget_B_10_keys']['fits']} pess(10)={e['budget_B_10_keys_pess']['fits']}")


LCORR = {}
alt_rows, m44_rows, extra_rows = {}, {}, {}

if __name__ == "__main__":
    main()
