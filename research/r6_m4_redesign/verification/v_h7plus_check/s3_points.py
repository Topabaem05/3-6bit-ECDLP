"""s3_points.py -- checker: P(certify the true key) under rule S v3 (pinned rule_s_v3.RuleS, H-direct design) at the
58 H7 points (the 57 V-eval3 steep points read from v_eval3/out/e8_h7_aer.json + the boundary point the producer
added), and at the campaign N = 8,192 for the 36 keyed configs and the 3 KF configs.

Laws compared on COMMON random numbers (same uniforms, inverse CDF in natural cell order, T tables):
  dm    dmsim law of the own compiled circuit (out/laws/, == w8 laws_dmsim.npz exactly, s1_validate C)
  mine  empirical law of the checker's own Aer counts (s2_aer.py, 'ck' construction)
  prod  empirical law of the PRODUCER's Aer counts (v_h7plus/out/aer/<setting>/<label>/c*.npy) -- read only to compare
Per law: P, false certifications; per Aer law: dP = P(aer) - P(dm), paired table SE, delta-method shot SD and second
order finite-M bias (own derivation, from the dm tables), CI95 = dP - b2 +- 1.96 sqrt(SD^2 + SE^2).
Direct tables: Aer shots expanded from the counts, shuffled (own RNG), cut into floor(M/N) tables (<= T); compared with
the dm tables (Newcombe 95 %, Fisher exact).
KF (N = 8,192): rule S STOP (any certification or independence rejection) and KF-G alarm (pinned kfg_v41.kfg_log_e).
Run: python -I s3_points.py T T8192 WORKER NWORKERS [points|n8192|all]
"""
import glob
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cklib as K  # noqa: E402

sys.path.append(os.path.join(K.R6, "w13_campaign_v4_1", "protocol"))
PROD_AER = os.path.join(K.R6, "verification", "v_h7plus", "out", "aer")
MY_AER = os.path.join(HERE, "out", "aer")
OUTP = os.path.join(HERE, "out", "points")
OUT8 = os.path.join(HERE, "out", "n8192")


def seed_of(*parts):
    return int(hashlib.sha256(("ck|" + "|".join(map(str, parts))).encode()).hexdigest()[:15], 16)


def point_list():
    d = json.load(open(os.path.join(K.R6, "verification", "v_eval3", "out", "e8_h7_aer.json")))
    pts = []
    for r in d["runs"]:
        for c in r.get("curve", []):
            if 0.2 <= c["P_exact"] <= 0.9:
                pts.append((r["setting"], r["label"], int(c["N"]), "steep57"))
    assert len(pts) == 57
    pts.append(("K-median", "kat_k2", 1024, "boundary"))     # the producer's added boundary point (checked in s4)
    return pts


def law_dm(setting, label):
    name = "kf" if label == "kf" else "k" + label.split("_k")[1]
    return np.load(os.path.join(HERE, "out", "laws", f"{setting}__{name}.npy"))


def load_chunk(f):
    """own chunks: (16, 16) [u, v].  Producer chunks: flat (256,) indexed by the RECORD r = u + 16 v (ca bits 0-3,
    cb bits 4-7), so [u, v] = reshape(16, 16).T (checked: TVD to the dmsim law 0.007 vs 0.24 untransposed)."""
    a = np.load(f).astype(np.int64)
    if a.shape == (256,):
        a = a.reshape(16, 16).T
    assert a.shape == (16, 16)
    return a


def counts(root, setting, label):
    fs = sorted(glob.glob(os.path.join(root, setting, label, "c*.npy")))
    C = sum(load_chunk(f) for f in fs)
    return C, len(fs)


def crn_tables(laws, N, T, seed, chunk=250):
    """yield (d0, d1) per law for chunks of tables generated from the SAME uniforms."""
    Rr = K.rule_cached()
    n0, n1 = Rr.split_sizes(N)
    cdfs = []
    for L in laws:
        p = np.clip(np.asarray(L, float).ravel(), 0, None)
        c = np.cumsum(p / p.sum())
        c[-1] = 1.0
        cdfs.append(c)
    rng = np.random.default_rng(seed)
    for s in range(0, T, chunk):
        tc = min(chunk, T - s)
        U = rng.random((tc, N))
        off = (np.arange(tc) * 256)[:, None]
        out = []
        for c in cdfs:
            x = np.searchsorted(c, U, side="right")
            np.minimum(x, 255, out=x)
            d0 = np.bincount((x[:, :n0] + off).ravel(), minlength=tc * 256).reshape(tc, 256)
            d1 = np.bincount((x[:, n0:] + off).ravel(), minlength=tc * 256).reshape(tc, 256)
            out.append((d0, d1))
        yield out


