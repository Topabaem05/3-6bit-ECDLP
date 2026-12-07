"""i1_build_draft.py -- w14 PART integrate, step 1: assemble campaign_v4_2_DRAFT.json (NOT frozen, NOT a registration).

  $PY -I -B i1_build_draft.py            # writes campaign_v4_2_DRAFT.json, .sha256 and out/i1_build.json

Inputs (sha256 recorded; never modified):
  w13_campaign_v4_1/campaign_v4_1.json                          frozen v4.1 (ef50bd3b...)
  w14_campaign_v4_2/caps/out/campaign_v4_2_budget_fragment_DRAFT.json   PART caps  (H-D7 item 2)
  w14_campaign_v4_2/rule/campaign_v4_2_rule_fragment.json       PART rule  (H-D7 item 3)
  w14_campaign_v4_2/package/draft/campaign_v4_2_chain_fragment.json     PART chain (H-D7 items 1, 4, 5)
  w14_campaign_v4_2/integrate/chain/                            this part's copy of chain R (+ fixes F1..)
What the DRAFT adds to the fragments:
  * every decision-path file pinned: v4.1 pins + rule module/note + EVERY chain R file of the integrate copy
    (reference scripts incl. rehearsal tools, protocol42 modules = budget and referee wrapper, probe circuits + manifest,
    re-blind tool / checker / rule) and operator_chain.run_files_pinned = true (preflight refuses an unpinned or changed
    run file: fix F1);
  * constants read from the registration only: budget block (caps), windows, sampler, layout, probe thresholds and
    expected patterns (operator_chain.probe_rules.thresholds / expected_patterns: fix F3);
  * reblind_derivation: the registered derivation rule (what may differ in a derived registration), tool and checker
    (fix F2);
  * duplicate_key_block + randomisation_statistic (PART rule) as pre-registered blocks, outcome_table replaced;
  * theory.item_5 (H-D6 item 5): "pending user decision (safety classifier refused the write twice)".
Deterministic: the same inputs give the same bytes.  No ID -> key information is read or written.
"""
import copy
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W14 = os.path.dirname(HERE)
R6 = os.path.dirname(W14)
OUT = os.path.join(HERE, "out")
DRAFT = os.path.join(HERE, "campaign_v4_2_DRAFT.json")
DRAFT_REVISION = 1            # bumped whenever the DRAFT is rebuilt after a change of an input or a fix

BASE = "w13_campaign_v4_1/campaign_v4_1.json"
BASE_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
CAPS = "w14_campaign_v4_2/caps/out/campaign_v4_2_budget_fragment_DRAFT.json"
RULE = "w14_campaign_v4_2/rule/campaign_v4_2_rule_fragment.json"
CHAIN = "w14_campaign_v4_2/package/draft/campaign_v4_2_chain_fragment.json"
CHAIN_COPY = "w14_campaign_v4_2/integrate/chain"
PKG_ORIG = "w14_campaign_v4_2/package"
CAPS_META = {"format", "status", "created", "decision", "base_registration", "replaces", "verification",
             "v41_comparison", "sensitivities", "open_items", "variant"}
ITEM5_STATUS = "pending user decision (safety classifier refused the write twice)"


def sha_b(b):
    return hashlib.sha256(b).hexdigest()


def sha_f(p):
    with open(p, "rb") as fh:
        return sha_b(fh.read())


