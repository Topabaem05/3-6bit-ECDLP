#!/usr/bin/env python3
"""reblind.py -- submission-time RE-BLINDING of the R6 campaign v4 circuit IDs (w12_hw_package/secrets).

Why: tools/autosync.sh pushes every file of the repository, including w8_hdirect/referee_sealed/ and the QASM bundle.
Every circuit ID registered so far is therefore EXPOSED (ID -> key is public).  This tool runs on the user's machine
right before submission and:

  1. checks every input against the frozen registration (campaign v4 rev 1, sha256 6763d569...): registration file,
     analyst view, allow-list, QASM manifest (pinned), each QASM file (manifest sha256), CAL circuits (pins), and the
     old referee map (sha256 in reblind_config.json);
  2. draws FRESH random IDs with the OS CSPRNG (secrets.choice; letters only, default 8 of 24 letters) for every
     circuit of the roles in reblind_roles (target, kat, kf: 13 files for rev 1), disjoint from every exposed ID;
  3. writes the renamed circuit files (only the "// file id:" comment line changes), an operator manifest, the new
     referee map (new ID -> role, key, registered ID, hashes) and the commitment secret (salt) ONLY into a sealed run
     directory under a sealed root that carries a .gitignore containing '*' (written and checked BEFORE any secret);
  4. writes the PUBLIC files (analyst_view.json, the derived registration = rev 1 with only the IDs substituted and
     re-sorted, the derived allow-list, public_manifest.json, COMMITMENT.txt) after checking that they carry no
     linkage: no old ID, no per-ID hash, IDs sorted inside every role block, PUB fields only id/role/shots, and
     (if numpy is available) zero findings of the pinned leak scanner over the union of the new and old sealed maps;
  5. computes the commitment C = sha256(TAG || salt || canonical_json(sealed_map)), salt = 32 CSPRNG bytes, TAG =
     b"r6-hw-reblind-commit/1\\n".  C is published (public manifest, derived registration, COMMITMENT.txt) before the
     run and opened after the analyst decode commitments are published (subcommands open / verify-opening).

Subcommands
  prepare         --blinding {analyst-blinded,unblinded-single-person} [--run-label L] [--sealed-root D]
                  [--public-root D] [--git-check require|warn|off] [--leakscan auto|require|off]
  verify-public   --public-dir D        analyst-safe re-check of a public directory (reads no sealed file)
  open            --sealed-run-dir D --out FILE --confirm-unblind     write the opening (salt + sealed map)
  verify-opening  --public-dir D --opening FILE [--deep]               anyone: check the opening against C

w13 fixes (research/r6_m4_redesign/w13_campaign_v4_1/package, PART fixes; check RESULTS 3-2, 3-3):
  * prepare queries git BEFORE writing anything and refuses a sealed root that holds tracked files; every .gitignore
    it writes is removed again if the prepare is refused (no leftover '*' file in an existing directory);
  * with --git-check require, prepare refuses when the PUBLIC directory is ignored by git (the commitment would never
    be pushed); with warn it reports warning_public.

Rules kept here: no output to stdout pairs an ID with a key or with a registered ID; sealed files are mode 0600 in
0700 directories; nothing contacts IBM, needs credentials or imports qiskit; git is only queried read-only
(check-ignore, ls-files) when --git-check is not off.  Standard library only (the optional leak scan needs numpy).
"""
from __future__ import annotations

import argparse
import copy
import datetime as _dt
import hashlib
import importlib.util
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time

TOOL_VERSION = "r6-hw-reblind/1"
FORMAT_SEALED = "r6-hw-reblind-sealed/1"
FORMAT_PUBLIC = "r6-hw-reblind-public/1"
FORMAT_OPENING = "r6-hw-reblind-opening/1"
FORMAT_OPMAN = "r6-hw-reblind-operator-manifest/1"
FORMAT_SECRET = "r6-hw-reblind-commitment-secret/1"
COMMIT_TAG = b"r6-hw-reblind-commit/1\n"
SALT_BYTES = 32
def _find_r6(start):
    """research/r6_m4_redesign = the nearest ancestor holding w11_campaign_v4/campaign_v4.json and w10_tools/
    (w13 package layout: three levels above a part; the old w12 layout: two).  Added in w13 PART fixes."""
    p = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(p, "w11_campaign_v4", "campaign_v4.json")) and \
                os.path.isdir(os.path.join(p, "w10_tools")):
            return p
        q = os.path.dirname(p)
        if q == p:
            raise RuntimeError(f"research/r6_m4_redesign not found above {start}")
        p = q


HERE = os.path.dirname(os.path.abspath(__file__))
R6_DEFAULT = _find_r6(HERE)
CONFIG_DEFAULT = os.path.join(HERE, "reblind_config.json")
LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
HEX64_RE = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
QASM_RE = re.compile(r"(?m)^\s*OPENQASM\s+[23]")
BLINDING = {
    "analyst-blinded": "pre-registered, analyst-blinded (the analyst is a different person without access to the "
                       "sealed directory, the circuits or the IBM account)",
    "unblinded-single-person": "pre-registered, unblinded (operator = analyst = referee are the same person)",
}
GITIGNORE_BODY = "*\n"


class ReblindError(RuntimeError):
    pass


