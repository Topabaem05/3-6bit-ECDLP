"""s1_freeze.py -- build and FREEZE the campaign v4 registration (MILESTONE_H H2; task item 1).

Simulation only: nothing is submitted to IBM, no credentials.  Run AFTER the pre-freeze design screens (s0, s0b, s0c)
and BEFORE the operating-characteristic simulation (s2).  Writes, in this directory:
  analyst_view.json           analyst input (IDs and roles only; X1's view + the two extra canary circuits CALC, CALD)
  analyst_allowlist_v4.json   the exact files the analyst receives (fixed members pinned by sha256)
  campaign_v4.json            the registration (jobs, shots, gate rules, outcome table, caps, constants, sha256 pins)
  campaign_v4.sha256          sha256 of campaign_v4.json (published before any data)
Refuses to overwrite a frozen file with different content unless called with --revise "<reason>"; every revision is
then appended to campaign_v4_revisions.json with the reason (simulation-only: no target data exist).
Checks before freezing: X3's budget tool (hard caps <= 480 s on every allowed path; caps >= expected base/pessimistic
costs), an own re-computation of the same numbers, X3's analyst.verify_inputs (all pins + roles), leak scan (X3).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s1_freeze.py [--revise "reason"]
"""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w11lib as L  # noqa: E402

R6 = L.R6
N_T = 8192
N_CAL_A = 8192          # CALA / CALB in Job A (readout calibration precision, W7 section 4)
N_CANARY = 2048         # CALC / CALD in Job A, every CAL in Job B (canary / drift monitor)
LIMIT_S = 480.0
SAFETY_S = 10.0         # caps sum to <= LIMIT_S - SAFETY_S (integer-second rounding of the platform)
ROLL_MARGIN_S = 5.0
MODELS = {"base": {"overhead_s": 2.0, "rep_delay_s": 0.00025}, "pess": {"overhead_s": 5.0, "rep_delay_s": 0.0005}}
DUR_US = {"target": {"base": 42.7, "pess": 86.2}, "kat": {"base": 42.7, "pess": 86.2},
          "kf": {"base": 42.7, "pess": 86.2}, "cal": {"base": 10.0, "pess": 29.2}}
PATTERNS = dict(L.CAL_PATTERNS_W7, **L.CAL_PATTERNS_X4)

PIN_FILES = [
    "w10_tools/analyst/analyst.py", "w10_tools/analyst/rule_s_v3.py", "w10_tools/analyst/prereg_rule_s_v3.json",
    "w9_rules3/rule_s_v3.py", "w9_rules3/prereg_rule_s_v3.json",
    "w10_tools/operator/export_shots.py", "w10_tools/referee/referee.py", "w10_tools/referee/circuit_audit.py",
    "w10_tools/budget/budget.py", "w10_tools/leakscan.py",
    "w8_hdirect/qasm/manifest.json", "w8_hdirect/compile_hdirect.py", "w8_hdirect/lib/lib_hdirect_T5_by_table.json",
    "w7_campaign/circuits/CALA.qasm", "w7_campaign/circuits/CALB.qasm",
    "w11_campaign_v4/circuits/CALC.qasm", "w11_campaign_v4/circuits/CALD.qasm",
    "w11_campaign_v4/analyst_view.json", "w11_campaign_v4/analyst_allowlist_v4.json",
    "w11_campaign_v4/referee_v4.py",
]


def own_cost(pubs, var, mode):
    m = MODELS[var]
    ns = 1 if mode == "per_job" else len(pubs)
    return ns * m["overhead_s"] + sum(int(p["shots"]) * (m["rep_delay_s"] + DUR_US[p["role"]][var] * 1e-6) for p in pubs)


def write_if_new(path, text, revise):
    if os.path.exists(path):
        with open(path) as fh:
            old = fh.read()
        if old == text:
            return "unchanged"
        if not revise:
            raise SystemExit(f"{os.path.basename(path)} is frozen and differs; use --revise \"reason\"")
    with open(path, "w") as fh:
        fh.write(text)
    return "written"


