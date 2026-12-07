"""f3_freeze.py -- assemble and FREEZE the campaign v4.1 registration (decision H-D6; w13 PART freeze).

Simulation only: nothing is submitted to IBM, no credentials, no git.  Inputs (all sha256-checked):
  w11_campaign_v4/campaign_v4.json (rev 1, 6763d569...)                         base registration
  w13_campaign_v4_1/protocol/campaign_v4_1_protocol_fragment.json (801113b4...)   H-D6 items (1)-(3), caps, budget
  w13_campaign_v4_1/package/ (results.json, check/results.json, fixed files)    H-D6 item (4)
  w13_campaign_v4_1/theory/results.json                                         item (5) status (PARTIAL: no document)
  freeze/out/f1_seed_commitment.json + the sealed seed file (outside the repo)   new Job B order commitment
Writes (w13_campaign_v4_1/):
  analyst_allowlist_v4_1.json   final analyst allow-list (the DRAFT's members, sha256 unchanged)
  campaign_v4_1.json            the registration
  campaign_v4_1.sha256          sha256 of campaign_v4_1.json (publish before any data)
  campaign_v4_1_revisions.json  revision log (first entry: rev 1 -> v4.1 with the H-D6 reason)
  freeze/out/f3_freeze.json     check record (no IDs, no keys)
Constants are READ from the base registration and the fragment (never retyped here).  Refuses to overwrite a frozen
file with different content unless --revise "<reason>" (appended to the revision log).
Checks before writing: jobs / caps unchanged and recomputed from the registered caps rule, the pinned w10 budget tool
(hard caps on every path, expected costs) + own recomputation, the 600 s allowance arithmetic, fragment pins = current
files, every pin re-hashed, ID lists sorted inside their role, KF-G threshold = ln(1/alpha_KF), pre-job circuit hashes,
the sealed seed opens the commitment (boolean only).  After writing: rev-1 analyst.verify_inputs from an ISOLATED copy of
the allow-list files, referee_v41.Ctx (pinned module loads), pinned leak scanner over the written files.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B f3_freeze.py [--revise "reason"]
"""
import copy
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402

PKG = "w13_campaign_v4_1/package"
PROT = "w13_campaign_v4_1/protocol"
HARDENED_AUDIT_FILES = [f"{PKG}/audit_tests/isa_audit.py", f"{PKG}/audit_tests/referee_isa_audit.py",
                        f"{PKG}/audit_tests/common.py", f"{PKG}/audit_tests/audit_config.json",
                        f"{PKG}/audit_tests/vendor/circuit_audit_w10.py", f"{PKG}/audit_tests/vendor/PROVENANCE.json",
                        "w8_hdirect/kf_build.py"]
FIX_FILES = {
    1: [f"{PKG}/tools/budget/budget_hw.py", f"{PKG}/tools/operator/export_hw.py"],
    2: [f"{PKG}/secrets/reblind.py"],
    3: [f"{PKG}/secrets/reblind.py"],
    4: [f"{PKG}/audit_tests/referee_isa_audit.py"],
    5: [f"{PKG}/guide/ref/hwlib.py", f"{PKG}/guide/ref/s0_preflight.py"],
    6: [f"{PKG}/guide/ref/s4g_referee.py", f"{PKG}/tools/referee/referee_hw.py"],
}


def load_mod(rel_path, name, sha):
    path = F.ab(rel_path)
    with open(path, "rb") as fh:
        raw = fh.read()
    if F.sha256_bytes(raw) != sha:
        raise SystemExit(f"{rel_path}: sha256 differs from its pin")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def read_checked(rel_path, sha):
    raw = open(F.ab(rel_path), "rb").read()
    if F.sha256_bytes(raw) != sha:
        raise SystemExit(f"{rel_path} changed (sha256 {F.sha256_bytes(raw)} != {sha})")
    return json.loads(raw)


def write_if_new(path, text, revise):
    if os.path.exists(path):
        with open(path) as fh:
            old = fh.read()
        if old == text:
            return "unchanged", old
        if not revise:
            raise SystemExit(f"{os.path.basename(path)} is frozen and differs; use --revise \"reason\"")
        with open(path, "w") as fh:
            fh.write(text)
        return "revised", old
    with open(path, "w") as fh:
        fh.write(text)
    return "written", None


def own_cost(campaign, pubs, var, mode):
    m = campaign["budget"]["models"][var]
    dur = campaign["budget"]["durations_us"]
    ns = 1 if mode == "per_job" else len(pubs)
    return ns * m["overhead_s"] + sum(int(p["shots"]) * (m["rep_delay_s"] + dur[p["role"]][var] * 1e-6) for p in pubs)


