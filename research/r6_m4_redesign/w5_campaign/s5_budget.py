"""s5_budget.py -- QPU-time arithmetic of campaign v2 (MILESTONE E) with the R5 / IBM estimate (ASSUMPTION):
    usage ~ n_subjobs x overhead + sum_shots (rep_delay + circuit duration)
Two sub-job assumptions: one sub-job per job (criterion E basis) and one sub-job per PUB.
Sensitivity: circuit duration nominal (K-median ASAP of each final file, s2) vs pessimistic 90 us (W4 s7 K-slow with
branch latency on old bits: 86.2 us); rep_delay 250 vs 500 us; sub-job overhead 2 vs 5 s; IBM quick formula
(2 s per job + 0.35 ms per execution).
Paths of the KAT-gated protocol (s4): nominal (N_T = 4,096), layered (8,192), escalated (A' + 16,384), worst
(A' + 32,768), worst + optional replicate C (only allowed when N_T <= 8,192; shown anyway).
Output: out/s5_budget.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s5_budget.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w5lib as V  # noqa: E402

OUT = os.path.join(V.HERE, "out")
s2 = json.load(open(os.path.join(OUT, "s2_noise_shots.json")))
DUR = {r["d"]: r["duration_us"] * 1e-6 for r in s2["rows"] if r["set"] == "primary_m44" and r["scenario"] == "K-median"}
K1, K2 = V.KAT_KEYS


def job(name, pubs):
    """pubs: list of (shots, key-of-circuit)."""
    return dict(name=name, pubs=pubs)


PROBES = [job("P1 probe: K01 x 100", [(100, K1)]), job("P2 probe: K01 x 2000", [(2000, K1)]),
          job("P3 probe: 4 PUBs x 100 (sub-job split test)", [(100, K1), (100, K2), (100, K1), (100, K2)])]
JOB_A = job("A: KAT gate 2 x 4096", [(4096, K1), (4096, K2)])
JOB_A2 = job("A': KAT escalation 2 x 16384", [(16384, K1), (16384, K2)])


def job_B(N, tag="B"):
    return job(f"{tag}: 10 targets + 2 KAT replicas x {N}", [(N, d) for d in range(1, 11)] + [(N, K1), (N, K2)])


PATHS = {
    "nominal (K-median-like: N_T = 4,096)": PROBES + [JOB_A, job_B(4096)],
    "K-layered-like (N_T = 8,192)": PROBES + [JOB_A, job_B(8192)],
    "escalated (A' + N_T = 16,384)": PROBES + [JOB_A, JOB_A2, job_B(16384)],
    "worst allowed (A' + N_T = 32,768)": PROBES + [JOB_A, JOB_A2, job_B(32768)],
    "STOP after A' (device beyond break-even)": PROBES + [JOB_A, JOB_A2],
    "nominal + optional replicate C (N_T = 4,096)": PROBES + [JOB_A, job_B(4096), job_B(4096, "C")],
    "K-layered-like + replicate C (N_T = 8,192)": PROBES + [JOB_A, job_B(8192), job_B(8192, "C")],
    "[not allowed] worst + replicate C (32,768)": PROBES + [JOB_A, JOB_A2, job_B(32768), job_B(32768, "C")],
    "no probes, fixed single job 12 x 4,096 (W4-style)": [job_B(4096)],
}
ASSUMPTIONS = {
    "base: dur nominal, rep 250 us, 2 s/sub-job": dict(pess=False, rep=250e-6, ovh=2.0),
    "dur pessimistic 90 us": dict(pess=True, rep=250e-6, ovh=2.0),
    "rep_delay 500 us": dict(pess=False, rep=500e-6, ovh=2.0),
    "overhead 5 s/sub-job": dict(pess=False, rep=250e-6, ovh=5.0),
    "all pessimistic (90 us, 500 us, 5 s)": dict(pess=True, rep=500e-6, ovh=5.0),
}


def cost(path, pess, rep, ovh, per_pub):
    tot = 0.0
    shots = 0
    for j in path:
        pubs = [(s, 90e-6 if pess else DUR[k]) for s, k in j["pubs"]]
        shots += sum(s for s, _ in j["pubs"])
        tot += V.qpu_seconds(pubs, len(pubs) if per_pub else 1, rep_delay=rep, overhead=ovh)
    return tot, shots


rows = []
for pname, path in PATHS.items():
    for aname, a in ASSUMPTIONS.items():
        one, shots = cost(path, a["pess"], a["rep"], a["ovh"], False)
        per, _ = cost(path, a["pess"], a["rep"], a["ovh"], True)
        rows.append(dict(path=pname, assumption=aname, jobs=len(path), shots=shots,
                         qpu_one_subjob_per_job=one, frac_one=one / V.BUDGET_S, meets_E=one <= V.E_LIMIT_S,
                         reserve_one=1 - one / V.BUDGET_S,
                         qpu_subjob_per_pub=per, frac_per_pub=per / V.BUDGET_S, per_pub_le_480=per <= V.E_LIMIT_S))
    # IBM quick formula: 2 s per job + 0.35 ms per execution
    shots = sum(s for j in path for s, _ in j["pubs"])
    q = 2.0 * len(path) + 0.00035 * shots
    rows.append(dict(path=pname, assumption="IBM quick formula 2 s/job + 0.35 ms/shot", jobs=len(path), shots=shots,
                     qpu_one_subjob_per_job=q, frac_one=q / V.BUDGET_S, meets_E=q <= V.E_LIMIT_S, reserve_one=1 - q / V.BUDGET_S,
                     qpu_subjob_per_pub=None, frac_per_pub=None, per_pub_le_480=None))
# largest N per target that keeps job B within 480 s (alone and together with probes + A + A')
mx = {}
for aname, a in ASSUMPTIONS.items():
    for per_pub in (False, True):
        pre, _ = cost(PROBES + [JOB_A, JOB_A2], a["pess"], a["rep"], a["ovh"], per_pub)
        per_shot = sum(a["rep"] + (90e-6 if a["pess"] else DUR[k]) for k in list(range(1, 11)) + [K1, K2])
        ovh = a["ovh"] * (12 if per_pub else 1)
        mx[f"{aname}|{'per_pub' if per_pub else 'one_subjob'}"] = int((V.E_LIMIT_S - pre - ovh) / per_shot)
out = dict(model="usage = n_subjobs x overhead + sum shots x (rep_delay + circuit duration) (R5/IBM estimate; ASSUMPTION)",
           durations_us_K_median={d: DUR[d] * 1e6 for d in DUR}, paths={k: [dict(name=j["name"], pubs=j["pubs"]) for j in v]
                                                                       for k, v in PATHS.items()},
           rows=rows, max_N_per_target_within_480s_after_probes_A_A2=mx, budget_s=V.BUDGET_S, E_limit_s=V.E_LIMIT_S)
V.dumpj(out, os.path.join(OUT, "s5_budget.json"))
for r in rows:
    if r["assumption"].startswith("base") or r["assumption"].startswith("all pess"):
        print(f"{r['path'][:48]:48s} | {r['assumption'][:24]:24s} | shots {r['shots']:7d} | one {r['qpu_one_subjob_per_job']:7.1f} s "
              f"({100 * r['frac_one']:5.1f} %) | perPUB {r['qpu_subjob_per_pub']:7.1f} s ({100 * r['frac_per_pub']:5.1f} %)")
print(mx)
