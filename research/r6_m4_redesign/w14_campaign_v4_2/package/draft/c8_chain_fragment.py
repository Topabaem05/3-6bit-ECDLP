"""c8_chain_fragment.py -- writes campaign_v4_2_chain_fragment.json: the registration text of H-D7 item 1 (chain R,
C1-C3, C5), item 4 (re-blind derivation rule) and the runtime pin of item 5, for the v4.2 freeze step.

DRAFT: not a registration.  The freeze step merges it with the caps fragment (budget), the rule fragment and the theory
part.  Every sha256 below is computed from the files as they are when this script runs.
Usage: /Users/topamini/code/양자연구/.venv/bin/python -I c8_chain_fragment.py
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, "guide", "ref"))
import hwlib as H  # noqa: E402

R6 = H.R6_DEFAULT


def sha(rel):
    with open(os.path.join(R6, rel), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


P = H.PKG_REL
files = {
    "budget_v42": f"{P}/protocol42/budget_v42.py",
    "referee_v42": f"{P}/protocol42/referee_v42.py",
}
pins_add = {rel: sha(rel) for rel in files.values()}
for f in sorted(os.listdir(os.path.join(PKG, "guide", "probe_circuits"))):
    if f.endswith((".qasm", ".json")):
        pins_add[f"{P}/guide/probe_circuits/{f}"] = sha(f"{P}/guide/probe_circuits/{f}")
MISSING = []
for f in ("reblind_v4x.py", "derive_check.py", "REBLIND_V4X_RULE.json"):
    if os.path.exists(os.path.join(R6, P, "secrets", f)):
        pins_add[f"{P}/secrets/{f}"] = sha(f"{P}/secrets/{f}")
    else:
        MISSING.append(f)

settings = json.loads(json.dumps(H.DEFAULT_SETTINGS))
frag = {
    "format": "r6-campaign-v4.2-fragment/1",
    "part": "chain (H-D7 item 1: operator chain R aligned to the registration, V-eval4 C1-C3 and C5; item 4: re-blind "
            "derivation rule; item 5: qiskit-ibm-runtime pin from PART api)",
    "status": "DRAFT for the freeze step; simulation only; nothing was submitted to IBM; not reviewed by a person",
    "created": H.now_utc()[:10],
    "producer": f"{P}/draft/c8_chain_fragment.py",
    "base_registration": {"file": "w13_campaign_v4_1/campaign_v4_1.json",
                          "sha256": "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"},
    "new_blocks": {
        "operator_chain": {
            "decision": "H-D7 item 1 (and items 4, 5 where noted)",
            "chain": H.CHAIN,
            "package": P,
            "modules": {k: {"file": v, "sha256": pins_add[v]} for k, v in files.items()},
            "settings": settings,
            "settings_note": "operator settings that decide whether a step may run (layout filters, the simulated "
                             "region, transpile levels / seed, windows, sampler options, runtime pin, probe plan, tags). "
                             "Chain R reads them from this block; run_config.json holds paths only and is hashed into "
                             "RUN_FILES.sha256 at preflight (Fable hardware review Major 3).",
            "run_files_rule": "s0_preflight builds run_config.json from this registration (and the re-blinded instance), "
                              "validates it BEFORE writing, refuses a different configuration in an existing workspace "
                              "(one workspace = one attempt) and writes RUN_FILES.sha256 = registration sha256 + every "
                              "chain file + run_config.json; published before any data; every later step re-hashes and "
                              "refuses on a difference; the first QPU job and every later one need the sha256 READ BACK "
                              "from the public copy.",
            "decode_integrity_C1": "referee_v42.check_decode before any verdict and before unsealing, for every job: "
                                   "(a) commitment recomputed from the decode content with the pinned analyst canonical "
                                   "form and the registration sha256 = decode field = public record; (b) decode.format, "
                                   "job and inputs (campaign, analyst, view, prereg, rule module) = registration, shot "
                                   "file sha256 = file = public record; (c) the pinned analyst re-run on the shot file "
                                   "reproduces the commitment.  Any failure -> that job has no verdict -> no-conclusion "
                                   "(blocking only).",
            "hardened_audit_load_C2": "every file in hardware_package.hardened_audit.files is compared with its pin AT "
                                      "LOAD; isa_audit.py, the vendor registered audit and audit_config.json are executed "
                                      "/ parsed from exactly the verified bytes; any difference -> refuse (no submission).",
            "analyst_directory_C3": "the analyst directory holds exactly the allow-list fixed members + the registration "
                                    "+ the job's shot files (regular files, no symlink, no subdirectory, no __pycache__, "
                                    "no .pyc), each sha256 = allow-list / registration / published shot-file sha256, "
                                    "checked immediately before and after `python -I -B analyst_v41.py`; after the run "
                                    "only out/decode_<job>.json and out/kfg_<job>.json may be new.",
            "budget_C5": "protocol42/budget_v42.py reads every number from the budget block (v4.2: caps fragment rules "
                         "U1, U2, H, W) and accepts the v4.1 shape; a missing / NaN / inf / negative / non-numeric usage "
                         "counts as max(submitted cap, reserve) + tolerance; PRE and P2 stop instead.",
            "usage_reading": "a job's usage is metrics()['usage']['qpu_charge_time_seconds'] only when usage.status == "
                             "'complete' (API facts M02); bounded re-reads (settings.usage); otherwise not reported "
                             "(rule U1).  Remaining allowance = service.usage()['usage_remaining_seconds'] by name, else "
                             "(usage_limit_seconds or usage_allocation_seconds) - usage_consumed_seconds; *_ru values "
                             "are never read as seconds (M03); a dashboard value (--remaining-s) is recorded and the "
                             "smaller of the two is used.",
            "submission_rules": {
                "one_job": "one registered job = one sampler.run call = one IBM job, tags [prefix, reg-<sha16>, job-<J>]",
                "intent": "an intent record is written before sampler.run; an exception after it leaves the intent "
                          "'ambiguous'; no new submission of that job until `reconcile`",
                "reconcile": "IBM jobs with the job's tags created after intent - 1 h: none -> retry only after the user "
                             "confirms the dashboard (--dashboard-shows-none); one -> adopted; several -> the earliest "
                             "creation time is the registered job (rule fixed before any result), the others are "
                             "cancelled, never fetched or analysed, and their usage counts in rule H",
                "client_refusal": "a submission refused by the client library before reaching IBM counts 0 s; it is "
                                  "reconciled like any other (none found) before a retry"
            },
            "fetch_rule": "status first: INITIALIZING / QUEUED / RUNNING -> wait and fetch again (never 'no conclusion'); "
                          "DONE -> result and export once; ERROR with RuntimeJobMaxTimeoutError / code 1305 -> cut by "
                          "the cap -> no conclusion; other ERROR or CANCELLED -> no conclusion",
            "probe_rules": {
                "declared_set": "P1 mandatory; P1b / P2 optional, declared and published before P1 (budget plan)",
                "F1_F7": "must pass, else DO_NOT_START (no campaign; registration unchanged)",
                "F8": "MCM readout e_hat > layout.readout_error_max_control -> choose another placement before PRE; "
                      "> sim_region.readout_error_max -> outside the simulated region -> do not run",
                "F9": "if P1 usage is reported: ratio = usage / P1 pessimistic per-PUB R5 cost; ratio > "
                      "budget_v42.f9_ratio_max (min over PRE, A, B of cap / pessimistic per-PUB cost) -> DO_NOT_START",
                "F11": "P1 refused for its cap -> DO_NOT_START (registration revision needed); P1b / P2 refused for "
                       "the cap -> that optional probe is skipped (0 s, recorded)",
                "F12": "P2 cut and usage <= cap + p2 tolerance -> honoured; otherwise rule U2 -> DO_NOT_START",
                "rep_delay": "backend default rep_delay > budget_v42.rep_delay_max_s (registered caps would cut PRE, A "
                             "or B under the pessimistic overhead) -> do not start"
            },
            "attempt_rules": "one workspace = one attempt; usage of earlier attempts of the same base registration "
                             "inside the 28-day window enters rule H through s0_preflight --prior-attempt-ws; a new "
                             "attempt after any QPU usage is allowed only when rules H and W hold; a pre-data failure "
                             "never changes a cap or a rule; every attempt is published",
            "close_out": "an attempt that ends before any campaign data (probe / pre-job DO_NOT_START, audit alarm, "
                         "refused export, cut job) is closed by s4g_referee final without commitments: outcome.json "
                         "'no-conclusion' with the recorded stop reason; published like any outcome",
            "publication": "every artefact of guide table 0.3 is copied to a public, time-stamped place chosen by the "
                           "user (option 1: public GitHub gist; option 2: a public repository of the user's choice) and "
                           "read back by download + sha256 before the value is used",
            "reblind": {
                "decision": "H-D7 item 4",
                "mandatory_for_hardware": True,
                "rule_file": f"{P}/secrets/REBLIND_V4X_RULE.json",
                "tool": f"{P}/secrets/reblind_v4x.py",
                "checker": f"{P}/secrets/derive_check.py",
                "summary": "fresh IDs (OS CSPRNG) for target / kat / kf; sigma uniform bijection keys -> target IDs "
                           "(secrets.SystemRandom shuffle); KAT keys uniform over the KAT IDs; new Job B order seed and "
                           "commitment; derived registration = frozen registration with only IDs, ID-derived hashes, "
                           "commitments and one 'reblinding' block changed (derive_check.py); output outside any git "
                           "work tree; run by the user right before hardware"
            },
            "runtime": {
                "decision": "H-D7 item 5 (PART api M01, M02, M03, M05, M06, M07)",
                "pin": settings["runtime"]["pin"],
                "reason": "0.52.0 removed different shots per PUB in one SamplerV2 job (A, B, P1 need it); 0.51.0 "
                          "only warns and its top-level SamplerV2 is the server-side sampler; server acceptance of "
                          "mixed shots in 2026-12 is UNVERIFIED and is tested by probe P1 (mixed shots, 21 s cap) "
                          "before any campaign job",
                "smoke_test": f"{P}/guide/ref/api_smoke.py offline + account (no QPU job) before any submission"
            }
        }
    },
    "replace_fields": {
        "calibration_prejob.budget.remaining_needed_after_prejob_s":
            "set to the rule-W requirement before A (reserve_A + tol + reserve_B + tol; 399 s with caps 111 / 278) so "
            "that the pinned prejob_v41.evaluate P5 window test equals rule W; chain R passes min(service, dashboard, "
            "R_start - counted) as remaining_after_s and refuses a non-finite value before calling it (C5)",
        "calibration_prejob.budget.cap_s": "35 (PART caps; equals budget.caps.PRE)",
        "calibration_prejob.audit_hook": "s4c_audit.py --job PRE: registered audit (KF0 product law via "
                                         "circuit_audit.referee_circuit_audit; CAL-type point mass) + hardened audit "
                                         "(KF0 role kf, CALZ/CALT/CALZXT role cal with the block's expected cells); "
                                         "receipt required by s3c_calib.py submit",
        "hardware_package.operator_chain": "chain R v4.2 (operator_chain block); chain T is not registered",
        "hardware_package.alignment_required": "[] (done by the w14 PART chain; evidence: chain RESULTS.md)"
    },
    "pins_add": pins_add,
    "freeze_requirements": [
        "merge with the caps fragment (budget block as in caps/out/campaign_v4_2_budget_fragment_DRAFT.json, incl. "
        "jobs.<name>.max_execution_time_s / reserve_s / counted_in_480 / optional / continue_bound_s, caps, capB_min_s, "
        "order, models, durations_us, durations_us_by_id) and the rule fragment",
        "keep calibration_prejob.budget keys cap_s, overrun_margin_s, remaining_needed_after_prejob_s (read by the "
        "pinned prejob_v41.evaluate)",
        "jobs[A].max_execution_time_s and jobs[B].max_execution_time_s equal budget.caps",
        "draw a NEW Job B order seed for the v4.2 registration only if the Job B ID list changes; the hardware run uses "
        "a re-blinded instance anyway (new seed and commitment there)",
        "re-run package/guide/ref/rehearsal_v42.py on the frozen registration (stub runtime + Aer)"
    ]
}
if MISSING:
    frag["status"] += f"; INCOMPLETE: missing {MISSING}"
out = os.path.join(HERE, "campaign_v4_2_chain_fragment.json")
with open(out, "w") as fh:
    json.dump(frag, fh, indent=1)
print(out, hashlib.sha256(open(out, "rb").read()).hexdigest())
