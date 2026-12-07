"""f0_snapshot.py -- w14 / PART freeze: snapshot of the trees this part must not modify, and the before/after compare.

  $PY -I -B f0_snapshot.py snapshot before|after     # -> out/f0_snapshot_<tag>.json (hashed-path form)
  $PY -I -B f0_snapshot.py compare                   # -> out/f0_compare.json

Protected: w8_hdirect .. w13_campaign_v4_1, kf_gap/, verification/ (every round), and the other w14 parts (api, caps,
docs, integrate, package, rule, theory, theory_work).  Also MILESTONE_H.md (written by the orchestrator: a change is
reported, not attributed).  Every file is keyed by sha256(relative path)[:32]; the compare walks the current trees to
group changed keys by their first two path components and gives example paths only outside w8_hdirect (file names
there carry the exposed circuit IDs).  No ID, no key, no sealed file content is read or written.
"""
import json
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402


def snapshot(tag):
    t0 = time.time()
    res = dict(tag=tag, form="hashed-path", time=time.strftime("%Y-%m-%dT%H:%M:%S%z"), protected={}, other_w14={})
    for d in F.PROTECTED:
        res["protected"][d] = F.tree_files(F.ab(d))
    for d in F.OTHER_W14:
        p = os.path.join(F.W14, d)
        res["other_w14"][d] = F.tree_files(p) if os.path.isdir(p) else {}
    res["single_files"] = {f: F.sha256_file(F.ab(f)) for f in ("MILESTONE_H.md",)}
    res["n_files"] = {k: sum(len(v) for v in res[k].values()) for k in ("protected", "other_w14")}
    res["draft_sha256"] = F.sha256_file(F.ab(F.DRAFT_REL))
    res["theorem_sha256"] = F.sha256_file(F.ab(F.THEOREM_REL))
    res["sec"] = round(time.time() - t0, 1)
    F.dumpj(res, os.path.join(F.OUT, f"f0_snapshot_{tag}.json"))
    print(tag, json.dumps(res["n_files"]), "draft", res["draft_sha256"][:12], "theorem", res["theorem_sha256"][:12],
          res["sec"], "s")


def group(relpath):
    parts = relpath.split(os.sep)
    return "/".join(parts[:2]) if len(parts) > 1 else parts[0]


def compare():
    a = F.loadj(os.path.join(F.OUT, "f0_snapshot_before.json"))
    b = F.loadj(os.path.join(F.OUT, "f0_snapshot_after.json"))
    res = dict(before_time=a["time"], after_time=b["time"])
    for grp in ("protected", "other_w14"):
        changes, outside = {}, {}
        for d in sorted(set(a[grp]) | set(b[grp])):
            x, y = a[grp].get(d, {}), b[grp].get(d, {})
            diff = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))
            if not diff:
                continue
            root = F.ab(d) if grp == "protected" else os.path.join(F.W14, d)
            names = F.names_under(root)
            by = {}
            for k in diff:
                n = names.get(k)
                kind = "removed" if k not in y else ("added" if k not in x else "changed")
                gname = group(n) if n else "(removed file)"
                g = by.setdefault(gname, dict(added=0, changed=0, removed=0, examples=[]))
                g[kind] += 1
                if n and not n.startswith("w8_hdirect") and len(g["examples"]) < 4:
                    g["examples"].append(n)
                rel_n = n or ""
                if not rel_n.startswith(F.CONCURRENT):
                    outside.setdefault(d, 0)
                    outside[d] += 1
            changes[d] = dict(n_changed=len(diff), by_group=by)
        res[grp] = dict(unchanged=not changes, changes=changes,
                        unchanged_outside_concurrent_rounds=not outside, changed_outside_concurrent_rounds=outside)
    res["concurrent_rounds"] = list(F.CONCURRENT)
    res["single_files"] = {f: dict(before=a["single_files"][f][:16], after=b["single_files"][f][:16],
                                   changed=a["single_files"][f] != b["single_files"][f]) for f in a["single_files"]}
    res["draft_unchanged"] = a["draft_sha256"] == b["draft_sha256"] == F.DRAFT_SHA
    res["theorem_unchanged"] = a["theorem_sha256"] == b["theorem_sha256"]
    F.dumpj(res, os.path.join(F.OUT, "f0_compare.json"))
    print(json.dumps({g: {k: res[g][k] for k in ("unchanged", "unchanged_outside_concurrent_rounds",
                                                  "changed_outside_concurrent_rounds")} for g in ("protected", "other_w14")},
                     indent=1))
    print("single files", json.dumps(res["single_files"]), "draft unchanged", res["draft_unchanged"],
          "theorem unchanged", res["theorem_unchanged"])


if __name__ == "__main__":
    if sys.argv[1] == "snapshot":
        assert sys.argv[2] in ("before", "after")
        snapshot(sys.argv[2])
    elif sys.argv[1] == "compare":
        compare()
    else:
        raise SystemExit(__doc__)
