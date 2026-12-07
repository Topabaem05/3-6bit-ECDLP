"""v41sim.py -- vectorised end-to-end simulator of campaign v4 rev 1 AND the v4.1 protocol draft on the SAME samples.

Simulation only.  Per-shot records in row order from exact laws (i.i.d. rows); PUB by PUB the registered analyst +
referee decision path of rev 1 (w11sim primitives: rule S v3, order guard, canary, KF alarm, KAT verdicts, gate,
strict-replica Job B validity), plus the v4.1 additions:
  * KF-G (kfg_v41) on the KF PUB of Job A (alarm -> gate STOP) and on the KF replica of Job B (alarm -> INVALID);
  * Job B PUB-order randomisation: every simulated campaign draws its own uniformly random submission order of the
    17 Job B PUBs (rev 1: registered order).  The order matters only for slot-dependent noise; the analyst path is
    order-invariant because results are re-ordered by metadata ID before the pinned export (checked in p5_chain.py).
Identity of this vectorised path with the pinned tools + the v4.1 wrappers: p5_chain.py.
Counterfactual Job B (optional): B is drawn for every trial; reported outcomes only use trials whose gate says RUN_B,
so the defence that blocked each raw false certification can be counted.
Returns aggregated / key-ordered arrays only.
"""
from __future__ import annotations

import numpy as np

import v41lib as V

WS, WL, KG = V.WS, V.WL, V.KG


def kfg_cells(cells, num=KG.SPLIT_NUM, den=KG.SPLIT_DEN):
    cells = np.asarray(cells, dtype=np.int64)
    T, N = cells.shape
    m0 = (np.arange(N) % den) < num
    d0 = WS.counts_rows(cells[:, m0])
    d1 = WS.counts_rows(cells[:, ~m0])
    return KG.kfg_log_e(d0, d1)


def _jobs(c):
    return {j["name"]: j for j in c["jobs"]}


def simulate_job(c, job, src, T, rng, rs, slots=None, noisy_slots=None, keep=None):
    """One job, T trials.  slots: (T, n_pubs) slot index of PUB i in trial t (None: registered order).  For
    slot-dependent noise (noisy_slots given) the law of PUB i in trial t depends on whether its slot is noisy."""
    guard = (float(c["order_guard"]["z"]), float(c["order_guard"]["frac"]))
    pats = c["calibration"]["patterns"]
    res = {}
    for i, p in enumerate(job["pubs"]):
        cid, role, n = p["id"], p["role"], int(p["shots"])
        if noisy_slots is None:
            cells = WS.draw_cells(src.law(cid, role, job["name"]), n, T, rng)
        else:
            sl = np.full(T, i) if slots is None else slots[:, i]
            mask = np.isin(sl, list(noisy_slots)) & src.noisy(cid, role, job["name"])
            cells = np.empty((T, n), dtype=np.int16)
            for flag in (False, True):
                idx = np.where(mask == flag)[0]
                if len(idx):
                    cells[idx] = WS.draw_cells(src.law(cid, role, job["name"], noisy=flag), n, len(idx), rng)
        if keep is not None:
            keep[cid] = cells
        pc = WL.pattern_cell(pats[cid]) if role == "cal" else None
        r = dict(role=role, **WS.analyse_pub(rs, cells, role, pc, guard))
        if role == "kf":
            r["kfg_logE"] = kfg_cells(cells)
        res[cid] = r
    return res


def random_slots(T, n, rng):
    """(T, n): slot of PUB i in trial t under a uniformly random submission order (argsort of a random permutation)."""
    perm = np.argsort(rng.random((T, n)), axis=1)           # perm[t, s] = PUB index submitted in slot s
    slots = np.empty_like(perm)
    np.put_along_axis(slots, perm, np.arange(n)[None, :].repeat(T, 0), axis=1)
    return slots


def _b_eval(c, JB, resB, truth, nB, thr):
    vb = WS.job_b_arrays(c, JB, resB, truth, nB)
    kf = [p["id"] for p in JB["pubs"] if p["role"] == "kf"]
    kfgB = np.zeros(nB, bool)
    kfgB_max = -np.inf
    for cid in kf:
        kfgB |= resB[cid]["kfg_logE"] >= thr
        kfgB_max = max(kfgB_max, float(np.max(resB[cid]["kfg_logE"]))) if nB else kfgB_max
    return vb, kfgB, kfgB_max


