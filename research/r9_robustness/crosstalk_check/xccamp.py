"""xccamp.py -- checker's OWN campaign driver for campaign v4.1 (simulation only).

Not the producer's xtcamp.py and not w13 v41sim.run_batch.  Uses only the PINNED decision modules:
  rule S v3   (w9_rules3/rule_s_v3.py + prereg_rule_s_v3.json, sha256 checked by the module and here)
  KF-G        (w13_campaign_v4_1/protocol/kfg_v41.py, sha256 checked against the registration)
and re-implements, from the registration text (campaign_v4_1.json blocks gate / job_b_validity / order_guard /
calibration / outcome_table), the gate, the strict-replica Job B validity, the canaries and the order guard.
PUBs are taken from the registered job lists by ROLE and shot count only; the registered IDs are never used:
KAT PUBs get the KAT keys of kat_key_set in list order (the KAT key of a KAT PUB does not matter for the
simulation because both KAT circuits are simulated by their own key's law), targets get the checker labels 1..10.
Job B PUB-order randomisation is not simulated: the laws here are slot-independent, so the order has no effect.
"""
from __future__ import annotations

import hashlib
import math
import os
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
W9 = os.path.join(R6, "w9_rules3")
W13P = os.path.join(R6, "w13_campaign_v4_1", "protocol")


def _load(path, name, sha):
    import importlib.util
    raw = open(path, "rb").read()
    got = hashlib.sha256(raw).hexdigest()
    if got != sha:
        raise RuntimeError(f"{name} sha256 mismatch {got}")
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def load_rules(c):
    S = _load(os.path.join(W9, "rule_s_v3.py"), "rule_s_v3", c["rule"]["module_sha256"])
    rs = S.RuleS(os.path.join(W9, "prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)",
                 expected_sha256=c["rule"]["prereg_sha256"])
    KG = _load(os.path.join(W13P, "kfg_v41.py"), "kfg_v41", c["kf_g"]["module_sha256"])
    return rs, KG


def pattern_cell(bits):
    b = [int(ch) for ch in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def draw(P, n, T, rng):
    cdf = np.cumsum(np.clip(np.asarray(P, float), 0, None))
    cdf /= cdf[-1]
    return np.minimum(np.searchsorted(cdf, rng.random((T, n)), side="right"), 255).astype(np.int64)


def counts(cells, ncell=256):
    T = cells.shape[0]
    off = (np.arange(T)[:, None] * ncell + cells).ravel()
    return np.bincount(off, minlength=T * ncell).reshape(T, ncell)


def order_guard(cells, z, frac):
    """flag iff A > E + z sqrt(E + 1) + frac N for x, u or v; A = number of adjacent equal records,
    E = sum_c n_c (n_c - 1) / N (its expectation for an exchangeable sequence)."""
    T, N = cells.shape
    flag = np.zeros(T, bool)
    for arr, nc in ((cells, 256), (cells >> 4, 16), (cells & 15, 16)):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1)
        cc = counts(arr, nc).astype(float)
        E = (cc * (cc - 1)).sum(1) / N
        flag |= A > E + z * np.sqrt(E + 1.0) + frac * N
    return flag


def analyse(rs, KG, cells, role, pat, z, frac):
    T, N = cells.shape
    og = order_guard(cells, z, frac)
    full = counts(cells)
    if role == "cal":
        return dict(og=og, canary_ok=np.argmax(full, 1) == pat)
    m0 = (np.arange(N) % rs.split_den) < rs.split_num
    d0 = counts(cells[:, m0])
    r = rs.decide_batch(full, d0, full - d0, return_pairs=False)
    cert_s = r["certified"].astype(bool)
    out = dict(og=og, cert_s=cert_s, cert_key=np.where(cert_s & ~og, r["d_hat"], 0).astype(int),
               indep=r["indep_reject"].astype(bool), pm=r["pair_margin"], d_hat=r["d_hat"].astype(int))
    if role == "kf":
        out["kfg"] = KG.kfg_log_e(d0, full - d0)
    return out


def kat_v(ck, k):
    kinv = pow(int(k), -1, 11)
    v = np.full(ck.shape, 3)                      # NOT_CERTIFIED
    v[ck == k] = 0                                # PASS
    v[(ck != 0) & (ck == kinv) & (ck != k)] = 1   # SWAP_ALARM
    v[(ck != 0) & (ck != k) & (ck != kinv)] = 2   # PIPELINE_ERROR
    return v


def run(c, rs, KG, laws, T, seed, chunk=250):
    """laws: dict 'T1'..'T10', 'KF', 'CALA'..'CALD' -> (256,) cell law.  T campaigns, Job B drawn for EVERY trial
    (counterfactual).  Returns per-trial arrays (no IDs)."""
    rng = np.random.default_rng(seed)
    z, frac = float(c["order_guard"]["z"]), float(c["order_guard"]["frac"])
    pats = {k: pattern_cell(v) for k, v in c["calibration"]["patterns"].items()}
    thr = math.log(1.0 / float(c["kf_g"]["alpha_KF"]))
    kat_keys = list(c["kat_key_set"])
    jobs = {j["name"]: [(p["role"], int(p["shots"]), (p["id"] if p["role"] == "cal" else None)) for p in j["pubs"]]
            for j in c["jobs"]}
    acc = []
    for s in range(0, T, chunk):
        n = min(chunk, T - s)
        rec = {}
        for job in ("A", "B"):
            ki, ti = 0, 0
            alarm = np.zeros(n, bool)
            res = dict(canary=np.zeros(n, bool), swap=np.zeros(n, bool), pipe=np.zeros(n, bool),
                       kfa=np.zeros(n, bool), og=np.zeros(n, bool), og_nt=np.zeros(n, bool),
                       kfg=np.zeros(n, bool), kfg_max=-np.inf, allpass=np.ones(n, bool),
                       kat_notcert=np.zeros(n, bool), n_ok=np.zeros(n, int), n_false=np.zeros(n, int),
                       katpass={})
            for role, N, cal_name in jobs[job]:
                if role == "kat":
                    key = kat_keys[ki]
                    ki += 1
                    P = laws[f"T{key}"]
                elif role == "target":
                    ti += 1
                    key = ti
                    P = laws[f"T{key}"]
                elif role == "kf":
                    P = laws["KF"]
                else:
                    P = laws[cal_name]
                cells = draw(P, N, n, rng)
                a = analyse(rs, KG, cells, role, pats.get(cal_name), z, frac)
                res["og"] |= a["og"]
                if role != "target":
                    res["og_nt"] |= a["og"]
                if role == "cal":
                    res["canary"] |= ~a["canary_ok"]
                elif role == "kf":
                    res["kfa"] |= a["cert_s"] | a["indep"] | a["og"]
                    res["kfg"] |= a["kfg"] >= thr
                    res["kfg_max"] = max(res["kfg_max"], float(a["kfg"].max()))
                elif role == "kat":
                    v = kat_v(a["cert_key"], key)
                    res["swap"] |= v == 1
                    res["pipe"] |= v == 2
                    res["allpass"] &= v == 0
                    res["katpass"][key] = v == 0
                else:
                    ok = a["cert_key"] == key
                    fl = (a["cert_key"] != 0) & (a["cert_key"] != key)
                    res["n_ok"] += ok
                    res["n_false"] += fl
            rec[job] = res
        A, B = rec["A"], rec["B"]
        stop_alarm = A["canary"] | A["swap"] | A["pipe"] | A["kfa"] | A["og"] | A["kfg"]
        run_b = ~stop_alarm & A["allpass"]
        rep_wrong = B["swap"] | B["pipe"]
        rep_nc = ~B["allpass"] & ~rep_wrong
        invalid = B["canary"] | rep_wrong | rep_nc | B["kfa"] | B["og_nt"] | B["kfg"]
        valid = ~invalid
        reported = run_b & valid
        acc.append(dict(
            run_b=run_b, valid=valid, n_ok=B["n_ok"], n_false=B["n_false"],
            success=reported & (B["n_ok"] == 10) & (B["n_false"] == 0),
            rep_false=np.where(reported, B["n_false"], 0), raw_false=B["n_false"] > 0,
            correct_reported=np.where(reported, B["n_ok"], 0),
            A_canary=A["canary"], A_swap=A["swap"], A_pipe=A["pipe"], A_kf=A["kfa"], A_og=A["og"], A_kfg=A["kfg"],
            A_katnc=~stop_alarm & ~A["allpass"], A_kat2=A["katpass"][kat_keys[0]], A_kat3=A["katpass"][kat_keys[1]],
            B_canary=B["canary"], B_repwrong=rep_wrong, B_repnc=rep_nc, B_kf=B["kfa"], B_og=B["og_nt"], B_kfg=B["kfg"],
            kfgA_max=np.full(n, A["kfg_max"]), kfgB_max=np.full(n, B["kfg_max"])))
    return {k: np.concatenate([a[k] for a in acc]) for k in acc[0]}


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    cen = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, cen - half), min(1.0, cen + half))


