"""v5_campaign.py -- criterion E: independent recomputation of the campaign QPU arithmetic (R5 model, ASSUMPTION):
    usage = n_subjobs x overhead + sum_shots x (rep_delay + circuit duration)
Circuit durations: V-eval's own ASAP schedule of the delivered primary files (K-median timings; vlib.schedule).
Plans: W4 fixed plan (10 x 2,048 + 2 KAT x 1,570) and W4 4,096 variant; W5 KAT-gated paths (probes P1-P3, job A, A',
B = 10 targets + 2 KAT replicas, optional C). Both sub-job assumptions; base (250 us, 2 s) and pessimistic
(90 us circuit, 500 us rep_delay, 5 s/sub-job). Also: the per-shot cost at which each plan would reach 480 s, and the
IBM quick formula 2 s/job + 0.35 ms/execution.
Output: out/v5_campaign.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v5_campaign.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vlib as V  # noqa: E402

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
sealed = json.load(open(os.path.join(R6, "w5_campaign/referee_sealed/sealed_manifest.json")))
BUDGET, LIMIT = 600.0, 480.0
DUR = {}
for tid in [f"T{i:02d}" for i in range(1, 11)]:
    d = sealed["files"][f"primary_m44/{tid}"]["key"]
    ops, _, _ = V.load_qasm(os.path.join(R6, "w5_campaign/qasm/primary_m44", tid + ".qasm"))
    DUR[d] = V.schedule(ops, V.SETTINGS["K-median"])[1]
KAT = (sealed["kats"]["K01"]["k"], sealed["kats"]["K02"]["k"])


def qpu(jobs, rep, ovh, per_pub, dur_override=None):
    tot = 0.0
    shots = 0
    for pubs in jobs:
        n_sub = len(pubs) if per_pub else 1
        tot += n_sub * ovh
        for s, k in pubs:
            tot += s * (rep + (dur_override if dur_override else DUR[k]))
            shots += s
    return tot, shots


def B(N):
    return [(N, d) for d in range(1, 11)] + [(N, KAT[0]), (N, KAT[1])]


probes = [[(100, KAT[0])], [(8192, KAT[0])], [(100, KAT[0]), (100, KAT[1]), (100, KAT[0]), (100, KAT[1])]]
A = [(4096, KAT[0]), (4096, KAT[1])]
A2 = [(16384, KAT[0]), (16384, KAT[1])]
PLANS = {
    "W4 fixed: 10 x 2,048 + KAT 2 x 1,570 (one job)": [[(2048, d) for d in range(1, 11)] + [(1570, 3), (1570, 2)]],
    "W4 fixed: 10 x 4,096 + KAT 2 x 1,570 (one job)": [[(4096, d) for d in range(1, 11)] + [(1570, 3), (1570, 2)]],
    "W5 nominal: probes + A + B(4,096)": probes + [A, B(4096)],
    "W5 K-layered-like: probes + A + B(8,192)": probes + [A, B(8192)],
    "W5 escalated: probes + A + A' + B(16,384)": probes + [A, A2, B(16384)],
    "W5 worst allowed: probes + A + A' + B(32,768)": probes + [A, A2, B(32768)],
    "W5 STOP after A'": probes + [A, A2],
    "W5 nominal + replicate C(4,096)": probes + [A, B(4096), B(4096)],
    "W5 K-layered-like + replicate C(8,192)": probes + [A, B(8192), B(8192)],
    "[disallowed] worst + C(32,768)": probes + [A, A2, B(32768), B(32768)],
}
ASSUME = {"base (250 us, 2 s, ASAP duration)": (250e-6, 2.0, None),
          "pessimistic (500 us, 5 s, 90 us circuit)": (500e-6, 5.0, 90e-6)}
rows = []
for pname, jobs in PLANS.items():
    for aname, (rep, ovh, dur) in ASSUME.items():
        one, shots = qpu(jobs, rep, ovh, False, dur)
        per, _ = qpu(jobs, rep, ovh, True, dur)
        n_pub = sum(len(j) for j in jobs)
        # per-shot cost c at which the one-sub-job value reaches 480 s: len(jobs)*ovh + shots*c = 480
        c_star = (LIMIT - len(jobs) * ovh) / shots
        c_star_pub = (LIMIT - n_pub * ovh) / shots
        rows.append(dict(plan=pname, assumption=aname, jobs=len(jobs), pubs=n_pub, shots=shots,
                         qpu_one_subjob=round(one, 2), frac_one=round(one / BUDGET, 4), E_ok=one <= LIMIT,
                         qpu_per_pub=round(per, 2), frac_per_pub=round(per / BUDGET, 4), per_pub_ok=per <= LIMIT,
                         per_shot_ms_to_hit_480_one=round(1e3 * c_star, 3), per_shot_ms_to_hit_480_per_pub=round(1e3 * c_star_pub, 3)))
    shots = sum(s for j in jobs for s, _ in j)
    rows.append(dict(plan=pname, assumption="IBM quick formula 2 s/job + 0.35 ms/execution", jobs=len(jobs), shots=shots,
                     qpu_one_subjob=round(2.0 * len(jobs) + 0.00035 * shots, 2)))
json.dump(dict(model="usage = n_subjobs x overhead + sum shots x (rep_delay + duration) (R5; assumption)",
               durations_us={d: round(v * 1e6, 3) for d, v in sorted(DUR.items())}, kat_keys=KAT, rows=rows),
          open(os.path.join(HERE, "out", "v5_campaign.json"), "w"), indent=1)
for r in rows:
    if "per_pub" in r and r.get("qpu_per_pub") is not None:
        print(f"{r['plan'][:50]:50s} | {r['assumption'][:12]:12s} | shots {r['shots']:7d} | one {r['qpu_one_subjob']:7.1f} "
              f"| perPUB {r['qpu_per_pub']:7.1f} | ms/shot@480 {r['per_shot_ms_to_hit_480_one']:.3f}")
    else:
        print(f"{r['plan'][:50]:50s} | quick formula | {r['qpu_one_subjob']:7.1f}")
