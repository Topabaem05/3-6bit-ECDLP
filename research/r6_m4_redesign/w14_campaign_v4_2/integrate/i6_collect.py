"""i6_collect.py -- w14 PART integrate, step 6: copy the end-to-end summaries from the scratch area into out/ (scratch
paths masked) and run the PINNED leak scanner (w10_tools/leakscan.py, sha256 = DRAFT pin) over every file this part
wrote into the repository, with every sealed map the runs used (the w8 map and each throw-away instance map), BEFORE
the scratch instances are deleted.

  $PY -I -B i6_collect.py --scratch <dir> --run <name>=<file> ... --instance <dir> ...     # -> out/i6_leakscan.json
        [--merge-suite i3_suite.json=<chunk1>,<chunk2>,...]   # suite chunks -> one summary (branches united)
        [--enum <name>=<instance dir>[:<run publish dir>] ...]  # sigma-leak enumeration (tools/t_sigma_leak_enum.py)
Round 2 (fix F9): every instance has two seals; both maps (referee_psi/psi_map.json, referee_sigma/sigma_map.json) are
passed to the scanner.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W14 = os.path.dirname(HERE)
R6 = os.path.dirname(W14)
OUT = os.path.join(HERE, "out")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--run", action="append", default=[])
    ap.add_argument("--instance", action="append", default=[])
    ap.add_argument("--merge-suite", default=None)
    ap.add_argument("--enum", action="append", default=[])
    a = ap.parse_args()
    scratch = os.path.abspath(a.scratch)
    copied = []
    for spec in a.run:
        name, src = spec.split("=", 1)
        txt = open(src).read().replace(scratch, "<scratch>").replace(os.path.realpath(scratch), "<scratch>")
        with open(os.path.join(OUT, name), "w") as fh:
            fh.write(txt)
        copied.append(name)
    if a.merge_suite:
        name, files = a.merge_suite.split("=", 1)
        parts = [json.loads(open(f).read().replace(scratch, "<scratch>")) for f in files.split(",")]
        m = dict(format="w14-integrate-e2e-suite/1", merged_from_chunks=len(parts), time_utc=parts[-1]["time_utc"],
                 draft_sha256=sorted({p_["draft_sha256"] for p_ in parts}), law_setting="K-median",
                 happy=[p_["happy"] for p_ in parts], instances=[p_["instance"] for p_ in parts], branches={},
                 coverage=parts[0]["coverage"], n_steps=sum(p_["n_steps"] for p_ in parts),
                 all_steps_ok=all(p_["all_steps_ok"] for p_ in parts),
                 failed_steps=[x for p_ in parts for x in p_["failed_steps"]][:30],
                 seconds_per_chunk=[p_["seconds"] for p_ in parts])
        for p_ in parts:
            m["branches"].update(p_["branches"])
        m["n_branches"] = len(m["branches"])
        m["n_branches_ok"] = sum(1 for b in m["branches"].values() if b["ok"])
        m["failed"] = sorted(k for k, b in m["branches"].items() if not b["ok"])
        m["coverage_missing"] = sorted({x.split()[0] for v in m["coverage"].values() for x in v}
                                       - set(k.split("_")[0] for k in m["branches"]))
        m["happy_ok"] = all(h["outcome"] == "success" and h["steps_ok"] for h in m["happy"])
        with open(os.path.join(OUT, name), "w") as fh:
            json.dump(m, fh, indent=1, default=str)
        copied.append(name)
    enum_rows = {}
    for spec in a.enum:
        name, rest = spec.split("=", 1)
        inst, _, pubdir = rest.partition(":")
        jp = os.path.join(scratch, f"enum_{name}.json")
        cmd = [sys.executable, "-I", "-B", os.path.join(HERE, "tools", "t_sigma_leak_enum.py"), "--instance", inst,
               "--workers", "8", "--json", jp] + (["--extra-public", pubdir] if pubdir else [])
        rr = subprocess.run(cmd, capture_output=True, text=True)
        d = json.load(open(jp))
        enum_rows[name] = dict(exit=rr.returncode, sigma_recoverable=d["sigma_recoverable"], n_recovered=d["n_recovered"],
                               per_id_circuit_hash_hits=d["per_id_circuit_hash_hits"], n_public_files=d["n_public_files"],
                               n_public_hex=d["n_public_hex"], every_assignment_enumerated=d["every_assignment_enumerated"],
                               n_assignments=max(v["n_assignments"] for v in d["templates"].values()), sec=d["sec"],
                               with_run_publish_dir=bool(pubdir))
    if enum_rows:
        with open(os.path.join(OUT, "i6_sigma_enum.json"), "w") as fh:
            json.dump(dict(format="w14-integrate-sigma-enum/1", tool="tools/t_sigma_leak_enum.py", rows=enum_rows,
                           all_clean=all(not r["sigma_recoverable"] and r["every_assignment_enumerated"]
                                         for r in enum_rows.values())), fh, indent=1)
        copied.append("i6_sigma_enum.json")
    draft = json.load(open(os.path.join(HERE, "campaign_v4_2_DRAFT.json")))
    ls = os.path.join(R6, "w10_tools/leakscan.py")
    if hashlib.sha256(open(ls, "rb").read()).hexdigest() != draft["pins"]["w10_tools/leakscan.py"]:
        raise SystemExit("leak scanner differs from its pin")
    sealed = [os.path.join(R6, "w8_hdirect/referee_sealed/sealed_manifest.json")]
    for d in a.instance:
        sealed += [os.path.join(os.path.abspath(d), "referee_psi", "psi_map.json"),
                   os.path.join(os.path.abspath(d), "referee_sigma", "sigma_map.json")]
    targets = []
    for dp, dn, fs in os.walk(HERE):
        dn[:] = sorted(d for d in dn if d not in ("chain", "__pycache__"))
        for f in sorted(fs):
            if f.endswith((".json", ".md", ".txt", ".diff", ".sha256", ".log")):
                targets.append(os.path.join(dp, f))
    for f in ("guide/OPERATOR_GUIDE_KO.md", "guide/CHECKLIST_KO.md"):
        targets.append(os.path.join(HERE, "chain", f))
    rep = os.path.join(scratch, "i6_leakscan_raw.json")
    args = [sys.executable, "-I", ls]
    for s in sealed:
        args += ["--sealed", s]
    r = subprocess.run(args + ["--json", rep, "--rel-to", R6] + targets, capture_output=True, text=True)
    raw = json.load(open(rep))
    os.remove(rep)
    out = dict(format="w14-integrate-leakscan/1", scanner_sha256=draft["pins"]["w10_tools/leakscan.py"],
               n_targets=len(targets), n_sealed_maps=len(sealed),
               sealed_maps=["w8_hdirect/referee_sealed/sealed_manifest.json"] +
                           [f"<scratch instance {i + 1}>/referee_{w}/{w}_map.json" for i in range(len(a.instance))
                            for w in ("psi", "sigma")],
               exit=r.returncode, n_findings=raw.get("n_findings"),
               findings=[dict(type=x.get("type"), path=x.get("path")) for x in raw.get("findings", [])],
               copied=copied, targets=[os.path.relpath(t, R6) for t in targets])
    with open(os.path.join(OUT, "i6_leakscan.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "targets"}, indent=1))
    return 0 if r.returncode == 0 and not raw.get("n_findings") else 1


if __name__ == "__main__":
    sys.exit(main())
