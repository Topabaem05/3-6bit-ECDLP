"""v3proto.py -- V-eval3: own implementation of the registered campaign-v4 protocol (rev 1), written from
campaign_v4.json (jobs, shots, gate rules, job_b_validity incl. the strict replica rule, outcome table) and the
analyst/referee semantics stated there.  Per-shot rows are sampled in row order, so the order guard and the
t mod 8 < 2 split are applied exactly as registered.  Rule S v3 = own MyRuleS.

simulate(seed, T, jobA, jobB, rule, tfA=None, tfB=None) -> aggregate dict
  jobX: list of PUB dicts {role, shots, law (256), key (kat/target), pat (cal pattern cell)}
  tfX: optional row transform (pipeline-error injection) applied to the rows of every PUB of that job.
Outcome codes per trial: 'success', 'partial', 'failure-false-certification', 'no-conclusion'.
"""
import numpy as np

import v3lib as L

INV = L.INV


def campaign_jobs(campaign, laws, target_keys=None):
    """Build jobA, jobB PUB lists from campaign_v4.json.  laws: dict role-label -> 256 law with labels
    'target_k<d>', 'kat_k2', 'kat_k3', 'kf', 'CALA'.. .  The two KAT PUBs carry keys {2, 3} (which ID is which is
    irrelevant for i.i.d. simulation); the 10 target PUBs carry keys 1..10."""
    jobs = {j["name"]: j for j in campaign["jobs"]}
    out = {}
    for name in ("A", "B"):
        pubs = []
        kat_left = list(campaign["kat_key_set"])
        tgt_left = list(target_keys or L.KEYS)
        for p in jobs[name]["pubs"]:
            role, n = p["role"], int(p["shots"])
            if role == "kat":
                k = kat_left.pop(0)
                pubs.append(dict(role="kat", shots=n, key=k, law=laws[f"kat_k{k}"]))
            elif role == "target":
                k = tgt_left.pop(0)
                pubs.append(dict(role="target", shots=n, key=k, law=laws[f"target_k{k}"]))
            elif role == "kf":
                pubs.append(dict(role="kf", shots=n, law=laws["kf"]))
            elif role == "cal":
                pat = campaign["calibration"]["patterns"][p["id"]]
                pubs.append(dict(role="cal", shots=n, law=laws[p["id"]], pat=L.pattern_cell(pat), name=p["id"]))
        out[name] = pubs
    return out["A"], out["B"]


def _analyse_job(rng, T, pubs, rule, tf, z, frac):
    """sample and analyse one job for T trials -> per-PUB result dicts."""
    res = []
    for p in pubs:
        rows = L.sample_rows(rng, p["law"], p["shots"], T)
        if tf is not None:
            rows = tf(rows, p)
        og = L.order_guard_flags(rows, z, frac)
        r = dict(role=p["role"], og=og, key=p.get("key"))
        if p["role"] == "cal":
            cnt = np.zeros((T, 256), np.int64)
            for i in range(T):
                cnt[i] = np.bincount(rows[i], minlength=256)
            r["canary_ok"] = np.argmax(cnt, axis=1) == p["pat"]
        else:
            full, d0, d1 = L.split_counts(rows, rule.num, rule.den)
            dec = rule.decide(full, d0, d1)
            r["cert_rule"] = dec["cert_key"]                      # rule S decision before the order guard
            r["cert"] = np.where(og, 0, dec["cert_key"])          # analyst 'certified' (guard blocks)
            r["indep"] = dec["indep"]
            r["LI"] = dec["LI"]
        res.append(r)
    return res


def kat_verdict(cert, k):
    """0 PASS, 1 SWAP_ALARM, 2 PIPELINE_ERROR, 3 NOT_CERTIFIED."""
    v = np.full(cert.shape, 3)
    v[cert == k] = 0
    v[(cert == INV[k]) & (cert != k) & (cert != 0)] = 1
    v[(cert != 0) & (cert != k) & (cert != INV[k])] = 2
    return v


