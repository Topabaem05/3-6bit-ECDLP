"""t9_results.py -- assembles w14_campaign_v4_2/package/results.json from the check outputs (check42/out/*.json) and the
disposition of every finding of the Fable hardware-package review (egm_v41_raw.json reviews[2]).  No ID, no key.
Usage: $PY -I -B t9_results.py
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
R6 = os.path.dirname(os.path.dirname(PKG))
OUT = os.path.join(HERE, "out")


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def j(name):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else None


raw = json.load(open(os.path.join(R6, "verification/fable_egm_v41/egm_v41_raw.json")))
rev = raw["reviews"][2]
DISPO = [
    ("Blocker", "chain R not aligned (order draw, rev-1 analyst/referee, own pre-job evaluator, config)", "fixed",
     "s4p_order check/release (registered seed + pub_order_v41, no draw); s4d/s4e use operator_v41.submission_pubs / "
     "reorder_to_registered / submission_record; s4f runs analyst_v41 (decode + KF-G file, both commitments in "
     "commitments_<job>.txt); s4g -> protocol42/referee_v42 -> referee_v41.Ctx / gate_decision_v41 / "
     "campaign_referee_v41; s3c verdict = prejob_v41.evaluate with the package evaluator as refusing cross-check; no "
     "config template (built from the registration); rehearsal B-branches + happy path on the v4.2 rehearsal "
     "registration and on a re-blinded instance; registration text in draft/campaign_v4_2_chain_fragment.json"),
    ("Blocker", "re-verification and H-D6 item (5) open; registration status", "outside this part",
     "the v4.2 freeze, its re-verification and the theory document belong to other parts / the main session / the "
     "user; guide and checklist require the frozen v4.2 registration and a re-blinded instance; the scripts refuse a "
     "registration without the v4.x blocks and a hardware workspace without an instance"),
    ("Major", "s0_preflight writes run_config before validating; CFG ambiguous", "fixed",
     "validate-then-write, nothing written on refusal (B02), different configuration refused (B03), no template"),
    ("Major", "run_config.json not hashed; decision values editable", "fixed",
     "WS:run_config.json in RUN_FILES.sha256, re-verified at every step (B04); decision values from the registration "
     "(operator_chain.settings, budget, kf_g, calibration_prejob)"),
    ("Major", "retries after pre-data failures not executable", "fixed",
     "attempt = workspace; guide section 9 table; s3c build --level / --rebuild; s4b --force --level 0 + new audit "
     "(B37); prior-attempt window accounting (B34); every attempt closed out and published"),
    ("Major", "one-shot pre-job fetch; usage / remaining missing", "fixed",
     "fetch / usage / evaluate split (happy path, B15, B16); P1 usage reported is a hard precondition (F9, B10); "
     "--remaining-s always accepted, min(service, dashboard) used (B13)"),
    ("Major", "unreported U_A labelled as registered; remaining_usage picks the last 'remaining' key", "fixed",
     "U1 rule of the PART caps fragment (counted as cap + tolerance; B25); remaining read by name, *_ru never as "
     "seconds (stub returns both; B13)"),
    ("Major", "F11-F13 criteria outside the package; 30 s cap missing in client check", "fixed",
     "guide 4.3 table with registered numbers; F9 ratio and rep_delay limits computed from the registration "
     "(budget_v42.f9_ratio_max / rep_delay_max_s); s2_backend builds a sampler for every registered cap incl. PRE"),
    ("Major", "duplicate submission; queued job reported as no conclusion", "fixed",
     "intent record before sampler.run, reconcile by tags (B19 adopt, B20 void + retry, B21 earliest of duplicates "
     "+ cancel); status-first fetch (exit 3 while queued; happy path)"),
    ("Major", "no close-out without commitments", "fixed", "s4g final without data -> outcome.json no-conclusion (B09, B14, B23)"),
    ("Major", "KF0 audited as cal without referee receipt", "fixed",
     "s4c_audit --job PRE: KF0 role kf (registered audit product law + hardened), CAL-type circuits; receipt required "
     "by s3c submit"),
    ("Major", "re-blinding unusable for v4.1; sealed map in the repository", "fixed",
     "secrets/reblind_v4x.py + REBLIND_V4X_RULE.json + derive_check.py (t2 on the frozen v4.1 registration, B38); "
     "preflight refuses hardware without an instance and sealed material inside the repository"),
    ("Major", "publication channel undefined", "fixed",
     "two concrete options (public gist / public repository of the user's choice), table of artefacts and moments, "
     "s5_publish readback (download + sha256) feeding --public-run-files / --public-file"),
    ("Major", "rehearsal deletes --ws without asking", "fixed", "rehearsal_v42.safe_to_delete (B32)"),
    ("Major", "qiskit-ibm-runtime unpinned; API names from memory", "fixed",
     "pin 0.51.0 (PART api M01); api_smoke.py offline/account (B06 detects a 0.52-like runtime); usage / remaining "
     "readers per API facts M02/M03; runtime_check refuses another version"),
    ("Nit", "stale statements (item 5, chain T, KFG_ALARM, principle 4, tag, draft tags)", "fixed",
     "guide rewritten; reasons come from referee_v41 (KF_G_*); tags r6v42 / reg- / job- / att-"),
    ("Nit", "references without path", "fixed", "paths given relative to research/r6_m4_redesign"),
    ("Nit", "sealed-material wording; decode exception; IBM job IDs", "fixed",
     "principles 6-7; s6_package decode exception; submission_B.json (with job id) is published by design"),
    ("Nit", "separate analyst hand-back / separate referee", "fixed", "s4f pack / record; roles by directory on one machine"),
    ("Nit", "order: prepare + audits before the pre-job", "fixed", "guide section 3 before 4-5"),
    ("Nit", "set_as_default, account cleanup, credential remedy, /tmp rehearsal copies", "fixed",
     "guide 1.3 (no set_as_default), 10.2, s6 remedy text (tested in the happy path), 10.3"),
]
cond = {
    "C1": "protocol42/referee_v42.check_decode (recompute with registration sha + inputs + public record + reproduction "
          "by the pinned analyst); B27, B27b",
    "C2": "hwlib.load_hardened: every listed hardened-audit file vs its pin at load, exec / parse from verified bytes; B05",
    "C3": "s4f_analyst.c3_check before and after the run; B26",
    "C4": "reblind_v4x + derive_check; hardware preflight requires an instance outside the repository",
    "C5": "protocol42/budget_v42 accepts v4.1 and v4.2 shapes, U1 for missing / NaN usage; prejob remaining validated; "
          "chain aligned (t1, rehearsal)",
}
reh = {k: j(f"rehearsal_{k}.json") for k in ("plain", "instance")}
t1, t2 = j("t1_budget_crosscheck.json"), j("t2_reblind_frozen_v41.json")
files = {}
for rel in ["guide/OPERATOR_GUIDE_KO.md", "guide/CHECKLIST_KO.md", "guide/ref/hwlib.py", "protocol42/budget_v42.py",
            "protocol42/referee_v42.py", "secrets/reblind_v4x.py", "secrets/derive_check.py",
            "secrets/REBLIND_V4X_RULE.json", "draft/campaign_v4_2_chain_fragment.json", "guide/ref/rehearsal_v42.py",
            "guide/ref/api_smoke.py", "guide/probe_circuits/probe_manifest.json"]:
    files[rel] = sha(os.path.join(PKG, rel))
out = dict(
    part="chain", milestone="M4H", decision="H-D7 items 1, 4, 5 (and the chain wiring of items 2, 3)",
    date="2026-12-07", scope="simulation only; nothing submitted to IBM; no credential; no IBM account call; no git",
    base_registration=dict(file="w13_campaign_v4_1/campaign_v4_1.json",
                           sha256="ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"),
    fable_review=dict(verdict=rev["verdict"][:200], n_findings=len(rev["findings"]),
                      severities={s: sum(1 for f in rev["findings"] if f["severity"] == s) for s in ("Blocker", "Major", "Nit")},
                      disposition=[dict(severity=a, finding=b, status=c, evidence=d) for a, b, c, d in DISPO]),
    conditions=cond,
    rehearsal={k: None if v is None else dict(ok=v["ok"], seconds=v["seconds"], instance=v["instance"],
                                              happy_outcome=v.get("happy", {}).get("result", {}).get("outcome"),
                                              n_steps=len(v["steps"]), steps_ok=all(s["ok"] for s in v["steps"]),
                                              n_branches=len(v.get("branches", {})),
                                              branches_failed=[b for b, r in v.get("branches", {}).items() if not r["ok"]],
                                              randomisation=v.get("happy", {}).get("result", {}).get("randomisation"))
               for k, v in reh.items()},
    budget_crosscheck=None if t1 is None else dict(ok=t1["ok"], totals=t1["totals"], c5_ok=t1["c5_ok"],
                                                    rep_delay_max_ms=t1["rep_delay_max"]["max_s"] * 1e3,
                                                    rep_delay_binding=t1["rep_delay_max"]["binding_job"],
                                                    f9_ratio_max=t1["f9_ratio_max"]["max_ratio"],
                                                    f9_binding=t1["f9_ratio_max"]["binding_job"]),
    reblind_frozen_v41=t2,
    interfaces=dict(rule_v42_extras="perm_pvalue(cert, true_map, key_set=None) and dup_key_block(cert, key_set) as "
                                    "delivered by PART rule (the task text named perm_pvalue(cert, n_keys=10)); the "
                                    "referee calls target_statuses_v42(cert, true_map) which applies both",
                    caps="budget_v42 reads the PART caps fragment shape (caps, jobs, capB_min_s, order, tolerance_s, "
                         "p2_tolerance_s); no cap is hard-coded (v4.1 probe caps 20/10/3 only as the fallback for a "
                         "registration without registered probes)"),
    runtime_pin="qiskit-ibm-runtime==0.51.0", files_sha256=files,
    refused_tool_calls=[], theorem_v4_1_written=False,
    ok=bool(t1 and t1["ok"] and t2 and t2["ok"] and all(v and v["ok"] for v in reh.values())))
json.dump(out, open(os.path.join(PKG, "results.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(dict(ok=out["ok"], rehearsal={k: (v or {}).get("ok") for k, v in out["rehearsal"].items()}), indent=1))
