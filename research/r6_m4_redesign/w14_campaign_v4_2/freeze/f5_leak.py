"""f5_leak.py -- w14 / PART freeze: collect the f4 end-to-end records and run the two leak tests over every public /
analyst file of campaign v4.2, BEFORE the scratch instances are deleted.

  $PY -I -B f5_leak.py --scratch <dir> --honest K-median=<json> ... --suite <json>,<json>,...
                       --instance <name>=<instance dir>[:<run publish dir>] ...

1. Collect: the honest summaries -> out/f4_honest_<setting>.json, the suite chunks -> out/f4_suite.json (scratch paths
   masked; the harness field draft_sha256 is renamed registration_sha256: it is the frozen registration it drove).
2. Sigma enumeration (integrate/tools/t_sigma_leak_enum.py, the V-theory42 B-1 regression test): for EVERY re-blinded
   instance of the frozen registration made by f4, all 10! x 2! assignments are hashed into every unkeyed digest the
   re-blind tools could publish (operator manifest, joint / SIGMA / PSI maps, per-ID circuit hashes) and compared with
   every 64-hex value of: the instance's public files, its run's publish/ directory (honest runs and the suites' happy
   runs), the whole w14_campaign_v4_2 tree (registration, allow-list, revision log, sha256 file, freeze records, every
   part's public files) and copies of the analyst allow-list members.  Positive control: one instance with a planted
   unkeyed value (the sha256 of one operator-side instance circuit, and of the operator manifest file) in a scratch
   public directory must be reported as recoverable.
3. Pinned leak scanner (w10_tools/leakscan.py, sha256 = the frozen registration's pin), sealed inputs = the w8 map and
   both seals (PSI, SIGMA) of every instance:
   G1 public / analyst files: the whole w14_campaign_v4_2 tree, every file the registration pins or lists as a design
      screen outside w14 except the operator-side circuit manifest, the theory documents it names, and the instances'
      public files + run publish/ directories;
   G2 (information): the operator-side pinned manifest w8_hdirect/qasm/manifest.json (exposed v4.1 material; hardware
      uses re-blinded IDs).
Outputs (no ID, no key, no seed; scratch paths masked): out/f5_sigma_enum.json, out/f5_leakscan.json.
"""
import argparse
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402

OPERATOR_SIDE = {"w8_hdirect/qasm/manifest.json"}


def mask(txt, scratch):
    return txt.replace(scratch, "<scratch>").replace(os.path.realpath(scratch), "<scratch>")


def collect(a, scratch):
    copied = []
    for spec in a.honest:
        name, src = spec.split("=", 1)
        d = json.loads(mask(open(src).read(), scratch))
        d["registration_sha256"] = d.pop("draft_sha256")
        d["note"] = "w14 PART freeze f4: integrate harness i3_e2e.py driving the FROZEN campaign_v4_2.json"
        F.dumpj(d, os.path.join(F.OUT, f"f4_honest_{name}.json"))
        copied.append(f"f4_honest_{name}.json")
    parts = [json.loads(mask(open(f).read(), scratch)) for f in a.suite.split(",")] if a.suite else []
    if parts:
        m = dict(format="w14-freeze-e2e-suite/1", merged_from_chunks=len(parts), time_utc=parts[-1]["time_utc"],
                 registration_sha256=sorted({p_["draft_sha256"] for p_ in parts}), law_setting="K-median",
                 happy=[p_["happy"] for p_ in parts], instances=[p_["instance"] for p_ in parts], branches={},
                 coverage=parts[0]["coverage"], n_steps=sum(p_["n_steps"] for p_ in parts),
                 all_steps_ok=all(p_["all_steps_ok"] for p_ in parts),
                 failed_steps=[x for p_ in parts for x in p_["failed_steps"]][:30],
                 seconds_per_chunk=[p_["seconds"] for p_ in parts],
                 note="w14 PART freeze f4: integrate harness i3_suite.py driving the FROZEN campaign_v4_2.json")
        for p_ in parts:
            m["branches"].update(p_["branches"])
        m["n_branches"] = len(m["branches"])
        m["n_branches_ok"] = sum(1 for b in m["branches"].values() if b["ok"])
        m["failed"] = sorted(k for k, b in m["branches"].items() if not b["ok"])
        m["coverage_missing"] = sorted({x.split()[0] for v in m["coverage"].values() for x in v}
                                       - set(k.split("_")[0] for k in m["branches"]))
        m["happy_ok"] = all(h["outcome"] == "success" and h["steps_ok"] for h in m["happy"])
        F.dumpj(m, os.path.join(F.OUT, "f4_suite.json"))
        copied.append("f4_suite.json")
    return copied


