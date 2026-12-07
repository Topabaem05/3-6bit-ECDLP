"""xc2_exact.py -- law-level quantities for every scenario from the checker's own laws (out/laws/*.npz):
class (ii) margins with the pinned rule-S v3 statistic, f_eq (log-margin interpolation over the checker's own
baseline x1 .. x2 margins), max wrong-key advantage, KF mutual information, TVD to the producer's law of the same
scenario (comparison only), and the calibration pre-job: EXACT count distributions (direct convolution, no FFT) of
S_leak / S_q0 / S_q1 over 2,048 shots plus a Chernoff bound, and a P1 modal-cell bound.  Also checks the pinned
prejob_v41.report() for the registered report-only kappa value.  Writes out/xc2_exact.json."""
import glob
import hashlib
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = "/Users/topamini/code/양자연구/research/r9_robustness/crosstalk_check"
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import xccamp as CP  # noqa: E402
import xccirc as XC  # noqa: E402
import xcscen as S  # noqa: E402

PROD = "/Users/topamini/code/양자연구/research/r9_robustness/crosstalk/out/laws"
TKEYS = [f"T{d}" for d in range(1, 11)]
BASE_F = [1.0, 1.25, 1.5, 1.75, 2.0]
BASE_N = ["base_Kmedian", "base_x1.25", "base_x1.5", "base_x1.75", "base_x2"]


def load(name):
    z = np.load(os.path.join(HERE, "out", "laws", name + ".npz"))
    return {k: z[k] / z[k].sum() for k in z.files}


def margins(rs, L):
    Ef = np.array([rs.f @ L[k] for k in TKEYS])          # Ef[d-1, j] = E_{Q_d}[f_j]
    out = []
    for d in range(1, 11):
        m = min((Ef[d - 1, d - 1] - Ef[d - 1, j], j + 1) for j in range(10) if j != d - 1)
        jmax = int(np.argmax(Ef[d - 1])) + 1
        adv = None
        if jmax != d:
            adv = max(min(Ef[d - 1, j] - Ef[d - 1, i] for i in range(10) if i != j) for j in range(10) if j != d - 1)
        out.append(dict(key=d, margin=float(m[0]), competitor=m[1], f_max=jmax, wrong_adv=adv))
    return out


def f_eq(mmin, base_m):
    lm = np.log(np.maximum(base_m, 1e-300))
    if mmin <= 0:
        return None
    y = math.log(mmin)
    # log-margin decreasing in f; piecewise-linear interpolation, linear extrapolation outside
    for i in range(len(BASE_F) - 1):
        if lm[i] >= y >= lm[i + 1]:
            return BASE_F[i] + (BASE_F[i + 1] - BASE_F[i]) * (lm[i] - y) / (lm[i] - lm[i + 1])
    if y > lm[0]:
        i = 0
    else:
        i = len(BASE_F) - 2
    return BASE_F[i] + (BASE_F[i + 1] - BASE_F[i]) * (lm[i] - y) / (lm[i] - lm[i + 1])


def mi(P):
    P = P.reshape(16, 16)
    pa, pb = P.sum(1), P.sum(0)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(P > 0, P * np.log(P / np.outer(pa, pb)), 0.0)
    return float(t.sum())


def nshot_pmf(pmf, n):
    """exact pmf of the sum of n i.i.d. copies (direct convolution by repeated squaring)."""
    res = np.array([1.0])
    base = np.asarray(pmf, float)
    while n:
        if n & 1:
            res = np.convolve(res, base)
        n >>= 1
        if n:
            base = np.convolve(base, base)
        res = np.where(res < 1e-300, 0.0, res)
        base = np.where(base < 1e-300, 0.0, base)
    return res


def chernoff_upper(pmf, n, thr):
    """P(sum > thr) <= min_s exp(n log M(s) - s (thr + 1)), integer-valued statistic."""
    vals = np.arange(len(pmf))
    best = 0.0
    for s in np.linspace(0.01, 12, 1200):
        lg = n * math.log(float((pmf * np.exp(s * vals)).sum())) - s * (thr + 1)
        best = min(best, lg)
    return math.exp(best)


def prejob(c, PJ, L):
    blk = c["calibration_prejob"]
    res = {}
    for r, rule in blk["rules"].items():
        h = PJ.STATS[r]()
        P = L[rule["circuit"]]
        pmf = np.bincount(h, weights=P, minlength=int(h.max()) + 1)
        dist = nshot_pmf(pmf, 2048)
        thr = int(rule["count_threshold"])
        res[r] = dict(circuit=rule["circuit"], threshold=thr, expected_count=float(2048 * (pmf * np.arange(len(pmf))).sum()),
                      p_exceed_exact=float(dist[thr + 1:].sum()), chernoff_ub=chernoff_upper(pmf, 2048, thr))
    modal = {}
    for p in blk["pubs"]:
        P = L[p["id"]]
        e = int(p["expected_cell"])
        pe = P[e]
        # P(modal != e) <= sum_o P(N_o >= N_e): Chernoff for the difference of two cells of a multinomial
        ub = 0.0
        for o in range(256):
            if o == e or P[o] <= 0:
                continue
            best = 0.0
            for s in np.linspace(0.01, 8, 400):
                mgf = 1 - pe - P[o] + pe * math.exp(-s) + P[o] * math.exp(s)
                best = min(best, 2048 * math.log(mgf))
            ub += math.exp(best)
        modal[p["id"]] = dict(p_expected_cell=float(pe), ub_modal_mismatch=min(1.0, ub))
    # report-only values (own computation) and the pinned report()
    exp, var = {}, {}
    for cid, pat in (("CALZ", "00000000"), ("CALZXT", "00000000")):
        e = (PJ.BITS ^ np.array([int(ch) for ch in pat])).mean(1)
        exp[cid] = float(L[cid] @ e)
        var[cid] = float(L[cid] @ e ** 2) - exp[cid] ** 2
    ka = exp["CALZXT"] - exp["CALZ"]
    se = math.sqrt((var["CALZ"] + var["CALZXT"]) / 2048)
    ca3, cb0 = PJ.BITS[:, 3] == 1, PJ.BITS[:, 4] == 1
    c_ab = float(L["KF0"][ca3 & cb0].sum() / L["KF0"][ca3].sum())
    return dict(rules=res, modal=modal, kappa_expected=ka, kappa_se_2048=se, kf0_c_ab=c_ab,
                p_dns_ub=float(sum(v["p_exceed_exact"] for v in res.values()) + sum(m["ub_modal_mismatch"]
                                                                                       for m in modal.values())))


