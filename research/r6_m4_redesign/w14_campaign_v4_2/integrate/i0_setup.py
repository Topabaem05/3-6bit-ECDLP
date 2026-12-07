"""i0_setup.py -- w14 PART integrate, step 0: protected-tree snapshot and the provenance-recorded copy of chain R.

  $PY -I -B i0_setup.py snapshot --tag before|after     # sha256 of every file of the protected trees -> out/i0_snapshot_<tag>.json
  $PY -I -B i0_setup.py copy                           # copy chain R of w14 PART chain (package/) into ./chain (once)
  $PY -I -B i0_setup.py compare                        # before vs after (protected trees must be unchanged)
  $PY -I -B i0_setup.py convert <snapshot.json>        # path-keyed snapshot -> hashed-path form (in place)

Snapshot form (round 2): every file is keyed by sha256(relative path)[:32], never by its path: a path-keyed list of
file hashes paired the exposed w8 file IDs (file names) with their circuit sha256, a sealed per-ID attribute that the
pinned leak scanner reports.  `compare` maps changed keys back to paths by walking the current trees.

Protected (never written by this part): w8_hdirect .. w13_campaign_v4_1, verification/, kf_gap/, and the other w14
parts (rule/, caps/, package/, docs/, api/, theory/, theory_work/; the last two are written by the main session, so a
change there is reported, not attributed).  The copy holds exactly the files chain R executes or reads from the
package: guide/ (reference scripts, probe circuits, guide documents), protocol42/, secrets/{reblind_v4x.py,
derive_check.py, REBLIND_V4X_RULE.json} and draft/ (the chain fragment and its generators, for reference).
No ID, no key, no sealed file is read or written here.
"""
import hashlib
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W14 = os.path.dirname(HERE)
R6 = os.path.dirname(W14)
OUT = os.path.join(HERE, "out")
PROTECTED = ["w8_hdirect", "w9_rules3", "w10_tools", "w11_campaign_v4", "w12_hw_package", "w13_campaign_v4_1",
             "verification", "kf_gap"]
OTHER_W14 = ["rule", "caps", "package", "docs", "api", "theory", "theory_work"]
SRC_PKG = os.path.join(W14, "package")
DST = os.path.join(HERE, "chain")
COPY_SET = ["guide", "protocol42", "secrets/reblind_v4x.py", "secrets/derive_check.py",
            "secrets/REBLIND_V4X_RULE.json", "draft"]


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def pkey(rel):
    return hashlib.sha256(rel.encode("utf-8")).hexdigest()[:32]


def tree(root, hashed=True):
    out = {}
    for dp, dn, fs in os.walk(root):
        dn[:] = sorted(d for d in dn)
        for f in sorted(fs):
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, R6)
            v = ("LINK:" + os.readlink(p)) if os.path.islink(p) else sha(p)
            out[pkey(rel) if hashed else rel] = v
    return out


def convert(path):
    d = json.load(open(path))
    if d.get("form") == "hashed-path":
        return
    for grp in ("protected", "other_w14"):
        d[grp] = {t: {pkey(rel): v for rel, v in files.items()} for t, files in d[grp].items()}
    d["form"] = "hashed-path"
    with open(path, "w") as fh:
        json.dump(d, fh, indent=1, sort_keys=True)


def snapshot(tag):
    res = dict(tag=tag, form="hashed-path", protected={}, other_w14={})
    for d in PROTECTED:
        res["protected"][d] = tree(os.path.join(R6, d))
    for d in OTHER_W14:
        p = os.path.join(W14, d)
        res["other_w14"][d] = tree(p) if os.path.isdir(p) else {}
    res["n_files"] = {k: sum(len(v) for v in res[k].values()) for k in ("protected", "other_w14")}
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, f"i0_snapshot_{tag}.json"), "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print(json.dumps(res["n_files"]))


