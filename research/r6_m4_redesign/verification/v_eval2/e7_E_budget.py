"""e7_E_budget.py -- MILESTONE E: independent recomputation of the campaign-v3 QPU budget INCLUDING calibration shots.
Model (R5 / SPEC section 6, ASSUMPTION): usage = n_subjobs x overhead + sum over PUBs of shots x (rep_delay + duration).
  base:        overhead 2 s, rep_delay 250 us, duration = own K-median ASAP schedule of each file (e4)
  pessimistic: overhead 5 s, rep_delay 500 us, duration = own pessimistic schedule (K-slow timings + barrier at every
               stage + t_ff latency on every older-bit conditional) of each file (e4)
  sub-jobs:    'one' = one sub-job per job; 'per_pub' = one sub-job per PUB
Jobs and shot counts are read from campaign_v3.json (protocol.jobs, calibration.N_A / N_B, rule_NT grid, cap).
Every allowed path is enumerated; criterion E needs the worst allowed path <= 480 s (80 % of 600 s) on the 'one' basis;
the other three variants are reported (and also checked)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ev2lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CAMP = json.load(open(L.ROOT + "/w7_campaign/campaign_v3.json"))
E4 = json.load(open(HERE + "/out/e4_laws.json"))


def durations(kind):
    d = {}
    for f in L.IDS:
        r = E4["per_law"][f"{f}|K-median"]
        d[f] = (r["duration_us"] if kind == "base" else r["duration_pess_kslow_us"]) * 1e-6
    for c in ("CALA", "CALB"):
        r = E4["calibration"][f"{c}|K-median"]
        d[c] = (r["duration_us"] if kind == "base" else r["duration_pess_us"]) * 1e-6
    return d


VAR = {"base": dict(oh=2.0, rep=250e-6), "pess": dict(oh=5.0, rep=500e-6)}


def job_cost(pubs, kind, sub):
    dur = durations(kind)
    v = VAR[kind]
    n_sub = 1 if sub == "one" else len(pubs)
    return n_sub * v["oh"] + sum(n * (v["rep"] + dur[c]) for c, n in pubs)


def jobs(NT):
    pj = CAMP["protocol"]["jobs"]
    J = {k: [(c, n) for c, n in pj[k]["pubs"]] for k in ("P1", "P2", "P3", "A", "A2")}
    nb = CAMP["calibration"]["N_B"]
    J["B"] = [(f, NT) for f in L.IDS] + [("CALA", nb), ("CALB", nb)]
    J["C"] = list(J["B"])
    return J


def path_cost(names, NT, kind, sub):
    J = jobs(NT)
    return sum(job_cost(J[n], kind, sub) for n in names), sum(n for nm in names for _, n in J[nm])


def main():
    grid = CAMP["protocol"]["rule_NT"]["grid"]
    cap = CAMP["protocol"]["cap"]["static"]
    probes = ["P1", "P2", "P3"]
    paths = []
    for N in grid:
        if N > cap:
            continue
        paths.append((f"A -> B({N})", probes + ["A", "B"], N))
        if N <= 8192:
            paths.append((f"A -> B({N}) -> C", probes + ["A", "B", "C"], N))
        if N >= 16384:
            paths.append((f"A -> A' -> B({N})", probes + ["A", "A2", "B"], N))
    paths.append(("STOP after A", probes + ["A"], 0))
    paths.append(("STOP after A'", probes + ["A", "A2"], 0))
    rows = []
    for nm, names, N in paths:
        r = dict(path=nm, N_T=N)
        for kind in ("base", "pess"):
            for sub in ("one", "per_pub"):
                c, shots = path_cost(names, N, kind, sub)
                r[f"{kind}_{sub}"] = c
                r["shots"] = shots
        cal = sum(n for nm2 in names for c2, n in jobs(N)[nm2] if c2.startswith("CAL"))
        r["calibration_shots"] = cal
        rows.append(r)
    worst = {k: max(rows, key=lambda r: r[k]) for k in ("base_one", "base_per_pub", "pess_one", "pess_per_pub")}
    # per-shot cost threshold on the worst allowed path (base overheads)
    wp = max(rows, key=lambda r: r["shots"])
    nsub_one = len(set(x for x in ["P1", "P2", "P3", "A", "A2", "B"]))
    J = jobs(wp["N_T"])
    nsub_pp = sum(len(J[n]) for n in ["P1", "P2", "P3", "A", "A2", "B"])
    thr_one = (480 - 2.0 * nsub_one) / wp["shots"] * 1e3
    thr_pp = (480 - 2.0 * nsub_pp) / wp["shots"] * 1e3
    # campaign values for comparison
    cv = {p["path"]: p for p in CAMP["budget"]["paths"]}
    cmp = []
    for r in rows:
        key = r["path"].replace("A' ", "A' ").replace("(", "(N_T=").replace(") -> C", ") -> C (diagnostic)")
        if key in cv:
            cmp.append(max(abs(r[k] - cv[key][k]) for k in ("base_one", "base_per_pub", "pess_one", "pess_per_pub")))
    # K-median protocol realised paths (e6 N_T histogram)
    e6 = json.load(open(HERE + "/out/e6_D.json"))
    hist = e6["protocol"]["K-median"]["NT_hist"]
    km = {}
    for k in ("base_one", "base_per_pub", "pess_one", "pess_per_pub"):
        tot, mx = 0.0, 0.0
        for n, cnt in hist.items():
            n = int(n)
            c = path_cost(probes + ["A", "B"], n, k.split("_")[0], "one" if k.endswith("one") else "per_pub")[0]
            tot += c * cnt
            mx = max(mx, c)
        km[k] = dict(mean=tot / sum(hist.values()), max=mx)
    res = dict(model="usage = n_subjobs x overhead + sum shots x (rep_delay + duration); ASSUMPTION (R5)",
               variants=VAR, durations_base_us={k: v * 1e6 for k, v in durations("base").items()},
               durations_pess_us={k: v * 1e6 for k, v in durations("pess").items()},
               paths=rows, worst={k: dict(path=v["path"], seconds=v[k], shots=v["shots"], calibration_shots=v["calibration_shots"]) for k, v in worst.items()},
               all_paths_all_variants_le_480=all(max(r["base_one"], r["base_per_pub"], r["pess_one"], r["pess_per_pub"]) <= 480 for r in rows),
               criterion_E_value_base_one=worst["base_one"]["base_one"],
               per_shot_ms_threshold_worst_path=dict(one=thr_one, per_pub=thr_pp, shots=wp["shots"]),
               max_abs_diff_vs_campaign_v3=max(cmp) if cmp else None, n_paths_compared=len(cmp),
               kmedian_protocol_qpu_s=km, cap=cap)
    L.dump(res, HERE + "/out/e7_E.json")
    for r in rows:
        print("%-24s shots %7d cal %6d | base %6.1f / %6.1f | pess %6.1f / %6.1f" % (
            r["path"], r["shots"], r["calibration_shots"], r["base_one"], r["base_per_pub"], r["pess_one"], r["pess_per_pub"]))
    print({k: (v["path"], round(v["seconds"], 1)) for k, v in res["worst"].items()})
    print("all <= 480:", res["all_paths_all_variants_le_480"], "per-shot threshold ms", thr_one, thr_pp,
          "diff vs campaign", res["max_abs_diff_vs_campaign_v3"], res["n_paths_compared"])
    print("K-median protocol", km)


if __name__ == "__main__":
    main()
