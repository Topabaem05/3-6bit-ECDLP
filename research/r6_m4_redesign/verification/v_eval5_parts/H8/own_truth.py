"""own_truth.py -- OWN ground truth of a chain workspace, in memory only, ID-free output.

For each target / KAT ID the true key is identified from the operator-side ISA circuit actually submitted
($WS/operator/isa/<ID>.qasm) with the own simulator (ownsim) -- physics, not the sealed map.  The analyst's decode
(certified keys) is compared with that truth; the own duplicate-key block, own campaign outcome and own exact
randomisation p-value are recomputed and compared with the referee's public outcome.json.  Only counts / booleans
are returned.
"""
from __future__ import annotations

import math
import os
import sys
from fractions import Fraction

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h8lib as L  # noqa: E402
import ownsim as S  # noqa: E402


def perm_tail(r, m, n=10):
    """#{tau in S_n : |{t in R : tau(t) = c_t}| >= m} for r certified targets with DISTINCT certified keys
    (own inclusion-exclusion: N_j = C(r, j) sum_i (-1)^i C(r - j, i) (n - j - i)!)."""
    tot = 0
    for j in range(m, r + 1):
        Nj = math.comb(r, j) * sum((-1) ** i * math.comb(r - j, i) * math.factorial(n - j - i) for i in range(r - j + 1))
        tot += Nj
    return tot


def own_p(n_correct, r):
    if r == 0:
        return Fraction(1)
    return Fraction(perm_tail(r, n_correct), math.factorial(10))


def dup_block(cert):
    """cert: {target: key or 0}; keys certified by >= 2 targets are blocked for all of them."""
    cnt = {}
    for k in cert.values():
        if k:
            cnt[k] = cnt.get(k, 0) + 1
    out, blocked = {}, []
    for t, k in cert.items():
        if k and cnt[k] >= 2:
            out[t] = 0
            blocked.append(t)
        else:
            out[t] = k
    return out, blocked


_KEY_CACHE = {}          # in memory only: sha256(ISA text) -> identified key (never written)


def true_keys(ws, ids):
    import hashlib
    import qiskit.qasm3 as Q3
    ideal = {d: S.ideal_law(d) for d in range(1, 11)}
    out = {}
    for cid in ids:
        txt = open(os.path.join(ws, "operator", "isa", f"{cid}.qasm")).read()
        h = hashlib.sha256(txt.encode()).hexdigest()
        if h not in _KEY_CACHE:
            P = S.law_of(Q3.loads(txt))
            best = min(ideal, key=lambda d: S.tvd(P, ideal[d]))
            _KEY_CACHE[h] = best if S.tvd(P, ideal[best]) < 1e-6 else None
        out[cid] = _KEY_CACHE[h]
    return out


def check_ws(ws):
    import json
    cfg = L.loadj(os.path.join(ws, "run_config.json"))
    camp_path = cfg["campaign"] if os.path.isabs(cfg["campaign"]) else os.path.join(cfg["r6_dir"], cfg["campaign"])
    camp = L.loadj(camp_path)
    tids = [str(p["id"]) for j in camp["jobs"] if j["name"] == "B" for p in j["pubs"] if p["role"] == "target"]
    o = L.loadj(os.path.join(ws, "publish", "outcome.json")) if os.path.exists(os.path.join(ws, "publish", "outcome.json")) else None
    dp = os.path.join(ws, "analyst_B", "out", "decode_B.json")
    res = dict(reported_outcome=(o or {}).get("outcome"), reported_correct=(o or {}).get("n_certified_correct"),
               reported_false=(o or {}).get("n_false_reported"))
    if not os.path.exists(dp):
        res["decode_B_present"] = False
        return res
    dec = json.load(open(dp))
    tk = true_keys(ws, tids)
    cert = {t: (int(dec["tables"][t]["cert_key"]) if dec["tables"][t].get("certified") else 0) for t in tids}
    raw_false = sum(1 for t in tids if cert[t] and cert[t] != tk[t])
    after, blocked = dup_block(cert)
    n_ok = sum(1 for t in tids if after[t] and after[t] == tk[t])
    n_false = sum(1 for t in tids if after[t] and after[t] != tk[t])
    r = sum(1 for t in tids if after[t])
    p = own_p(n_ok, r)
    trail_valid = None
    if o and o.get("psi_phase"):
        trail_valid = o["psi_phase"].get("validity") in ("VALID", "VALID_WITH_WARNING") and \
            o["psi_phase"].get("gate_action") == "RUN_B"
    if trail_valid is False or (o and o["outcome"] == "no-conclusion" and o.get("reason", "").startswith("job B INVALID")):
        own_outcome = "no-conclusion"
    elif n_false:
        own_outcome = "failure-false-certification"
    elif n_ok == len(tids):
        own_outcome = "success"
    elif n_ok:
        own_outcome = "partial (DUPLICATE_KEY)" if blocked else "partial"
    else:
        own_outcome = "no-conclusion"
    res.update(decode_B_present=True, truth_keys_bijection=sorted(v for v in tk.values() if v) == list(range(1, 11)),
               own_raw_false_v41=raw_false, own_blocked=len(blocked), own_correct=n_ok, own_false_after_block=n_false,
               own_r=r, own_p=str(p), own_p_float=float(p), own_outcome=own_outcome,
               outcome_agrees=(own_outcome == res["reported_outcome"]) if trail_valid is not False else
               (res["reported_outcome"] == "no-conclusion"))
    if o and o.get("randomisation"):
        res["reported_p"] = o["randomisation"].get("p")
        res["p_agrees"] = (o["randomisation"].get("p") == f"{p.numerator}/{p.denominator}") or \
            (o["randomisation"].get("p") == str(p))
    return res


if __name__ == "__main__":
    print(check_ws(sys.argv[1]))
