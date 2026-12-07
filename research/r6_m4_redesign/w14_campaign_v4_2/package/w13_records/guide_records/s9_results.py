"""s9_results.py -- guide part: machine-readable results.json + leak scan of this directory.

Run: /Users/topamini/code/양자연구/.venv/bin/python -I s9_results.py   (from w13_campaign_v4_1/package/guide)
Reads out/selftest_offline.json and out/selftest_stub_runtime.json (aggregates, no ID, no key), recomputes the
registered budget table with the PINNED budget.py, records sha256 of every input document read and of every file of
this part, and runs the PINNED leakscan.py over this directory with the sealed map as input (no output pairs IDs with
keys).  Nothing here contacts IBM.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "ref"))
import hwlib as H  # noqa: E402

R6 = H.R6_DEFAULT
INPUTS = ["MILESTONE_H.md", "MILESTONE.md", "SPEC.md", "SPEC_v4.md", "REPORT_M4_재설계.md",
          "verification/v_eval3/VERIFICATION_PARALLEL.md", "verification/v_eval3/results_parallel.json",
          "w11_campaign_v4/campaign_v4.json", "w11_campaign_v4/campaign_v4_revisions.json", "w11_campaign_v4/RESULTS.md",
          "w10_tools/API.md", "w8_hdirect/qasm/manifest.json", "../r5_context/RESULTS.md", "../r5_context/sources.json",
          "kf_gap/mitigation/THEOREM_FRAME.md", "kf_gap/physics/RESULTS.md",
          "w13_campaign_v4_1/package/tools/operator/export_hw.py", "w13_campaign_v4_1/package/tools/preflight/run_analyst.py",
          "w13_campaign_v4_1/package/tools/referee/referee_hw.py", "w13_campaign_v4_1/package/tools/budget/budget_hw.py",
          "w13_campaign_v4_1/package/tools/common/amendment.py", "w13_campaign_v4_1/package/audit_tests/isa_audit.py"]


def main():
    cfg = dict(H.DEFAULT_CONFIG)
    campaign, csha, _ = H.load_campaign(cfg)
    BU = H.load_pinned(cfg, campaign, "budget")
    hc, ex, pc, be = BU.hard_cap_table(campaign), BU.expected_costs(campaign), BU.path_costs(campaign), \
        BU.break_even(campaign)
    rolling = {str(u): (BU.next_job_cap(campaign, "B", u, 5.0)["cap_s"] if u <= 138 else "STOP (registered rule)")
               for u in (14.5, 60.2, 133, 138, 150)}
    probes = {k: dict(shots=s, predicted_s=H.probe_prediction(s)) for k, s in
              (("P1", [2048, 512, 1024]), ("P1b", [2048]), ("P2", [16384]))}
    out = {}
    for name in ("selftest_offline", "selftest_stub_runtime"):
        p = os.path.join(HERE, "out", f"{name}.json")
        out[name] = H.load_json(p) if os.path.exists(p) else None
    off, stub = out["selftest_offline"], out["selftest_stub_runtime"]
    inputs = {}
    for rel in INPUTS:
        p = os.path.join(R6, rel)
        inputs[rel] = H.sha256_file(p) if os.path.exists(p) else None
    # leak scan of this part (sealed map as input only)
    ls = os.path.join(R6, cfg["modules"]["leakscan"])
    if H.sha256_file(ls) != campaign["pins"][cfg["modules"]["leakscan"]]:
        raise SystemExit("leakscan.py differs from its pin")
    files = []
    for dp, dn, fs in os.walk(HERE):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for f in fs:
            if f == "results.json" or f.endswith(".pyc"):
                continue
            files.append(os.path.join(dp, f))
    scan_json = os.path.join(HERE, "out", "leakscan_guide.json")
    r = subprocess.run([sys.executable, "-I", ls, "--sealed", os.path.join(R6, cfg["sealed"]), *sorted(files),
                        "--json", scan_json, "--rel-to", HERE], capture_output=True, text=True)
    own = {os.path.relpath(p, HERE): H.sha256_file(p) for p in sorted(files)}
    res = dict(
        part="w13_campaign_v4_1/package/guide", date="2026-12-07", python=sys.version.split()[0],
        submitted_to_ibm=False, credentials_used=False, git_used=False, ibm_runtime_installed=False,
        registration=dict(file="w11_campaign_v4/campaign_v4.json", revision=campaign["revision"], sha256=csha),
        deliverables=["OPERATOR_GUIDE_KO.md", "CHECKLIST_KO.md", "RESULTS.md", "results.json", "COMMANDS.md",
                      "ref/ (reference operator scripts)", "s9_results.py"],
        budget=dict(hard_cap=hc, expected=ex, paths=pc, break_even=be, rolling_cap_B_by_U_A=rolling,
                    probes=probes, probe_reserve_s=cfg["probe"]["reserve_s"]),
        offline_rehearsal=None if off is None else dict(
            ok=off["ok"], seconds=off["seconds"], all_steps_ok=off["all_steps_ok"],
            n_steps=len(off["steps"]), n_negative_steps=sum(1 for s in off["steps"] if s["expected_exit"] != 0),
            probe_P1=off["probe_P1_offline"], probe_adversarial={k: dict(ok=v["ok"], verdict=v.get("verdict"),
                                                                           failed=v.get("failed_checks"))
                                                                  for k, v in off["probe_adversarial"].items()},
            tamper={k: v["ok"] for k, v in off["tamper"].items()}, isa=off["isa"], audit=off["audit"],
            gate=off["gate"], outcome=off["outcome"], script_sha256=off.get("script_sha256")),
        stub_runtime=None if stub is None else dict(
            ok=stub["ok"], seconds=stub["seconds"], all_steps_ok=stub["all_steps_ok"], n_steps=len(stub["steps"]),
            probe_P1=stub["probe_P1"], probe_P2=stub["probe_P2"], job_A=stub["job_A"], gate=stub["gate"],
            gate_overrun=stub["gate_overrun"], outcome=stub["outcome"],
            instance_crn_written_anywhere=stub["instance_crn_written_anywhere"]),
        not_verified_ibm=[
            "BitArray row order (outcome-independent / acquisition order) on IBM Runtime",
            "row alignment of ca/cb registers on IBM Runtime", "circuit_metadata echo in PubResult.metadata",
            "usage reporting field and granularity", "sub-job count (per job / per PUB)",
            "max_execution_time server-side minimum, rounding and enforcement",
            "qiskit-ibm-runtime option and account API names in the installed version",
            "Open Plan availability of ibm_fez / ibm_torino", "ISA representation on the real kingston target",
            "mid-circuit measurement error of the chosen control", "real-device noise beyond the SPEC model"],
        inputs_read_sha256=inputs, files_sha256=own,
        leakscan=dict(exit=r.returncode, n_files=len(files), report="out/leakscan_guide.json",
                      clean=r.returncode == 0))
    H.dump_json(res, os.path.join(HERE, "results.json"))
    print(json.dumps(dict(offline_ok=None if off is None else off["ok"], stub_ok=None if stub is None else stub["ok"],
                          leakscan_exit=r.returncode, n_files=len(files)), indent=1))
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
