"""v1_pins.py -- H2 (a): every sha256 value of campaign_v4_2.json resolves to a file that exists and matches, or is a
recomputable / explained non-file value.  Own code; the producer's freeze check (f3_freeze.py) is NOT imported.

Method
  1. index: sha256 of every regular file under research/r6_m4_redesign (no symlink following; my own output excluded).
  2. walk the registration; every 64-hex value (in values AND in dict keys, also inside free text) is one claim.
  3. a claim is FILE-RESOLVED when an explicit path associated with it (pin key, sibling *_file / file / circuit /
     document / dir+manifest / basename resolved through the pins) exists and has that sha256.
  4. claims without a file path are recomputed where possible (Job B IDs digest, aggregate chain-tree digest,
     prereg rule canonical sha256, the registration's own revision chain) or listed as SEALED / UNVERIFIABLE.
  5. every claim that carries a path but does not match -> MISMATCH (criterion fails).
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402


def build_index():
    idx = {}
    skip = os.path.join(V.R6, "verification", "v_eval5_parts", "H1H2")
    n = 0
    for dp, dn, fs in os.walk(V.R6, followlinks=False):
        if dp.startswith(skip):
            continue
        for f in fs:
            p = os.path.join(dp, f)
            if os.path.islink(p) or not os.path.isfile(p):
                continue
            idx.setdefault(V.sha_f(p), []).append(os.path.relpath(p, V.R6))
            n += 1
    return idx, n


def main():
    reg_sha_start = V.sha_f(V.REG)
    c = V.load_json(V.REG)
    idx, nfiles = build_index()
    claims = []                                   # (json_path, hex, kind)

    def walk(o, p):
        if isinstance(o, dict):
            for k, v in o.items():
                for h in V.HEX64.findall(k):
                    claims.append((p + (k,), h, "key"))
                walk(v, p + (k,))
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, p + (i,))
        elif isinstance(o, str):
            for h in V.HEX64.findall(o):
                claims.append((p, h, "value"))
    walk(c, ())

    pins = c["pins"]
    by_sha_pin = {}
    for k, v in pins.items():
        by_sha_pin.setdefault(v, []).append(k)

    def exists_match(rel, h):
        p = rel if os.path.isabs(rel) else os.path.join(V.R6, rel)
        if not os.path.isfile(p):
            return "MISSING"
        return "MATCH" if V.sha_f(p) == h else "MISMATCH"

    # explicit associations: json path -> file
    assoc = {}
    for k, v in pins.items():
        assoc[("pins", k)] = k
    for k in c["design_screens"]:
        if isinstance(c["design_screens"][k], str):
            assoc[("design_screens", k)] = k
    for fx, m in c["hardware_package"]["fix_files_sha256"].items():
        for rel in m:
            assoc[("hardware_package", "fix_files_sha256", fx, rel)] = rel
    pk = c["operator_chain"]["package"]
    for rel in c["operator_chain"]["documents"]:
        assoc[("operator_chain", "documents", rel)] = os.path.join(pk, rel)
    for m, blk in c["operator_chain"]["modules"].items():
        assoc[("operator_chain", "modules", m, "sha256")] = blk["file"]
    pc = c["operator_chain"]["settings"]["probe_circuits"]
    assoc[("operator_chain", "settings", "probe_circuits", "manifest_sha256")] = os.path.join(pc["dir"], pc["manifest"])
    for fr, blk in c["fragments"].items():
        assoc[("fragments", fr, "sha256")] = blk["file"]
    assoc[("amendment", "v41_fragment", "sha256")] = c["amendment"]["v41_fragment"]["file"]
    assoc[("base_registration", "sha256")] = c["base_registration"]["file"]
    assoc[("freeze", "from_draft", "sha256")] = c["freeze"]["from_draft"]["file"]
    assoc[("freeze", "allowlist", "sha256")] = c["freeze"]["allowlist"]["file"]
    th = c["theory"]
    assoc[("theory", "document_sha256")] = th["document"]
    assoc[("theory", "base_document_sha256")] = th["base_document"]
    for k in ("v_proof2", "supplement"):
        if isinstance(th.get(k), dict) and th[k].get("file"):
            assoc[("theory", k, "sha256")] = th[k]["file"]
    sup_file = (th.get("supplement") or {}).get("file")
    if sup_file:
        assoc[("theory", "supplement", "pinned_at")] = sup_file
        assoc[("freeze", "theory_supplement_sha256")] = sup_file
    rn = th.get("v4_2_rule_note") or {}
    if isinstance(rn, dict):
        if rn.get("file"):
            assoc[("theory", "v4_2_rule_note", "note_sha256")] = rn["file"]
        if isinstance(rn.get("theory_supplement"), dict) and rn["theory_supplement"].get("file"):
            assoc[("theory", "v4_2_rule_note", "theory_supplement", "sha256")] = rn["theory_supplement"]["file"]
        elif sup_file:
            assoc[("theory", "v4_2_rule_note", "theory_supplement", "sha256")] = sup_file
    for blk, pairs in (("kf_g", ("module", "wrapper")), ("job_b_pub_order", ("module", "operator_module")),
                       ("calibration_prejob", ("module",)), ("reblind_derivation", ("rule", "tool", "check"))):
        for p in pairs:
            assoc[(blk, f"{p}_sha256")] = c[blk][f"{p}_file"]
    for i, p in enumerate(c["calibration_prejob"]["pubs"]):
        assoc[("calibration_prejob", "pubs", i, "sha256")] = p["circuit"]
    for blk in ("duplicate_key_block", "randomisation_statistic"):
        assoc[(blk, "module_sha256")] = str(c[blk]["code"]).split(":")[0].strip()
    ambiguous_basename = []
    # basename-only fields (rule / analyst): resolved through the pins (exactly one pin with that sha and basename)
    for blk, pairs in (("rule", (("module_file", "module_sha256"), ("prereg_file", "prereg_sha256"))),
                       ("analyst", (("module_file", "module_sha256"), ("analyst_view_file", "analyst_view_sha256"),
                                    ("allowlist_file", "allowlist_sha256")))):
        for fk, sk in pairs:
            hits = sorted(k for k in by_sha_pin.get(c[blk][sk], [])
                          if os.path.basename(k) == os.path.basename(c[blk][fk]))
            # several pins with the same basename AND the same sha256 (e.g. w9_rules3 and w10_tools copies) are the same
            # bytes; each of them is itself a pin claim checked above
            assoc[(blk, sk)] = hits[0] if hits else f"UNRESOLVED:{c[blk][fk]}"
            if len(hits) > 1:
                ambiguous_basename.append(dict(field=f"{blk}/{sk}", pins_same_bytes=hits))
    ep = c["analyst"]["entry_point"].split()[0]
    hits = [k for k in by_sha_pin.get(c["analyst"]["entry_point_sha256"], []) if os.path.basename(k) == ep]
    assoc[("analyst", "entry_point_sha256")] = hits[0] if len(hits) == 1 else f"UNRESOLVED:{ep}"

    # recomputable non-file values
    recompute = {}
    po = c["job_b_pub_order"]
    b_ids = [str(p["id"]) for j in c["jobs"] if j["name"] == po["job"] for p in j["pubs"]]
    ids_dig = V.sha_b(json.dumps(b_ids, separators=(",", ":")).encode())          # own re-implementation
    recompute[("job_b_pub_order", "registered_ids_sha256")] = ("Job B IDs digest (own sha256 of compact JSON list)",
                                                              ids_dig)
    root = c["hardware_package"]["package_tree"]["root"]
    files = []
    for sub in ("guide", "protocol42", "secrets"):
        for dp, dn, fs in os.walk(os.path.join(V.R6, root, sub)):
            dn[:] = sorted(d for d in dn if d != "__pycache__")
            for f in sorted(fs):
                if not f.endswith(".pyc"):
                    files.append(os.path.relpath(os.path.join(dp, f), V.R6))
    files = sorted(files)
    tree_dig = V.sha_b("".join(f"{r}:{V.sha_f(os.path.join(V.R6, r))}\n" for r in files).encode())
    recompute[("hardware_package", "package_tree", "digest")] = ("aggregate digest of chain guide/protocol42/secrets "
                                                                "(definition read from i1_build_draft.chain_files)",
                                                                tree_dig)
    prereg = V.load_json(os.path.join(V.R6, "w10_tools/analyst/prereg_rule_s_v3.json"))
    recompute[("rule", "rule_canonical_sha256")] = ("value carried by the pinned prereg file (field rule_canonical_sha256)",
                                                   prereg.get("rule_canonical_sha256"))
    sealed_or_text = {
        ("job_b_pub_order", "commitment_sha256"): "SEALED seed (outside repository): commitment cannot be opened by a "
                                                  "verifier; compared with the public record freeze/out/f1_seed_commitment.json",
        ("freeze", "job_b_seed", "commitment_sha256"): "same commitment value (sealed seed)",
    }

    rows, n_match, n_bad = [], 0, 0
    for path, h, kind in claims:
        key = tuple(path) if kind == "value" else tuple(path)
        row = dict(path="/".join(map(str, path)), sha=h, kind=kind)
        a = assoc.get(key)
        if kind == "key" and path[0] in ("pins", "design_screens", "hardware_package"):
            a = None
        if a is not None:
            if a.startswith("UNRESOLVED"):
                row.update(status="UNRESOLVED", file=a)
                n_bad += 1
            else:
                st = exists_match(a, h)
                row.update(status=st, file=a)
                n_match += st == "MATCH"
                n_bad += st != "MATCH"
        elif key in recompute:
            why, val = recompute[key]
            row.update(status="RECOMPUTED_MATCH" if val == h else "RECOMPUTED_MISMATCH", how=why)
            n_bad += val != h
        elif key in sealed_or_text:
            row.update(status="SEALED", how=sealed_or_text[key])
        else:
            # value inside free text: accept only if some file under R6 has that sha (content-resolved) or it equals
            # another explicitly resolved claim
            files_h = idx.get(h, [])
            row.update(status="TEXT_CONTENT_RESOLVED" if files_h else "TEXT_UNRESOLVED",
                       files=files_h[:3])
        rows.append(row)
    # the sealed commitment against the public freeze record
    pub = os.path.join(V.R6, c["freeze"]["job_b_seed"]["public_record"])
    pubrec = V.load_json(pub) if os.path.exists(pub) else {}
    pub_hexes = V.hex64_in(pubrec)
    seed_public_record_ok = c["job_b_pub_order"]["commitment_sha256"] in pub_hexes
    # pins that also appear inside the explicit associations must agree with the pins dict
    inconsist = []
    for (path, h, kind) in claims:
        a = assoc.get(tuple(path))
        if a and not a.startswith("UNRESOLVED") and a in pins and pins[a] != h:
            inconsist.append(("/".join(map(str, path)), a))
    # chain files: every file of the integrate chain copy is pinned
    chain_unpinned = [r for r in files if pins.get(r) != V.sha_f(os.path.join(V.R6, r))]
    status_counts = {}
    for r in rows:
        status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1
    unresolved_text = [r for r in rows if r["status"] == "TEXT_UNRESOLVED"]
    res = dict(
        registration=V.REG_REL, registration_sha256_start=reg_sha_start, n_files_indexed=nfiles,
        n_claims=len(claims), n_distinct_hex=len({h for _, h, _ in claims}), n_pins=len(pins),
        n_design_screens=len(c["design_screens"]), status_counts=status_counts, n_file_match=n_match,
        n_bad=n_bad, bad=[r for r in rows if r["status"] in ("MISSING", "MISMATCH", "UNRESOLVED", "RECOMPUTED_MISMATCH")],
        text_unresolved=unresolved_text, sealed=[r for r in rows if r["status"] == "SEALED"],
        seed_commitment_in_public_record=seed_public_record_ok, pin_inconsistencies=inconsist,
        ambiguous_basename=ambiguous_basename,
        chain_tree=dict(root=root, n_files=len(files), registered_n_files=c["hardware_package"]["package_tree"]["n_files"],
                        digest=tree_dig, unpinned_or_differs=chain_unpinned),
        rows=rows, registration_sha256_end=V.sha_f(V.REG))
    p, s = V.dump(res, "v1_pins.json")
    print(json.dumps({k: res[k] for k in ("registration_sha256_start", "n_files_indexed", "n_claims", "n_distinct_hex",
                                          "n_pins", "n_design_screens", "status_counts", "n_file_match", "n_bad",
                                          "seed_commitment_in_public_record", "pin_inconsistencies", "ambiguous_basename",
                                          "registration_sha256_end")}, indent=1))
    print("bad:", json.dumps(res["bad"], indent=1)[:3000])
    print("text_unresolved:", json.dumps(unresolved_text, indent=1)[:3000])
    print("chain_tree:", json.dumps(res["chain_tree"], indent=1))
    print("->", p, s)


if __name__ == "__main__":
    main()
