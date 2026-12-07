"""s9_results.py -- aggregate the secrets-part tests into results.json and PROVENANCE.json, and leak-scan this part's
own files with the old (exposed) referee map.  Writes no ID and no key.
Run (after tests/t1..t4): /Users/topamini/code/양자연구/.venv/bin/python -I s9_results.py
"""
import hashlib
import importlib.util
import json
import os
import time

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
REPO = os.path.dirname(os.path.dirname(R6))
CFG = json.load(open(os.path.join(HERE, "reblind_config.json")))


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


tests = {}
for t in ("t1_reblind_unit", "t2_git_autosync", "t3_leakscan_public", "t4_pipeline_compat"):
    p = os.path.join(HERE, "out", t + ".json")
    tests[t] = json.load(open(p)) if os.path.exists(p) else None
reg = json.load(open(os.path.join(R6, CFG["base_registration"]["file"])))
read_files = {
    CFG["base_registration"]["file"]: "base registration (rev 1)",
    CFG["base_analyst_view"]["file"]: "base analyst view",
    CFG["base_allowlist"]["file"]: "base allow-list",
    CFG["source_manifest"]["file"]: "QASM bundle manifest (pinned)",
    CFG["source_sealed_map"]["file"]: "old referee map (exposed; read for role/key carry-over only)",
    "w10_tools/leakscan.py": "leak scanner (vendored byte copy)",
    "w10_tools/analyst/analyst.py": "pinned analyst (tests, read-only)",
    "w10_tools/analyst/rule_s_v3.py": "pinned rule (tests, read-only)",
    "w10_tools/analyst/prereg_rule_s_v3.json": "pinned prereg (tests, read-only)",
    "w10_tools/operator/export_shots.py": "pinned exporter (tests, read-only)",
    "w10_tools/referee/referee.py": "pinned referee (tests, read-only)",
    "w10_tools/referee/circuit_audit.py": "pinned delivery audit (tests, read-only)",
    "w11_campaign_v4/referee_v4.py": "pinned referee v4 (tests, read-only)",
}
for cid, rel in reg["calibration"]["circuits"].items():
    read_files[rel] = f"calibration circuit {cid}"
prov = {
    "format": "r6-w12-secrets-provenance/1",
    "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "copied": [{"to": "vendor/leakscan.py", "from": "research/r6_m4_redesign/w10_tools/leakscan.py",
                "sha256_source": sha(os.path.join(R6, "w10_tools", "leakscan.py")),
                "sha256_copy": sha(os.path.join(HERE, "vendor", "leakscan.py")),
                "registration_pin": reg["pins"]["w10_tools/leakscan.py"], "modified": False}],
    "read_only_inputs": [{"path": "research/r6_m4_redesign/" + rel, "role": why, "sha256": sha(os.path.join(R6, rel)),
                          "pinned_in_registration": reg["pins"].get(rel)} for rel, why in sorted(read_files.items())],
    "repository_files_read": [{"path": "tools/autosync.sh", "sha256": sha(os.path.join(REPO, "tools", "autosync.sh")),
                               "use": "byte copy run inside scratch git repositories (t2)"},
                              {"path": ".gitignore", "sha256": sha(os.path.join(REPO, ".gitignore")),
                               "use": "content copied into scratch repositories (t2); not modified"}],
    "qasm_files_read": "13 files listed in w8_hdirect/qasm/manifest.json (each checked against it); not copied into "
                       "this directory",
    "not_modified": "nothing under w8_hdirect, w10_tools, w11_campaign_v4, verification or the repository root was "
                    "written; no git command ran in the real repository",
}
for e in prov["read_only_inputs"]:
    if e["pinned_in_registration"] is not None:
        e["matches_pin"] = e["sha256"] == e["pinned_in_registration"]
with open(os.path.join(HERE, "PROVENANCE.json"), "w") as fh:
    json.dump(prov, fh, indent=1)

