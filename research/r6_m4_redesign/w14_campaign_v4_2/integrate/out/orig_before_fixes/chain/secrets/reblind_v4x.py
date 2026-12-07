#!/usr/bin/env python3
"""reblind_v4x.py -- RE-BLINDING of a frozen v4.x registration right before the hardware run (decision H-D7 item 4;
V-eval4 condition C4).  The USER runs it on their machine; the output directory must be outside every git work tree.

  $PY -I reblind_v4x.py prepare --registration <frozen v4.x file> --registration-sha256 <hex> --out <dir>
  $PY -I reblind_v4x.py verify-public --out <dir>      # analyst-safe re-check of the public part (no sealed read)

Registered derivation rule: REBLIND_V4X_RULE.json (pinned).  In short: fresh IDs for target / kat / kf from the OS
CSPRNG (disjoint from every exposed ID); sigma = uniformly random bijection keys -> new target IDs
(secrets.SystemRandom().shuffle over the keys against the sorted IDs); KAT keys shuffled the same way over the sorted
KAT IDs; a fresh Job B order seed (pub_order_v41.new_seed) and its commitment; derived registration = frozen one with
only IDs, ID-derived hashes, the two commitments and one 'reblinding' block changed (prove it with derive_check.py).
The source sealed map (old ID -> key) is read ONLY through the pinned w10 referee.load_sealed; no output to stdout and
no public file pairs an ID with a key; sealed files are mode 0600 in 0700 directories.  Nothing here contacts IBM,
needs credentials or imports qiskit.  Standard library + the pinned stdlib-only modules (numpy only for the optional
leak scan).
"""
from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import importlib.util
import json
import os
import re
import secrets
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = "r6-reblind-v4x/1"
RULE_DEFAULT = os.path.join(HERE, "REBLIND_V4X_RULE.json")
INSTANCE_FORMAT = "r6-reblind-v4x-instance/1"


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


