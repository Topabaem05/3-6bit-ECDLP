#!/usr/bin/env python3
"""reblind_v4x.py -- RE-BLINDING of a frozen v4.x registration right before the hardware run (decision H-D7 item 4;
V-eval4 condition C4).  The USER runs it on their machine; the output directory must be outside every git work tree.

  $PY -I reblind_v4x.py prepare --registration <frozen v4.x file> --registration-sha256 <hex> --out <dir>
  $PY -I reblind_v4x.py verify-public --out <dir>      # analyst-safe re-check of the public part (no sealed read)

Version 2 (w14 PART integrate fixes F8 / F9; THEOREM_v4_2 section B4 requirements 6, 7, 12; V-theory42 code B-1):
  * NO unkeyed function of sigma in any public or analyst file.  v1 published operator_manifest_sha256 = sha256 of the
    operator manifest (per-ID circuit hashes, no salt): sigma was recoverable by hashing the 10! x 2! candidate
    assignments.  v2 publishes only SALTED commitments (32-byte OS-CSPRNG salts held in sealed files):
      sigma_commitment_sha256              = sha256(tag_sigma || salt_sigma || canonical(sigma map))   salt: SIGMA seal
      psi_commitment_sha256                = sha256(tag_psi   || salt_psi   || canonical(psi map))     salt: PSI seal
      operator_manifest_commitment_sha256  = sha256(tag_om    || salt_om    || operator manifest bytes) salt: operator/
                                                                                  manifest_secret.json (operator side)
      job_b_pub_order_commitment_sha256    = pub_order_v41.commitment(seed, Job B IDs)  (seed: PSI seal)
  * TWO SEALS (requirement 12 (i)):
      referee_psi/   psi_map.json (KAT IDs -> key, KF ID -> none), psi_secret.json, pub_order_seed.json
                     = S0 of THEOREM_v4_2: read by the gate / Job B validity / audit code BEFORE the data
      referee_sigma/ sigma_map.json (target IDs -> key), sigma_secret.json
                     = sigma: opened ONLY by the referee's final verdict after decode_B commitments are public and
                     dupblock_B.json is written by final before opening SIGMA (then published with outcome.json), and
                     only when Job B passed C1/F13 and PSI-phase validity
  * LEAK SCAN before anything is written: (1) no exposed ID, no per-ID circuit hash, no plain sha256 of any operator-
    side or sealed file (manifest, circuits, both maps -- dump and canonical form --, secrets, seed) in a public or
    analyst file; (2) VARIATION TEST: the public part is derived again with the same IDs / seed / salts but other
    assignments (3 random target permutations and the swapped KAT assignment) and again with the same assignment but
    fresh salts: a public leaf (JSON path or text line) that changes with the assignment but NOT with the salts is a
    deterministic unkeyed function of sigma -> REFUSED.
Registered derivation rule: REBLIND_V4X_RULE.json (pinned; rule format r6-reblind-v4x-rule/2).  Fresh IDs for target /
kat / kf from the OS CSPRNG (disjoint from every exposed ID); sigma = uniformly random bijection keys -> new target IDs
(secrets.SystemRandom().shuffle over the keys against the sorted IDs); KAT keys shuffled the same way over the sorted
KAT IDs; a fresh Job B order seed (pub_order_v41.new_seed) and its commitment; derived registration = frozen one with
only IDs, ID-derived hashes, the order commitment and one 'reblinding' block changed (prove it with derive_check.py).
The source sealed map (old ID -> key, exposed by the auto-pushed repository) is read ONLY through the pinned w10
referee.load_sealed; no output to stdout and no public file pairs an ID with a key; sealed files are mode 0600 in 0700
directories.  Nothing here contacts IBM, needs credentials or imports qiskit.  Standard library + the pinned
stdlib-only modules.
"""
from __future__ import annotations
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(_os.path.dirname(
        _os.path.abspath(__file__))), "guide", "ref", "verified_run.py"), _os.path.abspath(__file__)]
              + _sys.argv[1:])

