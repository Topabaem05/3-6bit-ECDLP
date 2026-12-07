"""e2_compare.py -- side-by-side comparison of the own implementations (h3lib) with the PINNED producer modules
(comparison only; the protocol Monte Carlo never imports producer code).

  rule S v3   own RuleS          vs w9_rules3/rule_s_v3.py RuleS.decide_batch
  KF-G        own kfg_log_e      vs w13_campaign_v4_1/protocol/kfg_v41.py kfg_log_e
  PUB order   own po_*           vs w13_campaign_v4_1/protocol/pub_order_v41.py (and the registered ID digest)
  pre-job     own prejob_h       vs w13_campaign_v4_1/protocol/prejob_v41.py STATS
  order guard own batch guard    vs w10_tools/analyst/analyst.py order_guard
Usage: python -I e2_compare.py
"""
import hashlib
import importlib.util
import json
import os
import secrets
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import h3lib as H  # noqa: E402


def load_pinned(rel, pin, name):
    path = os.path.join(H.R6, rel)
    raw = open(path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise RuntimeError(f"{rel} sha256 differs from pin")
    sys.path.insert(0, os.path.dirname(path))
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    t0 = time.time()
    c, csha = H.load_campaign()
    pre = H.load_prereg(c)
    mine = H.RuleS(pre)
    RSm = load_pinned("w9_rules3/rule_s_v3.py", c["pins"]["w9_rules3/rule_s_v3.py"], "prod_rule_s_v3")
    prod = RSm.RuleS(os.path.join(H.R6, H.PREREG_REL), design="H-direct/T5/(4,4)")
    KGm = load_pinned(c["kf_g"]["module_file"], c["kf_g"]["module_sha256"], "prod_kfg")
    POm = load_pinned(c["job_b_pub_order"]["module_file"], c["job_b_pub_order"]["module_sha256"], "prod_po")
    PJm = load_pinned(c["calibration_prejob"]["module_file"], c["calibration_prejob"]["module_sha256"], "prod_pj")
    L = np.load(os.path.join(HERE, "out", "laws.npz"))
    rng = np.random.default_rng(20261207_3)
    # ------------------------------------------------------------------ law set
    laws = []
    for k in L.files:
        if k.endswith("target_by_key"):
            laws += list(L[k])
        else:
            laws.append(L[k])
    U = np.full(256, 1 / 256)
    laws.append(U)
    kf = L["K-median|kf"].reshape(16, 16)
    laws.append(np.outer(kf.sum(1), kf.sum(0)).ravel())
    tl = L["K-median|target_by_key"]
    for d in range(10):
        Pm = tl[d].reshape(16, 16)
        laws.append(np.outer(Pm.sum(1), Pm.sum(0)).ravel())
        for eta in (0.03, 0.06, 0.1, 0.2):      # weak signal: tables near the thresholds
            laws.append(eta * tl[d] + (1 - eta) * U)
    Ns = [16, 64, 512, 2048, 4096, 8192, 16384]
    st = dict(tables=0, lmin_max_diff=0.0, logEI_max_diff=0.0, cert_mismatch=0, certkey_mismatch=0,
              dhat_mismatch=0, d0key_mismatch=0, near_threshold_tables=0, certified_tables=0,
              kfg_max_diff=0.0, kfg_alarm_mismatch=0, kfg_tables=0)
    for N in Ns:
        mask = mine.split_mask(N)
        reps = 4 if N <= 2048 else 2
        for P in laws:
            X = H.sample_cells(P, reps, N, rng)
            full, d0, d1 = H.counts_batch(X, mask)
            a = mine.decide(full, d0, d1)
            LIa, keys_a = mine.log_ei(d0, d1, return_fit=True)
            b = prod.decide_batch(full, d0, d1, return_pairs=False)
            st["tables"] += reps
            st["lmin_max_diff"] = max(st["lmin_max_diff"], float(np.abs(a["Lmin"] - b["pair_min_log_e"]).max()))
            st["logEI_max_diff"] = max(st["logEI_max_diff"], float(np.abs(a["LI"] - b["log_EI"]).max()))
            st["cert_mismatch"] += int((a["certified"] != b["certified"]).sum())
            st["certkey_mismatch"] += int((a["cert_key"] != b["cert_key"]).sum())
            st["dhat_mismatch"] += int((a["d_hat"] != b["d_hat"]).sum())
            st["d0key_mismatch"] += int((keys_a != b["d0_key"]).sum())
            st["certified_tables"] += int(a["certified"].sum())
            near = (np.abs(a["Lmin"].max(1) - mine.thr1) < 2) | (np.abs(a["LI"] - mine.thr2) < 2)
            st["near_threshold_tables"] += int(near.sum())
            # profile-solver diagnostic: which solver reaches the higher D0 profile log-likelihood?
            for cm, cp in zip(mine.comps, prod.components):
                Bg = mine._bg(d0, cm)
                _, l1 = mine.profile(d0, Bg, mine.mvis)
                _, l2 = prod.profile_eta(d0, Bg, cp["_laws"], iters=40)
                st["profile_ll_own_minus_prod_min"] = min(st.get("profile_ll_own_minus_prod_min", 0.0), float((l1 - l2).min()))
                st["profile_ll_own_minus_prod_max"] = max(st.get("profile_ll_own_minus_prod_max", 0.0), float((l1 - l2).max()))
            i_w = int(np.argmax(np.abs(a["LI"] - b["log_EI"])))
            if abs(a["LI"][i_w] - b["log_EI"][i_w]) > st.get("worst_LI_diff", 0.0):
                st["worst_LI_diff"] = float(abs(a["LI"][i_w] - b["log_EI"][i_w]))
                st["worst_LI_case"] = dict(N=N, own=float(a["LI"][i_w]), prod=float(b["log_EI"][i_w]),
                                           thr=mine.thr2)
            ka = H.kfg_log_e(d0, d1)
            kb = KGm.kfg_log_e(d0, d1)
            st["kfg_tables"] += reps
            st["kfg_max_diff"] = max(st["kfg_max_diff"], float(np.abs(ka - kb).max()))
            thr = np.log(1 / c["kf_g"]["alpha_KF"])
            st["kfg_alarm_mismatch"] += int(((ka >= thr) != (kb >= thr)).sum())
    # KF-G on dependent tables (alarm side exercised)
    dep = []
    for eps in (0.02, 0.05, 0.1, 0.2):
        Q = (1 - eps) * L["K-median|kf"] + eps * tl[4]
        X = H.sample_cells(Q, 50, 8192, rng)
        full, d0, d1 = H.counts_batch(X, mine.split_mask(8192))
        ka, kb = H.kfg_log_e(d0, d1), KGm.kfg_log_e(d0, d1)
        thr = np.log(1 / c["kf_g"]["alpha_KF"])
        dep.append(dict(eps=eps, tables=50, max_diff=float(np.abs(ka - kb).max()),
                        alarm_mismatch=int(((ka >= thr) != (kb >= thr)).sum()), alarms=int((ka >= thr).sum())))
    st["kfg_dependent_mixtures_vs_key5_target"] = dep
    # ------------------------------------------------------------------ PUB order
    jb = [j for j in c["jobs"] if j["name"] == "B"][0]
    reg = [p["id"] for p in jb["pubs"]]
    po = dict(registered_ids_digest_matches=H.po_ids_digest(reg) == c["job_b_pub_order"]["registered_ids_sha256"],
              n_job_b_ids=len(reg), unique=len(set(reg)) == len(reg))
    mism_o = mism_c = 0
    nseed = 3000
    pos_counts = np.zeros((len(reg), len(reg)), dtype=np.int64)
    for _ in range(nseed):
        seed = secrets.token_hex(32)
        o1, o2 = H.po_derive(seed, reg), POm.derive_order(seed, reg)
        mism_o += o1 != o2
        mism_c += H.po_commit(seed, reg) != POm.commitment(seed, reg)
        for pos, i in enumerate(o1):
            pos_counts[reg.index(i), pos] += 1
    exp = nseed / len(reg)
    chi2 = float(((pos_counts - exp) ** 2 / exp).sum())
    po.update(seeds=nseed, derive_mismatch=int(mism_o), commitment_mismatch=int(mism_c),
              position_chi2=chi2, position_chi2_dof=(len(reg) - 1) ** 2)
    # verify() semantic cross-check on honest and tampered records
    seed = secrets.token_hex(32)
    com = H.po_commit(seed, reg)
    sub = H.po_derive(seed, reg)
    cases = {"honest": (seed, com, sub, sub), "registered_order_submitted": (seed, com, reg, reg),
             "wrong_seed": (secrets.token_hex(32), com, sub, sub), "returned_swapped": (seed, com, sub, sub[1:2] + sub[:1] + sub[2:])}
    vc = {}
    for name, (s_, c_, su, re_) in cases.items():
        ra = H.po_verify(s_, c_, reg, su, re_)
        rb = POm.verify(s_, c_, reg, su, re_)["reasons"]
        vc[name] = dict(own=sorted(ra), producer=sorted(rb), equal=sorted(ra) == sorted(rb))
    po["verify_cases"] = vc
    # ------------------------------------------------------------------ pre-job statistics
    pj = {}
    for rname, rule in c["calibration_prejob"]["rules"].items():
        pj[rname] = dict(equal=bool(np.array_equal(H.prejob_h(rname, rule), PJm.STATS[rname]().astype(float))),
                         cells=int(H.prejob_h(rname, rule).astype(bool).sum()))
    # ------------------------------------------------------------------ order guard vs analyst
    og = dict(compared=0, mismatch=0, flagged_own=0)
    try:
        AN = load_pinned("w10_tools/analyst/analyst.py", c["pins"]["w10_tools/analyst/analyst.py"], "prod_analyst")
        z, fr = float(c["order_guard"]["z"]), float(c["order_guard"]["frac"])
        for P in laws[:40]:
            X = H.sample_cells(P, 3, 2048, rng)
            Xs = np.sort(X, axis=1)                                  # grouped rows -> must flag
            for Y in (X, Xs):
                fa = H.order_guard_batch(Y, z, fr)
                for r_ in range(Y.shape[0]):
                    fb = AN.order_guard(Y[r_], z, fr)["flag"]
                    og["compared"] += 1
                    og["mismatch"] += int(bool(fa[r_]) != bool(fb))
                    og["flagged_own"] += int(fa[r_])
    except Exception as e:  # pragma: no cover
        og["error"] = repr(e)
    out = dict(campaign_sha256=csha, rule_s=st, pub_order=po, prejob_stats=pj, order_guard=og,
               seconds=time.time() - t0)
    json.dump(out, open(os.path.join(HERE, "out", "e2_compare.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
