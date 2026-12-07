"""assemble_user_package.py -- FIXER package (M4H v4.3, decision H-D8 item 4): build the ONE user package directory
from the pinned v4.2 integrate copy (chain + rule) plus overlays, and (optionally) a TRIAL registration that pins it.

  python -I -B assemble_user_package.py --out <R6>/w15_campaign_v4_3/USER_PACKAGE [--overlay DIR ...]
        [--registration-in <frozen v4.2 file>] [--registration-out <trial registration>] --report <json>

Layout of the package (mirrors the chain layout so that no path inside the code changes):
  guide/OPERATOR_GUIDE_KO.md, guide/CHECKLIST_KO.md, guide/probe_circuits/*, guide/ref/*.py
  protocol42/budget_v42.py, protocol42/referee_v42.py
  secrets/reblind_v4x.py, secrets/derive_check.py, secrets/REBLIND_V4X_RULE.json
  rule/rule_v42_extras.py, rule/RULE_V42_NOTE.md
  tools/r6env.sh, tools/check_user_package.py
NOT copied: integrate/chain/draft/* (reference fragments, unpinned), any __pycache__ / *.pyc, and nothing at all from
the stale w14_campaign_v4_2/package/ (v1 re-blind tool, unpinned guide).  Overlays are applied in order (later wins);
an overlay file must lie in one of the package directories above.

The TRIAL registration is the input registration with (a) every chain / rule path re-pointed into the package,
(b) pins of the package recomputed (old integrate chain / rule pins removed, new files added), (c) the dependent sha256
fields (operator_chain.modules, reblind_derivation, duplicate_key_block.module_sha256, operator_chain.documents,
hardware_package.package_tree) recomputed, (d) status marked TRIAL.  It is a TEST registration for this fixer's
rehearsal only -- the orchestrator builds the real v4.3 registration (the report lists every field to change).
"""
import argparse
import copy
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", ".."))
W14 = os.path.join(R6, "w14_campaign_v4_2")
SRC_CHAIN = os.path.join(W14, "integrate", "chain")
SRC_RULE = os.path.join(W14, "integrate", "rule")
OLD_CHAIN = "w14_campaign_v4_2/integrate/chain"
OLD_RULE = "w14_campaign_v4_2/integrate/rule"
PKG_DIRS = ("guide", "protocol42", "secrets", "rule", "tools")
RULE_FILES = ("rule_v42_extras.py", "RULE_V42_NOTE.md")


def sha_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def copy_tree(src, dst, rows, tag):
    for dp, dn, fs in os.walk(src):
        dn[:] = sorted(d for d in dn if d not in ("__pycache__", "draft"))
        for f in sorted(fs):
            if f.endswith((".pyc", ".pyo")):
                continue
            s = os.path.join(dp, f)
            rel = os.path.relpath(s, src)
            if rel.split(os.sep)[0] not in PKG_DIRS:
                continue
            d = os.path.join(dst, rel)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copyfile(s, d)
            rows[rel] = dict(source=os.path.relpath(s, R6), source_sha256=sha_file(s), origin=tag)


def assemble(out, overlays):
    if os.path.exists(out):
        raise SystemExit(f"REFUSED: {out} exists (build into a new directory)")
    if not os.path.abspath(out).startswith(R6 + os.sep):
        raise SystemExit("REFUSED: the package must lie inside research/r6_m4_redesign (pinned w8-w13 files)")
    rows = {}
    os.makedirs(out)
    copy_tree(SRC_CHAIN, out, rows, "w14 integrate/chain")
    os.makedirs(os.path.join(out, "rule"))
    for f in RULE_FILES:
        s = os.path.join(SRC_RULE, f)
        shutil.copyfile(s, os.path.join(out, "rule", f))
        rows[f"rule/{f}"] = dict(source=os.path.relpath(s, R6), source_sha256=sha_file(s), origin="w14 integrate/rule")
    for ov in overlays:
        for dp, dn, fs in os.walk(ov):
            dn[:] = sorted(d for d in dn if d != "__pycache__")
            for f in sorted(fs):
                if f.endswith((".pyc", ".pyo")):
                    continue
                s = os.path.join(dp, f)
                rel = os.path.relpath(s, ov)
                if rel.split(os.sep)[0] not in PKG_DIRS:
                    raise SystemExit(f"REFUSED: overlay file {rel} is outside the package directories {PKG_DIRS}")
                d = os.path.join(out, rel)
                os.makedirs(os.path.dirname(d), exist_ok=True)
                prev = rows.get(rel)
                shutil.copyfile(s, d)
                rows[rel] = dict(source=os.path.relpath(s, R6), source_sha256=sha_file(s),
                                 origin=f"overlay {os.path.relpath(ov, R6)}", replaces=prev)
    for rel in rows:
        rows[rel]["package_sha256"] = sha_file(os.path.join(out, rel))
    return rows


def repoint(v, pkg_rel):
    if not isinstance(v, str):
        return v
    v = v.replace(OLD_RULE + "/", pkg_rel + "/rule/")
    return v.replace(OLD_CHAIN, pkg_rel)


