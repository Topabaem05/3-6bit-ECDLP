"""s3_nulls.py -- H5 null Monte Carlo with the OWN rule S v3 at the registered N_T = 8,192 (campaign_v4.json).

Null families (verdict):
  U            uniform law
  PM|<s>       product of the marginals of the target laws (s = K-median, K-layered), 10 keys x 1e4
  OK|<s>       data from the noisy circuit of key e (own DM laws), 9 settings, 10 keys x 1e4 each;
               a false certification is any certified key != e
  KF|<s>       the KF circuit's noisy law (own DM law), 9 settings x 1e5
Supplementary (reported, not part of the verdict):
  PMX|<s>      product-of-marginals nulls of the other 7 settings (1e4 each)
  KFAER|<s>    the producer's Aer KF counts (1e6 shots, normalised) as a non-dmsim KF law (3 settings, 2e4 each)
  KF0|<s>      the producer's diagnostic KF0 law (pure-identity control; key-free NON-product law, outside both
               classes) -- stress only (9 settings, 1e4 each)

Usage:  python -I s3_nulls.py run [workers]     (resumable: existing chunk files are skipped)
Each chunk = 5,000 tables, written to out/nulls/<family>__<setting>__c<i>.json (aggregates; key in key terms only).
"""
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

import h5lib as H

CH = 5000
NULLDIR = os.path.join(H.OUT, "nulls")
LI_BINS = np.arange(-600.0, 40.5, 1.0)
LE_BINS = np.arange(-600.0, 40.25, 0.5)


def campaign_N():
    c = json.load(open(H.CAMPAIGN))
    assert c["N_T"] == c["constants"]["N_T"] == 8192
    assert all(p["shots"] == c["N_T"] for j in c["jobs"] for p in j["pubs"] if p["role"] == "target")
    return int(c["N_T"])


def job_list():
    jobs = []
    jobs.append(("U", "uniform", 20))
    for s in ["K-median", "K-layered"]:
        jobs.append(("PM", s, 20))
    for s in H.SETTING_ORDER:
        jobs.append(("OK", s, 20))
    for s in H.SETTING_ORDER:
        jobs.append(("KF", s, 20))
    for s in H.SETTING_ORDER:
        if s not in ("K-median", "K-layered"):
            jobs.append(("PMX", s, 2))
    for s in ["K-median", "K-layered", "K-median-x1.5"]:
        jobs.append(("KFAER", s, 4))
    for s in H.SETTING_ORDER:
        jobs.append(("KF0", s, 2))
    out = []
    for fam, s, n in jobs:
        for i in range(n):
            out.append((fam, s, i))
    return out


def family_index(fam):
    return ["U", "PM", "OK", "KF", "PMX", "KFAER", "KF0"].index(fam)


def law_for(fam, s, i, laws):
    """returns (Q (256,), true key or 0)."""
    if fam == "U":
        return np.full(256, 1 / 256), 0
    if fam in ("PM", "PMX"):
        d = i % 10 + 1 if fam == "PM" else (i % 2) * 5 + 3   # PMX: keys 3 and 8 (2 chunks)
        P = laws["key%d|%s" % (d, s)]
        return np.outer(P.sum(1), P.sum(0)).ravel(), 0
    if fam == "OK":
        d = i % 10 + 1
        return laws["key%d|%s" % (d, s)].ravel(), d
    if fam == "KF":
        return laws["KF|" + s].ravel(), 0
    if fam == "KFAER":
        _, _, kfid = H.roles()
        a = np.load(os.path.join(H.ROOT, "w8_hdirect", "out", "aer_counts.npz"))
        C = a[kfid + "|" + s].astype(float).ravel()
        return C / C.sum(), 0
    if fam == "KF0":
        z = np.load(os.path.join(H.ROOT, "w8_hdirect", "out", "kf0_laws_dmsim.npz"))
        return z["KF0|" + s].ravel(), 0
    raise ValueError(fam)


def run_chunk(job):
    fam, s, i = job
    fn = os.path.join(NULLDIR, "%s__%s__c%02d.json" % (fam, s, i))
    if os.path.exists(fn):
        return fn
    t0 = time.time()
    me = H.MyRuleS3()
    laws = np.load(os.path.join(H.OUT, "laws_h5.npz"))
    N = campaign_N()
    n0, n1 = me.sizes(N)
    Q, d = law_for(fam, s, i, laws)
    ss = np.random.SeedSequence(entropy=20261207, spawn_key=(5, family_index(fam), H.SETTING_ORDER.index(s)
                                                             if s in H.SETTING_ORDER else 99, i))
    rng = np.random.default_rng(ss)
    full, c0, c1 = H.sample_tables(Q, N, CH, rng, n0)
    r = me.decide(full, c0, c1)
    T = CH
    ck = r["cert_key"]
    mn = r["minlog"].copy()
    if d:
        false = (ck != 0) & (ck != d)
        true_c = int((ck == d).sum())
        mn_wrong = np.delete(mn, d - 1, axis=1)
        pass_wrong = np.delete(r["passes"], d - 1, axis=1)
    else:
        false = ck != 0
        true_c = 0
        mn_wrong = mn
        pass_wrong = r["passes"]
    wmax = mn_wrong.max(1)
    LI = r["LI"]
    res = dict(family=fam, setting=s, chunk=i, true_key=d, N=N, n0=n0, n1=n1, tables=T,
               false_cert=int(false.sum()), any_cert=int((ck != 0).sum()), true_cert=true_c,
               indep_reject=int((LI >= me.t2).sum()), wrong_key_passes_all_pairs=int(pass_wrong.any(1).sum()),
               max_log_EI=float(LI.max()), mean_log_EI=float(LI.mean()),
               max_wrong_key_min_logE=float(wmax.max()), mean_wrong_key_min_logE=float(wmax.mean()),
               q999_log_EI=float(np.quantile(LI, 0.999)), q999_wrong=float(np.quantile(wmax, 0.999)),
               hist_LI=np.histogram(np.clip(LI, LI_BINS[0], LI_BINS[-1] - 1e-9), LI_BINS)[0].tolist(),
               hist_wrong=np.histogram(np.clip(wmax, LE_BINS[0], LE_BINS[-1] - 1e-9), LE_BINS)[0].tolist(),
               thr=me.t1, seconds=round(time.time() - t0, 2), rule_prereg_sha256=me.prereg_sha)
    tmp = fn + ".tmp"
    json.dump(res, open(tmp, "w"))
    os.replace(tmp, fn)
    return fn


def main():
    os.makedirs(NULLDIR, exist_ok=True)
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    jobs = [j for j in job_list()
            if not os.path.exists(os.path.join(NULLDIR, "%s__%s__c%02d.json" % j))]
    print("chunks to run:", len(jobs), flush=True)
    import multiprocessing as mp
    ctx = mp.get_context("spawn")
    t0 = time.time()
    with ctx.Pool(workers) as pool:
        for k, fn in enumerate(pool.imap_unordered(run_chunk, jobs)):
            if (k + 1) % 10 == 0:
                print("%d/%d  %.0f s" % (k + 1, len(jobs), time.time() - t0), flush=True)
    print("done %.0f s" % (time.time() - t0))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "run":
        main()
    else:
        print(__doc__)
