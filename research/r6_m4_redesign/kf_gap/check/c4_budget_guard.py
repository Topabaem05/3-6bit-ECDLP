"""c4_budget_guard.py -- (1) budget arithmetic of v4 and of v4 + F-C (2 x 8,192 or 2 x 4,096 frame PUBs) from
campaign_v4.json's R5 model and caps rule; (2) firing rate of the registered order guard on i.i.d. rows (explicit
row sequences, honest and stressed laws), to justify leaving it out of c1/c3.
Usage: python -I -B c4_budget_guard.py out/c4_budget_guard.json"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import clib as C  # noqa: E402


def job_cost(pubs, b, model):
    m = b["models"][model]
    tot = m["overhead_s"] * len(pubs)
    for role, shots in pubs:
        dur = b["durations_us"]["cal" if role == "cal" else role][model] * 1e-6
        tot += shots * (m["rep_delay_s"] + dur)
    return tot


def caps(jobs, b):
    """registered caps rule: cap_j = floor(5 n_j + shots_j c*), caps sum to limit - safety."""
    target = b["limit_s"] - 10.0
    n = sum(len(p) for p in jobs.values())
    s = sum(sum(x[1] for x in p) for p in jobs.values())
    cstar = (target - 5.0 * n) / s
    return {k: math.floor(5 * len(p) + sum(x[1] for x in p) * cstar) for k, p in jobs.items()}, cstar


def main(outp):
    camp = C.load_campaign()
    b = camp["budget"]
    base = {j["name"]: [(p["role"], p["shots"]) for p in j["pubs"]] for j in camp["jobs"]}
    res = {}
    for name, nf, nshot in (("v4", 0, 0), ("F-C 2x8192", 10, 8192), ("F-C 2x4096", 10, 4096)):
        jobs = {k: list(v) for k, v in base.items()}
        if nf:
            if nshot != 8192:      # 2 x 4,096: the original target PUBs also drop to 4,096 (mitigation section 4.1)
                jobs["B"] = [(r, (4096 if r == "target" else s)) for r, s in jobs["B"]]
            jobs["B"] += [("target", nshot)] * nf
        cost = {m: {k: job_cost(v, b, m) for k, v in jobs.items()} for m in ("base", "pess")}
        cp, cstar = caps(jobs, b)
        res[name] = dict(cost_base={k: round(v, 2) for k, v in cost["base"].items()},
                         cost_pess={k: round(v, 2) for k, v in cost["pess"].items()},
                         path_AB_pess=round(sum(cost["pess"].values()), 2),
                         path_AB_base=round(sum(cost["base"].values()), 2),
                         caps=cp, caps_sum=sum(cp.values()), c_star_ms=round(cstar * 1e3, 4),
                         pess_within_caps=all(cost["pess"][k] <= cp[k] for k in cp),
                         per_shot_pess_ms=round((b["models"]["pess"]["rep_delay_s"] +
                                                 b["durations_us"]["target"]["pess"] * 1e-6) * 1e3, 4))
    res["registered_caps_v4"] = {j["name"]: j["max_execution_time_s"] for j in camp["jobs"]}
    res["registered_c_star_ms"] = b["c_star_ms"]
    # ---- order guard on explicit i.i.d. sequences
    g = camp["order_guard"]
    z, frac = g["z"], g["frac"]

    def flag(cells):
        N = len(cells)
        f = False
        stat = []
        for arr in (cells, cells >> 4, cells & 15):
            A = int(np.count_nonzero(arr[1:] == arr[:-1]))
            c = np.bincount(arr).astype(float)
            E = float((c * (c - 1)).sum() / N)
            thr = E + z * math.sqrt(E + 1.0) + frac * N
            f = f or A > thr
            stat.append((A - E) / math.sqrt(E + 1.0))
        return f, max(stat)

    rng = np.random.default_rng(C.seed_of("c4|guard"))
    P, roles = C.laws("K-median")
    laws = {"honest_d5": P[4], "KF": roles["KF"], "CALA": roles["CALA"],
            "copy_mul10_0.47_d1": C.mix(P[0], C.NAMED_MAPS["copy_mul10"], 0.47),
            "vneg_0.7_d4": C.mix(P[3], C.NAMED_MAPS["vneg"], 0.7)}
    og = {}
    for name, Q in laws.items():
        Q = Q / Q.sum()
        nf, mx = 0, -1e9
        for _ in range(400):
            cells = rng.choice(256, size=8192, p=Q)
            f, s = flag(cells)
            nf += f
            mx = max(mx, s)
        og[name] = dict(sequences=400, flags=nf, max_standardised_excess=round(mx, 3))
    res["order_guard_iid"] = og
    with open(outp, "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