def build(base, frag, seedrec, pkg_res, pkg_chk, theory_res):
    nb, rb = frag["new_blocks"], frag["replace_blocks"]
    # ------------------------------------------------------------------ allow-list (DRAFT members, final title)
    draft = F.loadj(F.ab(f"{PROT}/analyst_allowlist_v4_1_DRAFT.json"))
    allow = copy.deepcopy(draft)
    allow["title"] = "R6 campaign v4.1 analyst allow-list (w13 PART freeze; members = the protocol DRAFT's, unchanged)"
    allow["per_campaign_members"][0] = dict(
        file="campaign_v4_1.json", sha256="published in w13_campaign_v4_1/campaign_v4_1.sha256 before any data")
    allow["provenance"] = dict(draft_file=f"{PROT}/analyst_allowlist_v4_1_DRAFT.json",
                               draft_sha256=frag["replace_blocks"]["analyst"]["allowlist_sha256"],
                               change="title and the campaign_v4_1.json sha256 note only; fixed_members unchanged")
    allow_text = json.dumps(allow, indent=1) + "\n"
    allow_sha = F.sha256_bytes(allow_text.encode())
    # ------------------------------------------------------------------ registration
    c = copy.deepcopy(base)
    title = frag["suggested_revision_fields"]["title"]
    analyst = copy.deepcopy(rb["analyst"])
    analyst.update(allowlist_file=F.ALLOW_NAME, allowlist_sha256=allow_sha,
                   allowlist_note=("w13_campaign_v4_1/analyst_allowlist_v4_1.json (members = the protocol DRAFT's; "
                                   "module_sha256 (analyst.py) and analyst_view_sha256 unchanged from rev 1)"))
    po = copy.deepcopy(nb["job_b_pub_order"])
    po["commitment_sha256"] = seedrec["commitment_sha256"]
    po["commitment_status"] = (
        "FROZEN: drawn at the freeze step (w13_campaign_v4_1/freeze/f1_seed.py, pub_order_v41.new_seed, OS CSPRNG) into a "
        "sealed file OUTSIDE the repository (block 'pub_order': {seed, commitment_sha256}); the protocol part's draft "
        "commitment (8ab270d9...) is NOT used")
    po["seed_location"] = (
        "sealed file ~/r6_sealed_campaign_v4_1/referee_sealed/pub_order_seed_v4_1.json on the freezing machine (referee "
        "only; mode 0600 in 0700 directories); released to the operator only after the Job A gate says RUN_B and before "
        "Job B is submitted; the referee passes its 'pub_order' block to referee_v41 as sealed_order.  If it is lost, "
        "Job B cannot be validated (INVALID): re-freeze before any data")
    po["reblinded_instance"] = (
        "re-blinding (package secrets/reblind.py, guide U-6) replaces the Job B IDs, so this commitment does not open for "
        "the derived ID list.  A re-blinded instance must draw a NEW seed with pub_order_v41.new_seed for the derived "
        "registered Job B list into its sealed run directory and publish the new commitment with the derived "
        "registration BEFORE any data (reblind.py is not yet v4.1-aware: hardware_package.alignment_required)")
    pre = copy.deepcopy(nb["calibration_prejob"])
    pre["audit_hook"] = ("item (4) is part of this registration: the hardened ISA audit is mandatory for the pre-job too "
                         "(KF0 as a KF-type circuit with ideal point mass at cell 0 and 330 CZ; CALZ / CALT / CALZXT as "
                         "CAL-type circuits with the expected cells of this block); see hardware_package.hardened_audit")
    outcome = copy.deepcopy(rb["outcome_table"])
    outcome["campaign"]["no-conclusion"] += (", hardened ISA audit alarm before a submission, submitted cap above the "
                                             "registered cap")
    ha_cfg = F.loadj(F.ab(f"{PKG}/audit_tests/audit_config.json"))
    proc = list(rb["operator_procedure"])
    assert proc[0].startswith("PRE-JOB") and proc[3].startswith("MANDATORY delivery audit") and \
        proc[4].startswith("Sampler options") and proc[7].startswith("Referee:") and proc[9].startswith("JOB B ORDER"), \
        "fragment operator_procedure layout changed"
    proc[3] = (
        "MANDATORY audits by the referee before EACH QPU job (PRE, A, B), on the delivered QASM files AND on exactly the "
        "transpiled ISA circuits of that job (exported as OpenQASM 3; same sha256 as submitted): (a) the registered "
        "audit w10_tools/referee/circuit_audit.referee_circuit_audit and (b) the hardened ISA audit "
        "(hardware_package.hardened_audit; required checks " + ", ".join(ha_cfg["required_checks"]) + "; KF and KF0 "
        "as KF-type, CALA..CALD / CALZ / CALT / CALZXT as CAL-type, placement on the chosen five T5 qubits).  Submit "
        "only with a receipt in which BOTH audits are clean; any alarm -> do not submit (no conclusion; fix and "
        "re-register).  Job B reuses the audited ISA circuits of Job A unchanged (same sha256); re-transpiling between "
        "jobs requires a new audit.")
    proc[4] = proc[4] + ("  A submitted max_execution_time above the registered cap (or the lower rolling cap) is refused "
                         "before submission; the 'cap not honoured' test uses min(submitted, registered cap) + 5 s "
                         "(hardware_package fix 1).")
    proc[7] = proc[7] + ("  The referee reads every analyst commitment (decode and KF-G) from the PUBLIC record, never "
                         "from the analyst's files alone (hardware_package fix 6).")
    proc[9] = ("JOB B ORDER: after RUN_B the referee releases the sealed order seed (job_b_pub_order.seed_location); the "
               "operator submits Job B in pub_order_v41.derive_order(seed, registered IDs), re-orders the results by "
               "metadata ID (operator_v41.reorder_to_registered), exports in the registered order and publishes the "
               "submission record.")
    proc.insert(0, ("PRE-FLIGHT (before any QPU job): publish this registration's sha256 and RUN_FILES.sha256 (sha256 "
                    "of every package file the operator chain executes or reads, written by the guide's "
                    "s0_preflight.py) in a time-stamped public record; every later step re-hashes and refuses on any "
                    "difference; the pre-job and every campaign submission take the sha256 read back from the public "
                    "record (hardware_package fix 5)."))
    proc.append(("SEALED MATERIAL: ID -> key maps and the Job B order seed live only in referee_sealed/ directories "
                 "OUTSIDE the repository (tools/autosync.sh pushes the repository); a re-blinding run uses the fixed "
                 "package secrets/reblind.py (fixes 2 and 3) extended to v4.1 (hardware_package.alignment_required)."))
    hw = dict(
        decision="H-D6 item 4",
        source=(f"{PKG}/ (fixed copies of w12_hw_package parts; provenance {PKG}/PROVENANCE.json; checks "
                f"{PKG}/check/results.json: {pkg_chk['n_checks']} items, {pkg_chk['n_fail']} FAIL)"),
        fixes=[
            dict(id=1, finding="w12 check 3-1", fix=("budget: a submitted cap above the registered cap is refused "
                 "(SUBMITTED_CAP_ABOVE_REGISTERED); the cap-not-honoured test uses min(submitted, registered) + 5 s"),
                 evidence="package check c1 E2-E3, c7 F1"),
            dict(id=2, finding="w12 check 3-2", fix=("reblind prepare queries git before writing and removes every "
                 ".gitignore it wrote when it refuses"), evidence="package check c3 S6 T2, c7 F2"),
            dict(id=3, finding="w12 check 3-3", fix="reblind refuses a public directory that git ignores "
                 "(--git-check require)", evidence="package check c3c"),
            dict(id=4, finding="w12 check 3-4", fix=("hardened ISA audit CLI accepts a derived (re-blinded) registration, "
                 "its operator manifest and sealed map (sha256 required)"), evidence="package check c3b"),
            dict(id=5, finding="w12 check 3-5", fix=("the guide records the sha256 of every run file and publishes "
                 "RUN_FILES.sha256 with the registration sha256 before any data; later steps refuse on any difference"),
                 evidence="package check c4, c4b H1-H3"),
            dict(id=6, finding="w12 check 2.1 caution 1", fix=("both tool chains state and the guide's scripts check "
                 "that the referee reads the commitments from the public record"), evidence="package check c4 A20, "
                 "c4b G3 / H12, c7 F6")],
        fix_files_sha256={str(k): {p: F.sha256_file(F.ab(p)) for p in v} for k, v in FIX_FILES.items()},
        hardened_audit=dict(
            mandatory=True, jobs=["PRE", "A", "B"],
            files=HARDENED_AUDIT_FILES,
            entry=f"{PKG}/audit_tests/isa_audit.py (audit_job) via the guide's s4c_audit.py; CLI {PKG}/audit_tests/"
                  "referee_isa_audit.py",
            required_checks=ha_cfg["required_checks"], check_groups=ha_cfg["check_groups"],
            config_note=("audit_config.json names rev 1 as its default registration; with this registration the audit "
                         "is run with --campaign / --campaign-sha256 (fix 4); the registered audit module (vendor copy) is "
                         "used only because this registration pins the same w10_tools/referee/circuit_audit.py bytes"),
            evidence=("package check c4 dry run: A 7/7, B 17/17 clean; self-test: KF CZ deletion passes the registered "
                      "audit and is caught by the hardened audit (C1, C2, S); independent re-implementation c2: 0 false "
                      "alarms on 102 benign, 132/132 law-changing caught"),
            known_cost="13/447 benign in-protocol transpile variants with `id` gates alarm (as the registered audit): "
                       "safe side, may block a submission on the day"),
        package_tree=dict(F.tree_digest(PKG), note="aggregate digest of the package as checked (no per-file list)"),
        operator_chain=("chain R (package/guide/ref), ALIGNED to this registration (alignment_required); chain T has no "
                        "v4.1 connectors and is not registered for v4.1.  Operator-chain files are not decision-path pins: "
                        "their sha256 are fixed by RUN_FILES.sha256 published before any data (fix 5); the decision-path "
                        "modules they call are the pins of this registration"),
        alignment_required=[
            "chain R: use the registered pub_order_v41 (sealed seed, registered commitment) instead of the rehearsal "
            "runtime draw (guide/ref/s4p_order.py)",
            "chain R: run the registered analyst entry point analyst_v41.analyze_v41 (KF-G file + commitment, published) "
            "instead of guide/ref/s4f_analyst.py (rev-1 analyst only)",
            "chain R: evaluate the pre-job with the registered prejob_v41.evaluate on this registration's "
            "calibration_prejob block (the package's independent evaluator may stay as a cross-check: 400/400 equal)",
            "chain R config: guide/v41_config_template.json filled with this registration (campaign, campaign_sha256, "
            "revisions, allowlist, modules.referee = w13_campaign_v4_1/protocol/referee_v41.py, v41.kfg.module = "
            "w13_campaign_v4_1/protocol/kfg_v41.py)",
            "secrets/reblind.py: not v4.1-aware (it checks the rev-1 sha256); extend it to derive a v4.1 instance (new "
            "IDs, new Job B order seed and commitment for the derived list) before a re-blinded run",
            "re-run the offline rehearsal, the stub-runtime rehearsal and the Aer dry run with this registration; any "
            "change of a decision-path pin requires a revision of this registration before any data"])
    t_doc = "w9_rules3/THEOREM_v4.md"
    theory = dict(
        document=t_doc, document_sha256=F.sha256_file(F.ab(t_doc)),
        base_document="w6_rigorous/THEOREM.md", base_document_sha256=F.sha256_file(F.ab("w6_rigorous/THEOREM.md")),
        per_key_bound=base["theory"]["per_key_bound"], campaign_bound=base["theory"]["campaign_bound"],
        assumption=(base["theory"]["assumption"] + "; v4.1: conditional on F_0 enlarged by the pre-job records, the audit "
                    "receipts and the sealed Job B order seed (all fixed before any target data)"),
        v4_1_protocol_note=rb["theory"]["v4_1_protocol_note"].split("  The wording fixes")[0],
        item_5=dict(
            status="NOT DONE",
            reason=("THEOREM_v4_1.md does not exist: the write was stopped by a safety classifier in PART theory "
                    "(theory/results.json status " + theory_res["status"].split(":")[0] + ") and again in PART freeze; "
                    "it was not retried and its content was not placed in any other file"),
            known_issue=("THEOREM_v4 proposition 2 (supplement) misdescribes the delivered KF's noiseless law; see "
                         "verification/v_proof2/RESULTS.md section 2 items 1-5.  V-proof2: F-analytic-v4 PROVED; the "
                         "findings do not change the per-key bound or any rule of this registration"),
            evidence_available=["w13_campaign_v4_1/theory/out/t1_kf_law.json", "w13_campaign_v4_1/theory/out/t2_kfg.json",
                                "w13_campaign_v4_1/theory/out/t3_blocking.json",
                                "w13_campaign_v4_1/theory/FORMULA_INDEX.md"],
            required=("a person (or another session) writes the corrected theory document; then revise this "
                      "registration BEFORE any data to pin it (theory.supplement) and record the revision")),
        v_proof2=dict(file="verification/v_proof2/RESULTS.md",
                      sha256=F.sha256_file(F.ab("verification/v_proof2/RESULTS.md"))),
        supplement=None)
    consts = copy.deepcopy(base["constants"])
    consts["v4_1"] = dict(alpha_KF=nb["kf_g"]["alpha_KF"], kf_g_split=nb["kf_g"]["split"],
                          kf_g_lambdas=nb["kf_g"]["lambdas"], kf_g_threshold_log_E=nb["kf_g"]["threshold_log_E"],
                          N_PRE=sorted({p["shots"] for p in nb["calibration_prejob"]["pubs"]}),
                          prejob_cap_s=nb["calibration_prejob"]["budget"]["cap_s"],
                          prejob_overrun_margin_s=nb["calibration_prejob"]["budget"]["overrun_margin_s"],
                          allowance_limit_s=rb["budget"]["allowance_600s"]["limit_s"])
    reg = dict()
    reg["format"] = "r6-campaign-v4.1/1"
    reg["revision"] = "v4.1"
    reg["amendment_revision"] = 0
    reg["revision_note"] = (
        "v4.1 (2026-12-07, simulation only, no target data exist): amendment of campaign v4 rev 1 (sha256 "
        f"{F.BASE_SHA}) by decision H-D6 (MILESTONE_H.md): (1) KF-G, (2) Job B PUB-order randomisation, (3) calibration "
        "pre-job outside the campaign, (4) hardware-package fixes and the mandatory hardened ISA audit.  Item (5) (THEOREM_v4 "
        "proposition 2 wording, V-proof2 wording issues) is NOT included: see theory.item_5.  Frame consistency F-C is "
        "not adopted (amendment.frames.enabled = false).  See campaign_v4_1_revisions.json.")
    reg["title"] = title
    reg["status"] = ("FROZEN before any target data.  Simulation only: nothing was submitted to IBM.  All noise and billing "
                     "numbers are assumptions (SPEC sections 6 and 8, R5 model, kf_gap/physics).  H-D6 item (5) is pending "
                     "(theory.item_5): adding it needs a revision of this registration before any data.  The v4.1 "
                     "re-verification (H1-H6, H8) has not been done.")
    reg["created"] = "2026-12-07"
    reg["producer"] = "R6 / w13 PART freeze (w13_campaign_v4_1/freeze/f3_freeze.py)"
    reg["milestone"] = "MILESTONE_H (M4H); decisions H-D1..H-D6 (auto-approved, user confirmation pending)"
    reg["base_registration"] = dict(file=F.BASE_REL, revision=base["revision"], sha256=F.BASE_SHA)
    reg["amendment"] = dict(nb["amendment"], decision="MILESTONE_H.md H-D6",
                            items={"1": "included (kf_g)", "2": "included (job_b_pub_order)",
                                   "3": "included (calibration_prejob)", "4": "included (hardware_package)",
                                   "5": "NOT included (theory.item_5)"},
                            fragment=dict(file=F.FRAG_REL, sha256=F.FRAG_SHA))
    for k in ("design", "registers", "rule"):
        reg[k] = copy.deepcopy(base[k])
    reg["analyst"] = analyst
    for k in ("order_guard", "calibration", "kat_key_set", "N_T"):
        reg[k] = copy.deepcopy(base[k])
    reg["kf_g"] = copy.deepcopy(nb["kf_g"])
    reg["job_b_pub_order"] = po
    reg["calibration_prejob"] = pre
    reg["gate"] = copy.deepcopy(rb["gate"])
    reg["job_b_validity"] = copy.deepcopy(rb["job_b_validity"])
    reg["outcome_table"] = outcome
    for k in ("second_attempt", "probes", "jobs", "paths"):
        reg[k] = copy.deepcopy(base[k])
    reg["budget"] = copy.deepcopy(rb["budget"])
    reg["operator_procedure"] = proc
    reg["hardware_package"] = hw
    reg["constants"] = consts
    pins = dict(base["pins"])
    for k, v in frag["pins_add"].items():
        if k.endswith("analyst_allowlist_v4_1_DRAFT.json"):
            continue
        pins[k] = v
    pins[F.ALLOW_REL] = allow_sha
    for p in HARDENED_AUDIT_FILES:
        pins[p] = F.sha256_file(F.ab(p))
    reg["pins"] = dict(sorted(pins.items()))
    reg["pins_note"] = (
        "sha256 of every code / data file the decision path reads (paths relative to research/r6_m4_redesign): rev-1 "
        "pins, the v4.1 protocol modules and pre-job circuits, the v4.1 allow-list, the hardened ISA audit files.  Per-ID "
        "circuit hashes are NOT written here (analyst-visible file); the circuit bundle is pinned through the operator-"
        "side manifest.  Operator-chain scripts are fixed by RUN_FILES.sha256 (hardware_package.operator_chain).")
    screens = dict(base["design_screens"])
    screens.update(frag["design_screens"])
    for p in (f"{PKG}/results.json", f"{PKG}/check/results.json", "w13_campaign_v4_1/theory/out/t1_kf_law.json",
              "w13_campaign_v4_1/theory/out/t2_kfg.json", "w13_campaign_v4_1/theory/out/t3_blocking.json",
              "w13_campaign_v4_1/freeze/out/f0_snapshot_before.json", "w13_campaign_v4_1/freeze/out/f1_seed_commitment.json"):
        screens[p] = F.sha256_file(F.ab(p))
    reg["design_screens"] = screens
    reg["design_screens_note"] = (
        base["design_screens_note"] + "; v4.1 (no target data exist): protocol p0-p6 (self-tests, pre-job thresholds, "
        "KF-G honest false STOP, OC, stress families, tool chain, budget), package results + 21-item check, theory "
        "t1-t3 (KF law, KF-G exact checks, blocking toys), freeze f0 snapshot and f1 seed commitment")
    reg["theory"] = theory
    return reg, allow, allow_text, allow_sha


