"""t8_e2e_aer.py -- END-TO-END synthetic campaign with the qiskit-aer SamplerV2 (w12 tools).

A synthetic campaign with the rev-1 structure (template w11_campaign_v4/campaign_v4.json: job A = 2 KATs + KF + CALA..D,
job B = 10 targets + KAT replicas + KF + CALA..D, same shots/caps/rules; fresh letter-only IDs; synthetic sealed map in a
temporary referee_sealed/) is run through Aer SamplerV2:
  circuits: targets/KATs (and frames) = W4 H-direct QASM3 of their key, KF = the delivered key-free circuit,
            CALA..CALD = the registered calibration circuits; one sampler.run() per registered job.
Honest data: the FROZEN chain (export_shots with require_metadata_id=True as registered -> analyst.analyze ->
referee_v4) and the HARDENED chain (export_hw -> preflight/run_analyst -> referee_hw) get the SAME result objects.
Expected: identical decisions, byte-identical shot files and decode files.
Tamper cases T01..T15 on the same Aer results: the hardened chain must refuse each (no verdict -> no conclusion); the
frozen chain's behaviour is recorded for contrast.
Modes: noiseless | noisy (depolarizing CZ 3e-3, 1q 3e-4, readout 1.2 %) | frames (amendment F = 2, noiseless).
Output: out/t8_e2e_aer_<mode>.json (aggregates only; no IDs, no keys)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B tests/t8_e2e_aer.py <mode>
Nothing here submits anything to IBM or needs credentials.
"""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import hwlib as H  # noqa: E402

MODE = sys.argv[1] if len(sys.argv) > 1 else "noiseless"
assert MODE in ("noiseless", "noisy", "frames")
t0 = time.time()
tmp = tempfile.mkdtemp(prefix=f"w12_t8_{MODE}_")
res = dict(mode=MODE, simulation_only=True, ibm_submissions=0, credentials_used=False)


def log(*a):
    print(f"[{time.time() - t0:7.1f}s]", *a, flush=True)


def cli(script, args):
    p = subprocess.run([H.PY, "-I", "-B", os.path.join(H.TOOLS, script)] + args, capture_output=True, text=True,
                       env={"OMP_NUM_THREADS": "1", "PATH": "/usr/bin:/bin"})
    return p.returncode, (p.stdout.strip().splitlines() or [""])[-1][:160]