def stage_public(scratch, reg):
    """Copies of the analyst allow-list members that live outside w14 (inputs of the enumeration only)."""
    d = os.path.join(scratch, "f5_public_stage")
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d)
    allow = F.loadj(F.ALLOW_PATH)
    for m in allow["fixed_members"]:
        shutil.copyfile(F.ab(m["source"].split()[0]), os.path.join(d, m["file"]))
    return d


def enum(inst, extra, jp, check_sealed=False):
    cmd = [F.PY, "-I", "-B", F.ab(F.SIGMA_ENUM_REL), "--instance", inst, "--workers", "8", "--json", jp]
    if check_sealed:
        cmd.append("--check-sealed")      # leak-scan code compares a recovered assignment with the seal (never printed)
    for e in extra:
        cmd += ["--extra-public", e]
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1500)
    d = json.load(open(jp)) if os.path.exists(jp) else {}
    return r, d, round(time.time() - t0, 1)


def positive_control(scratch, inst):
    """Plant unkeyed sigma-dependent values (operator side) in a scratch public directory; the test must find them."""
    pc = os.path.join(scratch, "f5_planted_public")
    if os.path.exists(pc):
        shutil.rmtree(pc)
    os.makedirs(pc)
    I = F.loadj(os.path.join(inst, "INSTANCE.json"))
    man = os.path.join(inst, I["operator"]["manifest"])
    base = os.path.join(inst, I["operator"]["base"])
    circ = sorted(glob.glob(os.path.join(base, "**", "*.qasm"), recursive=True))
    planted = {"operator_manifest_file_sha256": F.sha256_file(man)}
    if circ:
        planted["one_operator_circuit_sha256"] = F.sha256_file(circ[0])
    with open(os.path.join(pc, "planted.txt"), "w") as fh:
        for k, v in planted.items():
            fh.write(f"{k} {v}\n")
    jp = os.path.join(scratch, "f5_enum_positive_control.json")
    r, d, sec = enum(inst, [pc], jp)      # no --check-sealed: v2 instances keep KAT keys in the PSI seal
    shutil.rmtree(pc)
    return dict(exit=r.returncode, planted=sorted(planted), sigma_recoverable=d.get("sigma_recoverable"),
                per_id_circuit_hash_hits=d.get("per_id_circuit_hash_hits"), n_recovered=d.get("n_recovered"),
                templates_matched=sorted(k for k, v in (d.get("templates") or {}).items() if v.get("n_matches")),
                detected=bool(d.get("sigma_recoverable")), sec=sec)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--honest", action="append", default=[])
    ap.add_argument("--suite", default=None)
    ap.add_argument("--instance", action="append", default=[])
    a = ap.parse_args()
    scratch = os.path.abspath(a.scratch)
    t0 = time.time()
    reg = F.loadj(F.REG_PATH)
    reg_sha = F.sha256_file(F.REG_PATH)
    assert reg_sha == open(F.SHA_PATH).read().split()[0]
    copied = collect(a, scratch)
    # ------------------------------------------------------------------ sigma enumeration
    stage = stage_public(scratch, reg)
    rows, insts = {}, []
    for spec in a.instance:
        name, rest = spec.split("=", 1)
        inst, _, pubdir = rest.partition(":")
        inst = os.path.abspath(inst)
        I = F.loadj(os.path.join(inst, "INSTANCE.json"))
        assert I["base_registration"]["sha256"] == reg_sha, f"{name}: instance not derived from the frozen registration"
        insts.append((name, inst))
        extra = [F.W14, stage] + ([pubdir] if pubdir else [])
        jp = os.path.join(scratch, f"f5_enum_{name}.json")
        r, d, sec = enum(inst, extra, jp)
        rows[name] = dict(exit=r.returncode, sigma_recoverable=d.get("sigma_recoverable"),
                          n_recovered=d.get("n_recovered"), per_id_circuit_hash_hits=d.get("per_id_circuit_hash_hits"),
                          n_public_files=d.get("n_public_files"), n_public_hex=d.get("n_public_hex"),
                          every_assignment_enumerated=d.get("every_assignment_enumerated"),
                          n_assignments=max((v["n_assignments"] for v in (d.get("templates") or {}).values()),
                                            default=0),
                          templates=sorted(d.get("templates") or {}), with_run_publish_dir=bool(pubdir),
                          extra_public=["w14_campaign_v4_2 (whole tree)", "analyst allow-list member copies"] +
                                       (["run publish/"] if pubdir else []), sec=sec)
        print(name, json.dumps({k: rows[name][k] for k in ("sigma_recoverable", "n_recovered", "n_public_files",
                                                            "every_assignment_enumerated", "sec")}), flush=True)
    pos = positive_control(scratch, insts[0][1]) if insts else None
    print("positive control", json.dumps(pos), flush=True)
    se = dict(format="w14-freeze-sigma-enum/1", tool=F.SIGMA_ENUM_REL, tool_sha256=F.sha256_file(F.ab(F.SIGMA_ENUM_REL)),
              registration_sha256=reg_sha, rows=rows, positive_control=pos,
              all_clean=bool(rows) and all(r_["exit"] == 0 and r_["sigma_recoverable"] is False and
                                           r_["every_assignment_enumerated"] for r_ in rows.values()),
              positive_control_detected=bool(pos and pos["detected"]))
    F.dumpj(se, os.path.join(F.OUT, "f5_sigma_enum.json"))
    # ------------------------------------------------------------------ pinned leak scanner
    ls = F.ab(F.LEAKSCAN_REL)
    assert F.sha256_file(ls) == reg["pins"][F.LEAKSCAN_REL], "leak scanner differs from its pin"
    sealed = [F.ab(F.SEALED_KEYS_REL)]
    for _n, inst in insts:
        I = F.loadj(os.path.join(inst, "INSTANCE.json"))
        sealed += [os.path.join(inst, I["psi"]["map"]), os.path.join(inst, I["sigma"]["map"])]
    g1 = [F.W14]
    outside = set()
    for k in list(reg["pins"]) + list(reg["design_screens"]):
        if not k.startswith("w14_campaign_v4_2/") and k not in OPERATOR_SIDE:
            outside.add(k)
    th = reg["theory"]
    for k in (th["document"], th["base_document"], th["v_proof2"]["file"]):
        outside.add(k)
    g1 += [F.ab(k) for k in sorted(outside)]
    scratch_targets = []
    for spec in a.instance:
        name, rest = spec.split("=", 1)
        inst, _, pubdir = rest.partition(":")
        scratch_targets.append(os.path.join(os.path.abspath(inst), "public"))
        if pubdir:
            scratch_targets.append(os.path.abspath(pubdir))
    res = {}
    for gname, targets in (("G1_public_analyst", g1 + scratch_targets), ("G2_operator_side_info",
                                                                           [F.ab(k) for k in sorted(OPERATOR_SIDE)])):
        rep = os.path.join(scratch, f"f5_leakscan_{gname}.json")
        args = [F.PY, "-I", "-B", ls]
        for s in sealed:
            args += ["--sealed", s]
        t1 = time.time()
        r = subprocess.run(args + ["--json", rep, "--rel-to", F.R6] + targets, capture_output=True, text=True,
                           timeout=1500)
        raw = json.loads(mask(open(rep).read(), scratch)) if os.path.exists(rep) else {}
        res[gname] = dict(exit=r.returncode, n_files_scanned=raw.get("n_files_scanned"), n_findings=raw.get("n_findings"),
                          by_type=raw.get("by_type"), files_flagged=raw.get("files_flagged"),
                          skipped_sealed_or_large=raw.get("skipped_sealed_or_large"),
                          findings=[dict(type=x.get("type"), path=x.get("path")) for x in raw.get("findings", [])],
                          n_targets=len(targets), sec=round(time.time() - t1, 1),
                          stderr_tail=mask(r.stderr[-600:], scratch) if r.returncode not in (0, 1) else "")
        print(gname, json.dumps({k: res[gname][k] for k in ("exit", "n_files_scanned", "n_findings", "by_type",
                                                             "sec")}), flush=True)
    out = dict(format="w14-freeze-leakscan/1", scanner=F.LEAKSCAN_REL, scanner_sha256=reg["pins"][F.LEAKSCAN_REL],
               registration_sha256=reg_sha, n_sealed_maps=len(sealed),
               sealed_maps=[F.SEALED_KEYS_REL] + [f"<scratch instance {n}>/referee_{w}/{w}_map.json"
                                                  for n, _i in insts for w in ("psi", "sigma")],
               groups=res, g1_outside_w14=sorted(outside), g1_scratch=[mask(t, scratch) for t in scratch_targets],
               copied=copied, sec=round(time.time() - t0, 1))
    F.dumpj(out, os.path.join(F.OUT, "f5_leakscan.json"))
    ok = se["all_clean"] and se["positive_control_detected"] and res["G1_public_analyst"]["exit"] == 0 and \
        not res["G1_public_analyst"]["n_findings"]
    print("OK" if ok else "NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
