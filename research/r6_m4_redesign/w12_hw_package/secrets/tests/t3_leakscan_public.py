"""t3_leakscan_public.py -- leak scan of every public file of a re-blinded run, with planted-leak controls (w12 secrets).

 A  honest run: every public file is scanned by
      (1) public_scan.run_scan: vendored pinned leakscan over the UNION of the fresh and the old referee maps
          + sealed values / sealed-file digests / old-ID tokens / sorted first appearance,
      (2) the ORIGINAL w10_tools/leakscan.py (pinned file, read-only) run as a separate process with both maps,
      (3) reblind.py verify-public (analyst-safe structural checks, no sealed input).
    Expected: zero findings everywhere.
 B  planted leaks (each in its own copy of the public directory): 15 ways of writing ID linkage into public files.
    Expected: every plant is flagged by at least one detector (reported per detector).
 C  extension point: a config with per_circuit_secrets (frame-seed style) prepares cleanly, the secrets stay sealed,
    and a planted secret is flagged.
Output: ../out/t3_leakscan_public.json (counts, leak types and verdicts only)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I tests/t3_leakscan_public.py
"""
import copy
import hashlib
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

RB = C.load(C.REBLIND, "reblind_t3")
PS = C.load(C.PUBLIC_SCAN, "public_scan_t3")
CFG = json.load(open(C.CONFIG))
OLD_SEALED = os.path.join(C.R6, CFG["source_sealed_map"]["file"])
W10_LEAKSCAN = os.path.join(C.R6, "w10_tools", "leakscan.py")


def detectors(pub, srun):
    """-> dict of per-detector finding counts for one public directory."""
    new_sealed = os.path.join(srun, "referee", "sealed_map.json")
    r = PS.run_scan(pub, new_sealed, [OLD_SEALED], cfg=CFG, r6_dir=C.R6, sealed_run_dir=srun)
    p = C.run([C.PY, "-I", W10_LEAKSCAN, "--sealed", new_sealed, "--sealed", OLD_SEALED, pub, "--json",
               os.path.join(TMP, "w10scan.json")])
    w10 = json.load(open(os.path.join(TMP, "w10scan.json")))
    vp = RB.verify_public_dir(pub, CFG, C.R6)
    return dict(leakscan_vendored=r["n_findings"], leakscan_types=sorted(r["by_type"]),
                extra=len(r["extra_failures"]), extra_types=sorted({x["type"] for x in r["extra_failures"]}),
                leakscan_w10_original=w10["n_findings"], w10_rc=p.returncode,
                verify_public_failures=len(vp["failures"]), n_files=r["n_files_scanned"])