def simulate(seed, T, jobA, jobB, rule, tfA=None, tfB=None, z=8.0, frac=0.01):
    rng = np.random.default_rng(seed)
    A = _analyse_job(rng, T, jobA, rule, tfA, z, frac)
    stop_reasons = {}

    def add(name, mask):
        stop_reasons[name] = int(mask.sum())

    canary_fail = np.zeros(T, bool)
    swap = np.zeros(T, bool)
    pipe = np.zeros(T, bool)
    kf_alarm = np.zeros(T, bool)
    og_any = np.zeros(T, bool)
    allpass = np.ones(T, bool)
    kf_cert = np.zeros(T, bool)
    kf_ind = np.zeros(T, bool)
    kf_maxLI = -np.inf
    for r in A:
        og_any |= r["og"]
        if r["role"] == "cal":
            canary_fail |= ~r["canary_ok"]
        elif r["role"] == "kat":
            v = kat_verdict(r["cert"], r["key"])
            swap |= v == 1
            pipe |= v == 2
            allpass &= v == 0
        elif r["role"] == "kf":
            kf_cert |= r["cert_rule"] != 0
            kf_ind |= r["indep"]
            kf_alarm |= (r["cert_rule"] != 0) | r["indep"] | r["og"]
            kf_maxLI = max(kf_maxLI, float(r["LI"].max()))
    stop = canary_fail | swap | pipe | kf_alarm | og_any
    run_b = (~stop) & allpass
    add("canary", canary_fail)
    add("swap_alarm", swap)
    add("pipeline_error", pipe)
    add("kf_alarm", kf_alarm)
    add("order_guard", og_any)
    add("kat_not_certified_only", (~stop) & (~allpass))
    out = dict(T=T, stop_at_A=int((~run_b).sum()), stop_reasons=stop_reasons, kf_cert_A=int(kf_cert.sum()),
               kf_indep_A=int(kf_ind.sum()), kf_maxLI_A=kf_maxLI)
    outcome = np.array(["no-conclusion"] * T, dtype=object)
    nB = int(run_b.sum())
    out["n_B"] = nB
    per_key_ok = {k: 0 for k in L.KEYS}
    per_key_n = 0
    false_raw = 0
    false_valid = 0
    invalid = {}
    n_invalid = 0
    if nB:
        B = _analyse_job(rng, nB, jobB, rule, tfB, z, frac)
        cf = np.zeros(nB, bool)
        wrong = np.zeros(nB, bool)
        notc = np.zeros(nB, bool)
        kfa = np.zeros(nB, bool)
        ogn = np.zeros(nB, bool)
        n_ok = np.zeros(nB, int)
        n_false = np.zeros(nB, int)
        nt = 0
        for r in B:
            if r["role"] == "cal":
                cf |= ~r["canary_ok"]
                ogn |= r["og"]
            elif r["role"] == "kat":
                v = kat_verdict(r["cert"], r["key"])
                wrong |= (v == 1) | (v == 2)
                notc |= v == 3
                ogn |= r["og"]
            elif r["role"] == "kf":
                kfa |= (r["cert_rule"] != 0) | r["indep"] | r["og"]
                ogn |= r["og"]
            elif r["role"] == "target":
                nt += 1
                ok = r["cert"] == r["key"]
                fl = (r["cert"] != 0) & (r["cert"] != r["key"])
                n_ok += ok
                n_false += fl
                per_key_ok[r["key"]] += int(ok.sum())
        per_key_n = nB
        inval = cf | wrong | notc | kfa | ogn
        for nm, m in (("canary", cf), ("replica_kat_wrong_key", wrong), ("replica_kat_not_certified_strict", notc),
                      ("kf_replica_alarm", kfa), ("order_guard_non_target", ogn)):
            invalid[nm] = int(m.sum())
        n_invalid = int(inval.sum())
        false_raw = int(n_false.sum())
        false_valid = int(n_false[~inval].sum())
        oc = np.where(inval, "no-conclusion",
                      np.where(n_false > 0, "failure-false-certification",
                               np.where(n_ok == nt, "success", np.where(n_ok > 0, "partial", "no-conclusion"))))
        outcome[np.where(run_b)[0]] = oc
    out.update(n_invalid_B=n_invalid, invalid_reasons=invalid, false_cert_raw=false_raw,
               false_cert_valid=false_valid, per_key_correct=per_key_ok, per_key_n=per_key_n,
               outcomes={k: int((outcome == k).sum()) for k in ("success", "partial", "failure-false-certification",
                                                                  "no-conclusion")})
    return out


def merge(parts):
    tot = {}
    for p in parts:
        for k, v in p.items():
            if isinstance(v, dict):
                d = tot.setdefault(k, {})
                for kk, vv in v.items():
                    d[kk] = d.get(kk, 0) + vv
            elif k == "kf_maxLI_A":
                tot[k] = max(tot.get(k, -np.inf), v)
            else:
                tot[k] = tot.get(k, 0) + v
    return tot
