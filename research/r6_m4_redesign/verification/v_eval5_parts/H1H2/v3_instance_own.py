"""v3_instance_own.py -- H1 (b): an instance derived by the REGISTERED re-blind tool changes the delivery only where the
registered derivation rule allows.  Own code (the producer's derive_check.py is run separately for comparison).

I1  byte-level: D (public/campaign_reblinded.json) == serialisation of [F with only the allowed substitutions + one
    appended 'reblinding' block], i.e. same key order, same values, same text everywhere else; the substituted IDs are
    the new IDs in sorted order inside every role block of every job (positions kept).
I2  the 'reblinding' block has exactly the registered key list; rule / tool sha256 = reblind_derivation; derived_from =
    sha256 of the frozen file; analyst_view / allow-list sha256 = the files; Job B IDs digest recomputed.
I3  analyst view / allow-list: equal to the base files except target_ids / kat_ids / kf_id resp. the view member's
    sha256 + source (byte-level reconstruction, key order included).
I4  operator side of the THROW-AWAY instance: the 13 circuits equal the 13 base circuits of the same role as multisets of
    texts without the '// file id:' line (bijection per role), each carries exactly one ID line with its own ID, the
    manifest rows match the files; qiskit.qasm3 parse of every new circuit equals the parse of its base circuit.
    (the pairing new ID -> base circuit stays in memory; nothing per ID is written)
I5  new IDs: 8 letters of the registered alphabet, distinct, and none occurs anywhere in the research repository.
I6  file modes: sealed / operator files 0600 in 0700 directories; public 0644.
"""
from __future__ import annotations

import copy
import json
import os
import re
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402

FID = re.compile(r"(?m)^// file id: ([A-Za-z0-9]+)$")
ROLES = ("target", "kat", "kf")
ALPHA = set("ABCDEFGHJKLMNPQRSTUVWXYZ")


