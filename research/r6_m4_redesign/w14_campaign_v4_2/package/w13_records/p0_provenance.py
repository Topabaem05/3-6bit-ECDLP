"""p0_provenance.py -- provenance of the w13 package copies (PART fixes, campaign v4.1).

Usage (from this directory):
  python -I -B p0_provenance.py snapshot   # right after copying: source path, source sha256, copy sha256 (must be equal)
  python -I -B p0_provenance.py final      # at the end: which copied files were modified / added / removed, new sha256

The sources are the w12 hardware-package parts (research/r6_m4_redesign/w12_hw_package/{tools,secrets,audit_tests,
guide,check}); they are only READ here.  Excluded from the copy: out/, logs/, __pycache__/ (outputs of w12 runs) and
check/results.json.  Output: PROVENANCE_COPY.json (snapshot) and PROVENANCE.json (final).  No ID, no key.
"""
import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(R6, "w12_hw_package")
PARTS = ["tools", "secrets", "audit_tests", "guide", "check"]
SKIP_DIRS = {"out", "logs", "__pycache__"}
SKIP_FILES = {("check", "results.json")}


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def walk(root):
    out = {}
    for dp, dn, fn in os.walk(root):
        rel_dp = os.path.relpath(dp, root)
        # skip only top-level out/ logs/ of a part (and every __pycache__)
        dn[:] = sorted(d for d in dn if d != "__pycache__" and not (rel_dp == "." and d in SKIP_DIRS))
        for f in sorted(fn):
            p = os.path.join(dp, f)
            out[os.path.relpath(p, root)] = sha(p)
    return out


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def snapshot():
    rows, bad = [], []
    for part in PARTS:
        src = walk(os.path.join(SRC, part))
        for rel, s in src.items():
            if (part, rel) in SKIP_FILES:
                continue
            dst = os.path.join(HERE, part, rel)
            c = sha(dst) if os.path.exists(dst) else None
            rows.append(dict(source=f"w12_hw_package/{part}/{rel}", copy=f"{part}/{rel}", source_sha256=s,
                             copy_sha256_at_copy=c, identical=c == s))
            if c != s:
                bad.append(rel)
    out = dict(format="r6-w13-package-copy-provenance/1", created_utc=now(), r6="research/r6_m4_redesign",
               source_root="research/r6_m4_redesign/w12_hw_package", copy_root="research/r6_m4_redesign/"
               "w13_campaign_v4_1/package", excluded=["<part>/out/", "<part>/logs/", "__pycache__/", "check/results.json"],
               n_files=len(rows), n_identical=sum(r["identical"] for r in rows), files=rows)
    with open(os.path.join(HERE, "PROVENANCE_COPY.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: out[k] for k in ("n_files", "n_identical")}))
    return 0 if not bad else 1


def final():
    snap = json.load(open(os.path.join(HERE, "PROVENANCE_COPY.json")))
    by_copy = {r["copy"]: r for r in snap["files"]}
    now_files = {}
    for part in PARTS:
        for rel, s in walk(os.path.join(HERE, part)).items():
            now_files[f"{part}/{rel}"] = s
    modified, unchanged, removed, added = [], [], [], []
    for c, r in by_copy.items():
        if c not in now_files:
            removed.append(dict(copy=c, source=r["source"], source_sha256=r["source_sha256"]))
        elif now_files[c] != r["copy_sha256_at_copy"]:
            modified.append(dict(copy=c, source=r["source"], source_sha256=r["source_sha256"], sha256_now=now_files[c]))
        else:
            unchanged.append(dict(copy=c, source=r["source"], sha256=now_files[c]))
    for c, s in sorted(now_files.items()):
        if c not in by_copy:
            added.append(dict(file=c, sha256=s))
    # sources must still be byte-identical to the snapshot (w12 is read-only for this part)
    src_changed = [r["source"] for r in snap["files"]
                   if not os.path.exists(os.path.join(R6, r["source"])) or sha(os.path.join(R6, r["source"])) != r["source_sha256"]]
    reasons = {}
    rp = os.path.join(HERE, "provenance_reasons.json")
    if os.path.exists(rp):
        reasons = json.load(open(rp))
    for row in modified:
        row["reason"] = reasons.get(row["copy"], "")
    for row in added:
        row["reason"] = reasons.get(row["file"], "")
    out = dict(format="r6-w13-package-provenance/1", created_utc=now(), copy_snapshot="PROVENANCE_COPY.json",
               copy_snapshot_sha256=sha(os.path.join(HERE, "PROVENANCE_COPY.json")),
               n_copied=len(by_copy), n_unchanged=len(unchanged), n_modified=len(modified), n_removed=len(removed),
               n_added=len(added), w12_sources_unchanged=not src_changed, w12_sources_changed=src_changed,
               modified=modified, added=added, removed=removed, unchanged=unchanged)
    with open(os.path.join(HERE, "PROVENANCE.json"), "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(json.dumps({k: out[k] for k in ("n_copied", "n_unchanged", "n_modified", "n_removed", "n_added",
                                          "w12_sources_unchanged")}))
    missing_reason = [r.get("copy", r.get("file")) for r in modified + added if not r["reason"]]
    if missing_reason:
        print("no reason recorded for:", missing_reason)
    return 0


if __name__ == "__main__":
    sys.exit(snapshot() if sys.argv[1:] == ["snapshot"] else final())
