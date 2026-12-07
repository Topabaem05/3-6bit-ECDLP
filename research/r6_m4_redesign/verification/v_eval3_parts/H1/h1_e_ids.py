"""h1_e_ids.py -- V-eval3 / H1: new random IDs, no key information in names / headers / listing order.

Keys of files are determined IN MEMORY ONLY (delivered ops JSON == compiler output for exactly one Q = [d]G; the
same files' QASM == compiler output was shown in h1_a_trace T3).  Only aggregated statistics are written.
"""
import collections
import glob
import itertools
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1lib as H  # noqa: E402


def spearman(a, b):
    ra = np.argsort(np.argsort(a))
    rb = np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def main():
    out = {}
    man = json.load(open(os.path.join(H.W8, "qasm", "manifest.json")))
    ids = [c["id"] for c in man["circuits"]]
    roles = {c["id"]: c["role"] for c in man["circuits"]}
    # ---------------- format / uniqueness / novelty
    pat = re.compile(r"^W8[A-Z0-9]{4}$")
    alphabet = set("".join(i[2:] for i in ids))
    others = collections.Counter()
    for f in glob.glob(os.path.join(H.ROOT, "**", "*.qasm"), recursive=True):
        if os.path.dirname(f) == os.path.join(H.W8, "qasm"):
            continue
        others[os.path.splitext(os.path.basename(f))[0]] += 1
    ld = json.load(open(os.path.join(H.W8, "ldirect", "manifest.json")))
    ld_ids = [c["id"] for c in ld["circuits"]] if "circuits" in ld else []
    old_style = [i for i in ids if re.match(r"^(T|K|L|LK)\d+$", i)]
    out["ids"] = dict(n=len(ids), roles=dict(collections.Counter(roles.values())),
                      format_ok=all(pat.match(i) for i in ids), distinct=len(set(ids)) == len(ids),
                      reused_from_other_qasm_files=sorted(set(ids) & set(others)),
                      overlap_with_ldirect_ids=sorted(set(ids) & set(ld_ids)),
                      previous_id_styles_seen=sorted({re.sub(r"\d+$", "##", k_) for k_ in others
                                                      if not k_.startswith(("H-", "L-", "W8"))}),
                      old_style_ids=old_style, char_alphabet_size_observed=len(alphabet))
    # ---------------- headers
    hdr = []
    body_names = []
    for i in ids:
        txt = open(os.path.join(H.W8, "qasm", i + ".qasm")).read().splitlines()
        com = [l for l in txt if l.strip().startswith("//")]
        hdr.append(com)
    first2 = {tuple(c[:2]) for c in hdr}
    third_ok = sum(1 for i, c in zip(ids, hdr) if len(c) == 3 and c[2] == "// file id: " + i)
    other_lines = sum(len(c) - 3 for c in hdr)
    keyish = []
    for c in hdr:
        for l in c[:2]:
            for pt in H.POINTS[1:]:
                for s in ("(%d,%d)" % pt, "(%d, %d)" % pt, "[%d, %d]" % pt, "[%d,%d]" % pt):
                    if s in l:
                        keyish.append(s)
    out["headers"] = dict(identical_first_two_lines=len(first2) == 1, header_text=list(first2)[0] if len(first2) == 1
                          else None, file_id_line_ok=third_ok, extra_comment_lines=other_lines,
                          point_coordinates_in_shared_header=sorted(set(keyish)),
                          note="the only per-file comment is the file id line")
    # ---------------- ops json files: only ops, equal content
    sys.path.insert(0, H.W8)
    import importlib.util
    spec = importlib.util.spec_from_file_location("ch_ids", os.path.join(H.W8, "compile_hdirect.py"))
    CH = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(CH)
    comp = {d: CH.compile_public(7, 2, 6, H.G0, H.ec_mul(d, H.G0))["ops"] for d in range(1, 11)}

    def norm(o):
        if o[0] == "if":
            return ("if", tuple(o[1]), [norm(x) for x in o[2]])
        if o[0] == "measure":
            return ("measure", o[1], tuple(o[2]))
        return tuple(o)
    keys = {}
    ops_fields = collections.Counter()
    for i in ids:
        j = json.load(open(os.path.join(H.W8, "ops", i + ".json")))
        if isinstance(j, dict):
            ops_fields.update(j.keys())
            lst = j.get("ops")
        else:
            ops_fields["<list>"] += 1
            lst = j
        o = [norm(x) for x in lst]
        m = [d for d in comp if [norm(x) for x in comp[d]] == o]
        if roles[i] != "kf":
            keys[i] = m[0] if len(m) == 1 else None
    out["ops_json"] = dict(top_level_fields=dict(ops_fields),
                           targets_kats_matching_one_compile=sum(1 for v in keys.values() if v is not None))
    # ---------------- ID / key independence (aggregated only)
    tg = [i for i in ids if roles[i] == "target"]
    kt = [i for i in ids if roles[i] == "kat"]
    tk = [keys[i] for i in tg]
    contains = sum(1 for i in tg if str(keys[i]) in i[2:])          # 4-char random suffix only ("W8" prefix excluded)
    from math import comb
    ALPH_N = 32                                                         # alphabet size stated by the producer (no 0/1)
    p1 = 1 - (1 - 1 / ALPH_N) ** 4
    n_poss = sum(1 for i in tg if 2 <= keys[i] <= 9)                    # keys 1, 10 cannot appear (no '0'/'1')
    p_tail = sum(comb(n_poss, k_) * p1 ** k_ * (1 - p1) ** (n_poss - k_) for k_ in range(contains, n_poss + 1))
    # chance level: probability an ID of 4 chars from the alphabet contains a given digit string
    rho_sorted = spearman(np.argsort(tg), tk) if False else spearman(list(range(len(tg))),
                                                                    [keys[i] for i in sorted(tg)])
    # permutation p-value of |rho| (exact enumeration over 10! is large; use 200k random permutations)
    rng = np.random.default_rng(7)
    ref = np.array(sorted(tk))
    null = np.array([abs(spearman(list(range(10)), rng.permutation(ref))) for _ in range(20000)])
    p_rho = float((null >= abs(rho_sorted) - 1e-12).mean())
    out["id_key_independence"] = dict(
        id_suffix_contains_own_key_digit_consistent_with_chance=bool(p_tail > 0.01),
        expected_matches_by_chance=round(n_poss * p1, 3),
        alphabet_has_digits_0_1=any(ch in "01" for i in ids for ch in i[2:]),
        id_order_vs_key_rank_correlation_not_significant=bool(p_rho > 0.01),

        note="exact correlation value and per-ID data deliberately not written")
    # ---------------- listing orders are key-independent (alphabetical)
    av = json.load(open(os.path.join(H.W8, "analyst_view.json")))
    av4 = json.load(open(os.path.join(H.W11, "analyst_view.json")))
    cv4 = json.load(open(os.path.join(H.W11, "campaign_v4.json")))
    jobB = [p["id"] for j in cv4["jobs"] if j["name"] == "B" for p in j["pubs"] if p["role"] == "target"]
    out["listing_orders"] = dict(
        manifest_sorted_by_id=ids == sorted(ids),
        analyst_view_targets_sorted=av.get("target_ids") == sorted(av.get("target_ids", [])),
        analyst_view_v4_targets_sorted=av4["target_ids"] == sorted(av4["target_ids"]),
        campaign_v4_jobB_targets_sorted=jobB == sorted(jobB),
        campaign_v4_ids_equal_manifest=sorted(set(p["id"] for j in cv4["jobs"] for p in j["pubs"]
                                                  if p["role"] in ("target", "kat", "kf"))) == sorted(ids),
        analyst_view_v4_kat_ids_equal=sorted(av4["kat_ids"]) == sorted(kt), analyst_view_v4_kf_ok=av4["kf_id"] ==
        [i for i in ids if roles[i] == "kf"][0])
    # ---------------- text leak scan of non-sealed, non-circuit files (ID next to its key / Q)
    scan_files = [os.path.join(H.W11, n) for n in ("campaign_v4.json", "analyst_view.json",
                                                    "analyst_allowlist_v4.json", "campaign_v4.sha256")]
    for root in (H.W8,):
        for f in glob.glob(os.path.join(root, "**", "*"), recursive=True):
            if not os.path.isfile(f) or "referee_sealed" in f or "__pycache__" in f:
                continue
            if f.endswith((".npz", ".npy", ".pyc")):
                continue
            if os.path.dirname(f) in (os.path.join(H.W8, "qasm"), os.path.join(H.W8, "ops")) and \
                    not f.endswith("manifest.json"):
                continue
            scan_files.append(f)
    hits = collections.Counter()
    id_mentions = collections.Counter()
    for f in scan_files:
        try:
            txt = open(f, encoding="utf-8").read()
        except Exception:  # noqa: BLE001
            continue
        for i, d in keys.items():
            if i not in txt:
                continue
            id_mentions[os.path.relpath(f, H.ROOT)] += 1
            Q = H.ec_mul(d, H.G0)
            for line in txt.splitlines():
                if i not in line:
                    continue
                cand = ["(%d, %d)" % Q, "(%d,%d)" % Q, "[%d, %d]" % Q, "[%d,%d]" % Q, "d=%d" % d, "d = %d" % d,
                        "key %d" % d, "key=%d" % d, '"key": %d' % d, '"key_d": %d' % d, "k=%d" % d]
                if any(c in line for c in cand):
                    hits[os.path.relpath(f, H.ROOT)] += 1
    out["leak_scan"] = dict(files_scanned=len(scan_files), files_mentioning_target_or_kat_ids=dict(id_mentions),
                            lines_with_id_and_own_key_or_Q=dict(hits))
    with open(os.path.join(HERE, "out", "h1_e_ids.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
