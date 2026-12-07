"""t0_build_test_registration.py -- fix_integrity: a TEST registration (NOT a registration, never frozen, never used for
hardware) that pins this fixer's WORK copy, so the changed chain can run end to end against the stub runtime.

= the frozen v4.2 registration (w14_campaign_v4_2/campaign_v4_2.json, sha256 6a727dda...6df3) with:
  * every path w14_campaign_v4_2/integrate/chain/... -> w15_campaign_v4_3/fix_integrity/work/chain/... and
    w14_campaign_v4_2/integrate/rule/... -> w15_campaign_v4_3/fix_integrity/work/rule/... (keys and string values);
  * every pin of a remapped file = the sha256 of the work file (changed files get new values; unchanged ones keep theirs);
    the new launcher guide/ref/verified_run.py is pinned;
  * every other occurrence of the old sha256 of a CHANGED file (module_sha256 of the rule blocks, operator_chain.modules,
    reblind_derivation tool / check sha256) replaced by the new value;
  * hardware_package.package_tree recomputed (root, n_files, digest over guide / protocol42 / secrets);
  * title / status marked TEST.
Writes test_reg/campaign_v4_3_fixintegrity_TEST.json (+ .sha256) and out/t0_registration_changes.json (every changed
JSON path; the field list the orchestrator needs).  Reads no sealed file.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FI = os.path.dirname(HERE)
R6 = os.path.dirname(os.path.dirname(FI))
SRC = "w14_campaign_v4_2/campaign_v4_2.json"
SRC_SHA = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"
OLD_CHAIN, NEW_CHAIN = "w14_campaign_v4_2/integrate/chain", "w15_campaign_v4_3/fix_integrity/work/chain"
OLD_RULE, NEW_RULE = "w14_campaign_v4_2/integrate/rule", "w15_campaign_v4_3/fix_integrity/work/rule"
OUT = os.path.join(FI, "test_reg", "campaign_v4_3_fixintegrity_TEST.json")


def sha_b(b):
    return hashlib.sha256(b).hexdigest()


def sha_f(p):
    with open(p, "rb") as fh:
        return sha_b(fh.read())


def remap(s):
    return s.replace(OLD_CHAIN + "/", NEW_CHAIN + "/").replace(OLD_CHAIN, NEW_CHAIN).replace(OLD_RULE + "/",
                                                                                           NEW_RULE + "/")


def walk(obj, f):
    if isinstance(obj, dict):
        return {f(k) if isinstance(k, str) else k: walk(v, f) for k, v in obj.items()}
    if isinstance(obj, list):
        return [walk(v, f) for v in obj]
    return f(obj) if isinstance(obj, str) else obj


def leaves(obj, path=()):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from leaves(v, path + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from leaves(v, path + (i,))
    else:
        yield path, obj


def chain_files():
    root = os.path.join(R6, NEW_CHAIN)
    out = []
    for sub in ("guide", "protocol42", "secrets"):
        for dp, dn, fs in os.walk(os.path.join(root, sub)):
            dn[:] = sorted(d for d in dn if d != "__pycache__")
            for f in sorted(fs):
                if not f.endswith((".pyc", ".pyo")):
                    out.append(os.path.relpath(os.path.join(dp, f), R6))
    return sorted(out)


def main():
    with open(os.path.join(R6, SRC), "rb") as fh:
        raw = fh.read()
    assert sha_b(raw) == SRC_SHA, "frozen registration changed"
    F = json.loads(raw.decode("utf-8"))
    C = walk(F, remap)
    old_pins = F["pins"]
    sha_map, changed_files = {}, []
    new_pins = {}
    for k, v in C["pins"].items():
        if k.startswith((NEW_CHAIN + "/", NEW_RULE + "/")):
            now = sha_f(os.path.join(R6, k))
            new_pins[k] = now
            old_k = k.replace(NEW_CHAIN, OLD_CHAIN).replace(NEW_RULE, OLD_RULE)
            if now != old_pins[old_k]:
                sha_map[old_pins[old_k]] = now
                changed_files.append(dict(file=old_k, old_sha256=old_pins[old_k], new_sha256=now))
        else:
            new_pins[k] = v
    added = []
    for f in chain_files():
        if f not in new_pins:
            new_pins[f] = sha_f(os.path.join(R6, f))
            added.append(dict(file=f.replace(NEW_CHAIN, OLD_CHAIN), new_sha256=new_pins[f]))
    C["pins"] = dict(sorted(new_pins.items()))

    def resha(s):
        return sha_map.get(s, s)
    pins_keep = C["pins"]
    C = walk(C, resha)
    C["pins"] = pins_keep
    files = chain_files()
    C["hardware_package"]["package_tree"] = dict(
        root=NEW_CHAIN, n_files=len(files),
        digest=sha_b("".join(f"{r}:{sha_f(os.path.join(R6, r))}\n" for r in files).encode()),
        note="aggregate digest of the chain copy (every file is also pinned) -- TEST registration of fix_integrity")
    C["title"] = "TEST ONLY (fix_integrity): v4.2 registration re-pinned to the fix_integrity work copy -- NOT a registration"
    C["status"] = "TEST-ONLY-NOT-A-REGISTRATION"
    body = (json.dumps(C, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as fh:
        fh.write(body)
    tsha = sha_b(body)
    with open(OUT[:-5] + ".sha256", "w") as fh:
        fh.write(f"{tsha}  {os.path.basename(OUT)}\n")
    # field-level differences, expressed against the frozen registration (paths remapped back)
    back = walk(C, lambda s: s.replace(NEW_CHAIN, OLD_CHAIN).replace(NEW_RULE, OLD_RULE))
    fl = dict(leaves(F))
    bl = dict(leaves(back))
    diff = []
    for p in sorted(set(fl) | set(bl), key=lambda x: [str(y) for y in x]):
        if fl.get(p, "<absent>") != bl.get(p, "<absent>"):
            if p[:1] in (("title",), ("status",)) or p[:2] == ("hardware_package", "package_tree"):
                continue
            diff.append(dict(path=".".join(map(str, p)), frozen_v4_2=fl.get(p, "<absent>"),
                             with_this_fix=bl.get(p, "<absent>")))
    rec = dict(test_registration=os.path.relpath(OUT, R6), test_registration_sha256=tsha,
               base=dict(file=SRC, sha256=SRC_SHA), changed_files=changed_files, added_files=added,
               n_field_changes=len(diff), field_changes=diff,
               package_tree_changes="hardware_package.package_tree (root, n_files, digest) must be recomputed over the "
                                    "final package (n_files +1 for guide/ref/verified_run.py)")
    with open(os.path.join(FI, "out", "t0_registration_changes.json"), "w") as fh:
        json.dump(rec, fh, indent=1)
    print(json.dumps(dict(test_registration_sha256=tsha, changed=[c["file"] for c in changed_files],
                          added=[a["file"] for a in added], n_field_changes=len(diff)), indent=1))


if __name__ == "__main__":
    sys.exit(main())
