#!/usr/bin/env python3
"""derive_check.py -- proves that a re-blinded instance follows REBLIND_V4X_RULE.json (H-D7 item 4).

  $PY -I derive_check.py --instance <dir>              # PUBLIC mode: anyone (reads no sealed file)
  $PY -I derive_check.py --instance <dir> --referee    # + sealed checks (the referee / the user right after reblind)

Public mode: (1) the derived registration D equals the frozen registration F (sha256 re-checked) except at exactly the
allowed places: jobs[*].pubs[*].id of roles target / kat / kf, analyst.analyst_view_sha256, analyst.allowlist_sha256,
job_b_pub_order.registered_ids_sha256, job_b_pub_order.commitment_sha256, and one added 'reblinding' block with the
registered keys; (2) new IDs follow the ID scheme, are distinct, disjoint from every exposed ID, sorted inside every
role block and the same set in every job; (3) the derived view differs from the base view only in target_ids / kat_ids /
kf_id and matches D; the derived allow-list differs from the base only in the analyst_view.json member; every hash in
the reblinding block matches its file; ids digest of Job B = registered_ids_sha256.
Referee mode adds: the sealed map opens its commitment with the sealed salt; it covers exactly the new IDs with their
roles; target keys form a bijection onto 1..n and KAT keys equal kat_key_set; the sealed seed opens the Job B order
commitment; the operator manifest has the registered sha256 and every circuit equals the base circuit of the same role
and key except its '// file id:' line (base map read through the pinned referee).  Prints counts and verdicts only.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reblind_v4x as RB  # noqa: E402

ALLOWED_FIELDS = {("analyst", "analyst_view_sha256"), ("analyst", "allowlist_sha256"),
                  ("job_b_pub_order", "registered_ids_sha256"), ("job_b_pub_order", "commitment_sha256")}


def diff(a, b, path=()):
    """Paths where two JSON values differ (leaf level)."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(path + (k,))
            else:
                out += diff(a[k], b[k], path + (k,))
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [path]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += diff(x, y, path + (i,))
        return out
    return [] if (a == b and type(a) is type(b)) else [path]


