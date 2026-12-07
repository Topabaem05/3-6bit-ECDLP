"""h2_06_hash_recovery.py -- V-eval4 / H2: is a per-ID circuit-file sha256 (as found in an in-progress verifier's
snapshot file) enough to recover the key with PUBLIC material only?  For every keyed registered ID and every candidate
key d = 1..10 the public, pinned compiler (w8_hdirect/compile_hdirect.py, executed here only as a test instrument after
its sha256 check) compiles Q = [d]G with the delivery header + 'file id: <ID>' line; the candidate whose text hash equals
the ID's file hash is the recovered key.  IN MEMORY ONLY: the output holds counts, never an ID -> key relation.
"""
import hashlib
import importlib.util
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h2lib as L  # noqa: E402
import h2truth as T  # noqa: E402

c, sha = L.registration()
rel = "w8_hdirect/compile_hdirect.py"
p = L.ab(rel)
assert L.sha_f(p) == c["pins"][rel]
spec = importlib.util.spec_from_file_location("compile_hdirect_instrument", p)
CH = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CH)
man = L.loadj(L.ab("w8_hdirect/qasm/manifest.json"))
texts = {}
for d in range(1, 11):
    texts[d] = CH.compile_public(7, 2, 6, (1, 3), T.mul(d))["ops"]
n_keyed = n_unique = n_correct = 0
for m in man["circuits"]:
    if m["role"] == "kf":
        continue
    n_keyed += 1
    fsha = L.sha_f(os.path.join(L.ab("w8_hdirect"), m["file"]))
    hits = [d for d in range(1, 11)
            if hashlib.sha256(CH.emit_qasm3(texts[d], CH.HEADER + ["file id: " + m["id"]]).encode()).hexdigest() == fsha]
    n_unique += int(len(hits) == 1)
    if len(hits) == 1:
        P, _ = T.simulate(open(os.path.join(L.ab("w8_hdirect"), m["file"])).read())
        n_correct += int(T.tvd(P, T.key_law(hits[0], +1)) < 1e-9)
res = dict(script="h2_06_hash_recovery.py", registration_sha256=sha, n_keyed_ids=n_keyed,
           n_ids_whose_file_hash_identifies_one_key=n_unique, n_identified_key_correct=n_correct,
           meaning="a public per-ID file-hash list plus the public compiler recovers the key of that many IDs")
L.dumpj(res, "h2_06_hash_recovery.json")
print(res)
