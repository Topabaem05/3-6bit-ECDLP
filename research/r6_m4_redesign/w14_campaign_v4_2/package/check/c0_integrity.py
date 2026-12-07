"""c0_integrity.py -- w13 package check (copy of w12 check c0, adapted): registration pins and tree snapshots.

Usage:  python -I -B c0_integrity.py snapshot <phase> <scratch_dir>
        python -I -B c0_integrity.py compare <phaseA> <phaseB> <scratch_dir>

* verifies campaign v4 rev 1 sha256 and all of its pins / design_screens on disk;
* hashes every file (except __pycache__) of the frozen trees (w7..w11, verification), of kf_gap/, of the whole
  w12_hw_package/ (read-only for the w13 PART fixes) and of the four fixed package parts (the check runs them in a
  scratch mirror, so they must not change during the check).  The per-file list (paths contain exposed file IDs) goes ONLY to the
  scratch directory (outside the repository); check/out gets per-tree digests and counts only.
Standard library only.
"""
import hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
R6 = os.path.dirname(os.path.dirname(PKG))
PKG_REL = os.path.relpath(PKG, R6)
CAMPAIGN = os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")
REV1 = "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a"
TREES = ["w7_campaign", "w8_hdirect", "w9_rules3", "w10_tools", "w11_campaign_v4", "verification", "kf_gap",
         "w12_hw_package"] + [f"{PKG_REL}/{p}" for p in ("tools", "audit_tests", "secrets", "guide")]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def registration():
    raw = open(CAMPAIGN, "rb").read()
    c = json.loads(raw)
    out = {"campaign_sha256": hashlib.sha256(raw).hexdigest(), "equals_rev1": hashlib.sha256(raw).hexdigest() == REV1,
           "revision": c.get("revision"), "pins_total": 0, "pins_ok": 0, "pins_bad": [],
           "design_screens_total": 0, "design_screens_ok": 0}
    for rel, want in c["pins"].items():
        out["pins_total"] += 1
        p = os.path.join(R6, rel)
        if os.path.isfile(p) and sha(p) == want:
            out["pins_ok"] += 1
        else:
            out["pins_bad"].append(rel)
    for rel, want in c.get("design_screens", {}).items():
        out["design_screens_total"] += 1
        p = os.path.join(R6, rel)
        if os.path.isfile(p) and sha(p) == want:
            out["design_screens_ok"] += 1
    return out


def tree_listing(rel):
    root = os.path.join(R6, rel)
    files = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for f in fn:
            p = os.path.join(dp, f)
            if os.path.islink(p) or not os.path.isfile(p):
                continue
            files[os.path.relpath(p, R6)] = sha(p)
    return files


def snapshot(phase, scratch):
    reg = registration()
    detail, summary = {}, {}
    for t in TREES:
        files = tree_listing(t)
        detail[t] = files
        h = hashlib.sha256()
        for k in sorted(files):
            h.update(k.encode() + b"\0" + files[k].encode() + b"\n")
        summary[t] = {"files": len(files), "tree_digest": h.hexdigest()}
    os.makedirs(scratch, exist_ok=True)
    with open(os.path.join(scratch, "c0_detail_%s.json" % phase), "w") as f:
        json.dump(detail, f, indent=0, sort_keys=True)
    res = {"phase": phase, "registration": reg, "trees": summary}
    with open(os.path.join(HERE, "out", "c0_snapshot_%s.json" % phase), "w") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    print(json.dumps({"phase": phase, "campaign_equals_rev1": reg["equals_rev1"],
                      "pins": "%d/%d" % (reg["pins_ok"], reg["pins_total"]),
                      "design_screens": "%d/%d" % (reg["design_screens_ok"], reg["design_screens_total"])}))


def compare(a, b, scratch):
    da = json.load(open(os.path.join(scratch, "c0_detail_%s.json" % a)))
    db = json.load(open(os.path.join(scratch, "c0_detail_%s.json" % b)))
    out = {}
    for t in TREES:
        fa, fb = da.get(t, {}), db.get(t, {})
        changed = sorted(k for k in fa if k in fb and fa[k] != fb[k])
        added = sorted(k for k in fb if k not in fa)
        removed = sorted(k for k in fa if k not in fb)
        out[t] = {"changed": len(changed), "added": len(added), "removed": len(removed)}
    res = {"compare": [a, b], "per_tree": out,
           "all_unchanged": all(v == {"changed": 0, "added": 0, "removed": 0} for v in out.values())}
    with open(os.path.join(HERE, "out", "c0_compare_%s_%s.json" % (a, b)), "w") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    print(json.dumps(res, sort_keys=True))


if __name__ == "__main__":
    if sys.argv[1] == "snapshot":
        snapshot(sys.argv[2], sys.argv[3])
    else:
        compare(sys.argv[2], sys.argv[3], sys.argv[4])