def trial_registration(reg_in, reg_out, out, rows):
    F = json.load(open(reg_in))
    D = copy.deepcopy(F)
    pkg_rel = os.path.relpath(out, R6)
    changes = []

    def setf(path, new):
        cur = D
        for k in path[:-1]:
            cur = cur[k]
        old = cur.get(path[-1]) if isinstance(cur, dict) else cur[path[-1]]
        if old != new:
            cur[path[-1]] = new
            changes.append(dict(field=".".join(map(str, path)), old=old, new=new))

    oc = D["operator_chain"]
    setf(["operator_chain", "package"], pkg_rel)
    for k in list(oc["modules"]):
        setf(["operator_chain", "modules", k, "file"], repoint(oc["modules"][k]["file"], pkg_rel))
    setf(["operator_chain", "settings", "probe_circuits", "dir"], repoint(oc["settings"]["probe_circuits"]["dir"], pkg_rel))
    for k in ("rule_file", "tool", "checker"):
        setf(["operator_chain", "reblind", k], repoint(oc["reblind"][k], pkg_rel))
    setf(["operator_chain", "runtime", "smoke_test"], repoint(oc["runtime"]["smoke_test"], pkg_rel))
    for k in ("rule_file", "tool_file", "check_file"):
        setf(["reblind_derivation", k], repoint(D["reblind_derivation"][k], pkg_rel))
    for blk in ("duplicate_key_block", "randomisation_statistic", "outcome_table"):
        setf([blk, "code"], repoint(D[blk]["code"], pkg_rel))
    setf(["theory", "v4_2_rule_note", "note_file"], repoint(D["theory"]["v4_2_rule_note"]["note_file"], pkg_rel))
    setf(["hardware_package", "source"], f"{pkg_rel}/ (the ONE user package, H-D8 item 4: guide, protocol42, secrets, "
                                         "rule, tools; assembled by fix_package/assemble_user_package.py)")
    setf(["operator_procedure", 0], "GUIDE: " + pkg_rel + "/guide/OPERATOR_GUIDE_KO.md (pinned in operator_chain."
                                    "documents); every number is read from this registration by the pinned chain R "
                                    "scripts.")
    # pins
    pins = D["pins"]
    removed = sorted(k for k in pins if k.startswith((OLD_CHAIN + "/", OLD_RULE + "/")))
    for k in removed:
        del pins[k]
    added = {}
    for rel, r in sorted(rows.items()):
        key = f"{pkg_rel}/{rel}"
        pins[key] = r["package_sha256"]
        added[key] = r["package_sha256"]
    D["pins"] = dict(sorted(pins.items()))
    changes.append(dict(field="pins", removed=removed, added=added))
    # dependent sha256 fields
    for k in list(oc["modules"]):
        setf(["operator_chain", "modules", k, "sha256"], pins[D["operator_chain"]["modules"][k]["file"]])
    for k in ("rule", "tool", "check"):
        setf(["reblind_derivation", f"{k}_sha256"], pins[D["reblind_derivation"][f"{k}_file"]])
    setf(["duplicate_key_block", "module_sha256"], pins[D["duplicate_key_block"]["code"].split(":")[0].strip()])
    docs = {k: pins[f"{pkg_rel}/{k}"] for k in sorted(D["operator_chain"]["documents"])}
    setf(["operator_chain", "documents"], docs)
    dig = hashlib.sha256("".join(f"{k}:{v}\n" for k, v in sorted(added.items())).encode()).hexdigest()
    setf(["hardware_package", "package_tree"], dict(root=pkg_rel, n_files=len(added), digest=dig,
                                                    note="aggregate digest sha256 of 'path:sha256\\n' over every "
                                                         "file of the user package (every file is also pinned)"))
    setf(["status"], "TRIAL registration of fix_package (test only; NOT a campaign registration; not for hardware)")
    with open(reg_out, "w") as fh:
        json.dump(D, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    s = sha_file(reg_out)
    with open(reg_out[:-5] + ".sha256" if reg_out.endswith(".json") else reg_out + ".sha256", "w") as fh:
        fh.write(f"{s}  {os.path.basename(reg_out)}\n")
    return dict(file=os.path.relpath(reg_out, R6), sha256=s, from_file=os.path.relpath(reg_in, R6),
                from_sha256=sha_file(reg_in), changes=changes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--overlay", action="append", default=None)
    ap.add_argument("--registration-in", default=os.path.join(W14, "campaign_v4_2.json"))
    ap.add_argument("--registration-out", default=None)
    ap.add_argument("--report", required=True)
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    overlays = [os.path.abspath(x) for x in (a.overlay or [os.path.join(HERE, "tree")])]
    rows = assemble(out, overlays)
    rep = dict(format="fix-package-assemble/1", package=os.path.relpath(out, R6), overlays=[os.path.relpath(x, R6)
                                                                                           for x in overlays],
               n_files=len(rows), files=rows,
               not_copied=["w14_campaign_v4_2/integrate/chain/draft/* (unpinned reference fragments)",
                           "w14_campaign_v4_2/package/** (stale unpinned copy: v1 re-blind tool, guide without refetch)",
                           "__pycache__ / *.pyc"])
    if a.registration_out:
        rep["trial_registration"] = trial_registration(os.path.abspath(a.registration_in),
                                                       os.path.abspath(a.registration_out), out, rows)
    with open(a.report, "w") as fh:
        json.dump(rep, fh, indent=1, ensure_ascii=False)
    print(json.dumps(dict(package=rep["package"], n_files=rep["n_files"],
                          trial=(rep.get("trial_registration") or {}).get("sha256"),
                          n_changes=len((rep.get("trial_registration") or {}).get("changes", []))), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