def compare():
    a = json.load(open(os.path.join(OUT, "i0_snapshot_before.json")))
    b = json.load(open(os.path.join(OUT, "i0_snapshot_after.json")))
    res = {}
    for grp in ("protected", "other_w14"):
        ch = {}
        for d in set(a[grp]) | set(b[grp]):
            x, y = a[grp].get(d, {}), b[grp].get(d, {})
            diff = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))
            if diff:
                root = os.path.join(R6, d) if grp == "protected" else os.path.join(W14, d)
                names = {pkey(os.path.relpath(os.path.join(dp, f), R6)): os.path.relpath(os.path.join(dp, f), R6)
                         for dp, _dn, fs in os.walk(root) for f in fs}
                ch[d] = dict(n_changed=len(diff), examples=[names.get(k, "(removed) " + k) for k in diff[:8]])
        res[grp] = dict(unchanged=not ch, changes=ch)
        if grp == "protected":
            # rounds that OTHER sessions write while this part runs (current verification rounds, not earlier
            # rounds): a change confined to them is reported, not attributed to this part
            conc = ("verification/v_h7plus/", "verification/v_theory42/")
            outside = {}
            for d in set(a[grp]) | set(b[grp]):
                x, y = a[grp].get(d, {}), b[grp].get(d, {})
                root = os.path.join(R6, d)
                names = {pkey(os.path.relpath(os.path.join(dp, f), R6)): os.path.relpath(os.path.join(dp, f), R6)
                         for dp, _dn, fs in os.walk(root) for f in fs}
                bad = [names.get(k, "(removed)") for k in set(x) | set(y) if x.get(k) != y.get(k)
                       and not names.get(k, "").startswith(conc)]
                if bad:
                    outside[d] = sorted(bad)[:8]
            res[grp]["concurrent_rounds"] = list(conc)
            res[grp]["unchanged_outside_concurrent_rounds"] = not outside
            res[grp]["changes_outside_concurrent_rounds"] = outside
    with open(os.path.join(OUT, "i0_compare.json"), "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print(json.dumps(res, indent=1))


def copy():
    if os.path.exists(DST):
        raise SystemExit("REFUSED: ./chain exists (copy once; fixes are recorded in FIXES)")
    rows = []
    for rel in COPY_SET:
        s = os.path.join(SRC_PKG, rel)
        if os.path.isdir(s):
            for dp, dn, fs in os.walk(s):
                dn[:] = sorted(d for d in dn if d != "__pycache__")
                for f in sorted(fs):
                    if f.endswith(".pyc"):
                        continue
                    sp = os.path.join(dp, f)
                    r = os.path.relpath(sp, SRC_PKG)
                    dp_ = os.path.join(DST, r)
                    os.makedirs(os.path.dirname(dp_), exist_ok=True)
                    shutil.copy2(sp, dp_)
                    rows.append(dict(file=r, source="w14_campaign_v4_2/package/" + r, source_sha256=sha(sp),
                                     copy_sha256=sha(dp_)))
        else:
            dp_ = os.path.join(DST, rel)
            os.makedirs(os.path.dirname(dp_), exist_ok=True)
            shutil.copy2(s, dp_)
            rows.append(dict(file=rel, source="w14_campaign_v4_2/package/" + rel, source_sha256=sha(s),
                             copy_sha256=sha(dp_)))
    ok = all(r["source_sha256"] == r["copy_sha256"] for r in rows)
    rec = dict(format="w14-integrate-copy/1", note="byte copies of w14 PART chain files (package/) used by chain R; "
               "later changes are listed in FIXES (integrate/out/i2_fixes.json) with before/after sha256",
               n_files=len(rows), byte_identical_at_copy=ok, files=rows)
    with open(os.path.join(HERE, "PROVENANCE_COPY_INTEGRATE.json"), "w") as fh:
        json.dump(rec, fh, indent=1)
    print(json.dumps(dict(n_files=len(rows), byte_identical=ok)))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "snapshot":
        snapshot(sys.argv[sys.argv.index("--tag") + 1])
    elif cmd == "copy":
        copy()
    elif cmd == "compare":
        compare()
    elif cmd == "convert":
        convert(sys.argv[2])
    else:
        raise SystemExit(__doc__)
