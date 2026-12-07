"""pb4_cited.py -- re-read the PART B cited simulation numbers and sha256 values (read-only).

Reads w14_campaign_v4_2/rule/out/r2_stress.json, r2_honest.json and hashes the theory_work/B files.  Writes only the
output path.  Usage: python -I -B pb4_cited.py <r6_m4_redesign dir> out/pb4_cited.json
"""
import hashlib
import json
import os
import sys


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main(r6, outpath):
    W = os.path.join(r6, "w14_campaign_v4_2")
    res = {"checks": {}}
    fails = []

    def chk(name, ok, detail=None):
        res["checks"][name] = dict(ok=bool(ok), detail=detail)
        if not ok:
            fails.append(name)

    # sha256 table of B5 and cited pins
    pins = {
        "theory/THEOREM_v4_2.md": ("2c9eb27e", "df1459"),
        "theory_work/B/b2_perm_tail.py": ("90cc8966", "bbd44e"),
        "theory_work/B/out/b2_perm_tail.json": ("cead6d52", "dc41d05a"),
        "theory_work/B/b1_dup_block.py": ("2ef4c248", "772278"),
        "theory_work/B/out/b1_dup_block.json": ("1c9c7410", "7f6819"),
        "theory_work/B/b1b_negative.py": ("b2abeacf", "f14d71"),
        "theory_work/B/out/b1b_negative.json": ("3140846c", "fe12b"),
        "rule/RULE_V42_NOTE.md": ("4857ba1e", "203a"),
        "rule/rule_v42_extras.py": ("62f4793d", "43fe"),
        "rule/out/r2_stress.json": ("499dc825", "6d7a"),
        "rule/out/r2_honest.json": ("7442ddce", "0b9b"),
        "package/secrets/reblind_v4x.py": ("5a939ec4", "48ca"),
        "package/secrets/REBLIND_V4X_RULE.json": ("380ca6be", "f791"),
        "theory_work/M/m1_editor_checks.py": ("efb5ca74", "9472a"),
        "theory_work/M/out/m1_editor_checks.json": ("30f61458", "05ac1"),
    }
    got = {}
    ok = True
    mism = []
    for rel, (a, b) in pins.items():
        h = sha(os.path.join(W, rel))
        got[rel] = h
        if not (h.startswith(a) and h.endswith(b)):
            mism.append({"file": rel, "doc": a + "..." + b, "actual": h})
        ok &= h.startswith(a) and h.endswith(b)
    res["sha256_mismatches"] = mism
    dc = sha(os.path.join(W, "package/secrets/derive_check.py"))
    res["derive_check_py_sha256"] = dc
    h12 = sha(os.path.join(r6, "w12_hw_package/secrets/reblind.py"))
    got["w12_hw_package/secrets/reblind.py"] = h12
    ok &= h12.startswith("017bbe53") and h12.endswith("d656")
    chk("sha256_citations", ok, got)

    st = json.load(open(os.path.join(W, "rule/out/r2_stress.json")))
    rows = {(r["name"], r["setting"]): r for r in st["rows"]}

    def row(name_prefix, setting):
        c = [r for (n, s), r in rows.items() if n.startswith(name_prefix) and s == setting]
        assert len(c) == 1, (name_prefix, setting, len(c))
        return c[0]

    doc_tab = [  # (prefix, setting, trials, reported, f41, f42, strict, removed_false, removed_correct)
        ("positive control: copy eps=0.20 on targets only", "K-median", 1000, 1000, 1000, 0, 0, 5003, 1000),
        ("T: copy eps=0.30", "K-median", 2000, 2000, 2000, 0, 0, 18000, 2000),
        ("T: copy eps=0.20", "K-layered", 2000, 2000, 2000, 0, 0, 18000, 2000),
        ("T: mirror eps=0.20", "K-median", 2000, 2000, 2000, 0, 0, 10011, 2000),
        ("T: mirror eps=0.30", "K-median", 2000, 2000, 2000, 0, 0, 18000, 2000),
        ("T: mul10 eps=0.3725", "K-median", 2000, 2000, 175, 0, 0, 181, 175),
        ("T: mul10 eps=0.4725", "K-good", 2000, 2000, 532, 0, 0, 560, 532),
        ("T: map:2,8 eps=0.45", "K-median", 2000, 2000, 3, 0, 0, 3, 3),
        ("slot: copy eps=0.20 on Job B slots 0-4", "K-median", 4000, 1297, 1180, 0, 0, 2254, 1180),
        ("slot: copy eps=0.20 on Job B slots 0-9", "K-median", 4000, 201, 199, 0, 0, 713, 199),
        ("slot: copy eps=0.30 on Job B slots 0-9", "K-median", 4000, 202, 202, 0, 0, 1312, 202),
        ("slot: copy eps=0.20 on Job B slots 0-9", "K-layered", 4000, 208, 208, 0, 0, 1326, 208),
        ("slot: mul10 eps=0.4725 on Job B slots 0-9", "K-good", 4000, 674, 111, 0, 0, 114, 111),
        ("H0-const: every target = circuit of key 1", "K-median", 2000, 2000, 2000, 0, 0, 18000, 2000),
        ("wrong-key law", "K-median", 2000, 2000, 2000, 2000, 2000, 0, 0),
        ("C2:", "K-median", 4000, 4000, 3280, 2816, 1763, 1672, 1672),
    ]
    bad = []
    for pre, s, tr, rep, f41, f42, strict, rf, rc in doc_tab:
        r = row(pre, s)
        got_t = (r["trials"], r["n_reported"], r["v41"]["false_cert_campaigns"], r["v42"]["false_cert_campaigns"],
                 r["v42_strict_variant_not_registered"]["false_cert_campaigns"], r["v42"]["false_removed"],
                 r["v42"]["correct_removed"])
        if got_t != (tr, rep, f41, f42, strict, rf, rc):
            bad.append((pre, s, got_t))
    chk("B1_table", not bad, bad)
    c2 = row("C2:", "K-median")
    chk("C2_dup_residual", c2["v42"]["campaigns_with_duplicate"] == 1517 and 2816 - 1763 == 1053, None)
    pv = c2["pvalue_post_block"]["distinct_values"]
    chk("C2_min_p_1_over_90", min(v[1] for v in pv) == 1 / 90, min(v[1] for v in pv))
    common = [r for r in st["rows"] if r["group"] == "common"]
    raw = sum(r["raw"]["false_tables_v41"] for r in common)
    raw42 = sum(r["raw"]["false_tables_v42"] for r in common)
    rep_common = [(r["name"], r["n_reported"]) for r in common if r["n_reported"]]
    chk("common_14_points_raw_46775_to_0", len(common) == 14 and raw == 46775 and raw42 == 0
        and rep_common == [("reset_fail_cross eps=0.50", 119)], dict(n=len(common), raw=raw, rep=rep_common))
    s04 = row("slot: copy eps=0.20 on Job B slots 0-4", "K-median")
    dv = {v[0]: v[2] for v in s04["pvalue_post_block"]["distinct_values"]}
    res["slot_0_4_J_info"] = dict(p_1_over_10fact=dv.get("1/3628800"), p_2_over_10fact=dv.get("1/1814400"),
                                  dup_campaigns=s04["v42"]["campaigns_with_duplicate"],
                                  non_dup_reported=s04["n_reported"] - s04["v42"]["campaigns_with_duplicate"],
                                  note="J and DUP co-occurrence is not counted in r2 aggregates")

    ho = json.load(open(os.path.join(W, "rule/out/r2_honest.json")))
    perm = ho["h0_post_hoc"]["perm"]
    km = [x for x in perm if x["name"] == "H0-perm on honest K-median"][0]
    P = km["pvalue_post_block"]["P_p_le"]
    vals = [P[k]["frac"] for k in ("0.1", "0.05", "1e-2", "1e-3", "1e-4", "1e-6")]
    ex = km["exact_null_check"]["1e-4"]
    chk("H0_perm_Kmedian", vals == [0.0812, 0.0192, 0.0037, 0.0008, 0.00015, 0.0] and ex["observed"] == 3
        and abs(ex["P_X_ge_obs"] - 0.21) < 0.005 and abs(km["mean_false_tables_per_campaign"] - 9.007) < 0.001,
        dict(vals=vals, ex=ex, mean_false=km["mean_false_tables_per_campaign"]))
    res["fails"] = fails
    res["all_ok"] = not fails
    with open(outpath, "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"all_ok": res["all_ok"], "fails": fails, "slot_0_4": res["slot_0_4_J_info"]}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
