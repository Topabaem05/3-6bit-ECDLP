#!/usr/bin/env python3
"""derive_check.py -- proves that a re-blinded instance follows REBLIND_V4X_RULE.json v2 (H-D7 item 4).

  $PY -I derive_check.py --instance <dir>                                  # mode public (anyone; no sealed file)
  $PY -I derive_check.py --instance <dir> --mode psi --mode operator       # before hardware (user / referee)
  $PY -I derive_check.py --instance <dir> --mode sigma [--mode operator]   # FINAL VERDICT ONLY (opens sigma)
  (--referee = --mode psi --mode operator: it never opens the SIGMA seal)

public  : (1) the derived registration D equals the frozen registration F (sha256 re-checked) except at exactly the
          allowed places: jobs[*].pubs[*].id of roles target / kat / kf, analyst.analyst_view_sha256,
          analyst.allowlist_sha256, job_b_pub_order.registered_ids_sha256, job_b_pub_order.commitment_sha256, and one
          added 'reblinding' block with EXACTLY the registered keys; (2) new IDs follow the ID scheme, are distinct,
          disjoint from every exposed ID, sorted inside every role block and the same set in every job; (3) the
          derived view / allow-list differ from the base only in the ID fields / the view member; every hash in the
          reblinding block matches its file; ids digest of Job B = registered_ids_sha256; (4) DIGEST POLICY (fix F8,
          THEOREM_v4_2 B4 requirements 6-7): every 64-hex value of every public / analyst file is classified as a
          value of F, a recomputed function of the public ID lists, or one of the registered keyed commitments; an
          unclassified value (e.g. an unsalted hash of operator-side material) FAILS the check.
psi     : the PSI seal opens psi_commitment_sha256 with its salt; it covers exactly the new KAT and KF IDs with their
          roles; KAT keys = kat_key_set; the sealed seed opens the Job B order commitment.  Never reads the SIGMA seal.
operator: the operator manifest opens operator_manifest_commitment_sha256 with the operator salt; every circuit file
          equals its manifest row; every circuit equals a base circuit of the same role except its '// file id:' line
          (base = the exposed v4.1 circuits, base map read through the pinned referee); the circuit-derived target keys
          form a bijection onto 1..n and the KAT keys equal kat_key_set (LABEL-INVARIANT: sigma is not read; with
          --mode psi the circuit-derived KAT keys must equal the PSI seal).
sigma   : FINAL VERDICT ONLY.  The SIGMA seal opens sigma_commitment_sha256; it covers exactly the new target IDs;
          the keys form a bijection onto 1..n; with --mode operator: sigma = the circuit-derived target keys.
Prints counts and verdicts only.  check() / circuit_keys() are imported by chain R (pinned bytes).
"""
from __future__ import annotations
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(_os.path.dirname(
        _os.path.realpath(__file__))), "guide", "ref", "verified_run.py"), _os.path.realpath(__file__)]
              + _sys.argv[1:])

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reblind_v4x as RB  # noqa: E402

ALLOWED_FIELDS = {("analyst", "analyst_view_sha256"), ("analyst", "allowlist_sha256"),
                  ("job_b_pub_order", "registered_ids_sha256"), ("job_b_pub_order", "commitment_sha256")}
KEYED = ("sigma_commitment_sha256", "psi_commitment_sha256", "operator_manifest_commitment_sha256",
         "job_b_pub_order_commitment_sha256")
MODES = ("public", "psi", "operator", "sigma")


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


def hexes(obj_or_text):
    t = obj_or_text if isinstance(obj_or_text, str) else json.dumps(obj_or_text)
    return set(RB.HEX64.findall(t))


def _rf(F):
    return RB.load_verified(os.path.join(RB.R6, "w10_tools/referee/referee.py"), F["pins"]["w10_tools/referee/referee.py"],
                            "dc_referee")


