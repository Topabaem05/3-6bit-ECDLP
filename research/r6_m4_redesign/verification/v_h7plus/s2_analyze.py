"""s2_analyze -- Aer (s1 counts) vs dmsim law: per-config and per-point comparisons, rule S v3 at 20,000 tables.

Job kinds (each writes one JSON under out/s2/, skipped when present -> resumable):
  config  (setting, label): M Aer shots vs the dmsim law -- TVD vs multinomial null (400 draws), chi2, G, chunk
          homogeneity; eta (SPEC section 5 profile MLE) eta_hat (Aer) - eta* (dmsim) with a parametric CI
          (200 multinomial(M) draws from the dmsim law); blind key agreement; campaign N = 8,192:
          P(certify true key) from 20,000 common-random-number tables of each law and from all M // 8192 direct
          Aer tables; KF: P(rule S certification), P(independence reject), P(STOP) and the v4.1 KF-G alarm
          (pinned kfg_v41.py, log E >= ln 1000).
  point   (setting, label, N): P(certify true key) at N with
          (a) resampled/CRN: T = 20,000 tables from the dmsim law and from the Aer empirical law (same uniforms);
              Delta_rs = P(Aer emp) - P(dmsim); shot-noise SD of the Aer empirical law by the delta method
              (influence function g_x = E[ok n_x] / L_x from the dmsim tables, estimation noise subtracted) and the
              second-order finite-M bias b2 = (sum_x E[ok n_x (n_x - 1)] / L_x - N (N - 1) P) / (2 M);
              95 % CI = Delta_rs +- (1.96 sqrt(SD_delta^2 + paired table SE^2) + |b2|)  (by the law of total
              variance the two variance terms add exactly);
          (b) calibration points only (CALIB): R pseudo-Aer laws = multinomial(M, dmsim law) / M with the same uniforms
              (finite-M bias and spread; checks the delta-method SD);
          (c) direct: min(20,000, M // N) non-overlapping tables from a random permutation of the M Aer shots
              (exact i.i.d. N-shot tables of the Aer law) vs the 20,000 dmsim tables: Newcombe 95 % CI, Fisher p;
          the producer rule (w9 rule_s_v3.py, b1f699dd...) is applied side by side to the first 2,000 direct tables.
  (campaign N = 8,192 in the config job uses T_CAMP = 5,000 tables per law.)
Usage: python -I s2_analyze.py T R workers [kinds=config,point] [points_file|-] [settings]
"""
import glob
import importlib.util
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hplib as L  # noqa: E402

H = L.H
S2 = os.path.join(L.OUT, "s2")
N_CAMP = 8192
T_CAMP = 5000      # N = 8,192: P = 1 for every keyed config, P(alarm) ~ 0 for KF
_PROD = None


