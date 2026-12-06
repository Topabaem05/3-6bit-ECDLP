"""s2_budget.py -- campaign v3 QPU-time arithmetic (MILESTONE criterion E) under the R5 model (ASSUMPTION):
    usage = n_subjobs x overhead + sum_PUB shots x (rep_delay + circuit duration)
Variants: base (rep 250 us, 2 s/sub-job, K-median ASAP durations) and pessimistic (rep 500 us, 5 s/sub-job, K-slow +
branch-latency durations 104-106 us), each with one sub-job per job and one sub-job per PUB.
Every job is listed with its circuits and shots (probes P1-P3, A with MCM calibration, A', B with calibration, C).
Paths: every N_T of the grid up to the cap, with / without A', STOP paths, C paths (C only if N_T <= 8,192).
Choice of the static cap: the largest grid N_T for which the worst allowed path is <= 480 s in all four variants.
Also: per-shot cost at which the worst allowed path (and the nominal path) would exceed 480 s, the IBM quick formula,
the dynamic budget guard (probe-measured a, c -> cap), and max_execution_time defaults.
Output: out/s2_budget.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s2_budget.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w7lib as L  # noqa: E402

DB, DP = L.durations()
VARS = {"base_one": (L.BASE, False), "base_per_pub": (L.BASE, True), "pess_one": (L.PESS, False), "pess_per_pub": (L.PESS, True)}


def costs(jobs):
    return {k: L.path_cost(jobs, v, pp, DB, DP) for k, (v, pp) in VARS.items()}


def describe(jobs):
    return [dict(name=j["name"], pubs=[dict(circuit=c, shots=s) for c, s in j["pubs"]], shots=sum(s for _, s in j["pubs"]),
                 cost_s={k: L.path_cost([j], v, pp, DB, DP) for k, (v, pp) in VARS.items()}) for j in jobs]


res = dict(model="usage = n_subjobs x overhead + sum shots x (rep_delay + circuit duration) (R5/IBM estimate; ASSUMPTION)",
           variants=dict(base=dict(rep_delay_us=250, overhead_s=2, durations="K-median ASAP (61.2-62.5 us; CAL 9.9-10.1 us)"),
                         pess=dict(rep_delay_us=500, overhead_s=5,
                                   durations="K-slow + barriers + t_ff on old-bit conditionals (104.4-106.0 us; CAL 29.1-29.3 us)")),
           durations_us=dict(base={k: v * 1e6 for k, v in DB.items()}, pess={k: v * 1e6 for k, v in DP.items()}))

# ---------------------------------------------------------------- cap selection
cap_rows = []
for cap in L.NT_GRID:
    worst = L.jobs_for_path(cap, True)
    c = costs(worst)
    cap_rows.append(dict(cap=cap, shots=L.n_shots(worst), **{k: round(v, 2) for k, v in c.items()},
                         all_le_480=all(v <= L.E_LIMIT_S for v in c.values())))
cap_ok = max(r["cap"] for r in cap_rows if r["all_le_480"])
res["cap_selection"] = dict(rows=cap_rows, largest_cap_all_variants_le_480=cap_ok, chosen=L.N_CAP_STATIC,
                            consistent=cap_ok == L.N_CAP_STATIC)
print("cap rows:")
for r in cap_rows:
    print(" ", r)
print("largest cap with all four variants <= 480 s:", cap_ok, "(w7lib N_CAP_STATIC =", L.N_CAP_STATIC, ")")

# ---------------------------------------------------------------- paths
paths = {}
for n in [x for x in L.NT_GRID if x <= L.N_CAP_STATIC]:
    paths[f"A -> B(N_T={n})"] = L.jobs_for_path(n, False)
    if n >= L.N_A2:
        paths[f"A -> A' -> B(N_T={n})"] = L.jobs_for_path(n, True)
    if n <= L.C_MAX_NT:
        paths[f"A -> B(N_T={n}) -> C (diagnostic)"] = L.jobs_for_path(n, False, with_C=True)
paths["STOP after A (alarm or beyond cap)"] = L.jobs_for_path(None, False)
paths["STOP after A'"] = L.jobs_for_path(None, True)
paths["[not allowed] A -> A' -> B(cap) -> C(cap)"] = L.jobs_for_path(L.N_CAP_STATIC, True, with_C=True)
paths["[not allowed] A -> A' -> B(65,536)"] = L.jobs_for_path(65536, True)
rows = []
for name, jobs in paths.items():
    c = costs(jobs)
    rows.append(dict(path=name, jobs=len(jobs), subjobs_one=L.n_subjobs(jobs, False), subjobs_per_pub=L.n_subjobs(jobs, True),
                     shots=L.n_shots(jobs), **c, allowed=not name.startswith("[not allowed]"),
                     all_le_480=all(v <= L.E_LIMIT_S for v in c.values())))
res["paths"] = rows
allowed = [r for r in rows if r["allowed"]]
worst = max(allowed, key=lambda r: r["pess_per_pub"])
res["worst_allowed"] = worst
res["criterion_E"] = dict(
    basis="one sub-job per job, base R5 model, <= 480 s (80 % of 600 s); per-PUB and pessimistic variants also reported",
    worst_allowed_path=worst["path"], worst_base_one=max(r["base_one"] for r in allowed),
    worst_base_per_pub=max(r["base_per_pub"] for r in allowed), worst_pess_one=max(r["pess_one"] for r in allowed),
    worst_pess_per_pub=max(r["pess_per_pub"] for r in allowed),
    all_allowed_paths_all_variants_le_480=all(r["all_le_480"] for r in allowed))
print("\npaths (s): base_one / base_per_pub / pess_one / pess_per_pub")
for r in rows:
    print(f"  {r['path'][:46]:46s} shots {r['shots']:7d}  {r['base_one']:6.1f} {r['base_per_pub']:6.1f} "
          f"{r['pess_one']:6.1f} {r['pess_per_pub']:6.1f}  {'OK' if r['all_le_480'] else 'EXCEEDS'}")
print(res["criterion_E"])

# ---------------------------------------------------------------- per-shot cost at which a path exceeds 480 s
def c_star(jobs, per_pub, ovh=2.0):
    return (L.E_LIMIT_S - L.n_subjobs(jobs, per_pub) * ovh) / L.n_shots(jobs)


wjobs = L.jobs_for_path(L.N_CAP_STATIC, True)
thr = {}
for name, jobs in [("worst allowed (A, A', B at cap)", wjobs), ("nominal K-median-like (A, B 8,192)", L.jobs_for_path(8192, False)),
                   ("A, B 4,096 (smallest run)", L.jobs_for_path(4096, False)),
                   ("A, A', B 32,768", L.jobs_for_path(32768, True))]:
    thr[name] = dict(shots=L.n_shots(jobs),
                     per_shot_ms_one_subjob_2s=1e3 * c_star(jobs, False), per_shot_ms_per_pub_2s=1e3 * c_star(jobs, True),
                     per_shot_ms_one_subjob_5s=1e3 * c_star(jobs, False, 5.0), per_shot_ms_per_pub_5s=1e3 * c_star(jobs, True, 5.0))
res["per_shot_cost_threshold"] = dict(rows=thr, assumed_base_ms=1e3 * (250e-6 + 62.5e-6), assumed_pess_ms=1e3 * (500e-6 + 106e-6),
                                      r5_note="R5 recorded that the package's own per-job seconds correspond to 1.03-1.28 ms "
                                              "per shot (unsourced); the probes P1-P3 and the dynamic guard handle this")
print("\nper-shot cost at which the path reaches 480 s:")
for k, v in thr.items():
    print(" ", k, {kk: round(vv, 3) for kk, vv in v.items()})

# ---------------------------------------------------------------- IBM quick formula (2 s per job + 0.35 ms per shot)
res["ibm_quick_formula"] = {r["path"]: 2.0 * r["jobs"] + 0.00035 * r["shots"] for r in rows}

# ---------------------------------------------------------------- dynamic guard table
probes = L.jobs_for_path(None, False)[:3]
guard = []
for c_ms in (0.3125, 0.4, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0):
    for a, pp in ((2.0, False), (2.0, True), (5.0, False), (5.0, True)):
        spent = L.path_cost(probes, dict(rep=0, ovh=a, dur="base"), pp, per_shot_override=c_ms * 1e-3)
        cap = L.dynamic_cap(spent, a, c_ms * 1e-3, pp)
        guard.append(dict(c_ms=c_ms, a_s=a, per_pub=pp, spent_after_probes=spent, dynamic_cap=cap,
                          effective_cap=min(cap, L.N_CAP_STATIC)))
res["dynamic_guard_table"] = guard
print("\ndynamic guard (c ms, a s, per_pub) -> cap:")
for g in guard:
    print(f"  c={g['c_ms']:.4f} a={g['a_s']} per_pub={g['per_pub']!s:5s} spent={g['spent_after_probes']:6.1f} cap={g['dynamic_cap']}")

# ---------------------------------------------------------------- job list (every job, circuits, shots) for the worst allowed path
res["jobs_worst_allowed"] = describe(wjobs)
res["jobs_nominal_8192"] = describe(L.jobs_for_path(8192, False))
# max_execution_time default: 1.5 x pessimistic per-PUB cost of the job (a job stopped at the limit is billed to it)
res["max_execution_time_s"] = {j["name"]: round(1.5 * L.path_cost([j], L.PESS, True, DB, DP), 0) for j in
                               L.jobs_for_path(L.N_CAP_STATIC, True)[:5]}
res["max_execution_time_s_job_B_by_N_T"] = {str(n): round(1.5 * L.path_cost(L.jobs_for_path(n, False)[-1:], L.PESS, True, DB, DP), 0)
                                           for n in L.NT_GRID if n <= L.N_CAP_STATIC}
L.dumpj(res, os.path.join(L.OUT, "s2_budget.json"))
print("max_execution_time", res["max_execution_time_s"], res["max_execution_time_s_job_B_by_N_T"])
