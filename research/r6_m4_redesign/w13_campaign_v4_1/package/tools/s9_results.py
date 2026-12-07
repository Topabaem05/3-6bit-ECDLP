"""s9_results.py -- aggregate the w12 tools tests into results.json, write PROVENANCE.json and TOOLS_MANIFEST.json.

* PROVENANCE.json: every frozen file copied into tools/frozen/ (source path, source sha256 now, copy sha256, rev-1 pin).
* TOOLS_MANIFEST.json: sha256 of every hardened file and every frozen copy, and the PROPOSED pins a registration
  revision would add (paths relative to research/r6_m4_redesign).  A proposal only: nothing here is a registration.
* results.json: per-test all_ok and headline numbers, the frozen-registration integrity check (rev-1 sha256 and its 20
  pins on disk unchanged), and an ID-hygiene scan (no ID of the real registration appears in any w12 tools file).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B s9_results.py
"""
import datetime
import hashlib
import json
import os
import re

def _find_r6(start):
    """research/r6_m4_redesign = the nearest ancestor holding w11_campaign_v4/campaign_v4.json and w10_tools/
    (w13 package layout: three levels above a part; the old w12 layout: two).  Added in w13 PART fixes."""
    p = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(p, "w11_campaign_v4", "campaign_v4.json")) and \
                os.path.isdir(os.path.join(p, "w10_tools")):
            return p
        q = os.path.dirname(p)
        if q == p:
            raise RuntimeError(f"research/r6_m4_redesign not found above {start}")
        p = q


HERE = os.path.dirname(os.path.abspath(__file__))
R6 = _find_r6(HERE)
OUT = os.path.join(HERE, "out")
REAL = os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")
REAL_SHA_FILE = os.path.join(R6, "w11_campaign_v4", "campaign_v4.sha256")


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def rel(p):
    return os.path.relpath(p, R6)


real = json.load(open(REAL))
pins = real["pins"]
frozen_files = []
for root, _, files in os.walk(os.path.join(HERE, "frozen")):
    for f in files:
        if f.endswith((".py", ".json")):
            frozen_files.append(os.path.join(root, f))
prov = []
for p in sorted(frozen_files):
    key = os.path.relpath(p, os.path.join(HERE, "frozen"))
    src = os.path.join(R6, key)
    prov.append(dict(copy=rel(p), source=key, source_sha256_now=sha(src), copy_sha256=sha(p),
                     rev1_pin=pins.get(key), byte_identical=sha(src) == sha(p),
                     equals_rev1_pin=pins.get(key) == sha(p)))
hardened = ["common/pinning.py", "common/amendment.py", "common/commitment.py", "operator/export_hw.py",
            "preflight/run_analyst.py", "referee/referee_hw.py", "budget/budget_hw.py"]
tests = sorted(f"tests/{f}" for f in os.listdir(os.path.join(HERE, "tests")) if f.endswith(".py"))
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
with open(os.path.join(HERE, "PROVENANCE.json"), "w") as fh:
    json.dump(dict(title="w12 tools: provenance of the byte-identical frozen copies (rev-1 pinned tools)",
                   created_utc=now, campaign_rev1_sha256=sha(REAL), copies=prov,
                   all_byte_identical=all(x["byte_identical"] for x in prov),
                   all_equal_rev1_pins=all(x["equals_rev1_pin"] for x in prov)), fh, indent=1)