try:
    from qiskit_aer.primitives import SamplerV2
    seed = H.seed_of(f"t8|{MODE}")
    fx = H.build_fixture(os.path.join(tmp, "fx"), seed, frames_F=2 if MODE == "frames" else None)
    campaign = H.pinned(fx)
    circuits = H.aer_circuits(fx)
    opts = {} if MODE != "noisy" else {"backend_options": {"noise_model": H.aer_noise_model()}}
    sampler = SamplerV2(seed=seed % 2**31, options=opts)
    results, aer_sec = {}, {}

    def get(job):
        if job not in results:
            pubs, ids = H.EXH.prepare_pubs(campaign, job, circuits)
            f_pubs, f_ids = H.FEX.prepare_pubs(fx["campaign"], job, circuits)
            assert ids == f_ids and [p[2] for p in pubs] == [p[2] for p in f_pubs]
            ts = time.time()
            results[job] = (sampler.run(pubs).result(), ids)
            aer_sec[job] = round(time.time() - ts, 1)
            log("aer job", job, "pubs", len(pubs), "sec", aer_sec[job])
        return results[job]

    # ------------------------------------------------------------------ honest: hardened vs frozen
    hw = H.run_hardened_chain(fx, get, os.path.join(tmp, "hard"))
    log("hardened", hw["verdict"].get("outcome"), "refused", hw["refused"], hw.get("problems"))
    fz = H.run_frozen_chain(fx, get, os.path.join(tmp, "frozen"), require_metadata_id=True)
    log("frozen", fz["verdict"]["outcome"])
    same, sf, sh = H.same_decisions(fz["verdict"], hw["verdict"])
    shot_eq = {j: H.sha(fz["shots"][j]) == H.sha(hw["shots"][j]) for j in fz["shots"]}
    dec_eq = {j: H.sha(os.path.join(tmp, "frozen", "decode", f"decode_{j}.json")) == H.sha(hw["decodes"][j])
              for j in fz["decodes"]}
    hv = hw["verdict"]
    roles = {}
    for j, p in hw["decodes"].items():
        d = json.load(open(p))
        for t in d["tables"].values():
            r = roles.setdefault(t["role"], dict(n=0, certified=0))
            r["n"] += 1
            r["certified"] += int(bool(t.get("certified")))
    res["honest"] = dict(
        identical_decisions=bool(same), shot_files_byte_identical=shot_eq, decode_files_byte_identical=dec_eq,
        outcome_hardened=hv.get("outcome"), outcome_frozen=fz["verdict"]["outcome"],
        n_certified_correct=hv.get("n_certified_correct"), n_false_reported=hv.get("n_false_reported"),
        n_targets=hv.get("n_targets"), trail=[dict(job=t["job"], decision=t.get("action", t.get("validity")))
                                              for t in hv.get("trail", [])],
        tables_by_role=roles, frames=hv.get("frames"), aer_sec=aer_sec,
        inputs_verified_jobs=sorted(hv.get("inputs_verified", {}).get("jobs", {})),
        frozen_signature_outcome=sf["outcome"], hardened_signature_outcome=sh["outcome"])
    log("honest", res["honest"]["identical_decisions"], shot_eq, dec_eq)
    if MODE == "frames":
        # the frozen referee counts frames as independent targets (20 rows); the hardened referee executes the same
        # frozen per-PUB decisions and then applies the F-C rule to the 10 original targets
        fv = fz["verdict"]
        per_pub = hv.get("per_pub_rows_frozen") or {}
        res["honest"]["frames_equivalence"] = dict(
            trail_identical=[(t["job"], t.get("action"), t.get("validity"), sorted(t.get("reasons", [])))
                             for t in fv["trail"]] ==
            [(t["job"], t.get("action"), t.get("validity"), sorted(t.get("reasons", []))) for t in hv["trail"]],
            per_pub_rows_identical={c: r["outcome"] for c, r in fv.get("targets", {}).items()} ==
            {c: r["outcome"] for c, r in per_pub.items()},
            n_per_pub_rows=len(per_pub), n_original_targets=hv.get("n_targets"),
            frozen_outcome=fv["outcome"], hardened_outcome=hv["outcome"])
        raise SystemExit(0)                                  # tamper matrix is mode-independent; run it once

    # ------------------------------------------------------------------ tamper matrix
    T = {}
    good = hw                                                # honest hardened artifacts
    man, dpaths, spaths = good["manifest"], good["decodes"], good["shots"]
    odirs = {j: os.path.dirname(p) for j, p in dpaths.items()}
    coms = [os.path.join(odirs[j], "commitments.json") for j in sorted(odirs)]
    pres = [json.load(open(os.path.join(odirs[j], "preflight_record.json"))) for j in sorted(odirs)]

    def referee(decs=None, shots=None, manifest=None, commitments=None, preflight=None, camp=None, sealed=None):
        try:
            v = H.RFH.campaign_referee(decs or dict(dpaths), sealed or fx["sealed"], camp or campaign,
                                       shots or dict(spaths), manifest or man, commitments or coms,
                                       pres if preflight is None else preflight)
            return dict(refused=False, outcome=v["outcome"])
        except (H.RFH.RefereeInputError, H.P.PinError) as e:
            return dict(refused=True, problems=getattr(e, "problems", [type(e).__name__]))

    def frozen_ref(decs, shots):
        v = H.FRV4.campaign_referee({j: json.load(open(p)) if isinstance(p, str) else p for j, p in decs.items()},
                                    fx["sealed"], fx["campaign_obj"],
                                    shot_files={j: json.load(open(p)) for j, p in shots.items()})
        return dict(outcome=v["outcome"], n_false_reported=v.get("n_false_reported"))

    def wdir(tag):
        d = os.path.join(tmp, "t_" + tag)
        os.makedirs(d, exist_ok=True)
        return d

    # T01 / T02: missing or wrong campaign sha256 at every entry point
    wrong = "0" * 64
    rA = results["A"][0]
    idsA = results["A"][1]
    T["T01_missing_campaign_sha256"] = dict(
        load_campaign=H.refused(lambda: H.P.load_campaign(fx["campaign"], None), H.P.PinError),
        export_plain_dict=H.refused(lambda: H.EXH.export_shots(rA, idsA, os.path.join(wdir("t01"), "s.json"), "A",
                                                               fx["campaign_obj"], os.path.join(wdir("t01"), "m.json")),
                                    H.P.PinError),
        referee_plain_dict=H.refused(lambda: H.RFH.campaign_referee(dict(dpaths), fx["sealed"], fx["campaign_obj"],
                                                                    dict(spaths), man, coms), H.P.PinError),
        budget_plain_dict=H.refused(lambda: H.BUH.next_job_cap(fx["campaign_obj"], "B", {"A": 30.0}), H.P.PinError),
        cli_rc=dict(run_analyst=cli("preflight/run_analyst.py", ["--analyst-dir", fx["pkg"], "--allowlist",
                                                                 fx["allowlist"], "--check-only"])[0],
                    budget=cli("budget/budget_hw.py", [fx["campaign"]])[0],
                    referee=cli("referee/referee_hw.py", ["--campaign", fx["campaign"], "--sealed", fx["sealed"],
                                                          "--decode", *dpaths.values(), "--shots", *spaths.values(),
                                                          "--manifest", man, "--commitments", *coms, "--out",
                                                          os.path.join(wdir("t01"), "referee_sealed", "v.json")])[0]))
    T["T02_wrong_campaign_sha256"] = dict(
        load_campaign=H.refused(lambda: H.P.load_campaign(fx["campaign"], wrong), H.P.PinError),
        cli_rc=dict(budget=cli("budget/budget_hw.py", [fx["campaign"], "--campaign-sha256", wrong])[0],
                    run_analyst=cli("preflight/run_analyst.py", ["--analyst-dir", fx["pkg"], "--allowlist",
                                                                 fx["allowlist"], "--campaign-sha256", wrong,
                                                                 "--check-only"])[0]),
        cli_rc_correct_sha_file=dict(budget=cli("budget/budget_hw.py", [fx["campaign"], "--campaign-sha256-file",
                                                                        fx["sha_file"]])[0]))
    log("T01/T02 done")

    # T03 campaign tampered on disk after its sha256 was published (order guard z 8 -> 80)
    fx3 = dict(fx)
    d3 = wdir("t03")
    c3 = json.load(open(fx["campaign"]))
    c3["order_guard"]["z"] = 80.0
    p3 = os.path.join(d3, "campaign_v4.json")
    with open(p3, "w") as fh:
        fh.write(json.dumps(c3, indent=1) + "\n")
    fx3.update(campaign=p3, campaign_obj=c3)                  # published sha stays fx["sha"]
    h3 = H.run_hardened_chain(fx3, get, os.path.join(d3, "hard"))
    f3 = H.run_frozen_chain(fx3, get, os.path.join(d3, "frozen"), require_metadata_id=True)
    T["T03_campaign_tampered_on_disk"] = dict(hardened_refused=h3["refused"], stage=h3["stage"],
                                              frozen_outcome=f3["verdict"]["outcome"])
    log("T03", T["T03_campaign_tampered_on_disk"])

    # T04 results without circuit metadata ids
    from qiskit.primitives.containers import SamplerPubResult

    def strip(r):
        return [SamplerPubResult(pr.data, metadata={k: v for k, v in pr.metadata.items() if k != "circuit_metadata"})
                for pr in r]

    def getter(transform):
        return lambda job: (transform(results[job][0]), results[job][1])
    d4 = wdir("t04")
    h4 = H.run_hardened_chain(fx, getter(strip), os.path.join(d4, "hard"))
    f4 = H.run_frozen_chain(fx, getter(strip), os.path.join(d4, "frozen"), require_metadata_id=False)
    f4r = H.run_frozen_chain(fx, getter(strip), os.path.join(d4, "frozen_req"), require_metadata_id=True)
    T["T04_no_circuit_metadata"] = dict(hardened_refused=h4["refused"], stage=h4["stage"],
                                        frozen_default_outcome=f4["verdict"]["outcome"],
                                        frozen_with_registered_flag_refused=f4r["export_refused"])

    # T05 mis-paired target results (two target PUB results swapped), with and without metadata
    def swap_targets(r, job):
        r = list(r)
        tpos = [i for i, p in enumerate(H.jobs_of(fx)[job]["pubs"]) if p["role"] == "target"]
        if tpos:
            r[tpos[0]], r[tpos[1]] = r[tpos[1]], r[tpos[0]]
        return r
    d5 = wdir("t05")
    g5 = lambda job: (swap_targets(results[job][0], job), results[job][1])  # noqa: E731
    g5n = lambda job: (strip(swap_targets(results[job][0], job)), results[job][1])  # noqa: E731
    h5 = H.run_hardened_chain(fx, g5, os.path.join(d5, "hard"))
    f5 = H.run_frozen_chain(fx, g5, os.path.join(d5, "frozen"), require_metadata_id=False)
    h5n = H.run_hardened_chain(fx, g5n, os.path.join(d5, "hard_nomd"))
    f5n = H.run_frozen_chain(fx, g5n, os.path.join(d5, "frozen_nomd"), require_metadata_id=False)
    T["T05_mispaired_results"] = dict(
        with_metadata=dict(hardened_refused=h5["refused"], frozen_export_refused=f5["export_refused"]),
        without_metadata=dict(hardened_refused=h5n["refused"], stage=h5n["stage"],
                              frozen_outcome=f5n["verdict"]["outcome"],
                              frozen_n_false_reported=f5n["verdict"].get("n_false_reported")))
    log("T04/T05", T["T04_no_circuit_metadata"], T["T05_mispaired_results"])

    # T06 shot file tampered after export (one cell changed, per-PUB cells_sha256 recomputed)
    def tamper_shot(path):
        s = json.load(open(path))
        p = s["pubs"][0]
        raw = bytearray(base64.b64decode(p["cells_b64"]))
        raw[0] ^= 0x11
        p["cells_b64"] = base64.b64encode(bytes(raw)).decode()
        p["cells_sha256"] = hashlib.sha256(bytes(raw)).hexdigest()
        with open(path, "w") as fh:
            json.dump(s, fh, indent=1)
    d6 = wdir("t06")
    h6 = H.run_hardened_chain(fx, get, os.path.join(d6, "hard"),
                              hooks=dict(after_export=lambda job, sp, m: tamper_shot(sp)))
    sp6 = os.path.join(d6, "shots_A_tampered.json")
    shutil.copy2(spaths["A"], sp6)
    tamper_shot(sp6)
    f6_ok = not H.refused(lambda: H.FA.analyze([sp6], fx["view"], fx["campaign"], fx["prereg"], os.path.join(d6, "fa")))
    T["T06_shot_file_tampered_after_export"] = dict(hardened_refused=h6["refused"], stage=h6["stage"],
                                                    problems=h6.get("problems"), frozen_analyst_accepted=f6_ok)

    # T07 planted json.py in the analyst directory; T08 analyst.py tampered (code that would leave a marker)
    marker7 = os.path.join(tmp, "MARKER_T07")
    marker8 = os.path.join(tmp, "MARKER_T08")

    def plant(job, adir):
        with open(os.path.join(adir, "json.py"), "w") as fh:
            fh.write(f"open({marker7!r}, 'w').write('executed')\nfrom _json import *\n")

    def tamper_analyst(job, adir):
        with open(os.path.join(adir, "analyst.py"), "a") as fh:
            fh.write(f"\nopen({marker8!r}, 'w').write('executed')\n")
    h7 = H.run_hardened_chain(fx, get, os.path.join(wdir("t07"), "hard"), hooks=dict(before_analyst=plant))
    h8 = H.run_hardened_chain(fx, get, os.path.join(wdir("t08"), "hard"), hooks=dict(before_analyst=tamper_analyst))
    T["T07_planted_module_in_analyst_dir"] = dict(hardened_refused=h7["refused"], stage=h7["stage"],
                                                  problems=h7.get("problems"),
                                                  planted_code_executed=os.path.exists(marker7))
    T["T08_analyst_module_tampered"] = dict(hardened_refused=h8["refused"], stage=h8["stage"],
                                            problems=h8.get("problems"), tampered_code_executed=os.path.exists(marker8))
    log("T06-T08", T["T06_shot_file_tampered_after_export"]["hardened_refused"], T["T07_planted_module_in_analyst_dir"],
        T["T08_analyst_module_tampered"])

    # T09 decode tampered after analysis: a target cert_key changed and the in-file commitment recomputed
    d9 = wdir("t09")
    dB = json.load(open(dpaths["B"]))
    tid = sorted(c for c, t in dB["tables"].items() if t["role"] == "target" and t["certified"])[0]
    dB["tables"][tid]["cert_key"] = (dB["tables"][tid]["cert_key"] % 10) + 1
    dB["commitment_sha256"] = H.CM.recompute_commitment(dB)
    p9 = os.path.join(d9, "decode_B.json")
    H.dumpj(dB, p9)
    T["T09_decode_tampered_after_commitment"] = dict(hardened=referee(decs=dict(dpaths, B=p9)),
                                                     frozen=frozen_ref(dict(dpaths, B=p9), spaths))

    # T10 decode from the analyst run on a tampered campaign copy without the sha256 (frozen default)
    d10 = wdir("t10")
    p10c = os.path.join(d10, "campaign_v4.json")
    with open(p10c, "w") as fh:
        fh.write(json.dumps(c3, indent=1) + "\n")
    sp10 = {}
    for j in spaths:                                          # exported without campaign_path (frozen default)
        sp10[j] = os.path.join(d10, f"shots_{j}.json")
        H.FEX.export_shots(results[j][0], results[j][1], sp10[j], j, require_metadata_id=True)
    dec10 = {j: H.FA.analyze([sp10[j]], fx["view"], p10c, fx["prereg"], os.path.join(d10, "dec"))[j] for j in sp10}
    p10 = {}
    for j, d in dec10.items():
        p10[j] = os.path.join(d10, f"decode_{j}.json")
        H.dumpj(d, p10[j])
    com10 = os.path.join(d10, "commitments.json")
    H.dumpj(dict(format="r6-campaign-v4-commitments/1", campaign_sha256=fx["sha"],
                 commitments={j: d["commitment_sha256"] for j, d in dec10.items()}), com10)
    T["T10_decode_from_tampered_campaign"] = dict(hardened=referee(decs=p10, shots=sp10, commitments=[com10],
                                                                   preflight=[]),
                                                  frozen=frozen_ref(p10, sp10),
                                                  note="shot files exported without campaign_path (H6 gap T5c)")

    # T11 operator manifest altered; T12 decode B withheld (selective reporting); T13 shot files swapped between jobs
    d11 = wdir("t11")
    m11 = json.load(open(man))
    m11["jobs"]["B"]["shot_file_sha256"] = "1" * 64
    p11 = os.path.join(d11, "operator_manifest.json")
    H.dumpj(m11, p11)
    T["T11_manifest_altered"] = dict(hardened=referee(manifest=p11))
    T["T12_decode_withheld"] = dict(hardened=referee(decs={"A": dpaths["A"]}, shots={"A": spaths["A"]}),
                                    frozen=frozen_ref({"A": dpaths["A"]}, {"A": spaths["A"]}))
    T["T13_shot_files_swapped"] = dict(hardened=referee(shots={"A": spaths["B"], "B": spaths["A"]}))

    # T14 budget: measured U_A above / below cap_A + 5 s (overrun branch), a normal U_A, and a lowered submitted cap
    capA = int(H.jobs_of(fx)["A"]["max_execution_time_s"])
    over = H.BUH.next_job_cap(campaign, "B", {"A": capA + 6.0})
    under = H.BUH.next_job_cap(campaign, "B", {"A": capA + 4.0})
    normal = H.BUH.next_job_cap(campaign, "B", {"A": 30.0})
    lowered = H.BUH.next_job_cap(campaign, "B", {"A": 106.0}, submitted_caps={"A": 100})
    T["T14_budget_cap_not_honoured"] = dict(
        cap_A=capA,
        over=dict(U_A=capA + 6.0, stop=over["stop"], reasons=over["reasons"]),
        under=dict(U_A=capA + 4.0, stop=under["stop"], reasons=under["reasons"], cap_B=under["cap_s"]),
        normal=dict(U_A=30.0, stop=normal["stop"], cap_B=normal["cap_s"], forecast_B=normal["forecast"]["forecast_s"],
                    worst_total=normal["worst_total_if_submitted_s"]),
        lowered_submitted_cap=dict(cap_A_submitted=100, U_A=106.0, stop=lowered["stop"], reasons=lowered["reasons"]))

    # T15 preflight record of another allow-list; T16 commitments of another campaign file
    pre15 = [dict(pres[0], allowlist_sha256="2" * 64)] + pres[1:]
    T["T15_preflight_record_other_allowlist"] = dict(hardened=referee(preflight=pre15))
    c16 = json.load(open(coms[0]))
    c16["campaign_sha256"] = "3" * 64
    p16 = os.path.join(wdir("t16"), "commitments.json")
    H.dumpj(c16, p16)
    T["T16_commitments_other_campaign"] = dict(hardened=referee(commitments=[p16] + coms[1:]))
    T["T00_honest_inputs_referee_again"] = dict(hardened=referee())
    res["tamper"] = T

    def hard_refused(v):
        if "hardened_refused" in v:
            return bool(v["hardened_refused"])
        if "hardened" in v:
            return bool(v["hardened"]["refused"])
        return None
    checks = {
        "T01": all(v for k, v in T["T01_missing_campaign_sha256"].items() if k != "cli_rc") and
        all(rc == 2 for rc in T["T01_missing_campaign_sha256"]["cli_rc"].values()),
        "T02": T["T02_wrong_campaign_sha256"]["load_campaign"] and
        all(rc == 2 for rc in T["T02_wrong_campaign_sha256"]["cli_rc"].values()) and
        T["T02_wrong_campaign_sha256"]["cli_rc_correct_sha_file"]["budget"] == 0,
        "T03": T["T03_campaign_tampered_on_disk"]["hardened_refused"],
        "T04": T["T04_no_circuit_metadata"]["hardened_refused"],
        "T05": T["T05_mispaired_results"]["with_metadata"]["hardened_refused"] and
        T["T05_mispaired_results"]["without_metadata"]["hardened_refused"],
        "T06": T["T06_shot_file_tampered_after_export"]["hardened_refused"],
        "T07": T["T07_planted_module_in_analyst_dir"]["hardened_refused"] and
        not T["T07_planted_module_in_analyst_dir"]["planted_code_executed"],
        "T08": T["T08_analyst_module_tampered"]["hardened_refused"] and
        not T["T08_analyst_module_tampered"]["tampered_code_executed"],
        "T09": hard_refused(T["T09_decode_tampered_after_commitment"]),
        "T10": hard_refused(T["T10_decode_from_tampered_campaign"]),
        "T11": hard_refused(T["T11_manifest_altered"]),
        "T12": hard_refused(T["T12_decode_withheld"]),
        "T13": hard_refused(T["T13_shot_files_swapped"]),
        "T14": (T["T14_budget_cap_not_honoured"]["over"]["stop"] and
                "CAP_NOT_HONOURED:A" in T["T14_budget_cap_not_honoured"]["over"]["reasons"] and
                "CAP_NOT_HONOURED:A" not in T["T14_budget_cap_not_honoured"]["under"]["reasons"] and
                not T["T14_budget_cap_not_honoured"]["normal"]["stop"] and
                T["T14_budget_cap_not_honoured"]["normal"]["worst_total"] <= 475 and
                "CAP_NOT_HONOURED:A" in T["T14_budget_cap_not_honoured"]["lowered_submitted_cap"]["reasons"]),
        "T15": hard_refused(T["T15_preflight_record_other_allowlist"]),
        "T16": hard_refused(T["T16_commitments_other_campaign"]),
        "T00_honest_accepted": not hard_refused(T["T00_honest_inputs_referee_again"])}
    res["tamper_checks"] = checks
    log("tamper checks", checks)
except SystemExit:
    pass
finally:
    shutil.rmtree(tmp, ignore_errors=True)

h = res.get("honest", {})
fe = h.get("frames_equivalence")
decisions_ok = (bool(fe["trail_identical"] and fe["per_pub_rows_identical"] and fe["hardened_outcome"] == "success")
                if MODE == "frames" and fe else bool(h.get("identical_decisions")))
res["all_ok"] = bool(decisions_ok and all(h.get("shot_files_byte_identical", {0: 0}).values()) and
                     all(h.get("decode_files_byte_identical", {0: 0}).values()) and
                     (MODE == "frames" or all(res.get("tamper_checks", {0: False}).values())))
res["sec"] = round(time.time() - t0, 1)
H.dumpj(res, os.path.join(H.OUT, f"t8_e2e_aer_{MODE}.json"))
log("ALL_OK", res["all_ok"])
