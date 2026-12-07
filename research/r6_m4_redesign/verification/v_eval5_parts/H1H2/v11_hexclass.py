"""v11_hexclass.py -- own classification of EVERY 64-hex value in the public files of a derived instance
(public/campaign_reblinded.json, analyst_view.json, analyst_allowlist.json, COMMITMENTS.txt, INSTANCE.json).

Classes (own recomputation): F (a value already in the frozen registration text); FILE (sha256 of the frozen
registration, of a public instance file, of the registered rule / tool / check); IDS (own sha256 of the public Job B ID
list); SALTED (one of the four registered commitments, OPENED here by leak-scan code with its sealed 32-byte salt /
256-bit seed -- the opening proves the value is keyed; nothing is printed).  Anything else = UNCLASSIFIED (fails).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def main(inst):
    reg0 = V.sha_f(V.REG)
    F_raw = V.read_bytes(V.REG)
    F = json.loads(F_raw)
    pub = {rel: V.read_bytes(os.path.join(inst, rel)) for rel in
           ("public/campaign_reblinded.json", "public/analyst_view.json", "public/analyst_allowlist.json",
            "public/COMMITMENTS.txt", "INSTANCE.json")}
    D = json.loads(pub["public/campaign_reblinded.json"])
    rb = D["reblinding"]
    rd = F["reblind_derivation"]
    f_hex = V.hex64_in(F_raw.decode())
    file_hex = {V.sha_b(F_raw): "frozen registration"}
    for rel, b in pub.items():
        file_hex[V.sha_b(b)] = rel
    for k in ("rule", "tool", "check"):
        file_hex[V.sha_f(os.path.join(V.R6, rd[f"{k}_file"]))] = f"registered {k}"
    b_ids = [p["id"] for j in D["jobs"] if j["name"] == F["job_b_pub_order"]["job"] for p in j["pubs"]]
    ids_hex = {V.sha_b(json.dumps(b_ids, separators=(",", ":")).encode())}
    # open the salted commitments (leak-scan code; sealed bytes stay in memory)
    tags = rb["commitment_scheme"]["tags"]
    opened = {}
    for which, mp, sp in (("sigma", "referee_sigma/sigma_map.json", "referee_sigma/sigma_secret.json"),
                          ("psi", "referee_psi/psi_map.json", "referee_psi/psi_secret.json")):
        m = V.load_json(os.path.join(inst, mp))
        sec = V.load_json(os.path.join(inst, sp))
        salt = bytes.fromhex(sec["salt_hex"])
        opened[which] = dict(ok=hashlib.sha256(tags[which].encode() + salt + canon(m)).hexdigest() ==
                             rb[f"{which}_commitment_sha256"], salt_bytes=len(salt))
    sec = V.load_json(os.path.join(inst, "operator", "manifest_secret.json"))
    salt = bytes.fromhex(sec["salt_hex"])
    opened["operator_manifest"] = dict(ok=hashlib.sha256(tags["operator_manifest"].encode() + salt + V.read_bytes(
        os.path.join(inst, "operator", "manifest.json"))).hexdigest() == rb["operator_manifest_commitment_sha256"],
        salt_bytes=len(salt))
    po = F["job_b_pub_order"]
    mp = os.path.join(V.R6, po["module_file"])
    assert V.sha_f(mp) == po["module_sha256"]
    spec = importlib.util.spec_from_file_location("v11_po", mp)
    PO = importlib.util.module_from_spec(spec)
    exec(compile(V.read_bytes(mp), mp, "exec"), PO.__dict__)
    seed = V.load_json(os.path.join(inst, "referee_psi", "pub_order_seed.json"))["pub_order"]["seed"]
    opened["job_b_order"] = dict(ok=PO.commitment(seed, b_ids) == rb["job_b_pub_order_commitment_sha256"] ==
                                 D["job_b_pub_order"]["commitment_sha256"], seed_bits=len(bytes.fromhex(seed)) * 8)
    salted = {rb["sigma_commitment_sha256"], rb["psi_commitment_sha256"], rb["operator_manifest_commitment_sha256"],
              rb["job_b_pub_order_commitment_sha256"]}
    counts = {"F": 0, "FILE": 0, "IDS": 0, "SALTED": 0, "UNCLASSIFIED": 0}
    per_file = {}
    for rel, b in pub.items():
        for h in sorted(V.hex64_in(b.decode())):
            c = "F" if h in f_hex else ("FILE" if h in file_hex else ("IDS" if h in ids_hex else (
                "SALTED" if h in salted else "UNCLASSIFIED")))
            counts[c] += 1
            per_file.setdefault(rel, {}).setdefault(c, 0)
            per_file[rel][c] += 1
    res = dict(registration_sha256_start=reg0, counts=counts, per_file=per_file, openings=opened,
               ok=counts["UNCLASSIFIED"] == 0 and all(v["ok"] for v in opened.values()) and
               all(v.get("salt_bytes", 32) == 32 for v in opened.values()),
               registration_sha256_end=V.sha_f(V.REG))
    p, s = V.dump(res, "v11_hexclass.json")
    print(json.dumps(res, indent=1))
    print("->", p, s)


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