# ============================================================================================ prepare
def prepare(a):
    rule, rule_sha = read_json(a.rule)
    out = os.path.abspath(os.path.expanduser(a.out))
    why = outside_git(out)
    if why:
        raise ReblindError("REFUSED: " + why + " (the instance holds the sealed map: keep it outside every git tree)")
    if os.path.exists(out) and os.listdir(out):
        raise ReblindError(f"REFUSED: {out} exists and is not empty")
    reg_path = os.path.abspath(os.path.expanduser(a.registration))
    F, fsha = read_json(reg_path)
    if fsha != a.registration_sha256.strip().lower():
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
    pins = F["pins"]
    RF = load_verified(os.path.join(R6, "w10_tools/referee/referee.py"), pins["w10_tools/referee/referee.py"], "rb_referee")
    po = F["job_b_pub_order"]
    PO = load_verified(os.path.join(R6, po["module_file"]), po["module_sha256"], "rb_pub_order")
    view_rel = pin_key_with(F, F["analyst"]["analyst_view_sha256"])
    allow_rel = pin_key_with(F, F["analyst"]["allowlist_sha256"])
    view, _ = read_json(os.path.join(R6, view_rel))
    allow, _ = read_json(os.path.join(R6, allow_rel))
    man_rel = "w8_hdirect/qasm/manifest.json"
    man, msha = read_json(os.path.join(R6, man_rel))
    if msha != pins[man_rel]:
        raise ReblindError("REFUSED: operator manifest differs from its pin")
    src = rule["inputs"]["source_sealed_map"]
    sp = os.path.join(R6, src["file"])
    if sha_f(sp) != src["sha256"]:
        raise ReblindError("REFUSED: the source sealed map differs from the rule's sha256")
    old = RF.load_sealed(sp)                                              # referee code reads the sealed map
    scheme = rule["draws"]
    alphabet, length = "ABCDEFGHJKLMNPQRSTUVWXYZ", 8
    roles_rb = ("target", "kat", "kf")
    # ---------------------------------------------------------------- old IDs by role, checks of the sealed map
    by_role = {r: [] for r in roles_rb}
    for j in F["jobs"]:
        for p in j["pubs"]:
            if p["role"] in roles_rb and p["id"] not in by_role[p["role"]]:
                by_role[p["role"]].append(p["id"])
    key_of = {}
    for r in roles_rb:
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
    # ---------------------------------------------------------------- exposed IDs
    pat = re.compile(r"\b[A-Z0-9]{6,8}\b")
    exposed = set(by_role["target"] + by_role["kat"] + by_role["kf"])
    for rel in [x for x in rule["inputs"]["exposed_id_sources"] if x != "the registration"]:
        p = os.path.join(R6, rel)
        if os.path.exists(p):
            harvest_ids(read_json(p)[0], pat, exposed)
    harvest_ids(F, pat, exposed)
    # ---------------------------------------------------------------- draws (OS CSPRNG)
    n_new = sum(len(v) for v in by_role.values())
    new_ids = set()
    while len(new_ids) < n_new:
        x = "".join(secrets.choice(alphabet) for _ in range(length))
        if x not in exposed:
            new_ids.add(x)
    pool = sorted(new_ids)
    secrets.SystemRandom().shuffle(pool)                                   # random split of the drawn IDs over roles
    new = {}
    i = 0
    for r in roles_rb:
        new[r] = sorted(pool[i:i + len(by_role[r])])
        i += len(by_role[r])
    sysrand = secrets.SystemRandom()
    keys_t = list(tkeys)
    sysrand.shuffle(keys_t)                                                # sigma: uniform bijection
    keys_k = sorted(F["kat_key_set"])
    sysrand.shuffle(keys_k)
    assign = {}
    for nid, k in zip(new["target"], keys_t):
        assign[nid] = ("target", k)
    for nid, k in zip(new["kat"], keys_k):
        assign[nid] = ("kat", k)
    assign[new["kf"][0]] = ("kf", None)
    old_by_rolekey = {(r, key_of[c]): c for r in roles_rb for c in by_role[r]}
    seed = PO.new_seed()
    salt = secrets.token_bytes(32)
    # ---------------------------------------------------------------- circuits (operator side)
    mfiles = {c["id"]: c for c in man["circuits"]}
    rx = re.compile(r"(?m)^// file id: (?P<id>[A-Za-z0-9]+)$")
    circuits, man_rows = {}, []
    for nid in sorted(assign):
        r, k = assign[nid]
        oid = old_by_rolekey[(r, k)]
        row = mfiles[oid]
        p = os.path.join(R6, "w8_hdirect", row["file"])
        txt = open(p, encoding="utf-8").read()
        if sha_b(txt.encode()) != row["sha256"]:
            raise ReblindError("REFUSED: a delivered circuit differs from the operator manifest")
        hits = rx.findall(txt)
        if hits != [oid]:
            raise ReblindError("REFUSED: a delivered circuit lacks exactly one '// file id:' line")
        nt = rx.sub(f"// file id: {nid}", txt)
        circuits[nid] = nt
        man_rows.append(dict(id=nid, file=f"circuits/{nid}.qasm", sha256=sha_b(nt.encode()), role=r))
    opman = {k: v for k, v in man.items() if k != "circuits"}
    opman.update(note="OPERATOR manifest of a re-blinded instance (reblind_v4x; per-ID circuit hashes: never publish "
                      "before the final verdict)", circuits=man_rows)
    opman_b = dump_bytes(opman)
    # ---------------------------------------------------------------- sealed map, view, allow-list, registration
    smap = dict(format="r6-reblind-v4x-sealed/1", circuits={nid: dict(role=r, key=k) for nid, (r, k) in sorted(assign.items())})
    D = copy.deepcopy(F)
    for j in D["jobs"]:
        for r in roles_rb:
            pos = [ix for ix, p in enumerate(j["pubs"]) if p["role"] == r]
            if len(pos) != len(new[r]) and pos:
                raise ReblindError("REFUSED: a job lists a different number of PUBs of one role than the registration")
            for ix, nid in zip(pos, new[r]):
                j["pubs"][ix]["id"] = nid
    b_ids = [p["id"] for j in D["jobs"] if j["name"] == po["job"] for p in j["pubs"]]
    com_order = PO.commitment(seed, b_ids)
    seed_obj = {"side": "REFEREE (sealed)", "pub_order": {"seed": seed, "commitment_sha256": com_order}}
    smap_b = dump_bytes(smap)
    tag = rule["commitment_scheme"]["tag"].encode()
    com_map = sha_b(tag + salt + canonical(json.loads(smap_b.decode())))
    v2 = copy.deepcopy(view)
    v2["target_ids"], v2["kat_ids"], v2["kf_id"] = new["target"], new["kat"], new["kf"][0]
    view_b = dump_bytes(v2)
    al2 = copy.deepcopy(allow)
    for m in al2["fixed_members"]:
        if m["file"] == "analyst_view.json":
            m["sha256"] = sha_b(view_b)
            m["source"] = "INSTANCE:public/analyst_view.json"
    allow_b = dump_bytes(al2)
    D["analyst"]["analyst_view_sha256"] = sha_b(view_b)
    D["analyst"]["allowlist_sha256"] = sha_b(allow_b)
    D["job_b_pub_order"]["registered_ids_sha256"] = PO.ids_digest(b_ids)
    D["job_b_pub_order"]["commitment_sha256"] = com_order
    D["reblinding"] = dict(
        format=TOOL, derived_from_sha256=fsha, rule_file=os.path.relpath(a.rule, R6) if a.rule.startswith(R6) else
        os.path.basename(a.rule), rule_sha256=rule_sha, tool_sha256=sha_f(os.path.abspath(__file__)), created_utc=utc(),
        analyst_view_sha256=sha_b(view_b), allowlist_sha256=sha_b(allow_b), operator_manifest_sha256=sha_b(opman_b),
        sealed_map_commitment_sha256=com_map, commitment_scheme=rule["commitment_scheme"],
        job_b_pub_order_commitment_sha256=com_order, n_reblinded={r: len(new[r]) for r in roles_rb},
        statement="derived instance of the frozen registration (REBLIND_V4X_RULE.json): only IDs, ID-derived hashes, "
                  "the sealed-map and Job B order commitments and this block differ (derive_check.py); sigma is a "
                  "uniformly random bijection drawn with the OS CSPRNG; the sealed material is outside the repository")
    D_b = dump_bytes(D)
    # ---------------------------------------------------------------- leak checks of the public part (before writing)
    public_text = (D_b + view_b + allow_b).decode()
    leaks = [x for x in (by_role["target"] + by_role["kat"] + by_role["kf"]) if x in public_text]
    leaks += [r["sha256"] for r in man_rows if r["sha256"] in public_text]
    for j in D["jobs"]:
        for r in roles_rb:
            ids_r = [p["id"] for p in j["pubs"] if p["role"] == r]
            if ids_r != sorted(ids_r):
                leaks.append(f"unsorted {r} block")
            for p in j["pubs"]:
                if set(p) - {"id", "role", "shots"}:
                    leaks.append("extra PUB field")
    if leaks:
        raise ReblindError(f"REFUSED: the public part would carry linkage ({len(leaks)} finding(s))")
    # ---------------------------------------------------------------- write (sealed first, mode 0600 / 0700)
    os.makedirs(out, exist_ok=True)
    os.chmod(out, 0o700)
    for d in ("referee_sealed", "operator", "operator/circuits", "public"):
        os.makedirs(os.path.join(out, d), exist_ok=True)
        os.chmod(os.path.join(out, d), 0o700 if d != "public" else 0o755)
    write_new(os.path.join(out, "referee_sealed", "sealed_map.json"), smap_b, 0o600)
    write_new(os.path.join(out, "referee_sealed", "commitment_secret.json"),
              dump_bytes(dict(side="REFEREE (sealed)", salt_hex=salt.hex(), tag=rule["commitment_scheme"]["tag"])), 0o600)
    write_new(os.path.join(out, "referee_sealed", "pub_order_seed.json"), dump_bytes(seed_obj), 0o600)
    for nid, t in circuits.items():
        write_new(os.path.join(out, "operator", "circuits", f"{nid}.qasm"), t.encode(), 0o600)
    write_new(os.path.join(out, "operator", "manifest.json"), opman_b, 0o600)
    write_new(os.path.join(out, "public", "campaign_reblinded.json"), D_b, 0o644)
    write_new(os.path.join(out, "public", "analyst_view.json"), view_b, 0o644)
    write_new(os.path.join(out, "public", "analyst_allowlist.json"), allow_b, 0o644)
    com_txt = (f"derived registration sha256 {sha_b(D_b)}\nderived from {fsha}\nsealed map commitment {com_map}\n"
               f"job B order commitment {com_order}\nrule sha256 {rule_sha}\ncreated {D['reblinding']['created_utc']}\n")
    write_new(os.path.join(out, "public", "COMMITMENTS.txt"), com_txt.encode(), 0o644)
    inst = dict(format=INSTANCE_FORMAT, tool=TOOL, base_registration=dict(file=reg_path if not reg_path.startswith(R6)
                                                                          else os.path.relpath(reg_path, R6), sha256=fsha),
                derived_registration="public/campaign_reblinded.json", derived_sha256=sha_b(D_b),
                public=dict(analyst_view="public/analyst_view.json", allowlist="public/analyst_allowlist.json",
                            commitments="public/COMMITMENTS.txt"),
                operator=dict(manifest="operator/manifest.json", base="operator"),
                referee=dict(sealed_map="referee_sealed/sealed_map.json", secret="referee_sealed/commitment_secret.json",
                             seed="referee_sealed/pub_order_seed.json"))
    write_new(os.path.join(out, "INSTANCE.json"), dump_bytes(inst), 0o644)
    print(json.dumps(dict(instance=out, derived_registration_sha256=sha_b(D_b), derived_from=fsha,
                          n_reblinded={r: len(new[r]) for r in roles_rb}, sealed_map_commitment=com_map,
                          job_b_order_commitment=com_order,
                          next="publish public/campaign_reblinded.json, analyst_view.json, analyst_allowlist.json and "
                               "COMMITMENTS.txt; run derive_check.py --instance (public) and --referee; then "
                               "s0_preflight.py --instance with the derived sha256 read back from the public copy"),
                     indent=1))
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