def run_batch(c, src, T, tag, rs, alpha_kf=KG.ALPHA_KF, counterfactual_B=False, keep=False, slots41_all=None):
    """T campaigns.  Returns dict of per-trial arrays for rev 1 ('v4') and the v4.1 draft ('v41').
    keep: also return the per-shot cells (A; B of the v4.1 data) and the Job B trial index (chain check only).
    slots41_all: (T, 17) slot of each Job B PUB per trial for v4.1 (default: uniformly random per trial)."""
    rng = np.random.default_rng(V.seed_of(tag))
    thr = KG.threshold(alpha_kf)
    J = _jobs(c)
    truth = src.truth
    spec = src.spec or {}
    noisy_slots = spec.get("b_slots")
    cellsA, cellsB = ({}, {}) if keep else (None, None)
    resA = simulate_job(c, J["A"], src, T, rng, rs, keep=cellsA)
    g = WS.gate_arrays(c, J["A"], resA, truth, T)
    kfA = next(p["id"] for p in J["A"]["pubs"] if p["role"] == "kf")
    kfgA = resA[kfA]["kfg_logE"] >= thr
    run_v4 = g["run_b"]
    run_v41 = run_v4 & ~kfgA
    out = dict(T=T, run_b_v4=run_v4, run_b_v41=run_v41, kfgA=kfgA, kfgA_logE=resA[kfA]["kfg_logE"],
               gate=dict(canary=g["canary_fail"], swap=g["swap"], pipe=g["pipe"], kf_frozen=g["kf_alarm"],
                         og=g["order_guard"], kat_not_cert=g["kat_not_certified"],
                         kat_v={k: g["kat_v"][k] for k in g["kat_v"]}))
    nB_pubs = len(J["B"]["pubs"])
    idx = np.arange(T) if counterfactual_B else np.where(run_v4)[0]
    per = {}
    for proto in ("v4", "v41"):
        per[proto] = dict(valid=np.zeros(T, bool), n_ok=np.zeros(T, int), n_false=np.zeros(T, int),
                          kfgB_logE=np.full(T, np.nan),
                          ran=np.zeros(T, bool), kfgB=np.zeros(T, bool), kf_frozenB=np.zeros(T, bool),
                          rep_fail=np.zeros(T, bool), canaryB=np.zeros(T, bool), ogB=np.zeros(T, bool),
                          per_key_ok={d: np.zeros(T, bool) for d in V.KEYS},
                          per_key_false={d: np.zeros(T, bool) for d in V.KEYS})
    kfgB_max = -np.inf
    if len(idx):
        nB = len(idx)
        slots41 = random_slots(nB, nB_pubs, rng) if slots41_all is None else np.asarray(slots41_all)[idx]
        if noisy_slots is None:
            datas = [("both", None)]
        else:
            datas = [("v4", None), ("v41", slots41)]       # registered order for rev 1, random order for v4.1
        for which, slots in datas:
            resB = simulate_job(c, J["B"], src, nB, rng, rs, slots=slots, noisy_slots=noisy_slots,
                                keep=(cellsB if (keep and which in ("both", "v41")) else None))
            vb, kfgB, mx = _b_eval(c, J["B"], resB, truth, nB, thr)
            kfgB_max = max(kfgB_max, mx)
            for proto in (("v4", "v41") if which == "both" else (which,)):
                o = per[proto]
                inv = vb["invalid"] | (kfgB if proto == "v41" else False)
                o["ran"][idx] = True
                o["valid"][idx] = ~inv
                o["n_ok"][idx] = vb["n_ok"]
                o["n_false"][idx] = vb["n_false"]
                o["kfgB"][idx] = kfgB
                kfB = [p["id"] for p in J["B"]["pubs"] if p["role"] == "kf"]
                if kfB:
                    o["kfgB_logE"][idx] = resB[kfB[0]]["kfg_logE"]
                o["kf_frozenB"][idx] = vb["kf_alarm"]
                o["rep_fail"][idx] = vb["replica_wrong"] | vb["replica_not_cert"]
                o["canaryB"][idx] = vb["canary_fail"]
                o["ogB"][idx] = vb["og_nontarget"]
                for d in vb["per_key_ok"]:
                    o["per_key_ok"][d][idx] = vb["per_key_ok"][d]
                    o["per_key_false"][d][idx] = vb["per_key_false"][d]
    for proto, run in (("v4", run_v4), ("v41", run_v41)):
        o = per[proto]
        rep = run & o["ran"] & o["valid"]
        ntg = 10
        outcome = np.full(T, "no-conclusion", dtype=object)
        outcome[rep & (o["n_false"] > 0)] = "failure-false-certification"
        outcome[rep & (o["n_false"] == 0) & (o["n_ok"] == ntg)] = "success"
        outcome[rep & (o["n_false"] == 0) & (o["n_ok"] > 0) & (o["n_ok"] < ntg)] = "partial"
        o["outcome"] = outcome
        o["reported_false"] = np.where(rep, o["n_false"], 0)
        o["raw_false"] = o["n_false"] > 0
        o["invalid_run"] = run & o["ran"] & ~o["valid"]
        o["per_key_ok_reported"] = {d: o["per_key_ok"][d] & rep for d in V.KEYS}
    out.update(per=per, kfgB_max=kfgB_max)
    if keep:
        out.update(cellsA=cellsA, cellsB=cellsB, b_idx=idx, resA=resA)
    return out


