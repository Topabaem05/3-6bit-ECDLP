"""h2_05_leak_controls.py -- V-eval4 / H2: positive / negative controls of the own leak detector (h2leak.py).

FAKE IDs ('WQ....', never a registered ID) and FAKE keys drawn in memory; control files are written to the scratchpad
and deleted.  Positive controls must be flagged with the expected check; negative controls must stay clean.
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h2lib as L  # noqa: E402
import h2leak as D  # noqa: E402
import h2truth as T  # noqa: E402

SCR = "/private/tmp/claude-501/s/460337186513/scratchpad/h2_leakctl"
ALPH = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def fake_truth(rng):
    ids = set()
    while len(ids) < 13:
        ids.add("WQ" + "".join(ALPH[int(x)] for x in rng.integers(0, len(ALPH), 4)))
    ids = sorted(ids)
    perm = rng.permutation(ids).tolist()
    targets, kats, kf = sorted(perm[:10]), sorted(perm[10:12]), perm[12]
    keys = dict(zip(targets, rng.permutation(np.arange(1, 11)).tolist()))
    keys.update(dict(zip(kats, rng.permutation([2, 3]).tolist())))
    keys[kf] = None
    roles = {i: "target" for i in targets} | {i: "kat" for i in kats} | {kf: "kf"}
    cz = {i: (330 if keys[i] is None else 300 + 7 * min(keys[i], 11 - keys[i])) for i in ids}
    fsha = {i: secrets.token_hex(32) for i in ids}
    lk = {d: T.key_law(d, +1) for d in range(1, 11)}
    pts = {d: T.mul(d) for d in range(1, 11)}
    reg = targets + kats + [kf]
    return D.Truth(roles, {i: (int(k) if k else None) for i, k in keys.items()}, cz, fsha, lk, pts, reg)


def main():
    rng = np.random.default_rng(int.from_bytes(secrets.token_bytes(8), "big"))
    if os.path.exists(SCR):
        shutil.rmtree(SCR)
    os.makedirs(SCR)
    tr = fake_truth(rng)
    tg, keyed = tr.targets, tr.keyed
    by_key = sorted(tg, key=lambda i: tr.keys[i])
    files = {}

    def put(name, content):
        p = os.path.join(SCR, name)
        with open(p, "w") as fh:
            fh.write(content if isinstance(content, str) else json.dumps(content, indent=1))
        files[name] = p
        return name

    pos = {}
    pos[put("p01_explicit.json", {i: {"key": tr.keys[i], "role": tr.roles[i]} for i in keyed})] = "J1"
    pos[put("p02_list_objects.json", [{"id": i, "d_hat": tr.keys[i]} for i in tg])] = "J1"
    pos[put("p03_parallel.json", {"ids": tg, "keys": [tr.keys[i] for i in tg]})] = "J2"
    pos[put("p04_reverse.json", {str(tr.keys[i]): {"circuit": i} for i in tg})] = "J3"
    pos[put("p05_per_id_law.json", {i: (0.9 * tr.key_laws[tr.keys[i]] + 0.1 / 256).tolist() for i in tg})] = "J4"
    pos[put("p06_per_id_cz.json", {i: {"cz_total": tr.cz[i]} for i in keyed})] = "J5"
    pos[put("p07_path_sha.json", {f"w8_hdirect/qasm/{i}.qasm": next(iter(tr.file_sha[i])) for i in tr.ids})] = "J5"
    pos[put("p08_idlist_key_order.json", {"targets": by_key})] = "O1"
    pos[put("p09_dict_insertion_key_order.json", {i: "ok" for i in by_key})] = "O1"
    pos[put("p10_text_lines.md", "\n".join(f"- circuit {i}: certified {tr.keys[i]} after cycle checks" for i in tg))] = "T1"
    pos[put("p11_table.md", "| ID | d |\n|:--|--:|\n" + "\n".join(f"| {i} | {tr.keys[i]} |" for i in tg) + "\n")] = "T2"
    pos[put("p12_idless_keys.json", {"per_target": [tr.keys[i] for i in tg]})] = "S1"
    pos[put("p13_idless_cz_text.md", "per target CZ: [" + ", ".join(str(tr.cz[i]) for i in tg) + "]\n")] = "S1"
    vals = {k: round(float(rng.uniform(0.1, 0.9)), 5) for k in range(1, 11)}
    put("p14a_key_order.json", {"eta_by_key": [vals[k] for k in range(1, 11)]})
    pos[put("p14b_id_order.json", {"eta_per_target": [vals[tr.keys[i]] for i in tg]})] = "P1"
    pos[put("p15_text_first_appearance.md", "Run log\n" + "\n".join(f"{i} done" for i in by_key) + "\n")] = "O1"
    one = tg[0]
    pos[put("p16_one_phrase.md", f"note: {one} -> key {tr.keys[one]}\n")] = "T1_key_phrase"
    pos[put("p17_sha_text.txt", "\n".join(f"{next(iter(tr.file_sha[i]))}  qasm/{i}.qasm" for i in tr.ids) + "\n")] = "C1"
    pos[put("p18_cz_order.json", {"order": sorted(keyed, key=lambda i: (tr.cz[i], i))})] = "O1"
    pos[put("p19_points.json", {i: list(tr.points[tr.keys[i]]) for i in tg})] = "J6"
    pos[put("p20_minus_d.json", {i: {"k": (11 - tr.keys[i]) % 11} for i in tg})] = "J1"

    neg = []
    neg.append(put("n01_registration_like.json", {"jobs": [{"name": "B", "pubs": [{"id": i, "role": tr.roles[i], "shots": 8192}
                                                                                 for i in tr.registered_order]}]}))
    neg.append(put("n02_key_order_table.md", "| key | eta |\n|--:|--:|\n" + "\n".join(f"| {k} | {vals[k]} |" for k in range(1, 11)) + "\n"))
    neg.append(put("n03_sorted_ids.json", {"target_ids": tg, "kat_ids": tr.kats, "kf_id": [i for i in tr.ids if tr.roles[i] == "kf"][0]}))
    neg.append(put("n04_text_sorted.md", "\n".join(f"{i}: shots 8192, cycles 4" for i in tg)))
    neg.append(put("n05_neutral.json", {i: {"role": tr.roles[i], "ma": 4, "mb": 4} for i in tr.ids}))
    while True:
        sh = rng.permutation(tg).tolist()
        ks = [tr.keys[i] for i in sh]
        czs = [tr.cz[i] for i in sh]
        if all(abs(D.kendall([D.FUNCS[f](k) for k in ks])) < 0.5 for f in D.FUNCS) and czs != sorted(czs) and czs != sorted(czs, reverse=True):
            break
    neg.append(put("n06_random_order.json", {"order": sh}))
    neg.append(put("n07_one_to_ten.json", {"keys": list(range(1, 11))}))
    neg.append(put("n08_table_shots.md", "| ID | shots |\n|:--|--:|\n" + "\n".join(f"| {i} | 8192 |" for i in tg) + "\n"))

    # run: every file alone, plus the cross-file permutation test over all control files together
    out = {}
    allseq = []
    for name, p in files.items():
        f, s = [], []
        D.scan_bytes(tr, name, open(p, "rb").read(), f, s)
        D.seq_direct_checks(tr, s, f)
        allseq += s
        out[name] = f
    pf = []
    D.permutation_test(tr, allseq, pf)
    for x in pf:
        out[x["file"]].append(x)
    rows = {}
    for name, want in pos.items():
        got = [x for x in out[name] if x["severity"] in ("LEAK", "REVIEW", "CIRCUIT_LINK")]
        ok = any(x["check"].startswith(want) for x in got)
        rows[name] = dict(kind="positive", expect=want, ok=ok, got=sorted({f"{x['check']}:{x['severity']}" for x in got}))
    for name in neg:
        got = [x for x in out[name] if x["severity"] in ("LEAK", "REVIEW", "CIRCUIT_LINK")]
        rows[name] = dict(kind="negative", ok=not got, got=sorted({f"{x['check']}:{x['severity']}" for x in got}))
    npos = sum(r["ok"] for r in rows.values() if r["kind"] == "positive")
    nneg = sum(r["ok"] for r in rows.values() if r["kind"] == "negative")
    res = dict(script="h2_05_leak_controls.py", positives=f"{npos}/{len(pos)}", negatives_clean=f"{nneg}/{len(neg)}",
               rows=rows, note="fake IDs (WQ....) and fake keys in memory; files deleted")
    L.dumpj(res, "h2_05_leak_controls.json")
    shutil.rmtree(SCR, ignore_errors=True)
    for k, r in rows.items():
        print(f"  {k:34s} {r['kind']:8s} {'OK ' if r['ok'] else 'BAD'} {r['got']}")
    print("positives detected", res["positives"], "| negatives clean", res["negatives_clean"])


if __name__ == "__main__":
    main()