def ub95_zero(n):
    return 1.0 - 0.05 ** (1.0 / n)


def summarize(r):
    T = len(r["run_b"])
    run_b = r["run_b"]
    succ = int(r["success"].sum())
    nrun = int(run_b.sum())
    out = dict(T=T, P_runb=nrun / T, P_valid_given_runb=float((r["valid"] & run_b).sum() / nrun) if nrun else None,
               P_success=succ / T, n_success=succ, wilson95=wilson(succ, T),
               E_correct=float(r["correct_reported"].mean()),
               false_cert_campaigns=int((r["rep_false"] > 0).sum()), false_cert_tables=int(r["rep_false"].sum()),
               raw_false_campaigns=int(r["raw_false"].sum()), ub95_false_per_campaign=ub95_zero(T),
               stop_A=dict(canary=int(r["A_canary"].sum()), swap=int(r["A_swap"].sum()), pipe=int(r["A_pipe"].sum()),
                           kf_frozen=int(r["A_kf"].sum()), order_guard=int(r["A_og"].sum()), kfg=int(r["A_kfg"].sum()),
                           kat_not_certified_only=int(r["A_katnc"].sum())),
               invalid_B_after_runb=dict(canary=int((r["B_canary"] & run_b).sum()),
                                         replica_wrong=int((r["B_repwrong"] & run_b).sum()),
                                         replica_not_cert=int((r["B_repnc"] & run_b).sum()),
                                         kf_frozen=int((r["B_kf"] & run_b).sum()), og=int((r["B_og"] & run_b).sum()),
                                         kfg=int((r["B_kfg"] & run_b).sum())),
               kat_pass_A=[float(r["A_kat2"].mean()), float(r["A_kat3"].mean())],
               kfg_logE_A_max=float(r["kfgA_max"].max()), kfg_logE_B_max=float(r["kfgB_max"].max()))
    return out