# ============================================================================================ hashing / json
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def canonical(obj):
    """Canonical JSON bytes of the commitment payload (ASCII, sorted keys, no spaces, no NaN)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def commitment_of(sealed_map, salt):
    if not isinstance(salt, (bytes, bytearray)) or len(salt) != SALT_BYTES:
        raise ReblindError("salt must be exactly 32 bytes")
    return sha256_bytes(COMMIT_TAG + bytes(salt) + canonical(sealed_map))


def read_json(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), sha256_bytes(raw), raw


def dump_bytes(obj):
    return (json.dumps(obj, indent=1, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def get_path(obj, dotted):
    cur = obj
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            raise ReblindError(f"field {dotted!r} not found")
        cur = cur[part]
    return cur


def utc_now():
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_config(path=None):
    path = path or CONFIG_DEFAULT
    cfg, csha, _ = read_json(path)
    if cfg.get("format") != "r6-hw-reblind-config/1":
        raise ReblindError("unknown config format")
    return cfg, csha, os.path.abspath(path)


# ============================================================================================ ID helpers
def harvest_ids(obj, out=None):
    """Collect circuit-ID-like strings from a JSON object: values of "id" / "*_id" fields, members of "*_ids" lists,
    and keys of "circuits" dicts.  Used for the exposed-ID set (old IDs) and for structural checks."""
    out = set() if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            ks = str(k)
            if (ks == "id" or ks.endswith("_id")) and isinstance(v, str):
                out.add(v)
            elif (ks.endswith("_ids") or ks == "ids") and isinstance(v, list):
                out.update(x for x in v if isinstance(x, str))
            if ks == "circuits" and isinstance(v, dict):
                out.update(str(x) for x in v)
            harvest_ids(v, out)
    elif isinstance(obj, list):
        for x in obj:
            harvest_ids(x, out)
    return out


def draw_ids(n, scheme, forbidden):
    alphabet = scheme["alphabet"]
    length = int(scheme["length"])
    prefix = scheme.get("prefix", "")
    if len(set(alphabet)) != len(alphabet) or len(alphabet) < 16 or length < 6:
        raise ReblindError("ID scheme too weak (need >= 16 distinct symbols and length >= 6)")
    if not re.fullmatch(r"[A-Za-z0-9]*", prefix + alphabet):
        raise ReblindError("ID alphabet / prefix must be alphanumeric")
    out = []
    tries = 0
    while len(out) < n:
        tries += 1
        if tries > 1000 * n + 1000:
            raise ReblindError("could not draw distinct fresh IDs")
        s = prefix + "".join(secrets.choice(alphabet) for _ in range(length))
        if s in forbidden or s in out:
            continue
        out.append(s)
    secrets.SystemRandom().shuffle(out)
    return out


def id_matches_scheme(s, scheme):
    prefix = scheme.get("prefix", "")
    body = s[len(prefix):] if s.startswith(prefix) else None
    return body is not None and len(body) == int(scheme["length"]) and all(ch in scheme["alphabet"] for ch in body)


def substitute(obj, mapping):
    """Deep copy of obj with every string equal to an old ID replaced by its new ID.  Dicts keyed by IDs get their
    keys replaced and re-sorted; lists of ID strings are sorted; lists of PUB dicts are sorted by ID inside every
    maximal block of consecutive PUBs with the same role (block structure and roles are kept)."""
    if isinstance(obj, str):
        return mapping.get(obj, obj)
    if isinstance(obj, dict):
        keyed = any(str(k) in mapping for k in obj)
        items = [(mapping.get(str(k), k), substitute(v, mapping)) for k, v in obj.items()]
        if keyed:
            items.sort(key=lambda kv: str(kv[0]))
        return dict(items)
    if isinstance(obj, list):
        new = [substitute(x, mapping) for x in obj]
        if new and all(isinstance(x, str) for x in new) and any(x in mapping for x in obj):
            return sorted(new)
        if new and all(isinstance(x, dict) and "id" in x and "role" in x for x in new) and \
                any(x.get("id") in mapping for x in obj):
            out, i = [], 0
            while i < len(new):
                j = i
                while j < len(new) and new[j]["role"] == new[i]["role"]:
                    j += 1
                block = new[i:j]
                if any(obj[k]["id"] in mapping for k in range(i, j)):
                    block = sorted(block, key=lambda p: p["id"])
                out.extend(block)
                i = j
            return out
        return new
    return copy.deepcopy(obj)


def normalize(obj, id_role):
    """Replace every ID string (and ID dict key) by '<ID:role>' so that a base file and its re-blinded derivative
    compare equal iff they differ only in which fresh ID sits where inside a role."""
    if isinstance(obj, str):
        return f"<ID:{id_role[obj]}>" if obj in id_role else obj
    if isinstance(obj, dict):
        return {(f"<ID:{id_role[str(k)]}>" if str(k) in id_role else k): normalize(v, id_role) for k, v in obj.items()}
    if isinstance(obj, list):
        return [normalize(x, id_role) for x in obj]
    return obj


def occurrence_profile(obj, ids):
    cnt = {}

    def walk(o):
        if isinstance(o, str):
            if o in ids:
                cnt[o] = cnt.get(o, 0) + 1
        elif isinstance(o, dict):
            for k, v in o.items():
                if str(k) in ids:
                    cnt[str(k)] = cnt.get(str(k), 0) + 1
                walk(v)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(obj)
    return cnt


def pub_lists(obj):
    """All lists of PUB dicts ({id, role, ...}) anywhere in obj."""
    out = []
    if isinstance(obj, dict):
        for v in obj.values():
            out.extend(pub_lists(v))
    elif isinstance(obj, list):
        if obj and all(isinstance(x, dict) and "id" in x and "role" in x for x in obj):
            out.append(obj)
        for x in obj:
            out.extend(pub_lists(x))
    return out


def id_sequences(obj):
    """Every list of strings and the per-role-block ID sequences of every PUB list (for the sortedness check)."""
    seqs = []
    if isinstance(obj, dict):
        for v in obj.values():
            seqs.extend(id_sequences(v))
    elif isinstance(obj, list):
        if obj and all(isinstance(x, str) for x in obj):
            seqs.append(list(obj))
        elif obj and all(isinstance(x, dict) and "id" in x and "role" in x for x in obj):
            i = 0
            while i < len(obj):
                j = i
                while j < len(obj) and obj[j]["role"] == obj[i]["role"]:
                    j += 1
                seqs.append([p["id"] for p in obj[i:j]])
                i = j
        for x in obj:
            seqs.extend(id_sequences(x))
    return seqs


# ============================================================================================ inputs
def load_inputs(cfg, r6_dir):
    """Read and verify every input against the registration.  Returns a dict (sealed material inside: keep it in
    memory only)."""
    def p(rel):
        return os.path.join(r6_dir, rel)
    reg, reg_sha, _ = read_json(p(cfg["base_registration"]["file"]))
    if reg_sha != cfg["base_registration"]["sha256"]:
        raise ReblindError(f"base registration sha256 {reg_sha} != configured {cfg['base_registration']['sha256']}")
    pins = reg.get("pins", {})
    roles_rb = set(cfg["reblind_roles"])
    roles_pub = set(cfg["public_roles"])
    pubs = [(j["name"], pb) for j in reg["jobs"] for pb in j["pubs"]]
    reg_role = {}
    for jn, pb in pubs:
        extra = set(pb) - set(cfg["allowed_pub_fields"])
        if extra:
            raise ReblindError(f"PUB of job {jn} has fields {sorted(extra)} outside allowed_pub_fields (per-PUB "
                               f"fields may link IDs; list them in the config only if they are ID-independent)")
        if pb["role"] not in roles_rb | roles_pub:
            raise ReblindError(f"role {pb['role']!r} is neither re-blinded nor public in the config")
        if reg_role.setdefault(pb["id"], pb["role"]) != pb["role"]:
            raise ReblindError("an ID has two roles in the registration")
    rb_ids = sorted(i for i, r in reg_role.items() if r in roles_rb)
    pub_ids = sorted(i for i, r in reg_role.items() if r in roles_pub)

    view, view_sha, _ = read_json(p(cfg["base_analyst_view"]["file"]))
    if view_sha != get_path(reg, cfg["base_analyst_view"]["sha256_from_registration"]):
        raise ReblindError("base analyst view sha256 is not the one pinned in the registration")
    if pins.get(cfg["base_analyst_view"]["pin_key"]) not in (None, view_sha):
        raise ReblindError("base analyst view sha256 differs from its pin")
    view_ids = harvest_ids(view)
    if set(rb_ids) | set(pub_ids) != view_ids:
        raise ReblindError("analyst view IDs differ from the registration PUB IDs")

    allow, allow_sha, _ = read_json(p(cfg["base_allowlist"]["file"]))
    if allow_sha != get_path(reg, cfg["base_allowlist"]["sha256_from_registration"]):
        raise ReblindError("base allow-list sha256 is not the one pinned in the registration")

    sm = cfg["source_manifest"]
    man, man_sha, _ = read_json(p(sm["file"]))
    if man_sha != pins.get(sm["pin_key"]):
        raise ReblindError(f"source manifest sha256 {man_sha} != registration pin")
    man_by_id = {c["id"]: c for c in man[sm["circuits_field"]]}
    if set(man_by_id) != set(rb_ids):
        raise ReblindError("source manifest IDs differ from the re-blinded registration IDs")

    ss = cfg["source_sealed_map"]
    sealed_old, sealed_sha, _ = read_json(p(ss["file"]))
    if sealed_sha != ss["sha256"]:
        raise ReblindError("source sealed map sha256 differs from the configured value")
    old_circ = sealed_old.get("circuits", sealed_old)
    if not set(rb_ids) <= set(old_circ):
        raise ReblindError("source sealed map lacks a re-blinded ID")
    kat_set = sorted(reg.get("kat_key_set", []))
    rx = re.compile(cfg["qasm_id_comment"]["regex"])
    circuits = {}
    for cid in rb_ids:
        ent = old_circ[cid]
        role = reg_role[cid]
        if ent.get("role") != role or man_by_id[cid].get("role") != role:
            raise ReblindError("role disagreement between registration, manifest and sealed map")
        key = ent.get("key")
        key = None if key in (None, 0, "") else int(key)
        if role in cfg["keyed_roles"] and not (isinstance(key, int) and 1 <= key <= 10):
            raise ReblindError("a keyed circuit has no key in 1..10 in the source sealed map")
        if role in cfg["keyless_roles"] and key is not None:
            raise ReblindError("a key-free circuit carries a key in the source sealed map")
        path = os.path.join(r6_dir, sm["base_dir"], man_by_id[cid][sm["file_field"]])
        with open(path, "rb") as fh:
            raw = fh.read()
        if sha256_bytes(raw) != man_by_id[cid][sm["sha256_field"]]:
            raise ReblindError("a QASM file differs from its manifest sha256")
        text = raw.decode("utf-8")
        lines = text.split("\n")
        hits = [i for i, ln in enumerate(lines) if rx.fullmatch(ln)]
        if cfg["qasm_id_comment"]["required"]:
            if len(hits) != 1 or rx.fullmatch(lines[hits[0]]).group("id") != cid:
                raise ReblindError("a QASM file lacks exactly one ID comment line naming its own ID")
        if text.count(cid) != len(hits):
            raise ReblindError("a QASM file names its ID outside the ID comment line")
        circuits[cid] = dict(role=role, key=key, text=text, lines=lines, id_line=hits[0] if hits else None,
                             sha256=man_by_id[cid][sm["sha256_field"]],
                             passthrough={a: ent[a] for a in cfg["sealed_passthrough"] if a in ent})
    kat_keys = sorted(circuits[c]["key"] for c in rb_ids if circuits[c]["role"] == "kat")
    if kat_set and kat_keys != kat_set:
        raise ReblindError("KAT keys of the sealed map differ from the registered kat_key_set")
    cal = {}
    cal_paths = get_path(reg, cfg["calibration_circuits_field"])
    for cid in pub_ids:
        rel = cal_paths.get(cid)
        if rel is None or pins.get(rel) is None:
            raise ReblindError("a public-role circuit has no pinned file in the registration")
        with open(p(rel), "rb") as fh:
            raw = fh.read()
        if sha256_bytes(raw) != pins[rel]:
            raise ReblindError("a calibration circuit differs from its pin")
        cal[cid] = dict(raw=raw, sha256=pins[rel], rel=rel)
    exposed = set()
    exposed_sources = []
    for rel in cfg.get("exposed_id_sources", []):
        if os.path.exists(p(rel)):
            exposed |= harvest_ids(read_json(p(rel))[0])
            exposed_sources.append(rel)
    exposed |= set(rb_ids)
    exposed_hashes = set()
    for c in man[sm["circuits_field"]]:
        exposed_hashes |= set(HEX64_RE.findall(json.dumps(c)))
    for cid in rb_ids:
        exposed_hashes |= set(HEX64_RE.findall(json.dumps(old_circ[cid])))
    return dict(reg=reg, reg_sha=reg_sha, reg_role=reg_role, rb_ids=rb_ids, pub_ids=pub_ids, view=view,
                view_sha=view_sha, allow=allow, allow_sha=allow_sha, man=man, man_sha=man_sha, sealed_sha=sealed_sha,
                circuits=circuits, cal=cal, exposed=exposed, exposed_sources=exposed_sources,
                exposed_hashes=exposed_hashes, kat_key_set=kat_set)


# ============================================================================================ derived public files
def derive_public(cfg, inp, mapping, public_rel, run_label, commitment, tool_shas):
    """-> {name: bytes} of analyst_view, allow-list, derived registration (commitment embedded)."""
    bv, ba, dr = cfg["base_analyst_view"], cfg["base_allowlist"], cfg["derived_registration"]
    view = substitute(inp["view"], mapping)
    view["reblinding"] = (f"IDs re-drawn at submission time by w13_campaign_v4_1/package/secrets/reblind.py (run {run_label}); "
                          f"same roles and design as the registered view; IDs sorted inside every role")
    view_b = dump_bytes(view)
    view_sha = sha256_bytes(view_b)
    allow = copy.deepcopy(inp["allow"])
    found = False
    for m in allow.get("fixed_members", []):
        if m.get("file") == ba["view_member_file"]:
            m["sha256"] = view_sha
            m["source"] = f"{public_rel}/{bv['out_name']} (re-blinded view, run {run_label})"
            found = True
    if not found:
        raise ReblindError("allow-list has no analyst-view member")
    for m in allow.get("per_campaign_members", []):
        if m.get("file") == os.path.basename(cfg["base_registration"]["file"]):
            m["file"] = dr["out_name"]
            m["sha256"] = "published in public_manifest.json (derived_registration.sha256) before any data"
    allow["reblinding"] = (f"derived from {cfg['base_allowlist']['file']} (sha256 {inp['allow_sha']}): only the analyst "
                           f"view member and the campaign file name changed (run {run_label})")
    allow_b = dump_bytes(allow)
    allow_sha = sha256_bytes(allow_b)
    reg = substitute(inp["reg"], mapping)
    reg["analyst"]["analyst_view_sha256"] = view_sha
    reg["analyst"]["allowlist_sha256"] = allow_sha
    reg["analyst"]["allowlist_file"] = ba["out_name"]
    pins = {}
    for k, v in reg["pins"].items():
        if k == bv["pin_key"]:
            pins[f"{public_rel}/{bv['out_name']}"] = view_sha
        elif k == ba["pin_key"]:
            pins[f"{public_rel}/{ba['out_name']}"] = allow_sha
        else:
            pins[k] = v
    reg["pins"] = pins
    block = {
        "format": TOOL_VERSION,
        "run_label": run_label,
        "base_registration_file": cfg["base_registration"]["file"],
        "base_registration_sha256": inp["reg_sha"],
        "base_revision": inp["reg"].get("revision"),
        "commitment_sha256": commitment,
        "public_manifest": "public_manifest.json (same directory)",
        "rule": ("This file is the base registration with ONLY (a) the IDs of the re-blinded roles replaced by fresh "
                 "random IDs and the PUBs re-ordered by ID inside every role block, (b) the analyst view / allow-list "
                 "hashes, the allow-list file name and the two matching pins replaced, (c) this block added.  Every "
                 "decision constant, cap, rule, path and code pin is unchanged (check: reblind.py verify-public)."),
        "tool_sha256": tool_shas,
    }
    out = {}
    for k, v in reg.items():
        out[k] = v
        if k == dr["insert_block_after"]:
            out[dr["block_name"]] = block
    if dr["block_name"] not in out:
        out[dr["block_name"]] = block
    reg_b = dump_bytes(out)
    return {bv["out_name"]: view_b, ba["out_name"]: allow_b, dr["out_name"]: reg_b}, view_sha, allow_sha, \
        sha256_bytes(reg_b)


# ============================================================================================ public verification
def verify_public_dir(public_dir, cfg, r6_dir, extra_forbidden_tokens=(), extra_forbidden_hashes=()):
    """Analyst-safe checks of a public directory (needs only the base registration, base view and base allow-list).
    Returns a report dict with a list of failures (empty = pass)."""
    fails = []
    man, man_sha, _ = read_json(os.path.join(public_dir, "public_manifest.json"))
    if man.get("format") != FORMAT_PUBLIC:
        fails.append("public manifest format")
    scheme = man["id_scheme"]
    if any(scheme.get(k) != cfg["id_scheme"].get(k, "") for k in ("alphabet", "length", "prefix")):
        fails.append("published ID scheme differs from the configured one")
    base_reg, base_sha, _ = read_json(os.path.join(r6_dir, cfg["base_registration"]["file"]))
    if base_sha != man["base_registration"]["sha256"] or base_sha != cfg["base_registration"]["sha256"]:
        fails.append("base registration sha256 differs from the public manifest / config")
    files = {}
    for key in ("derived_registration", "analyst_view", "analyst_allowlist"):
        ent = man[key]
        fp = os.path.join(public_dir, ent["file"])
        obj, sha, raw = read_json(fp)
        if sha != ent["sha256"]:
            fails.append(f"{key} sha256 differs from the public manifest")
        files[key] = (obj, sha, raw)
    reg, reg_sha, _ = files["derived_registration"]
    view, view_sha, _ = files["analyst_view"]
    allow, allow_sha, _ = files["analyst_allowlist"]
    blk = reg.get(cfg["derived_registration"]["block_name"], {})
    if blk.get("commitment_sha256") != man["commitment"]["sha256"]:
        fails.append("derived registration does not embed the published commitment")
    if blk.get("base_registration_sha256") != base_sha:
        fails.append("derived registration names another base registration")
    if reg["analyst"]["analyst_view_sha256"] != view_sha or reg["analyst"]["allowlist_sha256"] != allow_sha:
        fails.append("derived registration does not pin the published analyst view / allow-list")
    # --- IDs
    roles_rb = set(cfg["reblind_roles"])
    ids_by_role = man["ids_by_role"]
    new_role = {i: r for r, lst in ids_by_role.items() if r in roles_rb for i in lst}
    base_role = {pb["id"]: pb["role"] for j in base_reg["jobs"] for pb in j["pubs"]}
    old_rb = {i: r for i, r in base_role.items() if r in roles_rb}
    pub_keep = {i: r for i, r in base_role.items() if r not in roles_rb}
    for r in roles_rb:
        if sorted(ids_by_role.get(r, [])) != ids_by_role.get(r, []):
            fails.append(f"ids_by_role[{r}] not sorted")
        if len(ids_by_role.get(r, [])) != sum(1 for x in old_rb.values() if x == r):
            fails.append(f"number of {r} IDs differs from the base registration")
    if len(new_role) != sum(len(ids_by_role.get(r, [])) for r in roles_rb):
        fails.append("duplicate fresh IDs")
    if any(not id_matches_scheme(i, scheme) for i in new_role):
        fails.append("a fresh ID does not match the published ID scheme")
    exposed = set(old_rb) | harvest_ids(base_reg) | set(extra_forbidden_tokens)
    for rel in cfg.get("exposed_id_sources", []):
        fp = os.path.join(r6_dir, rel)
        if os.path.exists(fp) and "referee_sealed" not in rel.split("/"):
            exposed |= harvest_ids(read_json(fp)[0])
    exposed -= set(pub_keep)
    if set(new_role) & exposed:
        fails.append("a fresh ID equals an exposed ID")
    # --- structure: derived == base up to the ID substitution
    allowed_reg = copy.deepcopy(reg)
    allowed_reg.pop(cfg["derived_registration"]["block_name"], None)
    bv, ba = cfg["base_analyst_view"], cfg["base_allowlist"]
    base_cmp = copy.deepcopy(base_reg)
    for d in (allowed_reg, base_cmp):
        for f in ("analyst_view_sha256", "allowlist_sha256", "allowlist_file"):
            d["analyst"].pop(f, None)
    allowed_reg["pins"] = {k: v for k, v in allowed_reg["pins"].items()
                           if not (k.endswith("/" + bv["out_name"]) or k.endswith("/" + ba["out_name"]))}
    base_cmp["pins"] = {k: v for k, v in base_cmp["pins"].items() if k not in (bv["pin_key"], ba["pin_key"])}
    if normalize(allowed_reg, new_role) != normalize(base_cmp, old_rb):
        fails.append("derived registration differs from the base beyond the ID substitution")
    vk = [k for k in reg["pins"] if k.endswith("/" + bv["out_name"])]
    ak = [k for k in reg["pins"] if k.endswith("/" + ba["out_name"])]
    if len(vk) != 1 or len(ak) != 1 or vk[0] == bv["pin_key"] or ak[0] == ba["pin_key"] or \
            reg["pins"][vk[0]] != view_sha or reg["pins"][ak[0]] != allow_sha or \
            os.path.dirname(vk[0]) != os.path.dirname(ak[0]):
        fails.append("derived registration must carry exactly the two replaced pins (new keys, published hashes)")
    view_cmp = copy.deepcopy(view)
    view_cmp.pop("reblinding", None)
    base_view = read_json(os.path.join(r6_dir, bv["file"]))[0]
    if normalize(view_cmp, new_role) != normalize(base_view, old_rb):
        fails.append("analyst view differs from the base beyond the ID substitution")
    base_allow = read_json(os.path.join(r6_dir, ba["file"]))[0]
    allow_cmp = copy.deepcopy(allow)
    allow_cmp.pop("reblinding", None)
    for d in (allow_cmp, base_allow):
        for m in d.get("fixed_members", []):
            if m.get("file") == ba["view_member_file"]:
                m.pop("sha256", None)
                m.pop("source", None)
        for m in d.get("per_campaign_members", []):
            m.pop("file", None)
            m.pop("sha256", None)
    if allow_cmp != base_allow:
        fails.append("allow-list differs from the base beyond the view member / campaign name")
    bprof = occurrence_profile(base_reg, set(old_rb))
    dprof = occurrence_profile(reg, set(new_role))
    for r in roles_rb:
        a = sorted(bprof.get(i, 0) for i, x in old_rb.items() if x == r)
        b = sorted(dprof.get(i, 0) for i, x in new_role.items() if x == r)
        if a != b:
            fails.append(f"occurrence profile of {r} IDs differs (not a bijective substitution)")
    for name, obj in (("derived_registration", reg), ("analyst_view", view)):
        for pl in pub_lists(obj):
            for pb in pl:
                if set(pb) - set(cfg["allowed_pub_fields"]):
                    fails.append(f"{name}: a PUB carries a field outside allowed_pub_fields")
                    break
        for seq in id_sequences(obj):
            ids = [x for x in seq if x in new_role]
            if len(ids) >= 2 and ids != sorted(ids):
                fails.append(f"{name}: an ID sequence is not sorted (order could link fresh to registered IDs)")
    # --- whole-directory token scan
    n_files = 0
    for root, _dirs, fnames in os.walk(public_dir):
        for fn in sorted(fnames):
            fp = os.path.join(root, fn)
            n_files += 1
            if TOKEN_RE.findall(fn) and set(TOKEN_RE.findall(fn)) & (exposed | set(new_role)):
                fails.append(f"file name {fn!r} carries an ID")
            with open(fp, "rb") as fh:
                raw = fh.read()
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                fails.append(f"{fn}: not UTF-8 text")
                continue
            if set(TOKEN_RE.findall(text)) & exposed:
                fails.append(f"{fn}: contains an exposed (registered) ID")
            if QASM_RE.search(text):
                fails.append(f"{fn}: circuit text in a public file (a circuit reveals its key classically at r = 11)")
            hx = set(HEX64_RE.findall(text))
            if hx & set(extra_forbidden_hashes):
                fails.append(f"{fn}: contains a per-ID hash")
            if fn.endswith(".json"):
                try:
                    obj = json.loads(text)
                except ValueError:
                    fails.append(f"{fn}: invalid JSON")
                    continue
                keyed = []

                def walk(o):
                    if isinstance(o, dict):
                        keyed.extend(k for k in o if str(k) in new_role)
                        for v in o.values():
                            walk(v)
                    elif isinstance(o, list):
                        for v in o:
                            walk(v)
                walk(obj)
                if keyed:
                    fails.append(f"{fn}: an object is keyed by fresh IDs (per-ID records are not allowed in public)")
    return dict(ok=not fails, failures=sorted(set(fails)), n_files=n_files, n_fresh_ids=len(new_role),
                public_manifest_sha256=man_sha, derived_registration_sha256=reg_sha)


# ============================================================================================ git / filesystem
def _run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=60)


def git_protection(sealed_root, probes, public_dir_parent, mode):
    """Read-only git checks: the sealed root must be ignored and hold no tracked file.  Returns a report."""
    rep = dict(mode=mode)
    if mode == "off":
        return rep
    git = shutil.which("git")
    if not git:
        if mode == "require":
            raise ReblindError("git not found (use --git-check off only outside a repository)")
        rep["git"] = None
        return rep
    sroot = os.path.realpath(sealed_root)
    r = _run([git, "-C", sroot, "rev-parse", "--show-toplevel"])
    if r.returncode != 0:
        rep["inside_work_tree"] = False
        return rep
    top = r.stdout.strip()
    rep["inside_work_tree"] = True
    rel = os.path.relpath(sroot, top)
    t = _run([git, "-C", top, "ls-files", "-z", "--", rel])
    if t.returncode != 0 or t.stdout:
        raise ReblindError("files under the sealed root are TRACKED by git; remove them from the index first "
                           "(git rm --cached) and treat their content as exposed")
    not_ignored = []
    for pr in probes:
        c = _run([git, "-C", top, "check-ignore", "-q", "--", os.path.relpath(os.path.realpath(pr), top)])
        if c.returncode != 0:
            not_ignored.append(os.path.relpath(pr, sroot))
    rep["probes_ignored"] = len(probes) - len(not_ignored)
    if not_ignored:
        msg = f"git does not ignore {len(not_ignored)} sealed path(s)"
        if mode == "require":
            raise ReblindError(msg)
        rep["warning"] = msg
    if public_dir_parent:
        pp = os.path.realpath(public_dir_parent)
        if os.path.commonpath([pp, top]) == top:
            c = _run([git, "-C", top, "check-ignore", "-q", "--", os.path.relpath(os.path.join(pp, "probe.json"), top)])
            rep["public_dir_ignored"] = c.returncode == 0
            # w13 fix (check RESULTS 3-3): an ignored public directory means the commitment is never pushed, so the
            # pre-run publication would silently fail.  require -> refuse; warn -> report.
            if rep["public_dir_ignored"]:
                msg = ("the PUBLIC directory is ignored by git (a '*' .gitignore or a rule above it): the commitment "
                       "would never be pushed; remove the ignore rule first")
                if mode == "require":
                    raise ReblindError(msg)
                rep["warning_public"] = msg
    return rep


def git_pre_check(sealed_root, mode):
    """w13 fix (check RESULTS 3-2): before ANY file is written, refuse a sealed root that already holds tracked files
    (e.g. --sealed-root pointing at, or symlinked to, a tracked directory).  Read-only git query; nothing is created."""
    if mode == "off":
        return
    git = shutil.which("git")
    if not git:
        if mode == "require":
            raise ReblindError("git not found (use --git-check off only outside a repository)")
        return
    probe = os.path.realpath(sealed_root)
    while not os.path.isdir(probe):
        parent = os.path.dirname(probe)
        if parent == probe:
            return
        probe = parent
    r = _run([git, "-C", probe, "rev-parse", "--show-toplevel"])
    if r.returncode != 0 or not os.path.isdir(os.path.realpath(sealed_root)):
        return
    top = r.stdout.strip()
    t = _run([git, "-C", top, "ls-files", "-z", "--", os.path.relpath(os.path.realpath(sealed_root), top)])
    if t.returncode != 0 or t.stdout:
        raise ReblindError("files under the sealed root are TRACKED by git; remove them from the index first "
                           "(git rm --cached) and treat their content as exposed")


def autosync_running():
    try:
        r = _run(["ps", "-axo", "command="])
        return any("autosync.sh" in ln and "loop" in ln for ln in r.stdout.splitlines())
    except Exception:  # noqa: BLE001
        return None


def ensure_gitignore(dirpath, made_files=None):
    """Create dirpath (0700) with a .gitignore containing '*', or check an existing one.  Returns True if the
    directory was created.  w13 fix (check RESULTS 3-2): a .gitignore written here is appended to `made_files`, so a
    refused prepare removes it again (it no longer stays behind in an existing, possibly tracked, directory)."""
    created = False
    if not os.path.isdir(dirpath):
        os.makedirs(dirpath, mode=0o700)
        created = True
    gi = os.path.join(dirpath, ".gitignore")
    if os.path.exists(gi):
        with open(gi) as fh:
            if "*" not in [ln.strip() for ln in fh.read().splitlines()]:
                raise ReblindError(f"{gi} exists without a '*' line; fix it by hand (not overwritten)")
    else:
        fd = os.open(gi, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        if made_files is not None:
            made_files.append(gi)
        with os.fdopen(fd, "w") as fh:
            fh.write(GITIGNORE_BODY)
        with open(gi) as fh:
            if fh.read() != GITIGNORE_BODY:
                raise ReblindError("could not write the sealed .gitignore")
    return created


def write_new(path, data, mode=0o600):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.chmod(path, mode)                                             # explicit: independent of the umask


def rel_or_external(path, r6_dir, label):
    a, b = os.path.realpath(path), os.path.realpath(r6_dir)
    if os.path.commonpath([a, b]) == b:
        return os.path.relpath(a, b)
    return f"external:{label}"


# ============================================================================================ prepare
def prepare(args):
    cfg, cfg_sha, cfg_path = load_config(args.config)
    r6_dir = os.path.abspath(args.r6_dir or R6_DEFAULT)
    run_label = args.run_label or ("hw-" + _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    if not LABEL_RE.match(run_label):
        raise ReblindError("run label must match [A-Za-z0-9][A-Za-z0-9._-]{0,63}")
    sealed_root = os.path.abspath(args.sealed_root or os.path.join(r6_dir, cfg["sealed_root_default"]))
    public_root = os.path.abspath(args.public_root or os.path.join(r6_dir, cfg["public_root_default"]))
    sealed_run = os.path.join(sealed_root, run_label)
    public_run = os.path.join(public_root, run_label)
    for a, b in ((sealed_root, public_root), (public_root, sealed_root)):
        if os.path.commonpath([os.path.realpath(a), os.path.realpath(b)]) == os.path.realpath(a):
            raise ReblindError("the sealed root and the public root must not contain each other")
    if os.path.exists(sealed_run) or os.path.exists(public_run):
        raise ReblindError("run label already used (sealed or public directory exists)")
    tool_shas = {"reblind.py": sha256_file(os.path.abspath(__file__)), "reblind_config.json": cfg_sha}
    ps_path = os.path.join(HERE, "public_scan.py")
    if os.path.exists(ps_path):
        tool_shas["public_scan.py"] = sha256_file(ps_path)
    vl_path = os.path.join(HERE, "vendor", "leakscan.py")
    if os.path.exists(vl_path):
        tool_shas["vendor/leakscan.py"] = sha256_file(vl_path)

    inp = load_inputs(cfg, r6_dir)                                  # all input checks before anything is written
    forbidden = set(inp["exposed"]) | set(inp["pub_ids"])
    fresh = draw_ids(len(inp["rb_ids"]), cfg["id_scheme"], forbidden)
    mapping = dict(zip(inp["rb_ids"], fresh))                        # old -> new (SEALED; memory only)
    new_role = {mapping[o]: inp["reg_role"][o] for o in inp["rb_ids"]}
    ids_by_role = {}
    for r in cfg["reblind_roles"]:
        ids_by_role[r] = sorted(i for i, x in new_role.items() if x == r)
    for r in cfg["public_roles"]:
        ids_by_role[r] = sorted(i for i in inp["pub_ids"] if inp["reg_role"][i] == r)
    created = utc_now()
    public_rel = rel_or_external(public_run, r6_dir, run_label)

    # renamed circuit texts
    rep_fmt = cfg["qasm_id_comment"]["replacement"]
    new_text = {}
    for old, new in mapping.items():
        c = inp["circuits"][old]
        lines = list(c["lines"])
        if c["id_line"] is not None:
            lines[c["id_line"]] = rep_fmt.format(id=new)
        t = "\n".join(lines)
        diff = [i for i, (a, b) in enumerate(zip(c["lines"], lines)) if a != b]
        if len(lines) != len(c["lines"]) or diff != ([c["id_line"]] if c["id_line"] is not None else []):
            raise ReblindError("renaming changed more than the ID comment line")
        if old in t:
            raise ReblindError("registered ID survives in a renamed circuit")
        new_text[new] = t.encode("utf-8")

    # sealed map (commitment payload)
    sealed_circ = {}
    for new in sorted(new_role):
        old = next(o for o, n in mapping.items() if n == new)
        c = inp["circuits"][old]
        ent = dict(role=c["role"], key=c["key"], registered_id=old, registered_qasm_sha256=c["sha256"],
                   qasm_sha256=sha256_bytes(new_text[new]), qasm_file=f"operator/circuits/{new}.qasm")
        ent.update(c["passthrough"])
        for spec in cfg.get("per_circuit_secrets", []):
            if c["role"] in spec.get("roles", cfg["reblind_roles"]):
                ent["secret_" + spec["name"]] = secrets.token_hex(int(spec["nbytes"]))
        sealed_circ[new] = ent
    salt = secrets.token_bytes(SALT_BYTES)
    # the derived files need the commitment, the commitment covers the analyst-view sha256: compute the view first
    tmp_files, view_sha, _allow_sha, _ = derive_public(cfg, inp, mapping, public_rel, run_label, "0" * 64, tool_shas)
    sealed_map = {
        "format": FORMAT_SEALED,
        "note": "REFEREE ONLY.  Fresh ID -> role / key / registered ID of the hardware run.  Opened only after the "
                "analyst decode commitments are published.",
        "run_label": run_label,
        "created_utc": created,
        "base_registration_file": cfg["base_registration"]["file"],
        "base_registration_sha256": inp["reg_sha"],
        "source_manifest_sha256": inp["man_sha"],
        "source_sealed_map_sha256": inp["sealed_sha"],
        "analyst_view_sha256": view_sha,
        "kat_key_set": inp["kat_key_set"],
        "ids_by_role": ids_by_role,
        "circuits": sealed_circ,
    }
    commitment = commitment_of(sealed_map, salt)
    pub_files, view_sha2, allow_sha, reg_sha = derive_public(cfg, inp, mapping, public_rel, run_label, commitment,
                                                             tool_shas)
    if view_sha2 != view_sha or tmp_files[cfg["base_analyst_view"]["out_name"]] != \
            pub_files[cfg["base_analyst_view"]["out_name"]]:
        raise ReblindError("analyst view changed between passes")
    pm = {
        "format": FORMAT_PUBLIC,
        "run_label": run_label,
        "created_utc": created,
        "statement": ("Fresh random circuit IDs for the hardware run.  The map fresh ID -> role, key and registered "
                      "ID is kept only in a git-ignored sealed directory and is bound by the commitment below; it is "
                      "opened after the analyst decode commitments are published."),
        "blinding": {"declaration": args.blinding, "label": BLINDING[args.blinding]},
        "base_registration": {"file": cfg["base_registration"]["file"], "sha256": inp["reg_sha"],
                              "revision": inp["reg"].get("revision")},
        "derived_registration": {"file": cfg["derived_registration"]["out_name"], "sha256": reg_sha},
        "analyst_view": {"file": cfg["base_analyst_view"]["out_name"], "sha256": view_sha},
        "analyst_allowlist": {"file": cfg["base_allowlist"]["out_name"], "sha256": allow_sha},
        "ids_by_role": ids_by_role,
        "id_scheme": {"alphabet": cfg["id_scheme"]["alphabet"], "length": cfg["id_scheme"]["length"],
                      "prefix": cfg["id_scheme"].get("prefix", ""),
                      "generator": "secrets.choice (OS CSPRNG), redrawn on collision with any exposed ID"},
        "commitment": {
            "sha256": commitment,
            "scheme": "sha256(TAG || salt || canonical_json(sealed_map))",
            "tag": COMMIT_TAG.decode("ascii"),
            "salt_bytes": SALT_BYTES,
            "canonical_json": "json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True)",
            "covers": "fresh ID -> role, key, registered ID, registered and renamed QASM sha256, CZ data; base "
                      "registration and analyst view sha256; run label",
            "open_after": "every analyst decode commitment_sha256 of the run is published",
        },
        "tools": tool_shas,
        "excluded_by_design": ["any key", "any registered (old) ID", "per-ID file hashes, sizes, CZ counts or depths",
                               "any unsalted digest of sealed material", "ID orders other than sorted"],
    }
    pm_b = dump_bytes(pm)
    commit_txt = (f"R6 hardware run {run_label}: commitment sha256 {commitment}\n"
                  f"base registration {inp['reg_sha']} (rev {inp['reg'].get('revision')})\n"
                  f"derived registration {reg_sha}\npublic manifest {sha256_bytes(pm_b)}\n"
                  f"blinding: {BLINDING[args.blinding]}\n").encode("utf-8")

    # ---------------------------------------------------------------- write (sealed first, public staged inside it)
    made = []
    made_files = []                                                  # w13 fix: .gitignore files written by this run
    git_pre_check(sealed_root, args.git_check)                       # w13 fix: refuse before anything is written
    old_umask = os.umask(0o077)
    try:
        root_created = ensure_gitignore(sealed_root, made_files)
        if root_created:
            made.append(sealed_root)
        os.makedirs(sealed_run, mode=0o700)
        made.append(sealed_run)
        ensure_gitignore(sealed_run, made_files)
        probes = [os.path.join(sealed_run, "referee", "sealed_map.json"),
                  os.path.join(sealed_run, "operator", "circuits", "probe.qasm"), os.path.join(sealed_root, "x.json")]
        git_rep = git_protection(sealed_root, probes, public_root, args.git_check)
        stamp = int(time.time()) // 60 * 60
        circ_dir = os.path.join(sealed_run, "operator", "circuits")
        for new in sorted(new_text):                                   # write order = sorted fresh IDs
            write_new(os.path.join(circ_dir, f"{new}.qasm"), new_text[new])
        for cid in sorted(inp["cal"]):
            write_new(os.path.join(circ_dir, f"{cid}.qasm"), inp["cal"][cid]["raw"])
        for fn in os.listdir(circ_dir):
            os.utime(os.path.join(circ_dir, fn), (stamp, stamp))
        opman = {
            "format": FORMAT_OPMAN,
            "note": "OPERATOR SIDE, SEALED (per-ID hashes and CZ counts narrow the key).  Never give it to the analyst.",
            "run_label": run_label,
            "design": inp["man"].get("design"),
            "transpile_note": inp["man"].get("transpile_note"),
            "derived_registration_sha256": reg_sha,
            "circuits": [dict(id=n, role=new_role[n], file=f"circuits/{n}.qasm", sha256=sha256_bytes(new_text[n]),
                              **{a: sealed_circ[n][a] for a in ("cz", "cz_depth") if a in sealed_circ[n]})
                         for n in sorted(new_text)] +
                        [dict(id=c, role=inp["reg_role"][c], file=f"circuits/{c}.qasm", sha256=inp["cal"][c]["sha256"])
                         for c in sorted(inp["cal"])],
        }
        write_new(os.path.join(sealed_run, "operator", "operator_manifest.json"), dump_bytes(opman))
        sm_b = dump_bytes(sealed_map)
        write_new(os.path.join(sealed_run, "referee", "sealed_map.json"), sm_b)
        secret = {"format": FORMAT_SECRET, "run_label": run_label, "commitment_sha256": commitment,
                  "salt_hex": salt.hex(), "tag": COMMIT_TAG.decode("ascii"), "sealed_map_file": "sealed_map.json",
                  "note": "SECRET until the opening.  The salt makes the commitment hiding: without it the small set "
                          "of possible maps could be enumerated from public files."}
        write_new(os.path.join(sealed_run, "referee", "commitment_secret.json"), dump_bytes(secret))
        readme = ("SEALED DIRECTORY of R6 hardware run " + run_label + ".\n"
                  "operator/  renamed circuits + operator manifest (operator only; reveals keys at r = 11)\n"
                  "referee/   sealed_map.json + commitment_secret.json (referee only)\n"
                  "Never commit, push, copy to the analyst, or paste any of it.  .gitignore here contains '*'.\n")
        write_new(os.path.join(sealed_run, "README_SEALED.txt"), readme.encode("utf-8"))
        # public staging inside the sealed run (ignored until every check passed)
        staging = os.path.join(sealed_run, ".public_staging")
        os.makedirs(staging, mode=0o700)
        for name, data in pub_files.items():
            write_new(os.path.join(staging, name), data, 0o644)
        write_new(os.path.join(staging, "public_manifest.json"), pm_b, 0o644)
        write_new(os.path.join(staging, "COMMITMENT.txt"), commit_txt, 0o644)
        # ------------------------------------------------------------ self-checks
        with open(os.path.join(sealed_run, "referee", "sealed_map.json"), "rb") as fh:
            sm_disk = json.loads(fh.read().decode("utf-8"))
        if commitment_of(sm_disk, salt) != commitment:
            raise ReblindError("commitment does not reproduce from the written sealed map")
        for n, ent in sm_disk["circuits"].items():
            if sha256_file(os.path.join(sealed_run, ent["qasm_file"])) != ent["qasm_sha256"]:
                raise ReblindError("a written circuit differs from its sealed hash")
        per_id_hashes = set(inp["exposed_hashes"]) | {e["qasm_sha256"] for e in sealed_circ.values()} | \
            {sha256_file(os.path.join(sealed_run, f)) for f in ("referee/sealed_map.json",
                                                                 "operator/operator_manifest.json",
                                                                 "referee/commitment_secret.json")} | \
            {sha256_bytes(canonical(sealed_map))}
        vp = verify_public_dir(staging, cfg, r6_dir, extra_forbidden_tokens=inp["exposed"],
                               extra_forbidden_hashes=per_id_hashes)
        if not vp["ok"]:
            raise ReblindError("public files failed the linkage checks: " + "; ".join(vp["failures"]))
        sealed_strings = set()
        for ent in sealed_circ.values():
            for a, v in ent.items():
                if isinstance(v, str) and a not in ("role", "qasm_file") and len(v) >= 6:
                    sealed_strings.add(v)
        sealed_strings.add(salt.hex())
        for fn in os.listdir(staging):
            with open(os.path.join(staging, fn), encoding="utf-8") as fh:
                txt = fh.read()
            if any(s in txt for s in sealed_strings):
                raise ReblindError(f"public file {fn} contains a sealed per-ID value")
        scan = {"mode": args.leakscan}
        if args.leakscan != "off":
            try:
                import numpy  # noqa: F401
                have_np = True
            except ImportError:
                have_np = False
            if not have_np:
                if args.leakscan == "require":
                    raise ReblindError("numpy unavailable: leak scan required")
                scan["skipped"] = "numpy unavailable"
            else:
                spec = importlib.util.spec_from_file_location("reblind_public_scan", ps_path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                res = mod.run_scan(staging, os.path.join(sealed_run, "referee", "sealed_map.json"),
                                   [os.path.join(r6_dir, cfg["source_sealed_map"]["file"])], cfg=cfg, r6_dir=r6_dir,
                                   sealed_run_dir=sealed_run)
                scan.update(n_findings=res["n_findings"], n_files=res["n_files_scanned"],
                            leakscan_sha256=res["leakscan_sha256"], extra_failures=len(res["extra_failures"]))
                if res["n_findings"] or res["extra_failures"]:
                    raise ReblindError(f"leak scan found {res['n_findings']} finding(s) and "
                                       f"{len(res['extra_failures'])} extra failure(s) in the public files")
                write_new(os.path.join(staging, "public_scan.json"), dump_bytes(mod.public_summary(res)), 0o644)
        # ------------------------------------------------------------ publish (atomic move out of the sealed tree)
        if not os.path.isdir(public_root):
            os.makedirs(public_root)
            os.chmod(public_root, 0o755)
        try:
            os.rename(staging, public_run)
        except OSError:
            shutil.copytree(staging, public_run)
            shutil.rmtree(staging)
        os.chmod(public_run, 0o755)
        made.append(public_run)
        record = {"format": "r6-hw-reblind-run-record/1", "run_label": run_label, "created_utc": created,
                  "r6_dir": r6_dir, "config": cfg_path, "tool_sha256": tool_shas,
                  "inputs": {"base_registration": inp["reg_sha"], "base_view": inp["view_sha"],
                             "base_allowlist": inp["allow_sha"], "source_manifest": inp["man_sha"],
                             "source_sealed_map": inp["sealed_sha"], "exposed_id_sources": inp["exposed_sources"],
                             "n_exposed_ids": len(inp["exposed"])},
                  "public_dir": public_run, "public_manifest_sha256": sha256_bytes(pm_b),
                  "git_check": git_rep, "leak_scan": scan, "verify_public": {"ok": vp["ok"], "n_files": vp["n_files"]},
                  "autosync_loop_running": autosync_running()}
        write_new(os.path.join(sealed_run, "run_record.json"), dump_bytes(record))
    except BaseException:
        for d in reversed(made):
            shutil.rmtree(d, ignore_errors=True)
        for p in reversed(made_files):                               # w13 fix: no leftover '*' .gitignore
            try:
                os.remove(p)
            except FileNotFoundError:
                pass
        raise
    finally:
        os.umask(old_umask)
    summary = dict(ok=True, run_label=run_label, commitment_sha256=commitment, public_dir=public_run,
                   sealed_run_dir=sealed_run, n_reblinded=len(mapping), n_public_ids=len(inp["pub_ids"]),
                   derived_registration_sha256=reg_sha, analyst_view_sha256=view_sha,
                   blinding=BLINDING[args.blinding], git_check=git_rep, leak_scan=scan,
                   sealed_root_gitignore=os.path.join(sealed_root, ".gitignore"),
                   gitignore_line_proposed=cfg["gitignore_line_proposed"])
    return summary


# ============================================================================================ open / verify-opening
def do_open(args):
    if not args.confirm_unblind:
        raise ReblindError("refusing: --confirm-unblind is required (publishing the opening unblinds the run; do it "
                           "only after every analyst decode commitment is published)")
    sm, _, _ = read_json(os.path.join(args.sealed_run_dir, "referee", "sealed_map.json"))
    sec, _, _ = read_json(os.path.join(args.sealed_run_dir, "referee", "commitment_secret.json"))
    salt = bytes.fromhex(sec["salt_hex"])
    if commitment_of(sm, salt) != sec["commitment_sha256"]:
        raise ReblindError("sealed map and salt do not reproduce the commitment")
    opening = {"format": FORMAT_OPENING, "run_label": sm["run_label"], "commitment_sha256": sec["commitment_sha256"],
               "salt_hex": sec["salt_hex"], "tag": COMMIT_TAG.decode("ascii"), "sealed_map": sm}
    if os.path.exists(args.out):
        raise ReblindError("opening file exists")
    with open(args.out, "wb") as fh:
        fh.write(dump_bytes(opening))
    return dict(ok=True, out=args.out, commitment_sha256=sec["commitment_sha256"])


def verify_opening(public_dir, opening_path, cfg, r6_dir, deep=False):
    fails = []
    pm, _, _ = read_json(os.path.join(public_dir, "public_manifest.json"))
    op, _, _ = read_json(opening_path)
    sm = op.get("sealed_map", {})
    try:
        salt = bytes.fromhex(op.get("salt_hex", ""))
        c = commitment_of(sm, salt)
    except (ValueError, ReblindError):
        c = None
    if c is None or c != pm["commitment"]["sha256"] or op.get("commitment_sha256") != pm["commitment"]["sha256"]:
        fails.append("commitment does not open")
    if sm.get("run_label") != pm["run_label"]:
        fails.append("run label differs")
    if sm.get("base_registration_sha256") != pm["base_registration"]["sha256"]:
        fails.append("base registration differs")
    if sm.get("analyst_view_sha256") != pm["analyst_view"]["sha256"]:
        fails.append("analyst view differs")
    if sm.get("ids_by_role") != pm["ids_by_role"]:
        fails.append("ids_by_role differ")
    circ = sm.get("circuits", {})
    rb = set(cfg["reblind_roles"])
    for r in rb:
        if sorted(i for i, e in circ.items() if e.get("role") == r) != pm["ids_by_role"].get(r):
            fails.append(f"sealed {r} IDs differ from the published ones")
    deep_rep = None
    if deep and not fails:
        reg, reg_sha, _ = read_json(os.path.join(r6_dir, cfg["base_registration"]["file"]))
        sm_cfg = cfg["source_manifest"]
        man, _, _ = read_json(os.path.join(r6_dir, sm_cfg["file"]))
        man_by_id = {x["id"]: x for x in man[sm_cfg["circuits_field"]]}
        old_sealed = read_json(os.path.join(r6_dir, cfg["source_sealed_map"]["file"]))[0]
        old_circ = old_sealed.get("circuits", old_sealed)
        reg_role = {pb["id"]: pb["role"] for j in reg["jobs"] for pb in j["pubs"]}
        rx = re.compile(cfg["qasm_id_comment"]["regex"])
        used = set()
        n_ok = 0
        for new, e in circ.items():
            old = e.get("registered_id")
            ok = old in man_by_id and reg_role.get(old) == e.get("role") and old not in used
            used.add(old)
            if ok:
                ok = man_by_id[old][sm_cfg["sha256_field"]] == e.get("registered_qasm_sha256")
            if ok:
                with open(os.path.join(r6_dir, sm_cfg["base_dir"], man_by_id[old][sm_cfg["file_field"]]), "rb") as fh:
                    lines = fh.read().decode("utf-8").split("\n")
                lines = [cfg["qasm_id_comment"]["replacement"].format(id=new) if rx.fullmatch(ln) else ln for ln in lines]
                ok = sha256_bytes("\n".join(lines).encode("utf-8")) == e.get("qasm_sha256")
            if ok:
                k = old_circ.get(old, {}).get("key")
                k = None if k in (None, 0, "") else int(k)
                ok = k == e.get("key")
            n_ok += bool(ok)
        if n_ok != len(circ) or used != {i for i, r in reg_role.items() if r in rb}:
            fails.append("deep check: the opened map is not the registered delivery under fresh names")
        deep_rep = dict(n_circuits=len(circ), n_ok=n_ok)
    return dict(ok=not fails, failures=fails, deep=deep_rep)


# ============================================================================================ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description="submission-time re-blinding of R6 circuit IDs (prints no ID->key map)")
    ap.add_argument("--config", default=None)
    ap.add_argument("--r6-dir", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--blinding", required=True, choices=sorted(BLINDING))
    p.add_argument("--run-label", default=None)
    p.add_argument("--sealed-root", default=None)
    p.add_argument("--public-root", default=None)
    p.add_argument("--git-check", default="require", choices=["require", "warn", "off"])
    p.add_argument("--leakscan", default="auto", choices=["auto", "require", "off"])
    v = sub.add_parser("verify-public")
    v.add_argument("--public-dir", required=True)
    o = sub.add_parser("open")
    o.add_argument("--sealed-run-dir", required=True)
    o.add_argument("--out", required=True)
    o.add_argument("--confirm-unblind", action="store_true")
    w = sub.add_parser("verify-opening")
    w.add_argument("--public-dir", required=True)
    w.add_argument("--opening", required=True)
    w.add_argument("--deep", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "prepare":
            res = prepare(a)
        elif a.cmd == "verify-public":
            cfg = load_config(a.config)[0]
            res = verify_public_dir(a.public_dir, cfg, os.path.abspath(a.r6_dir or R6_DEFAULT))
        elif a.cmd == "open":
            res = do_open(a)
        else:
            cfg = load_config(a.config)[0]
            res = verify_opening(a.public_dir, a.opening, cfg, os.path.abspath(a.r6_dir or R6_DEFAULT), a.deep)
    except ReblindError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=1))
        return 2
    print(json.dumps(res, indent=1))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