def producer_rule():
    global _PROD
    if _PROD is None:
        p = os.path.join(L.W9, "rule_s_v3.py")
        assert L.sha256_file(p) == "b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9"
        spec = importlib.util.spec_from_file_location("rule_s_v3_prod", p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _PROD = m.RuleS(design="H-direct/T5/(4,4)")
    return _PROD


def aer_cells(s, lab):
    files = sorted(glob.glob(os.path.join(L.OUT, "aer", s, lab, "c[0-9][0-9][0-9][0-9].npy")))
    chunks = [L.rec_counts_to_cells(np.load(f)) for f in files]
    return np.array(chunks), np.sum(chunks, axis=0)


def jname(*a):
    return "__".join(str(x) for x in a)


# ------------------------------------------------------------------ config job
def job_config(arg):
    s, lab, T = arg
    path = os.path.join(S2, "config", jname(s, lab) + ".json")
    if os.path.exists(path):
        return path
    t0 = time.time()
    d = L.by_label()[lab]
    law = L.dmsim_law(lab, s)
    chunks, C = aer_cells(s, lab)
    M = int(C.sum())
    emp = C / M
    rng = np.random.default_rng(L.seed_of(f"s2cfg|{s}|{lab}"))
    out = dict(setting=s, label=lab, role=d["role"], aer_shots=M, n_chunks=len(chunks))
    # own exact law (h7lib ExactDM on the h7lib schedule = the event list the Aer circuit implements) vs dmsim
    ev, dur = H.schedule(d["ops"], L.SETTINGS[s])
    own = H.rec256_to_cells(H.ExactDM().run(ev, L.SETTINGS[s]))
    out["own_exact_vs_dmsim_max_abs"] = float(np.max(np.abs(own - law)))
    out["duration_us"] = dur * 1e6
    # TVD vs multinomial null, chi2, G, chunk homogeneity
    from scipy.stats import chi2 as C2
    obs = H.tvd(emp, law)
    null = np.array([H.tvd(rng.multinomial(M, law) / M, law) for _ in range(400)])
    m = law > 0
    chi = float((((C - M * law) ** 2)[m] / (M * law[m])).sum())
    with np.errstate(divide="ignore", invalid="ignore"):
        G = 2 * float(np.where(C > 0, C * np.log(C / (M * law)), 0).sum())
    pool = C / M
    E = chunks.sum(1)[:, None] * pool[None]
    mm = pool > 0
    hom = float((((chunks - E) ** 2)[:, mm] / E[:, mm]).sum())
    out["tvd"] = dict(obs=obs, null_mean=float(null.mean()), null_q99=float(np.quantile(null, 0.99)),
                      ratio_to_q99=obs / float(np.quantile(null, 0.99)),
                      p_null=(1 + int((null >= obs).sum())) / (len(null) + 1),
                      chi2=chi, df=int(m.sum() - 1), p_chi2=float(C2.sf(chi, m.sum() - 1)), G=G,
                      p_G=float(C2.sf(G, m.sum() - 1)),
                      chunk_homogeneity_chi2=hom, chunk_homogeneity_df=int((len(chunks) - 1) * (mm.sum() - 1)),
                      chunk_homogeneity_p=float(C2.sf(hom, (len(chunks) - 1) * (mm.sum() - 1))))
    # eta
    eta_s, L_s = H.eta_decode(law)
    eta_h, L_h = H.eta_decode(C)
    if d["key"] is not None:
        k = d["key"]
        ps = np.array([H.eta_decode(rng.multinomial(M, law))[0][k - 1] for _ in range(200)]) - eta_s[k - 1]
        de = float(eta_h[k - 1] - eta_s[k - 1])
        sd = float(ps.std(ddof=1))
        out["eta"] = dict(eta_star=float(eta_s[k - 1]), eta_hat=float(eta_h[k - 1]), d_eta=de,
                          pseudo_mean=float(ps.mean()), pseudo_sd=sd,
                          d_eta_bias_corrected=de - float(ps.mean()),
                          ci95=[de - float(ps.mean()) - 1.96 * sd, de - float(ps.mean()) + 1.96 * sd],
                          z=(de - float(ps.mean())) / sd if sd > 0 else 0.0,
                          blind_key_dmsim_ok=int(np.argmax(L_s)) + 1 == k,
                          blind_key_aer_ok=int(np.argmax(L_h)) + 1 == k)
    else:
        out["eta"] = dict(eta_star_best=float(eta_s.max()), eta_hat_best=float(eta_h.max()),
                          mi_dmsim=float(_mi(law)), mi_aer=float(_mi(emp)),
                          mi_aer_expected_bias=225.0 / (2 * M))
    # campaign N = 8192
    key = d["key"]
    T = T_CAMP
    dec = L.crn_decisions([law, emp], N_CAMP, T, L.seed_of(f"s2camp|{s}|{lab}"), key=key, kfg=(key is None))
    nt = M // N_CAMP
    perm = L.expand_perm(C, np.random.default_rng(L.seed_of(f"s2perm|{s}|{lab}|{N_CAMP}")))
    ddir = L.direct_decisions(perm, N_CAMP, nt, key=key, kfg=(key is None))
    thr_kfg = math.log(1.0 / L.kfg_module().ALPHA_KF) if key is None else None
    camp = dict(T_crn=T, T_direct=nt)
    for tag, r in (("dmsim", dec[0]), ("aer_rs", dec[1]), ("aer_direct", ddir)):
        if key is not None:
            camp[f"P_cert_{tag}"] = float(r["ok"].mean())
            camp[f"false_cert_{tag}"] = int(r["false"].sum())
        else:
            camp[f"P_cert_any_{tag}"] = float((r["cert_key"] != 0).mean())
            camp[f"P_indep_reject_{tag}"] = float(r["indep"].mean())
            camp[f"P_stop_rule_s_{tag}"] = float(((r["cert_key"] != 0) | r["indep"]).mean())
            camp[f"n_kfg_alarm_{tag}"] = int((r["kfg_logE"] >= thr_kfg).sum())
            camp[f"P_kfg_alarm_{tag}"] = float((r["kfg_logE"] >= thr_kfg).mean())
            camp[f"kfg_logE_mean_{tag}"] = float(r["kfg_logE"].mean())
            camp[f"kfg_logE_max_{tag}"] = float(r["kfg_logE"].max())
            camp[f"LI_max_{tag}"] = float(r["LI"].max())
    if key is not None:
        camp["dP_rs"] = camp["P_cert_aer_rs"] - camp["P_cert_dmsim"]
        camp["dP_direct"] = camp["P_cert_aer_direct"] - camp["P_cert_dmsim"]
        kd, ka = int(dec[0]["ok"].sum()), int(ddir["ok"].sum())
        camp["dP_direct_newcombe95"] = list(L.newcombe_diff(ka, nt, kd, T))
    else:
        from scipy.stats import ks_2samp
        camp["ks_kfg_logE_direct_vs_dmsim_p"] = float(ks_2samp(ddir["kfg_logE"], dec[0]["kfg_logE"]).pvalue)
        camp["ks_LI_direct_vs_dmsim_p"] = float(ks_2samp(ddir["LI"], dec[0]["LI"]).pvalue)
        ka, kd = camp["n_kfg_alarm_aer_direct"], camp["n_kfg_alarm_dmsim"]
        camp["dP_kfg_alarm_direct_newcombe95"] = list(L.newcombe_diff(ka, nt, kd, T))
        camp["dP_stop_rule_s_direct_newcombe95"] = list(L.newcombe_diff(
            int(round(camp["P_stop_rule_s_aer_direct"] * nt)), nt, int(round(camp["P_stop_rule_s_dmsim"] * T)), T))
    out["campaign_N8192"] = camp
    out["seconds"] = round(time.time() - t0, 1)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    L.dumpj(out, path)
    return path


def _mi(P):
    P = np.asarray(P, float).reshape(16, 16)
    P = P / P.sum()
    B = np.outer(P.sum(1), P.sum(0))
    m = P > 0
    return float((P[m] * np.log(P[m] / B[m])).sum())


# ------------------------------------------------------------------ point job
# CRN pseudo draws (same uniforms for every pseudo law) are NOT a valid check of the shot-noise SD: conditional on
# the uniforms, P_T(law) is piecewise constant in the law, so their spread underestimates the SD (first K-median run,
# kept in out/s2/point_v1_crn_pseudo/).  The delta-method SD is checked with independent uniforms in s5_check.py.
CALIB = set()
PROD_T = 2000


def job_point(arg):
    s, lab, N, T, R, tag = arg
    path = os.path.join(S2, "point", jname(s, lab, N) + ".json")
    if os.path.exists(path):
        return path
    t0 = time.time()
    d = L.by_label()[lab]
    key = d["key"]
    law = L.dmsim_law(lab, s)
    _, C = aer_cells(s, lab)
    M = int(C.sum())
    emp = C / M
    calib = (s, lab, N) in CALIB
    Rr = R if calib else 0
    rng = np.random.default_rng(L.seed_of(f"s2pseudo|{s}|{lab}|{N}"))
    pseudo = [rng.multinomial(M, law) / M for _ in range(Rr)]
    dec = L.crn_decisions([law, emp] + pseudo, N, T, L.seed_of(f"s2crn|{s}|{lab}|{N}"), key=key, infl=True)
    okL, okE = dec[0]["ok"], dec[1]["ok"]
    PL, PE = float(okL.mean()), float(okE.mean())
    sd_delta, vraw, vnoise = L.delta_sd(law, dec[0]["infl_A"], dec[0]["infl_B"], T, M, N, PL)
    bias2 = L.delta_bias2(law, dec[0]["infl_A"], dec[0]["infl_B"], T, M, N, PL)
    se_tab = L.paired_se(okE, okL)
    from scipy.stats import fisher_exact, norm
    se_tot = math.sqrt(sd_delta ** 2 + se_tab ** 2)
    drs = PE - PL
    ab = abs(bias2)
    rs = dict(P_aer=PE, dP=drs, paired_table_se=se_tab, discordant_tables=int((okE != okL).sum()),
              shot_sd_delta=sd_delta, delta_var_raw=vraw, delta_var_noise=vnoise, se_total=se_tot,
              finite_M_bias_2nd_order=bias2,
              ci95=[drs - 1.96 * se_tot - ab, drs + 1.96 * se_tot + ab],
              z_vs_null=drs / se_tot if se_tot > 0 else 0.0,
              p_vs_null=float(2 * norm.sf(abs(drs) / se_tot)) if se_tot > 0 else 1.0)
    if calib:
        dps = np.array([float(x["ok"].mean()) - PL for x in dec[2:]])
        rs.update(pseudo_R=Rr, pseudo_dP=dps.tolist(), pseudo_bias=float(dps.mean()),
                  pseudo_sd=float(dps.std(ddof=1)),
                  pseudo_paired_se=[L.paired_se(x["ok"], okL) for x in dec[2:]])
    out = dict(setting=s, label=lab, role=d["role"], N=N, set=tag, aer_shots=M, T=T, calibration_point=calib,
               P_dmsim=PL, P_dmsim_wilson95=list(L.wilson(int(okL.sum()), T)), resampled=rs,
               false_cert=dict(dmsim=int(dec[0]["false"].sum()), aer_rs=int(dec[1]["false"].sum()),
                               pseudo=int(sum(x["false"].sum() for x in dec[2:]))))
    # direct tables
    nt = min(T, M // N)
    perm = L.expand_perm(C, np.random.default_rng(L.seed_of(f"s2perm|{s}|{lab}|{N}")))
    dd = L.direct_decisions(perm, N, nt, key=key)
    ka, kd = int(dd["ok"].sum()), int(okL.sum())
    lo, hi = L.newcombe_diff(ka, nt, kd, T)
    # producer rule side by side on the first PROD_T direct tables
    X = perm[: min(nt, PROD_T) * N].reshape(-1, N)
    full, d0, d1 = L.rule().counts_from_cells_batch(X)
    pk = producer_rule().decide_batch(full, d0, d1)["cert_key"]
    mism = int((pk != dd["cert_key"][: len(pk)]).sum())
    out["direct"] = dict(T=nt, P_aer=ka / nt, wilson95=list(L.wilson(ka, nt)), dP=ka / nt - PL, newcombe95=[lo, hi],
                         fisher_p=float(fisher_exact([[ka, nt - ka], [kd, T - kd]])[1]),
                         false_cert=int(dd["false"].sum()), producer_rule_tables=len(pk),
                         producer_rule_mismatch=mism)
    out["seconds"] = round(time.time() - t0, 1)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    L.dumpj(out, path)
    return path


def run(job):
    kind, arg = job
    t = time.time()
    p = job_config(arg) if kind == "config" else job_point(arg)
    return kind, arg[:3], p, round(time.time() - t, 1)


def main():
    T, R, nw = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    kinds = sys.argv[4].split(",") if len(sys.argv) > 4 else ["config", "point"]
    pts_file = sys.argv[5] if len(sys.argv) > 5 and sys.argv[5] != "-" else os.path.join(L.OUT, "points.json")
    sets = sys.argv[6].split(",") if len(sys.argv) > 6 else L.H7_SETTINGS
    jobs = []
    if "config" in kinds:
        jobs += [("config", (s, lab, T)) for s, lab in L.config_list() if s in sets]
    if "point" in kinds:
        pts = json.load(open(pts_file))["points"]
        jobs += [("point", (p["setting"], p["label"], int(p["N"]), T, R, p["set"])) for p in pts
                 if p["setting"] in sets]
    L.delivered()
    t0 = time.time()
    with Pool(nw) as pool:
        for kind, a, p, dt in pool.imap_unordered(run, jobs):
            print(kind, a, f"{dt}s", f"total {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
