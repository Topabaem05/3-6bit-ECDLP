"""i6_collect.py -- w14 PART integrate, step 6: copy the end-to-end summaries from the scratch area into out/ (scratch
paths masked) and run the PINNED leak scanner (w10_tools/leakscan.py, sha256 = DRAFT pin) over every file this part
wrote into the repository, with every sealed map the runs used (the w8 map and each throw-away instance map), BEFORE
the scratch instances are deleted.

  $PY -I -B i6_collect.py --scratch <dir> --run <name>=<file> ... --instance <dir> ...     # -> out/i6_leakscan.json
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
    a = ap.parse_args()
    scratch = os.path.abspath(a.scratch)
    copied = []
    for spec in a.run:
        name, src = spec.split("=", 1)
        txt = open(src).read().replace(scratch, "<scratch>").replace(os.path.realpath(scratch), "<scratch>")
        with open(os.path.join(OUT, name), "w") as fh:
            fh.write(txt)
        copied.append(name)
    draft = json.load(open(os.path.join(HERE, "campaign_v4_2_DRAFT.json")))
    ls = os.path.join(R6, "w10_tools/leakscan.py")
    if hashlib.sha256(open(ls, "rb").read()).hexdigest() != draft["pins"]["w10_tools/leakscan.py"]:
        raise SystemExit("leak scanner differs from its pin")
    sealed = [os.path.join(R6, "w8_hdirect/referee_sealed/sealed_manifest.json")]
    sealed += [os.path.join(os.path.abspath(d), "referee_sealed", "sealed_map.json") for d in a.instance]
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
                           [f"<scratch instance {i + 1}>/referee_sealed/sealed_map.json" for i in range(len(a.instance))],
               exit=r.returncode, n_findings=raw.get("n_findings"),
               findings=[dict(type=x.get("type"), path=x.get("path")) for x in raw.get("findings", [])],
               copied=copied, targets=[os.path.relpath(t, R6) for t in targets])
    with open(os.path.join(OUT, "i6_leakscan.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "targets"}, indent=1))
    return 0 if r.returncode == 0 and not raw.get("n_findings") else 1


if __name__ == "__main__":
    sys.exit(main())
