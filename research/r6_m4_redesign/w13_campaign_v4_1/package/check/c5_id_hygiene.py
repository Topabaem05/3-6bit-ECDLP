"""c5_id_hygiene.py -- w13 package check (copy of w12 c5): ID hygiene of every package part, this check part and the
package top level ("." = the whole package tree).

Run: python -I -B c5_id_hygiene.py <scratch_dir> <out_json>
Tokens searched: every circuit ID of campaign v4 rev 1 (13), every ID of the old sealed map, and every fresh ID of the
re-blinding runs this check made in <scratch_dir> (their sealed maps live only there).  Output: counts per part only.
Also runs the pinned leakscan.py (sha256 = rev-1 pin) on this check part with the old sealed map.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
SCR, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
camp = json.load(open(os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")))
reg_ids = {p["id"] for j in camp["jobs"] for p in j["pubs"] if p["role"] in ("target", "kat", "kf")}
sealed = json.load(open(os.path.join(R6, "w8_hdirect", "referee_sealed", "sealed_manifest.json")))
old_ids = set((sealed.get("circuits", sealed)).keys())
fresh = set()
for dp, dn, fn in os.walk(SCR):
    for f in fn:
        if f == "sealed_map.json":
            try:
                fresh |= set(json.load(open(os.path.join(dp, f))).get("circuits", {}).keys())
            except Exception:
                pass
tokens = {t for t in (reg_ids | old_ids | fresh) if len(t) >= 6}
res = dict(n_registered_ids=len(reg_ids), n_old_sealed_ids=len(old_ids), n_fresh_ids_from_scratch_runs=len(fresh),
           parts={})
for part in ("tools", "audit_tests", "secrets", "guide", "check", "."):
    root = os.path.join(R6, "w13_campaign_v4_1", "package", part)
    nf, hits_files, hits_reg, hits_fresh = 0, 0, 0, 0
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for f in fn:
            p = os.path.join(dp, f)
            if p == OUT:
                continue
            nf += 1
            try:
                txt = open(p, "rb").read().decode("utf-8", "replace")
            except OSError:
                continue
            found = {t for t in tokens if re.search(r"(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])", txt)}
            if found:
                hits_files += 1
                hits_reg += len(found & (reg_ids | old_ids))
                hits_fresh += len(found & fresh)
    res["parts"][part] = dict(files=nf, files_with_any_id=hits_files, registered_or_old_id_hits=hits_reg,
                              fresh_id_hits=hits_fresh)
# pinned leak scanner on this check part
ls = os.path.join(R6, "w10_tools", "leakscan.py")
assert hashlib.sha256(open(ls, "rb").read()).hexdigest() == camp["pins"]["w10_tools/leakscan.py"]
targets = []
for dp, dn, fn in os.walk(os.path.join(R6, "w13_campaign_v4_1", "package", "check")):
    dn[:] = [d for d in dn if d != "__pycache__"]
    targets += [os.path.join(dp, f) for f in fn if os.path.join(dp, f) != OUT]
lj = os.path.join(SCR, "c5_leakscan.json")
r = subprocess.run([PY, "-I", "-B", ls, "--sealed", os.path.join(R6, "w8_hdirect", "referee_sealed",
                                                              "sealed_manifest.json"), *targets, "--json", lj],
                   capture_output=True, text=True)
try:
    lr = json.load(open(lj))
    res["leakscan_check_part"] = dict(rc=r.returncode, n_files=len(targets),
                                      n_findings=lr.get("n_findings", len(lr.get("findings", []))))
except Exception as e:
    res["leakscan_check_part"] = dict(rc=r.returncode, error=type(e).__name__, tail=r.stdout[-200:] + r.stderr[-200:])
res["ok"] = all(v["files_with_any_id"] == 0 for v in res["parts"].values()) and \
    res["leakscan_check_part"].get("n_findings") == 0
json.dump(res, open(OUT, "w"), indent=1, sort_keys=True)
print(json.dumps(res, indent=1, sort_keys=True))
