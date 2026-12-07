"""t8: FINAL referee comparison (the only step that opens the sealed map, read-only, in memory).
Compares the own noiseless key determination of every delivered circuit with the sealed key and role, and checks that
the sealed roles agree with the campaign roles.  Reports aggregated counts only (no ID, no key per ID).
Writes out/t8_final_referee.json."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402

camp = json.load(open(H.CAMPAIGN))
sealed = json.load(open(os.path.join(H.ROOT, "w8_hdirect", "referee_sealed", "sealed_manifest.json")))["circuits"]
roles = {}
for j in camp["jobs"]:
    for p in j["pubs"]:
        if p["role"] != "cal":
            roles[p["id"]] = p["role"]
agree_key = agree_role = n = 0
kf_ok = False
for cid, role in roles.items():
    ops = H.load_qasm_ops(os.path.join(H.QASM_DIR, cid + ".qasm"))
    P, _ = H.law_of_ops(ops, "noiseless")
    s = sealed[cid]
    agree_role += int(s["role"] == role)
    if role == "kf":
        kf_ok = bool(s.get("key") in (None, 0)) and H.tvd(P, H.product_law(P)) < 1e-12
        continue
    k = int(np.argmin([H.tvd(P, H.ideal_law(j)) for j in range(1, 11)])) + 1
    agree_key += int(k == int(s["key"]))
    n += 1
kat_keys = sorted(int(sealed[c]["key"]) for c, r in roles.items() if r == "kat")
tgt_keys = sorted(int(sealed[c]["key"]) for c, r in roles.items() if r == "target")
res = dict(circuits_compared=n, own_noiseless_key_equals_sealed_key=agree_key, sealed_role_equals_campaign_role=agree_role,
           of_roles=len(roles), kf_sealed_keyless_and_product_law=kf_ok, sealed_kat_keys_sorted=kat_keys,
           sealed_target_keys_cover_1_to_10=tgt_keys == list(range(1, 11)),
           campaign_kat_key_set=camp["kat_key_set"])
json.dump(res, open(os.path.join(H.HERE, "out", "t8_final_referee.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
