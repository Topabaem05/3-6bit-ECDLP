"""t4_pipeline_compat.py -- do the re-blinded files work with the PINNED campaign-v4 tools, unchanged?  (w12 secrets)

All pinned modules are loaded read-only from w10_tools / w11_campaign_v4 after a sha256 check against the derived
registration's pins (which equal the rev-1 pins).  Sealed material lives only in a scratch directory.

 a  analyst input check (pinned analyst.verify_inputs) in an EMPTY directory holding only the allow-list files,
    python -I -B: derived registration + fresh view pass; base registration + fresh view and derived registration +
    registered view are refused
 b  referee delivery audit (pinned circuit_audit.referee_circuit_audit) of the 13 renamed QASM files against the fresh
    sealed map: every circuit matches its sealed key (KF: product law); negative: two target keys swapped -> 2
    CIRCUIT_KEY_MISMATCH; the old (exposed) map cannot even address the fresh files
 c  end-to-end noiseless campaign on the exact audit laws (i.i.d. rows): prepare_pubs -> SamplerV2-like results
    with circuit metadata -> pinned export_shots(require_metadata_id=True) -> analyst in the empty directory ->
    gate (pinned referee) -> Job B -> referee_v4.campaign_referee with the fresh sealed map.  Expected: success,
    10/10 CERTIFIED_CORRECT, 0 false.  Negatives: the same decodes judged with two swapped target keys -> 2 false
    certifications reported; with the old map -> refused.  Chain: every decode names the derived registration,
    which embeds the published commitment.
Output: ../out/t4_pipeline_compat.json (counts and verdicts only)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I tests/t4_pipeline_compat.py
"""
import copy
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import numpy as np  # noqa: E402

CFG = json.load(open(C.CONFIG))
BASE_REG = json.load(open(os.path.join(C.R6, CFG["base_registration"]["file"])))
PINS = BASE_REG["pins"]


def pinned(rel, name):
    p = os.path.join(C.R6, rel)
    if C.sha256_file(p) != PINS[rel]:
        raise RuntimeError(f"{rel} differs from its pin")
    return C.load(p, name)


AU = pinned("w10_tools/referee/circuit_audit.py", "audit_pinned")
RF = pinned("w10_tools/referee/referee.py", "referee_pinned")
EX = pinned("w10_tools/operator/export_shots.py", "export_pinned")
RV4 = pinned("w11_campaign_v4/referee_v4.py", "referee_v4_pinned")
ANALYST_FILES = {"analyst.py": "w10_tools/analyst/analyst.py", "rule_s_v3.py": "w10_tools/analyst/rule_s_v3.py",
                 "prereg_rule_s_v3.json": "w10_tools/analyst/prereg_rule_s_v3.json"}

ANALYST_SNIPPET = r"""
import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("analyst", "analyst.py")
A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)
mode, campaign, view = sys.argv[1], sys.argv[2], sys.argv[3]
try:
    if mode == "verify":
        A.verify_inputs(view, campaign, "prereg_rule_s_v3.json")
        print(json.dumps({"ok": True}))
    else:
        exp, shots = sys.argv[4], sys.argv[5:]
        res = A.analyze(shots, view, campaign, "prereg_rule_s_v3.json", "decode_out", expected_campaign_sha256=exp)
        print(json.dumps({"ok": True, "jobs": sorted(res)}))
except Exception as exc:
    print(json.dumps({"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:160]}))
"""


def analyst_dir(root, pub, extra=()):
    d = os.path.join(root, "analyst_empty")
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d)
    for fn, rel in ANALYST_FILES.items():
        shutil.copy2(os.path.join(C.R6, rel), os.path.join(d, fn))
    shutil.copy2(os.path.join(pub, "analyst_view.json"), os.path.join(d, "analyst_view.json"))
    shutil.copy2(os.path.join(pub, "campaign_v4_reblinded.json"), os.path.join(d, "campaign_v4_reblinded.json"))
    for src, name in extra:
        shutil.copy2(src, os.path.join(d, name))
    return d


def run_analyst(d, args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env["OMP_NUM_THREADS"] = "1"
    r = subprocess.run([C.PY, "-I", "-B", "-c", ANALYST_SNIPPET] + args, cwd=d, capture_output=True, text=True,
                       env=env, timeout=900)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"ok": False, "error": "no output: " + r.stderr[-200:]}


def pub_result(cells, cid):
    from qiskit.primitives.containers import BitArray, DataBin, SamplerPubResult
    u, v = cells >> 4, cells & 15
    ca = BitArray(np.asarray(u, np.uint8).reshape(-1, 1), 4)
    cb = BitArray(np.asarray(v, np.uint8).reshape(-1, 1), 4)
    return SamplerPubResult(DataBin(ca=ca, cb=cb, shape=()), metadata={"shots": int(len(u)),
                                                                        "circuit_metadata": {"id": cid}})


