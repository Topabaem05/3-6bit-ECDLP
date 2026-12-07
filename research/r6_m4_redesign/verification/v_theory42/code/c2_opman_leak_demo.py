"""c2_opman_leak_demo.py -- SYNTHETIC demonstration (no repository circuit, manifest or sealed file is read).

reblind_v4x.py (w14 package, sha256 5a939ec4...) publishes in the derived registration
  reblinding.operator_manifest_sha256 = sha256(dump_bytes(opman))
where opman lists, for every NEW ID (sorted), sha256(old circuit text of (role, key) with only the '// file id:' line
replaced by the new ID).  No salt.  This script rebuilds that construction (same dump_bytes, same row layout, same
loop order) on synthetic circuit texts and shows that the published hash plus the public new IDs and the (exposed)
old circuits determine sigma by exhaustive search over the 10! x 2! assignments."""
import hashlib, itertools, json, secrets, sys, time

def dump_bytes(obj):                       # verbatim from reblind_v4x.py
    return (json.dumps(obj, indent=1, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
def sha_b(b):
    return hashlib.sha256(b).hexdigest()

alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ"
def nid():
    return "".join(secrets.choice(alphabet) for _ in range(8))

# synthetic 'old' circuits: one per (role, key); texts are public in the real setting (auto-pushed repository)
old = {("target", k): f"OPENQASM 3.0;\n// file id: OLD{k:02d}\n" + ("// body %d\n" % k) * 300 for k in range(1, 11)}
old.update({("kat", k): old[("target", k)].replace(f"OLD{k:02d}", f"OLDK{k}") for k in (2, 3)})
old[("kf", None)] = "OPENQASM 3.0;\n// file id: OLDKF\n" + "// kf\n" * 300
base_manifest = {"format": "synthetic-manifest/1", "note": "public fields of the operator manifest"}

ids = set()
while len(ids) < 13:
    ids.add(nid())
pool = sorted(ids); secrets.SystemRandom().shuffle(pool)
new = {"target": sorted(pool[:10]), "kat": sorted(pool[10:12]), "kf": sorted(pool[12:])}
keys_t = list(range(1, 11)); secrets.SystemRandom().shuffle(keys_t)
keys_k = [2, 3]; secrets.SystemRandom().shuffle(keys_k)

def rows_for(assign):
    rows = []
    for n in sorted(assign):
        r, k = assign[n]
        t = old[(r, k)]
        import re
        nt = re.sub(r"(?m)^// file id: (?P<id>[A-Za-z0-9]+)$", f"// file id: {n}", t)
        rows.append(dict(id=n, file=f"circuits/{n}.qasm", sha256=sha_b(nt.encode()), role=r))
    return rows

def opman_hash(assign):
    opman = dict(base_manifest)
    opman.update(note="OPERATOR manifest of a re-blinded instance (reblind_v4x; per-ID circuit hashes: never publish "
                      "before the final verdict)", circuits=rows_for(assign))
    return sha_b(dump_bytes(opman))

true_assign = {n: ("target", k) for n, k in zip(new["target"], keys_t)}
true_assign.update({n: ("kat", k) for n, k in zip(new["kat"], keys_k)})
true_assign[new["kf"][0]] = ("kf", None)
published = opman_hash(true_assign)        # what the derived registration publishes

# attacker: precompute per-(ID, role, key) row strings, then search all assignments
import re
def row_hash(n, r, k):
    nt = re.sub(r"(?m)^// file id: (?P<id>[A-Za-z0-9]+)$", f"// file id: {n}", old[(r, k)])
    return sha_b(nt.encode())
RH = {(n, "target", k): row_hash(n, "target", k) for n in new["target"] for k in range(1, 11)}
RH.update({(n, "kat", k): row_hash(n, "kat", k) for n in new["kat"] for k in (2, 3)})
RH[(new["kf"][0], "kf", None)] = row_hash(new["kf"][0], "kf", None)
allids = sorted(new["target"] + new["kat"] + new["kf"])
t0 = time.time(); found = None; tried = 0
for kk in itertools.permutations((2, 3)):
    for perm in itertools.permutations(range(1, 11)):
        a = dict(zip(new["target"], (("target", k) for k in perm)))
        a.update(zip(new["kat"], (("kat", k) for k in kk)))
        a[new["kf"][0]] = ("kf", None)
        rows = [dict(id=n, file=f"circuits/{n}.qasm", sha256=RH[(n,) + a[n]], role=a[n][0]) for n in allids]
        opman = dict(base_manifest)
        opman.update(note="OPERATOR manifest of a re-blinded instance (reblind_v4x; per-ID circuit hashes: never publish "
                          "before the final verdict)", circuits=rows)
        tried += 1
        if sha_b(dump_bytes(opman)) == published:
            found = a; break
    if found:
        break
dt = time.time() - t0
res = dict(published_hash=published, assignments_tried=tried, seconds=round(dt, 1),
           recovered_sigma_equals_true=(found == true_assign), search_space=3628800 * 2)
print(json.dumps(res))
json.dump(res, open(sys.argv[1], "w"), indent=1)