t0 = time.time()
TMP = C.scratch("w12s_t3_")
res = {}
try:
    sroot, proot = os.path.join(TMP, "hw_sealed"), os.path.join(TMP, "hw_public")
    rc, out = C.prepare(sroot, proot, "s1", leakscan="require")
    srun, pub = os.path.join(sroot, "s1"), os.path.join(proot, "s1")
    res["A_honest"] = dict(prepare_ok=bool(out.get("ok")), prepare_leak_scan=out.get("leak_scan"),
                           public_files=sorted(os.listdir(pub)), **detectors(pub, srun))
    sm = json.load(open(os.path.join(srun, "referee", "sealed_map.json")))
    sec = json.load(open(os.path.join(srun, "referee", "commitment_secret.json")))
    circ = sm["circuits"]
    tg = sorted(i for i, e in circ.items() if e["role"] == "target")
    old_sealed = json.load(open(OLD_SEALED))["circuits"]

    def plant(name, fn):
        d = os.path.join(TMP, "plant_" + name)
        shutil.copytree(pub, d)
        fn(d)
        return detectors(d, srun)

    def edit(d, fname, fn):
        p = os.path.join(d, fname)
        o = json.load(open(p))
        fn(o)
        open(p, "w").write(json.dumps(o, indent=1))

    def append(d, fname, text):
        with open(os.path.join(d, fname), "a") as fh:
            fh.write(text)

    by_key = sorted(tg, key=lambda i: circ[i]["key"])
    by_reg = sorted(tg, key=lambda i: circ[i]["registered_id"])
    plants = {
        "P01_key_by_fresh_id": lambda d: edit(d, "public_manifest.json", lambda o: o.__setitem__(
            "check", {i: circ[i]["key"] for i in tg})),
        "P02_per_id_qasm_sha256": lambda d: edit(d, "public_manifest.json", lambda o: o.__setitem__(
            "circuit_hashes", [{"id": i, "sha256": circ[i]["qasm_sha256"]} for i in sorted(circ)])),
        "P03_fresh_to_registered_pairs": lambda d: edit(d, "public_manifest.json", lambda o: o.__setitem__(
            "renamed", [{"id": i, "was": circ[i]["registered_id"]} for i in sorted(circ)])),
        "P04_target_ids_in_key_order": lambda d: edit(d, "analyst_view.json", lambda o: o.__setitem__(
            "target_ids", by_key)),
        "P05_target_ids_in_registered_order": lambda d: edit(d, "analyst_view.json", lambda o: o.__setitem__(
            "target_ids", by_reg)),
        "P06_cz_table_markdown": lambda d: open(os.path.join(d, "NOTES.md"), "w").write(
            "| ID | CZ |\n|:--|--:|\n" + "".join(f"| {i} | {circ[i]['cz']} |\n" for i in sorted(circ))),
        "P07_text_id_arrow_key": lambda d: append(d, "COMMITMENT.txt", "".join(
            f"{i} -> {circ[i]['key']}\n" for i in tg[:4])),
        "P08_unsalted_sealed_map_digest": lambda d: append(d, "COMMITMENT.txt",
                                                           "map digest " + hashlib.sha256(RB.canonical(sm)).hexdigest()
                                                           + "\n"),
        "P09_operator_manifest_digest": lambda d: edit(d, "public_manifest.json", lambda o: o.__setitem__(
            "operator_manifest_sha256", C.sha256_file(os.path.join(srun, "operator", "operator_manifest.json")))),
        "P10_salt_published_early": lambda d: append(d, "COMMITMENT.txt", "salt " + sec["salt_hex"] + "\n"),
        "P11_per_pub_cz_field": lambda d: edit(d, "campaign_v4_reblinded.json", lambda o: [
            pb.__setitem__("cz", circ[pb["id"]]["cz"]) for j in o["jobs"] for pb in j["pubs"] if pb["id"] in circ]),
        "P12_old_id_key_table": lambda d: open(os.path.join(d, "OLD.md"), "w").write(
            "| registered | key |\n|:--|--:|\n" + "".join(f"| {o} | {e['key']} |\n" for o, e in sorted(old_sealed.items())
                                                       if e.get("key"))),
        "P13_renamed_circuit_copied_into_public": lambda d: shutil.copy2(
            os.path.join(srun, circ[tg[0]]["qasm_file"]), os.path.join(d, "circuit.qasm")),
        "P15_circuit_without_id_line": lambda d: open(os.path.join(d, "body.txt"), "w").write("\n".join(
            ln for ln in open(os.path.join(srun, circ[tg[1]]["qasm_file"])).read().split("\n")
            if not ln.startswith("// file id"))),
        "P14_job_b_targets_unsorted": lambda d: edit(d, "campaign_v4_reblinded.json", lambda o: [
            j.__setitem__("pubs", [pb for pb in j["pubs"] if pb["role"] == "target"][::-1] +
                          [pb for pb in j["pubs"] if pb["role"] != "target"]) for j in o["jobs"] if j["name"] == "B"]),
    }
    B = {}
    for name, fn in plants.items():
        r = plant(name, fn)
        r["flagged_by"] = [k for k in ("leakscan_vendored", "leakscan_w10_original", "extra", "verify_public_failures")
                           if r[k]]
        r["flagged"] = bool(r["flagged_by"])
        B[name] = r
    res["B_planted"] = B
    # C: extension point (per-circuit secrets, frame-seed style)
    cfg2 = copy.deepcopy(CFG)
    cfg2["per_circuit_secrets"] = [{"name": "frame_seed", "nbytes": 16, "roles": ["target"]}]
    cfg2_path = os.path.join(TMP, "cfg_frames.json")
    json.dump(cfg2, open(cfg2_path, "w"), indent=1)
    rc2, out2 = C.prepare(os.path.join(TMP, "x_sealed"), os.path.join(TMP, "x_public"), "f1", config=cfg2_path,
                          leakscan="require")
    srun2, pub2 = os.path.join(TMP, "x_sealed", "f1"), os.path.join(TMP, "x_public", "f1")
    sm2 = json.load(open(os.path.join(srun2, "referee", "sealed_map.json")))
    secrets_ = [e["secret_frame_seed"] for e in sm2["circuits"].values() if "secret_frame_seed" in e]
    pub_text = "".join(open(p).read() for p in C.tree_files(pub2))
    d = os.path.join(TMP, "plant_secret")
    shutil.copytree(pub2, d)
    append(d, "COMMITMENT.txt", "seed " + secrets_[0] + "\n")
    r_plant = PS.run_scan(d, os.path.join(srun2, "referee", "sealed_map.json"), [OLD_SEALED], cfg=CFG, r6_dir=C.R6,
                          sealed_run_dir=srun2)
    res["C_extension_point"] = dict(prepare_ok=bool(out2.get("ok")), leak_scan=out2.get("leak_scan"),
                                    n_secrets=len(secrets_), secret_hex_len=sorted({len(s) for s in secrets_}),
                                    secrets_in_public=sum(s in pub_text for s in secrets_),
                                    planted_secret_flagged=bool(r_plant["extra_failures"]))
finally:
    shutil.rmtree(TMP, ignore_errors=True)

A = res["A_honest"]
checks = {
    "A_prepare_ok": A["prepare_ok"] and A["prepare_leak_scan"]["n_findings"] == 0,
    "A_zero_findings_all_detectors": A["leakscan_vendored"] == 0 and A["leakscan_w10_original"] == 0 and A["extra"] == 0
    and A["verify_public_failures"] == 0 and A["w10_rc"] == 0,
    "A_all_public_files_scanned": A["n_files"] == len(A["public_files"]) == 6,
    "B_every_plant_flagged": all(v["flagged"] for v in res["B_planted"].values()),
    "C_extension_point": res["C_extension_point"]["prepare_ok"] and res["C_extension_point"]["n_secrets"] == 10 and
    res["C_extension_point"]["secrets_in_public"] == 0 and res["C_extension_point"]["planted_secret_flagged"],
}
res["checks"] = checks
res["all_ok"] = all(checks.values())
res["sec"] = round(time.time() - t0, 1)
C.dumpj(res, "t3_leakscan_public.json")
print(json.dumps(res["A_honest"], indent=1))
for k, v in res["B_planted"].items():
    print(f"{k:42s} flagged={v['flagged']!s:5s} by={v['flagged_by']} ls={v['leakscan_types']} extra={v['extra_types']}")
print(json.dumps(res["C_extension_point"]))
print(json.dumps(checks, indent=1))
print("ALL_OK", res["all_ok"], "sec", res["sec"])