def main():
    revise = None
    if "--revise" in sys.argv:
        revise = sys.argv[sys.argv.index("--revise") + 1]
    # ------------------------------------------------------------------ analyst view (X1 view + CALC/CALD)
    v1 = L.loadj(os.path.join(L.W8, "analyst_view.json"))
    view = dict(note=("Analyst view of campaign v4 (track X4): IDs and roles only, copied from X1's "
                      "w8_hdirect/analyst_view.json plus the canary circuits CALC and CALD.  The KAT key set is {2, 3}; "
                      "which KAT ID carries which key is sealed with the referee."),
                design=v1["design"], target_ids=sorted(v1["target_ids"]), kat_ids=sorted(v1["kat_ids"]),
                kat_key_set=[2, 3], kf_id=v1["kf_id"], cal_ids=list(PATTERNS),
                cal_patterns=dict(PATTERNS, order="ca[0..3], cb[0..3]"))
    vtxt = json.dumps(view, indent=1) + "\n"
    st_view = write_if_new(os.path.join(HERE, "analyst_view.json"), vtxt, revise)
    vsha = L.sha256_file(os.path.join(HERE, "analyst_view.json"))
    an = os.path.join(L.W10, "analyst", "analyst.py")
    allow = dict(
        title="R6 campaign v4 analyst allow-list (track X4)",
        rule=("The analyst receives ONLY these files, copied into an empty directory, and runs analyst.analyze() with "
              "python -I -B (standard library + numpy).  No sealed map, no circuit file, no noise model, no law file, "
              "no other repository file."),
        fixed_members=[
            dict(file="analyst.py", source="w10_tools/analyst/analyst.py", sha256=L.sha256_file(an), kind="code"),
            dict(file="rule_s_v3.py", source="w10_tools/analyst/rule_s_v3.py (= w9_rules3/rule_s_v3.py)",
                 sha256=L.PIN["rule_s_v3.py"][1], kind="code"),
            dict(file="prereg_rule_s_v3.json", source="w10_tools/analyst/prereg_rule_s_v3.json (= w9_rules3)",
                 sha256=L.PIN["prereg_rule_s_v3.json"][1], kind="pre-registration"),
            dict(file="analyst_view.json", source="w11_campaign_v4/analyst_view.json", sha256=vsha, kind="ids and roles")],
        per_campaign_members=[
            dict(file="campaign_v4.json", sha256="published in w11_campaign_v4/campaign_v4.sha256 before any data"),
            dict(file="shots_A.json", sha256="per-PUB cells_sha256 inside; file sha256 published by the operator"),
            dict(file="shots_B.json", sha256="per-PUB cells_sha256 inside; file sha256 published by the operator")],
        outputs="out_dir/decode_<job>.json; publish commitment_sha256 before the referee opens the sealed map",
        runtime=dict(python=">= 3.11", third_party=["numpy (tested 2.4.6)"],
                     not_needed=["scipy", "qiskit", "qiskit-aer", "W2 decoder", "dmsim"]))
    st_allow = write_if_new(os.path.join(HERE, "analyst_allowlist_v4.json"), json.dumps(allow, indent=1) + "\n", revise)
    # ------------------------------------------------------------------ jobs
    tids, kids, kf = view["target_ids"], view["kat_ids"], view["kf_id"]
    pubsA = [dict(id=c, role="kat", shots=N_T) for c in kids] + [dict(id=kf, role="kf", shots=N_T)] + \
        [dict(id="CALA", role="cal", shots=N_CAL_A), dict(id="CALB", role="cal", shots=N_CAL_A),
         dict(id="CALC", role="cal", shots=N_CANARY), dict(id="CALD", role="cal", shots=N_CANARY)]
    pubsB = [dict(id=c, role="target", shots=N_T) for c in tids] + [dict(id=c, role="kat", shots=N_T) for c in kids] + \
        [dict(id=kf, role="kf", shots=N_T)] + [dict(id=c, role="cal", shots=N_CANARY) for c in PATTERNS]
    # caps: equal per-shot break-even under the pessimistic overhead with one sub-job per PUB, sum = LIMIT - SAFETY
    SA, SB = sum(p["shots"] for p in pubsA), sum(p["shots"] for p in pubsB)
    oA, oB = 5.0 * len(pubsA), 5.0 * len(pubsB)
    c_star = (LIMIT_S - SAFETY_S - oA - oB) / (SA + SB)
    capA, capB = int(math.floor(oA + SA * c_star)), int(math.floor(oB + SB * c_star))
    jobs = [dict(name="A", kind="gate", attempt=1, max_execution_time_s=capA, pubs=pubsA,
                 purpose="KAT gate (k = 2, 3), key-free control KF, MCM readout calibration CALA/CALB, bit-order canaries "
                         "CALA..CALD"),
            dict(name="B", kind="targets", attempt=1, after=dict(job="A", decision="RUN_B"), max_execution_time_s=capB,
                 pubs=pubsB, purpose="10 targets + replica KATs + KF replica + canaries; the only job whose targets are "
                                     "analysed")]
    budget = dict(limit_s=LIMIT_S, models=MODELS, durations_us=DUR_US,
                  durations_note=("R5 model (SPEC section 6, ASSUMPTION): usage = sub-jobs x overhead + sum shots x "
                                  "(rep_delay + duration).  H-direct 42.7 / 86.2 us (W7 s5_hdirect, base / pessimistic); "
                                  "KF 42.34 us base (timing-matched, X1) uses the H-direct value; CAL 10.0 / 29.2 us "
                                  "(W7; CALC/CALD have the same 8-cycle structure)."),
                  caps_rule=(f"caps sum to {LIMIT_S - SAFETY_S:.0f} s ({SAFETY_S:.0f} s safety below the {LIMIT_S:.0f} s "
                             "limit) and give the same per-shot break-even c* for both jobs under the pessimistic "
                             "overhead (5 s per PUB): cap_j = floor(5 n_pubs_j + shots_j c*)"),
                  c_star_ms=1e3 * c_star,
                  rolling_cap=dict(rule=("before B: cap_B' = min(cap_B, floor(limit - U_A - margin)); if U_A > cap_A + "
                                         "margin (the platform did not honour max_execution_time) do not submit B "
                                         "(no conclusion)"), margin_s=ROLL_MARGIN_S),
                  usage_window=("before A: the remaining Open Plan usage in the rolling 28-day window must be >= "
                                f"{capA + capB} s (sum of caps) + {SAFETY_S:.0f} s, else do not start"))
    campaign = dict(
        format="r6-campaign-v4/1",
        revision=1,
        revision_note=("rev 1 (2026-12-07, simulation only, no target data exist): strict replica rule (Job B invalid if a "
                       "replica KAT is not certified) and the delivery audit before EACH job on exactly the submitted "
                       "ISA circuits.  Reason: the rev-0 pipeline-error simulation (out/rev0/s5_pipeline_errors_rev0.json) "
                       "found 9/400 false-certification campaigns for a G<->Q compile swap appearing only in Job B "
                       "(K-layered).  Rev-0 sha256 a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2; "
                       "see campaign_v4_revisions.json."),
        title="R6 campaign v4: H-direct / T5 / (4,4), fixed N_T = 8,192, rule S v3, blind analyst, hard caps",
        status=("FROZEN before any target data.  Simulation only: nothing was submitted to IBM.  All noise and billing "
                "numbers are assumptions (SPEC sections 6 and 8, R5 model)."),
        created="2026-12-07", producer="R6 / X4 (w11_campaign_v4/s1_freeze.py)",
        milestone="MILESTONE_H (M4H); decisions H-D1..H-D5 (auto-approved, user confirmation pending)",
        design=dict(policy="H-direct", layout="T5", ma=4, mb=4, r=11, rule_design="H-direct/T5/(4,4)",
                    a_stages="W1c R-variant blocks (SPEC section 8, exact on reachable-domain columns; H-D2)",
                    b_stages="W1a L-direct full-domain blocks", compiler="w8_hdirect/compile_hdirect.py (coordinates only)",
                    transpile="optimization_level 0 or 1 only, qubits_initially_zero=False; CZ count must stay unchanged"),
        registers=dict(a="ca", b="cb", record="ca[i] -> bit i, cb[i] -> bit 4+i; u = sum ca[i] 2^i, v = sum cb[i] 2^i; "
                                              "cell x = 16u + v"),
        rule=dict(module_file="rule_s_v3.py", module_sha256=L.PIN["rule_s_v3.py"][1],
                  prereg_file="prereg_rule_s_v3.json", prereg_sha256=L.PIN["prereg_rule_s_v3.json"][1],
                  rule_canonical_sha256="d8fc119ad441ebc8e5c31d9681adbd2be13c8f58e628078a9cb4eff51160eff2",
                  constants_note=("alpha1 = alpha2 = 1e-7, statistic, theta grid, split t mod 8 < 2 -> D0 (BitArray row "
                                  "index), independence components and the D0 tie rule are read from the prereg file "
                                  "by rule_s_v3.py (sha256 checked at load)")),
        analyst=dict(module_file="analyst.py", module_sha256=L.sha256_file(an), analyst_view_file="analyst_view.json",
                     analyst_view_sha256=vsha, allowlist_file="analyst_allowlist_v4.json",
                     allowlist_sha256=L.sha256_file(os.path.join(HERE, "analyst_allowlist_v4.json"))),
        order_guard=dict(z=8.0, frac=0.01, rule="flag iff A > E + z sqrt(E+1) + frac N for x, u or v; a flag only blocks"),
        calibration=dict(patterns=PATTERNS, order="ca[0..3], cb[0..3]",
                         canary_rule=("for every CAL PUB the modal cell must equal the pattern cell; else STOP (Job A) / "
                                      "INVALID (Job B).  CALA, CALC, CALD give every record bit position a distinct "
                                      "3-bit signature, so no non-identity record-bit permutation is invisible"),
                         circuits=dict(CALA="w7_campaign/circuits/CALA.qasm", CALB="w7_campaign/circuits/CALB.qasm",
                                       CALC="w11_campaign_v4/circuits/CALC.qasm",
                                       CALD="w11_campaign_v4/circuits/CALD.qasm")),
        kat_key_set=[2, 3],
        N_T=N_T,
        gate=dict(require_kf=True, stop_on_any_order_guard_flag=True,
                  rules=["STOP if the job is incomplete or malformed (missing, short, unknown or duplicate PUB)",
                         "STOP on canary failure (analyst or referee recheck)",
                         "STOP on SWAP_ALARM (a KAT certifies k^-1) or PIPELINE_ERROR (a KAT certifies another key)",
                         "STOP if KF is missing, if rule S certifies a key on KF, if the KF independence e-value >= "
                         "1/alpha2, or if KF's order guard flags",
                         "STOP on any order-guard flag in the gate job",
                         "RUN_B iff both KATs PASS; otherwise STOP (no second attempt is registered)"],
                  code="w10_tools/referee/referee.py: gate_decision (pinned)"),
        job_b_validity=dict(strict_replica=True,
                            rules=["INVALID if the job is incomplete or malformed",
                                   "INVALID on canary failure (analyst or referee recheck)",
                                   "INVALID if a replica KAT certifies a wrong key (k^-1 or other)",
                                   "INVALID if a replica KAT is not certified (strict replica rule, revision 1)",
                                   "INVALID on a KF replica alarm (certification, independence reject, order guard)",
                                   "INVALID on an order-guard flag of a non-target PUB"],
                            code=("w11_campaign_v4/referee_v4.py: job_b_validity / campaign_referee (pinned; wraps the "
                                  "pinned w10_tools/referee/referee.py and adds the strict replica rule)")),
        outcome_table=dict(
            per_target=["CERTIFIED_CORRECT (certified key = sealed key)", "FALSE_CERTIFICATION (certified key != sealed "
                        "key)", "NOT_CERTIFIED", "NOT_ANALYZED (job not run, cut or invalid)"],
            campaign={"success": "Job B valid, all 10 targets CERTIFIED_CORRECT, no false certification",
                      "failure-false-certification": "Job B valid and >= 1 FALSE_CERTIFICATION (also report the others "
                                                     "as unconfirmed)",
                      "partial": "Job B valid, 1-9 CERTIFIED_CORRECT, none false (per-key results only)",
                      "no-conclusion": "pre-submission audit alarm, gate STOP, Job B invalid, job cut by "
                                       "max_execution_time, export refused, or valid job with no certification"},
            code="w11_campaign_v4/referee_v4.py: campaign_referee (wraps X3's referee_targets / campaign_referee)"),
        second_attempt=dict(registered=False,
                            reason=("pre-freeze screen out/s0c_second_attempt.json: the three H3 scenarios pass the gate "
                                    "in ~all trials at 8,192, so a post-STOP attempt cannot raise P(success); where it "
                                    "could matter (x2) no second-attempt size fits the hard cap (A + A2 + B2 caps at "
                                    "1.5 x pessimistic cost: 511 s at N2 = 16,384, more for larger N2); omitting it lets "
                                    "the two caps use the hard budget (higher per-shot break-even)")),
        probes=dict(registered=False, note="no usage probes; if ever added they may only LOWER caps"),
        jobs=jobs, paths=[["A"], ["A", "B"]], budget=budget,
        operator_procedure=[
            "Circuits: X1's w8_hdirect/qasm/<ID>.qasm (bundle pinned by w8_hdirect/qasm/manifest.json, operator side; "
            "check every file's sha256 against it) + CALA..CALD.  Never give circuits, laws or manifests to the analyst.",
            "Transpile for the chosen T5 subgraph with optimization_level 0 or 1 and qubits_initially_zero=False; the CZ "
            "count of every circuit must equal the delivered count; record every ISA circuit's sha256 (operator side).",
            "MANDATORY delivery audit by the referee before EACH job is submitted: "
            "w10_tools/referee/circuit_audit.referee_circuit_audit on the delivered QASM files AND on exactly the "
            "transpiled ISA circuits of that job (exported as OpenQASM 3; same sha256 as submitted).  Any "
            "CIRCUIT_KEY_MISMATCH -> do not submit (no conclusion; fix and re-register).  Job B reuses the audited ISA "
            "circuits of Job A unchanged (same sha256); re-transpiling between jobs requires a new audit.",
            "Sampler options: no twirling, no dynamical decoupling, no other error mitigation; init_qubits=True; default "
            "rep_delay recorded; shots per PUB exactly as registered; one IBM job per registered job; "
            "max_execution_time = the registered cap (or the lower rolling cap).",
            "PUBs via w10_tools/operator/export_shots.prepare_pubs (circuit metadata {id}); export with "
            "export_shots(..., require_metadata_id=True); a refused export ends the campaign with no conclusion.",
            "Analyst: empty directory with the allow-list files only; python -I -B; analyst.analyze(); publish every "
            "commitment_sha256 before the referee opens the sealed map.",
            "Referee: gate_decision after A (with the referee canary recheck from the shot file), job_b_validity + "
            "referee_targets after B; never re-analyse target data outside this registration.",
            "Submit B within 2 h of receiving A's results if the gate says RUN_B; record the execution gap (validity "
            "does not depend on it, THEOREM_v4 section 6 item 4; power may drop with drift).",
        ],
        constants=dict(N_T=N_T, N_KAT=N_T, N_KF=N_T, N_CAL_A_CALA_CALB=N_CAL_A, N_CAL_canary=N_CANARY,
                       order_guard_z=8.0, order_guard_frac=0.01, budget_limit_s=LIMIT_S, caps_safety_s=SAFETY_S,
                       rolling_cap_margin_s=ROLL_MARGIN_S, kat_keys=[2, 3], alpha_from_prereg=True),
        pins={p: L.sha256_file(os.path.join(R6, p)) for p in PIN_FILES},
        pins_note=("sha256 of every code / data file the decision path reads (paths relative to "
                   "research/r6_m4_redesign).  Per-ID circuit hashes are NOT written here (analyst-visible file); the "
                   "circuit bundle is pinned through the operator-side manifest."),
        design_screens={f"w11_campaign_v4/out/{f}": L.sha256_file(os.path.join(L.OUT, f))
                        for f in ("s0_prefreeze.json", "s0b_stage_errors.json", "s0c_second_attempt.json")},
        design_screens_note=("pre-freeze simulations (no target data exist): s0 -> register CALC/CALD (canary-invisible "
                             "bit permutations gave false certifications with CALA/CALB only); s0b -> mandatory delivery "
                             "audit (one-stage-wrong compile errors that keep the KATs); s0c -> no second attempt"),
        theory=dict(document="w9_rules3/THEOREM_v4.md", per_key_bound=9.0e-7, campaign_bound=9.0e-6,
                    assumption="(C_tau): each target's data, given F_0, is i.i.d. product-law or has the true key as weak "
                               "f-maximiser"),
    )
    # ------------------------------------------------------------------ checks before freezing
    BU = L.load_mod(os.path.join(L.W10, "budget", "budget.py"), "budget_x4")
    hc = BU.hard_cap_table(campaign)
    ec = BU.expected_costs(campaign)
    assert hc["ok"] and hc["worst_sum_caps_s"] <= LIMIT_S, hc
    assert all(v["cap_covers_all_variants"] for v in ec.values()), ec
    for j in jobs:                                         # own recomputation
        for var in ("base", "pess"):
            for mode in ("per_job", "per_pub"):
                mine = own_cost(j["pubs"], var, mode)
                assert abs(mine - ec[j["name"]]["cost_s"][f"{var}_{mode}"]) < 1e-9
                assert mine <= j["max_execution_time_s"]
    assert capA + capB <= LIMIT_S - SAFETY_S
    ctxt = json.dumps(campaign, indent=1) + "\n"
    cpath = os.path.join(HERE, "campaign_v4.json")
    old = open(cpath).read() if os.path.exists(cpath) else None
    st_c = write_if_new(cpath, ctxt, revise)
    csha = L.sha256_file(cpath)
    if st_c == "written" and old is not None:
        revp = os.path.join(HERE, "campaign_v4_revisions.json")
        revs = L.loadj(revp) if os.path.exists(revp) else []
        revs.append(dict(old_sha256=L.sha256_bytes(old.encode()), new_sha256=csha, reason=revise))
        L.dumpj(revs, revp)
    with open(os.path.join(HERE, "campaign_v4.sha256"), "w") as fh:
        fh.write(f"{csha}  campaign_v4.json\n")
    # analyst pins + roles (X3's own verification code)
    AN = L.load_mod(an, "analyst_x4_freeze")
    ctx = AN.verify_inputs(os.path.join(HERE, "analyst_view.json"), cpath,
                           os.path.join(L.W10, "analyst", "prereg_rule_s_v3.json"),
                           expected_campaign_sha256=csha)
    # leak scan of the analyst/public registration files (X3 scanner, X1 sealed map as input only)
    scan = subprocess.run([L.PY, "-I", os.path.join(L.W10, "leakscan.py"), "--sealed",
                           os.path.join(L.W8, "referee_sealed", "sealed_manifest.json"), "--rel-to", R6,
                           cpath, os.path.join(HERE, "analyst_view.json"), os.path.join(HERE, "analyst_allowlist_v4.json")],
                          capture_output=True, text=True)
    print("view", st_view, "| allow", st_allow, "| campaign", st_c, csha)
    print("caps A/B", capA, capB, "sum", capA + capB, "c* ms", round(1e3 * c_star, 4))
    print("hard cap worst", hc["worst_path"], hc["worst_sum_caps_s"], "| verify_inputs roles", len(ctx["roles"]))
    print("leakscan exit", scan.returncode, scan.stdout.strip()[-300:])
    if scan.returncode != 0:
        raise SystemExit("leak scan found something in the registration files")


if __name__ == "__main__":
    main()
