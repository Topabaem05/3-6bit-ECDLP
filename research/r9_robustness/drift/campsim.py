"""campsim.py -- vectorised campaign-v4.1 simulator with per-row (drifting) laws.  Simulation only.

A Scenario gives
  grid      : increasing severity values s_0 < s_1 < ... (one law set per value; laws of all 15 circuits)
  laws      : list of {circuit: law(256)} for the grid values
  sev(job, pub, tau, rows, P) -> (T, n) severity of every row (linear interpolation between grid laws = an exact
              mixture of two grid laws for that row);  tau = normalised job time of every row, rows = BitArray row
              index t, P = per-trial random parameters drawn by trial_params(rng, T)
  mode      : 'seq' (PUBs one after another; Job B order uniformly random per campaign, as v4.1) or 'inter'
              (shot-major interleaving; tau = t / n for every PUB).  Both are assumptions (API_FACTS has no statement).
Decision logic (registered campaign_v4_1.json):
  per table   rule S v3 (frozen, vectorised decide_batch), own order guard blocks the table's certification;
              CAL: canary (modal cell == pattern cell) and order guard;  KF: rule-S certification, independence
              reject, order guard (KF alarm) and KF-G (kfg_v41).
  Job A gate  RUN_B iff no canary failure, no SWAP / PIPELINE, no KF alarm, no order-guard flag in Job A, both KATs
              PASS (certify their own key), no KF-G alarm.
  Job B       INVALID on canary failure, replica KAT wrong or not certified, KF replica alarm, order-guard flag of a
              non-target PUB, KF-G alarm on the KF replica.
  Reported    target certifications of a RUN_B campaign whose Job B is valid.
Job B is simulated for EVERY campaign (counterfactual), so raw rule-S false certifications and the defence that
blocked them can be counted.  Exact Markov quantities (non-adaptive rows): for every target d and wrong key j,
E[E^{jd}_N | trial] = sum_l w_l prod_t (1 + theta_l mu_t^{jd}) with mu_t the per-row mean of Y_jd; the per-key
Markov bound of the scenario is b'_d = alpha1 * sum_{j != d} mean_trials E[E^{jd}_N | trial]  (<= 9e-7 iff the
scenario keeps the pair tests' Markov guarantee).
"""
from __future__ import annotations

import math
import time

import numpy as np

import driftlib as D

THR_KFG = math.log(1e3)


class Scenario:
    def __init__(self, name, grid, laws, sev, mode="seq", trial_params=None, desc="", markov=True):
        self.name, self.grid, self.laws, self.sev, self.mode = name, list(map(float, grid)), laws, sev, mode
        self.trial_params = trial_params or (lambda rng, T: {})
        self.desc = desc
        self.markov = markov
        self.cdf = {c: D.cdfs([L[c] for L in laws]) for c in D.CIRC_ORDER}
        rs = D.rule()
        # mu_k[d][j] (grid k) for targets: mean of Y_{j d} under the grid law of circuit d<d>
        self.mu = {}
        for d in D.KEYS:
            M = np.array([D.mu_matrix(L[f"d{d}"]) for L in laws])         # (K, 10, 10)
            self.mu[d] = M[:, :, d - 1]                                   # (K, 10): mu of pair (j, d) per j
        self.margins = [D.margins_all(L) for L in laws]
        self.min_margin_grid = min(m[d][0] for m in self.margins for d in D.KEYS)
        self.rs = rs


def _offsets(sizes, slots):
    """slots (T, n): slot of PUB i -> offsets (T, n) of PUB i in a sequential job."""
    perm = np.argsort(slots, axis=1)
    cs = np.cumsum(sizes[perm], axis=1) - sizes[perm]
    off = np.empty_like(cs)
    np.put_along_axis(off, perm, cs, axis=1)
    return off


def random_slots(T, n, rng):
    perm = np.argsort(rng.random((T, n)), axis=1)
    slots = np.empty_like(perm)
    np.put_along_axis(slots, perm, np.arange(n)[None, :].repeat(T, 0), axis=1)
    return slots


def _markov_target(sc, d, k0, w, M):
    """log E[E^{jd}_N | trial] for the first M trials: array (M, 10) (j = d entry = -inf)."""
    rs = sc.rs
    mu = sc.mu[d]                                       # (K, 10)
    out = np.full((M, 10), -np.inf)
    for t in range(M):
        kk, ww = k0[t], w[t]
        m = (1 - ww)[:, None] * mu[kk] + ww[:, None] * mu[np.minimum(kk + 1, len(sc.grid) - 1)]   # (n, 10)
        for j in range(10):
            if j == d - 1:
                continue
            s = np.log1p(rs.theta[:, None] * m[None, :, j]).sum(1) + rs.logw
            mx = s.max()
            out[t, j] = mx + math.log(np.exp(s - mx).sum())
    return out