def summarize(batches, label):
    T = sum(b["T"] for b in batches)
    cat = lambda f: np.concatenate([f(b) for b in batches])  # noqa: E731
    res = dict(label=label, trials=T)
    for proto in ("v4", "v41"):
        oc = cat(lambda b: b["per"][proto]["outcome"])
        run = cat(lambda b: b[f"run_b_{proto}"])
        succ = int((oc == "success").sum())
        nfr = int(cat(lambda b: b["per"][proto]["reported_false"]).sum())
        fc_c = int((oc == "failure-false-certification").sum())
        inv = int(cat(lambda b: b["per"][proto]["invalid_run"]).sum())
        perkey = [float(cat(lambda b, d=d: b["per"][proto]["per_key_ok_reported"][d]).mean()) for d in V.KEYS]
        res[proto] = dict(n_success=succ, p_success=succ / T, wilson95_success=wilson(succ, T),
                          outcomes={o: int((oc == o).sum()) for o in ("success", "failure-false-certification",
                                                                       "partial", "no-conclusion")},
                          false_cert_campaigns_reported=fc_c, false_cert_tables_reported=nfr,
                          wilson95_false_cert_campaign=wilson(fc_c, T), n_stop_at_A=int((~run).sum()),
                          n_invalid_B=inv, p_cert_correct_by_key_in_key_order=perkey,
                          min_p_cert_correct_key=float(min(perkey)))
    kfgA = cat(lambda b: b["kfgA"])
    res["gate_reasons_A"] = dict(
        canary=int(cat(lambda b: b["gate"]["canary"]).sum()), swap=int(cat(lambda b: b["gate"]["swap"]).sum()),
        pipeline=int(cat(lambda b: b["gate"]["pipe"]).sum()), kf_frozen=int(cat(lambda b: b["gate"]["kf_frozen"]).sum()),
        order_guard=int(cat(lambda b: b["gate"]["og"]).sum()),
        kat_not_certified_only=int(cat(lambda b: b["gate"]["kat_not_cert"]).sum()),
        kf_g_A=int(kfgA.sum()), kf_g_A_only=int((kfgA & cat(lambda b: b["run_b_v4"])).sum()))
    res["kfg_logE_A_max"] = float(cat(lambda b: b["kfgA_logE"]).max())
    res["kfg_logE_A_q"] = [float(x) for x in np.quantile(cat(lambda b: b["kfgA_logE"]), [0.5, 0.99, 0.999])]
    res["kfg_logE_B_max"] = float(max(b["kfgB_max"] for b in batches))
    res["kf_g_B_alarms_in_run_trials"] = int(cat(lambda b: b["per"]["v41"]["kfgB"] & b["run_b_v41"]).sum())
    res["kf_g_threshold"] = KG.threshold()
    return res


def wilson(k, n):
    return V.wilson(k, n)


def defence_breakdown(batches):
    """Counterfactual Job B: which defence blocked each raw false certification (trials with >= 1 false target)."""
    cat = lambda f: np.concatenate([f(b) for b in batches])  # noqa: E731
    out = {}
    for proto in ("v4", "v41"):
        raw = cat(lambda b: b["per"][proto]["raw_false"])
        o = dict(raw_false_trials=int(raw.sum()))
        g = {k: cat(lambda b, k=k: b["gate"][k]) for k in ("canary", "swap", "pipe", "kf_frozen", "og",
                                                            "kat_not_cert")}
        kat_any = g["swap"] | g["pipe"] | g["kat_not_cert"]
        kfgA = cat(lambda b: b["kfgA"])
        o.update(blocked_by_KAT_A=int((raw & kat_any).sum()), blocked_by_KF_frozen_A=int((raw & g["kf_frozen"]).sum()),
                 blocked_by_canary_A=int((raw & g["canary"]).sum()), blocked_by_OG_A=int((raw & g["og"]).sum()),
                 blocked_by_KF_G_A=int((raw & kfgA).sum()) if proto == "v41" else 0,
                 blocked_by_replica_B=int((raw & cat(lambda b: b["per"][proto]["rep_fail"])).sum()),
                 blocked_by_KF_frozen_B=int((raw & cat(lambda b: b["per"][proto]["kf_frozenB"])).sum()),
                 blocked_by_KF_G_B=int((raw & cat(lambda b: b["per"][proto]["kfgB"])).sum()) if proto == "v41" else 0,
                 blocked_by_canary_B=int((raw & cat(lambda b: b["per"][proto]["canaryB"])).sum()),
                 blocked_by_OG_B=int((raw & cat(lambda b: b["per"][proto]["ogB"])).sum()))
        out[proto] = o
    out["kf_g_A_fire_rate"] = float(cat(lambda b: b["kfgA"]).mean())
    out["kf_g_B_fire_rate"] = float(cat(lambda b: b["per"]["v41"]["kfgB"]).mean())
    return out
