"""s2_compare.py -- V-eval4 / H5: own decision primitives vs the PINNED producer modules (comparison only).

Producer modules are loaded from their registered paths after checking the registration sha256 pins:
  w9_rules3/rule_s_v3.py (RuleS), w10_tools/analyst/analyst.py (order_guard), w13 kfg_v41.py (kfg_log_e),
  w13 pub_order_v41.py (commitment / derive_order / verify), w10_tools/referee/referee.py (referee_canary).
Checks
  1 rule S v3: certified, cert key, d_hat of certified tables, n_pass, pass set, independence reject at the frozen alpha
    and at 5 looser alphas (each implementation's own continuous statistics), |d min log E_pair|, |d log E_I|
  2 invariants of the own rule (b_ji > 0, Y >= -1, 1 + theta Y > 0, Qhat > 0 and sums to 1)
  3 order guard flags (i.i.d. tables + blocky / sorted / periodic tables)
  4 KF-G log E (product, KF, KF + copy dependence) and alarm
  5 PUB order: commitment, derived order, verify verdicts (honest + 4 tamper kinds) for random seeds; uniformity of the
    own derived order (slot of every PUB, chi-square)
  6 canary verdicts
Writes out/s2_compare.json.  No file ID -> key mapping is created.
"""
import base64
import hashlib
import importlib.util
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h5lib as H  # noqa: E402


