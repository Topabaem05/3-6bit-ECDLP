"""s3_h3.py -- H3: end-to-end Monte Carlo of the registered v4.2 decision path (engine.py) on own exact laws.

usage: s3_h3.py <scenario> <n_trials> [family=honest] [chunk=100]
Writes out/s3_<family>_<scenario>.json (aggregate only; no ID, no key per ID).
"""
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
import h3h5lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def budget_check(setting):
    """Deterministic R5 usage of every counted job vs its registered cap (registered durations and own durations)."""
    reg = json.load(open(L.REG))
    b = reg["budget"]
    z = np.load(os.path.join(HERE, "laws", "laws_own.npz"))
    s1 = json.load(open(os.path.join(HERE, "out", "s1_laws.json")))
    caps = b["caps"]
    jobs = {"P1": [("PRB_ALIGN", 2048), ("PRB_PAT", 512), ("PRB_PATC", 1024)],
            "PRE": [(p["id"], int(p["shots"])) for p in reg["calibration_prejob"]["pubs"]],
            "A": [(p["id"], int(p["shots"])) for j in reg["jobs"] if j["name"] == "A" for p in j["pubs"]],
            "B": [(p["id"], int(p["shots"])) for j in reg["jobs"] if j["name"] == "B" for p in j["pubs"]]}
    roles = {p["id"]: p["role"] for j in reg["jobs"] for p in j["pubs"]}
    from s1_laws import circuits  # noqa: E402
    own_dur = {}
    for c in circuits():
        own_dur[c["id"]] = L.schedule_duration(L.parse_qasm(c["path"]), L.SETTINGS[setting])
    out = {}
    for model in ("base", "pess"):
        M = b["models"][model]
        for src in ("registered", "own"):
            for j, pubs in jobs.items():
                lst = []
                for cid, n in pubs:
                    if src == "registered":
                        if cid in b["durations_us_by_id"]:
                            d = b["durations_us_by_id"][cid][model] * 1e-6
                        else:
                            d = b["durations_us"][roles[cid]][model] * 1e-6
                    else:
                        d = own_dur[cid]
                    lst.append((n, d))
                use = L.r5_usage(lst, M, overhead_per_pub=True)
                cap = caps[j]
                out[f"{model}|{src}|{j}"] = dict(usage_per_pub_overhead_s=round(use, 3), cap_s=cap,
                                                 within_cap=bool(use <= cap),
                                                 within_capB_min=bool(use <= b["capB_min_s"]) if j == "B" else None)
    # aggregated by role only (no per-file-ID values are written)
    rl = {c["id"]: c["role"] for c in circuits()}
    agg = {}
    for cid, v in own_dur.items():
        a = agg.setdefault(rl[cid], [math.inf, -math.inf])
        a[0], a[1] = min(a[0], v * 1e6), max(a[1], v * 1e6)
    out["own_durations_us_by_role_min_max"] = {k: [round(x, 3) for x in v] for k, v in sorted(agg.items())}
    return out


def main():
    scen = sys.argv[1]
    n = int(sys.argv[2])
    fam = sys.argv[3] if len(sys.argv) > 3 else "honest"
    chunk = int(sys.argv[4]) if len(sys.argv) > 4 else 100
    t0 = time.time()
    reg_sha0 = L.sha256_file(L.REG)
    import hashlib
    base = int(hashlib.sha256(f"{scen}|{fam}|v_eval5_H3H5".encode()).hexdigest()[:8], 16)
    seeds = np.random.SeedSequence(base).spawn((n + chunk - 1) // chunk)
    args = [(scen, fam, min(chunk, n - i * chunk), seeds[i]) for i in range(len(seeds))]
    with Pool(14) as pool:
        parts = pool.starmap(E.run_chunk, args, chunksize=1)
    agg = E.merge(parts)
    pv = agg.pop("pvals_r_M_tailnum")
    n10 = math.factorial(10)
    # p-value distribution summary under this family
    from fractions import Fraction
    levels = [Fraction(1, n10), Fraction(2, n10), Fraction(1, 10 ** 6), Fraction(1, 10 ** 5), Fraction(1, 10 ** 4),
              Fraction(1, 10 ** 3), Fraction(1, 100), Fraction(1, 20), Fraction(1, 10), Fraction(1, 2)]
    pdist = {f"{float(a):.6g}": int(sum(1 for r, m, num in pv if num <= a * n10)) for a in levels}
    rm = {}
    for r, m, num in pv:
        k = f"r={r},M={m}"
        rm[k] = rm.get(k, 0) + 1
    res = dict(script="s3_h3.py", scenario=scen, family=fam, n_trials=n, seconds=round(time.time() - t0, 1),
               registration_sha256_start=reg_sha0, registration_sha256_end=L.sha256_file(L.REG),
               P_success=agg["n_success"] / n, P_success_wilson95=wilson(agg["n_success"], n),
               aggregate=agg, n_valid_jobB_reported=len(pv), p_value_counts_at_or_below=pdist, r_M_counts=rm,
               budget_r5=budget_check(scen) if fam.startswith("honest") else None)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    json.dump(res, open(os.path.join(HERE, "out", f"s3_{fam}_{scen}.json"), "w"), indent=1)
    short = {k: res[k] for k in ("scenario", "family", "n_trials", "seconds", "P_success", "P_success_wilson95")}
    short.update({k: agg[k] for k in ("outcomes", "reported_false", "ruleS_false_vs_datakey", "ruleS_any_cert",
                                      "raw_false_kat_A", "raw_false_kat_B", "raw_kf_cert_A", "raw_kf_cert_B",
                                      "dup_campaigns", "J", "J_and_DUP", "p_not_computed",
                                      "min_true_key_pair_margin", "max_wrong_key_minlogE", "kfg_max_A", "kfg_max_B",
                                      "probe_max_F8_e_hat", "probe_fail_F8")})
    print(json.dumps(short, indent=1))


if __name__ == "__main__":
    main()
