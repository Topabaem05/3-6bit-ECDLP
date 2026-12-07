"""engine.py -- own end-to-end simulation of the REGISTERED v4.2 decision path (campaign_v4_2.json) on own exact laws.

One trial = one attempt of the registered chain:
  P1 probes (PRB_ALIGN 2048, PRB_PAT 512, PRB_PATC 1024; rules F5, F6, F6b, F7, F8; F1-F4, F9, F11 deterministic)
  -> PRE (KF0, CALZ, CALT, CALZXT x 2048; P1 modal cell, P2 S_leak > 92, P3 S_q0 > 193, P4 S_q1 > 192; P0, P5 pass)
  -> Job A (KAT k = 2, 3, KF x 8192; CALA, CALB x 8192; CALC, CALD x 2048): analyst (rule S v3, order guard, canary,
     KF flags), gate (rev-1 gate + KF-G Job A) -> RUN_B iff both KAT PASS and no alarm
  -> Job B (10 targets, replica KATs, KF replica x 8192; CALA..CALD x 2048): PUB order (seed, commitment,
     HMAC Fisher-Yates submission order, metadata re-order, verify), validity (rev-1 rules, strict replica rule,
     KF-G replica, PUB order)
  -> v4.2: decode integrity C1 / export fidelity F13 (pass: honest pipeline), rule (a) duplicate-key block, outcome
     table, rule (b) exact randomisation p-value (rook numbers + Ryser permanent; NOT COMPUTED if they disagree).
The sealed target assignment sigma is drawn uniformly per trial (what the registered re-blind derivation does);
rows are i.i.d. from the circuit's exact law in BitArray row order (order guard and the t mod 8 < 2 split see rows).
Budget caps: deterministic R5 check per scenario (s3_h3.py), not per trial.

Families (law of target slot t; sigma = sealed key of slot t):
  honest   key sigma(t)                       uniform  1/256
  product  product of the marginals of key sigma(t)'s law
  kf       KF law                             otherkey key pi(t), pi uniform and independent of sigma (H0-perm):
                                                       'false' at the rule-S stage = certified key != pi(t)
Suffix '-noprobe' on the family: the P1 probe verdict is treated as PASS (diagnostic variant, not the registered
procedure).
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h3h5lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
_W = {}


def _init():
    if _W:
        return _W
    import json
    reg = json.load(open(L.REG))
    _W["reg"] = reg
    _W["laws"] = dict(np.load(os.path.join(HERE, "laws", "laws_own.npz")))
    _W["rs"] = L.RuleS3()
    _W["pj"] = L.prejob_vectors()
    _W["pats"] = {k: L.pattern_cell(v) for k, v in reg["calibration"]["patterns"].items()}
    _W["patbits"] = {k: np.array([int(c) for c in v]) for k, v in reg["calibration"]["patterns"].items()}
    pr = reg["operator_chain"]["probe_rules"]
    _W["probe_pat"] = {k: np.array([int(c) for c in v]) for k, v in pr["expected_patterns"].items()}
    _W["F5"] = float(pr["thresholds"]["F5_min_frac_u_equals_v"])
    _W["F8"] = float(reg["operator_chain"]["settings"]["layout"]["sim_region"]["readout_error_max"])
    _W["pre_rules"] = reg["calibration_prejob"]["rules"]
    _W["pre_exp"] = {p["id"]: int(p["expected_cell"]) for p in reg["calibration_prejob"]["pubs"]}
    _W["idsB"] = [p["id"] for j in reg["jobs"] if j["name"] == "B" for p in j["pubs"]]
    _W["kfg_thr"] = float(reg["kf_g"]["threshold_log_E"])
    _W["og"] = (float(reg["order_guard"]["z"]), float(reg["order_guard"]["frac"]))
    return _W


def rows(rng, P, T, N):
    c = np.cumsum(P / P.sum())
    c[-1] = 1.0
    return np.searchsorted(c, rng.random((T, N)), side="right").astype(np.int64)


def split_counts(x):
    m = L.split_mask(x.shape[1])
    return L.bincount_rows(x[:, m]), L.bincount_rows(x[:, ~m])


def cal_errors(x, bits):
    """first-cycle and pooled (cycles 1..7) error rates per table, as analyst.cal_check."""
    rec = L._CELLBITS[x]                                       # (T, N, 8)
    err = rec != bits[None, None, :]
    n = x.shape[1]
    first = err[:, :, 0].mean(1)
    pooled = []
    for b in (0, 1):
        cols = [i for i in range(1, 8) if bits[i] == b]
        pooled.append(err[:, :, cols].sum((1, 2)) / (n * len(cols)) if cols else np.zeros(x.shape[0]))
    return first, pooled[0], pooled[1]


def run_chunk(setting, family, T, seed):
    W = _init()
    rng = np.random.default_rng(seed)
    noprobe = family.endswith("-noprobe")
    family = family.replace("-noprobe", "")
    Lw, rs = W["laws"], W["rs"]
    z, fr = W["og"]
    g = lambda name: Lw[f"{name}|{setting}"]  # noqa: E731
    out = {}
    # ------------------------------------------------------------------ P1 probes
    xa = rows(rng, g("PRB_ALIGN"), T, 2048)
    u, v = xa >> 4, xa & 15
    frac_eq = (u == v).mean(1)
    ogA, mA = L.order_guard_rows(xa)
    f8w = np.zeros(T)
    f7 = np.ones(T, bool)
    ogP = np.zeros(T, bool)
    for cid, N in (("PRB_PAT", 512), ("PRB_PATC", 1024)):
        x = rows(rng, g(cid), T, N)
        cnt = L.bincount_rows(x)
        f7 &= cnt.argmax(1) == L.pattern_cell("".join(map(str, W["probe_pat"][cid])))
        o, _ = L.order_guard_rows(x)
        ogP |= o
        a, b0, b1 = cal_errors(x, W["probe_pat"][cid])
        f8w = np.maximum(f8w, np.maximum(a, np.maximum(b0, b1)))
    probe_ok = (frac_eq >= W["F5"]) & ~ogA & f7 & ~ogP & (f8w <= W["F8"])
    if noprobe:                     # variant: P1 probe verdict treated as PASS (diagnostic only)
        probe_ok = np.ones(T, bool)
    out["probe_fail_F5"] = int((frac_eq < W["F5"]).sum())
    out["probe_fail_F6"] = int(ogA.sum() + ogP.sum())
    out["probe_fail_F7"] = int((~f7).sum())
    out["probe_fail_F8"] = int((f8w > W["F8"]).sum())
    out["probe_min_frac_u_eq_v"] = float(frac_eq.min())
    out["probe_max_F8_e_hat"] = float(f8w.max())
    # ------------------------------------------------------------------ PRE
    pre_ok = np.ones(T, bool)
    stats = {}
    for cid in ("KF0", "CALZ", "CALT", "CALZXT"):
        cnt = rng.multinomial(2048, g(cid) / g(cid).sum(), size=T)
        pre_ok &= cnt.argmax(1) == W["pre_exp"][cid]
        stats[cid] = cnt
    for r, rule in W["pre_rules"].items():
        s = stats[rule["circuit"]] @ W["pj"][r]
        pre_ok &= s <= int(rule["count_threshold"])
        out[f"pre_max_{r}"] = int(s.max())
    out["pre_dns"] = int((probe_ok & ~pre_ok).sum())
    # ------------------------------------------------------------------ Job A
    tabsA = {"KAT2": g("key2"), "KAT3": g("key3"), "KF": g("KF")}
    d0A, d1A, ogAj = [], [], np.zeros(T, bool)
    ogKF_A = None
    kfgA = None
    for name, P in tabsA.items():
        x = rows(rng, P, T, 8192)
        a, b = split_counts(x)
        d0A.append(a)
        d1A.append(b)
        o, _ = L.order_guard_rows(x)
        ogAj |= o
        if name == "KF":
            ogKF_A = o
            kfgA = L.kfg_logE(a, b)
    canA = np.ones(T, bool)
    for cid, N in (("CALA", 8192), ("CALB", 8192), ("CALC", 2048), ("CALD", 2048)):
        x = rows(rng, g(cid), T, N)
        canA &= L.bincount_rows(x).argmax(1) == W["pats"][cid]
        o, _ = L.order_guard_rows(x)
        ogAj |= o
    rA = rs.decide(np.concatenate(d0A), np.concatenate(d1A))
    k2, k3, kf = (rA["key"][i * T:(i + 1) * T] for i in range(3))
    kf_cert_before_guard = rA["cert"][2 * T:]
    kf_indep = rA["LI"][2 * T:] >= rs.thr2
    # KAT tables: certified includes the order guard of that table (analyst analyze_table)
    v2 = np.array([L.kat_verdict(int(c), 2) for c in k2])
    v3 = np.array([L.kat_verdict(int(c), 3) for c in k3])
    alarmA = (~canA) | np.isin(v2, ["SWAP_ALARM", "PIPELINE_ERROR"]) | np.isin(v3, ["SWAP_ALARM", "PIPELINE_ERROR"]) | \
        kf_cert_before_guard | kf_indep | ogKF_A | ogAj | (kfgA >= W["kfg_thr"])
    runB = probe_ok & pre_ok & ~alarmA & (v2 == "PASS") & (v3 == "PASS")
    out["gate_stop"] = int((probe_ok & pre_ok & ~runB).sum())
    out["gate_stop_kat_not_certified"] = int((probe_ok & pre_ok & ~alarmA & ~runB).sum())
    out["gate_alarm"] = int((probe_ok & pre_ok & alarmA).sum())
    out["kfg_alarm_A"] = int((kfgA >= W["kfg_thr"]).sum())
    out["kfg_max_A"] = float(kfgA.max())
    out["raw_false_kat_A"] = int(((k2 != 0) & (k2 != 2)).sum() + ((k3 != 0) & (k3 != 3)).sum())
    out["raw_kf_cert_A"] = int(kf_cert_before_guard.sum())
    # ------------------------------------------------------------------ Job B: sigma, PUB order
    sigma = np.array([rng.permutation(10) + 1 for _ in range(T)])          # slot (registered target order) -> key
    if family == "otherkey":
        datakey = np.array([rng.permutation(10) + 1 for _ in range(T)])
    else:
        datakey = sigma
    ids = W["idsB"]
    po_fail = np.zeros(T, bool)
    for t in range(T):
        seed_hex = rng.bytes(32).hex()
        com = L.po_commit(seed_hex, ids)                     # fixed before data (registration commitment)
        sub = L.po_order(seed_hex, ids)                      # operator submits in derived order
        ret = list(sub)                                       # primitive returns metadata in submission order
        reorder = sorted(ret, key=ids.index)                 # re-order to registered by metadata ID
        if reorder != ids:
            po_fail[t] = True
        po_fail[t] |= bool(L.po_verify(seed_hex, com, ids, sub, ret))
    out["pub_order_fail"] = int(po_fail.sum())
    # target tables (rows in registered order after re-ordering)
    d0T = np.zeros((T, 10, 256), np.int64)
    d1T = np.zeros((T, 10, 256), np.int64)
    ogT = np.zeros((T, 10), bool)
    for slot in range(10):
        for d in range(1, 11):
            sel = np.where(datakey[:, slot] == d)[0]
            if not len(sel):
                continue
            if family in ("honest", "otherkey"):
                P = g(f"key{d}")
            elif family == "uniform":
                P = np.full(256, 1 / 256)
            elif family == "product":
                Q = g(f"key{d}").reshape(16, 16)
                P = np.outer(Q.sum(1), Q.sum(0)).ravel()
            elif family == "kf":
                P = g("KF")
            else:
                raise ValueError(family)
            x = rows(rng, P, len(sel), 8192)
            a, b = split_counts(x)
            d0T[sel, slot] = a
            d1T[sel, slot] = b
            o, _ = L.order_guard_rows(x)
            ogT[sel, slot] = o
    tabsB = {"KAT2": g("key2"), "KAT3": g("key3"), "KF": g("KF")}
    d0B, d1B = [], []
    ogNT = np.zeros(T, bool)
    ogKF_B = None
    kfgB = None
    for name, P in tabsB.items():
        x = rows(rng, P, T, 8192)
        a, b = split_counts(x)
        d0B.append(a)
        d1B.append(b)
        o, _ = L.order_guard_rows(x)
        ogNT |= o
        if name == "KF":
            ogKF_B = o
            kfgB = L.kfg_logE(a, b)
    canB = np.ones(T, bool)
    for cid in ("CALA", "CALB", "CALC", "CALD"):
        x = rows(rng, g(cid), T, 2048)
        canB &= L.bincount_rows(x).argmax(1) == W["pats"][cid]
        o, _ = L.order_guard_rows(x)
        ogNT |= o
    rT = rs.decide(d0T.reshape(T * 10, 256), d1T.reshape(T * 10, 256))
    rB = rs.decide(np.concatenate(d0B), np.concatenate(d1B))
    certS = rT["key"].reshape(T, 10)                            # rule S before the order guard
    Ctab = np.where(ogT, 0, certS)                              # analyst 'certified' (order guard)
    b2, b3 = rB["key"][:T], rB["key"][T:2 * T]
    kfB_cert = rB["cert"][2 * T:]
    kfB_ind = rB["LI"][2 * T:] >= rs.thr2
    rv2 = np.array([L.kat_verdict(int(c), 2) for c in b2])
    rv3 = np.array([L.kat_verdict(int(c), 3) for c in b3])
    invalid = (~canB) | np.isin(rv2, ["SWAP_ALARM", "PIPELINE_ERROR", "NOT_CERTIFIED"]) | \
        np.isin(rv3, ["SWAP_ALARM", "PIPELINE_ERROR", "NOT_CERTIFIED"]) | kfB_cert | kfB_ind | ogKF_B | ogNT | \
        (kfgB >= W["kfg_thr"]) | po_fail
    valid = runB & ~invalid
    out["jobB_invalid"] = int((runB & invalid).sum())
    out["jobB_invalid_replica_kat_not_cert"] = int((runB & (np.isin(rv2, ["NOT_CERTIFIED"]) |
                                                           np.isin(rv3, ["NOT_CERTIFIED"]))).sum())
    out["kfg_alarm_B"] = int((kfgB >= W["kfg_thr"]).sum())
    out["kfg_max_B"] = float(kfgB.max())
    out["raw_false_kat_B"] = int(((b2 != 0) & (b2 != 2)).sum() + ((b3 != 0) & (b3 != 3)).sum())
    out["raw_kf_cert_B"] = int(kfB_cert.sum())
    out["target_order_guard_flags"] = int(ogT.sum())
    out["canary_fail"] = int((~canA).sum() + (~canB).sum())
    # ------------------------------------------------------------------ rule-S-stage counts on target tables
    out["n_target_tables"] = int(T * 10)
    out["ruleS_any_cert"] = int((certS != 0).sum())
    out["ruleS_false_vs_datakey"] = int(((certS != 0) & (certS != datakey)).sum())
    out["ruleS_false_vs_sealed"] = int(((certS != 0) & (certS != sigma)).sum())
    Lm = rT["Lmin"].reshape(T, 10, 10)
    LI = rT["LI"].reshape(T, 10)
    tk = datakey - 1
    true_marg = np.take_along_axis(Lm, tk[..., None], 2)[..., 0] - rs.thr1
    wrong = Lm.copy()
    np.put_along_axis(wrong, tk[..., None], -np.inf, 2)
    out["min_true_key_pair_margin"] = float(true_marg.min())
    out["max_wrong_key_minlogE"] = float(wrong.max())
    out["min_target_logEI"] = float(LI.min())
    out["max_target_logEI"] = float(LI.max())
    # ------------------------------------------------------------------ v4.2 outcome (valid Job B only)
    cats = {}
    J = Jdup = dup_n = nfalse_rep = nfalse_rep_v41 = ncorrect = 0
    pvals = []
    p_notcomp = 0
    v41_v42_diff = 0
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
        nfalse_rep_v41 += sum(1 for c, s in zip(C, sg) if c and c != s)
        dup_n += int(o["dup"])
        if not o["dup"]:
            v41 = [("ok" if c == s else "false") if c else "none" for c, s in zip(C, sg)]
            v42 = [("ok" if s_ == "CERTIFIED_CORRECT" else "false" if s_ == "FALSE_CERTIFICATION" else "none")
                   for s_ in o["status"]]
            v41_v42_diff += int(v41 != v42)
        pv = L.pvalue_exact(o["Cp"], sg)
        if pv["p"] == "NOT COMPUTED":
            p_notcomp += 1
            continue
        pvals.append((pv["r"], pv["M"], int(pv["p_frac"] * math.factorial(10))))
        if pv["p_frac"] <= L.Fraction(1, 10 ** 6):
            J += 1
            Jdup += int(o["dup"])
    out["outcomes"] = cats
    out["n_success"] = cats.get("success", 0)
    out["reported_false"] = nfalse_rep
    out["reported_false_v41_same_data"] = nfalse_rep_v41
    out["reported_correct"] = ncorrect
    out["dup_campaigns"] = dup_n
    out["J"] = J
    out["J_and_DUP"] = Jdup
    out["p_not_computed"] = p_notcomp
    out["v41_v42_decision_diff_without_dup"] = v41_v42_diff
    out["pvals_r_M_tailnum"] = pvals                             # (r, M_obs, tail count over 10!) per valid Job B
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
            elif k == "pvals_r_M_tailnum":
                out.setdefault(k, []).extend(v)
            elif k.startswith(("min_", "probe_min")):
                out[k] = min(out.get(k, math.inf), v)
            elif k.startswith(("max_", "kfg_max", "pre_max", "probe_max")):
                out[k] = max(out.get(k, -math.inf), v)
            else:
                out[k] = out.get(k, 0) + v
    return out