def base_circuits(F, rule):
    """(role, normalised base text) -> key for the exposed v4.1 circuits (base map read through the pinned referee)."""
    RF = _rf(F)
    old = RF.load_sealed(os.path.join(RB.R6, rule["inputs"]["source_sealed_map"]["file"]))
    man, msha = RB.read_json(os.path.join(RB.R6, "w8_hdirect/qasm/manifest.json"))
    if msha != F["pins"]["w8_hdirect/qasm/manifest.json"]:
        raise RB.ReblindError("REFUSED: base operator manifest differs from its pin")
    reg = {p["id"]: p["role"] for j in F["jobs"] for p in j["pubs"] if p["role"] in RB.ROLES_RB}
    out = {}
    for c in man["circuits"]:
        oid = c["id"]
        if oid not in reg or oid not in old:
            continue
        t = open(os.path.join(RB.R6, "w8_hdirect", c["file"]), encoding="utf-8").read()
        if RB.sha_b(t.encode()) != c["sha256"]:
            raise RB.ReblindError("REFUSED: a base circuit differs from the base manifest")
        out[(reg[oid], RB.norm_circuit(t))] = old[oid]["key"]
    return out


def circuit_keys(F, rule, texts_by_id, roles_by_id):
    """LABEL-INVARIANT binding: ID -> key of the base circuit of the same role whose text equals the ID's circuit
    except the '// file id:' line (None if no / several).  Reads no seal of the instance."""
    base = base_circuits(F, rule)
    out = {}
    for cid, t in texts_by_id.items():
        out[cid] = base.get((roles_by_id[cid], RB.norm_circuit(t)), "NO_MATCH")
        if t.count(f"// file id: {cid}") != 1:
            out[cid] = "NO_MATCH"
    return out


