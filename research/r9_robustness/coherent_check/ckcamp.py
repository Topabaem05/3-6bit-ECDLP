"""ckcamp.py -- checker's own campaign v4.1 driver (simulation only).

Uses ONLY the pinned decision primitives (rule S v3 via w11lib.rule(): sha256-checked; KF-G kfg_v41.kfg_log_e)
and implements everything else itself from campaign_v4_1.json text:
  * per-shot draws from exact laws (own sampler, own seeds), registered index split (t mod 8) < 2 -> D0
  * own order guard (A > E + z sqrt(E + 1) + frac N on x, u, v), own canary (modal cell == pattern cell)
  * gate (Job A): STOP on canary failure, SWAP_ALARM / PIPELINE_ERROR, KF alarm (rule-S certification, independence
    reject or KF order guard), any order-guard flag in Job A, KF-G alarm; RUN_B iff no STOP and both KATs PASS
  * Job B validity (strict replica): INVALID on canary failure, replica wrong key, replica not certified, KF replica
    alarm, order-guard flag on a non-target PUB, KF-G alarm on the KF replica
  * targets: certified key = rule-S certification and no order-guard flag on that PUB; correct iff = d
Counterfactual Job B is drawn for EVERY campaign (so stopped campaigns still show what B would have certified);
reported quantities use only RUN_B & valid campaigns.  Labels are my own (T1..T10, KAT2, KAT3, KF, CALA..CALD);
no file ID is used.
Also returns the product-form estimate: all PUB tables are independent, so
  P(success) = prod_A p(pass) * prod_B nontarget p(pass) * prod_d p(T_d certified correct)
with every factor estimated from the same per-table samples.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cklib as K  # noqa: E402

sys.path.insert(0, os.path.join(K.R6, "w11_campaign_v4"))
sys.path.insert(0, os.path.join(K.R6, "w13_campaign_v4_1", "protocol"))
import w11lib as WL  # noqa: E402  (only .rule(): pinned rule S v3 loader with sha256 check)
import kfg_v41 as KG  # noqa: E402

CAMP_PATH = os.path.join(K.R6, "w13_campaign_v4_1", "campaign_v4_1.json")
CAMP_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
_X = {}


def ctx():
    if not _X:
        raw = open(CAMP_PATH, "rb").read()
        if hashlib.sha256(raw).hexdigest() != CAMP_SHA:
            raise RuntimeError("campaign v4.1 sha256 mismatch")
        c = json.loads(raw)
        _, rs = WL.rule()
        pats = c["calibration"]["patterns"]
        pc = {k: 16 * sum(int(v[i]) << i for i in range(4)) + sum(int(v[4 + i]) << i for i in range(4))
              for k, v in pats.items()}
        _X.update(c=c, rs=rs, z=float(c["order_guard"]["z"]), frac=float(c["order_guard"]["frac"]), pc=pc,
                  thr_kfg=float(c["kf_g"]["threshold_log_E"]), pre=c["calibration_prejob"])
        assert abs(_X["thr_kfg"] - KG.threshold()) < 1e-12
        # shots from the registration (my labels <- roles; KAT / target IDs are not used)
        sh = {}
        for j in c["jobs"]:
            for p in j["pubs"]:
                r = p["role"]
                key = (j["name"], r if r != "cal" else p["id"])
                sh.setdefault(key, set()).add(int(p["shots"]))
        _X["shots"] = {k: v.pop() for k, v in sh.items()}
    return _X


def draw(P, n, T, rng):
    cdf = np.cumsum(np.asarray(P, float))
    cdf = cdf / cdf[-1]
    return np.minimum(np.searchsorted(cdf, rng.random((T, n)), side="right"), 255).astype(np.int64)


def counts(cells, nc=256):
    T = cells.shape[0]
    return np.bincount((np.arange(T)[:, None] * nc + cells).ravel(), minlength=T * nc).reshape(T, nc)


def og_flag(cells, z, frac):
    T, N = cells.shape
    fl = np.zeros(T, bool)
    for arr, nc in ((cells, 256), (cells >> 4, 16), (cells & 15, 16)):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1)
        c = counts(arr, nc).astype(float)
        E = (c * (c - 1)).sum(1) / N
        fl |= A > E + z * np.sqrt(E + 1.0) + frac * N
    return fl


def table(P, n, T, rng, fast):
    """fast=False: per-shot rows (cells).  fast=True: i.i.d. rows -> the index-split D0 / D1 counts are independent
    multinomials (n0 = rows with t mod 8 < 2); the order guard is then not evaluated (returns og = False)."""
    if not fast:
        return draw(P, n, T, rng)
    Pn = np.clip(np.asarray(P, float), 0, None)
    Pn = Pn / Pn.sum()
    n0 = sum(1 for t in range(n) if t % 8 < 2)
    return ("counts", rng.multinomial(n0, Pn, size=T), rng.multinomial(n - n0, Pn, size=T))


def analyse(cells, kind, X, pattern=None):
    if isinstance(cells, tuple):
        _, d0, d1 = cells
        T = d0.shape[0]
        og = np.zeros(T, bool)
        full = d0 + d1
    else:
        T, N = cells.shape
        og = og_flag(cells, X["z"], X["frac"])
        full = counts(cells)
        m0 = (np.arange(N) % 8) < 2
        d0 = counts(cells[:, m0]) if kind != "cal" else None
    if kind == "cal":
        return dict(og=og, canary=(np.argmax(full, 1) == pattern))
    r = X["rs"].decide_batch(full, d0, full - d0, return_pairs=False)
    cs = r["certified"].astype(bool)
    out = dict(og=og, cert_s=cs, indep=r["indep_reject"].astype(bool), d_hat=r["d_hat"].astype(int),
               cert=np.where(cs & ~og, r["d_hat"], 0).astype(int), log_EI=r["log_EI"],
               n_pass=r["n_pass"].astype(int))
    if kind == "kf":
        out["kfg"] = KG.kfg_log_e(d0, full - d0)
    return out


def run_campaigns(laws, T, tag, chunk=500, fast=False):
    """laws: dict my-label -> 256 law.  Returns aggregated dict (key order only)."""
    X = ctx()
    sh = X["shots"]
    rng = np.random.default_rng(int(hashlib.sha256((("ckf|" if fast else "ck|") + tag).encode()).hexdigest()[:15], 16))
    cols = {}

    def put(k, v):
        cols.setdefault(k, []).append(np.asarray(v))
    for i0 in range(0, T, chunk):
        t = min(chunk, T - i0)
        # ---------------- Job A
        stopA = dict(canary=np.zeros(t, bool), swap=np.zeros(t, bool), pipe=np.zeros(t, bool),
                     kf=np.zeros(t, bool), og=np.zeros(t, bool), kfg=np.zeros(t, bool))
        allpass = np.ones(t, bool)
        passA = {}
        for k in (2, 3):
            r = analyse(table(laws[f"KAT{k}"], sh[("A", "kat")], t, rng, fast), "kat", X)
            kinv = pow(k, -1, 11)
            ck = r["cert"]
            stopA["swap"] |= (ck == kinv) & (ck != k)
            stopA["pipe"] |= (ck != 0) & (ck != k) & (ck != kinv)
            stopA["og"] |= r["og"]
            allpass &= ck == k
            passA[f"KAT{k}"] = ck == k
        r = analyse(table(laws["KF"], sh[("A", "kf")], t, rng, fast), "kf", X)
        stopA["kf"] |= r["cert_s"] | r["indep"] | r["og"]
        stopA["og"] |= r["og"]
        stopA["kfg"] |= r["kfg"] >= X["thr_kfg"]
        put("kfgA_logE", r["kfg"])
        passA["KF"] = ~(r["cert_s"] | r["indep"] | r["og"] | (r["kfg"] >= X["thr_kfg"]))
        for cal in ("CALA", "CALB", "CALC", "CALD"):
            r = analyse(table(laws[cal], sh[("A", cal)], t, rng, fast), "cal", X, X["pc"][cal])
            stopA["canary"] |= ~r["canary"]
            stopA["og"] |= r["og"]
            passA[cal] = r["canary"] & ~r["og"]
        alarm = np.zeros(t, bool)
        for v in stopA.values():
            alarm |= v
        run_b = ~alarm & allpass
        for k, v in stopA.items():
            put("A_" + k, v)
        put("A_katnc", ~allpass)
        put("run_b", run_b)
        for k, v in passA.items():
            put("pA_" + k, v)
        # ---------------- Job B (counterfactual: every campaign)
        inv = dict(canary=np.zeros(t, bool), rep_wrong=np.zeros(t, bool), rep_nc=np.zeros(t, bool),
                   kf=np.zeros(t, bool), og=np.zeros(t, bool), kfg=np.zeros(t, bool))
        n_ok = np.zeros(t, int)
        n_false = np.zeros(t, int)
        for d in range(1, 11):
            r = analyse(table(laws[f"T{d}"], sh[("B", "target")], t, rng, fast), "target", X)
            ok = r["cert"] == d
            fl = (r["cert"] != 0) & (r["cert"] != d)
            n_ok += ok
            n_false += fl
            put(f"ok_{d}", ok)
            put(f"false_{d}", fl)
            put(f"dhat_wrong_{d}", r["d_hat"] != d)
            put(f"npass_{d}", r["n_pass"])
            put(f"indep_{d}", r["indep"])
            put(f"og_{d}", r["og"])
        passB = {}
        for k in (2, 3):
            r = analyse(table(laws[f"KAT{k}"], sh[("B", "kat")], t, rng, fast), "kat", X)
            ck = r["cert"]
            inv["rep_wrong"] |= (ck != 0) & (ck != k)
            inv["rep_nc"] |= ck == 0
            inv["og"] |= r["og"]
            passB[f"KAT{k}"] = ck == k
        r = analyse(table(laws["KF"], sh[("B", "kf")], t, rng, fast), "kf", X)
        inv["kf"] |= r["cert_s"] | r["indep"] | r["og"]
        inv["og"] |= r["og"]
        inv["kfg"] |= r["kfg"] >= X["thr_kfg"]
        put("kfgB_logE", r["kfg"])
        passB["KF"] = ~(r["cert_s"] | r["indep"] | r["og"] | (r["kfg"] >= X["thr_kfg"]))
        for cal in ("CALA", "CALB", "CALC", "CALD"):
            r = analyse(table(laws[cal], sh[("B", cal)], t, rng, fast), "cal", X, X["pc"][cal])
            inv["canary"] |= ~r["canary"]
            inv["og"] |= r["og"]
            passB[cal] = r["canary"] & ~r["og"]
        invalid = np.zeros(t, bool)
        for k, v in inv.items():
            invalid |= v
            put("B_" + k, v)
        put("invalid", invalid)
        put("n_ok", n_ok)
        put("n_false", n_false)
        for k, v in passB.items():
            put("pB_" + k, v)
    a = {k: np.concatenate(v) for k, v in cols.items()}
    out = summarize(a, T)
    out["mode"] = "multinomial D0/D1 counts, order guard not evaluated" if fast else "per-shot rows, order guard evaluated"
    return out


def summarize(a, T):
    run_b, invalid = a["run_b"], a["invalid"]
    rep = run_b & ~invalid
    succ = rep & (a["n_false"] == 0) & (a["n_ok"] == 10)
    fc = rep & (a["n_false"] > 0)
    partial = rep & (a["n_false"] == 0) & (a["n_ok"] > 0) & (a["n_ok"] < 10)
    # exclusive attribution (own order): A canary > A SWAP/PIPE > A KF alarm > A OG > A KF-G > A KAT not certified;
    # then B canary > replica wrong > replica not certified > KF replica > B OG > B KF-G; then valid outcomes
    lab = np.full(T, "", dtype=object)

    def setl(mask, name):
        m = mask & (lab == "")
        lab[m] = name
    setl(a["A_canary"], "A_canary")
    setl(a["A_swap"] | a["A_pipe"], "A_swap_pipeline")
    setl(a["A_kf"], "A_kf_alarm")
    setl(a["A_og"], "A_order_guard")
    setl(a["A_kfg"], "A_kf_g")
    setl(a["A_katnc"], "A_kat_not_certified")
    setl(a["B_canary"], "B_canary")
    setl(a["B_rep_wrong"], "B_replica_wrong_key")
    setl(a["B_rep_nc"], "B_replica_not_certified")
    setl(a["B_kf"], "B_kf_alarm")
    setl(a["B_og"], "B_order_guard")
    setl(a["B_kfg"], "B_kf_g")
    setl(fc, "false_certification")
    setl(succ, "success")
    setl(partial, "partial")
    setl(rep, "valid_zero_certified")
    attrib = {k: int((lab == k).sum()) for k in sorted(set(lab.tolist()))}
    # product form
    pA = {k[3:]: float(a[k].mean()) for k in a if k.startswith("pA_")}
    pB = {k[3:]: float(a[k].mean()) for k in a if k.startswith("pB_")}
    pT = [float(a[f"ok_{d}"].mean()) for d in range(1, 11)]
    p_run = float(np.prod(list(pA.values())))
    p_valid = float(np.prod(list(pB.values())))
    p_succ_prod = p_run * p_valid * float(np.prod(pT))
    nfr = int((a["n_false"] * rep).sum())
    out = dict(
        T=T, p_success=float(succ.mean()), n_success=int(succ.sum()), p_success_product=p_succ_prod,
        p_run_b=float(run_b.mean()), p_run_b_product=p_run, p_valid_given_run=float(rep.sum() / max(1, run_b.sum())),
        p_valid_product=p_valid, p_jobB_valid_and_run=float(rep.mean()),
        expected_correct_reported=float((a["n_ok"] * rep).mean()),
        expected_correct_product=p_run * p_valid * float(sum(pT)),
        p_target_correct_by_key=pT, p_passA=pA, p_passB=pB,
        partial=int(partial.sum()), false_cert_campaigns=int(fc.sum()), false_cert_tables_reported=nfr,
        false_cert_upper95_per_campaign=1 - 0.05 ** (1 / T) if fc.sum() == 0 else None,
        raw_wrong_key_target_tables=int(a["n_false"].sum()), target_tables=10 * T,
        raw_wrong_key_by_key=[int(a[f"false_{d}"].sum()) for d in range(1, 11)],
        dhat_wrong_tables=int(sum(a[f"dhat_wrong_{d}"].sum() for d in range(1, 11))),
        dhat_wrong_and_all9pass=int(sum((a[f"dhat_wrong_{d}"] & (a[f"npass_{d}"] == 1)).sum() for d in range(1, 11))),
        indep_reject_rate_targets=float(np.mean([a[f"indep_{d}"].mean() for d in range(1, 11)])),
        og_target_flags=int(sum(a[f"og_{d}"].sum() for d in range(1, 11))),
        stop_flags_A={k: int(a["A_" + k].sum()) for k in ("canary", "swap", "pipe", "kf", "og", "kfg", "katnc")},
        invalid_flags_B_counterfactual={k: int(a["B_" + k].sum()) for k in
                                        ("canary", "rep_wrong", "rep_nc", "kf", "og", "kfg")},
        invalid_flags_B_in_run={k: int((a["B_" + k] & run_b).sum()) for k in
                                ("canary", "rep_wrong", "rep_nc", "kf", "og", "kfg")},
        attribution=attrib,
        kfg_logE_max=dict(A=float(a["kfgA_logE"].max()), B=float(a["kfgB_logE"].max())),
        wilson95_success=WL.wilson(int(succ.sum()), T))
    return out


# ------------------------------------------------------------------------------------------ pre-job
def prejob_eval(laws, T, tag):
    """P(DO_NOT_START) from the registered pre-job rules (P1 modal cell, P2 S_leak, P3 S_q0, P4 S_q1); P0 / P5
    assumed to pass.  Own statistic code from the rule text; T multinomial samples of 2,048 shots per PUB."""
    X = ctx()
    pre = X["pre"]
    rng = np.random.default_rng(int(hashlib.sha256(("ckpre|" + tag).encode()).hexdigest()[:15], 16))
    x = np.arange(256)
    u, v = x >> 4, x & 15
    bits = np.stack([(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)], 1)

    def iso(pattern, pos):
        e = bits ^ np.array([int(ch) for ch in pattern])[None]
        return sum(((e[:, i] == 1) & (e[:, i - 1] == 0) & (e[:, i + 1] == 0)).astype(int) for i in pos)
    H = {"S_leak": (np.isin(u, (8, 12, 14, 15)) & (v == 15)).astype(int),
         "S_q0": iso("00000000", range(1, 7)), "S_q1": iso("10101010", (1, 3, 5))}
    dns = np.zeros(T, bool)
    res = {}
    cnts = {}
    for p in pre["pubs"]:
        cid, n = p["id"], int(p["shots"])
        P = np.clip(laws[cid], 0, None)
        P = P / P.sum()
        c = rng.multinomial(n, P, size=T)
        cnts[cid] = c
        mm = np.argmax(c, 1) != int(p["expected_cell"])
        res[f"P1_modal_mismatch_{cid}"] = float(mm.mean())
        dns |= mm
    for rn, rule in pre["rules"].items():
        cid = rule["circuit"]
        cnt = cnts[cid] @ H[rn]
        ex = cnt > int(rule["count_threshold"])
        dns |= ex
        n = int([p for p in pre["pubs"] if p["id"] == cid][0]["shots"])
        res[rn] = dict(p_exceed=float(ex.mean()), mean_count=float(n * (laws[cid] / laws[cid].sum()) @ H[rn]),
                       threshold=int(rule["count_threshold"]))
    res["p_do_not_start"] = float(dns.mean())
    res["T"] = T
    # report-only crosstalk value computed correctly (CALZXT - CALZ error rate), for F9
    def err_rate(Pl, pat):
        e = bits ^ np.array([int(ch) for ch in pat])[None]
        return float((Pl / Pl.sum()) @ e.mean(1))
    res["report_CALZXT_minus_CALZ_err_exact"] = err_rate(laws["CALZXT"], "00000000") - err_rate(laws["CALZ"], "00000000")
    return res