t0 = time.time()
TMP = C.scratch("w12s_t4_")
res = {}
try:
    sroot, proot = os.path.join(TMP, "hw_sealed"), os.path.join(TMP, "hw_public")
    rc, out = C.prepare(sroot, proot, "p1", leakscan="require")
    srun, pub = os.path.join(sroot, "p1"), os.path.join(proot, "p1")
    pm = json.load(open(os.path.join(pub, "public_manifest.json")))
    sealed_path = os.path.join(srun, "referee", "sealed_map.json")
    camp_path = os.path.join(pub, "campaign_v4_reblinded.json")
    camp = json.load(open(camp_path))
    camp_sha = C.sha256_file(camp_path)
    res["prepare_ok"] = bool(out.get("ok"))
    # ------------------------------------------------------------------------------------------------ a
    d = analyst_dir(TMP, pub)
    shutil.copy2(os.path.join(C.R6, CFG["base_registration"]["file"]), os.path.join(d, "campaign_base.json"))
    shutil.copy2(os.path.join(C.R6, CFG["base_analyst_view"]["file"]), os.path.join(d, "view_base.json"))
    a_ok = run_analyst(d, ["verify", "campaign_v4_reblinded.json", "analyst_view.json"])
    a_base_campaign = run_analyst(d, ["verify", "campaign_base.json", "analyst_view.json"])
    a_base_view = run_analyst(d, ["verify", "campaign_v4_reblinded.json", "view_base.json"])
    res["a_analyst_inputs"] = dict(derived_passes=a_ok["ok"], base_campaign_refused=not a_base_campaign["ok"],
                                   base_campaign_error=a_base_campaign.get("error", "")[:90],
                                   registered_view_refused=not a_base_view["ok"],
                                   registered_view_error=a_base_view.get("error", "")[:90])
    # ------------------------------------------------------------------------------------------------ b
    sealed = RF.load_sealed(sealed_path)
    circ_dir = os.path.join(srun, "operator", "circuits")
    rb_ids = [i for r in CFG["reblind_roles"] for i in pm["ids_by_role"][r]]
    qasm_by_id = {i: os.path.join(circ_dir, f"{i}.qasm") for i in rb_ids}
    t1 = time.time()
    audit = AU.referee_circuit_audit(qasm_by_id, sealed, tol=1e-9)
    max_tvd = max(r.get("tvd_sealed", r.get("tvd_product", 0.0)) for r in audit["rows"].values())
    tg = sorted(i for i in rb_ids if sealed[i]["role"] == "target")
    swapped = copy.deepcopy(sealed)
    swapped[tg[0]]["key"], swapped[tg[1]]["key"] = swapped[tg[1]]["key"], swapped[tg[0]]["key"]
    same_key = swapped[tg[0]]["key"] == swapped[tg[1]]["key"]
    audit_sw = AU.referee_circuit_audit({i: qasm_by_id[i] for i in tg[:2]}, swapped, tol=1e-9)
    try:
        AU.referee_circuit_audit({tg[0]: qasm_by_id[tg[0]]}, RF.load_sealed(os.path.join(C.R6, CFG["source_sealed_map"]["file"])))
        old_map_refused = False
    except KeyError:
        old_map_refused = True
    res["b_delivery_audit"] = dict(verdict=audit["verdict"], n=audit["n"], n_alarm=audit["n_alarm"],
                                   max_tvd=max_tvd, sec=round(time.time() - t1, 1),
                                   swapped_two_keys_alarms=audit_sw["n_alarm"], swapped_keys_distinct=not same_key,
                                   old_map_cannot_address_fresh_ids=old_map_refused)
    # ------------------------------------------------------------------------------------------------ c
    import qiskit.qasm3
    laws = {}
    for i in rb_ids + pm["ids_by_role"]["cal"]:
        laws[i] = AU.record_law(qiskit.qasm3.loads(open(os.path.join(circ_dir, f"{i}.qasm")).read()))
    rng = np.random.default_rng(20261207)
    work = os.path.join(TMP, "work")
    os.makedirs(work)
    circuits_by_id = {i: qiskit.qasm3.loads(open(os.path.join(circ_dir, f"{i}.qasm")).read()) for i in laws}
    exports, decodes, trail = {}, {}, []

    def run_job(name):
        pubs, ids = EX.prepare_pubs(camp_path, name, circuits_by_id)
        prs = []
        for (qc, _p, shots), cid in zip(pubs, ids):
            assert qc.metadata["id"] == cid
            P = laws[cid] / laws[cid].sum()
            prs.append(pub_result(rng.choice(256, size=shots, p=P), cid))
        sp = os.path.join(work, f"shots_{name}.json")
        ex = EX.export_shots(prs, ids, sp, name, campaign_path=camp_path, require_metadata_id=True)
        exports[name] = ex
        dd = analyst_dir(TMP, pub, extra=[(sp, f"shots_{name}.json")])
        allow = json.load(open(os.path.join(pub, "analyst_allowlist_reblinded.json")))
        allowed = {m["file"] for m in allow["fixed_members"]} | {m["file"] for m in allow["per_campaign_members"]}
        present = set(os.listdir(dd))
        r = run_analyst(dd, ["analyze", "campaign_v4_reblinded.json", "analyst_view.json", camp_sha, f"shots_{name}.json"])
        if not r["ok"]:
            raise RuntimeError("analyst failed: " + r.get("error", ""))
        dec = json.load(open(os.path.join(dd, "decode_out", f"decode_{name}.json")))
        decodes[name] = dec
        return dict(files_only_allowlisted=present <= allowed, n_files=len(present))

    ja = run_job("A")
    kat = RF.referee_kat(decodes["A"], sealed_path, camp)
    gate = RF.gate_decision(decodes["A"], kat, camp, RF.referee_canary(exports["A"], camp))
    jb = run_job("B") if gate["action"] == "RUN_B" else None
    verdict = RV4.campaign_referee(decodes, sealed_path, camp, shot_files=exports)
    tb = [t for t in verdict.get("trail", []) if t.get("job") == "B"]
    # negatives with the same decodes
    sw_path = os.path.join(TMP, "swapped_map.json")
    smj = json.load(open(sealed_path))
    smj["circuits"][tg[0]]["key"], smj["circuits"][tg[1]]["key"] = smj["circuits"][tg[1]]["key"], smj["circuits"][tg[0]]["key"]
    json.dump(smj, open(sw_path, "w"))
    v_sw = RV4.campaign_referee(decodes, sw_path, camp, shot_files=exports)
    try:
        RV4.campaign_referee(decodes, os.path.join(C.R6, CFG["source_sealed_map"]["file"]), camp, shot_files=exports)
        old_refused = False
    except KeyError:
        old_refused = True
    res["c_end_to_end"] = dict(
        analyst_dir_A=ja, analyst_dir_B=jb, gate_action=gate["action"],
        outcome=verdict.get("outcome"), n_certified_correct=verdict.get("n_certified_correct"),
        n_false_reported=verdict.get("n_false_reported"), n_false_raw=verdict.get("n_false_raw"),
        jobs=[t.get("job") for t in verdict.get("trail", [])],
        decodes_name_derived_registration=all(dd["inputs"]["campaign_sha256"] == camp_sha for dd in decodes.values()),
        derived_registration_embeds_commitment=camp[CFG["derived_registration"]["block_name"]]["commitment_sha256"]
        == pm["commitment"]["sha256"],
        export_metadata_checked=all(p["metadata_id_checked"] for ex in exports.values() for p in ex["pubs"]),
        swapped_map_outcome=v_sw.get("outcome"), swapped_map_n_false=v_sw.get("n_false_reported"),
        old_map_refused=old_refused, n_job_b_trail=len(tb))