def check(inst_dir, referee=False):
    res = {}
    inst, _ = RB.read_json(os.path.join(inst_dir, "INSTANCE.json"))
    D, dsha = RB.read_json(os.path.join(inst_dir, inst["derived_registration"]))
    bfile = inst["base_registration"]["file"]
    F, fsha = RB.read_json(bfile if os.path.isabs(bfile) else os.path.join(RB.R6, bfile))
    res["base_sha256_matches"] = fsha == inst["base_registration"]["sha256"] == D["reblinding"]["derived_from_sha256"]
    res["derived_sha256_matches"] = dsha == inst["derived_sha256"]
    rule, rule_sha = RB.read_json(RB.RULE_DEFAULT)
    res["rule_sha256_matches"] = rule_sha == D["reblinding"]["rule_sha256"]
    roles = {}
    bad = []
    for p in diff(F, D):
        if p == ("reblinding",):
            continue
        if len(p) == 2 and p in ALLOWED_FIELDS:
            continue
        if len(p) == 5 and p[0] == "jobs" and p[2] == "pubs" and p[4] == "id" and \
                F["jobs"][p[1]]["pubs"][p[3]]["role"] in ("target", "kat", "kf"):
            continue
        bad.append(p)
    res["only_allowed_differences"] = not bad
    res["n_disallowed_differences"] = len(bad)
    res["disallowed_examples"] = [list(map(str, x)) for x in bad[:5]]
    res["reblinding_keys_registered"] = sorted(D["reblinding"]) == sorted(rule["derived_registration"]
                                                                          ["reblinding_block_keys"])
    rd = F.get("reblind_derivation")                       # w14 PART integrate fix F2: the REGISTERED rule and tool
    if rd:
        res["rule_is_the_registered_rule"] = D["reblinding"]["rule_sha256"] == rd.get("rule_sha256") == rule_sha
        res["tool_is_the_registered_tool"] = D["reblinding"]["tool_sha256"] == rd.get("tool_sha256")
    # IDs
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    old_ids, new_ids = set(), {}
    for jf, jd in zip(F["jobs"], D["jobs"]):
        for r in ("target", "kat", "kf"):
            o = [p["id"] for p in jf["pubs"] if p["role"] == r]
            n = [p["id"] for p in jd["pubs"] if p["role"] == r]
            old_ids.update(o)
            if n != sorted(n):
                bad.append(("unsorted", r))
            if n:
                new_ids.setdefault(r, set()).update(n)
            roles.setdefault(r, []).append(sorted(n))
    allnew = set().union(*new_ids.values())
    exposed = set(old_ids)
    pat = re.compile(r"\b[A-Z0-9]{6,8}\b")
    for rel in [x for x in rule["inputs"]["exposed_id_sources"] if x != "the registration"]:
        p = os.path.join(RB.R6, rel)
        if os.path.exists(p):
            RB.harvest_ids(RB.read_json(p)[0], pat, exposed)
    res["ids_scheme_ok"] = all(len(x) == 8 and set(x) <= set(alphabet) for x in allnew)
    res["ids_distinct_and_fresh"] = len(allnew) == sum(len(v) for v in new_ids.values()) and not (allnew & exposed)
    res["ids_sorted_in_role_blocks"] = not any(isinstance(b, tuple) and b and b[0] == "unsorted" for b in bad)
    res["same_ids_in_every_job"] = all(len({tuple(x) for x in v if x}) <= 1 for v in roles.values())
    # view / allow-list / digests
    view, vsha = RB.read_json(os.path.join(inst_dir, inst["public"]["analyst_view"]))
    allow, asha = RB.read_json(os.path.join(inst_dir, inst["public"]["allowlist"]))
    base_view = RB.read_json(os.path.join(RB.R6, RB.pin_key_with(F, F["analyst"]["analyst_view_sha256"])))[0]
    base_allow = RB.read_json(os.path.join(RB.R6, RB.pin_key_with(F, F["analyst"]["allowlist_sha256"])))[0]
    vd = {p[0] for p in diff(base_view, view)}
    res["view_only_ids_changed"] = vd <= {"target_ids", "kat_ids", "kf_id"} and \
        sorted(view["target_ids"]) == sorted(new_ids.get("target", [])) and view["kf_id"] in new_ids.get("kf", set())
    ad = diff(base_allow, allow)
    vi = [i for i, m in enumerate(allow["fixed_members"]) if m["file"] == "analyst_view.json"]
    res["allowlist_only_view_member_changed"] = all(p[:2] == ("fixed_members", vi[0]) and p[2] in ("sha256", "source")
                                                    for p in ad) and len(vi) == 1
    rb = D["reblinding"]
    res["hashes_match"] = (vsha == rb["analyst_view_sha256"] == D["analyst"]["analyst_view_sha256"] and
                           asha == rb["allowlist_sha256"] == D["analyst"]["allowlist_sha256"])
    po = D["job_b_pub_order"]
    PO = RB.load_verified(os.path.join(RB.R6, po["module_file"]), po["module_sha256"], "dc_pub_order")
    b_ids = [p["id"] for j in D["jobs"] if j["name"] == po["job"] for p in j["pubs"]]
    res["job_b_ids_digest_matches"] = PO.ids_digest(b_ids) == po["registered_ids_sha256"]
    res["order_commitment_in_block"] = rb["job_b_pub_order_commitment_sha256"] == po["commitment_sha256"]
    if referee:
        smap_path = os.path.join(inst_dir, inst["referee"]["sealed_map"])
        smap, _ = RB.read_json(smap_path)
        sec, _ = RB.read_json(os.path.join(inst_dir, inst["referee"]["secret"]))
        tag = rb["commitment_scheme"]["tag"].encode()
        res["sealed_map_opens_commitment"] = RB.sha_b(tag + bytes.fromhex(sec["salt_hex"]) + RB.canonical(smap)) == \
            rb["sealed_map_commitment_sha256"]
        circ = smap["circuits"]
        res["sealed_covers_new_ids_with_roles"] = set(circ) == allnew and all(
            circ[i]["role"] == r for r, s in new_ids.items() for i in s)
        tk = sorted(circ[i]["key"] for i in new_ids["target"])
        res["sigma_is_bijection_onto_keys"] = tk == list(range(1, len(tk) + 1))
        res["kat_keys_ok"] = sorted(circ[i]["key"] for i in new_ids["kat"]) == sorted(F["kat_key_set"])
        seed = RB.read_json(os.path.join(inst_dir, inst["referee"]["seed"]))[0]["pub_order"]["seed"]
        res["seed_opens_order_commitment"] = PO.commitment(seed, b_ids) == po["commitment_sha256"]
        man_p = os.path.join(inst_dir, inst["operator"]["manifest"])
        res["operator_manifest_sha256_matches"] = RB.sha_f(man_p) == rb["operator_manifest_sha256"]
        man, _ = RB.read_json(man_p)
        RF = RB.load_verified(os.path.join(RB.R6, "w10_tools/referee/referee.py"), F["pins"]["w10_tools/referee/referee.py"],
                              "dc_referee")
        old = RF.load_sealed(os.path.join(RB.R6, rule["inputs"]["source_sealed_map"]["file"]))
        omani = {c["id"]: c for c in RB.read_json(os.path.join(RB.R6, "w8_hdirect/qasm/manifest.json"))[0]["circuits"]}
        by = {(v["role"], v["key"]): oid for oid, v in old.items() if oid in omani}
        rx = re.compile(r"(?m)^// file id: [A-Za-z0-9]+$")
        ok = True
        for row in man["circuits"]:
            p = os.path.join(inst_dir, inst["operator"]["base"], row["file"])
            t = open(p, encoding="utf-8").read()
            ok &= RB.sha_b(t.encode()) == row["sha256"] and row["id"] in circ and row["role"] == circ[row["id"]]["role"]
            oid = by.get((circ[row["id"]]["role"], circ[row["id"]]["key"]))
            if oid is None:
                ok = False
                continue
            ot = open(os.path.join(RB.R6, "w8_hdirect", omani[oid]["file"]), encoding="utf-8").read()
            ok &= rx.sub("", t) == rx.sub("", ot) and t.count(f"// file id: {row['id']}") == 1
        res["circuits_equal_base_except_id_line"] = bool(ok) and len(man["circuits"]) == len(allnew)
    res["ok"] = all(v for k, v in res.items() if isinstance(v, bool))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--instance", required=True)
    ap.add_argument("--referee", action="store_true")
    ap.add_argument("--json", default=None)
    a = ap.parse_args(argv)
    res = check(os.path.abspath(os.path.expanduser(a.instance)), a.referee)
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(res, fh, indent=1)
    for k, v in res.items():
        print(f"  {k}: {v}")
    print(f"DERIVE CHECK ({'referee' if a.referee else 'public'}): {'PASS' if res['ok'] else 'FAIL'}")
    _ = hashlib, importlib
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
