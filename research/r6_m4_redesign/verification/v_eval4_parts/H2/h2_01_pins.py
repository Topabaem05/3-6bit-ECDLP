"""h2_01_pins.py -- V-eval4 / H2: verify EVERY sha256 written in campaign_v4_1.json (own code, no producer import).

Every 64-hex string of the registration is enumerated (JSON walk + 64-hex substrings inside text values) and must be
resolved by one of the rules below; an unresolved hash is reported.  File hashes are recomputed from the bytes on
disk; non-file hashes (rule canonical, registered-ID digest, package tree digest, Job B order commitment) are recomputed
with this file's own implementation.  The sealed order seed is read IN MEMORY ONLY (never printed or written); only
match / no match is recorded.  Per-circuit hashes of ID-named files are checked and recorded as aggregates only.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h2lib as L  # noqa: E402

HEX_RE = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
SKIP = {".git", ".venv", "__pycache__"}


def build_index():
    """sha256 -> [repo-relative paths] over the whole repository (used to locate provenance files by hash)."""
    idx = {}
    n = 0
    for dp, dns, fns in os.walk(L.REPO):
        dns[:] = sorted(d for d in dns if d not in SKIP)
        for f in fns:
            p = os.path.join(dp, f)
            if os.path.islink(p) or not os.path.isfile(p):
                continue
            try:
                s = L.sha_f(p)
            except OSError:
                continue
            idx.setdefault(s, []).append(os.path.relpath(p, L.REPO))
            n += 1
    return idx, n


def tree_digest(rel_dir):
    """Own implementation of the registration's aggregate digest definition (hardware_package.package_tree):
    sha256 over sorted lines 'relpath(R6)\\0sha256\\n', __pycache__/.git/.venv and *.pyc skipped."""
    root = L.ab(rel_dir)
    lines = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP]
        for f in fns:
            if f.endswith(".pyc"):
                continue
            p = os.path.join(dp, f)
            lines.append(f"{os.path.relpath(p, L.R6)}\0{L.sha_f(p)}\n")
    lines.sort()
    return len(lines), L.sha_b("".join(lines).encode())


def ids_digest(ids):
    return L.sha_b(json.dumps([str(i) for i in ids], separators=(",", ":")).encode())


def order_commitment(seed_hex, ids):
    dom = b"r6-campaign-v4.1|job-B-pub-order|v1"
    return L.sha_b(dom + b"|commit|" + ids_digest(ids).encode() + b"|" + bytes.fromhex(seed_hex))


def main():
    c, sha = L.registration()
    rows = []          # (json-path, hash, kind, target, ok, note)

    def add(path, h, kind, target, ok, note=""):
        rows.append(dict(path=path, sha256=h, kind=kind, target=target, ok=bool(ok), note=note))

    def fpin(path, h, rel, note=""):
        p = L.ab(rel)
        if not os.path.isfile(p):
            add(path, h, "file", rel, False, "FILE MISSING")
            return False
        got = L.sha_f(p)
        add(path, h, "file", rel, got == h, note if got == h else f"got {got}")
        return got == h

    # ---------------------------------------------------------------- registration itself
    pub = L.published_sha()
    rev = L.loadj(L.ab("w13_campaign_v4_1/campaign_v4_1_revisions.json"))
    top = dict(registration_sha256=sha, published_sha256_file=pub, match=sha == pub,
               revisions_new=rev[-1]["new_sha256"] == sha, revisions_old=rev[-1]["old_sha256"],
               revisions_n=len(rev), revision_field=c.get("revision"), amendment_revision=c.get("amendment_revision"))
    base = c["base_registration"]
    top["base_file_sha_ok"] = L.sha_f(L.ab(base["file"])) == base["sha256"] == rev[-1]["old_sha256"]
    with open(L.ab("w11_campaign_v4/campaign_v4.sha256")) as fh:
        top["base_published_ok"] = fh.read().split()[0] == base["sha256"]

    # ---------------------------------------------------------------- resolve every hash field
    handled = set()

    def mark(p):
        handled.add(p)

    def h(path):
        mark(path)

    # base / fragment
    fpin("/base_registration/sha256", base["sha256"], base["file"]); h("/base_registration/sha256")
    fr = c["amendment"]["fragment"]
    fpin("/amendment/fragment/sha256", fr["sha256"], fr["file"]); h("/amendment/fragment/sha256")
    # rule
    r = c["rule"]
    for rel in ("w9_rules3/rule_s_v3.py", "w10_tools/analyst/rule_s_v3.py"):
        fpin("/rule/module_sha256", r["module_sha256"], rel)
    for rel in ("w9_rules3/prereg_rule_s_v3.json", "w10_tools/analyst/prereg_rule_s_v3.json"):
        fpin("/rule/prereg_sha256", r["prereg_sha256"], rel)
    h("/rule/module_sha256"); h("/rule/prereg_sha256")
    pre = L.loadj(L.ab("w9_rules3/prereg_rule_s_v3.json"))
    rc = L.sha_b(L.canon(pre["rule"]))
    add("/rule/rule_canonical_sha256", r["rule_canonical_sha256"], "canonical(prereg.rule)", "w9_rules3/prereg_rule_s_v3.json",
        rc == r["rule_canonical_sha256"] == pre["rule_canonical_sha256"], f"own {rc[:12]}.., prereg field equal: "
        f"{pre['rule_canonical_sha256'] == r['rule_canonical_sha256']}")
    h("/rule/rule_canonical_sha256")
    # analyst
    a = c["analyst"]
    fpin("/analyst/module_sha256", a["module_sha256"], "w10_tools/analyst/analyst.py"); h("/analyst/module_sha256")
    fpin("/analyst/analyst_view_sha256", a["analyst_view_sha256"], "w11_campaign_v4/analyst_view.json")
    h("/analyst/analyst_view_sha256")
    fpin("/analyst/allowlist_sha256", a["allowlist_sha256"], "w13_campaign_v4_1/analyst_allowlist_v4_1.json")
    h("/analyst/allowlist_sha256")
    fpin("/analyst/entry_point_sha256", a["entry_point_sha256"], "w13_campaign_v4_1/protocol/analyst_v41.py")
    h("/analyst/entry_point_sha256")
    # kf_g
    k = c["kf_g"]
    fpin("/kf_g/module_sha256", k["module_sha256"], k["module_file"]); h("/kf_g/module_sha256")
    fpin("/kf_g/wrapper_sha256", k["wrapper_sha256"], k["wrapper_file"]); h("/kf_g/wrapper_sha256")
    # job_b_pub_order
    po = c["job_b_pub_order"]
    jb = [p["id"] for j in c["jobs"] if j["name"] == po["job"] for p in j["pubs"]]
    add("/job_b_pub_order/registered_ids_sha256", po["registered_ids_sha256"], "sha256(json(Job B IDs))",
        "jobs[B].pubs ids (registered order)", ids_digest(jb) == po["registered_ids_sha256"], f"{len(jb)} IDs")
    h("/job_b_pub_order/registered_ids_sha256")
    fpin("/job_b_pub_order/module_sha256", po["module_sha256"], po["module_file"]); h("/job_b_pub_order/module_sha256")
    fpin("/job_b_pub_order/operator_module_sha256", po["operator_module_sha256"], po["operator_module_file"])
    h("/job_b_pub_order/operator_module_sha256")
    # commitment: sealed seed, in memory only
    seal = dict(path_outside_repo=not os.path.abspath(L.SEALED_SEED).startswith(L.REPO), exists=os.path.isfile(L.SEALED_SEED))
    if seal["exists"]:
        st = os.stat(L.SEALED_SEED)
        seal["file_mode"] = oct(stat.S_IMODE(st.st_mode))
        seal["dir_modes"] = [oct(stat.S_IMODE(os.stat(d).st_mode)) for d in
                             (os.path.dirname(L.SEALED_SEED), os.path.dirname(os.path.dirname(L.SEALED_SEED)))]
        s = L.loadj(L.SEALED_SEED)
        blk = s.get("pub_order", s)
        seed = blk.get("seed")
        ok_c = isinstance(seed, str) and len(seed) == 64 and order_commitment(seed, jb) == po["commitment_sha256"]
        seal["commitment_opens"] = bool(ok_c)
        seal["sealed_file_commitment_equal"] = blk.get("commitment_sha256") == po["commitment_sha256"]
        seal["sealed_file_has_ids"] = any(i in json.dumps(s) for i in jb)
        seal["sealed_file_keys"] = sorted(s.keys())
        del s, blk, seed
    else:
        ok_c = False
    add("/job_b_pub_order/commitment_sha256", po["commitment_sha256"], "order commitment (sealed seed, in memory)",
        "~/r6_sealed_campaign_v4_1/referee_sealed/pub_order_seed_v4_1.json", ok_c)
    h("/job_b_pub_order/commitment_sha256")
    # calibration pre-job
    cp = c["calibration_prejob"]
    for i, p in enumerate(cp["pubs"]):
        fpin(f"/calibration_prejob/pubs[{i}]/sha256", p["sha256"], p["circuit"], p["id"])
        h(f"/calibration_prejob/pubs[{i}]/sha256")
    fpin("/calibration_prejob/module_sha256", cp["module_sha256"], cp["module_file"]); h("/calibration_prejob/module_sha256")
    # hardware package
    hp = c["hardware_package"]
    for fid, d in hp["fix_files_sha256"].items():
        for rel, hv in d.items():
            fpin(f"/hardware_package/fix_files_sha256/{fid}/{rel}", hv, rel)
            h(f"/hardware_package/fix_files_sha256/{fid}/{rel}")
    n, dg = tree_digest("w13_campaign_v4_1/package")
    pt = hp["package_tree"]
    add("/hardware_package/package_tree/digest", pt["digest"], "tree digest (own impl.)", "w13_campaign_v4_1/package",
        dg == pt["digest"] and n == pt["n_files"], f"own n={n} digest {dg[:12]}.. (registered n={pt['n_files']})")
    h("/hardware_package/package_tree/digest")
    # pins, design screens
    for rel, hv in c["pins"].items():
        fpin(f"/pins/{rel}", hv, rel); h(f"/pins/{rel}")
    for rel, hv in c["design_screens"].items():
        fpin(f"/design_screens/{rel}", hv, rel); h(f"/design_screens/{rel}")
    # theory
    t = c["theory"]
    fpin("/theory/document_sha256", t["document_sha256"], t["document"]); h("/theory/document_sha256")
    fpin("/theory/base_document_sha256", t["base_document_sha256"], t["base_document"]); h("/theory/base_document_sha256")
    fpin("/theory/v_proof2/sha256", t["v_proof2"]["sha256"], t["v_proof2"]["file"]); h("/theory/v_proof2/sha256")

    # ---------------------------------------------------------------- completeness: every hash field handled?
    all_fields = list(L.walk_hex(c))
    unhandled = [p for p, _ in all_fields if p not in handled]
    # 64-hex substrings inside text values (not whole-string fields)
    text_refs = []

    def walk_text(o, path=""):
        if isinstance(o, dict):
            for kk, v in o.items():
                walk_text(v, f"{path}/{kk}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk_text(v, f"{path}[{i}]")
        elif isinstance(o, str) and not L.is_hex64(o):
            for m in HEX_RE.findall(o):
                text_refs.append((path, m))
    walk_text(c)
    idx, nidx = build_index()
    text_ok = []
    for p, m in text_refs:
        known = m in (base["sha256"], sha) or m in idx
        text_ok.append(dict(path=p, sha256=m, resolved=bool(known),
                            where=("base registration" if m == base["sha256"] else idx.get(m, [None])[0])))

    # ---------------------------------------------------------------- cross-checks beyond the hash fields
    x = {}
    pins = c["pins"]
    # allow-list members
    al = L.loadj(L.ab("w13_campaign_v4_1/analyst_allowlist_v4_1.json"))
    mem = []
    for m in al["fixed_members"]:
        src = m["source"].split(" ")[0]
        ok = L.sha_f(L.ab(src)) == m["sha256"]
        pinned = any(v == m["sha256"] for v in pins.values())
        mem.append(dict(file=m["file"], src=src, ok=ok, pinned_in_registration=pinned))
    x["allowlist_members"] = mem
    x["allowlist_draft_ok"] = L.sha_f(L.ab(al["provenance"]["draft_file"])) == al["provenance"]["draft_sha256"]
    dr = L.loadj(L.ab(al["provenance"]["draft_file"]))
    x["allowlist_members_equal_draft"] = [(m["file"], m["sha256"]) for m in dr["fixed_members"]] == \
        [(m["file"], m["sha256"]) for m in al["fixed_members"]]
    # hardened audit files all pinned
    x["hardened_audit_files_pinned"] = {f: (f in pins and L.sha_f(L.ab(f)) == pins[f]) for f in hp["hardened_audit"]["files"]}
    # code fields of gate / validity / outcome pointing to pinned files
    code_refs = {}
    for blk in ("gate", "job_b_validity", "outcome_table"):
        txt = c[blk]["code"]
        for m in re.findall(r"[\w/]+\.py", txt):
            code_refs[f"{blk}:{m}"] = m in pins
    x["code_field_files_pinned"] = code_refs
    # module file references of the v4.1 blocks pinned in /pins too (pins must be the single complete list)
    mods = [k["module_file"], k["wrapper_file"], po["module_file"], po["operator_module_file"], cp["module_file"]] + \
        [p["circuit"] for p in cp["pubs"]] + list(c["calibration"]["circuits"].values())
    x["block_files_in_pins"] = {m: (m in pins) for m in mods}
    # vendor audit copy equals pinned registered audit; frozen chain-R copies equal pins
    x["vendor_circuit_audit_equal_pin"] = L.sha_f(L.ab("w13_campaign_v4_1/package/audit_tests/vendor/circuit_audit_w10.py")) \
        == pins["w10_tools/referee/circuit_audit.py"]
    frozen = {}
    froot = L.ab("w13_campaign_v4_1/package/tools/frozen")
    for dp, dns, fns in os.walk(froot):
        dns[:] = [d for d in dns if d not in SKIP]
        for f in fns:
            relf = os.path.relpath(os.path.join(dp, f), froot)
            frozen[relf] = (relf in pins and L.sha_f(os.path.join(dp, f)) == pins[relf])
    x["package_frozen_copies_equal_pins"] = frozen
    # pre-job circuit copies in the guide equal the registered circuits
    gc = {}
    for p in cp["pubs"]:
        g = L.ab(f"w13_campaign_v4_1/package/guide/calib/{p['id']}.qasm")
        same_bytes = os.path.isfile(g) and L.sha_f(g) == p["sha256"]
        nc = lambda q: [ln for ln in open(q).read().splitlines() if not ln.lstrip().startswith("//")]
        same_code = os.path.isfile(g) and nc(g) == nc(L.ab(p["circuit"]))
        gc[p["id"]] = dict(same_bytes=same_bytes, same_noncomment_lines=same_code)
    x["guide_calib_copies_equal_registered"] = gc
    # operator manifest: circuits (aggregate), ID set = registration ID set
    man = L.loadj(L.ab("w8_hdirect/qasm/manifest.json"))
    w8 = L.ab("w8_hdirect")
    okc = sum(L.sha_f(os.path.join(w8, m["file"])) == m["sha256"] for m in man["circuits"])
    reg_ids = sorted({p["id"] for j in c["jobs"] for p in j["pubs"] if p["role"] != "cal"})
    x["manifest"] = dict(n_circuits=len(man["circuits"]), n_sha_ok=int(okc),
                         id_set_equals_registration=sorted(m["id"] for m in man["circuits"]) == reg_ids,
                         roles_equal_registration=all(
                             any(p["id"] == m["id"] and p["role"] == m["role"] for j in c["jobs"] for p in j["pubs"])
                             for m in man["circuits"]))
    # analyst view IDs = registration IDs
    view = L.loadj(L.ab("w11_campaign_v4/analyst_view.json"))
    vids = sorted(set(view["target_ids"]) | set(view["kat_ids"]) | {view["kf_id"]})
    x["analyst_view_ids_equal_registration"] = vids == reg_ids
    x["kat_key_set_view_equal_registration"] = sorted(view["kat_key_set"]) == sorted(c["kat_key_set"])
    # fragment pins_add consistent with the registration pins
    frag = L.loadj(L.ab(fr["file"]))
    fpa = frag.get("pins_add") or {}
    x["fragment_pins_add"] = {kk: (pins.get(kk) == vv) for kk, vv in fpa.items()}
    # rev-1 pins carried over unchanged
    b = L.loadj(L.ab(base["file"]))
    x["rev1_pins_carried"] = dict(n=len(b["pins"]), equal=sum(pins.get(kk) == vv for kk, vv in b["pins"].items()))
    x["rev1_design_screens_carried"] = all(c["design_screens"].get(kk) == vv for kk, vv in b["design_screens"].items())
    # prereg internal references (provenance / amendment / base): locate by hash in the repository
    pr = {}
    for p, hv in L.walk_hex(pre):
        if p == "/rule_canonical_sha256":
            continue
        if p == "/base/v2_rule_canonical_sha256":       # canonical JSON of the v2 prereg's rule object
            v2 = L.loadj(L.ab("w6_rigorous/prereg_rule_s.json"))
            pr[p] = "canonical(w6_rigorous/prereg_rule_s.json:rule)" if L.sha_b(L.canon(v2["rule"])) == hv else None
            continue
        loc = idx.get(hv)
        pr[p] = loc[0] if loc else None
    x["prereg_internal_refs"] = pr
    x["prereg_internal_refs_resolved"] = sum(v is not None for v in pr.values())
    # w9 *.sha256 files
    for fn in ("prereg_rule_s_v3.sha256", "rule_s_v3.sha256"):
        with open(L.ab(f"w9_rules3/{fn}")) as fh:
            hv, name = fh.read().split()[:2]
        x[f"w9_{fn}"] = L.sha_f(L.ab(f"w9_rules3/{name}")) == hv
    # rev-1 embedded constants in the pinned modules (ast)
    import ast

    def consts(rel, names):
        tree = ast.parse(open(L.ab(rel)).read())
        out = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                    and node.targets[0].id in names and isinstance(node.value, ast.Constant):
                out[node.targets[0].id] = node.value.value
        return out
    e1 = consts("w10_tools/analyst/analyst.py", {"RULE_S_V3_SHA256", "PREREG_V3_SHA256"})
    e2 = consts("w10_tools/analyst/rule_s_v3.py", {"PREREG_V3_SHA256"})
    e3 = consts("w13_campaign_v4_1/protocol/analyst_v41.py", {"ANALYST_SHA256"})
    x["embedded_constants"] = dict(
        analyst_RULE_S_V3_SHA256=e1.get("RULE_S_V3_SHA256") == r["module_sha256"],
        analyst_PREREG_V3_SHA256=e1.get("PREREG_V3_SHA256") == r["prereg_sha256"],
        rule_s_v3_PREREG_V3_SHA256=e2.get("PREREG_V3_SHA256") == r["prereg_sha256"],
        analyst_v41_ANALYST_SHA256=e3.get("ANALYST_SHA256") == a["module_sha256"])

    # ---------------------------------------------------------------- summary
    n_ok = sum(rw["ok"] for rw in rows)
    groups = {}
    for rw in rows:
        g = rw["path"].split("/")[1]
        gg = groups.setdefault(g, [0, 0])
        gg[0] += rw["ok"]
        gg[1] += 1
    fails = [rw for rw in rows if not rw["ok"]]

    def allv(d):
        return all(d.values()) if isinstance(d, dict) else bool(d)
    xs = dict(allowlist_members_ok=all(m["ok"] for m in mem), allowlist_members_pinned=all(m["pinned_in_registration"] for m in mem),
              allowlist_draft_ok=x["allowlist_draft_ok"], allowlist_members_equal_draft=x["allowlist_members_equal_draft"],
              hardened_audit_files_pinned=allv(x["hardened_audit_files_pinned"]),
              code_field_files_pinned=allv(x["code_field_files_pinned"]), block_files_in_pins=allv(x["block_files_in_pins"]),
              vendor_circuit_audit_equal_pin=x["vendor_circuit_audit_equal_pin"],
              package_frozen_copies_equal_pins=allv(x["package_frozen_copies_equal_pins"]),
              guide_calib_copies_same_bytes=all(v["same_bytes"] for v in gc.values()),
              guide_calib_copies_same_code=all(v["same_noncomment_lines"] for v in gc.values()),
              manifest_ok=x["manifest"]["n_sha_ok"] == x["manifest"]["n_circuits"] and x["manifest"]["id_set_equals_registration"]
              and x["manifest"]["roles_equal_registration"],
              analyst_view_ids_equal_registration=x["analyst_view_ids_equal_registration"],
              kat_key_set_view_equal_registration=x["kat_key_set_view_equal_registration"],
              fragment_pins_add_except_draft_allowlist=all(v for kk, v in x["fragment_pins_add"].items()
                                                          if not kk.endswith("_DRAFT.json")),
              fragment_draft_allowlist_not_pinned=x["fragment_pins_add"].get(
                  "w13_campaign_v4_1/protocol/analyst_allowlist_v4_1_DRAFT.json") is False,
              rev1_pins_carried=x["rev1_pins_carried"]["n"] == x["rev1_pins_carried"]["equal"],
              rev1_design_screens_carried=x["rev1_design_screens_carried"],
              prereg_internal_refs_resolved=x["prereg_internal_refs_resolved"] == len(pr),
              w9_sha_files=x["w9_prereg_rule_s_v3.sha256"] and x["w9_rule_s_v3.sha256"],
              embedded_constants=allv(x["embedded_constants"]))
    res = dict(script="h2_01_pins.py", registration=top, sealed_seed=seal, n_hash_fields=len(all_fields),
               n_unhandled_fields=len(unhandled), unhandled=unhandled, n_checks=len(rows), n_ok=n_ok,
               groups={g: f"{v[0]}/{v[1]}" for g, v in groups.items()}, failures=fails,
               text_hash_refs=text_ok, n_text_refs=len(text_ok), n_text_refs_resolved=sum(t["resolved"] for t in text_ok),
               repo_files_indexed=nidx, cross_checks=x, cross_summary=xs, rows=rows)
    L.dumpj(res, "h2_01_pins.json")
    print("registration", sha, "published match", top["match"], "| base ok", top["base_file_sha_ok"], top["base_published_ok"])
    print("hash fields", len(all_fields), "unhandled", len(unhandled), unhandled[:5])
    print("checks", n_ok, "/", len(rows), "groups", res["groups"])
    for f in fails:
        print("FAIL", f["path"], f["target"], f["note"])
    print("sealed seed:", {k: v for k, v in seal.items()})
    print("text refs", res["n_text_refs_resolved"], "/", res["n_text_refs"])
    for kk, vv in xs.items():
        print("  cross", kk, vv)
    print("prereg refs", pr)


if __name__ == "__main__":
    main()