def simulate_job(sc, job, which, T, rng, P, slots=None, markov_M=0):
    sizes = np.array([n for *_, n in job])
    tot = float(sizes.sum())
    if sc.mode == "seq":
        if slots is None:
            slots = np.tile(np.arange(len(job)), (T, 1))
        off = _offsets(sizes, slots)
    res, mk = {}, {}
    for i, (nm, circ, role, n) in enumerate(job):
        rows = np.arange(n)
        if sc.mode == "seq":
            tau = (off[:, i][:, None] + rows[None, :]) / tot
        else:
            tau = np.broadcast_to(rows[None, :] / float(n), (T, n))
        s = np.asarray(sc.sev(which, nm, tau, rows, P), float)
        s = np.broadcast_to(s, (T, n))
        k0, w = D.sev_to_kw(s, sc.grid)
        k0 = np.broadcast_to(k0, (T, n))
        w = np.broadcast_to(w, (T, n))
        cells = D.draw_rows(sc.cdf[circ], k0, w, T, rng)
        pc = D.pattern_cell(circ) if role == "cal" else None
        res[nm] = D.analyse_tables(cells, role, pc, sc.rs)
        if role == "target" and markov_M > 0 and sc.markov:
            d = int(circ[1:])
            mk[d] = _markov_target(sc, d, k0, w, min(markov_M, T))
    return res, mk


def gate_A(resA):
    T = len(resA["kat2"]["og"])
    canary = np.zeros(T, bool)
    og = np.zeros(T, bool)
    for nm, r in resA.items():
        og |= r["og"]
        if "canary_ok" in r:
            canary |= ~r["canary_ok"]
    v = {}
    for k in D.KAT_KEYS:
        key = resA[f"kat{k}"]["key"]
        v[k] = dict(pass_=key == k, swap=key == D.inv_mod(k), pipe=(key != 0) & (key != k) & (key != D.inv_mod(k)),
                    notcert=key == 0)
    swap = v[2]["swap"] | v[3]["swap"]
    pipe = v[2]["pipe"] | v[3]["pipe"]
    both_pass = v[2]["pass_"] & v[3]["pass_"]
    kf = resA["KF"]
    kf_alarm = kf["cert_s"] | kf["indep"] | kf["og"]
    kfg = kf["kfg"] >= THR_KFG
    run_b = ~canary & ~swap & ~pipe & ~kf_alarm & ~og & both_pass & ~kfg
    return dict(run_b=run_b, canary=canary, og=og, swap=swap, pipe=pipe, kat_not_pass=~both_pass, kf_alarm=kf_alarm,
                kfg=kfg, kfg_logE=kf["kfg"], og_by_pub={nm: r["og"] for nm, r in resA.items()})


def validity_B(resB):
    T = len(resB["KFr"]["og"])
    canary = np.zeros(T, bool)
    og_nt = np.zeros(T, bool)
    for nm, r in resB.items():
        if "canary_ok" in r:
            canary |= ~r["canary_ok"]
        if not nm.startswith("t"):
            og_nt |= r["og"]
    rep_wrong = np.zeros(T, bool)
    rep_nc = np.zeros(T, bool)
    for k in D.KAT_KEYS:
        key = resB[f"rkat{k}"]["key"]
        rep_wrong |= (key != 0) & (key != k)
        rep_nc |= key == 0
    kf = resB["KFr"]
    kf_alarm = kf["cert_s"] | kf["indep"] | kf["og"]
    kfg = kf["kfg"] >= THR_KFG
    invalid = canary | rep_wrong | rep_nc | kf_alarm | og_nt | kfg
    return dict(invalid=invalid, canary=canary, rep_wrong=rep_wrong, rep_nc=rep_nc, kf_alarm=kf_alarm, og_nt=og_nt,
                kfg=kfg, kfg_logE=kf["kfg"])


def run(sc, T, seed_tag, chunk=250, markov_M=0, keep_tables=False):
    """T campaigns of scenario sc (Job B counterfactual for every campaign).  Returns an aggregate dict."""
    t0 = time.time()
    rng = np.random.default_rng(D.seed_of(seed_tag))
    agg = None
    mk_all = {d: [] for d in D.KEYS}
    for c0 in range(0, T, chunk):
        Tc = min(chunk, T - c0)
        P = sc.trial_params(rng, Tc)
        resA, _ = simulate_job(sc, D.JOB_A, "A", Tc, rng, P)
        slots = random_slots(Tc, len(D.JOB_B), rng)
        resB, mk = simulate_job(sc, D.JOB_B, "B", Tc, rng, P, slots=slots,
                                markov_M=max(0, markov_M - c0) if markov_M else 0)
        for d, v in mk.items():
            mk_all[d].append(v)
        g = gate_A(resA)
        vb = validity_B(resB)
        part = _per_campaign(g, vb, resB, resA)
        agg = part if agg is None else {k: np.concatenate([agg[k], part[k]]) for k in agg}
    out = summarise(agg)
    out.update(name=sc.name, desc=sc.desc, mode=sc.mode, trials=T, seconds=time.time() - t0,
               min_margin_over_grid=sc.min_margin_grid, grid=sc.grid)
    if markov_M and sc.markov:
        out["markov"] = markov_summary(mk_all)
    return out


