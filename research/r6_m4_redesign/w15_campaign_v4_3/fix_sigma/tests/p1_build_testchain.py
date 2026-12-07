"""p1_build_testchain.py -- fix_sigma: assemble a RUNNABLE test copy of chain R and a TEST registration that pins it.

  testchain/chain/        = base/chain (v4.2 pinned integrate copy) overlaid with tree/chain (the changed files)
  testchain/campaign_v4_3_sigmatest.json
                          = the FROZEN v4.2 registration (base/campaign_v4_2.json, sha256 6a727dda...6df3) with every
                            'w14_campaign_v4_2/integrate/chain' path replaced by the test copy's path and the pins /
                            operator_chain.documents of the changed files recomputed.  TEST FIXTURE ONLY: it is not a
                            registration, it is never frozen and it never leaves simulation (status field says so).
Also writes testchain/BUILD.json (sha256 of every file, which files come from tree/, the registration sha256).

  $PY -I -B tests/p1_build_testchain.py
"""
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FS = os.path.dirname(HERE)
R6 = os.path.abspath(os.path.join(FS, "..", ".."))
OLD = "w14_campaign_v4_2/integrate/chain"
NEW = os.path.relpath(os.path.join(FS, "testchain", "chain"), R6)
FROZEN_SHA = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def rewrite(o):
    if isinstance(o, dict):
        return {rewrite(k): rewrite(v) for k, v in o.items()}
    if isinstance(o, list):
        return [rewrite(x) for x in o]
    if isinstance(o, str):
        return o.replace(OLD, NEW)
    return o


def main():
    base, tree = os.path.join(FS, "base", "chain"), os.path.join(FS, "tree", "chain")
    tc = os.path.join(FS, "testchain")
    if os.path.exists(tc):
        shutil.rmtree(tc)
    shutil.copytree(base, os.path.join(tc, "chain"))
    overlay = []
    for dp, _dn, fs in os.walk(tree):
        for f in fs:
            src = os.path.join(dp, f)
            rel = os.path.relpath(src, tree)
            shutil.copyfile(src, os.path.join(tc, "chain", rel))
            overlay.append(rel)
    reg_src = os.path.join(FS, "base", "campaign_v4_2.json")
    assert sha(reg_src) == FROZEN_SHA
    F = json.load(open(reg_src))
    T = rewrite(F)
    T["status"] = ("TEST FIXTURE of w15 FIXER sigma (fix_sigma/testchain): the frozen v4.2 registration with the chain "
                   "paths pointing to the test copy and the pins of the changed files recomputed; NOT a registration, "
                   "never frozen, simulation only")
    changed_pins = {}
    for k in list(T["pins"]):
        if k.startswith(NEW + "/"):
            s = sha(os.path.join(R6, k))
            if s != T["pins"][k]:
                changed_pins[k] = dict(old=T["pins"][k], new=s)
                T["pins"][k] = s
    docs = T["operator_chain"].get("documents") or {}
    for k in list(docs):
        s = sha(os.path.join(tc, "chain", k))
        if s != docs[k]:
            changed_pins["operator_chain.documents." + k] = dict(old=docs[k], new=s)
            docs[k] = s
    for key, blk in (T["operator_chain"].get("modules") or {}).items():
        s = sha(os.path.join(R6, blk["file"]))
        assert s == blk["sha256"], key
    rd = T["reblind_derivation"]
    for k in ("rule", "tool", "check"):
        assert sha(os.path.join(R6, rd[f"{k}_file"])) == rd[f"{k}_sha256"], k
    # every file of the test copy that is a run file must be pinned
    missing = []
    for dp, _dn, fs in os.walk(os.path.join(tc, "chain")):
        for f in fs:
            rel = os.path.relpath(os.path.join(dp, f), R6)
            if ("/guide/ref/" in rel or "/protocol42/" in rel) and rel.endswith(".py") and rel not in T["pins"]:
                missing.append(rel)
    assert not missing, missing
    rp = os.path.join(tc, "campaign_v4_3_sigmatest.json")
    with open(rp, "w") as fh:
        json.dump(T, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    files = {}
    for dp, _dn, fs in os.walk(tc):
        for f in sorted(fs):
            p = os.path.join(dp, f)
            files[os.path.relpath(p, R6)] = sha(p)
    out = dict(format="w15-fix-sigma-testchain/1", base_registration_sha256=FROZEN_SHA, chain_path=NEW,
               test_registration=os.path.relpath(rp, R6), test_registration_sha256=sha(rp),
               overlay_from_tree=sorted(overlay), changed_pins=changed_pins, files=files)
    with open(os.path.join(tc, "BUILD.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "files"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
