"""e6_D_power.py -- MILESTONE D: certified recovery under K-median with OWN exact laws (e4: own schedule + vlib.DM) and
OWN rule-S code (ev2lib.MyRuleS, frozen prereg v2).
  (1) fixed N in {5120, 6144, 8192, 10240}: 10^4 trials per key (i.i.d. shots, index split) -> P(certify true key),
      P(certify wrong key), P(all 10 targets) (trial t paired across keys; keys are independent)
  (2) the registered campaign-v3 protocol (W7 campaign_v3.json), re-implemented here from the JSON description:
      Job A (KAT LK1 = key 2, LK2 = key 3, 8,192 shots each; CALA/CALB canary 8,192) -> verdicts with rule S
      -> N_T from mean KAT eta_hat (W2 decode_batch profile eta of the certified key) via the registered eta-threshold
      table, cap 40,960 -> optional A' (16,384, fresh) -> Job B (10 targets + 2 KAT replicas x N_T, canary 2,048).
      K-median: 10^4 protocol trials; K-layered: 2,000 (reported only).
Usage: python -I e6_D_power.py [threads]"""
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ev2lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CAMP = json.load(open(L.ROOT + "/w7_campaign/campaign_v3.json"))
KEYS = json.load(open(HERE + "/out/e3_C.json"))["summary"]["id_to_key"]
CHUNK = 4000


def decide_chunked(rs, full, d0, d1):
    outs = [rs.decide(full[i:i + CHUNK], d0[i:i + CHUNK], d1[i:i + CHUNK]) for i in range(0, len(full), CHUNK)]
    return {k: np.concatenate([o[k] for o in outs]) for k in ("cert_key", "n_pass", "log_EI", "d_hat")}


def fixed_job(args):
    fid, setting, N, T, seed = args
    laws = np.load(HERE + "/out/e4_laws.npz")
    Q = laws[f"{fid}|{setting}"]
    rs = L.MyRuleS()
    rng = np.random.default_rng(seed)
    full, d0, d1 = L.sample_tables(Q, N, T, rng)
    r = decide_chunked(rs, full, d0, d1)
    d = KEYS[fid]
    return fid, setting, N, (r["cert_key"] == d), (r["cert_key"] > 0) & (r["cert_key"] != d), float(np.median(r["log_EI"]))


def rule_NT(eta, cap):
    thr = {int(k): v for k, v in CAMP["protocol"]["rule_NT"]["eta_thresholds"].items()}
    for N in sorted(thr):
        if N > cap:
            break
        if eta >= thr[N]:
            return N
    return 0


def inv(k):
    return pow(int(k), -1, 11)


def verdict(cert_key, k):
    if cert_key == k:
        return "PASS"
    if cert_key == 0:
        return "NOT_CERTIFIED"
    if cert_key == inv(k):
        return "SWAP_ALARM"
    return "PIPELINE_ERROR"


def protocol_job(args):
    setting, T, seed = args
    sys.path.insert(0, L.ROOT + "/w2_decoder")
    import decoder as D
    laws = np.load(HERE + "/out/e4_laws.npz")
    cal = json.load(open(HERE + "/out/e4_laws.json"))["calibration"]
    rs = L.MyRuleS()
    rng = np.random.default_rng(seed)
    cap = CAMP["protocol"]["cap"]["static"]
    kat = {"LK1": KEYS["LK1"], "LK2": KEYS["LK2"]}
    calp = {c: L.uv_from_rec(np.array(cal[f"{c}|{setting if setting in ('K-median', 'K-layered') else 'K-median'}"]["p256"])) for c in ("CALA", "CALB")}
    expect = {"CALA": CAMP["design"]["calibration_circuits"]["CALA"]["expected_cell"],
              "CALB": CAMP["design"]["calibration_circuits"]["CALB"]["expected_cell"]}

    def canary(n):
        ok = np.ones(T, bool)
        for c in ("CALA", "CALB"):
            cnt = rng.multinomial(n, calp[c].ravel(), size=T)
            ok &= cnt.argmax(1) == expect[c]
        return ok

    def kat_round(n):
        v, eta = {}, {}
        for kid, k in kat.items():
            full, d0, d1 = L.sample_tables(laws[f"{kid}|{setting}"], n, T, rng)
            r = decide_chunked(rs, full, d0, d1)
            v[kid] = np.array([verdict(c, k) for c in r["cert_key"]])
            db = D.decode_batch(full.reshape(T, 16, 16), 4, 4)
            eta[kid] = np.asarray(db["eta"])[:, k - 1]
        return v, eta
    # Job A
    canA = canary(CAMP["calibration"]["N_A"])
    vA, eA = kat_round(8192)
    alarmA = np.zeros(T, bool)
    for kid in kat:
        alarmA |= np.isin(vA[kid], ["SWAP_ALARM", "PIPELINE_ERROR"])
    bothA = (vA["LK1"] == "PASS") & (vA["LK2"] == "PASS")
    NT = np.zeros(T, int)
    status = np.full(T, "", dtype=object)
    stopA = (~canA) | alarmA
    status[stopA] = "STOP_A"
    etaA = 0.5 * (eA["LK1"] + eA["LK2"])
    for t in np.where(~stopA & bothA)[0]:
        NT[t] = rule_NT(etaA[t], cap)
        status[t] = "B" if NT[t] else "STOP_A_TABLE"
    goA2 = ~stopA & ~bothA
    nA2 = int(goA2.sum())
    if nA2:
        v2, e2 = kat_round(16384)
        eta2 = 0.5 * (e2["LK1"] + e2["LK2"])
        for t in np.where(goA2)[0]:
            al = any(v2[kid][t] in ("SWAP_ALARM", "PIPELINE_ERROR") for kid in kat)
            both = all(v2[kid][t] == "PASS" for kid in kat)
            if al or not both:
                status[t] = "STOP_A2"
            else:
                n = rule_NT(eta2[t], cap)
                n = max(16384, n) if n else 0
                NT[t] = n if n and n <= cap else 0
                status[t] = "B_after_A2" if NT[t] else "STOP_A2_TABLE"
    # Job B
    inB = NT > 0
    allc = np.zeros(T, bool)
    per_key = {fid: np.zeros(T, bool) for fid in L.TARGETS}
    wrong = 0
    invalid = np.zeros(T, bool)
    for n in sorted(set(NT[inB].tolist())):
        idx = np.where(NT == n)[0]
        m = len(idx)
        okc = np.ones(m, bool)
        for c in ("CALA", "CALB"):
            cnt = rng.multinomial(CAMP["calibration"]["N_B"], calp[c].ravel(), size=m)
            okc &= cnt.argmax(1) == expect[c]
        rep_bad = np.zeros(m, bool)
        for kid, k in kat.items():
            full, d0, d1 = L.sample_tables(laws[f"{kid}|{setting}"], n, m, rng)
            ck = decide_chunked(rs, full, d0, d1)["cert_key"]
            rep_bad |= (ck > 0) & (ck != k)
        inv_ = rep_bad | ~okc
        invalid[idx] = inv_
        good = np.ones(m, bool)
        for fid in L.TARGETS:
            full, d0, d1 = L.sample_tables(laws[f"{fid}|{setting}"], n, m, rng)
            ck = decide_chunked(rs, full, d0, d1)["cert_key"]
            ok = (ck == KEYS[fid]) & ~inv_
            per_key[fid][idx] = ok
            wrong += int(((ck > 0) & (ck != KEYS[fid])).sum())
            good &= ok
        allc[idx] = good
    hist = {}
    for n in NT:
        hist[int(n)] = hist.get(int(n), 0) + 1
    st = {}
    for s in status:
        st[s] = st.get(s, 0) + 1
    return dict(setting=setting, T=T, p_all10=float(allc.mean()), p_all10_wilson=L.wilson(int(allc.sum()), T),
                per_key={f: float(v.mean()) for f, v in per_key.items()}, NT_hist=hist, status=st,
                p_A2=nA2 / T, false_cert_targets=wrong, targets_invalid=int(invalid.sum()),
                kat_A_verdicts={kid: {x: int((vA[kid] == x).sum()) for x in set(vA[kid].tolist())} for kid in kat},
                eta_A_mean=[float(np.min(etaA)), float(np.median(etaA)), float(np.max(etaA))])


