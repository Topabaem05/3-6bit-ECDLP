"""s4_nulls.py -- V-eval4 / H5: null Monte Carlo through the OWN v4.1 decision path.

One simulated campaign (setting s, i.i.d. rows, per-shot cells in row order, registered shots):
  PRE-JOB      not simulated -> treated as START (blocking only: assuming START can only raise the count)
  ISA audits   not simulated -> treated as clean (blocking only)
  Job A        KAT x2 (laws of keys 2, 3), KF (KF law), CALA..CALD (CAL laws)  -> own v4.1 gate:
               STOP on canary failure, SWAP_ALARM / PIPELINE_ERROR, KF alarm (rule-S certification before guard,
               independence reject, order guard), any order-guard flag in Job A, KF-G alarm; RUN_B iff both KATs PASS
  Job B        10 target slots with sealed keys 1..10 (memory only) + replica KATs + KF replica + CALA..CALD (2,048)
               + PUB order: own seed per campaign, own derive_order, honest operator (submitted = derived, returned =
               submitted) and own verify against the own commitment -> own v4.1 validity (strict replica rule, KF
               replica alarm, non-target order guard, KF-G on the replica, PUB-order check)
  Targets      four null families on the SAME skeleton (Job A + Job B non-target PUBs):
               U  uniform law on 256 cells
               P  product of the marginals of the slot key's noisy law (setting s)
               O  'other-key': the noisy law of the slot key d (setting s); a false certification = certifying j != d
               K  the noisy KF law (setting s)
               per target: certified (rule S v3 and no order-guard flag); FALSE iff certified key != sealed key;
               REPORTED iff Job A RUN_B and Job B VALID.
Usage:  python -I s4_nulls.py run <n_workers> [n_campaigns_per_setting] [chunk]     (resumable)
Outputs: out/nulls/<setting>__<chunk>.json (aggregates only).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h5lib as H  # noqa: E402

ND = os.path.join(H.OUT, "nulls")
FAM = ("U", "P", "O", "K")
_CTX = {}


def ctx():
    if not _CTX:
        reg, rsha = H.load_registration()
        pre, psha = H.load_prereg(reg)
        C = H.Campaign(reg, pre)
        L = H.load_laws()
        _CTX.update(C=C, L=L, rsha=rsha)
    return _CTX


def run_chunk(s, c, n):
    t0 = time.time()
    X = ctx()
    C, L = X["C"], X["L"]
    rng = np.random.default_rng(H.seed_of(f"nulls|{s}|{c}"))
    prng = np.random.default_rng(H.seed_of(f"po|{s}|{c}"))
    cdf = {k.split("|")[0]: H.cdf_of(v) for k, v in L.items() if k.endswith("|" + s)}
    st = dict(setting=s, chunk=c, n_campaigns=n)

    # -------------------------------------------------------------------------- Job A
    katA_keys = iter(C.kat_keys)            # in-memory sealed keys of the two KAT PUBs (arbitrary assignment)
    stop = dict(canary=np.zeros(n, bool), swap=np.zeros(n, bool), pipeline=np.zeros(n, bool),
                kf_cert=np.zeros(n, bool), kf_indep=np.zeros(n, bool), kf_og=np.zeros(n, bool),
                og_any=np.zeros(n, bool), kfg=np.zeros(n, bool))
    kat_pass = []
    kfgA_max = -np.inf
    for p in C.A["pubs"]:
        cells = H.draw(cdf[p["id"]] if p["role"] == "cal" else
                       cdf["KF"] if p["role"] == "kf" else None if p["role"] != "kat" else
                       cdf[f"key{(k := next(katA_keys))}"], n, int(p["shots"]), rng)
        if p["role"] == "cal":
            stop["canary"] |= ~H.canary_ok(cells, C.pats[p["id"]])
            og, _ = H.order_guard(cells, C.z, C.frac)
            stop["og_any"] |= og
            continue
        d = C.analyse_rule(cells)
        stop["og_any"] |= d["og"]
        if p["role"] == "kat":
            v = H.kat_verdict(d["cert_key_after"], k)
            stop["swap"] |= v == 1
            stop["pipeline"] |= v == 2
            kat_pass.append(v == 0)
        elif p["role"] == "kf":
            stop["kf_cert"] |= d["cert"]
            stop["kf_indep"] |= d["indep"]
            stop["kf_og"] |= d["og"]
            lk = H.kfg_log_e(d["c0"], d["c1"], C.lams)
            stop["kfg"] |= lk >= C.thr_kf
            kfgA_max = max(kfgA_max, float(lk.max()))
    any_stop = np.zeros(n, bool)
    for v in stop.values():
        any_stop |= v
    all_pass = np.logical_and.reduce(kat_pass) if len(kat_pass) == 2 else np.zeros(n, bool)
    run_b = all_pass & ~any_stop
    st["jobA"] = dict(run_b=int(run_b.sum()), kat_not_both_pass=int((~all_pass).sum()),
                      **{f"stop_{k}": int(v.sum()) for k, v in stop.items()}, kfg_A_max_logE=kfgA_max)

    # -------------------------------------------------------------------------- Job B skeleton
    inval = dict(canary=np.zeros(n, bool), replica_wrong=np.zeros(n, bool), replica_not_cert=np.zeros(n, bool),
                 kf_alarm=np.zeros(n, bool), og_non_target=np.zeros(n, bool), kfg=np.zeros(n, bool),
                 pub_order=np.zeros(n, bool))
    katB_keys = iter(C.kat_keys)
    kfgB_max = -np.inf
    target_pubs = []
    for p in C.B["pubs"]:
        if p["role"] == "target":
            target_pubs.append(p)
            continue
        if p["role"] == "cal":
            cells = H.draw(cdf[p["id"]], n, int(p["shots"]), rng)
            inval["canary"] |= ~H.canary_ok(cells, C.pats[p["id"]])
            og, _ = H.order_guard(cells, C.z, C.frac)
            inval["og_non_target"] |= og
            continue
        if p["role"] == "kat":
            k = next(katB_keys)
            d = C.analyse_rule(H.draw(cdf[f"key{k}"], n, int(p["shots"]), rng))
            v = H.kat_verdict(d["cert_key_after"], k)
            inval["replica_wrong"] |= (v == 1) | (v == 2)
            inval["replica_not_cert"] |= v == 3
        else:   # kf replica
            d = C.analyse_rule(H.draw(cdf["KF"], n, int(p["shots"]), rng))
            inval["kf_alarm"] |= d["cert"] | d["indep"] | d["og"]
            lk = H.kfg_log_e(d["c0"], d["c1"], C.lams)
            inval["kfg"] |= lk >= C.thr_kf
            kfgB_max = max(kfgB_max, float(lk.max()))
        inval["og_non_target"] |= d["og"]
    # PUB order: own seed / commitment / derivation / verification (honest operator)
    for t in range(n):
        seed = prng.bytes(32).hex()
        com = H.po_commitment(seed, C.B_ids)
        sub = H.po_derive(seed, C.B_ids)
        inval["pub_order"][t] = not H.po_verify(seed, com, C.B_ids, sub, list(sub))
    any_inv = np.zeros(n, bool)
    for v in inval.values():
        any_inv |= v
    valid = ~any_inv
    rep = run_b & valid
    st["jobB"] = dict(valid_all=int(valid.sum()), valid_given_run_b=int(rep.sum()),
                      **{f"invalid_{k}": int(v.sum()) for k, v in inval.items()}, kfg_B_max_logE=kfgB_max)
    assert len(target_pubs) == 10 and all(int(p["shots"]) == C.N_T for p in target_pubs)

    # -------------------------------------------------------------------------- null targets
    fam_out = {}
    for f in FAM:
        a = dict(n_tables=0, n_tables_reportable=0, raw_any_cert=0, raw_false_cert=0, guard_any_cert=0,
                 guard_false_cert=0, reported_any_cert=0, reported_false_cert=0, target_og_flags=0, indep_reject=0,
                 wrong_key_passes_all_pairs=0, any_key_passes_all_pairs=0, max_logEI=-np.inf,
                 max_wrong_min_logE=-np.inf, max_any_min_logE=-np.inf, correct_cert_after_guard=0,
                 max_og_margin=-np.inf, by_key_false=[0] * 10, by_key_max_wrong_min_logE=[-np.inf] * 10)
        for slot, p in enumerate(target_pubs):
            dkey = slot + 1                                   # in-memory sealed key of this slot
            if f == "U":
                cd = H.cdf_of(np.full(256, 1 / 256))
            elif f == "P":
                q = L[f"key{dkey}|{s}"]
                ma, mb = H.marg(q)
                cd = H.cdf_of(np.outer(ma[0], mb[0]).ravel())
            elif f == "O":
                cd = cdf[f"key{dkey}"]
            else:
                cd = cdf["KF"]
            d = C.analyse_rule(H.draw(cd, n, int(p["shots"]), rng))
            wrong = d["dhat"] != dkey
            Lw = np.delete(d["Lm"], dkey - 1, axis=1)
            a["n_tables"] += n
            a["n_tables_reportable"] += int(rep.sum())
            a["raw_any_cert"] += int(d["cert"].sum())
            a["raw_false_cert"] += int((d["cert"] & wrong).sum())
            a["guard_any_cert"] += int(d["cert_after"].sum())
            a["guard_false_cert"] += int((d["cert_after"] & wrong).sum())
            a["reported_any_cert"] += int((d["cert_after"] & rep).sum())
            fr = int((d["cert_after"] & wrong & rep).sum())
            a["reported_false_cert"] += fr
            a["by_key_false"][slot] += int((d["cert"] & wrong).sum())
            a["target_og_flags"] += int(d["og"].sum())
            a["indep_reject"] += int(d["indep"].sum())
            a["wrong_key_passes_all_pairs"] += int((Lw >= C.rs.thr1).any(1).sum())
            a["any_key_passes_all_pairs"] += int(d["passes"].any(1).sum())
            a["correct_cert_after_guard"] += int((d["cert_after"] & ~wrong).sum())
            a["max_logEI"] = max(a["max_logEI"], float(d["LI"].max()))
            a["max_wrong_min_logE"] = max(a["max_wrong_min_logE"], float(Lw.max()))
            a["max_any_min_logE"] = max(a["max_any_min_logE"], float(d["Lm"].max()))
            a["max_og_margin"] = max(a["max_og_margin"], float(d["og_margin"].max()))
            a["by_key_max_wrong_min_logE"][slot] = max(a["by_key_max_wrong_min_logE"][slot], float(Lw.max()))
        fam_out[f] = a
    st["families"] = fam_out
    st["rule_eta_iters_max"] = int(C.rs.n_iter_used)
    st["seconds"] = round(time.time() - t0, 2)
    st["registration_sha256"] = X["rsha"]
    os.makedirs(ND, exist_ok=True)
    tmp = os.path.join(ND, f".{s}__{c:03d}.tmp")
    with open(tmp, "w") as fh:
        json.dump(st, fh)
    os.replace(tmp, os.path.join(ND, f"{s}__{c:03d}.json"))
    return s, c, st["seconds"]


def _job(args):
    return run_chunk(*args)


def main(argv):
    if len(argv) < 2 or argv[0] != "run":
        print(__doc__)
        return
    nw = int(argv[1])
    per = int(argv[2]) if len(argv) > 2 else 10000
    chunk = int(argv[3]) if len(argv) > 3 else 250
    todo = []
    for s in H.SETTINGS:
        for c in range(per // chunk):
            if not os.path.exists(os.path.join(ND, f"{s}__{c:03d}.json")):
                todo.append((s, c, chunk))
    print(f"{len(todo)} chunks to run with {nw} workers", flush=True)
    t0 = time.time()
    if nw <= 1:
        for a in todo:
            print(_job(a), flush=True)
    else:
        import multiprocessing as mp
        with mp.get_context("spawn").Pool(nw) as pool:
            for i, r in enumerate(pool.imap_unordered(_job, todo)):
                print(i + 1, r, round(time.time() - t0, 1), flush=True)
    print("done", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