def load(rel):
    with open(os.path.join(R6, rel), "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), sha_b(raw)


def chain_files():
    """Every file of the integrate copy of chain R that a run or the re-blinding executes or reads (not draft/)."""
    root = os.path.join(R6, CHAIN_COPY)
    out = []
    for sub in ("guide", "protocol42", "secrets"):
        for dp, dn, fs in os.walk(os.path.join(root, sub)):
            dn[:] = sorted(d for d in dn if d != "__pycache__")
            for f in sorted(fs):
                if f.endswith(".pyc"):
                    continue
                out.append(os.path.relpath(os.path.join(dp, f), R6))
    return sorted(out)


def repath(obj):
    """Replace the PART chain package path by the integrate copy path in every string of a fragment block."""
    if isinstance(obj, dict):
        return {k: repath(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [repath(v) for v in obj]
    if isinstance(obj, str):
        return obj.replace(PKG_ORIG + "/", CHAIN_COPY + "/").replace(PKG_ORIG + " ", CHAIN_COPY + " ")
    return obj


def build():
    base, bsha = load(BASE)
    if bsha != BASE_SHA:
        raise SystemExit("v4.1 registration differs from ef50bd3b")
    caps, caps_sha = load(CAPS)
    rule, rule_sha = load(RULE)
    chain, chain_sha = load(CHAIN)
    # the rule fragment's pins must still hold
    for rel, s in rule["pins_add"].items():
        if sha_f(os.path.join(R6, rel)) != s:
            raise SystemExit(f"rule fragment pin stale: {rel}")
    c = copy.deepcopy(base)
    c["format"] = "r6-campaign-v4.2-DRAFT/1"
    c["revision"] = "v4.2-DRAFT"
    c["amendment_revision"] = 0
    c["draft_revision"] = DRAFT_REVISION
    c["revision_note"] = ("v4.2 DRAFT (2026-12-07, simulation only, no target data exist): amendment of campaign v4.1 "
                          f"(sha256 {BASE_SHA}) by decision H-D7 items 1-5, assembled by w14 PART integrate from the "
                          "PART caps, rule and chain fragments and the integrate copy of chain R.  NOT FROZEN: the "
                          "freeze step re-hashes every input and re-runs the verification (integrate/RESULTS.md).")
    c["title"] = ("R6 campaign v4.2 DRAFT: H-direct / T5 / (4,4), fixed N_T = 8,192, rule S v3, blind analyst, KF-G, "
                  "Job B PUB-order randomisation, calibration pre-job and probes INSIDE the 480 s hard cap, duplicate-key "
                  "block, randomisation p-value, registered chain R and re-blind derivation rule")
    c["status"] = ("DRAFT, NOT FROZEN, NOT A REGISTRATION.  Simulation only: nothing was submitted to IBM.  All noise "
                   "and billing numbers are assumptions (SPEC sections 6 and 8, R5 model).  Every producer, verifier and "
                   "judge is the same model (Claude) in separate sessions; no person reviewed it.  Benchmark, not "
                   "cryptanalysis.")
    c["created"] = "2026-12-07"
    c["producer"] = "R6 / w14 PART integrate (w14_campaign_v4_2/integrate/i1_build_draft.py)"
    c["milestone"] = "MILESTONE_H (M4H); decisions H-D1..H-D7 (auto-approved, user confirmation pending)"
    c["base_registration"] = {"file": BASE, "revision": "v4.1", "sha256": BASE_SHA}
    c["fragments"] = {
        "caps": {"file": CAPS, "sha256": caps_sha, "part": "H-D7 item 2"},
        "rule": {"file": RULE, "sha256": rule_sha, "part": "H-D7 item 3"},
        "chain": {"file": CHAIN, "sha256": chain_sha, "part": "H-D7 items 1, 4, 5",
                  "note": "paths re-pointed from w14_campaign_v4_2/package to the integrate copy " + CHAIN_COPY +
                          " (provenance integrate/PROVENANCE_COPY_INTEGRATE.json; fixes integrate/out/i2_fixes.json)"},
        "api_facts": {"file": "w14_campaign_v4_2/api/API_FACTS.md",
                      "sha256": sha_f(os.path.join(R6, "w14_campaign_v4_2/api/API_FACTS.md")),
                      "part": "H-D7 item 5 (official documentation, read 2026-12-07)"}}
    h_d6 = dict(base["amendment"]["items"])
    h_d6["5"] = "NOT included (theory.item_5): " + ITEM5_STATUS
    c["amendment"] = {
        "format": "r6-campaign-v4-amendment/1", "id": "v4.2", "frames": {"enabled": False},
        "note": "frame consistency F-C NOT adopted (H-D6, H-D7); hook kept, disabled",
        "decision": "MILESTONE_H.md H-D7",
        "items": {"1": "included (operator_chain; hardware_package.alignment_required = [])",
                  "2": "included (budget: probes + pre-job + A + B inside the 480 s hard cap; pre-job cap 35 s)",
                  "3": "included (duplicate_key_block, randomisation_statistic, outcome_table)",
                  "4": "included (reblind_derivation; hardware only on a re-blinded instance)",
                  "5": "included (operator_chain.settings.runtime pin 0.51.0, usage_reading; PART api facts)"},
        "h_d6_items_of_v4_1": h_d6,
        "v41_fragment": base["amendment"]["fragment"]}
    # ---------------------------------------------------------------- PART caps (H-D7 item 2)
    c["budget"] = {k: v for k, v in caps.items() if k not in CAPS_META}
    c["budget"]["variant"] = {k: caps["variant"][k] for k in ("chosen", "definition", "selection_rule", "reason")}
    for j in c["jobs"]:
        j["max_execution_time_s"] = int(caps["caps"][j["name"]])
    jb = caps["jobs"]
    pre = c["calibration_prejob"]
    pre["outside_campaign"] = False
    pre["budget"]["cap_s"] = int(caps["caps"]["PRE"])
    pre["budget"]["overrun_margin_s"] = float(caps["tolerance_s"])
    pre["budget"]["remaining_needed_after_prejob_s"] = float(jb["A"]["reserve_s"] + jb["B"]["reserve_s"]
                                                             + 2 * caps["tolerance_s"])
    pre["budget"]["remaining_needed_before_prejob_s"] = float(caps["minimum_remaining_allowance_s"]["full_set"]["PRE"])
    pre["budget"]["counted"] = "INSIDE the 480 s hard budget (H-D7 item 2; budget.jobs.PRE.counted_in_480)"
    pre["budget"]["v4_2_note"] = ("cap 35 s (V-eval4 C7); remaining_needed_after_prejob_s = rule W before A (reserve A "
                                  "+ tol + reserve B + tol) so that the pinned prejob_v41.evaluate P5 window test equals "
                                  "rule W; remaining_needed_before_prejob_s = rule W before PRE (not read by prejob_v41)")
    pre["timing"] = pre["timing"]
    pre["audit_hook"] = repath(chain["replace_fields"]["calibration_prejob.audit_hook"])
    c["constants"]["v4_1"]["prejob_cap_s"] = int(caps["caps"]["PRE"])
    c["constants"]["v4_2"] = {
        "budget_limit_s": float(caps["limit_s"]), "allowance_s": float(caps["allowance_s"]),
        "tolerance_s": float(caps["tolerance_s"]), "p2_tolerance_s": float(caps["p2_tolerance_s"]),
        "safety_s": float(caps["safety_s"]), "caps_s": dict(caps["caps"]), "capB_min_s": int(caps["capB_min_s"]),
        "prejob_cap_s": int(caps["caps"]["PRE"]),
        "note": "the operative values are budget.* (read by protocol42/budget_v42.py); this block repeats them for readers"}
    c["probes"] = {"registered": True,
                   "note": "v4.2 variant S: P1 mandatory, P1b / P2 optional and declared before P1, all inside the 480 s "
                           "(budget.jobs); circuits pinned (operator_chain.settings.probe_circuits); verdict rules "
                           "operator_chain.probe_rules (thresholds read from this registration)"}
    # integrate fix F4: the caps fragment lists "paths" among the replaced fields, but the pinned w10 budget tool
    # (budget.allowed_paths / next_job_cap, called by the gate) reads campaign["paths"] as the CAMPAIGN job graph
    # (lists of job names).  The DRAFT keeps that graph (v4.1 value, jobs A and B) and carries the caps fragment's
    # attempt-path table (probes, PRE, A, B) as budget.paths (copied with the budget block above).
    c["paths"] = base["paths"]
    c["paths_note"] = ("campaign job graph read by the pinned w10 budget tool (A; A -> B).  The attempt paths with "
                       "probes and the pre-job (all inside the 480 s) are budget.paths (PART caps)")
    # ---------------------------------------------------------------- PART rule (H-D7 item 3)
    for k, v in rule["new_blocks"].items():
        c[k] = v
    for k, v in rule["replace_blocks"].items():
        c[k] = v
    # ---------------------------------------------------------------- PART chain (H-D7 items 1, 4, 5) -> integrate copy
    oc = repath(copy.deepcopy(chain["new_blocks"]["operator_chain"]))
    oc["package"] = CHAIN_COPY
    oc["chain"] = "chain R v4.2 (w14 PART chain, integrate copy with fixes F1..)"
    for key, rel in (("budget_v42", "protocol42/budget_v42.py"), ("referee_v42", "protocol42/referee_v42.py")):
        p = f"{CHAIN_COPY}/{rel}"
        oc["modules"][key] = {"file": p, "sha256": sha_f(os.path.join(R6, p))}
    oc["settings"]["probe_circuits"]["dir"] = f"{CHAIN_COPY}/guide/probe_circuits"
    oc["settings"]["probe_circuits"]["manifest_sha256"] = sha_f(
        os.path.join(R6, CHAIN_COPY, "guide/probe_circuits/probe_manifest.json"))
    oc["probe_rules"]["thresholds"] = {"F5_min_frac_u_equals_v": 0.5, "F13_min_pi1": 0.05,
                                       "F13_max_p11_over_pi1_squared": 1.0 / 3.0}
    oc["probe_rules"]["expected_patterns"] = {"PRB_PAT": "10000111", "PRB_PATC": "01111000"}
    oc["probe_rules"]["constants_note"] = ("F5 / F13 thresholds and the PAT / PATC patterns are read from here by "
                                          "s3_probe.py (integrate fix F3); F6 uses order_guard, F8 operator_chain."
                                          "settings.layout, F9 / F12 the budget block")
    oc["run_files_pinned"] = True
    oc["run_files_rule_v42"] = ("every file chain R executes or reads (RUN_FILES.sha256 inventory, instance files "
                                "excepted) must be pinned by this registration and equal its pin; s0_preflight refuses "
                                "otherwise before writing anything (integrate fix F1)")
    oc["runtime"]["smoke_test"] = oc["runtime"]["smoke_test"].replace(PKG_ORIG, CHAIN_COPY)
    oc["documents"] = {rel: sha_f(os.path.join(R6, CHAIN_COPY, rel)) for rel in
                       ("guide/OPERATOR_GUIDE_KO.md", "guide/CHECKLIST_KO.md")}
    c["operator_chain"] = oc
    # ---------------------------------------------------------------- re-blind derivation rule (H-D7 item 4)
    rr, rr_sha = load(f"{CHAIN_COPY}/secrets/REBLIND_V4X_RULE.json")
    c["reblind_derivation"] = {
        "decision": "H-D7 item 4; V-eval4 condition C4",
        "mandatory_for_hardware": True,
        "rule_file": f"{CHAIN_COPY}/secrets/REBLIND_V4X_RULE.json", "rule_sha256": rr_sha,
        "tool_file": f"{CHAIN_COPY}/secrets/reblind_v4x.py",
        "tool_sha256": sha_f(os.path.join(R6, CHAIN_COPY, "secrets/reblind_v4x.py")),
        "check_file": f"{CHAIN_COPY}/secrets/derive_check.py",
        "check_sha256": sha_f(os.path.join(R6, CHAIN_COPY, "secrets/derive_check.py")),
        "who_and_when": "run by the USER on their machine right before the hardware run (after the freeze, before "
                        "s0_preflight); output directory outside every git work tree; sealed files mode 0600 in 0700 "
                        "directories; nothing of it enters the repository",
        "draws": rr["draws"],
        "may_differ_in_a_derived_registration": rr["derived_registration"]["rule"],
        "reblinding_block_keys": rr["derived_registration"]["reblinding_block_keys"],
        "everything_else": "identical bytes-relevant values (caps, shots, roles, rules, pins, thresholds, text); "
                           "derive_check.py (public mode) proves it and s0_preflight runs it before configuring",
        "enforced_by": ["reblind_v4x.py refuses a rule / tool that differs from this block",
                        "derive_check.py checks reblinding.rule_sha256 / tool_sha256 against this block",
                        "s0_preflight.py --instance refuses an instance of another rule / tool or a failing "
                        "derive_check (integrate fix F2)"],
        "randomisation_dependency": "randomisation_statistic.design_assumption (R) (sigma uniform, independent of the "
                                    "non-target sealed information) holds only for an instance derived by this rule",
        "commitment_scheme": rr["commitment_scheme"]}
    po = c["job_b_pub_order"]
    po["reblinded_instance"] = ("every hardware run uses a re-blinded instance (reblind_derivation): it replaces the Job "
                                "B IDs and draws its own order seed and commitment (reblinding.job_b_pub_order_"
                                "commitment_sha256); the v4.1 commitment above stays the one of the canonical ID list "
                                "(unchanged in v4.2) and is never opened for a derived ID list")
    # ---------------------------------------------------------------- hardware package
    hp = c["hardware_package"]
    hp["decision"] = "H-D6 item 4; H-D7 item 1"
    hp["source"] = (f"{CHAIN_COPY}/ (integrate copy of w14 PART chain package/: guide, protocol42, secrets tools; "
                    "provenance integrate/PROVENANCE_COPY_INTEGRATE.json, fixes integrate/out/i2_fixes.json); the "
                    "hardened audit stays the w13 files below (pinned)")
    hp["operator_chain"] = "chain R v4.2 (operator_chain block); chain T is not registered"
    hp["alignment_required"] = []
    hp["v4_2_review_handling"] = ("Fable 5.2 Max hardware-package review (verification/fable_egm_v41/egm_v41_raw.json "
                                  "reviews[2]): handled by w14 PART chain (package/RESULTS.md section 2) and checked end "
                                  "to end by w14 PART integrate (integrate/RESULTS.md)")
    files = chain_files()
    digest = sha_b("".join(f"{r}:{sha_f(os.path.join(R6, r))}\n" for r in files).encode())
    hp["package_tree"] = {"root": CHAIN_COPY, "n_files": len(files), "digest": digest,
                          "note": "aggregate digest of the integrate chain copy (every file is also pinned)"}
    c["operator_procedure"] = [
        "GUIDE: integrate/chain/guide/OPERATOR_GUIDE_KO.md (pinned in operator_chain.documents); every number is read "
        "from this registration by the pinned chain R scripts.",
        "RE-BLIND (user, right before hardware): reblind_v4x.py prepare -> derive_check.py public + referee -> publish "
        "the four public files and read them back (reblind_derivation).",
        "PRE-FLIGHT: s0_preflight.py --instance: validates everything BEFORE writing (run files = registration pins, "
        "derive_check public, sealed files outside the repository, versions) -> RUN_FILES.sha256 published and read "
        "back; api_smoke.py offline + account (no QPU job).",
        "NO-QPU PREPARATION: backend check, placement inside the registered filters and the simulated region, ISA "
        "preparation (level 0 or 1, CZ count unchanged), registered + hardened ISA audit of A and B (hardened files "
        "hash-checked at load, C2), sealed Job B seed opens the registered commitment.",
        "PROBES: declare P1 [+P1b] [+P2] and publish; P1 -> P1b -> P2 with the registered caps; verdict rules "
        "operator_chain.probe_rules; budget rules U1, U2, H, W before and after each job.",
        "PRE-JOB: build + audit (KF0 kf-type, CAL types) -> submit (cap 35 s) -> fetch -> usage -> evaluate with the "
        "pinned prejob_v41 (package evaluator only cross-checks) -> START valid 2 h.",
        "JOB A: submit with the registered cap -> fetch (status first) -> usage final -> analyst (C3 directory check, "
        "python -I -B analyst_v41.py) -> publish commitments + shot sha256 -> gate (C1, rev-1 gate + KF-G, U2, rule H "
        "rolled cap_B' >= capB_min) -> release the sealed order.",
        "JOB B: within 2 h of A's results; PUBs in the sealed order (operator_v41), results re-ordered by metadata id; "
        "analyst; publish; order verify; final (C1 -> duplicate-key block published -> unseal -> referee_v41 -> v4.2 "
        "statuses + randomisation p-value); s6 package; account clean-up.",
        "IDEMPOTENT SUBMISSION: intent record before sampler.run; any error -> reconcile (adopt / void after the "
        "dashboard check / earliest of duplicates); no-data close-out: s4g final without commitments.",
        "SEALED MATERIAL: only in referee_sealed/ directories outside the repository; no file pairs an ID with a key "
        "elsewhere."]
    # ---------------------------------------------------------------- pins
    pins = dict(c["pins"])
    pins.update(rule["pins_add"])
    for rel in files:
        pins[rel] = sha_f(os.path.join(R6, rel))
    c["pins"] = dict(sorted(pins.items()))
    c["pins_note"] = ("sha256 of every code / data file the decision path or chain R reads (paths relative to "
                      "research/r6_m4_redesign): v4.1 pins, PART rule module and note, and every file of the integrate "
                      "copy of chain R (reference scripts incl. the rehearsal tools rehearsal_v42.py / "
                      "stub_runtime_src.py, protocol42 budget + referee wrapper, probe circuits + manifest, re-blind "
                      "tool / checker / rule, guide documents)")
    ds = dict(c["design_screens"])
    ds.update(rule["design_screens"])
    for rel in ("w14_campaign_v4_2/caps/out/c1_caps.json", "w14_campaign_v4_2/caps/out/c2_sweep.json",
                "w14_campaign_v4_2/package/check42/out/t1_budget_crosscheck.json",
                "w14_campaign_v4_2/package/check42/out/t2_reblind_frozen_v41.json"):
        ds[rel] = sha_f(os.path.join(R6, rel))
    c["design_screens"] = dict(sorted(ds.items()))
    c["verification_pending"] = ("integrate end-to-end runs on this DRAFT: integrate/out/*.json (written after the "
                                 "DRAFT; the freeze step pins them as design screens and re-runs the independent "
                                 "verification of H3, H4, H5, H8 on the frozen files)")
    # ---------------------------------------------------------------- theory (H-D6 item 5)
    th = c["theory"]
    th["item_5"]["status"] = ITEM5_STATUS
    th["item_5"]["v4_2_note"] = ("H-D7 does not include it; the DRAFT does not pin any theory document for item 5 and "
                                 "does not restate its planned content; the user decides (MILESTONE_H.md)")
    th["v4_2_rule_note"] = rule["theory_note"]
    th["v4_2_statement"] = ("H-D7 items 1-5 only block or report (gate, validity, duplicate-key block, budget refusals, "
                            "C1-C3); the per-key bound 9e-7 and the campaign bound 9e-6 (THEOREM_v4, under C_tau) are "
                            "unchanged (rule note section 2); the randomisation p-value is a design-based statement "
                            "under (R) and (P) and decides nothing")
    return c, dict(base=BASE_SHA, caps=caps_sha, rule=rule_sha, chain=chain_sha, n_chain_files=len(files),
                   chain_digest=digest)


def main():
    c, rec = build()
    raw = (json.dumps(c, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    with open(DRAFT, "wb") as fh:
        fh.write(raw)
    sha = sha_b(raw)
    with open(DRAFT.replace(".json", ".sha256"), "w") as fh:
        fh.write(f"{sha}  campaign_v4_2_DRAFT.json\n")
    # self-check: every pin holds, the budget block parses with the pinned budget_v42, module paths resolve
    bad = [k for k, v in c["pins"].items() if not os.path.exists(os.path.join(R6, k)) or sha_f(os.path.join(R6, k)) != v]
    import importlib.util
    bp = os.path.join(R6, c["operator_chain"]["modules"]["budget_v42"]["file"])
    spec = importlib.util.spec_from_file_location("bv42", bp)
    BV = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(BV)
    R = BV.rules(c)
    out = dict(draft=os.path.relpath(DRAFT, R6), sha256=sha, draft_revision=DRAFT_REVISION, inputs=rec,
               n_pins=len(c["pins"]), pins_ok=not bad, bad_pins=bad, budget_mode=R["mode"],
               caps={n: j["cap_s"] for n, j in R["jobs"].items()}, capB_min=R["capB_min"], tol=R["tol"],
               item5=c["theory"]["item_5"]["status"])
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "i1_build.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
