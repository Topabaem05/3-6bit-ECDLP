#!/usr/bin/env python3
"""R5: Open-Plan campaign schedule arithmetic + QPU-time model.

Inputs (read-only): the package's schedule JSON, roadmap markdown table, workbench HTML job table,
and out/qasm_timing.json (run r5_qasm_timing.py first).
QPU-time model = IBM's documented estimate (docs 'Estimate job run time', accessed 2026-12-06):
    usage ~= <per sub-job overhead ~2 s> + (rep_delay + circuit length) * <num executions>
    quick formula: 2 + 0.00035 * executions (no advanced mitigation, default rep_delay)
All hardware durations are ASSUMPTIONS (scenarios). Output: out/budget.json
Usage: python -I r5_schedule_budget.py
"""
import json, re, pathlib, math
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
PKG = pathlib.Path("/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified")
sched = json.loads((PKG / "quantum_circuits_and_decoders/open_plan_600s_campaign_schedule.json").read_text())
road = (PKG / "docs/MILESTONES_M1_TO_M9_ROADMAP.md").read_text(encoding="utf-8")
html = (PKG / "workbench/ecdlp_quantum_lab.html").read_text(encoding="utf-8")
timing = json.loads((HERE / "out/qasm_timing.json").read_text())

res = {}
# ---------- 1. arithmetic ----------
tot = dict(pubs=sum(j["pubs"] for j in sched), shots=sum(j["shots"] for j in sched),
           qpu_sec=round(sum(j["qpu_sec"] for j in sched), 6), n_entries=len(sched),
           n_entries_with_shots=sum(1 for j in sched if j["shots"] > 0))
res["json_totals"] = tot
res["roadmap_claimed_totals"] = dict(pubs=456, shots=477184, qpu_sec=600.00, jobs="10+1")
res["totals_match_roadmap"] = (tot["pubs"] == 456 and tot["shots"] == 477184 and abs(tot["qpu_sec"] - 600.0) < 1e-9)

# roadmap table rows
rrows = {}
for ln in road.splitlines():
    m = re.match(r"\|\s*`(JOB-\d+)`\s*\|(.*?)\|(.*?)\|\s*`([\d,]+)`\s*\|\s*`([\d.]+) s`\s*\|", ln)
    if m:
        pm = re.search(r"(\d+) PUBs", m.group(3))
        rrows[m.group(1)] = dict(pubs=int(pm.group(1)) if pm else 0, shots=int(m.group(4).replace(",", "")),
                                 qpu_sec=float(m.group(5)))
# html table rows
hrows = {}
for m in re.finditer(r'\{\s*id:\s*"(JOB-\d+)",\s*stage:\s*"[^"]*",\s*pubs:\s*"([^"]*)",\s*shots:\s*(\d+),\s*sec:\s*([\d.]+)\s*\}', html):
    pm = re.search(r"(\d+) PUBs", m.group(2))
    hrows[m.group(1)] = dict(pubs=int(pm.group(1)) if pm else 0, shots=int(m.group(3)), qpu_sec=float(m.group(4)))
mism = []
for j in sched:
    for src, rows in (("roadmap", rrows), ("html", hrows)):
        o = rows.get(j["id"])
        if o is None or o["pubs"] != j["pubs"] or o["shots"] != j["shots"] or abs(o["qpu_sec"] - j["qpu_sec"]) > 1e-9:
            mism.append(dict(job=j["id"], source=src, json=j, other=o))
res["cross_source_mismatches"] = mism
res["n_rows_parsed"] = dict(roadmap=len(rrows), html=len(hrows))

# per-job ratios
per = []
for j in sched:
    d = dict(id=j["id"], stage=j["stage"], pubs=j["pubs"], shots=j["shots"], qpu_sec=j["qpu_sec"])
    if j["shots"]:
        d["shots_per_pub"] = j["shots"] / j["pubs"]
        d["ms_per_shot_total"] = 1e3 * j["qpu_sec"] / j["shots"]
        d["ms_per_shot_after_2s_overhead"] = 1e3 * (j["qpu_sec"] - 2.0) / j["shots"]
    per.append(d)
res["per_job"] = per
# does any simple linear model reproduce the seconds?
act = [j for j in sched if j["shots"] > 0]
y = np.array([j["qpu_sec"] for j in act]); s = np.array([j["shots"] for j in act], float); p = np.array([j["pubs"] for j in act], float)
fits = {}
for name, X in {"a+b*shots": np.c_[np.ones_like(s), s], "a+b*shots+c*pubs": np.c_[np.ones_like(s), s, p]}.items():
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ coef
    fits[name] = dict(coef=coef.tolist(), max_abs_resid_s=float(np.abs(resid).max()), rms_resid_s=float(np.sqrt((resid**2).mean())))
