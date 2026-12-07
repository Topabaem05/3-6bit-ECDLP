"""s2_compare.py -- side-by-side comparison of the own decision-path components (h3h5lib) with the PINNED producer
modules (loaded read-only by path after a sha256 check against campaign_v4_2.json).  Comparison only.

Components: rule S v3 (w9_rules3/rule_s_v3.py), order guard and canary (w10_tools/analyst/analyst.py), KAT verdict
(w10_tools/referee/referee.py), KF-G (w13 kfg_v41.py), PUB order (w13 pub_order_v41.py), pre-job statistics
(w13 prejob_v41.py).  Output: out/s2_compare.json.
"""
import hashlib
import importlib.util
import json
import math
import os
import secrets
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h3h5lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = L.R6
REG = json.load(open(L.REG))


def load_pinned(rel, sha, name):
    path = os.path.join(R6, rel)
    raw = open(path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise RuntimeError(f"{rel} not the pinned file")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def main():
    t0 = time.time()
    pins = REG["pins"]
    RSm = load_pinned("w9_rules3/rule_s_v3.py", REG["rule"]["module_sha256"], "p_rule")
    AN = load_pinned("w10_tools/analyst/analyst.py", pins["w10_tools/analyst/analyst.py"], "p_an")
    RF = load_pinned("w10_tools/referee/referee.py", pins["w10_tools/referee/referee.py"], "p_ref")
    KG = load_pinned(REG["kf_g"]["module_file"], REG["kf_g"]["module_sha256"], "p_kfg")
    PO = load_pinned(REG["job_b_pub_order"]["module_file"], REG["job_b_pub_order"]["module_sha256"], "p_po")
    PJ = load_pinned(REG["calibration_prejob"]["module_file"], REG["calibration_prejob"]["module_sha256"], "p_pj")
    prs = RSm.RuleS(os.path.join(R6, "w9_rules3/prereg_rule_s_v3.json"), design=REG["design"]["rule_design"])
    own = L.RuleS3()
    z = np.load(os.path.join(HERE, "laws", "laws_own.npz"))
    rng = np.random.default_rng(20261208)
    out = {}
    # ------------------------------------------------------------------ statistic invariants
    out["statistic"] = dict(
        f_max_abs_diff=float(np.abs(own.f - prs.f).max()),
        theta_max_abs_diff=float(np.abs(own.theta - prs.theta).max()),
        b_min=float(own.b[own.b > 0].min()), b_max=float(own.b.max()),
        LT_max_abs_diff=float(np.abs(own.LT - prs.LF).max()),
        mvis_max_abs_diff=float(np.abs(own.mvis - prs.components[0]["_laws"]).max()))
    # ------------------------------------------------------------------ rule S tables
    fams = []
    for s in L.SETTING_ORDER:
        for d in range(1, 11):
            fams.append((f"key{d}|{s}", z[f"key{d}|{s}"]))
        P = z[f"key5|{s}"].reshape(16, 16)
        fams.append((f"product(key5)|{s}", np.outer(P.sum(1), P.sum(0)).ravel()))
        fams.append((f"KF|{s}", z[f"KF|{s}"]))
    fams.append(("uniform", np.full(256, 1 / 256)))
    for eta in (0.03, 0.05, 0.08, 0.12, 0.2):          # weak-signal mixtures near the thresholds
        for d in (1, 4, 7):
            fams.append((f"mix{eta}|key{d}", eta * z[f"key{d}|K-median"] + (1 - eta) / 256))
    rows = dict(n_tables=0, n_mismatch_cert=0, n_mismatch_key=0, n_mismatch_dhat=0, n_mismatch_npass=0,
                n_mismatch_passes=0, max_dLmin=0.0, max_dLI=0.0, n_cert=0, n_near_thr=0)
    for N in (8192, 2048, 256, 64):
        n0, n1 = prs.split_sizes(N)
        for name, P in fams:
            T = 12 if N == 8192 else 4
            d0 = rng.multinomial(n0, P / P.sum(), size=T)
            d1 = rng.multinomial(n1, P / P.sum(), size=T)
            a = own.decide(d0, d1)
            b = prs.decide_batch(d0 + d1, d0, d1, return_pairs=False)
            rows["n_tables"] += T
            rows["n_mismatch_cert"] += int((a["cert"] != b["certified"]).sum())
            rows["n_mismatch_key"] += int((a["key"] != b["cert_key"]).sum())
            rows["n_mismatch_dhat"] += int((a["dhat"] != b["d_hat"]).sum())
            rows["n_mismatch_npass"] += int((a["npass"] != b["n_pass"]).sum())
            rows["n_mismatch_passes"] += int((a["passes"] != b["passes"]).any(1).sum())
            rows["max_dLmin"] = max(rows["max_dLmin"], float(np.abs(a["Lmin"] - b["pair_min_log_e"]).max()))
            rows["max_dLI"] = max(rows["max_dLI"], float(np.abs(a["LI"] - b["log_EI"]).max()))
            rows["n_cert"] += int(a["cert"].sum())
            rows["n_near_thr"] += int(((np.abs(a["Lmin"].max(1) - own.thr1) < 2) | (np.abs(a["LI"] - own.thr2) < 2)).sum())
    out["rule_s"] = rows
    # ------------------------------------------------------------------ order guard (iid + sorted + pair-duplicated)
    og = dict(n=0, mismatch=0, flags=0)
    for k in range(400):
        P = z[f"key{1 + k % 10}|K-median"]
        x = rng.choice(256, size=8192 if k % 2 else 2048, p=P / P.sum())
        if k % 4 == 1:
            x = np.sort(x)
        elif k % 4 == 3:
            x = np.repeat(x[: len(x) // 2], 2)
        elif k % 8 == 2:
            x[: len(x) // 3] = np.sort(x[: len(x) // 3])
        f_own, _ = L.order_guard_rows(x[None, :])
        f_p = AN.order_guard(x, 8.0, 0.01)["flag"]
        og["n"] += 1
        og["mismatch"] += int(bool(f_own[0]) != bool(f_p))
        og["flags"] += int(f_p)
    out["order_guard"] = og
    # ------------------------------------------------------------------ canary modal cell
    cn = dict(n=0, mismatch=0)
    pats = REG["calibration"]["patterns"]
    for k in range(400):
        cid = list(pats)[k % 4]
        P = z[f"{cid}|K-mcm5"] if k % 3 else np.full(256, 1 / 256)
        N = [2048, 64, 8][k % 3]
        x = rng.choice(256, size=N, p=P / P.sum())
        c = np.bincount(x, minlength=256)
        mine = int(np.argmax(c)) == L.pattern_cell(pats[cid])
        theirs = AN.cal_check(x, [int(ch) for ch in pats[cid]])["canary_ok"]
        cn["n"] += 1
        cn["mismatch"] += int(mine != theirs)
    out["canary"] = cn
    # ------------------------------------------------------------------ KAT verdict
    kv = 0
    for k in (2, 3):
        for c in range(0, 11):
            kv += int(L.kat_verdict(c, k) != RF.kat_verdict(c, k))
    out["kat_verdict_mismatch"] = kv
    # ------------------------------------------------------------------ KF-G
    kd = dict(n=0, max_diff=0.0, alarm_mismatch=0, alarms=0)
    for s in L.SETTING_ORDER:
        P = z[f"KF|{s}"].reshape(16, 16)
        for eps in (0.0, 0.05, 0.1, 0.2, 0.3):
            Q = P.copy()
            if eps:      # inject u->v copy dependence (ca3 -> cb3 flip correlation)
                Q2 = np.zeros_like(Q)
                for u in range(16):
                    for v in range(16):
                        Q2[u, v] += (1 - eps) * Q[u, v]
                        v2 = (v & ~8) | (u & 8)
                        Q2[u, v2] += eps * Q[u, v]
                Q = Q2
            d0 = rng.multinomial(2048, Q.ravel() / Q.sum(), size=20)
            d1 = rng.multinomial(6144, Q.ravel() / Q.sum(), size=20)
            a = L.kfg_logE(d0, d1)
            b = KG.kfg_log_e(d0, d1)
            thr = math.log(1e3)
            kd["n"] += 20
            kd["max_diff"] = max(kd["max_diff"], float(np.abs(a - b).max()))
            kd["alarm_mismatch"] += int(((a >= thr) != (b >= thr)).sum())
            kd["alarms"] += int((b >= thr).sum())
    out["kf_g"] = kd
    # ------------------------------------------------------------------ PUB order
    ids = [p["id"] for j in REG["jobs"] if j["name"] == "B" for p in j["pubs"]]
    pm = dict(n=0, order_mismatch=0, commit_mismatch=0, verify_mismatch=0,
              registered_ids_sha256_ok=L.po_ids_digest(ids) == REG["job_b_pub_order"]["registered_ids_sha256"])
    pos = np.zeros((len(ids), len(ids)), int)
    for k in range(3000):
        seed = secrets.token_hex(32)
        o1 = L.po_order(seed, ids)
        o2 = PO.derive_order(seed, ids)
        pm["n"] += 1
        pm["order_mismatch"] += int(o1 != o2)
        pm["commit_mismatch"] += int(L.po_commit(seed, ids) != PO.commitment(seed, ids))
        for pi, cid in enumerate(o1):
            pos[ids.index(cid), pi] += 1
        if k < 500:
            com = PO.commitment(seed, ids)
            cases = [(o2, o2), (ids, ids), (o2, list(reversed(o2))), (o2[:-1] + [o2[-1]], o2)]
            other = secrets.token_hex(32)
            for sub, ret in cases:
                a = L.po_verify(seed, com, ids, sub, ret)
                b = PO.verify(seed, com, ids, sub, ret)
                pm["verify_mismatch"] += int(bool(a) != (not b["ok"]))
            a = L.po_verify(other, com, ids, o2, o2)
            b = PO.verify(other, com, ids, o2, o2)
            pm["verify_mismatch"] += int(bool(a) != (not b["ok"]))
    exp = 3000 / len(ids)
    pm["position_chi2"] = float(((pos - exp) ** 2 / exp).sum())
    pm["position_chi2_df"] = (len(ids) - 1) ** 2
    out["pub_order"] = pm
    # ------------------------------------------------------------------ pre-job statistics
    mine = L.prejob_vectors()
    out["prejob_vectors_equal"] = {k: bool(np.array_equal(mine[k], PJ.STATS[k]())) for k in mine}
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(os.path.join(HERE, "out", "s2_compare.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