manifest = dict(
    title="w13 package hardened tools manifest (w12 tools + w13 fixes; sha256 of every file; PROPOSED pins for a "
          "registration revision)",
    created_utc=now, status="PROPOSAL ONLY - not a registration; the registration step must freeze its own copy",
    hardened={h: sha(os.path.join(HERE, h)) for h in hardened},
    frozen_copies={x["source"]: x["copy_sha256"] for x in prov},
    tests={t: sha(os.path.join(HERE, t)) for t in tests},
    proposed_pins={f"{os.path.relpath(HERE, R6)}/{h}": sha(os.path.join(HERE, h)) for h in hardened},
    proposed_operator_procedure=[
        "budget: python -I -B budget/budget_hw.py CAMPAIGN --campaign-sha256-file campaign_v4.sha256 "
        "(--usage-window <remaining s> before A; --next-job B --manifest operator_manifest.json before B); a job "
        "submitted with a cap above its registered cap -> STOP (SUBMITTED_CAP_ABOVE_REGISTERED; w13 fix)",
        "export: operator/export_hw.prepare_pubs(pinned, job, circuits) -> sampler.run -> "
        "export_hw.export_shots(result, ids, shots_<job>.json, job, pinned, operator_manifest.json) "
        "(circuit metadata ids required); record_usage(...) after each job",
        "analyst: python -I -B preflight/run_analyst.py --analyst-dir DIR --allowlist analyst_allowlist_v4.json "
        "--campaign-sha256-file campaign_v4.sha256 --manifest operator_manifest.json --out OUT_<job>; publish "
        "OUT_<job>/commitments.json before the referee opens the sealed map",
        "referee: download OUT_<job>/commitments.json FROM THE PUBLIC RECORD (never the analyst's or operator's "
        "local copy; w13 fix) and run python -I -B referee/referee_hw.py --campaign CAMPAIGN --campaign-sha256-file "
        "campaign_v4.sha256 --sealed SEALED --decode ... --shots ... --manifest operator_manifest.json --commitments "
        "<downloaded public copies> --public-commitment <JOB>=<hex read off the public record> ... --preflight-record ... "
        "--out referee_sealed/verdict_<job>.json",
        "ISA: the hardened ISA audit (audit_tests/referee_isa_audit.py --campaign CAMPAIGN --campaign-sha256-file ... "
        "--manifest <operator manifest> --sealed SEALED) is MANDATORY before every job (w13; H-D6 item 4)"],
    note="Decision code is the rev-1 pinned code executed byte-identically; the hardened files only add refusals, "
         "the NOT_ANALYZED relabel of invalid-job rows, and the optional amendment hook.")
with open(os.path.join(HERE, "TOOLS_MANIFEST.json"), "w") as fh:
    json.dump(manifest, fh, indent=1)

tests_out = {}
for f in sorted(os.listdir(OUT)):
    if f.endswith(".json"):
        d = json.load(open(os.path.join(OUT, f)))
        tests_out[f[:-5]] = d
summary = {k: dict(all_ok=v.get("all_ok"), sec=v.get("sec")) for k, v in tests_out.items()}

