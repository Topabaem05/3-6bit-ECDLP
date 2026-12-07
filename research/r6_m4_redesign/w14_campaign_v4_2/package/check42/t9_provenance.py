"""t9_provenance.py -- PROVENANCE_W14.json: every file of w14_campaign_v4_2/package classified against the byte copy of
w13_campaign_v4_1/package (PROVENANCE_COPY_W14.json): unchanged, modified (new sha256), moved (same bytes, new place),
removed, new.  Excludes __pycache__.  Usage: $PY -I -B t9_provenance.py
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
R6 = os.path.dirname(os.path.dirname(PKG))


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


cp = json.load(open(os.path.join(PKG, "PROVENANCE_COPY_W14.json")))
now = {}
for dp, dn, fs in os.walk(PKG):
    dn[:] = [d for d in dn if d != "__pycache__"]
    for f in fs:
        if f.endswith(".pyc") or f == "PROVENANCE_W14.json":
            continue
        p = os.path.join(dp, f)
        now[os.path.relpath(p, R6)] = sha(p)
copy_rows = {r["copy"]: r for r in cp["files"]}
by_sha_src = {}
for r in cp["files"]:
    by_sha_src.setdefault(r["sha256"], []).append(r)
out = dict(format="r6-w14-chain-provenance/1", base="PROVENANCE_COPY_W14.json (byte copy of w13_campaign_v4_1/package)",
           unchanged=[], modified=[], moved=[], removed=[], new=[])
seen = set()
for rel, s in sorted(now.items()):
    if rel in copy_rows:
        r = copy_rows[rel]
        seen.add(rel)
        (out["unchanged"] if s == r["sha256"] else out["modified"]).append(
            dict(path=rel, source=r["source"], source_sha256=r["sha256"], sha256=s))
        continue
    moved = [r for r in by_sha_src.get(s, []) if r["copy"] not in now]
    if moved:
        seen.add(moved[0]["copy"])
        out["moved"].append(dict(path=rel, source=moved[0]["source"], sha256=s, was=moved[0]["copy"]))
    else:
        out["new"].append(dict(path=rel, sha256=s))
for c, r in sorted(copy_rows.items()):
    if c not in now and c not in seen:
        out["removed"].append(dict(path=c, source=r["source"], sha256=r["sha256"]))
out["counts"] = {k: len(v) for k, v in out.items() if isinstance(v, list)}
json.dump(out, open(os.path.join(PKG, "PROVENANCE_W14.json"), "w"), indent=1)
print(json.dumps(out["counts"]))
