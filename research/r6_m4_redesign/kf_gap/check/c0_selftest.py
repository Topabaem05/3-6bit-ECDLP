"""c0_selftest.py -- equivalence of the check's own code with the pinned / producer code (comparison only).

1. MyRuleS (own) vs pinned w9_rules3/rule_s_v3.py on sampled tables (honest, stressed, KF, product, small N).
2. W4 key-ordered laws vs the W8 delivered laws (unordered multiset match, no IDs written); honest class (ii) check.
3. own kfg_log_e vs mitigation m2_mc.kfg.
Usage: python -I -B c0_selftest.py out/c0_selftest.json
"""
import importlib.util
import json
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import clib as C  # noqa: E402


def load_pinned():
    p = os.path.join(C.R6, "w9_rules3", "rule_s_v3.py")
    assert C.sha256_file(p) == C.load_campaign()["pins"]["w9_rules3/rule_s_v3.py"]
    spec = importlib.util.spec_from_file_location("rule_s_v3_pinned_cmp", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.RuleS(os.path.join(C.R6, "w9_rules3", "prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)")


def load_mit_kfg():
    d = os.path.join(C.R6, "kf_gap", "mitigation")
    sys.path.insert(0, d)
    spec = importlib.util.spec_from_file_location("m2_mc_cmp", os.path.join(d, "m2_mc.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    sys.path.remove(d)
    return m.kfg


def main(out):
    t0 = time.time()
    res = {}
    mine = C.MyRuleS()
    pin = load_pinned()
    # --- statistic identity
    res["f_maxabs_diff"] = float(np.abs(mine.f - pin.f).max())
    res["b_pair_maxabs_diff"] = float(max(abs(mine.bpair[j, i] - pin.b[p]) for p, (j, i) in enumerate(pin.pairs)))
    rng = np.random.default_rng(C.seed_of("c0"))
    cases = []
    for setting in ("K-median", "K-good", "K-layered"):
        P, roles = C.laws(setting)
        for d in C.KEYS:
            cases.append((f"honest|{setting}|{d}", P[d - 1], 8192, 150))
        cases.append((f"KF|{setting}", roles["KF"], 8192, 300))
        for name, eps in (("copy_mul10", 0.4725), ("map2_8", 0.5), ("N1_copy", 0.2), ("vneg", 0.7)):
            for d in (1, 2, 3, 5, 8):
                cases.append((f"{name}|{eps}|{setting}|{d}", C.mix(P[d - 1], C.NAMED_MAPS[name], eps), 8192, 100))
            cases.append((f"{name}|{eps}|{setting}|KF", C.mix(roles["KF"], C.NAMED_MAPS[name], eps), 8192, 150))
    cases.append(("uniform", np.full(256, 1 / 256), 8192, 300))
    Pm, _ = C.laws("K-median")
    for N in (16, 64, 256, 1024):
        for d in (2, 9):
            cases.append((f"smallN{N}|{d}", Pm[d - 1], N, 300))
    tot = mism = 0
    dLI = dLm = 0.0
    near = 0
    per = []
    for tag, P, N, T in cases:
        d0, d1 = C.sample_counts(P, N, T, rng)
        a = mine.decide(d0, d1)
        b = pin.decide_batch(d0 + d1, d0, d1, return_pairs=False)
        mm = int((a["cert"] != b["cert_key"]).sum())
        li = float(np.abs(a["LI"] - b["log_EI"]).max())
        lm = float(np.abs(a["Lm"] - b["pair_min_log_e"]).max())
        nr = int(((np.abs(b["log_EI"] - pin.thr2) < 1e-6) | (np.abs(b["pair_min_log_e"] - pin.thr1) < 1e-6).any(1)).sum())
        tot += T
        mism += mm
        near += nr
        dLI, dLm = max(dLI, li), max(dLm, lm)
        per.append(dict(case=tag, N=N, T=T, mismatches=mm, max_abs_dLI=li, max_abs_dLm=lm,
                        n_cert_pinned=int((b["cert_key"] > 0).sum())))
    res["rule_s_equivalence"] = dict(tables=tot, decision_mismatches=mism, max_abs_dlogEI=dLI, max_abs_dpairmin=dLm,
                                     tables_within_1em6_of_threshold=near, per_case=per)
    # --- laws: W4 vs W8 (unordered multiset), class (ii)
    lawchk = {}
    for setting in ("K-median", "K-layered", "K-good"):
        P, _ = C.laws(setting)
        w8 = C.laws_w8_targets(setting)
        best = [float((0.5 * np.abs(P - q[None, :]).sum(1)).min()) for q in w8]
        hits = sorted(int(np.argmin(0.5 * np.abs(P - q[None, :]).sum(1))) + 1 for q in w8)   # multiset of keys only
        Ef = P @ mine.f.T
        lawchk[setting] = dict(n_w8_laws=len(w8), max_min_tvd=max(best),
                               key_multiset_of_w8_circuits=hits,
                               honest_fmax_equals_key=bool(all(int(np.argmax(Ef[d - 1])) + 1 == d for d in C.KEYS)),
                               min_honest_margin=float(min(np.sort(Ef[d - 1])[-1] - np.sort(Ef[d - 1])[-2] for d in C.KEYS)))
    P15 = C.laws_keyed_from_w8("K-median-x1.5")
    Ef = P15 @ mine.f.T
    lawchk["K-median-x1.5"] = dict(honest_fmax_equals_key=bool(all(int(np.argmax(Ef[d - 1])) + 1 == d for d in C.KEYS)))
    res["laws"] = lawchk
    # --- KF-G vs mitigation
    kfg_m = load_mit_kfg()
    mx = 0.0
    for setting in ("K-median", "K-good"):
        P, roles = C.laws(setting)
        for Q in (roles["KF"], C.mix(roles["KF"], C.NAMED_MAPS["N1_copy"], 0.2), P[4]):
            d0, d1 = C.sample_counts(Q, 8192, 200, rng)
            mx = max(mx, float(np.abs(C.kfg_log_e(d0, d1) - kfg_m(d0, d1)).max()))
    res["kfg_vs_mitigation_max_abs_diff"] = mx
    # --- noise transform sanity
    P, roles = C.laws("K-median")
    res["push_sum_err"] = float(max(abs(C.push(P[3], m).sum() - 1) for m in C.NAMED_MAPS.values()))
    res["push_2d_equals_1d"] = bool(all(np.allclose(C.push(P, m)[3], C.push(P[3], m)) for m in C.NAMED_MAPS.values()))
    res["seconds"] = time.time() - t0
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "rule_s_equivalence"}, indent=1))
    print({k: v for k, v in res["rule_s_equivalence"].items() if k != "per_case"})


if __name__ == "__main__":
    main(sys.argv[1])