def main():
    threads = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    t0 = time.time()
    res = dict(fixed={}, protocol={})
    jobs = []
    seed = 7000
    for N in (5120, 6144, 8192, 10240):
        for fid in L.TARGETS:
            jobs.append((fid, "K-median", N, 10000, seed))
            seed += 1
    with Pool(threads) as pool:
        out = pool.map(fixed_job, jobs)
        for N in (5120, 6144, 8192, 10240):
            rows = [o for o in out if o[2] == N]
            corr = np.array([o[3] for o in rows])
            wr = np.array([o[4] for o in rows])
            per = {o[0]: float(o[3].mean()) for o in rows}
            mn = min(per, key=per.get)
            allc = corr.all(0)
            res["fixed"][str(N)] = dict(trials_per_key=10000, per_key=per, min_p=per[mn], min_file=mn, min_key=KEYS[mn],
                                        min_p_wilson=L.wilson(int(round(per[mn] * 10000)), 10000),
                                        p_all10=float(allc.mean()), wrong_cert=int(wr.sum()),
                                        median_logEI={o[0]: o[5] for o in rows})
            print(N, res["fixed"][str(N)]["min_p"], mn, res["fixed"][str(N)]["p_all10"], "wrong", int(wr.sum()), flush=True)
        # protocol: K-median 10 x 1000 trials (different seeds), K-layered 4 x 500
        pj = [("K-median", 1000, 9100 + i) for i in range(10)] + [("K-layered", 500, 9300 + i) for i in range(4)]
        pout = pool.map(protocol_job, pj)
    for setting in ("K-median", "K-layered"):
        rows = [p for p in pout if p["setting"] == setting]
        T = sum(r["T"] for r in rows)
        allc = sum(r["p_all10"] * r["T"] for r in rows)
        per = {f: sum(r["per_key"][f] * r["T"] for r in rows) / T for f in L.TARGETS}
        hist, st, kv = {}, {}, {}
        for r in rows:
            for k, v in r["NT_hist"].items():
                hist[k] = hist.get(k, 0) + v
            for k, v in r["status"].items():
                st[k] = st.get(k, 0) + v
            for kid, dd in r["kat_A_verdicts"].items():
                for k, v in dd.items():
                    kv.setdefault(kid, {})[k] = kv.setdefault(kid, {}).get(k, 0) + v
        mn = min(per, key=per.get)
        res["protocol"][setting] = dict(trials=T, p_all10=allc / T, p_all10_wilson=L.wilson(int(round(allc)), T),
                                        per_key=per, min_p=per[mn], min_file=mn, NT_hist=hist, status=st,
                                        p_A2=sum(r["p_A2"] * r["T"] for r in rows) / T,
                                        false_cert_targets=sum(r["false_cert_targets"] for r in rows),
                                        targets_invalid=sum(r["targets_invalid"] for r in rows), kat_A_verdicts=kv)
        print(setting, res["protocol"][setting], flush=True)
    res["seconds"] = time.time() - t0
    L.dump(res, HERE + "/out/e6_D.json")


if __name__ == "__main__":
    main()