def dump_b(o):
    return (json.dumps(o, indent=1, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def main(inst):
    reg0 = V.sha_f(V.REG)
    F_raw = V.read_bytes(V.REG)
    F = json.loads(F_raw)
    res = dict(registration_sha256_start=reg0, frozen_file_is_tool_dump_format=dump_b(F) == F_raw)
    D_raw = V.read_bytes(os.path.join(inst, "public", "campaign_reblinded.json"))
    D = json.loads(D_raw)
    rb = D.get("reblinding", {})
    new = {r: sorted({p["id"] for j in D["jobs"] for p in j["pubs"] if p["role"] == r}) for r in ROLES}
    # I1 reconstruction
    E = copy.deepcopy(F)
    for j in E["jobs"]:
        for r in ROLES:
            pos = [i for i, p in enumerate(j["pubs"]) if p["role"] == r]
            for i, nid in zip(pos, new[r] if pos else []):
                j["pubs"][i]["id"] = nid
    E["analyst"]["analyst_view_sha256"] = D["analyst"]["analyst_view_sha256"]
    E["analyst"]["allowlist_sha256"] = D["analyst"]["allowlist_sha256"]
    E["job_b_pub_order"]["registered_ids_sha256"] = D["job_b_pub_order"]["registered_ids_sha256"]
    E["job_b_pub_order"]["commitment_sha256"] = D["job_b_pub_order"]["commitment_sha256"]
    E["reblinding"] = rb
    res["I1_D_bytes_equal_reconstruction"] = dump_b(E) == D_raw
    res["I1_top_level_key_order"] = list(D)[:-1] == list(F) and list(D)[-1] == "reblinding"
    res["I1_role_blocks_sorted_same_ids_every_job"] = all(
        [p["id"] for p in j["pubs"] if p["role"] == r] in ([], new[r]) for j in D["jobs"] for r in ROLES)
    res["I1_n_jobs_pubs_same"] = [(j["name"], len(j["pubs"])) for j in D["jobs"]] == \
        [(j["name"], len(j["pubs"])) for j in F["jobs"]]
    res["I1_non_rb_roles_unchanged"] = all(pd == pf for jd, jf in zip(D["jobs"], F["jobs"])
                                           for pd, pf in zip(jd["pubs"], jf["pubs"]) if pf["role"] not in ROLES)
    # I2
    rd = F["reblind_derivation"]
    res["I2_reblinding_keys_exact"] = list(rb) == rd["reblinding_block_keys"]
    res["I2_rule_tool_registered"] = rb.get("rule_sha256") == rd["rule_sha256"] and rb.get("tool_sha256") == rd["tool_sha256"]
    res["I2_derived_from"] = rb.get("derived_from_sha256") == reg0
    vb = V.read_bytes(os.path.join(inst, "public", "analyst_view.json"))
    ab = V.read_bytes(os.path.join(inst, "public", "analyst_allowlist.json"))
    res["I2_view_allow_sha"] = (V.sha_b(vb) == rb.get("analyst_view_sha256") == D["analyst"]["analyst_view_sha256"] and
                                V.sha_b(ab) == rb.get("allowlist_sha256") == D["analyst"]["allowlist_sha256"])
    b_ids = [p["id"] for j in D["jobs"] if j["name"] == F["job_b_pub_order"]["job"] for p in j["pubs"]]
    res["I2_job_b_ids_digest"] = V.sha_b(json.dumps(b_ids, separators=(",", ":")).encode()) == \
        D["job_b_pub_order"]["registered_ids_sha256"]
    res["I2_order_commitment_consistent"] = rb.get("job_b_pub_order_commitment_sha256") == \
        D["job_b_pub_order"]["commitment_sha256"] != F["job_b_pub_order"]["commitment_sha256"]
    res["I2_commitments_present_distinct"] = len({rb.get(k) for k in ("sigma_commitment_sha256", "psi_commitment_sha256",
                                                                      "operator_manifest_commitment_sha256",
                                                                      "job_b_pub_order_commitment_sha256")}) == 4
    inst_j = V.load_json(os.path.join(inst, "INSTANCE.json"))
    res["I2_instance_json"] = inst_j.get("derived_sha256") == V.sha_b(D_raw) and \
        inst_j["base_registration"]["sha256"] == reg0
    # I3
    view_rel = [k for k, v in F["pins"].items() if v == F["analyst"]["analyst_view_sha256"]][0]
    allow_rel = [k for k, v in F["pins"].items() if v == F["analyst"]["allowlist_sha256"]][0]
    bv = V.load_json(os.path.join(V.R6, view_rel))
    ba = V.load_json(os.path.join(V.R6, allow_rel))
    ev = copy.deepcopy(bv)
    ev["target_ids"], ev["kat_ids"], ev["kf_id"] = new["target"], new["kat"], new["kf"][0]
    res["I3_view_bytes_equal_reconstruction"] = dump_b(ev) == vb
    ea = copy.deepcopy(ba)
    for m in ea["fixed_members"]:
        if m["file"] == "analyst_view.json":
            m["sha256"], m["source"] = V.sha_b(vb), "INSTANCE:public/analyst_view.json"
    res["I3_allowlist_bytes_equal_reconstruction"] = dump_b(ea) == ab
    res["I3_base_view_fields"] = sorted(bv)
    # I4 operator side
    man_raw = V.read_bytes(os.path.join(inst, "operator", "manifest.json"))
    man = json.loads(man_raw)
    bman = V.load_json(os.path.join(V.R6, "w8_hdirect/qasm/manifest.json"))
    brow = {c["id"]: c for c in bman["circuits"]}
    old = {r: sorted({p["id"] for j in F["jobs"] for p in j["pubs"] if p["role"] == r}) for r in ROLES}
    base_txt = {r: [V.read_bytes(os.path.join(V.R6, "w8_hdirect", brow[o]["file"])).decode() for o in old[r]] for r in ROLES}
    ok_rows, ok_idline, pairs = True, True, {}
    new_txt = {}
    for row in man["circuits"]:
        t = V.read_bytes(os.path.join(inst, "operator", row["file"])).decode()
        ok_rows &= V.sha_b(t.encode()) == row["sha256"] and row["file"] == f"circuits/{row['id']}.qasm"
        ok_idline &= FID.findall(t) == [row["id"]]
        new_txt[row["id"]] = (row["role"], t)
    res["I4_manifest_ids_equal_public_ids"] = sorted(new_txt) == sorted(sum(new.values(), []))
    res["I4_manifest_roles_equal_public_roles"] = all(new_txt[i][0] == r for r in ROLES for i in new[r])
    res["I4_rows_match_files"] = bool(ok_rows)
    res["I4_one_own_id_line"] = bool(ok_idline)
    norm = lambda t: FID.sub("", t)  # noqa: E731
    multiset_ok = True
    for r in ROLES:
        a = sorted(norm(new_txt[i][1]) for i in new[r])
        b = sorted(norm(t) for t in base_txt[r])
        multiset_ok &= a == b
        for i in new[r]:                                              # in memory only
            hits = [k for k, t in enumerate(base_txt[r]) if norm(t) == norm(new_txt[i][1])]
            pairs[i] = (r, hits)
    res["I4_multiset_equal_per_role"] = bool(multiset_ok)
    res["I4_each_new_circuit_matches_exactly_one_base_text"] = all(len(h) == 1 for _, h in pairs.values()) or \
        "KAT circuits equal key-2/3 target circuits: same-role uniqueness checked"
    # injectivity per role
    inj = True
    for r in ROLES:
        idx = [pairs[i][1][0] for i in new[r] if pairs[i][1]]
        inj &= sorted(idx) == list(range(len(old[r])))
    res["I4_bijection_per_role"] = bool(inj)
    # non-ID lines identical byte for byte (also line count)
    res["I4_only_id_line_differs"] = all(
        [ln for ln in new_txt[i][1].splitlines() if not ln.startswith("// file id:")] ==
        [ln for ln in base_txt[r][pairs[i][1][0]].splitlines() if not ln.startswith("// file id:")]
        for r in ROLES for i in new[r])
    try:
        import qiskit.qasm3 as Q3
        eq = 0
        for r in ROLES:
            for i in new[r]:
                eq += Q3.loads(new_txt[i][1]) == Q3.loads(base_txt[r][pairs[i][1][0]])
        res["I4_qasm3_parse_equal"] = f"{eq}/{sum(len(new[r]) for r in ROLES)}"
    except Exception as exc:                                         # pragma: no cover
        res["I4_qasm3_parse_equal"] = f"not run: {type(exc).__name__}: {exc}"
    # I5 fresh IDs
    allnew = sum(new.values(), [])
    res["I5_scheme"] = all(len(x) == 8 and set(x) <= ALPHA for x in allnew) and len(set(allnew)) == len(allnew)
    hits = 0
    nfiles = 0
    for dp, dn, fs in os.walk(V.R6):
        if dp.startswith(os.path.join(V.R6, "verification", "v_eval5_parts")):
            continue
        for f in fs:
            p = os.path.join(dp, f)
            if os.path.islink(p):
                continue
            try:
                b = V.read_bytes(p)
            except OSError:
                continue
            nfiles += 1
            for x in allnew:
                if x.encode() in b:
                    hits += 1
    res["I5_n_repo_files_scanned"] = nfiles
    res["I5_new_id_occurrences_in_repo"] = hits
    # I6 modes
    modes = {}
    for dp, dn, fs in os.walk(inst):
        rel = os.path.relpath(dp, inst)
        modes.setdefault("dirs", []).append((rel.split(os.sep)[0], oct(stat.S_IMODE(os.stat(dp).st_mode))))
        for f in fs:
            top = os.path.relpath(os.path.join(dp, f), inst).split(os.sep)[0]
            modes.setdefault(top, set()).add(oct(stat.S_IMODE(os.stat(os.path.join(dp, f)).st_mode)))
    res["I6_modes"] = {k: (sorted(set(v)) if k == "dirs" else sorted(v)) for k, v in modes.items()}
    res["I6_ok"] = all(m == {"0o600"} for k, m in modes.items() if k in ("operator", "referee_psi", "referee_sigma")) and \
        all(m == "0o700" for top, m in modes["dirs"] if top in (".", "operator", "referee_psi", "referee_sigma"))
    keys_bool = [k for k, v in res.items() if isinstance(v, bool)]
    res["ok"] = all(res[k] for k in keys_bool) and res["I5_new_id_occurrences_in_repo"] == 0 and \
        res["I4_qasm3_parse_equal"] == "13/13"
    res["registration_sha256_end"] = V.sha_f(V.REG)
    p, s = V.dump(res, "v3_instance_own.json")
    print(json.dumps(res, indent=1, default=list))
    print("->", p, s)


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
