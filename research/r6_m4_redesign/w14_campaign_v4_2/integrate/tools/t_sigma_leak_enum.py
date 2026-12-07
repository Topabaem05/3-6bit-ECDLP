"""t_sigma_leak_enum.py -- w14 PART integrate, regression test for V-theory42 code finding B-1 (THEOREM_v4_2 section B4
requirements 6, 7): can sigma be recovered from the PUBLIC files of a re-blinded instance by enumerating assignments?

Attacker model (the repository is auto-pushed): the attacker has the public files of the instance (derived
registration, analyst view, allow-list, COMMITMENTS.txt), the exposed v4.1 circuits / operator manifest / sealed map
(w8_hdirect, in the repository) and the source of both re-blind tool versions.  For EVERY assignment (10! target
bijections x 2! KAT bijections = 7,257,600) it computes every unkeyed digest the tools could publish:
  * sha256 of the operator manifest (dump and canonical form; v1 and v2 'note' text),
  * sha256 of the joint sealed map (v1 format), of the v2 SIGMA map and PSI map (dump and canonical form),
and it checks per ID the sha256 of every candidate circuit text (old circuit with the ID line replaced).  A digest
found among the 64-hex values of the public files recovers the assignment.  Prefix-sharing DFS over the slots in the
order the bytes are hashed (sha256 state copies), split over worker processes by the first target slot.

  $PY -I -B tools/t_sigma_leak_enum.py --instance <dir> [--workers 8] [--json out.json]
         [--check-sealed]   # negative control only: compare a recovered assignment with the instance's sealed map
                            # (read through the pinned referee load_sealed: leak-scan code, never printed)
Prints counts only (no ID, no key).
"""
import argparse
import hashlib
import itertools
import json
import os
import re
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
INTEG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(INTEG, "chain", "secrets"))
import reblind_v4x as RB  # noqa: E402  (helpers only: canonical, dump_bytes, norm/ID line regex, R6)

NOTE_V1 = ("OPERATOR manifest of a re-blinded instance (reblind_v4x; per-ID circuit hashes: never publish "
           "before the final verdict)")
NOTE_V2 = ("OPERATOR manifest of a re-blinded instance (reblind_v4x v2; per-ID circuit hashes: operator "
           "side only, never published before the final verdict; its public trace is the SALTED "
           "operator_manifest_commitment_sha256)")
G = {}


def public_hexes(inst_dir, inst, extra_dirs=()):
    """64-hex values of the instance's public files plus every file of the given extra public directories (e.g. a
    run workspace's publish/ directory: RUN_FILES.sha256, probe / pre-job reports, gate file, commitments, shot hashes,
    submission record, dupblock, outcome)."""
    files = [os.path.join(inst_dir, f) for f in (inst["derived_registration"], inst["public"]["analyst_view"],
                                                 inst["public"]["allowlist"], inst["public"]["commitments"])]
    for d in extra_dirs:
        for dp, _dn, fs in os.walk(d):
            files += [os.path.join(dp, f) for f in sorted(fs)]
    t = "".join(open(f, encoding="utf-8", errors="ignore").read() for f in files)
    return set(RB.HEX64.findall(t)), len(files)


def placeholder_template(obj_fn, slots, form, quoted):
    """Bytes of obj_fn(placeholder per slot) split into pieces around the slots (in byte order)."""
    ph = {s: f"@@SLOT{i:02d}@@" for i, s in enumerate(slots)}
    b = (RB.dump_bytes if form == "dump" else RB.canonical)(obj_fn(ph))
    text = b.decode("utf-8")
    order = sorted(slots, key=lambda s: text.index(ph[s]))
    pieces, rest = [], text
    for s in order:
        tok = f'"{ph[s]}"' if quoted else ph[s]
        a, rest = rest.split(tok, 1)
        pieces.append(a.encode("utf-8"))
    pieces.append(rest.encode("utf-8"))
    return order, pieces