import argparse
import copy
import datetime
import hashlib
import importlib.util
import json
import os
import random
import re
import secrets
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = "r6-reblind-v4x/2"
RULE_DEFAULT = os.path.join(HERE, "REBLIND_V4X_RULE.json")
INSTANCE_FORMAT = "r6-reblind-v4x-instance/2"
ROLES_RB = ("target", "kat", "kf")
ALPHABET, ID_LEN = "ABCDEFGHJKLMNPQRSTUVWXYZ", 8
HEX64 = re.compile(r"\b[0-9a-f]{64}\b")
FILE_ID = re.compile(r"(?m)^// file id: (?P<id>[A-Za-z0-9]+)$")


def find_r6(start):
    p = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(p, "w11_campaign_v4", "campaign_v4.json")) and os.path.isdir(os.path.join(p, "w10_tools")):
            return p
        q = os.path.dirname(p)
        if q == p:
            raise SystemExit("research/r6_m4_redesign not found")
        p = q


R6 = find_r6(HERE)
REPO = os.path.abspath(os.path.join(R6, "..", ".."))


class ReblindError(SystemExit):
    pass


def sha_b(b):
    return hashlib.sha256(b).hexdigest()


def sha_f(p):
    with open(p, "rb") as fh:
        return sha_b(fh.read())


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def dump_bytes(obj):
    return (json.dumps(obj, indent=1, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def read_json(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), sha_b(raw)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_verified(path, sha, name):
    with open(path, "rb") as fh:
        raw = fh.read()
    if sha_b(raw) != sha:
        raise ReblindError(f"REFUSED: {os.path.basename(path)} differs from its registration pin")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def git_root(path):
    p = os.path.realpath(path)
    while True:
        if os.path.exists(os.path.join(p, ".git")):
            return p
        q = os.path.dirname(p)
        if q == p:
            return None
        p = q


def outside_git(path):
    a = os.path.realpath(path)
    probe = a if os.path.exists(a) else os.path.dirname(a)
    if a == os.path.realpath(REPO) or a.startswith(os.path.realpath(REPO) + os.sep):
        return f"{path} is inside the research repository"
    g = git_root(probe)
    if g is not None:
        return f"{path} is inside a git work tree ({g})"
    return None


def harvest_ids(obj, pat, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            harvest_ids(k, pat, out)
            harvest_ids(v, pat, out)
    elif isinstance(obj, list):
        for v in obj:
            harvest_ids(v, pat, out)
    elif isinstance(obj, str):
        out.update(pat.findall(obj))
    return out


def pin_key_with(c, sha):
    k = sorted(x for x, v in c["pins"].items() if v == sha)
    if not k:
        raise ReblindError(f"REFUSED: the registration pins no file with sha256 {sha[:16]}...")
    return k[0]


def write_new(path, data, mode):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.chmod(path, mode)


def norm_circuit(text):
    """Circuit text without its '// file id:' line (the only line a re-blinded circuit changes)."""
    return FILE_ID.sub("", text)


def commit(tag, salt, payload):
    return sha_b(tag.encode() + salt + payload)


# ============================================================================================ inputs
def load_inputs(reg_path, reg_sha, rule_path):
    """Everything the derivation reads (registration, pinned modules, base view / allow-list / manifest, exposed
    sealed map through the pinned referee, exposed IDs).  No draw happens here."""
    rule, rule_sha = read_json(rule_path)
    F, fsha = read_json(reg_path)
    if fsha != reg_sha:
        raise ReblindError("REFUSED: registration sha256 differs from the value given")
    for blk in ("kf_g", "job_b_pub_order", "calibration_prejob"):
        if not (F.get(blk) or {}).get("enabled"):
            raise ReblindError(f"REFUSED: not a v4.x registration (no enabled {blk})")
    if F.get("reblinding"):
        raise ReblindError("REFUSED: the registration is already a re-blinded instance")
    rd = F.get("reblind_derivation")                       # w14 PART integrate fix F2: registered rule and tool only
    if rd:
        if rule_sha != rd.get("rule_sha256"):
            raise ReblindError("REFUSED: the derivation rule file differs from the rule registered in reblind_derivation")
        if sha_f(os.path.abspath(__file__)) != rd.get("tool_sha256"):
            raise ReblindError("REFUSED: this re-blind tool differs from the tool registered in reblind_derivation")
    if rule.get("format") != "r6-reblind-v4x-rule/2":
        raise ReblindError("REFUSED: derivation rule format is not r6-reblind-v4x-rule/2 (v1 published an unsalted "
                           "operator-manifest hash)")
    pins = F["pins"]
    RF = load_verified(os.path.join(R6, "w10_tools/referee/referee.py"), pins["w10_tools/referee/referee.py"], "rb_referee")
    po = F["job_b_pub_order"]
    PO = load_verified(os.path.join(R6, po["module_file"]), po["module_sha256"], "rb_pub_order")
    view, _ = read_json(os.path.join(R6, pin_key_with(F, F["analyst"]["analyst_view_sha256"])))
    allow, _ = read_json(os.path.join(R6, pin_key_with(F, F["analyst"]["allowlist_sha256"])))
    man_rel = "w8_hdirect/qasm/manifest.json"
    man, msha = read_json(os.path.join(R6, man_rel))
    if msha != pins[man_rel]:
        raise ReblindError("REFUSED: operator manifest differs from its pin")
    src = rule["inputs"]["source_sealed_map"]
    sp = os.path.join(R6, src["file"])
    if sha_f(sp) != src["sha256"]:
        raise ReblindError("REFUSED: the source sealed map differs from the rule's sha256")
    old = RF.load_sealed(sp)                                              # referee code reads the (exposed) map
    by_role = {r: [] for r in ROLES_RB}
    for j in F["jobs"]:
        for p in j["pubs"]:
            if p["role"] in ROLES_RB and p["id"] not in by_role[p["role"]]:
                by_role[p["role"]].append(p["id"])
    key_of = {}
    for r in ROLES_RB:
        for cid in by_role[r]:
            if cid not in old or old[cid].get("role") not in (None, r):
                raise ReblindError("REFUSED: the source sealed map does not cover the registered IDs with their roles")
            key_of[cid] = old[cid]["key"]
    tkeys = sorted(key_of[c] for c in by_role["target"])
    if tkeys != list(range(1, len(tkeys) + 1)):
        raise ReblindError("REFUSED: target keys are not 1..n")
    if sorted(key_of[c] for c in by_role["kat"]) != sorted(F["kat_key_set"]):
        raise ReblindError("REFUSED: KAT keys differ from kat_key_set")
    if len(by_role["kf"]) != 1 or key_of[by_role["kf"][0]] is not None:
        raise ReblindError("REFUSED: exactly one key-free KF circuit expected")
    pat = re.compile(r"\b[A-Z0-9]{6,8}\b")
    exposed = set(by_role["target"] + by_role["kat"] + by_role["kf"])
    for rel in [x for x in rule["inputs"]["exposed_id_sources"] if x != "the registration"]:
        p = os.path.join(R6, rel)
        if os.path.exists(p):
            harvest_ids(read_json(p)[0], pat, exposed)
    harvest_ids(F, pat, exposed)
    mfiles = {c["id"]: c for c in man["circuits"]}
    old_text = {}
    for r in ROLES_RB:
        for oid in by_role[r]:
            row = mfiles[oid]
            txt = open(os.path.join(R6, "w8_hdirect", row["file"]), encoding="utf-8").read()
            if sha_b(txt.encode()) != row["sha256"]:
                raise ReblindError("REFUSED: a delivered circuit differs from the operator manifest")
            if FILE_ID.findall(txt) != [oid]:
                raise ReblindError("REFUSED: a delivered circuit lacks exactly one '// file id:' line")
            old_text[oid] = txt
    return dict(rule=rule, rule_sha=rule_sha, F=F, fsha=fsha, reg_path=reg_path, rule_path=rule_path, RF=RF, PO=PO,
                view=view, allow=allow, man=man, by_role=by_role, key_of=key_of, tkeys=tkeys, exposed=exposed,
                old_text=old_text, old_by_rolekey={(r, key_of[c]): c for r in ROLES_RB for c in by_role[r]})


# ============================================================================================ draws (OS CSPRNG)
def draw(inp):
    by_role = inp["by_role"]
    n_new = sum(len(v) for v in by_role.values())
    new_ids = set()
    while len(new_ids) < n_new:
        x = "".join(secrets.choice(ALPHABET) for _ in range(ID_LEN))
        if x not in inp["exposed"]:
            new_ids.add(x)
    pool = sorted(new_ids)
    secrets.SystemRandom().shuffle(pool)                                   # random split of the drawn IDs over roles
    new, i = {}, 0
    for r in ROLES_RB:
        new[r] = sorted(pool[i:i + len(by_role[r])])
        i += len(by_role[r])
    sysrand = secrets.SystemRandom()
    keys_t = list(inp["tkeys"])
    sysrand.shuffle(keys_t)                                                # sigma: uniform bijection
    keys_k = sorted(inp["F"]["kat_key_set"])
    sysrand.shuffle(keys_k)                                                # KAT assignment: independent draw
    return dict(new=new, keys_t=keys_t, keys_k=keys_k, seed=inp["PO"].new_seed(),
                salts=dict(sigma=secrets.token_bytes(32), psi=secrets.token_bytes(32), om=secrets.token_bytes(32)),
                created_utc=utc())


# ============================================================================================ derivation (pure)
def derive(inp, dr):
    """Every output file (bytes) of one instance as a pure function of the inputs and the draws."""
    F, rule, PO = inp["F"], inp["rule"], inp["PO"]
    new = dr["new"]
    cs = rule["commitment_scheme"]
    assign = {}
    for nid, k in zip(new["target"], dr["keys_t"]):
        assign[nid] = ("target", k)
    for nid, k in zip(new["kat"], dr["keys_k"]):
        assign[nid] = ("kat", k)
    assign[new["kf"][0]] = ("kf", None)
    circuits, man_rows = {}, []
    for nid in sorted(assign):
        r, k = assign[nid]
        oid = inp["old_by_rolekey"][(r, k)]
        nt = FILE_ID.sub(f"// file id: {nid}", inp["old_text"][oid])
        circuits[nid] = nt
        man_rows.append(dict(id=nid, file=f"circuits/{nid}.qasm", sha256=sha_b(nt.encode()), role=r))
    opman = {k: v for k, v in inp["man"].items() if k != "circuits"}
    opman.update(note="OPERATOR manifest of a re-blinded instance (reblind_v4x v2; per-ID circuit hashes: operator "
                      "side only, never published before the final verdict; its public trace is the SALTED "
                      "operator_manifest_commitment_sha256)", circuits=man_rows)
    opman_b = dump_bytes(opman)
    sigma_map = dict(format="r6-reblind-v4x-sigma/1", seal="SIGMA (target assignment; opened only by the final "
                     "verdict)", circuits={nid: dict(role=r, key=k) for nid, (r, k) in sorted(assign.items())
                                           if r == "target"})
    psi_map = dict(format="r6-reblind-v4x-psi/1", seal="PSI (KAT keys + key-free KF; read by gate / validity / audit)",
                   circuits={nid: dict(role=r, key=k) for nid, (r, k) in sorted(assign.items()) if r != "target"})
    sigma_b, psi_b = dump_bytes(sigma_map), dump_bytes(psi_map)
    com_sigma = commit(cs["tags"]["sigma"], dr["salts"]["sigma"], canonical(sigma_map))
    com_psi = commit(cs["tags"]["psi"], dr["salts"]["psi"], canonical(psi_map))
    com_om = commit(cs["tags"]["operator_manifest"], dr["salts"]["om"], opman_b)
    D = copy.deepcopy(F)
    for j in D["jobs"]:
        for r in ROLES_RB:
            pos = [ix for ix, p in enumerate(j["pubs"]) if p["role"] == r]
            if len(pos) != len(new[r]) and pos:
                raise ReblindError("REFUSED: a job lists a different number of PUBs of one role than the registration")
            for ix, nid in zip(pos, new[r]):
                j["pubs"][ix]["id"] = nid
    po = F["job_b_pub_order"]
    b_ids = [p["id"] for j in D["jobs"] if j["name"] == po["job"] for p in j["pubs"]]
    com_order = PO.commitment(dr["seed"], b_ids)
    v2 = copy.deepcopy(inp["view"])
    v2["target_ids"], v2["kat_ids"], v2["kf_id"] = new["target"], new["kat"], new["kf"][0]
    view_b = dump_bytes(v2)
    al2 = copy.deepcopy(inp["allow"])
    for m in al2["fixed_members"]:
        if m["file"] == "analyst_view.json":
            m["sha256"] = sha_b(view_b)
            m["source"] = "INSTANCE:public/analyst_view.json"
    allow_b = dump_bytes(al2)
    D["analyst"]["analyst_view_sha256"] = sha_b(view_b)
    D["analyst"]["allowlist_sha256"] = sha_b(allow_b)
    D["job_b_pub_order"]["registered_ids_sha256"] = PO.ids_digest(b_ids)
    D["job_b_pub_order"]["commitment_sha256"] = com_order
    rule_file = os.path.relpath(inp["rule_path"], R6) if inp["rule_path"].startswith(R6) else \
        os.path.basename(inp["rule_path"])
    D["reblinding"] = dict(
        format=TOOL, derived_from_sha256=inp["fsha"], rule_file=rule_file, rule_sha256=inp["rule_sha"],
        tool_sha256=sha_f(os.path.abspath(__file__)), created_utc=dr["created_utc"],
        analyst_view_sha256=sha_b(view_b), allowlist_sha256=sha_b(allow_b), commitment_scheme=cs,
        sigma_commitment_sha256=com_sigma, psi_commitment_sha256=com_psi,
        operator_manifest_commitment_sha256=com_om, job_b_pub_order_commitment_sha256=com_order,
        n_reblinded={r: len(new[r]) for r in ROLES_RB},
        seals=dict(psi="referee_psi/: KAT keys, key-free KF, Job B order seed (S0); read by gate, Job B validity and "
                       "the audits before any data",
                   sigma="referee_sigma/: target assignment sigma; opened only by the referee's final verdict after "
                         "decode_B commitments are public and dupblock_B.json is written by final before opening "
                         "SIGMA (then published with outcome.json), and only when Job B passed C1/F13 and PSI-phase "
                         "validity",
                   operator="operator/: circuits, operator manifest and its commitment salt (operator side; never "
                            "published before the final verdict)"),
        statement="derived instance of the frozen registration (REBLIND_V4X_RULE.json v2): only IDs, ID-derived "
                  "hashes, the Job B order commitment and this block differ (derive_check.py); sigma is a uniformly "
                  "random bijection drawn with the OS CSPRNG; every public value that depends on sigma is a commitment "
                  "salted with a sealed 32-byte secret; the sealed material is outside the repository")
    D_b = dump_bytes(D)
    com_txt = (f"derived registration sha256 {sha_b(D_b)}\nderived from {inp['fsha']}\n"
               f"sigma commitment {com_sigma}\npsi commitment {com_psi}\n"
               f"operator manifest commitment {com_om}\njob B order commitment {com_order}\n"
               f"rule sha256 {inp['rule_sha']}\ncreated {dr['created_utc']}\n").encode()
    seed_b = dump_bytes({"side": "REFEREE PSI seal (sealed)", "pub_order": {"seed": dr["seed"],
                                                                          "commitment_sha256": com_order}})
    return dict(
        assign=assign, man_rows=man_rows,
        public={"public/campaign_reblinded.json": D_b, "public/analyst_view.json": view_b,
                "public/analyst_allowlist.json": allow_b, "public/COMMITMENTS.txt": com_txt},
        operator={"operator/manifest.json": opman_b,
                  "operator/manifest_secret.json": dump_bytes(dict(side="OPERATOR (sealed)",
                                                                   tag=cs["tags"]["operator_manifest"],
                                                                   salt_hex=dr["salts"]["om"].hex())),
                  **{f"operator/circuits/{nid}.qasm": t.encode() for nid, t in circuits.items()}},
        psi={"referee_psi/psi_map.json": psi_b,
             "referee_psi/psi_secret.json": dump_bytes(dict(side="REFEREE PSI seal (sealed)", tag=cs["tags"]["psi"],
                                                            salt_hex=dr["salts"]["psi"].hex())),
             "referee_psi/pub_order_seed.json": seed_b},
        sigma={"referee_sigma/sigma_map.json": sigma_b,
               "referee_sigma/sigma_secret.json": dump_bytes(dict(side="REFEREE SIGMA seal (sealed; open only in "
                                                                  "the final verdict)", tag=cs["tags"]["sigma"],
                                                                  salt_hex=dr["salts"]["sigma"].hex()))},
        D=D, D_b=D_b, coms=dict(sigma=com_sigma, psi=com_psi, om=com_om, order=com_order), b_ids=b_ids)


# ============================================================================================ leak scan
def leaves(path, b):
    """Leaf values of a public file: JSON leaves by path, text files by line."""
    if path.endswith(".json"):
        out = {}

        def walk(o, p):
            if isinstance(o, dict):
                for k, v in o.items():
                    walk(v, p + (str(k),))
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    walk(v, p + (i,))
            else:
                out[(path,) + p] = json.dumps(o, sort_keys=True)
        walk(json.loads(b.decode("utf-8")), ())
        return out
    return {(path, i): line for i, line in enumerate(b.decode("utf-8").splitlines())}


def public_leaves(out):
    lv = {}
    for p, b in out["public"].items():
        lv.update(leaves(p, b))
    return lv


def forbidden_digests(inp, out):
    """Plain sha256 of every operator-side / sealed byte string and of the canonical form of every map: none of them
    may appear in a public or analyst file."""
    bad = {}
    for grp in ("operator", "psi", "sigma"):
        for p, b in out[grp].items():
            bad[sha_b(b)] = f"sha256 of {p}"
            if p.endswith(".json"):
                bad[sha_b(canonical(json.loads(b.decode("utf-8"))))] = f"sha256 of canonical {p}"
    for r in out["man_rows"]:
        bad[r["sha256"]] = "per-ID circuit sha256"
    full = dict(format="r6-reblind-v4x-sealed/1", circuits={nid: dict(role=r, key=k)
                                                            for nid, (r, k) in sorted(out["assign"].items())})
    for b in (dump_bytes(full), canonical(full)):
        bad[sha_b(b)] = "sha256 of the joint map (v1 sealed_map format)"
    return bad


def leak_scan(inp, dr, out, n_variants=3):
    """Returns the list of findings (empty = clean)."""
    findings = []
    text = "".join(b.decode("utf-8") for b in out["public"].values())
    for r in ROLES_RB:
        for x in inp["by_role"][r]:
            if x in text:
                findings.append(f"exposed ID {x[:2]}.. in a public file")
    bad = forbidden_digests(inp, out)
    for h in set(HEX64.findall(text)):
        if h in bad:
            findings.append(f"public file carries the {bad[h]}")
    for j in out["D"]["jobs"]:
        for r in ROLES_RB:
            ids_r = [p["id"] for p in j["pubs"] if p["role"] == r]
            if ids_r != sorted(ids_r):
                findings.append(f"unsorted {r} block")
            for p in j["pubs"]:
                if set(p) - {"id", "role", "shots"}:
                    findings.append("extra PUB field")
    base = public_leaves(out)
    rs = random.Random(secrets.randbits(64))                # variants only probe the derivation (never written)
    salted = dict(dr, salts={k: secrets.token_bytes(32) for k in dr["salts"]})
    salt_dep = {k for k, v in public_leaves(derive(inp, salted)).items() if base.get(k) != v}
    variants = []
    for _ in range(n_variants):
        kt = list(dr["keys_t"])
        while kt == dr["keys_t"]:
            rs.shuffle(kt)
        variants.append(dict(dr, keys_t=kt))
    variants.append(dict(dr, keys_k=list(reversed(dr["keys_k"]))))
    unkeyed = set()
    for v in variants:
        lv = public_leaves(derive(inp, v))
        if set(lv) != set(base):
            findings.append("public structure depends on the assignment")
        for k in set(lv) | set(base):
            if lv.get(k) != base.get(k) and k not in salt_dep:
                unkeyed.add(k)
    for k in sorted(unkeyed, key=str):
        findings.append("public leaf depends on the assignment without a salt: " + "/".join(map(str, k))[:160])
    return findings, dict(n_public_leaves=len(base), n_salt_dependent=len(salt_dep), n_variants=len(variants),
                          n_unkeyed_sigma_dependent=len(unkeyed), n_forbidden_digests=len(bad))


# ============================================================================================ prepare
def prepare(a):
    out_dir = os.path.abspath(os.path.expanduser(a.out))
    why = outside_git(out_dir)
    if why:
        raise ReblindError("REFUSED: " + why + " (the instance holds the sealed maps: keep it outside every git tree)")
    if os.path.exists(out_dir) and os.listdir(out_dir):
        raise ReblindError(f"REFUSED: {out_dir} exists and is not empty")
    inp = load_inputs(os.path.abspath(os.path.expanduser(a.registration)), a.registration_sha256.strip().lower(),
                      a.rule)
    dr = draw(inp)
    out = derive(inp, dr)
    findings, scan = leak_scan(inp, dr, out)
    if findings:
        raise ReblindError(f"REFUSED: the public part would carry linkage ({len(findings)} finding(s); nothing "
                           f"written): " + "; ".join(findings[:3]))
    os.makedirs(out_dir, exist_ok=True)
    os.chmod(out_dir, 0o700)
    for d in ("referee_psi", "referee_sigma", "operator", "operator/circuits", "public"):
        os.makedirs(os.path.join(out_dir, d), exist_ok=True)
        os.chmod(os.path.join(out_dir, d), 0o700 if d != "public" else 0o755)
    for grp in ("sigma", "psi", "operator"):                               # sealed first
        for p, b in out[grp].items():
            write_new(os.path.join(out_dir, p), b, 0o600)
    for p, b in out["public"].items():
        write_new(os.path.join(out_dir, p), b, 0o644)
    D_b = out["D_b"]
    inst = dict(format=INSTANCE_FORMAT, tool=TOOL, base_registration=dict(
        file=inp["reg_path"] if not inp["reg_path"].startswith(R6) else os.path.relpath(inp["reg_path"], R6),
        sha256=inp["fsha"]),
        derived_registration="public/campaign_reblinded.json", derived_sha256=sha_b(D_b),
        public=dict(analyst_view="public/analyst_view.json", allowlist="public/analyst_allowlist.json",
                    commitments="public/COMMITMENTS.txt"),
        operator=dict(manifest="operator/manifest.json", base="operator", secret="operator/manifest_secret.json"),
        psi=dict(map="referee_psi/psi_map.json", secret="referee_psi/psi_secret.json",
                 seed="referee_psi/pub_order_seed.json"),
        sigma=dict(map="referee_sigma/sigma_map.json", secret="referee_sigma/sigma_secret.json"),
        leak_scan=scan)
    write_new(os.path.join(out_dir, "INSTANCE.json"), dump_bytes(inst), 0o644)
    print(json.dumps(dict(instance=out_dir, derived_registration_sha256=sha_b(D_b), derived_from=inp["fsha"],
                          n_reblinded={r: len(dr["new"][r]) for r in ROLES_RB}, commitments=out["coms"],
                          leak_scan=scan,
                          next="publish public/campaign_reblinded.json, analyst_view.json, analyst_allowlist.json and "
                               "COMMITMENTS.txt; run derive_check.py --mode public, then --mode psi --mode operator "
                               "(never --mode sigma before the final verdict); then s0_preflight.py --instance with "
                               "the derived sha256 read back from the public copy"), indent=1))
    return 0


def verify_public(a):
    out = os.path.abspath(os.path.expanduser(a.out))
    inst, _ = read_json(os.path.join(out, "INSTANCE.json"))
    D, dsha = read_json(os.path.join(out, inst["derived_registration"]))
    ok = dsha == inst["derived_sha256"] and D["reblinding"]["analyst_view_sha256"] == sha_f(
        os.path.join(out, inst["public"]["analyst_view"])) and D["reblinding"]["allowlist_sha256"] == sha_f(
        os.path.join(out, inst["public"]["allowlist"]))
    print(json.dumps(dict(public_consistent=ok, derived_sha256=dsha), indent=1))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--registration", required=True)
    p.add_argument("--registration-sha256", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--rule", default=RULE_DEFAULT)
    q = sub.add_parser("verify-public")
    q.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    return prepare(a) if a.cmd == "prepare" else verify_public(a)


if __name__ == "__main__":
    sys.exit(main())