def check(inst_dir, modes=("public",)):
    modes = tuple(m for m in MODES if m in set(modes) | {"public"})
    res = dict(modes=list(modes))
    inst, _ = RB.read_json(os.path.join(inst_dir, "INSTANCE.json"))
    res["instance_format_v2"] = inst.get("format") == RB.INSTANCE_FORMAT
    D, dsha = RB.read_json(os.path.join(inst_dir, inst["derived_registration"]))
    bfile = inst["base_registration"]["file"]
    F, fsha = RB.read_json(bfile if os.path.isabs(bfile) else os.path.join(RB.R6, bfile))
    rb = D.get("reblinding") or {}
    res["base_sha256_matches"] = fsha == inst["base_registration"]["sha256"] == rb.get("derived_from_sha256")
    res["derived_sha256_matches"] = dsha == inst["derived_sha256"]
    rule, rule_sha = RB.read_json(RB.RULE_DEFAULT)
    res["rule_v2"] = rule.get("format") == "r6-reblind-v4x-rule/2"
    res["rule_sha256_matches"] = rule_sha == rb.get("rule_sha256")
    roles = {}
    bad = []
    for p in diff(F, D):
        if p == ("reblinding",):
            continue
        if len(p) == 2 and p in ALLOWED_FIELDS:
            continue
        if len(p) == 5 and p[0] == "jobs" and p[2] == "pubs" and p[4] == "id" and \
                F["jobs"][p[1]]["pubs"][p[3]]["role"] in RB.ROLES_RB:
            continue
        bad.append(p)
    res["only_allowed_differences"] = not bad
    res["n_disallowed_differences"] = len(bad)
    res["disallowed_examples"] = [list(map(str, x)) for x in bad[:5]]
    reg_keys = rule["derived_registration"]["reblinding_block_keys"]
    res["reblinding_keys_exactly_registered"] = sorted(rb) == sorted(reg_keys)
    res["reblinding_extra_keys"] = sorted(set(rb) - set(reg_keys))
    rd = F.get("reblind_derivation")                       # w14 PART integrate fix F2: the REGISTERED rule and tool
    if rd:
        res["rule_is_the_registered_rule"] = rb.get("rule_sha256") == rd.get("rule_sha256") == rule_sha
        res["tool_is_the_registered_tool"] = rb.get("tool_sha256") == rd.get("tool_sha256")
    # IDs
    old_ids, new_ids = set(), {}
    unsorted = False
    for jf, jd in zip(F["jobs"], D["jobs"]):
        for r in RB.ROLES_RB:
            o = [p["id"] for p in jf["pubs"] if p["role"] == r]
            n = [p["id"] for p in jd["pubs"] if p["role"] == r]
            old_ids.update(o)
            unsorted |= n != sorted(n)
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
    res["ids_scheme_ok"] = all(len(x) == RB.ID_LEN and set(x) <= set(RB.ALPHABET) for x in allnew)
    res["ids_distinct_and_fresh"] = len(allnew) == sum(len(v) for v in new_ids.values()) and not (allnew & exposed)
    res["ids_sorted_in_role_blocks"] = not unsorted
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
    res["hashes_match"] = (vsha == rb.get("analyst_view_sha256") == D["analyst"]["analyst_view_sha256"] and
                           asha == rb.get("allowlist_sha256") == D["analyst"]["allowlist_sha256"])
    po = D["job_b_pub_order"]
    PO = RB.load_verified(os.path.join(RB.R6, po["module_file"]), po["module_sha256"], "dc_pub_order")
    b_ids = [p["id"] for j in D["jobs"] if j["name"] == po["job"] for p in j["pubs"]]
    res["job_b_ids_digest_matches"] = PO.ids_digest(b_ids) == po["registered_ids_sha256"]
    res["order_commitment_in_block"] = rb.get("job_b_pub_order_commitment_sha256") == po["commitment_sha256"]
    # (4) digest policy over every public / analyst file (fix F8)
    com_txt = open(os.path.join(inst_dir, inst["public"]["commitments"])).read()
    allowed = hexes(F) | hexes(base_view) | hexes(base_allow) | {fsha, dsha, vsha, asha, rule_sha,
                                                                  PO.ids_digest(b_ids)}
    if rd:
        allowed |= {rd.get("tool_sha256"), rd.get("check_sha256")}
    allowed.add(rb.get("tool_sha256"))
    keyed = {rb.get(k) for k in KEYED if rb.get(k)}
    unclassified = sorted((hexes(D) | hexes(view) | hexes(allow) | hexes(com_txt)) - allowed - keyed)
    res["digest_policy_no_unclassified_hex"] = not unclassified
    res["n_unclassified_hex"] = len(unclassified)
    res["keyed_commitments_present"] = all(rb.get(k) for k in KEYED)
    res["no_unsalted_operator_manifest_field"] = "operator_manifest_sha256" not in rb and \
        "sealed_map_commitment_sha256" not in rb
    # ---------------------------------------------------------------------------------------------- psi seal
    cs = rb.get("commitment_scheme") or {}
    tags = cs.get("tags") or {}
    if "psi" in modes:
        pm, _ = RB.read_json(os.path.join(inst_dir, inst["psi"]["map"]))
        sec, _ = RB.read_json(os.path.join(inst_dir, inst["psi"]["secret"]))
        res["psi_opens_commitment"] = RB.commit(tags["psi"], bytes.fromhex(sec["salt_hex"]), RB.canonical(pm)) == \
            rb["psi_commitment_sha256"] and len(bytes.fromhex(sec["salt_hex"])) >= 16
        circ = pm["circuits"]
        want = new_ids.get("kat", set()) | new_ids.get("kf", set())
        res["psi_covers_kat_kf_with_roles"] = set(circ) == want and all(circ[i]["role"] == r for r in ("kat", "kf")
                                                                       for i in new_ids.get(r, set()))
        res["psi_has_no_target"] = not (set(circ) & new_ids.get("target", set()))
        res["kat_keys_ok"] = sorted(circ[i]["key"] for i in new_ids.get("kat", [])) == sorted(F["kat_key_set"])
        seed = RB.read_json(os.path.join(inst_dir, inst["psi"]["seed"]))[0]["pub_order"]["seed"]
        res["seed_opens_order_commitment"] = PO.commitment(seed, b_ids) == po["commitment_sha256"]
    # ---------------------------------------------------------------------------------------------- operator side
    ck = None
    if "operator" in modes:
        man_p = os.path.join(inst_dir, inst["operator"]["manifest"])
        with open(man_p, "rb") as fh:
            man_b = fh.read()
        osec, _ = RB.read_json(os.path.join(inst_dir, inst["operator"]["secret"]))
        res["operator_manifest_opens_commitment"] = RB.commit(
            tags["operator_manifest"], bytes.fromhex(osec["salt_hex"]), man_b) == rb["operator_manifest_commitment_sha256"]
        man = json.loads(man_b.decode("utf-8"))
        texts, rl, ok = {}, {}, True
        for row in man["circuits"]:
            t = open(os.path.join(inst_dir, inst["operator"]["base"], row["file"]), encoding="utf-8").read()
            ok &= RB.sha_b(t.encode()) == row["sha256"]
            texts[row["id"]], rl[row["id"]] = t, row["role"]
        res["operator_rows_match_files"] = bool(ok) and set(texts) == allnew and \
            all(rl[i] == r for r, s in new_ids.items() for i in s)
        ck = circuit_keys(F, rule, texts, rl)
        tk = sorted(ck[i] for i in new_ids.get("target", []) if isinstance(ck[i], int))
        res["circuits_equal_base_except_id_line"] = all(v != "NO_MATCH" for v in ck.values())
        res["circuit_target_keys_bijection"] = tk == list(range(1, len(new_ids.get("target", [])) + 1))
        res["circuit_kat_keys_ok"] = sorted(ck[i] for i in new_ids.get("kat", []) if ck[i] != "NO_MATCH") == \
            sorted(F["kat_key_set"])
        if "psi" in modes:
            res["psi_equals_circuit_kat_keys"] = all(pm["circuits"][i]["key"] == ck[i] for i in new_ids.get("kat", []))
    # ---------------------------------------------------------------------------------------------- sigma seal
    if "sigma" in modes:
        sm, _ = RB.read_json(os.path.join(inst_dir, inst["sigma"]["map"]))
        sec, _ = RB.read_json(os.path.join(inst_dir, inst["sigma"]["secret"]))
        res["sigma_opens_commitment"] = RB.commit(tags["sigma"], bytes.fromhex(sec["salt_hex"]), RB.canonical(sm)) == \
            rb["sigma_commitment_sha256"] and len(bytes.fromhex(sec["salt_hex"])) >= 16
        circ = sm["circuits"]
        res["sigma_covers_targets"] = set(circ) == new_ids.get("target", set()) and \
            all(v["role"] == "target" for v in circ.values())
        tk = sorted(circ[i]["key"] for i in new_ids.get("target", []))
        res["sigma_is_bijection_onto_keys"] = tk == list(range(1, len(tk) + 1))
        if ck is not None:
            res["sigma_equals_circuit_keys"] = all(circ[i]["key"] == ck[i] for i in new_ids.get("target", []))
    res["ok"] = all(v for k, v in res.items() if isinstance(v, bool))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--instance", required=True)
    ap.add_argument("--mode", action="append", default=[], choices=MODES)
    ap.add_argument("--referee", action="store_true", help="= --mode psi --mode operator (never opens sigma)")
    ap.add_argument("--json", default=None)
    a = ap.parse_args(argv)
    modes = set(a.mode) | ({"psi", "operator"} if a.referee else set())
    res = check(os.path.abspath(os.path.expanduser(a.instance)), tuple(modes))
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(res, fh, indent=1)
    for k, v in res.items():
        print(f"  {k}: {v}")
    print(f"DERIVE CHECK ({'+'.join(res['modes'])}): {'PASS' if res['ok'] else 'FAIL'}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
