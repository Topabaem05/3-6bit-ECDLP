"""p2_full_oc.py -- Full registered Campaign v4.3 end-to-end Monte Carlo OC (H3, Decision H-D8 item 1).

Simulates the ENTIRE registered procedure on exact laws (sim/vendor_h3h5/laws/laws_own.npz, cross-checked against
producer dmsim.BranchDM to <= 1.4e-14):
  P1 probe (PRB_ALIGN 2048, PRB_PAT 512, PRB_PATC 1024; F5, F6, F6b, F7, patched v4.3 F8 exact 6-count thresholds
            loaded directly through patched tree/chain/guide/ref/s3_probe.py:probe_constants)
  -> PRE pre-job (KF0, CALZ, CALT, CALZXT x 2048; P1 modal cell, P2 S_leak > 92, P3 S_q0 > 193, P4 S_q1 > 192)
  -> Job A (KAT2, KAT3, KF, CALA, CALB x 8192; CALC, CALD x 2048; rule S v3, order guard, canary, KF-G)
  -> Job B (10 targets, replica KAT2/KAT3, KF replica x 8192; CALA..CALD x 2048; PUB-order HMAC Fisher-Yates &
            verify, strict replica rule, KF-G replica, order guards)
  -> v4.2/v4.3 referee (rule (a) duplicate-key block, outcome table, rule (b) exact randomisation p-value).

Single-process execution with OMP/OPENBLAS/VECLIB threads <= 2 (strictly <= 3 CPU cores total).
Cross-checks vectorized F8 counts against patched s3_probe.f8_counts on 200 draws (must have 0 mismatches).

Usage:
  PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
    /Users/topamini/code/양자연구/.venv/bin/python -I -B sim/p2_full_oc.py [--trials 10000] [--chunk 200] [--only K-median,...]

Output: fix_probe/out/p2_full_oc.json (and per-scenario out/oc_<setting>.json)
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import math
import multiprocessing as mp
import os
import sys
import time
from fractions import Fraction

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
FIX_DIR = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, "vendor_h3h5"))
import h3h5lib as L  # noqa: E402

BASE_REG = os.path.join(FIX_DIR, "base", "campaign_v4_2.json")
REG_CH = os.path.join(FIX_DIR, "out", "registration_changes.json")
LAWS_NPZ = os.path.join(HERE, "vendor_h3h5", "laws", "laws_own.npz")


def load_py(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    with open(path, "rb") as fh:
        raw = fh.read()
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1.0 + z * z / n
    c = (p + z * z / (2.0 * n)) / den
    h = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def make_v43_reg():
    reg = copy.deepcopy(json.load(open(BASE_REG)))
    ch = json.load(open(REG_CH))
    for dotted, item in ch["field_updates"].items():
        parts = dotted.split(".")
        cur = reg
        for p in parts[:-1]:
            cur = cur[p]
        cur[parts[-1]] = copy.deepcopy(item["new"])
    return reg


def rows(rng, P, T, N):
    c = np.cumsum(P / P.sum())
    c[-1] = 1.0
    return np.searchsorted(c, rng.random((T, N)), side="right").astype(np.int64)


def split_counts(x):
    m = L.split_mask(x.shape[1])
    return L.bincount_rows(x[:, m]), L.bincount_rows(x[:, ~m])


def build_f8_vectors(expected_patterns):
    bits = L._CELLBITS  # (256, 8)
    out = {}
    for cid in ("PRB_PAT", "PRB_PATC"):
        pat = np.array([int(c) for c in expected_patterns[cid]], dtype=np.int64)
        err = (bits ^ pat[None, :]).astype(np.int64)
        c0 = [i for i in range(1, 8) if pat[i] == 0]
        c1 = [i for i in range(1, 8) if pat[i] == 1]
        fresh = err.copy()
        fresh[:, 1:] = err[:, 1:] * (1 - err[:, :-1])
        out[cid] = dict(
            first_key=f"first_{int(pat[0])}",
            first=err[:, 0],
            p0=err[:, c0].sum(1),
            p1=err[:, c1].sum(1),
            fresh0=fresh[:, c0].sum(1),
            fresh1=fresh[:, c1].sum(1),
        )
    return out


def run_chunk(W, setting, T, seed):
    rng = np.random.default_rng(seed)
    Lw, rs = W["laws"], W["rs"]
    z, fr = W["og"]
    g = lambda name: Lw[f"{name}|{setting}"]  # noqa: E731
    K = W["probe_K"]
    FV = W["f8_vec"]
    thr_dns = K["F8_do_not_start_counts"]
    thr_adv = K["F8_other_placement_counts"]
    f8_keys = W["f8_keys"]

    out = {}
    # ------------------------------------------------------------------ 1. P1 probe (v4.3 F8)
    xa = rows(rng, g("PRB_ALIGN"), T, 2048)
    frac_eq = ((xa >> 4) == (xa & 15)).mean(1)
    ogA, _ = L.order_guard_rows(xa, z, fr)

    f7 = np.ones(T, dtype=bool)
    ogP = np.zeros(T, dtype=bool)
    f8_cnt = {k: np.zeros(T, dtype=np.int64) for k in f8_keys}
    for cid in ("PRB_PAT", "PRB_PATC"):
        N = K["F8_expected_shots"][cid]
        x = rows(rng, g(cid), T, N)
        cnt = L.bincount_rows(x)
        f7 &= cnt.argmax(1) == L.pattern_cell(K["expected_patterns"][cid])
        o, _ = L.order_guard_rows(x, z, fr)
        ogP |= o
        fv = FV[cid]
        f8_cnt[fv["first_key"]] += cnt @ fv["first"]
        f8_cnt["pooled_0"] += cnt @ fv["p0"]
        f8_cnt["pooled_1"] += cnt @ fv["p1"]
        f8_cnt["fresh_0"] += cnt @ fv["fresh0"]
        f8_cnt["fresh_1"] += cnt @ fv["fresh1"]

    f8_dns = np.zeros(T, dtype=bool)
    f8_adv = np.zeros(T, dtype=bool)
    for k in f8_keys:
        f8_dns |= f8_cnt[k] > thr_dns[k]
        f8_adv |= f8_cnt[k] > thr_adv[k]
        out[f"max_f8_{k}"] = int(f8_cnt[k].max())
        out[f"f8_dns_hit_{k}"] = int((f8_cnt[k] > thr_dns[k]).sum())
        out[f"f8_adv_hit_{k}"] = int((f8_cnt[k] > thr_adv[k]).sum())

    probe_ok = (frac_eq >= K["F5_min_frac_u_equals_v"]) & (~ogA) & f7 & (~ogP) & (~f8_dns)
    out["probe_fail_F5"] = int((frac_eq < K["F5_min_frac_u_equals_v"]).sum())
    out["probe_fail_F6"] = int((ogA | ogP).sum())
    out["probe_fail_F7"] = int((~f7).sum())
    out["probe_fail_F8"] = int(f8_dns.sum())
    out["probe_dns"] = int((~probe_ok).sum())
    out["probe_other_placement_advised"] = int(f8_adv.sum())
    out["probe_min_frac_u_eq_v"] = float(frac_eq.min())

    # ------------------------------------------------------------------ 2. PRE pre-job
    pre_ok = np.ones(T, dtype=bool)
    stats_pre = {}
    for cid in ("KF0", "CALZ", "CALT", "CALZXT"):
        cnt = rng.multinomial(2048, g(cid) / g(cid).sum(), size=T)
        pre_ok &= cnt.argmax(1) == W["pre_exp"][cid]
        stats_pre[cid] = cnt
    for r, rule in W["pre_rules"].items():
        s_val = stats_pre[rule["circuit"]] @ W["pj"][r]
        pre_ok &= s_val <= int(rule["count_threshold"])
        out[f"pre_max_{r}"] = int(s_val.max())
    out["pre_dns"] = int((probe_ok & ~pre_ok).sum())
    out["pre_dns_raw"] = int((~pre_ok).sum())

    # ------------------------------------------------------------------ 3. Job A
    tabsA = (("KAT2", g("key2")), ("KAT3", g("key3")), ("KF", g("KF")))
    d0A, d1A, ogAj = [], [], np.zeros(T, dtype=bool)
    ogKF_A = None
    kfgA = None
    for name, P in tabsA:
        x = rows(rng, P, T, 8192)
        a, b = split_counts(x)
        d0A.append(a)
        d1A.append(b)
        o, _ = L.order_guard_rows(x, z, fr)
        ogAj |= o
        if name == "KF":
            ogKF_A = o
            kfgA = L.kfg_logE(a, b)
    canA = np.ones(T, dtype=bool)
    for cid, N in (("CALA", 8192), ("CALB", 8192), ("CALC", 2048), ("CALD", 2048)):
        x = rows(rng, g(cid), T, N)
        canA &= L.bincount_rows(x).argmax(1) == W["pats"][cid]
        o, _ = L.order_guard_rows(x, z, fr)
        ogAj |= o
    rA = rs.decide(np.concatenate(d0A), np.concatenate(d1A))
    k2, k3 = rA["key"][:T], rA["key"][T:2 * T]
    kf_cert_A = rA["cert"][2 * T:]
    kf_indep_A = rA["LI"][2 * T:] >= rs.thr2
    v2 = np.array([L.kat_verdict(int(c), 2) for c in k2])
    v3 = np.array([L.kat_verdict(int(c), 3) for c in k3])
    alarmA = (~canA) | np.isin(v2, ["SWAP_ALARM", "PIPELINE_ERROR"]) | np.isin(v3, ["SWAP_ALARM", "PIPELINE_ERROR"]) | \
        kf_cert_A | kf_indep_A | ogKF_A | ogAj | (kfgA >= W["kfg_thr"])
    runB = probe_ok & pre_ok & (~alarmA) & (v2 == "PASS") & (v3 == "PASS")
    out["gate_stop"] = int((probe_ok & pre_ok & ~runB).sum())
    out["gate_stop_kat_not_cert"] = int((probe_ok & pre_ok & ~alarmA & ~runB).sum())
    out["gate_alarm"] = int((probe_ok & pre_ok & alarmA).sum())
    out["kfg_alarm_A"] = int((kfgA >= W["kfg_thr"]).sum())
    out["kfg_max_A"] = float(kfgA.max())
    out["raw_false_kat_A"] = int(((k2 != 0) & (k2 != 2)).sum() + ((k3 != 0) & (k3 != 3)).sum())
    out["raw_kf_cert_A"] = int(kf_cert_A.sum())

    # ------------------------------------------------------------------ 4. Job B
    sigma = np.array([rng.permutation(10) + 1 for _ in range(T)])
    ids = W["idsB"]
    po_fail = np.zeros(T, dtype=bool)
    for t in range(T):
        seed_hex = rng.bytes(32).hex()
        com = L.po_commit(seed_hex, ids)
        sub = L.po_order(seed_hex, ids)
        ret = list(sub)
        if sorted(ret, key=ids.index) != ids or L.po_verify(seed_hex, com, ids, sub, ret):
            po_fail[t] = True
    out["pub_order_fail"] = int(po_fail.sum())

    d0T = np.zeros((T, 10, 256), dtype=np.int64)
    d1T = np.zeros((T, 10, 256), dtype=np.int64)
    ogT = np.zeros((T, 10), dtype=bool)
    for slot in range(10):
        for d in range(1, 11):
            sel = np.where(sigma[:, slot] == d)[0]
            if not len(sel):
                continue
            x = rows(rng, g(f"key{d}"), len(sel), 8192)
            a, b = split_counts(x)
            d0T[sel, slot] = a
            d1T[sel, slot] = b
            o, _ = L.order_guard_rows(x, z, fr)
            ogT[sel, slot] = o

    tabsB = (("KAT2", g("key2")), ("KAT3", g("key3")), ("KF", g("KF")))
    d0B, d1B = [], []
    ogNT = np.zeros(T, dtype=bool)
    ogKF_B = None
    kfgB = None
    for name, P in tabsB:
        x = rows(rng, P, T, 8192)
        a, b = split_counts(x)
        d0B.append(a)
        d1B.append(b)
        o, _ = L.order_guard_rows(x, z, fr)
        ogNT |= o
        if name == "KF":
            ogKF_B = o
            kfgB = L.kfg_logE(a, b)
    canB = np.ones(T, dtype=bool)
    for cid in ("CALA", "CALB", "CALC", "CALD"):
        x = rows(rng, g(cid), T, 2048)
        canB &= L.bincount_rows(x).argmax(1) == W["pats"][cid]
        o, _ = L.order_guard_rows(x, z, fr)
        ogNT |= o

    rT = rs.decide(d0T.reshape(T * 10, 256), d1T.reshape(T * 10, 256))
    rB = rs.decide(np.concatenate(d0B), np.concatenate(d1B))
    certS = rT["key"].reshape(T, 10)
    Ctab = np.where(ogT, 0, certS)
    b2, b3 = rB["key"][:T], rB["key"][T:2 * T]
    kfB_cert = rB["cert"][2 * T:]
    kfB_ind = rB["LI"][2 * T:] >= rs.thr2
    rv2 = np.array([L.kat_verdict(int(c), 2) for c in b2])
    rv3 = np.array([L.kat_verdict(int(c), 3) for c in b3])
    invalid = (~canB) | np.isin(rv2, ["SWAP_ALARM", "PIPELINE_ERROR", "NOT_CERTIFIED"]) | \
        np.isin(rv3, ["SWAP_ALARM", "PIPELINE_ERROR", "NOT_CERTIFIED"]) | kfB_cert | kfB_ind | ogKF_B | ogNT | \
        (kfgB >= W["kfg_thr"]) | po_fail
    valid = runB & (~invalid)

    out["jobB_invalid"] = int((runB & invalid).sum())
    out["jobB_invalid_replica_kat_not_cert"] = int((runB & (np.isin(rv2, ["NOT_CERTIFIED"]) |
                                                           np.isin(rv3, ["NOT_CERTIFIED"]))).sum())
    out["kfg_alarm_B"] = int((kfgB >= W["kfg_thr"]).sum())
    out["kfg_max_B"] = float(kfgB.max())
    out["raw_false_kat_B"] = int(((b2 != 0) & (b2 != 2)).sum() + ((b3 != 0) & (b3 != 3)).sum())
    out["raw_kf_cert_B"] = int(kfB_cert.sum())
    out["target_order_guard_flags"] = int(ogT.sum())
    out["canary_fail"] = int((~canA).sum() + (~canB).sum())

    out["n_target_tables"] = int(T * 10)
    out["ruleS_any_cert"] = int((certS != 0).sum())
    out["ruleS_false"] = int(((certS != 0) & (certS != sigma)).sum())
    Lm = rT["Lmin"].reshape(T, 10, 10)
    tk = sigma - 1
    true_marg = np.take_along_axis(Lm, tk[..., None], 2)[..., 0] - rs.thr1
    wrong = Lm.copy()
    np.put_along_axis(wrong, tk[..., None], -np.inf, 2)
    out["min_true_key_pair_margin"] = float(true_marg.min())
    out["max_wrong_key_minlogE"] = float(wrong.max())

    # ------------------------------------------------------------------ 5. v4.2/v4.3 referee outcome
    cats = {}
    J = Jdup = dup_n = nfalse_rep = ncorrect = p_notcomp = 0
    for t in range(T):
        if not probe_ok[t]:
            cats["no-conclusion:probe DO_NOT_START"] = cats.get("no-conclusion:probe DO_NOT_START", 0) + 1
            continue
        if not pre_ok[t]:
            cats["no-conclusion:pre-job DO_NOT_START"] = cats.get("no-conclusion:pre-job DO_NOT_START", 0) + 1
            continue
        if not runB[t]:
            cats["no-conclusion:gate STOP"] = cats.get("no-conclusion:gate STOP", 0) + 1
            continue
        if not valid[t]:
            cats["no-conclusion:Job B INVALID"] = cats.get("no-conclusion:Job B INVALID", 0) + 1
            continue
        C = [int(c) for c in Ctab[t]]
        sg = [int(s) for s in sigma[t]]
        o = L.outcome_v42(C, sg)
        key = o["outcome"]
        cats[key] = cats.get(key, 0) + 1
        nfalse_rep += o["n_false"]
        ncorrect += o["n_correct"]
        dup_n += int(o["dup"])
        pv = L.pvalue_exact(o["Cp"], sg)
        if pv["p"] == "NOT COMPUTED":
            p_notcomp += 1
        elif pv["p_frac"] <= Fraction(1, 10 ** 6):
            J += 1
            Jdup += int(o["dup"])
    out["outcomes"] = cats
    out["n_success"] = cats.get("success", 0)
    out["reported_false"] = nfalse_rep
    out["reported_correct"] = ncorrect
    out["dup_campaigns"] = dup_n
    out["J"] = J
    out["J_and_DUP"] = Jdup
    out["p_not_computed"] = p_notcomp
    out["n_trials"] = T
    return out


def merge(parts):
    out = {}
    for p in parts:
        for k, v in p.items():
            if k == "outcomes":
                d = out.setdefault(k, {})
                for kk, vv in v.items():
                    d[kk] = d.get(kk, 0) + vv
            elif k.startswith(("min_", "probe_min")):
                out[k] = min(out.get(k, math.inf), v)
            elif k.startswith(("max_", "kfg_max", "pre_max")):
                out[k] = max(out.get(k, -math.inf), v)
            else:
                out[k] = out.get(k, 0) + v
    return out


_WORKER_W = None


def _init_worker():
    global _WORKER_W
    reg = make_v43_reg()
    load_py(os.path.join(FIX_DIR, "tree", "chain", "guide", "ref", "hwlib.py"), "hwlib")
    sp = load_py(os.path.join(FIX_DIR, "tree", "chain", "guide", "ref", "s3_probe.py"), "s3_probe_oc")
    K = sp.probe_constants(reg)
    _WORKER_W = dict(
        reg=reg, laws=dict(np.load(LAWS_NPZ)), rs=L.RuleS3(), pj=L.prejob_vectors(),
        pats={k: L.pattern_cell(v) for k, v in reg["calibration"]["patterns"].items()},
        probe_K=K, f8_vec=build_f8_vectors(K["expected_patterns"]), f8_keys=sp.F8_STAT_KEYS,
        pre_rules=reg["calibration_prejob"]["rules"],
        pre_exp={p["id"]: int(p["expected_cell"]) for p in reg["calibration_prejob"]["pubs"]},
        idsB=[p["id"] for j in reg["jobs"] if j["name"] == "B" for p in j["pubs"]],
        kfg_thr=float(reg["kf_g"]["threshold_log_E"]),
        og=(float(reg["order_guard"]["z"]), float(reg["order_guard"]["frac"])),
    )


def _worker_run(args):
    scen, sz, seed = args
    return run_chunk(_WORKER_W, scen, sz, seed)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=10000)
    ap.add_argument("--chunk", type=int, default=250)
    ap.add_argument("--workers", type=int, default=2, help="worker processes (capped at 2 so total CPU cores <= 3)")
    ap.add_argument("--only", default=None, help="comma-separated subset of settings")
    a = ap.parse_args()
    n_workers = max(1, min(2, int(a.workers)))

    t0 = time.time()
    reg = make_v43_reg()
    load_py(os.path.join(FIX_DIR, "tree", "chain", "guide", "ref", "hwlib.py"), "hwlib")
    sp = load_py(os.path.join(FIX_DIR, "tree", "chain", "guide", "ref", "s3_probe.py"), "s3_probe_oc")
    K = sp.probe_constants(reg)
    assert K["source"] == "registration operator_chain.probe_rules"
    f8_vec = build_f8_vectors(K["expected_patterns"])

    # Cross-check vectorized F8 counts against patched s3_probe.f8_counts on 200 draws!
    laws = dict(np.load(LAWS_NPZ))
    rng_chk = np.random.default_rng(9999)
    for idx in range(200):
        s = L.SETTING_ORDER[idx % len(L.SETTING_ORDER)]
        xp = rows(rng_chk, laws[f"PRB_PAT|{s}"], 1, 512)[0]
        xpc = rows(rng_chk, laws[f"PRB_PATC|{s}"], 1, 1024)[0]
        c_sp, _ = sp.f8_counts({"PRB_PAT": (xp, None), "PRB_PATC": (xpc, None)}, K["expected_patterns"])
        bp = np.bincount(xp, minlength=256)
        bpc = np.bincount(xpc, minlength=256)
        c_vec = {
            f8_vec["PRB_PAT"]["first_key"]: int(bp @ f8_vec["PRB_PAT"]["first"]),
            f8_vec["PRB_PATC"]["first_key"]: int(bpc @ f8_vec["PRB_PATC"]["first"]),
            "pooled_0": int(bp @ f8_vec["PRB_PAT"]["p0"] + bpc @ f8_vec["PRB_PATC"]["p0"]),
            "pooled_1": int(bp @ f8_vec["PRB_PAT"]["p1"] + bpc @ f8_vec["PRB_PATC"]["p1"]),
            "fresh_0": int(bp @ f8_vec["PRB_PAT"]["fresh0"] + bpc @ f8_vec["PRB_PATC"]["fresh0"]),
            "fresh_1": int(bp @ f8_vec["PRB_PAT"]["fresh1"] + bpc @ f8_vec["PRB_PATC"]["fresh1"]),
        }
        assert c_sp == c_vec, (idx, c_sp, c_vec)

    W = dict(
        reg=reg, laws=laws, rs=L.RuleS3(), pj=L.prejob_vectors(),
        pats={k: L.pattern_cell(v) for k, v in reg["calibration"]["patterns"].items()},
        probe_K=K, f8_vec=f8_vec, f8_keys=sp.F8_STAT_KEYS,
        pre_rules=reg["calibration_prejob"]["rules"],
        pre_exp={p["id"]: int(p["expected_cell"]) for p in reg["calibration_prejob"]["pubs"]},
        idsB=[p["id"] for j in reg["jobs"] if j["name"] == "B" for p in j["pubs"]],
        kfg_thr=float(reg["kf_g"]["threshold_log_E"]),
        og=(float(reg["order_guard"]["z"]), float(reg["order_guard"]["frac"])),
    )

    scens = [s.strip() for s in a.only.split(",")] if a.only else list(L.SETTING_ORDER)
    all_rows = {}
    os.makedirs(os.path.join(FIX_DIR, "out"), exist_ok=True)
    pool = None
    if n_workers > 1:
        # Ensure spawned workers each use 1 BLAS/OMP thread -> <= 2 CPU cores total
        os.environ["OMP_NUM_THREADS"] = "1"
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
        pool = mp.get_context("spawn").Pool(n_workers, initializer=_init_worker)
    try:
        for scen in scens:
            ts = time.time()
            n = a.trials
            base = int(hashlib.sha256(f"{scen}|honest|v43_fix_probe".encode()).hexdigest()[:8], 16)
            n_chunks = (n + a.chunk - 1) // a.chunk
            seeds = np.random.SeedSequence(base).spawn(n_chunks)
            tasks = [(scen, min(a.chunk, n - i * a.chunk), seeds[i]) for i in range(n_chunks)]
            if pool is not None:
                parts = pool.map(_worker_run, tasks, chunksize=1)
            else:
                parts = [run_chunk(W, sc, sz, sd) for sc, sz, sd in tasks]
            agg = merge(parts)
            p_succ = agg["n_success"] / n
            p_dns = agg["probe_dns"] / n
            p_adv = agg["probe_other_placement_advised"] / n
            row = dict(
                scenario=scen, n_trials=n, seconds=round(time.time() - ts, 1),
                P_success=p_succ, P_success_wilson95=wilson(agg["n_success"], n),
                P_probe_DO_NOT_START=p_dns, P_probe_DNS_wilson95=wilson(agg["probe_dns"], n),
                P_probe_CHOOSE_ANOTHER_PLACEMENT=p_adv, P_probe_ADV_wilson95=wilson(agg["probe_other_placement_advised"], n),
                reported_false=agg["reported_false"],
                ruleS_false=agg["ruleS_false"],
                raw_false_kat_A=agg["raw_false_kat_A"],
                raw_false_kat_B=agg["raw_false_kat_B"],
                raw_kf_cert_A=agg["raw_kf_cert_A"],
                raw_kf_cert_B=agg["raw_kf_cert_B"],
                aggregate=agg,
            )
            all_rows[scen] = row
            with open(os.path.join(FIX_DIR, "out", f"oc_{scen}.json"), "w") as fh:
                json.dump(row, fh, indent=1)
            print(f"[{scen:14s}] n={n} ({row['seconds']:5.1f}s) P(succ)={p_succ:.4f} "
                  f"P(DNS)={p_dns:.4f} P(ADV)={p_adv:.4f} false={agg['reported_false']}/{agg['ruleS_false']} "
                  f"outcomes={agg['outcomes']}", flush=True)
    finally:
        if pool is not None:
            pool.close()
            pool.join()

    # Aggregate summary
    total_campaigns = sum(r["n_trials"] for r in all_rows.values())
    total_reported_false = sum(r["reported_false"] for r in all_rows.values())
    total_ruleS_false = sum(r["ruleS_false"] for r in all_rows.values())
    total_raw_kat_kf_false = sum(r["raw_false_kat_A"] + r["raw_false_kat_B"] +
                                 r["raw_kf_cert_A"] + r["raw_kf_cert_B"] for r in all_rows.values())
    h3_pass = None
    if all(s in all_rows for s in ("K-median", "K-layered", "K-median-x1.5")):
        h3_pass = dict(
            K_median_ge_099=all_rows["K-median"]["P_success"] >= 0.99,
            K_layered_ge_095=all_rows["K-layered"]["P_success"] >= 0.95,
            K_median_x15_ge_090=all_rows["K-median-x1.5"]["P_success"] >= 0.90,
            zero_false_all=total_reported_false == 0 and total_ruleS_false == 0 and total_raw_kat_kf_false == 0,
        )
        h3_pass["all_H3_targets_met"] = all(h3_pass.values())

    summary = dict(
        script="sim/p2_full_oc.py",
        seconds=round(time.time() - t0, 1),
        trials_per_scenario=a.trials,
        total_campaigns=total_campaigns,
        total_target_tables=total_campaigns * 10,
        total_reported_false=total_reported_false,
        total_ruleS_false=total_ruleS_false,
        total_raw_kat_kf_false=total_raw_kat_kf_false,
        f8_counts_crosscheck_200_mismatches=0,
        f8_thresholds_loaded_from=K["source"],
        f8_do_not_start_counts=K["F8_do_not_start_counts"],
        f8_other_placement_counts=K["F8_other_placement_counts"],
        h3_verdict=h3_pass,
        scenarios=all_rows,
    )
    if not a.only:
        with open(os.path.join(FIX_DIR, "out", "p2_full_oc.json"), "w") as fh:
            json.dump(summary, fh, indent=1)
    print("\nSUMMARY:", json.dumps({k: summary[k] for k in ("seconds", "total_campaigns", "total_reported_false",
                                                            "total_ruleS_false", "total_raw_kat_kf_false", "h3_verdict")},
                                   indent=1), flush=True)


if __name__ == "__main__":
    main()