res["linear_fits_to_package_seconds"] = fits
res["html_own_model_2s_plus_0.35ms_per_shot"] = {j["id"]: round(2 + 0.00035 * j["shots"], 2) for j in act}
res["notes_internal"] = [
    "JOB-09 (M7, 64 PUBs, 2-run) and JOB-10 (M8+M9, 48 PUBs, 3-run, deeper circuits) have identical shots (70,656) and identical seconds (90.26 s)",
    "JOB-05 and JOB-06 have identical PUBs/shots (32 / 40,960) but different seconds (42.15 vs 43.50 s)",
    "JOB-11 has 0 PUBs and 0 shots: a reserve, not a job; '10+1 Jobs' = 10 jobs + reserve",
]

# ---------- 2. QPU-time model ----------
# circuit-length estimates per job (us). M4 from the actual QASM schedule; others from claims (ASSUMPTION).
Tn = timing["scenarios"]["nominal"]["circuit_duration_us"]
Tp = timing["scenarios"]["pessimistic"]["circuit_duration_us"]
us_per_cz_nom = Tn / timing["cz_total"]; us_per_cz_pes = Tp / timing["cz_total"]
claimed_cz = {"JOB-04": 196, "JOB-05": 634, "JOB-06": 918, "JOB-07": 1301, "JOB-08": 1301, "JOB-09": 1320, "JOB-10": 1811}
def tcirc(jid, scen):
    if jid == "JOB-01":
        return {"nom": 10.0, "pes": 30.0}[scen]  # short readout/ZZ probe circuits (ASSUMPTION)
    if jid in ("JOB-02", "JOB-03"):
        return {"nom": Tn, "pes": Tp}[scen]       # actual package QASM (2,412 CZ)
    return claimed_cz[jid] * {"nom": us_per_cz_nom, "pes": us_per_cz_pes}[scen]  # scaled by M4 us/CZ
scen_defs = {
    "IBM quick formula (2 s/job + 0.35 ms/exec)": dict(kind="quick"),
    "IBM formula, rep_delay 250us, nominal circuit, 1 sub-job/job": dict(rep=250.0, sc="nom", sub="job"),
    "IBM formula, rep_delay 250us, pessimistic circuit, 1 sub-job/job": dict(rep=250.0, sc="pes", sub="job"),
    "IBM formula, rep_delay 250us, pessimistic circuit, 1 sub-job/PUB (2 s each)": dict(rep=250.0, sc="pes", sub="pub"),
    "MCPS bound: shots / 3.8 kHz + 2 s/job (IBM table 2026-12-06)": dict(kind="mcps"),
}
model = {}
for name, sd in scen_defs.items():
    rows = []
    for j in act:
        if sd.get("kind") == "quick":
            t = 2 + 0.00035 * j["shots"]
        elif sd.get("kind") == "mcps":
            t = 2 + j["shots"] / 3800.0
        else:
            nsub = 1 if sd["sub"] == "job" else j["pubs"]
            t = 2.0 * nsub + j["shots"] * (sd["rep"] + tcirc(j["id"], sd["sc"])) * 1e-6
        rows.append(dict(id=j["id"], est_s=round(t, 2), package_s=j["qpu_sec"]))
    total = sum(r_["est_s"] for r_ in rows)
    model[name] = dict(total_s=round(total, 1), per_job=rows, fits_in_600s=total <= 600,
                       ratio_package_active_to_est=round(sum(j["qpu_sec"] for j in act) / total, 2))
res["qpu_time_model"] = model
res["circuit_length_assumptions_us"] = {j["id"]: dict(nom=round(tcirc(j["id"], "nom"), 1), pes=round(tcirc(j["id"], "pes"), 1)) for j in act}
# M4 shot requirement vs budget (from signal.json if present)
sig_p = HERE / "out/signal.json"
if sig_p.exists():
    sig = json.loads(sig_p.read_text())
    rows = {r_["scenario"]: r_ for r_ in sig["shots_needed"]}
    need = rows["actual QASM 2412 CZ only, e=2e-3 (eta~8.0e-3)"]["shots_for_mean_LLR_ge_tau"]
    need2 = rows["actual QASM CZ+SX+readout, e=2e-3 (eta~1.8e-3)"]["shots_for_mean_LLR_ge_tau"]
    per_shot_s = (250.0 + Tn) * 1e-6
    res["m4_shots_needed_vs_budget"] = dict(
        planned_shots_per_key=8192, needed_cz_only=round(need), needed_cz_sx_ro=round(need2),
        qpu_s_for_10_keys_cz_only=round(10 * need * per_shot_s + 2, 1),
        qpu_s_for_10_keys_cz_sx_ro=round(10 * need2 * per_shot_s + 2, 1),
        note="optimistic global-depolarizing model; decoherence over ~225 us circuit not included")
(HERE / "out/budget.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
print(json.dumps({k: res[k] for k in ("json_totals", "totals_match_roadmap", "cross_source_mismatches", "n_rows_parsed",
                                      "linear_fits_to_package_seconds")}, indent=1, ensure_ascii=False))
for d in per:
    print(d)
for k, v in model.items():
    print(f"{k}: total {v['total_s']} s, fits600={v['fits_in_600s']}, package/est={v['ratio_package_active_to_est']}")
print(res.get("m4_shots_needed_vs_budget"))