def direct_tables(C, N, Tmax, seed):
    rng = np.random.default_rng(seed)
    cells = np.repeat(np.arange(256), np.asarray(C).ravel())
    rng.shuffle(cells)
    nt = min(Tmax, cells.size // N)
    X = cells[: nt * N].reshape(nt, N)
    n0, n1 = K.rule_cached().split_sizes(N)
    off = (np.arange(nt) * 256)[:, None]
    d0 = np.bincount((X[:, :n0] + off).ravel(), minlength=nt * 256).reshape(nt, 256)
    d1 = np.bincount((X[:, n0:] + off).ravel(), minlength=nt * 256).reshape(nt, 256)
    return d0, d1


def delta_terms(full_dm, ok, L, N):
    """own delta method from the dm tables: returns (var_per_shot_unbiased, b2_times_M)."""
    T = ok.size
    L = np.asarray(L, float).ravel()
    L = L / L.sum()
    P = ok.mean()
    m = L > 0
    A = ok[:, None] * full_dm                      # ok_t * n_tx
    a = A.mean(0)
    s2 = A.var(0, ddof=1)
    first = float((a[m] ** 2 / L[m]).sum())
    corr1 = float((s2[m] / (T * L[m])).sum())
    second = (N * P) ** 2
    corr2 = N * N * P * (1 - P) / T
    V = first - corr1 - second + corr2
    Bq = (ok[:, None] * full_dm * (full_dm - 1)).mean(0)
    b2M = 0.5 * (float((Bq[m] / L[m]).sum()) - N * (N - 1) * P)
    return V, b2M


def eval_point(setting, label, N, T, tag):
    from scipy.stats import fisher_exact
    key = int(label.split("_k")[1])
    Ldm = law_dm(setting, label)
    Cm, nm = counts(MY_AER, setting, label)
    Cp, npf = counts(PROD_AER, setting, label)
    laws = {"dm": Ldm, "mine": Cm / Cm.sum(), "prod": Cp / Cp.sum()}
    names = list(laws)
    ok = {k: [] for k in names}
    false = {k: 0 for k in names}
    full_dm = []
    t0 = time.time()
    for parts in crn_tables([laws[k] for k in names], N, T, seed_of("crn", setting, label, N)):
        for k, (d0, d1) in zip(names, parts):
            r = K.decide(d0, d1)
            ck = r[:, 0].astype(int)
            ok[k].append(ck == key)
            false[k] += int(((ck != 0) & (ck != key)).sum())
            if k == "dm":
                full_dm.append(d0 + d1)
    ok = {k: np.concatenate(v).astype(float) for k, v in ok.items()}
    full_dm = np.concatenate(full_dm).astype(float)
    V, b2M = delta_terms(full_dm, ok["dm"], Ldm, N)
    res = dict(setting=setting, label=label, N=N, set=tag, key_role=label.split("_k")[0], T=T,
               P_dm=float(ok["dm"].mean()), false_cert=false, delta_var_per_shot=V)
    for k, C in (("mine", Cm), ("prod", Cp)):
        M = int(C.sum())
        dif = ok[k] - ok["dm"]
        dP = float(dif.mean())
        se_tab = float(dif.std(ddof=1) / math.sqrt(T))
        sd_shot = math.sqrt(max(V, 0.0) / M)
        b2 = b2M / M
        se = math.sqrt(sd_shot ** 2 + se_tab ** 2)
        res[k] = dict(M=M, chunks=nm if k == "mine" else npf, P=float(ok[k].mean()), dP=dP, se_table=se_tab,
                      sd_shot=sd_shot, b2=b2, se_total=se, ci95=[dP - b2 - 1.96 * se, dP - b2 + 1.96 * se],
                      z=(dP - b2) / se if se > 0 else 0.0, discordant=int((dif != 0).sum()))
    # mine - prod on the same uniforms
    dd = ok["mine"] - ok["prod"]
    res["mine_minus_prod"] = dict(d=float(dd.mean()), se_table=float(dd.std(ddof=1) / math.sqrt(T)))
    # direct tables
    kdm = int(ok["dm"].sum())
    for k, C in (("mine", Cm), ("prod", Cp)):
        d0, d1 = direct_tables(C, N, T, seed_of("direct", k, setting, label, N))
        r = K.decide(d0, d1)
        ck = r[:, 0].astype(int)
        kk, nt = int((ck == key).sum()), len(ck)
        d, lo, hi = K.newcombe(kk, nt, kdm, T)
        fp = fisher_exact([[kk, nt - kk], [kdm, T - kdm]])[1]
        res[k]["direct"] = dict(T=nt, P=kk / nt, dP=d, newcombe95=[lo, hi], fisher_p=float(fp),
                                false_cert=int(((ck != 0) & (ck != key)).sum()))
    res["seconds"] = round(time.time() - t0, 1)
    return res


def eval_8192(setting, label, T):
    import kfg_v41 as KG
    N = 8192
    Ldm = law_dm(setting, label)
    Cm, _ = counts(MY_AER, setting, label)
    Cp, _ = counts(PROD_AER, setting, label)
    laws = {"dm": Ldm, "mine": Cm / Cm.sum(), "prod": Cp / Cp.sum()}
    names = list(laws)
    acc = {k: dict(ck=[], indep=[], kfg=[], LI=[]) for k in names}
    t0 = time.time()
    for parts in crn_tables([laws[k] for k in names], N, T, seed_of("crn8192", setting, label), chunk=100):
        for k, (d0, d1) in zip(names, parts):
            r = K.decide(d0, d1)
            acc[k]["ck"].append(r[:, 0].astype(int))
            acc[k]["LI"].append(r[:, 3])
            if label == "kf":
                acc[k]["kfg"].append(KG.kfg_log_e(d0, d1))
    thr2 = K.rule_cached().thr2
    out = dict(setting=setting, label=label, N=N, T=T)
    for k in names:
        ck = np.concatenate(acc[k]["ck"])
        LI = np.concatenate(acc[k]["LI"])
        o = dict(M=int((Cm if k == "mine" else Cp).sum()) if k != "dm" else None)
        if label == "kf":
            kg = np.concatenate(acc[k]["kfg"])
            o.update(P_cert_any=float((ck != 0).mean()), P_indep_reject=float((LI >= thr2).mean()),
                     P_stop=float(((ck != 0) | (LI >= thr2)).mean()), kfg_alarms=int((kg >= KG.threshold()).sum()),
                     kfg_logE_max=float(kg.max()), kfg_logE_mean=float(kg.mean()), LI_max=float(LI.max()))
        else:
            key = int(label.split("_k")[1])
            o.update(P=float((ck == key).mean()), n_fail=int((ck != key).sum()),
                     false_cert=int(((ck != 0) & (ck != key)).sum()))
        out[k] = o
    for k, C in (("mine", Cm), ("prod", Cp)):
        d0, d1 = direct_tables(C, N, T, seed_of("direct8192", k, setting, label))
        r = K.decide(d0, d1)
        ck = r[:, 0].astype(int)
        LI = r[:, 3]
        o = dict(T=len(ck))
        if label == "kf":
            kg = KG.kfg_log_e(d0, d1)
            o.update(P_stop=float(((ck != 0) | (LI >= thr2)).mean()), kfg_alarms=int((kg >= KG.threshold()).sum()),
                     kfg_logE_max=float(kg.max()))
        else:
            key = int(label.split("_k")[1])
            o.update(P=float((ck == key).mean()), false_cert=int(((ck != 0) & (ck != key)).sum()))
        out[k]["direct"] = o
    out["seconds"] = round(time.time() - t0, 1)
    return out


def main():
    T, T8 = int(float(sys.argv[1])), int(float(sys.argv[2]))
    w, W = int(sys.argv[3]), int(sys.argv[4])
    what = sys.argv[5] if len(sys.argv) > 5 else "all"
    os.makedirs(OUTP, exist_ok=True)
    os.makedirs(OUT8, exist_ok=True)
    jobs = []
    if what in ("points", "all"):
        pts = point_list()
        pts.sort(key=lambda p: -p[2])                 # big N first for load balance
        jobs += [("pt",) + p for p in pts]
    if what in ("n8192", "all"):
        jobs += [("n8", s, lab) for s in K.SETS3 for lab in K.LABELS + ["kf"]]
    mine = [j for i, j in enumerate(jobs) if i % W == w]
    for j in mine:
        if j[0] == "pt":
            _, s, lab, N, tag = j
            f = os.path.join(OUTP, f"{s}__{lab}__{N}.json")
            if os.path.exists(f):
                continue
            r = eval_point(s, lab, N, T, tag)
            K.dumpj(r, f)
            print(s, lab, N, "P_dm %.4f dP_mine %+.4f (sd %.4f) dP_prod %+.4f (sd %.4f) %ss" % (
                r["P_dm"], r["mine"]["dP"], r["mine"]["se_total"], r["prod"]["dP"], r["prod"]["se_total"],
                r["seconds"]), flush=True)
        else:
            _, s, lab = j
            f = os.path.join(OUT8, f"{s}__{lab}.json")
            if os.path.exists(f):
                continue
            r = eval_8192(s, lab, T8)
            K.dumpj(r, f)
            print(s, lab, 8192, {k: r[k] for k in ("dm", "mine", "prod")}, r["seconds"], flush=True)


if __name__ == "__main__":
    main()
