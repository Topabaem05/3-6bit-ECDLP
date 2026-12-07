"""c0_hashes.py -- recompute every sha256 that THEOREM_v4_2.md cites (prefix...suffix form) and the registration pins.
Read-only; no sealed file is opened."""
import hashlib, json, os, re, sys
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
DOC = os.path.join(R6, "w14_campaign_v4_2/theory/THEOREM_v4_2.md")
cites = {  # file -> (prefix, suffix) as written in the document
 "w6_rigorous/THEOREM.md": ("44a1393c", "a53c64"), "w9_rules3/THEOREM_v4.md": ("7d8ba066", "8ac077"),
 "w13_campaign_v4_1/campaign_v4_1.json": ("ef50bd3b", "4a56487"), "w9_rules3/rule_s_v3.py": ("b1f699dd", "72fc9"),
 "w9_rules3/prereg_rule_s_v3.json": ("f579e5e8", "7d297d"), "w10_tools/analyst/analyst.py": ("08e870bb", "74f191"),
 "w13_campaign_v4_1/protocol/kfg_v41.py": ("e4ecfae1", "14f4"), "w13_campaign_v4_1/protocol/pub_order_v41.py": ("83cbd021", "264d"),
 "w14_campaign_v4_2/rule/RULE_V42_NOTE.md": ("4857ba1e", "203a"), "w14_campaign_v4_2/rule/rule_v42_extras.py": ("62f4793d", "43fe"),
 "w12_hw_package/secrets/reblind.py": ("017bbe53", "d656"), "w14_campaign_v4_2/package/secrets/reblind_v4x.py": ("5a939ec4", "48ca"),
 "w14_campaign_v4_2/package/secrets/REBLIND_V4X_RULE.json": ("380ca6be", "f791"),
 "w14_campaign_v4_2/rule/out/r2_stress.json": ("499dc825", "6d7a"), "w14_campaign_v4_2/rule/out/r2_honest.json": ("7442ddce", "0b9b"),
 "w14_campaign_v4_2/theory_work/B/b2_perm_tail.py": ("90cc8966", "bbd44e"), "w14_campaign_v4_2/theory_work/B/out/b2_perm_tail.json": ("cead6d52", "dc41d05a"),
 "w14_campaign_v4_2/theory_work/B/b1_dup_block.py": ("2ef4c248", "772278"), "w14_campaign_v4_2/theory_work/B/out/b1_dup_block.json": ("1c9c7410", "7f6819"),
 "w14_campaign_v4_2/theory_work/B/b1b_negative.py": ("b2abeacf", "f14d71"), "w14_campaign_v4_2/theory_work/B/out/b1b_negative.json": ("3140846c", "fe12b"),
 "w14_campaign_v4_2/theory_work/M/m1_editor_checks.py": ("efb5ca74", "9472a"), "w14_campaign_v4_2/theory_work/M/out/m1_editor_checks.json": ("30f61458", "05ac1"),
}
def sha(p):
    return hashlib.sha256(open(os.path.join(R6, p), "rb").read()).hexdigest()
out = {"doc_sha256": hashlib.sha256(open(DOC, "rb").read()).hexdigest(), "cited": {}, "pins_mismatch": []}
for f, (a, b) in cites.items():
    h = sha(f); out["cited"][f] = dict(sha256=h, ok=h.startswith(a) and h.endswith(b))
reg = json.load(open(os.path.join(R6, "w13_campaign_v4_1/campaign_v4_1.json")))
for k, v in list(reg["pins"].items()) + list(reg["design_screens"].items()):
    if sha(k) != v:
        out["pins_mismatch"].append(k)
out["rule_canonical_ok"] = (hashlib.sha256(json.dumps(json.load(open(os.path.join(R6, "w9_rules3/prereg_rule_s_v3.json")))["rule"],
                            sort_keys=True, separators=(",", ":")).encode()).hexdigest() == reg["rule"]["rule_canonical_sha256"])
out["all_cited_ok"] = all(v["ok"] for v in out["cited"].values())
print(json.dumps({k: v for k, v in out.items() if k != "cited"}))
json.dump(out, open(sys.argv[1], "w"), indent=1)
