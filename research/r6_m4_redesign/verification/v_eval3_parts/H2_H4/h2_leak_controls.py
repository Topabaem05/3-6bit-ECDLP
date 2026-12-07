"""h2_leak_controls.py -- positive / negative controls of the own leak scanner (h2_leak.py), with a FAKE truth.

The controls use invented IDs (W8F...) and invented keys, so no real ID -> key pairing is written anywhere.  Synthetic files
live in a temp dir that is deleted at the end.  Also checks one producer per-key table for insertion order against the
own CZ counts (reports booleans only).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I h2_leak_controls.py
"""
import json
import os
import re
import shutil
import sys
import tempfile
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h24lib as L  # noqa: E402
import h2_leak as S  # noqa: E402

R = 11


def fake_truth(seed=5):
    rng = np.random.default_rng(seed)
    tg = sorted(f"W8F{c}" for c in ["A2B", "C3D", "E4F", "G5H", "J6K", "L7M", "N8P", "Q9R", "S2T", "U3V"])
    kt = ["W8FKA1", "W8FKB2"]                       # sorted; fake keys 3, 2 -> KAT pair in ID order is [3, 2]
    keys = list(rng.permutation(np.arange(1, 11)))
    while keys == sorted(keys):
        keys = list(rng.permutation(np.arange(1, 11)))
    M = {c: int(k) for c, k in zip(tg, keys)}
    M.update({kt[0]: 3, kt[1]: 2, "W8FKF0": "KF"})
    T = types.SimpleNamespace()
    T.M = M
    T.keyed = sorted(c for c in M if M[c] != "KF")
    T.all_ids = sorted(M)
    T.idre = re.compile("|".join(map(re.escape, T.all_ids)))
    T.role = {**{c: "target" for c in tg}, **{c: "kat" for c in kt}, "W8FKF0": "kf"}
    T.kat_ids = set(kt)
    T.f = {c: dict(d=M[c], inv=pow(M[c], -1, R), neg=R - M[c]) for c in T.keyed}
    T.Q = {c: L.ec_mul(M[c]) for c in T.keyed}
    T.cz = {c: 300 + 3 * (M[c] if M[c] != "KF" else 0) for c in M}
    T.hashes = {L.sha256_bytes(c.encode()): c for c in M}
    T.equiv = lambda c, n: [k for k, v in T.f[c].items() if v == n] if c in T.f else []
    T.tg, T.kt = tg, kt
    return T


def ref_orders(T):
    out = {"targets_sorted_id": [T.M[c] for c in T.tg], "targets_plus_kats_sorted_id": [T.M[c] for c in T.tg + T.kt],
           "all_keyed_sorted_id": [T.M[c] for c in T.keyed]}
    kp = [T.M[c] for c in T.kt]
    if kp != sorted(kp):
        out["kat_pair_sorted_id"] = kp
    return out


def run_case(T, name, cls, content, kind):
    fnd = []
    if kind == "json":
        S.scan_json(content, T, name, cls, fnd, ref_orders(T))
        txt = json.dumps(content, indent=1)
        if T.idre.search(txt):
            S.scan_text(txt, T, name, cls, fnd)
    else:
        S.scan_text(content, T, name, cls, fnd)
    return sorted({(f["level"], f["type"]) for f in fnd if f["level"] in ("LEAK", "REVIEW")})