def _per_campaign(g, vb, resB, resA):
    T = len(g["run_b"])
    n_ok = np.zeros(T, int)
    n_false = np.zeros(T, int)
    n_false_s = np.zeros(T, int)
    n_false_og_blocked = np.zeros(T, int)
    tg_og = np.zeros(T, int)
    per_key_ok = np.zeros((T, 10), bool)
    per_key_false = np.zeros((T, 10), bool)
    per_key_false_s = np.zeros((T, 10), bool)
    best_wrong_pair = np.full(T, -np.inf)
    keys = np.stack([resB[f"t{d}"]["key"] for d in D.KEYS], axis=1)          # (T, 10) reported key per target
    dup = np.zeros_like(keys, dtype=bool)
    for k in D.KEYS:
        hit = keys == k
        dup |= hit & (hit.sum(1, keepdims=True) >= 2)
    for d in D.KEYS:
        r = resB[f"t{d}"]
        ok = r["key"] == d
        fa = (r["key"] != 0) & (r["key"] != d)
        fs = (r["key_s"] != 0) & (r["key_s"] != d)
        n_ok += ok
        n_false += fa
        n_false_s += fs
        n_false_og_blocked += fs & r["og"]
        tg_og += r["og"]
        per_key_ok[:, d - 1] = ok
        per_key_false[:, d - 1] = fa
        per_key_false_s[:, d - 1] = fs
        pm = r["pair_min"].copy()
        pm[:, d - 1] = -np.inf
        best_wrong_pair = np.maximum(best_wrong_pair, pm.max(1))
    rep = g["run_b"] & ~vb["invalid"]
    n_false_v42 = (per_key_false & ~dup).sum(1)
    n_ok_v42 = (per_key_ok & ~dup).sum(1)
    return dict(n_false_v42=n_false_v42, n_ok_v42=n_ok_v42, n_dup=dup.any(1),run_b=g["run_b"], A_canary=g["canary"], A_og=g["og"], A_swap=g["swap"], A_pipe=g["pipe"],
                A_kat_not_pass=g["kat_not_pass"], A_kf_alarm=g["kf_alarm"], A_kfg=g["kfg"], A_kfg_logE=g["kfg_logE"],
                B_invalid=vb["invalid"], B_canary=vb["canary"], B_rep_wrong=vb["rep_wrong"], B_rep_nc=vb["rep_nc"],
                B_kf_alarm=vb["kf_alarm"], B_og_nt=vb["og_nt"], B_kfg=vb["kfg"], B_kfg_logE=vb["kfg_logE"],
                reported=rep, n_ok=n_ok, n_false=n_false, n_false_s=n_false_s, n_false_og_blocked=n_false_og_blocked,
                tg_og=tg_og, per_key_ok=per_key_ok, per_key_false=per_key_false, per_key_false_s=per_key_false_s,
                best_wrong_pair=best_wrong_pair,
                A_og_kf=resA["KF"]["og"], B_og_kf=resB["KFr"]["og"])