def main():
    c, sha = XC.campaign()
    rs, KG = CP.load_rules(c)
    import importlib.util
    pj_path = os.path.join(CP.W13P, "prejob_v41.py")
    assert hashlib.sha256(open(pj_path, "rb").read()).hexdigest() == c["calibration_prejob"]["module_sha256"]
    spec = importlib.util.spec_from_file_location("prejob_v41", pj_path)
    PJ = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(PJ)
    # F5 check: does the pinned report() emit the kappa value?
    cnt = {"CALZ": np.bincount(np.zeros(2048, int), minlength=256), "CALZXT": np.bincount(np.r_[np.zeros(2000, int),
                                                                                              np.full(48, 1)], minlength=256),
           "CALT": np.bincount(np.full(2048, 85), minlength=256)}
    rep = PJ.report(cnt)
    f5 = dict(report_keys=sorted(rep), kappa_key_present=any("minus" in k or "kappa" in k.lower() for k in rep))
    base_L = {n: load(n) for n in BASE_N}
    base_m = np.array([min(r["margin"] for r in margins(rs, base_L[n])) for n in BASE_N])
    names = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(HERE, "out", "laws", "*.npz")))
    out = dict(campaign_sha256=sha, baseline_min_margins=dict(zip(BASE_N, base_m.tolist())), F5_pinned_report=f5,
               scenarios={})
    for n in names:
        sc = S.SC.get(n) or S.EXTRA.get(n)
        if sc is None:
            continue
        L = load(n)
        ms = margins(rs, L)
        mmin = min(r["margin"] for r in ms)
        kmin = min(ms, key=lambda r: r["margin"])
        fb = {1.0: "base_Kmedian", 1.25: "base_x1.25", 1.5: "base_x1.5", 1.75: "base_x1.75", 2.0: "base_x2"}[sc["f"]]
        tv_base = [0.5 * float(np.abs(L[k] - base_L[fb][k]).sum()) for k in TKEYS]
        row = dict(f=sc["f"], min_margin=mmin, argmin_key=kmin["key"], competitor=kmin["competitor"],
                   margins_by_key=[r["margin"] for r in ms], kat_margins={2: ms[1]["margin"], 3: ms[2]["margin"]},
                   class_ii=all(r["f_max"] == r["key"] for r in ms) and mmin > 0,
                   n_wrong_fmax=sum(r["f_max"] != r["key"] for r in ms),
                   max_wrong_adv=max([r["wrong_adv"] for r in ms if r["wrong_adv"] is not None], default=None),
                   f_eq=f_eq(mmin, base_m), mean_tvd_to_base=float(np.mean(tv_base)),
                   kf_mi=mi(L["KF"]), kf_n1_mi=6144 * mi(L["KF"]),
                   cal_tvd_to_base=max(0.5 * float(np.abs(L[k] - base_L[fb][k]).sum()) for k in ("CALA", "CALB", "CALC", "CALD")),
                   prejob=prejob(c, PJ, L))
        pp = os.path.join(PROD, n + ".npz")
        if os.path.exists(pp):
            zb = np.load(pp)
            row["tvd_to_producer_law_max_target"] = max(0.5 * float(np.abs(L[k] - zb["d" + k[1:]] / zb["d" + k[1:]].sum()).sum())
                                                        for k in TKEYS)
            row["tvd_to_producer_law_KF"] = 0.5 * float(np.abs(L["KF"] - zb["KF"] / zb["KF"].sum()).sum())
            row["tvd_to_producer_law_prejob_max"] = max(0.5 * float(np.abs(L[k] - zb[k] / zb[k].sum()).sum())
                                                        for k in ("KF0", "CALZ", "CALT", "CALZXT", "CALA", "CALB", "CALC", "CALD"))
        out["scenarios"][n] = row
        print(f"{n:34s} m={mmin:+.4f} k={kmin['key']} f_eq={row['f_eq'] if row['f_eq'] is None else round(row['f_eq'], 3)}"
              f" cls={row['class_ii']} tvdP={row.get('tvd_to_producer_law_max_target', float('nan')):.1e}"
              f" pDNSub={row['prejob']['p_dns_ub']:.1e}", flush=True)
    with open(os.path.join(HERE, "out", "xc2_exact.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)


if __name__ == "__main__":
    main()
