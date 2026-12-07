"""t8_collect.py -- copies the rehearsal summaries from the scratch area into check42/out (scratch paths masked) and runs
the PINNED leak scanner (w10_tools/leakscan.py, sha256 = v4.1 pin) over everything this part wrote into the repository
(check42/out, results, draft, package root records) with the sealed maps the rehearsals used (the w8 map and the
throw-away instance map), BEFORE the scratch instance is deleted.  Writes out/t8_leakscan.json.

Usage: $PY -I -B t8_collect.py --scratch <dir> --plain runD.json --instance-run runE.json --instance-dir instE
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
R6 = os.path.dirname(os.path.dirname(PKG))
OUT = os.path.join(HERE, "out")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--plain", required=True)
    ap.add_argument("--instance-run", required=True)
    ap.add_argument("--instance-dir", required=True)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    scratch = os.path.abspath(a.scratch)
    for src, name in ((a.plain, "rehearsal_plain.json"), (a.instance_run, "rehearsal_instance.json")):
        txt = open(os.path.join(scratch, src)).read().replace(scratch, "<scratch>")
        txt = txt.replace(os.path.realpath(scratch), "<scratch>")
        with open(os.path.join(OUT, name), "w") as fh:
            fh.write(txt)
    c41 = json.load(open(os.path.join(R6, "w13_campaign_v4_1/campaign_v4_1.json")))
    ls = os.path.join(R6, "w10_tools/leakscan.py")
    assert hashlib.sha256(open(ls, "rb").read()).hexdigest() == c41["pins"]["w10_tools/leakscan.py"]
    sealed = [os.path.join(R6, "w8_hdirect/referee_sealed/sealed_manifest.json"),
              os.path.join(os.path.abspath(a.instance_dir), "referee_sealed", "sealed_map.json")]
    targets = []
    for d in (OUT, os.path.join(PKG, "draft")):
        targets += [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith((".json", ".md", ".txt"))]
    for f in ("results.json", "RESULTS.md", "COMMANDS.md", "PROVENANCE_W14.json"):
        if os.path.exists(os.path.join(PKG, f)):
            targets.append(os.path.join(PKG, f))
    for f in ("OPERATOR_GUIDE_KO.md", "CHECKLIST_KO.md"):
        targets.append(os.path.join(PKG, "guide", f))
    rep = os.path.join(OUT, "t8_leakscan_raw.json")
    args = [sys.executable, "-I", ls]
    for s in sealed:
        args += ["--sealed", s]
    r = subprocess.run(args + ["--json", rep, "--rel-to", R6] + targets, capture_output=True, text=True)
    raw = json.load(open(rep))
    os.remove(rep)
    out = dict(format="r6-w14-chain-t8/1", scanner_sha256=c41["pins"]["w10_tools/leakscan.py"], n_targets=len(targets),
               sealed_maps=["w8_hdirect/referee_sealed/sealed_manifest.json", "<scratch instance>/referee_sealed/sealed_map.json"],
               exit=r.returncode, n_findings=raw.get("n_findings"),
               findings=[dict(type=x["type"], path=x["path"]) for x in raw.get("findings", [])],
               targets=[os.path.relpath(t, R6) for t in targets])
    json.dump(out, open(os.path.join(OUT, "t8_leakscan.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "targets"}, indent=1))


if __name__ == "__main__":
    main()