def summarise(a):
    T = len(a["run_b"])
    rep = a["reported"]
    succ = rep & (a["n_ok"] == 10) & (a["n_false"] == 0)
    fc_rep = rep & (a["n_false"] > 0)
    raw = a["n_false_s"] > 0
    blocked = dict(
        raw_false_campaigns=int(raw.sum()),
        raw_false_tables=int(a["n_false_s"].sum()),
        blocked_by_target_own_OG=int(a["n_false_og_blocked"].sum()),
        blocked_by_gate_A=int((raw & ~a["run_b"]).sum()),
        blocked_by_B_invalid=int((raw & a["run_b"] & a["B_invalid"]).sum()),
        reaching_report=int((raw & rep).sum()),
        among_raw_B_canary=int((raw & a["B_canary"]).sum()), among_raw_B_rep_wrong=int((raw & a["B_rep_wrong"]).sum()),
        among_raw_B_rep_nc=int((raw & a["B_rep_nc"]).sum()), among_raw_B_kf_alarm=int((raw & a["B_kf_alarm"]).sum()),
        among_raw_B_og_nt=int((raw & a["B_og_nt"]).sum()), among_raw_B_kfg=int((raw & a["B_kfg"]).sum()))
    nrep_tab = int(rep.sum()) * 10
    out = dict(
        n_run_b=int(a["run_b"].sum()), p_run_b=float(a["run_b"].mean()),
        stop_reasons_A=dict(canary=int(a["A_canary"].sum()), order_guard=int(a["A_og"].sum()),
                            swap=int(a["A_swap"].sum()), pipeline=int(a["A_pipe"].sum()),
                            kat_not_pass=int(a["A_kat_not_pass"].sum()), kf_alarm=int(a["A_kf_alarm"].sum()),
                            kf_g=int(a["A_kfg"].sum()), kf_order_guard=int(a["A_og_kf"].sum())),
        invalid_reasons_B_all_trials=dict(invalid=int(a["B_invalid"].sum()), canary=int(a["B_canary"].sum()),
                                          replica_wrong=int(a["B_rep_wrong"].sum()),
                                          replica_not_cert=int(a["B_rep_nc"].sum()),
                                          kf_alarm=int(a["B_kf_alarm"].sum()), og_nontarget=int(a["B_og_nt"].sum()),
                                          kf_g=int(a["B_kfg"].sum()), kf_order_guard=int(a["B_og_kf"].sum())),
        n_reported=int(rep.sum()), n_success=int(succ.sum()), p_success=float(succ.mean()),
        wilson95_success=D.wilson(int(succ.sum()), T),
        false_cert_campaigns_reported=int(fc_rep.sum()), false_cert_tables_reported=int((a["n_false"] * rep).sum()),
        reported_target_tables=nrep_tab,
        upper95_reported_false_per_reported_table=D.upper95_zero(nrep_tab) if (a["n_false"] * rep).sum() == 0 else None,
        false_tables_rule_S_raw=int(a["n_false_s"].sum()), raw_target_tables=T * 10,
        upper95_raw_false_per_table=D.upper95_zero(T * 10) if a["n_false_s"].sum() == 0 else None,
        p_raw_false_per_table=float(a["n_false_s"].sum() / (T * 10)),
        raw_false_by_key=a["per_key_false_s"].sum(0).tolist(),
        target_og_flags=int(a["tg_og"].sum()),
        p_cert_correct_by_key_all_B=a["per_key_ok"].mean(0).tolist(),
        p_cert_correct_by_key_reported=(a["per_key_ok"] & rep[:, None]).mean(0).tolist(),
        max_best_wrong_key_min_pair_logE=float(a["best_wrong_pair"].max()),
        kfg_logE_A_max=float(a["A_kfg_logE"].max()), kfg_logE_B_max=float(a["B_kfg_logE"].max()),
        kfg_logE_A_q=[float(x) for x in np.quantile(a["A_kfg_logE"], [0.5, 0.99])],
        kfg_logE_B_q=[float(x) for x in np.quantile(a["B_kfg_logE"], [0.5, 0.99])],
        defence=blocked,
        v42_duplicate_key_block=dict(
            false_cert_tables_reported=int((a["n_false_v42"] * rep).sum()),
            false_cert_campaigns_reported=int((rep & (a["n_false_v42"] > 0)).sum()),
            campaigns_with_duplicate_key=int((rep & a["n_dup"]).sum()),
            n_success=int((rep & (a["n_ok_v42"] == 10) & (a["n_false_v42"] == 0)).sum()),
            note="v4.1 decisions + v4.2 rule (a): a key certified by two or more targets is certified for none"))
    return out


def markov_summary(mk_all, alpha1=1e-7):
    out = {}
    worst = 0.0
    for d, lst in mk_all.items():
        if not lst:
            continue
        L = np.concatenate(lst, axis=0)                     # (M, 10) log E[E^{jd} | trial]
        L[:, d - 1] = 0.0                                   # placeholder for j = d (excluded below)
        mx = L.max(0)
        mean_e = np.exp(mx) * np.exp(L - mx).mean(0)         # mean over trials of E[E^{jd} | trial]
        mean_e[d - 1] = 0.0
        b = alpha1 * float(mean_e.sum())
        out[d] = dict(log_mean_E_by_j=[float(np.log(x)) if x > 0 else None for x in mean_e],
                      max_log_E_trial=float(np.delete(L, d - 1, axis=1).max()),
                      markov_bound_per_key=b, trials=int(L.shape[0]))
        worst = max(worst, b)
    return dict(by_key=out, worst_markov_bound_per_key=worst, reference_9_alpha1=9 * alpha1,
                bound_kept=bool(worst <= 9 * alpha1 * (1 + 1e-9)))