finally:
    shutil.rmtree(TMP, ignore_errors=True)

a, b, c = res["a_analyst_inputs"], res["b_delivery_audit"], res["c_end_to_end"]
checks = {
    "prepare_ok": res["prepare_ok"],
    "a_derived_passes_and_mixtures_refused": a["derived_passes"] and a["base_campaign_refused"] and a["registered_view_refused"],
    "b_audit_all_match": b["verdict"] == "ALL_CIRCUITS_MATCH_SEALED_KEYS" and b["n"] == 13 and b["n_alarm"] == 0 and
    b["max_tvd"] <= 1e-9,
    "b_audit_negatives": b["swapped_keys_distinct"] and b["swapped_two_keys_alarms"] == 2 and b["old_map_cannot_address_fresh_ids"],
    "c_success": c["gate_action"] == "RUN_B" and c["outcome"] == "success" and c["n_certified_correct"] == 10 and
    c["n_false_reported"] == 0 and c["jobs"] == ["A", "B"],
    "c_isolation_and_chain": c["analyst_dir_A"]["files_only_allowlisted"] and c["analyst_dir_B"]["files_only_allowlisted"]
    and c["decodes_name_derived_registration"] and c["derived_registration_embeds_commitment"] and c["export_metadata_checked"],
    "c_negatives": c["swapped_map_outcome"] == "failure-false-certification" and c["swapped_map_n_false"] == 2 and
    c["old_map_refused"],
}
res["checks"] = checks
res["all_ok"] = all(checks.values())
res["sec"] = round(time.time() - t0, 1)
C.dumpj(res, "t4_pipeline_compat.json")
print(json.dumps({k: v for k, v in res.items() if k != "checks"}, indent=1, default=str)[:3500])
print(json.dumps(checks, indent=1))
print("ALL_OK", res["all_ok"], "sec", res["sec"])