def main():
    T = fake_truth()
    tg, kt = T.tg, T.kt
    by_key = sorted(T.keyed, key=lambda c: T.M[c])
    law = (L.ideal_law(T.M[tg[0]]) * 10000).round().astype(int).ravel().tolist()
    pos = {
        "C01_json_pair": ("public", {"x": {c: {"key": T.M[c], "role": "target"} for c in tg}}, "json"),
        "C02_json_parallel": ("public", {"ids": tg, "keys": [T.M[c] for c in tg]}, "json"),
        "C03_cz_per_id_analyst_visible": ("analyst_visible", {"pubs": [{"id": c, "cz": T.cz[c]} for c in tg]}, "json"),
        "C04_ids_in_key_order": ("public", {"targets": by_key}, "json"),
        "C05_keys_in_sorted_id_order": ("public", {"p_by_key": [T.M[c] for c in tg]}, "json"),
        "C06_text_pairs": ("public", "\n".join(f"circuit {c} -> key {T.M[c]} done" for c in tg), "text"),
        "C07_markdown_table": ("public", "| id | key | N |\n|--|--|--|\n" + "\n".join(f"| {c} | {T.M[c]} | 8192 |" for c in tg),
                               "text"),
        "C08_text_point": ("public", f"file {tg[0]} uses Q = {T.Q[tg[0]]}".replace(" ", " "), "text"),
        "C09_circuit_hash": ("public", "manifest " + [h for h, c in T.hashes.items() if c == tg[1]][0], "text"),
        "C10_kat_pair_in_id_order": ("public", {"kat_ids": kt, "kat_keys": [T.M[c] for c in kt]}, "json"),
        "C11_json_reverse": ("public", {str(T.M[c]): c for c in tg}, "json"),
        "C12_per_id_law": ("public", {tg[0]: {"counts": law}}, "json"),
        "C13_single_strong_pair": ("public", f"note: {tg[3]} (key {T.M[tg[3]]})", "text"),
    }
    neg = {
        "N01_sorted_ids_roles": ("analyst_visible", {"target_ids": tg, "kat_ids": kt, "kat_key_set": [2, 3]}, "json"),
        "N02_per_key_table_key_order": ("public", {"p_by_key_in_key_order": list(range(1, 11)),
                                                   "eta_by_key": [0.09] * 10}, "json"),
        "N03_pub_records": ("analyst_visible", {"jobs": [{"pubs": [{"id": c, "role": "target", "shots": 8192}
                                                                   for c in tg]}]}, "json"),
        "N04_text_decisions_sorted": ("public", "\n".join(f"{c} certified" for c in tg), "text"),
        "N05_role_blocks": ("public", {"pubs": [{"id": c} for c in kt] + [{"id": c} for c in tg]}, "json"),
    }
    res = {}
    for name, (cls, content, kind) in {**pos, **neg}.items():
        res[name] = run_case(T, name, cls, content, kind)
    for name, txt in (("C14_text_list_keys_in_id_order", "p_by_key " + str([T.M[c] for c in tg])),
                      ("C15_table_column_keys_in_id_order",
                       "| k | v |\n" + "\n".join(f"| {T.M[c]} | 0.9 |" for c in tg))):
        f = []
        S.scan_text_perm(txt, T, f, ref_orders(T))
        res[name] = sorted({(x["level"], x["type"]) for x in f})
        pos[name] = None
    f = []
    S.scan_text_perm(str(list(range(1, 11))) + "\n| k |\n" + "\n".join(f"| {k} |" for k in range(1, 11)), T, f, ref_orders(T))
    res["N06_text_key_order_list_and_table"] = sorted({(x["level"], x["type"]) for x in f})
    neg["N06_text_key_order_list_and_table"] = None
    pos_ok = {k: any(lv == "LEAK" or (k == "C13_single_strong_pair" and lv == "REVIEW") for lv, _ in res[k]) for k in pos}
    neg_ok = {k: not res[k] for k in neg}
    # producer per-key CZ table: written in key order?  (own CZ per key from the delivered QASM; booleans only)
    M, cz, _ = L.derive_roles_keys()
    own_key_order = [sorted({cz[c] for c in M if M[c] == d}) for d in range(1, 11)]
    own_key_order = [v[0] if len(v) == 1 else v for v in own_key_order]
    s1 = json.load(open(os.path.join(L.R6, "w8_hdirect", "out", "s1_deliver.json")))
    tab = None
    for k, v in s1.items() if isinstance(s1, dict) else []:
        if k == "cz_by_key_in_key_order":
            tab = v
    if tab is None:
        stack = [s1]
        while stack and tab is None:
            n = stack.pop()
            if isinstance(n, dict):
                for k, v in n.items():
                    if k == "cz_by_key_in_key_order":
                        tab = v
                    else:
                        stack.append(v)
            elif isinstance(n, list):
                stack.extend(n)
    cz_table_check = dict(found=tab is not None, equals_own_key_order=(tab == own_key_order) if tab is not None else None)
    out = dict(positive_controls={k: dict(detected=pos_ok[k], findings=res[k]) for k in pos},
               negative_controls={k: dict(clean=neg_ok[k], findings=res[k]) for k in neg},
               n_positive_detected=sum(pos_ok.values()), n_positive=len(pos),
               n_negative_clean=sum(neg_ok.values()), n_negative=len(neg),
               producer_cz_by_key_table=cz_table_check,
               note="fake IDs / fake keys only; nothing real is paired here")
    L.dumpj(out, os.path.join(HERE, "out", "h2_leak_controls.json"))
    for k in pos:
        print(f"{k:34s} detected={pos_ok[k]}  {res[k]}")
    for k in neg:
        print(f"{k:34s} clean={neg_ok[k]}  {res[k]}")
    print("producer cz_by_key_in_key_order:", cz_table_check)


if __name__ == "__main__":
    main()
