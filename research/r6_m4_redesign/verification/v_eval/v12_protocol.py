"""v12_protocol.py -- independent re-simulation of W5's pre-registered KAT-gated protocol (criterion D in the protocol
actually proposed for the campaign), on V-eval's own exact distributions of the delivered files.

Per trial: Job A (KAT k=2, k=3 at 4,096) -> W2 rule R decode -> verdicts (PASS / SWAP_ALARM / PIPELINE_ERROR /
NOT_CERTIFIED) -> N_T = campaign_tools.rule_NT(min eta_hat) (the pre-registered rule, imported) or A' (16,384, fresh
data, N_T >= 16,384) or STOP -> Job B (10 targets + 2 KAT replicas at N_T, one decode per table).
Scenarios: K-median, K-layered, K-median x1.5 / x2 / x2.5 (W5 degradation definition). 2,000 trials each.
Output: out/v12_protocol.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v12_protocol.py
"""
import json
import zlib
import os
import sys
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(R6, "w5_campaign", "user_tools"))
sys.path.insert(0, os.path.join(R6, "w2_decoder"))
import decoder as D  # noqa: E402
import campaign_tools as CT  # noqa: E402

EX = np.load(os.path.join(HERE, "out", "v2_exact.npz"))
K1, K2 = 2, 3
TR = 2000


def law(d, sc):
    Q = EX[f"H-direct|T5|4,4|{d}|{sc}"]
    return Q / Q.sum()


def verdicts(sc, N, rng):
    out = {}
    for k in (K1, K2):
        c = D.sample_counts(law(k, sc), N, TR, rng)
        r = D.decode_batch(c, 4, 4)
        dh, cert = r["d_hat"], r["certified_R"]
        v = np.where(cert & (dh == k), "PASS", np.where(cert & (dh == D.inverse_mod(k)), "SWAP_ALARM",
                     np.where(cert, "PIPELINE_ERROR", "NOT_CERTIFIED")))
        out[k] = (v, r["eta"][np.arange(TR), dh - 1])
    return out


res = {}
for sc in ("K-median", "K-layered", "K-median-x1.5", "K-median-x2", "K-median-x2.5"):
    rng = np.random.default_rng(zlib.crc32(sc.encode()))
    A = verdicts(sc, CT.N_A, rng)
    A2 = verdicts(sc, CT.N_A2, rng)
    NT = [None] * TR
    why = [None] * TR
    for t in range(TR):
        va, ea = A[K1][0][t], A[K2][0][t]
        if "SWAP_ALARM" in (va, ea) or "PIPELINE_ERROR" in (va, ea):
            why[t] = "STOP_alarm_A"
            continue
        if va == ea == "PASS":
            n = CT.rule_NT(min(A[K1][1][t], A[K2][1][t]))
            NT[t], why[t] = (n, "A") if n else (None, "STOP_rule_A")
            continue
        vb, eb = A2[K1][0][t], A2[K2][0][t]
        if "SWAP_ALARM" in (vb, eb) or "PIPELINE_ERROR" in (vb, eb):
            why[t] = "STOP_alarm_A2"
        elif vb == eb == "PASS":
            n = CT.rule_NT(min(A2[K1][1][t], A2[K2][1][t]))
            NT[t], why[t] = (max(n, CT.N_A2), "A2") if n else (None, "STOP_rule_A2")
        else:
            why[t] = "STOP_lowvis_A2"
    all10 = 0
    n_false = 0
    n_kat_wrong = 0
    proceed = 0
    cache = {}
    for t in range(TR):
        if NT[t] is None:
            continue
        proceed += 1
        N = NT[t]
        ok = True
        for d in range(1, 11):
            c = D.sample_counts(law(d, sc), N, 1, rng)
            r = D.decode_batch(c, 4, 4)
            cert, dh = bool(r["certified_R"][0]), int(r["d_hat"][0])
            if cert and dh != d:
                n_false += 1
            ok &= cert and dh == d
        for k in (K1, K2):
            r = D.decode_batch(D.sample_counts(law(k, sc), N, 1, rng), 4, 4)
            if r["certified_R"][0] and r["d_hat"][0] != k:
                n_kat_wrong += 1
                ok = False
        all10 += ok
    res[sc] = dict(trials=TR, p_all10_certified=all10 / TR, p_proceed=proceed / TR,
                   p_all10_given_proceed=(all10 / proceed) if proceed else None,
                   NT_hist=dict(Counter(str(x) for x in NT)), path_hist=dict(Counter(why)),
                   target_false_cert=n_false, kat_replica_wrong=n_kat_wrong)
    print(sc, json.dumps(res[sc]), flush=True)
json.dump(res, open(os.path.join(HERE, "out", "v12_protocol.json"), "w"), indent=1)