# self-scan of this part with the old referee map (no fresh map exists outside scratch)
PS = load(os.path.join(HERE, "public_scan.py"), "ps_s9")
old_sealed = os.path.join(R6, CFG["source_sealed_map"]["file"])
self_scan = PS.run_scan(None, None, [old_sealed], cfg=CFG, r6_dir=R6, extra_paths=[HERE])
own_files = []
for root, dirs, files in os.walk(HERE):
    dirs[:] = [d for d in dirs if d != "__pycache__"]
    for f in sorted(files):
        p = os.path.join(root, f)
        if os.path.relpath(p, HERE) == "results.json":
            continue
        own_files.append({"path": os.path.relpath(p, HERE), "sha256": sha(p), "bytes": os.path.getsize(p)})


def chk(t):
    return None if tests[t] is None else tests[t].get("all_ok")


t1, t2, t3, t4 = (tests[k] for k in ("t1_reblind_unit", "t2_git_autosync", "t3_leakscan_public", "t4_pipeline_compat"))
res = {
    "format": "r6-w12-secrets-results/1",
    "part": "w12_hw_package/secrets",
    "date": "2026-12-07",
    "scope": "sealed-material handling for the hardware run; simulation and scratch repositories only; nothing "
             "submitted to IBM; no credentials; qiskit-ibm-runtime not installed or imported",
    "base_registration": {"file": CFG["base_registration"]["file"], "sha256": CFG["base_registration"]["sha256"],
                          "revision": reg.get("revision")},
    "gitignore_line_proposed": CFG["gitignore_line_proposed"],
    "nested_gitignore_body": "*",
    "commitment_scheme": "sha256(b'r6-hw-reblind-commit/1\\n' || salt[32 bytes, CSPRNG] || canonical_json(sealed_map))",
    "id_scheme": CFG["id_scheme"],
    "tests": {k: {"all_ok": chk(k), "checks": (tests[k] or {}).get("checks"), "sec": (tests[k] or {}).get("sec")}
              for k in tests},
    "key_numbers": {
        "fresh_ids_per_run": (t1 or {}).get("a_fresh_ids", {}).get("n_per_run"),
        "id_entropy_bits": (t1 or {}).get("a_fresh_ids", {}).get("id_entropy_bits"),
        "tampered_openings_rejected": [(t1 or {}).get("c_opening", {}).get("n_rejected"),
                                       (t1 or {}).get("c_opening", {}).get("n_tampered")],
        "input_tampers_refused": (t1 or {}).get("d_inputs", {}).get("all_tampers_refused"),
        "per_id_hash_attack_keys_recovered": (t1 or {}).get("f_why_salt", {}).get("per_id_hashes", {}).get("keys_recovered"),
        "unsalted_digest_attack": (t1 or {}).get("f_why_salt", {}).get("unsalted_digest_enumeration"),
        "git_sealed_files_pushed": {k: (t2 or {}).get(k, {}).get("n_sealed_pushed") for k in
                                    ("S1_nested_only", "S2_root_rule_only", "S3_both", "S5_second_sync",
                                     "S4_neither_negative_control")},
        "leakscan_honest_findings": {k: (t3 or {}).get("A_honest", {}).get(k) for k in
                                     ("leakscan_vendored", "leakscan_w10_original", "extra", "verify_public_failures",
                                      "n_files")},
        "planted_leaks_flagged": [sum(v["flagged"] for v in (t3 or {}).get("B_planted", {}).values()),
                                  len((t3 or {}).get("B_planted", {}))],
        "delivery_audit": {k: (t4 or {}).get("b_delivery_audit", {}).get(k) for k in ("verdict", "n", "n_alarm", "max_tvd")},
        "end_to_end": {k: (t4 or {}).get("c_end_to_end", {}).get(k) for k in
                       ("gate_action", "outcome", "n_certified_correct", "n_false_reported", "swapped_map_outcome")},
    },
    "self_scan_of_this_part": {"sealed_map": "old referee map (exposed IDs)", "n_files": self_scan["n_files_scanned"],
                               "n_findings": self_scan["n_findings"], "n_extra_failures": len(self_scan["extra_failures"]),
                               "extra_types": sorted({x["type"] for x in self_scan["extra_failures"]})},
    "files": own_files,
}
res["all_ok"] = bool(all(chk(k) for k in tests) and self_scan["n_findings"] == 0 and not self_scan["extra_failures"])
with open(os.path.join(HERE, "results.json"), "w") as fh:
    json.dump(res, fh, indent=1)
print(json.dumps({k: res[k] for k in ("tests", "key_numbers", "self_scan_of_this_part", "all_ok")}, indent=1))