def checks_before(base, frag, reg, BU):
    res = {}
    # 1. jobs / paths unchanged, caps recomputed from the registered rule and constants
    assert reg["jobs"] == base["jobs"] and reg["paths"] == base["paths"]
    k = base["constants"]
    limit, safety = float(k["budget_limit_s"]), float(k["caps_safety_s"])
    oh = float(base["budget"]["models"]["pess"]["overhead_s"])
    J = {j["name"]: j for j in base["jobs"]}
    S = {n: sum(p["shots"] for p in j["pubs"]) for n, j in J.items()}
    O = {n: oh * len(j["pubs"]) for n, j in J.items()}
    cstar = (limit - safety - sum(O.values())) / sum(S.values())
    caps = {n: int(math.floor(O[n] + S[n] * cstar)) for n in J}
    assert caps == {n: j["max_execution_time_s"] for n, j in J.items()}, caps
    assert abs(1e3 * cstar - reg["budget"]["c_star_ms"]) < 1e-9
    assert caps == reg["budget"]["v4_1_caps"]["caps"]
    res["caps"] = dict(caps=caps, c_star_ms=1e3 * cstar, sum=sum(caps.values()))
    # 2. pinned budget tool + own recomputation
    hc, ec = BU.hard_cap_table(reg), BU.expected_costs(reg)
    assert hc["ok"] and hc["worst_sum_caps_s"] <= limit, hc
    assert all(v["cap_covers_all_variants"] for v in ec.values()), ec
    own = {}
    for j in reg["jobs"]:
        for var in ("base", "pess"):
            for mode in ("per_job", "per_pub"):
                mine = own_cost(reg, j["pubs"], var, mode)
                assert abs(mine - ec[j["name"]]["cost_s"][f"{var}_{mode}"]) < 1e-9
                assert mine <= j["max_execution_time_s"]
                own[f"{j['name']}_{var}_{mode}"] = round(mine, 4)
    res["budget_tool"] = dict(worst_path=hc["worst_path"], worst_sum_caps_s=hc["worst_sum_caps_s"], ok=hc["ok"],
                              own_costs_s=own)
    # 3. 600 s allowance arithmetic (pre-job outside the campaign)
    a = reg["budget"]["allowance_600s"]
    pre = reg["calibration_prejob"]["budget"]
    tot_np = pre["cap_s"] + sum(caps.values()) + safety
    tot = tot_np + sum(a["probes_s"].values())
    assert abs(tot_np - a["total_without_probes_s"]) < 1e-9 and abs(tot - a["total_worst_s"]) < 1e-9
    assert tot <= a["limit_s"] and pre["remaining_needed_before_prejob_s"] == tot_np
    assert pre["cost_s"]["pess"]["per_pub_total"] <= pre["cap_s"]
    res["allowance"] = dict(before_prejob_s=tot_np, worst_with_probes_s=round(tot, 4), limit_s=a["limit_s"])
    # 4. KF-G constants
    kg = reg["kf_g"]
    assert abs(kg["threshold_log_E"] - math.log(1.0 / kg["alpha_KF"])) < 1e-12 and kg["blocking_only"]
    assert kg["split"] == [2, 8]
    # 5. fragment pins = current files; every pin re-hashed
    stale = sorted(p for p, s in frag["pins_add"].items() if F.sha256_file(F.ab(p)) != s)
    assert not stale, stale
    bad = sorted(p for p, s in reg["pins"].items() if F.sha256_file(F.ab(p)) != s)
    assert not bad, bad
    res["pins"] = dict(n=len(reg["pins"]), bad=bad, fragment_pins_stale=stale)
    # 6. pre-job circuits
    for p in reg["calibration_prejob"]["pubs"]:
        assert F.sha256_file(F.ab(p["circuit"])) == p["sha256"] == reg["pins"][p["circuit"]]
    # 7. ID lists sorted inside their role (no key order), KAT key set sorted, no per-ID hash
    for j in reg["jobs"]:
        for role in ("target", "kat"):
            ids = [p["id"] for p in j["pubs"] if p["role"] == role]
            assert ids == sorted(ids), (j["name"], role)
    assert reg["kat_key_set"] == sorted(reg["kat_key_set"])
    res["id_order"] = "IDs sorted inside every role block; kat_key_set sorted; no per-ID hash"
    # 8. module paths of the v4.1 blocks are pinned with the same sha256
    for blk, kf, ks in (("kf_g", "module_file", "module_sha256"), ("kf_g", "wrapper_file", "wrapper_sha256"),
                        ("job_b_pub_order", "module_file", "module_sha256"),
                        ("job_b_pub_order", "operator_module_file", "operator_module_sha256"),
                        ("calibration_prejob", "module_file", "module_sha256")):
        assert reg["pins"][reg[blk][kf]] == reg[blk][ks], (blk, kf)
    assert reg["analyst"]["entry_point_sha256"] == reg["kf_g"]["wrapper_sha256"]
    return res