def load_pinned(reg, rel, name):
    path = os.path.join(H.R6, rel)
    sha = H.sha256_file(path)
    pin = reg["pins"].get(rel)
    if pin is None:
        for blk in ("kf_g", "job_b_pub_order"):
            if reg[blk].get("module_file") == rel:
                pin = reg[blk]["module_sha256"]
    if sha != pin:
        raise RuntimeError(f"{rel}: sha256 {sha} != pin {pin}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, sha


def main():
    t0 = time.time()
    reg, rsha = H.load_registration()
    pre, psha = H.load_prereg(reg)
    C = H.Campaign(reg, pre)
    rs = C.rs
    L = H.load_laws()
    RSmod, sh1 = load_pinned(reg, "w9_rules3/rule_s_v3.py", "p_rule_s_v3")
    AN, sh2 = load_pinned(reg, "w10_tools/analyst/analyst.py", "p_analyst")
    KG, sh3 = load_pinned(reg, "w13_campaign_v4_1/protocol/kfg_v41.py", "p_kfg")
    PO, sh4 = load_pinned(reg, "w13_campaign_v4_1/protocol/pub_order_v41.py", "p_po")
    RF, sh5 = load_pinned(reg, "w10_tools/referee/referee.py", "p_referee")
    prs = RSmod.RuleS(H.PREREG_PATH, design=H.DESIGN)
    out = dict(task="V-eval4 H5 s2_compare", registration_sha256=rsha, prereg_sha256=psha,
               producer_modules_sha256={"rule_s_v3.py": sh1, "analyst.py": sh2, "kfg_v41.py": sh3,
                                        "pub_order_v41.py": sh4, "referee.py": sh5})
    rng = np.random.default_rng(H.seed_of("s2"))

    # ------------------------------------------------------------------ 1 rule S
    laws = []
    for s in H.SETTINGS:
        for d in H.KEYS:
            q = L[f"key{d}|{s}"]
            laws.append(("key", q))
            ma, mb = H.marg(q)
            laws.append(("prod", np.outer(ma[0], mb[0]).ravel()))
        laws.append(("kf", L[f"KF|{s}"]))
    laws.append(("unif", np.full(256, 1 / 256)))
    # near-threshold mixtures: key law diluted with uniform so the true-key statistic sits near ln 1e7
    for s in ("K-median", "K-median-x2"):
        for d in (2, 5, 9):
            for w in (0.35, 0.45, 0.55):
                laws.append(("mix", w * L[f"key{d}|{s}"] + (1 - w) / 256))
    alphas = [1e-1, 1e-2, 1e-3, 1e-5, 1e-7, 1e-8]
    cmpr = dict(n_tables=0, cert_mismatch=0, certkey_mismatch=0, dhat_mismatch_certified=0, npass_mismatch=0,
                passes_mismatch=0, indep_mismatch=0, loose_alpha_mismatch={str(a): 0 for a in alphas},
                max_abs_d_pair_min=0.0, max_abs_d_logEI=0.0, d0key_note="own solver iterates to 1e-15; producer 40 steps",
                n_certified=0, by_N={})
    for N, reps in ((8192, 8), (2048, 4), (256, 4), (64, 4)):
        nb = 0
        for kind, q in laws:
            cells = H.draw(H.cdf_of(q), reps, N, rng)
            c0, c1 = H.split_counts(cells)
            mine = rs.decide(c0, c1)
            full = c0 + c1
            pr = prs.decide_batch(full, c0, c1, return_pairs=False)
            nb += reps
            cmpr["cert_mismatch"] += int((mine["cert"] != pr["certified"]).sum())
            cmpr["certkey_mismatch"] += int((mine["cert_key"] != pr["cert_key"]).sum())
            cmpr["dhat_mismatch_certified"] += int(((mine["dhat"] != pr["d_hat"]) & pr["certified"]).sum())
            cmpr["npass_mismatch"] += int((mine["npass"] != pr["n_pass"]).sum())
            cmpr["passes_mismatch"] += int((mine["passes"] != pr["passes"]).any(1).sum())
            cmpr["indep_mismatch"] += int((mine["indep"] != pr["indep_reject"]).sum())
            cmpr["n_certified"] += int(pr["certified"].sum())
            cmpr["max_abs_d_pair_min"] = max(cmpr["max_abs_d_pair_min"],
                                             float(np.abs(mine["Lm"] - pr["pair_min_log_e"]).max()))
            cmpr["max_abs_d_logEI"] = max(cmpr["max_abs_d_logEI"], float(np.abs(mine["LI"] - pr["log_EI"]).max()))
            for a in alphas:
                t = math.log(1 / a)
                def dec(Lm, LI):
                    p = Lm >= t
                    dh = Lm.argmax(1)
                    return ((p.sum(1) == 1) & p[np.arange(len(dh)), dh] & (LI >= t)) * (dh + 1)
                cmpr["loose_alpha_mismatch"][str(a)] += int((dec(mine["Lm"], mine["LI"]) !=
                                                             dec(pr["pair_min_log_e"], pr["log_EI"])).sum())
        cmpr["by_N"][str(N)] = nb
        cmpr["n_tables"] += nb
    out["rule_s"] = cmpr

    # ------------------------------------------------------------------ 2 invariants
    th = rs.theta
    inv = dict(b_min=float(rs.b.min()), b_max=float(rs.b.max()), Y_min=float(rs.Y.min()), Y_max=float(rs.Y.max()),
               min_one_plus_thetaY=float((1 + th.max() * rs.Y.min())), theta=[float(x) for x in th],
               theta_equals_producer=bool(np.allclose(th, prs.theta, rtol=0, atol=1e-15)),
               f_equals_producer_max_abs=float(np.abs(rs.f - prs.f).max()),
               mvis_sum_max_dev=float(np.abs(rs.mvis.sum(1) - 1).max()))
    # Qhat positivity / normalisation on sampled D0
    cells = H.draw(H.cdf_of(L["KF|K-median"]), 50, 8192, rng)
    c0, c1 = H.split_counts(cells)
    n0 = c0.sum(1)
    a0, b0 = H.marg(c0)
    B2 = (((a0 + rs.pseudo * rs.ra) / (n0 + rs.pseudo)[:, None])[:, :, None] *
          ((b0 + rs.pseudo * rs.rb) / (n0 + rs.pseudo)[:, None])[:, None, :]).reshape(50, 256)
    eta, ll, Dm = rs._eta(c0, B2)
    Q = 0.99 * (B2[:, None, :] + eta[:, :, None] * Dm) + 0.01 / 256
    inv.update(Qhat_min=float(Q.min()), Qhat_sum_max_dev=float(np.abs(Q.sum(2) - 1).max()),
               Qhat_floor=0.01 / 256)
    out["invariants"] = inv

    # ------------------------------------------------------------------ 3 order guard
    og = dict(n=0, flag_mismatch=0, n_flagged=0)
    tabs = []
    for s in ("K-median", "K-median-x2.5"):
        for nm in ("key3", "KF"):
            tabs.append(H.draw(H.cdf_of(L[f"{nm}|{s}"]), 200, 8192, rng))
    base = H.draw(H.cdf_of(L["key7|K-median"]), 100, 8192, rng)
    tabs.append(np.sort(base, axis=1))                                    # fully sorted
    blk = base.copy()
    blk[:, 1::2] = blk[:, 0::2]                                           # pairs duplicated
    tabs.append(blk)
    per = base.copy()
    for t in range(per.shape[0]):                                         # partial blocky runs
        k = 200 + 50 * t
        per[t, :k] = np.sort(per[t, :k])
    tabs.append(per)
    for tb in tabs:
        f, _ = H.order_guard(tb, C.z, C.frac)
        for t in range(tb.shape[0]):
            g = AN.order_guard(tb[t].astype(np.int64), C.z, C.frac)["flag"]
            og["n"] += 1
            og["flag_mismatch"] += int(bool(f[t]) != bool(g))
            og["n_flagged"] += int(g)
    out["order_guard"] = og

    # ------------------------------------------------------------------ 4 KF-G
    kg = dict(n=0, max_abs_d_logE=0.0, alarm_mismatch=0, n_alarm=0)
    for s in H.SETTINGS:
        q = L[f"KF|{s}"]
        for eps in (0.0, 0.05, 0.1, 0.15, 0.2, 0.3):
            cells = H.draw(H.cdf_of(q), 60, 8192, rng).astype(np.int64)
            if eps > 0:                                                   # copy dependence: v <- u on a fraction eps
                m = rng.random(cells.shape) < eps
                u = cells >> 4
                cells = np.where(m, 16 * u + u, cells)
            c0, c1 = H.split_counts(cells.astype(np.uint8))
            mine = H.kfg_log_e(c0, c1, C.lams)
            prod = KG.kfg_log_e(c0, c1)
            kg["n"] += len(mine)
            kg["max_abs_d_logE"] = max(kg["max_abs_d_logE"], float(np.abs(mine - prod).max()))
            kg["alarm_mismatch"] += int(((mine >= C.thr_kf) != (prod >= KG.threshold())).sum())
            kg["n_alarm"] += int((prod >= KG.threshold()).sum())
    kg["producer_threshold"] = KG.threshold()
    kg["own_threshold"] = C.thr_kf
    kg["lambdas_equal"] = list(KG.LAMBDAS) == C.lams
    out["kfg"] = kg

    # ------------------------------------------------------------------ 5 PUB order
    ids = C.B_ids
    po = dict(n_seeds=2000, commitment_mismatch=0, order_mismatch=0, verify_mismatch=0, n_verify_cases=0,
              registered_ids_sha256_ok=H.po_ids_digest(ids) == reg["job_b_pub_order"]["registered_ids_sha256"])
    for t in range(2000):
        seed = rng.bytes(32).hex()
        cm = H.po_commitment(seed, ids)
        po["commitment_mismatch"] += int(cm != PO.commitment(seed, ids))
        sub = H.po_derive(seed, ids)
        po["order_mismatch"] += int(sub != PO.derive_order(seed, ids))
        sw = list(sub)
        sw[0], sw[1] = sw[1], sw[0]
        cases = [(cm, sub, sub), (cm, list(ids), list(ids)), (cm, sub, sw), (cm, sw, sw),
                 (H.po_commitment(rng.bytes(32).hex(), ids), sub, sub)]
        for com, s_, r_ in cases:
            po["n_verify_cases"] += 1
            mine = H.po_verify(seed, com, ids, s_, r_)
            prod = PO.verify(seed, com, ids, s_, r_)["ok"]
            po["verify_mismatch"] += int(mine != prod)
    # uniformity of the own derived order
    n_u = 20000
    pos = np.zeros((len(ids), len(ids)), int)
    for t in range(n_u):
        o = H.po_derive(rng.bytes(32).hex(), ids)
        for k, cid in enumerate(o):
            pos[ids.index(cid), k] += 1
    e = n_u / len(ids)
    chi = ((pos - e) ** 2 / e).sum(1)
    po["uniformity"] = dict(n_seeds=n_u, chi2_per_pub_max=float(chi.max()), chi2_per_pub_mean=float(chi.mean()),
                            dof=len(ids) - 1, note="chi2 of each PUB's slot histogram; dof 16, mean ~16 expected")
    out["pub_order"] = po

    # ------------------------------------------------------------------ 6 canary
    cn = dict(n=0, mismatch=0, n_fail=0)
    for cid in ("CALA", "CALB", "CALC", "CALD"):
        for s in H.SETTINGS:
            for N in (2048, 64, 8):
                cells = H.draw(H.cdf_of(L[f"{cid}|{s}"]), 20, N, rng)
                mine = H.canary_ok(cells, C.pats[cid])
                for t in range(20):
                    raw = cells[t].tobytes()
                    sf = dict(pubs=[dict(id=cid, cells_b64=base64.b64encode(raw).decode(),
                                         cells_sha256=hashlib.sha256(raw).hexdigest())])
                    r = RF.referee_canary(sf, reg)[cid]["ok"]
                    cn["n"] += 1
                    cn["mismatch"] += int(bool(mine[t]) != bool(r))
                    cn["n_fail"] += int(not r)
    out["canary"] = cn
    out["seconds"] = round(time.time() - t0, 1)
    out["summary"] = dict(rule_s_decision_mismatches=cmpr["cert_mismatch"] + cmpr["certkey_mismatch"] +
                          cmpr["npass_mismatch"] + cmpr["passes_mismatch"] + cmpr["indep_mismatch"] +
                          sum(cmpr["loose_alpha_mismatch"].values()),
                          order_guard_mismatch=og["flag_mismatch"], kfg_alarm_mismatch=kg["alarm_mismatch"],
                          pub_order_mismatch=po["commitment_mismatch"] + po["order_mismatch"] + po["verify_mismatch"],
                          canary_mismatch=cn["mismatch"])
    with open(os.path.join(H.OUT, "s2_compare.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out["summary"]), json.dumps({k: v for k, v in cmpr.items() if k != "by_N"}),
          json.dumps(og), json.dumps(kg), json.dumps(po["uniformity"]), out["seconds"])


if __name__ == "__main__":
    main()
