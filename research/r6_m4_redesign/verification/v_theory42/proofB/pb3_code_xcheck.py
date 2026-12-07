"""pb3_code_xcheck.py -- compare the PART rule module rule_v42_extras.py (read-only import, no bytecode written) with
this verifier's own implementation of rule (a), the exact null counts and the p-value, and with the statements of
THEOREM_v4_2.md PART B (B1.1, B2.3, B2.6, B2.12, B2.19, B2.23, outcome classes).

Usage: python -I -B pb3_code_xcheck.py <path to w14_campaign_v4_2/rule> out/pb3_code_xcheck.json
"""
import hashlib
import importlib.util
import json
import math
import sys
from fractions import Fraction

sys.dont_write_bytecode = True
import numpy as np

EXPECTED_SHA = "62f4793d1089d07b730ed8072ee333b4012917de13ecca79447b401cf72843fe"


def load(rule_dir):
    path = rule_dir.rstrip("/") + "/rule_v42_extras.py"
    b = open(path, "rb").read()
    sha = hashlib.sha256(b).hexdigest()
    spec = importlib.util.spec_from_file_location("rule_v42_extras_ro", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, sha


def own_block(c):
    mult = {}
    for v in c:
        if v:
            mult[v] = mult.get(v, 0) + 1
    return [0 if (v and mult[v] >= 2) else v for v in c]


def own_counts(c):
    m = [sum(1 for x in c if x == k) for k in range(1, 11)]
    e = [1] + [0] * 10
    for mm in m:
        for j in range(10, 0, -1):
            e[j] += e[j - 1] * mm
    return [sum((-1) ** (j - h) * math.comb(j, h) * e[j] * math.factorial(10 - j) for j in range(h, 11)) for h in range(11)]


def main(rule_dir, outpath):
    RX, sha = load(rule_dir)
    res = {"module_sha256": sha, "sha_matches_doc": sha == EXPECTED_SHA}
    rng = np.random.default_rng(int.from_bytes(hashlib.sha256(b"v_theory42/proofB/pb3").digest()[:8], "little"))
    ids = [f"T{i:02d}" for i in range(10)]
    mism = {"block": 0, "counts": 0, "p": 0, "M": 0, "status_counts": 0, "outcome": 0, "iff": 0}
    n = 0
    for trial in range(4000):
        sig = [int(x) for x in rng.permutation(10) + 1]
        mode = trial % 4
        if mode == 0:
            c = [int(x) for x in rng.integers(0, 11, size=10)]
        elif mode == 1:                       # near-correct with duplicates
            c = sig[:]
            for t in rng.choice(10, size=int(rng.integers(0, 4)), replace=False):
                u = rng.random()
                c[int(t)] = 0 if u < 0.3 else int(sig[int(rng.integers(0, 10))]) if u < 0.8 else int(rng.integers(1, 11))
        elif mode == 2:                       # attractor
            c = [1 if rng.random() < 0.5 else (int(rng.integers(1, 11)) if rng.random() < 0.6 else 0) for _ in range(10)]
        else:                                 # independent uniform permutation (H0-perm-like)
            c = [int(x) for x in rng.permutation(10) + 1]
        n += 1
        cert = {i: (v if v else None) for i, v in zip(ids, c)}
        tm = {i: s for i, s in zip(ids, sig)}
        b = RX.dup_key_block(cert)
        cp = own_block(c)
        if [b["cert"][i] for i in ids] != cp:
            mism["block"] += 1
        if RX.null_counts({i: v for i, v in zip(ids, cp)}) != own_counts(cp):
            mism["counts"] += 1
        st = RX.target_statuses_v42(cert, tm)
        rp = st["randomisation"]
        Nh = own_counts(cp)
        M = sum(1 for v, s in zip(cp, sig) if v and v == s)
        p = Fraction(sum(Nh[M:]), math.factorial(10))
        if rp["M_obs"] != M:
            mism["M"] += 1
        if Fraction(rp["p"]) != p:
            mism["p"] += 1
        r = sum(1 for v in cp if v)
        Fp = sum(1 for v, s in zip(cp, sig) if v and v != s)
        if (p <= Fraction(1, 10 ** 6)) != (Fp == 0 and r >= 8):
            mism["iff"] += 1
        blocked = [t for t in range(10) if c[t] and not cp[t]]
        fr = sum(1 for t in blocked if c[t] != sig[t])
        cr = sum(1 for t in blocked if c[t] == sig[t])
        if (st["n_false_removed"], st["n_correct_removed"], st["n_false"], st["n_correct"]) != (fr, cr, Fp, r - Fp):
            mism["status_counts"] += 1
        exp_out = ("failure-false-certification" if Fp else "success" if r - Fp == 10 else "partial" if r - Fp
                   else "no-conclusion")
        if st["outcome"] != exp_out:
            mism["outcome"] += 1
    res["random_trials"] = n
    res["mismatches"] = mism

    # X_B / doc example: sigma = identity, targets 1-8 correct, 9 and 10 both certified with key 9
    cert = {i: v for i, v in zip(ids, [1, 2, 3, 4, 5, 6, 7, 8, 9, 9])}
    tm = {i: v for i, v in zip(ids, range(1, 11))}
    st = RX.target_statuses_v42(cert, tm)
    res["J_and_DUP_example"] = dict(outcome=st["outcome"], duplicate_flag=st["duplicate_flag"],
                                    n_false_removed=st["n_false_removed"], n_correct_removed=st["n_correct_removed"],
                                    p=st["randomisation"]["p"])
    res["J_and_DUP_example_ok"] = (st["outcome"] == "partial" and st["duplicate_flag"] and st["n_false_removed"] == 1
                                   and st["n_correct_removed"] == 1 and Fraction(st["randomisation"]["p"]) == Fraction(2, math.factorial(10)))
    res["note_outcome_label"] = ("module outcome for a DUP campaign with all remaining certifications correct is the plain "
                                 "'partial' (no DUPLICATE_KEY qualifier in the outcome string; the flag is a separate field)")
    res["all_ok"] = res["sha_matches_doc"] and not any(mism.values()) and res["J_and_DUP_example_ok"]
    with open(outpath, "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"all_ok": res["all_ok"], "mismatches": mism, "example": res["J_and_DUP_example"]}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