def build_templates(inst_dir):
    inst = json.load(open(os.path.join(inst_dir, "INSTANCE.json")))
    D = json.load(open(os.path.join(inst_dir, inst["derived_registration"])))
    bfile = inst["base_registration"]["file"]
    F = json.load(open(bfile if os.path.isabs(bfile) else os.path.join(RB.R6, bfile)))
    roles = {}
    for j in D["jobs"]:
        for p in j["pubs"]:
            if p["role"] in RB.ROLES_RB:
                roles[p["id"]] = p["role"]
    # exposed base material (the attacker's inputs)
    reg_old = {p["id"]: p["role"] for j in F["jobs"] for p in j["pubs"] if p["role"] in RB.ROLES_RB}
    RF = RB.load_verified(os.path.join(RB.R6, "w10_tools/referee/referee.py"), F["pins"]["w10_tools/referee/referee.py"],
                          "enum_referee")
    old = RF.load_sealed(os.path.join(RB.R6, "w8_hdirect/referee_sealed/sealed_manifest.json"))
    man = json.load(open(os.path.join(RB.R6, "w8_hdirect/qasm/manifest.json")))
    old_text = {}
    for c in man["circuits"]:
        if c["id"] in reg_old:
            old_text[(reg_old[c["id"]], old[c["id"]]["key"])] = open(os.path.join(RB.R6, "w8_hdirect", c["file"]),
                                                                     encoding="utf-8").read()
    keys = {r: sorted({k for (rr, k) in old_text if rr == r}, key=lambda x: -1 if x is None else x)
            for r in RB.ROLES_RB}
    nids = sorted(roles)
    circ_hash = {}
    for nid in nids:
        r = roles[nid]
        for k in keys[r]:
            t = RB.FILE_ID.sub(f"// file id: {nid}", old_text[(r, k)])
            circ_hash[(nid, k)] = hashlib.sha256(t.encode()).hexdigest()
    base_man = {k: v for k, v in man.items() if k != "circuits"}
    templates = []

    def opman_fn(note):
        def f(ph):
            o = dict(base_man)
            o.update(note=note, circuits=[dict(id=n, file=f"circuits/{n}.qasm", sha256=ph[n], role=roles[n])
                                          for n in nids])
            return o
        return f

    for note_name, note in (("v1", NOTE_V1), ("v2", NOTE_V2)):
        for form in ("dump", "canonical"):
            order, pieces = placeholder_template(opman_fn(note), nids, form, quoted=False)
            templates.append(dict(name=f"operator_manifest_{note_name}_{form}", order=order, pieces=pieces,
                                  value="circuit_hash", ids=order))

    def map_fn(fmt, which, extra=None):
        def f(ph):
            o = dict(format=fmt)
            if extra:
                o.update(extra)
            o["circuits"] = {n: dict(role=roles[n], key=ph[n]) for n in nids if roles[n] in which}
            return o
        return f

    for form in ("dump", "canonical"):
        sl = [n for n in nids]
        order, pieces = placeholder_template(map_fn("r6-reblind-v4x-sealed/1", RB.ROLES_RB), sl, form, quoted=True)
        templates.append(dict(name=f"joint_map_v1_{form}", order=order, pieces=pieces, value="key", ids=order))
        sl = [n for n in nids if roles[n] == "target"]
        order, pieces = placeholder_template(map_fn("r6-reblind-v4x-sigma/1", ("target",), dict(
            seal="SIGMA (target assignment; opened only by the final verdict)")), sl, form, quoted=True)
        templates.append(dict(name=f"sigma_map_v2_{form}", order=order, pieces=pieces, value="key", ids=order))
        sl = [n for n in nids if roles[n] in ("kat", "kf")]
        order, pieces = placeholder_template(map_fn("r6-reblind-v4x-psi/1", ("kat", "kf"), dict(
            seal="PSI (KAT keys + key-free KF; read by gate / validity / audit)")), sl, form, quoted=True)
        templates.append(dict(name=f"psi_map_v2_{form}", order=order, pieces=pieces, value="key", ids=order))
    return dict(inst=inst, roles=roles, keys=keys, circ_hash=circ_hash, templates=templates, nids=nids)


def slot_value(T, nid, k):
    if T["value"] == "circuit_hash":
        return G["circ_hash"][(nid, k)].encode()
    return b"null" if k is None else str(k).encode()