def checks_after(reg_path, reg_sha, allow, written):
    res = {}
    # analyst: rev-1 verify_inputs from an ISOLATED copy of the allow-list members (+ the frozen registration)
    tmp = tempfile.mkdtemp(prefix="w13f_analyst_")
    src = {"analyst.py": "w10_tools/analyst/analyst.py", "rule_s_v3.py": "w10_tools/analyst/rule_s_v3.py",
           "prereg_rule_s_v3.json": "w10_tools/analyst/prereg_rule_s_v3.json",
           "analyst_view.json": "w11_campaign_v4/analyst_view.json",
           "kfg_v41.py": f"{PROT}/kfg_v41.py", "analyst_v41.py": f"{PROT}/analyst_v41.py"}
    try:
        for m in allow["fixed_members"]:
            dst = os.path.join(tmp, m["file"])
            shutil.copyfile(F.ab(src[m["file"]]), dst)
            assert F.sha256_file(dst) == m["sha256"], m["file"]
        shutil.copyfile(reg_path, os.path.join(tmp, "campaign_v4_1.json"))
        code = ("import json,sys,importlib.util,os\n"
                "d=sys.argv[1]\n"
                "sp=importlib.util.spec_from_file_location('an',os.path.join(d,'analyst.py'))\n"
                "AN=importlib.util.module_from_spec(sp);sp.loader.exec_module(AN)\n"
                "ctx=AN.verify_inputs(os.path.join(d,'analyst_view.json'),os.path.join(d,'campaign_v4_1.json'),"
                "os.path.join(d,'prereg_rule_s_v3.json'),None,sys.argv[2])\n"
                "c=ctx['campaign'];import hashlib\n"
                "w=hashlib.sha256(open(os.path.join(d,'analyst_v41.py'),'rb').read()).hexdigest()\n"
                "k=hashlib.sha256(open(os.path.join(d,'kfg_v41.py'),'rb').read()).hexdigest()\n"
                "print(json.dumps(dict(roles=len(ctx['roles']),jobs=sorted(ctx['jobs']),"
                "wrapper_pinned=w==c['kf_g']['wrapper_sha256'],kfg_pinned=k==c['kf_g']['module_sha256'])))\n")
        r = subprocess.run([F.PY, "-I", "-B", "-c", code, tmp, reg_sha], capture_output=True, text=True, cwd=tmp,
                           timeout=600)
        assert r.returncode == 0, r.stderr[-2000:]
        res["analyst_isolated_verify_inputs"] = json.loads(r.stdout.strip().splitlines()[-1])
        assert res["analyst_isolated_verify_inputs"]["wrapper_pinned"] and res["analyst_isolated_verify_inputs"]["kfg_pinned"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # referee: pinned module loads through referee_v41.Ctx (rev-1 referee_v4 -> referee.py, KF-G, PUB order)
    RF41 = load_mod(f"{PROT}/referee_v41.py", "referee_v41_freeze",
                    json.loads(open(reg_path).read())["pins"][f"{PROT}/referee_v41.py"])
    ctx = RF41.Ctx(reg_path, reg_sha, F.R6)
    res["referee_ctx"] = dict(loaded=True, first_job=ctx.RF.first_job(ctx.c), kfg_module=ctx.KG.__name__,
                              pub_order_module=ctx.PO.__name__)
    # the sealed seed opens the registered commitment (boolean only; the order is never derived here)
    seal = F.loadj(F.SEED_FILE)["pub_order"]
    reg_ids = [p["id"] for j in ctx.c["jobs"] if j["name"] == ctx.c["job_b_pub_order"]["job"] for p in j["pubs"]]
    res["sealed_seed_opens_registered_commitment"] = bool(
        ctx.PO.commitment(seal["seed"], reg_ids) == ctx.c["job_b_pub_order"]["commitment_sha256"])
    assert res["sealed_seed_opens_registered_commitment"]
    del seal
    # pinned leak scanner over the written public / analyst files
    scan_json = os.path.join(F.OUT, "f3_leakscan.json")
    r = subprocess.run([F.PY, "-I", "-B", F.ab("w10_tools/leakscan.py"), "--sealed", F.ab(F.SEALED_KEYS_REL),
                        "--rel-to", F.R6, "--json", scan_json] + written, capture_output=True, text=True, timeout=900)
    res["leakscan"] = dict(exit=r.returncode, tail=r.stdout.strip()[-400:], files=[F.rel(p) for p in written])
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    return res


def main():
    revise = sys.argv[sys.argv.index("--revise") + 1] if "--revise" in sys.argv else None
    t0 = time.time()
    base = read_checked(F.BASE_REL, F.BASE_SHA)
    frag = read_checked(F.FRAG_REL, F.FRAG_SHA)
    seedrec = F.loadj(os.path.join(F.OUT, "f1_seed_commitment.json"))
    assert seedrec["opens_commitment"] and seedrec["outside_repository"] and seedrec["differs_from_draft_commitment"]
    pkg_res = F.loadj(F.ab(f"{PKG}/results.json"))
    pkg_chk = F.loadj(F.ab(f"{PKG}/check/results.json"))
    assert pkg_res["check_fail"] == 0 and pkg_chk["n_fail"] == 0, "package checks are not all PASS"
    theory_res = F.loadj(F.ab("w13_campaign_v4_1/theory/results.json"))
    assert not os.path.exists(F.ab(F.THEOREM_REL)), "THEOREM_v4_1.md now exists: pin it (theory.supplement) instead"
    for k in frag["unchanged"]:
        kk = k.split(" ")[0]
        if kk in base and kk not in ("analyst.py",):
            pass
    reg, allow, allow_text, allow_sha = build(base, frag, seedrec, pkg_res, pkg_chk, theory_res)
    BU = load_mod("w10_tools/budget/budget.py", "budget_w10_freeze", base["pins"]["w10_tools/budget/budget.py"])
    pre = checks_before(base, frag, reg, BU)
    st_allow, _ = write_if_new(F.ALLOW_PATH, allow_text, revise)
    assert F.sha256_file(F.ALLOW_PATH) == allow_sha
    text = json.dumps(reg, indent=1) + "\n"
    st_reg, old = write_if_new(F.REG_PATH, text, revise)
    sha = F.sha256_file(F.REG_PATH)
    revs = F.loadj(F.REV_PATH) if os.path.exists(F.REV_PATH) else []
    if not revs:
        revs.append(dict(old_sha256=F.BASE_SHA, old_file=F.BASE_REL, new_sha256=sha, new_file=F.REG_REL,
                         revision="v4.1", amendment_revision=0, date="2026-12-07",
                         reason=("decision H-D6 (MILESTONE_H.md): items (1) KF-G, (2) Job B PUB-order randomisation, (3) "
                                 "calibration pre-job outside the campaign, (4) hardware-package fixes + mandatory hardened "
                                 "ISA audit; item (5) not included (theory document missing); F-C not adopted.  "
                                 "Simulation only, no target data exist.")))
    elif st_reg == "revised":
        revs.append(dict(old_sha256=F.sha256_bytes(old.encode()), new_sha256=sha, date=time.strftime("%Y-%m-%d"),
                         reason=revise))
    assert revs[-1]["new_sha256"] == sha, "revision log does not end at the current registration"
    F.dumpj(revs, F.REV_PATH)
    with open(F.SHA_PATH, "w") as fh:
        fh.write(f"{sha}  {F.REG_NAME}\n")
    post = checks_after(F.REG_PATH, sha, allow,
                        [F.REG_PATH, F.ALLOW_PATH, F.REV_PATH, F.SHA_PATH, os.path.join(F.OUT, "f1_seed_commitment.json")])
    out = dict(registration=F.REG_REL, sha256=sha, status=dict(allowlist=st_allow, registration=st_reg),
               allowlist_sha256=allow_sha, n_pins=len(reg["pins"]), before=pre, after=post,
               items=reg["amendment"]["items"], sec=round(time.time() - t0, 1))
    F.dumpj(out, os.path.join(F.OUT, "f3_freeze.json"))
    print("registration", st_reg, sha)
    print("allow-list", st_allow, allow_sha)
    print("caps", pre["caps"], "| allowance", pre["allowance"])
    print("pins", pre["pins"]["n"], "| analyst", post["analyst_isolated_verify_inputs"], "| seed opens",
          post["sealed_seed_opens_registered_commitment"])
    print("leakscan exit", post["leakscan"]["exit"], post["leakscan"]["tail"][-200:])


if __name__ == "__main__":
    main()
