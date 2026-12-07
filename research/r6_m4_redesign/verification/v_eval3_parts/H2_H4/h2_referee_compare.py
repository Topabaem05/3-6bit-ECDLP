"""h2_referee_compare.py -- FINAL referee comparison (the only step of this part that opens a sealed file).

Compares the in-memory truth used by the own leak search (noiseless simulation of the delivered QASM files) with X1's
sealed manifest.  Output: AGGREGATED agreement counts only (no ID, no key, no pairing).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I h2_referee_compare.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h24lib as L  # noqa: E402


def main():
    M, _, stats = L.derive_roles_keys()
    with open(os.path.join(L.R6, "w11_campaign_v4", "campaign_v4.json")) as fh:
        C = json.load(fh)
    roles = {p["id"]: p["role"] for j in C["jobs"] for p in j["pubs"] if p["role"] != "cal"}
    with open(os.path.join(L.R6, "w8_hdirect", "referee_sealed", "sealed_manifest.json")) as fh:
        S = json.load(fh)
    circ = S.get("circuits", S)
    sealed = {}
    for cid, v in circ.items():
        k = v.get("key") if isinstance(v, dict) else v
        sealed[str(cid)] = dict(role=v.get("role") if isinstance(v, dict) else None, key=None if k in (None, 0, "") else int(k))
    ids = sorted(set(M) | set(sealed))
    n_key = sum(1 for c in ids if c in M and c in sealed and
                ((M[c] == "KF" and sealed[c]["key"] is None) or (M[c] != "KF" and M[c] == sealed[c]["key"])))
    n_role = sum(1 for c in ids if c in sealed and roles.get(c) == sealed[c]["role"])
    own_role_cls = sum(1 for c in ids if c in M and ((M[c] == "KF") == (roles.get(c) == "kf")))
    target_keys = sorted(M[c] for c in M if roles.get(c) == "target")
    kat_keys = sorted(M[c] for c in M if roles.get(c) == "kat")
    out = dict(n_ids_own=len(M), n_ids_sealed=len(sealed), n_ids_union=len(ids),
               n_key_agree_own_vs_sealed=n_key, n_role_agree_campaign_vs_sealed=n_role,
               n_kf_classification_agree_own_vs_campaign=own_role_cls,
               targets_cover_keys_1_to_10=target_keys == list(range(1, 11)), kat_key_set=kat_keys,
               kat_key_set_equals_registered=kat_keys == sorted(C["kat_key_set"]),
               own_simulation=dict((k, float(v) if v is not None else None) for k, v in stats.items()),
               note="aggregated only; the sealed file was read once, here, for this comparison")
    L.dumpj(out, os.path.join(HERE, "out", "h2_referee_compare.json"))
    print(json.dumps(out))


if __name__ == "__main__":
    main()