# frozen registration integrity: campaign sha and its 20 pins on disk
real_sha_pub = open(REAL_SHA_FILE).read().split()[0]
pin_now = {k: sha(os.path.join(R6, k)) == v for k, v in pins.items()}
# ID hygiene: no ID of the real registration in any w12 tools file (frozen copies included)
real_ids = sorted({p["id"] for j in real["jobs"] for p in j["pubs"] if not p["id"].startswith("CAL")})
hits = []
pat = re.compile("|".join(map(re.escape, real_ids)))
for root, dirs, files in os.walk(HERE):
    dirs[:] = [d for d in dirs if d != "__pycache__"]
    for f in files:
        p = os.path.join(root, f)
        try:
            txt = open(p, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        if pat.search(txt):
            hits.append(rel(p))
sealed_dirs = [rel(os.path.join(r, d)) for r, ds, _ in os.walk(HERE) for d in ds if d == "referee_sealed"]

t8 = {m: tests_out.get(f"t8_e2e_aer_{m}", {}) for m in ("noiseless", "noisy", "frames")}
res = dict(
    part=os.path.relpath(HERE, R6), date="2026-12-07", simulation_only=True, ibm_submissions=0, credentials_used=False,
    qiskit_ibm_runtime_installed=False, git_used=False,
    frozen_registration=dict(campaign_v4_sha256=sha(REAL), published_sha256=real_sha_pub,
                             rev1=sha(REAL) == real_sha_pub == "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a",
                             pins_on_disk_equal=sum(pin_now.values()), pins_total=len(pin_now)),
    provenance=dict(n_copies=len(prov), all_byte_identical=all(x["byte_identical"] for x in prov),
                    all_equal_rev1_pins=all(x["equals_rev1_pin"] for x in prov)),
    tool_sha256=manifest["hardened"],
    tests=summary,
    headline=dict(
        item1_pinning=tests_out.get("t1_pinning", {}).get("all_ok"),
        item2_referee_inputs=dict(all_ok=tests_out.get("t2_referee_inputs", {}).get("all_ok"),
                                  tamper_cases=len(tests_out.get("t2_referee_inputs", {}).get("b_tamper_cases", {})),
                                  frozen_accepted=tests_out.get("t2_referee_inputs", {}).get("b_frozen_accepted_count")),
        item3_export=dict(all_ok=tests_out.get("t3_export", {}).get("all_ok"),
                          mispaired_no_metadata=tests_out.get("t3_export", {}).get("e_mispaired_no_metadata_campaigns")),
        item4_budget=dict(all_ok=tests_out.get("t4_budget", {}).get("all_ok"),
                          grid=tests_out.get("t4_budget", {}).get("b_grid", {}).get("stop_reason_counts"),
                          worst_total_submitted_s=tests_out.get("t4_budget", {}).get("b_grid", {}).get(
                              "worst_total_submitted_s")),
        item5_preflight=tests_out.get("t5_preflight", {}).get("all_ok"),
        item6_amendment=dict(frames_aer_e2e=t8["frames"].get("all_ok"),
                             frames_equivalence=t8["frames"].get("honest", {}).get("frames_equivalence"),
                             budget_override_t4g=tests_out.get("t4_budget", {}).get("g_config", {}).get(
                                 "amended_params"),
                             dedicated_unit_test="NOT WRITTEN (the file write was stopped; see RESULTS.md section 7)"),
        equivalence_law_level=dict(campaigns=tests_out.get("t7_equivalence", {}).get("total_campaigns"),
                                   identical=tests_out.get("t7_equivalence", {}).get("identical"),
                                   refused=tests_out.get("t7_equivalence", {}).get("hardened_refused")),
        e2e_aer={m: dict(all_ok=v.get("all_ok"), honest=v.get("honest", {}).get("identical_decisions"),
                         outcome=v.get("honest", {}).get("outcome_hardened"),
                         tamper_checks=v.get("tamper_checks")) for m, v in t8.items()}),
    id_hygiene=dict(real_ids_checked=len(real_ids), files_with_real_ids=hits, persisted_referee_sealed_dirs=sealed_dirs),
    reproduce=[
        "cd research/r6_m4_redesign/w13_campaign_v4_1/package/tools",
        "PY=/Users/topamini/code/양자연구/.venv/bin/python; export OMP_NUM_THREADS=1",
        "$PY -I -B tests/t1_pinning.py; $PY -I -B tests/t2_referee_inputs.py; $PY -I -B tests/t3_export.py",
        "$PY -I -B tests/t4_budget.py; $PY -I -B tests/t5_preflight.py; $PY -I -B tests/t7_equivalence.py 6 6",
        "$PY -I -B tests/t8_e2e_aer.py noiseless; $PY -I -B tests/t8_e2e_aer.py noisy; $PY -I -B tests/t8_e2e_aer.py frames",
        "$PY -I -B s9_results.py"])
res["all_tests_ok"] = bool(all(v["all_ok"] for v in summary.values()) and res["frozen_registration"]["rev1"] and
                           res["frozen_registration"]["pins_on_disk_equal"] == len(pin_now) and
                           res["provenance"]["all_byte_identical"] and not hits and not sealed_dirs)
with open(os.path.join(HERE, "results.json"), "w") as fh:
    json.dump(res, fh, indent=1)
print(json.dumps(dict(tests=summary, frozen=res["frozen_registration"], provenance=res["provenance"],
                      id_hygiene=res["id_hygiene"], all_tests_ok=res["all_tests_ok"]), indent=1))