def dfs(T, idx, h, used, pub, found, assign):
    order, pieces = T["order"], T["pieces"]
    if idx == len(order):
        if h.hexdigest() in pub:
            found.append(dict(assign))
        return 1
    nid = order[idx]
    r = G["roles"][nid]
    n = 0
    for k in G["keys"][r]:
        if (r, k) in used:
            continue
        h2 = h.copy()
        h2.update(slot_value(T, nid, k) + pieces[idx + 1])
        used.add((r, k))
        assign[nid] = k
        n += dfs(T, idx + 1, h2, used, pub, found, assign)
        used.discard((r, k))
        del assign[nid]
    return n


def worker(args):
    ti, first_key = args
    T = G["templates"][ti]
    order = T["order"]
    nid0 = order[0]
    r0 = G["roles"][nid0]
    h = hashlib.sha256(T["pieces"][0])
    h.update(slot_value(T, nid0, first_key) + T["pieces"][1])
    found = []
    n = dfs(T, 1, h, {(r0, first_key)}, G["pub"], found, {nid0: first_key})
    return ti, n, found


def init(state):
    G.update(state)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--instance", required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--json", default=None)
    ap.add_argument("--check-sealed", action="store_true")
    ap.add_argument("--extra-public", action="append", default=[], help="extra public directory (e.g. $WS/publish)")
    a = ap.parse_args(argv)
    t0 = time.time()
    inst_dir = os.path.abspath(a.instance)
    st = build_templates(inst_dir)
    pub, n_files = public_hexes(inst_dir, st["inst"], a.extra_public)
    per_id_hits = sum(1 for v in st["circ_hash"].values() if v in pub)
    state = dict(roles=st["roles"], keys=st["keys"], circ_hash=st["circ_hash"], templates=st["templates"], pub=pub)
    G.update(state)
    jobs = []
    for ti, T in enumerate(st["templates"]):
        r0 = st["roles"][T["order"][0]]
        jobs += [(ti, k) for k in st["keys"][r0]]
    with Pool(a.workers, initializer=init, initargs=(state,)) as pool:
        res = pool.map(worker, jobs, chunksize=1)
    rows = {}
    recovered = []
    for ti, n, found in res:
        T = st["templates"][ti]
        r = rows.setdefault(T["name"], dict(n_assignments=0, n_matches=0))
        r["n_assignments"] += n
        r["n_matches"] += len(found)
        recovered += [(T["name"], f) for f in found]
    n_t = sum(1 for v in st["roles"].values() if v == "target")
    n_k = sum(1 for v in st["roles"].values() if v == "kat")
    import math
    expect_full = math.factorial(n_t) * math.factorial(n_k)
    out = dict(format="w14-integrate-sigma-leak-enum/1", instance_format=st["inst"].get("format"),
               n_public_files=n_files, n_public_hex=len(pub), per_id_circuit_hash_hits=per_id_hits,
               templates=rows, expected_assignments_joint=expect_full,
               every_assignment_enumerated=all(
                   r["n_assignments"] == (expect_full if not name.startswith(("sigma", "psi")) else
                                          (math.factorial(n_t) if name.startswith("sigma") else math.factorial(n_k)))
                   for name, r in rows.items()),
               n_recovered=len(recovered), sigma_recoverable=bool(recovered) or per_id_hits > 0,
               sec=round(time.time() - t0, 1))
    if a.check_sealed and recovered:
        # leak-scan code: compare with the instance's sealed map through the pinned referee loader (never printed)
        D = json.load(open(os.path.join(inst_dir, st["inst"]["derived_registration"])))
        RF = RB.load_verified(os.path.join(RB.R6, "w10_tools/referee/referee.py"),
                              D["pins"]["w10_tools/referee/referee.py"], "enum_referee2")
        ref = st["inst"].get("referee") or {}
        sp = ref.get("sealed_map") or (st["inst"].get("sigma") or {}).get("map")
        sealed = RF.load_sealed(os.path.join(inst_dir, sp))
        out["recovered_equals_sealed"] = all(all(sealed[n]["key"] == k for n, k in f.items()) for _n, f in recovered)
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))
    _ = itertools, re
    return 0


if __name__ == "__main__":
    sys.exit(main())
