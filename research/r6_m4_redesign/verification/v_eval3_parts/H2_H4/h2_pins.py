"""h2_pins.py -- H2 (registration): verify every sha256 pin of campaign_v4.json and prereg v3 against the files on disk.

Own code (V-eval3 part H2_H4).  Reads producer files only as data (bytes / JSON / regex over source text); imports no
producer module.  Output: out/h2_pins.json (paths, expected/actual hashes, match flags; no ID -> key data).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I h2_pins.py
"""
import ast
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h24lib as L  # noqa: E402

R6 = L.R6
W11 = os.path.join(R6, "w11_campaign_v4")


def chk(rows, what, path, expected, group):
    p = os.path.join(R6, path) if not os.path.isabs(path) else path
    if not os.path.exists(p):
        rows.append(dict(group=group, what=what, path=L.rel(p), expected=expected, actual=None, exists=False, match=False))
        return False
    act = L.sha256_file(p)
    rows.append(dict(group=group, what=what, path=L.rel(p), expected=expected, actual=act, exists=True,
                     match=(act == expected)))
    return act == expected


def embedded_constants(path):
    """Module-level NAME = "64 hex" assignments of a Python source file (parsed with ast, not executed)."""
    with open(path) as fh:
        tree = ast.parse(fh.read())
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            if re.fullmatch(r"[0-9a-f]{64}", node.value.value):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        out[t.id] = node.value.value
    return out


def static_reads(path):
    """Imports and open()/literal file names of a source file (static, for the pin-coverage check)."""
    with open(path) as fh:
        src = fh.read()
    tree = ast.parse(src)
    imports = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imports |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            imports.add((n.module or "").split(".")[0])
    lits = sorted({m for m in re.findall(r"[\"']([\w./-]+\.(?:json|py|qasm|npz|sha256))[\"']", src)})
    return dict(imports=sorted(imports), file_literals=lits, n_open_calls=len(re.findall(r"\bopen\(", src)))


def main():
    """argv: [campaign_path expected_sha256 tag]; default = the current frozen file vs campaign_v4.sha256."""
    rows = []
    if len(sys.argv) >= 4:
        cpath, want, tag = sys.argv[1], sys.argv[2], sys.argv[3]
        published = [want]
    else:
        cpath, tag = os.path.join(W11, "campaign_v4.json"), "current"
        with open(os.path.join(W11, "campaign_v4.sha256")) as fh:
            published = fh.read().split()
    t0_sha = L.sha256_file(cpath)
    with open(cpath, "rb") as fh:
        raw = fh.read()
    C = json.loads(raw.decode())
    rows.append(dict(group="registration", what="campaign file vs published sha256", path=L.rel(cpath),
                     expected=published[0], actual=t0_sha, exists=True, match=t0_sha == published[0]))
    # ---- 1. campaign pins
    for p, h in C["pins"].items():
        chk(rows, "campaign.pins", p, h, "campaign.pins")
    # ---- 2. rule block
    ru = C["rule"]
    for base in ("w9_rules3", "w10_tools/analyst"):
        chk(rows, "campaign.rule.module_sha256", f"{base}/{ru['module_file']}", ru["module_sha256"], "campaign.rule")
        chk(rows, "campaign.rule.prereg_sha256", f"{base}/{ru['prereg_file']}", ru["prereg_sha256"], "campaign.rule")
    with open(os.path.join(R6, "w9_rules3", "prereg_rule_s_v3.json")) as fh:
        PR = json.load(fh)
    can = L.canonical_sha256(PR["rule"])
    rows.append(dict(group="campaign.rule", what="rule_canonical_sha256 = canonical sha256 of prereg['rule'] (own)",
                     path="w9_rules3/prereg_rule_s_v3.json#rule", expected=ru["rule_canonical_sha256"], actual=can,
                     exists=True, match=can == ru["rule_canonical_sha256"]))
    rows.append(dict(group="prereg", what="prereg.rule_canonical_sha256 field = own canonical sha256",
                     path="w9_rules3/prereg_rule_s_v3.json#rule", expected=PR["rule_canonical_sha256"], actual=can,
                     exists=True, match=can == PR["rule_canonical_sha256"]))
    # ---- 3. analyst block
    an = C["analyst"]
    chk(rows, "campaign.analyst.module_sha256", "w10_tools/analyst/" + an["module_file"], an["module_sha256"], "campaign.analyst")
    chk(rows, "campaign.analyst.analyst_view_sha256", "w11_campaign_v4/" + an["analyst_view_file"], an["analyst_view_sha256"],
        "campaign.analyst")
    chk(rows, "campaign.analyst.allowlist_sha256", "w11_campaign_v4/" + an["allowlist_file"], an["allowlist_sha256"],
        "campaign.analyst")
    # ---- 4. design screens
    for p, h in C.get("design_screens", {}).items():
        chk(rows, "campaign.design_screens", p, h, "campaign.design_screens")
    # ---- 5. calibration circuits must be pinned
    cal_cov = {k: (v in C["pins"]) for k, v in C["calibration"]["circuits"].items()}
    # ---- 6. allow-list fixed members
    with open(os.path.join(W11, "analyst_allowlist_v4.json")) as fh:
        AL = json.load(fh)
    for m in AL["fixed_members"]:
        src = m["source"].split(" ")[0]
        chk(rows, f"allowlist_v4.fixed_members[{m['file']}]", src, m["sha256"], "allowlist_v4")
    with open(os.path.join(R6, "w10_tools", "analyst", "ALLOWLIST.json")) as fh:
        AL3 = json.load(fh)
    for m in AL3["fixed_members"]:
        chk(rows, f"w10 ALLOWLIST.fixed_members[{m['file']}]", "w10_tools/analyst/" + m["file"], m["sha256"], "allowlist_w10")
    # ---- 7. embedded constants in the decision code
    emb_rule = embedded_constants(os.path.join(R6, "w9_rules3", "rule_s_v3.py"))
    emb_an = embedded_constants(os.path.join(R6, "w10_tools", "analyst", "analyst.py"))
    emb = dict(rule_s_v3_PREREG_V3_SHA256=emb_rule.get("PREREG_V3_SHA256"),
               analyst_RULE_S_V3_SHA256=emb_an.get("RULE_S_V3_SHA256"),
               analyst_PREREG_V3_SHA256=emb_an.get("PREREG_V3_SHA256"))
    emb_ok = dict(rule_prereg=emb["rule_s_v3_PREREG_V3_SHA256"] == ru["prereg_sha256"],
                  analyst_rule=emb["analyst_RULE_S_V3_SHA256"] == ru["module_sha256"],
                  analyst_prereg=emb["analyst_PREREG_V3_SHA256"] == ru["prereg_sha256"])
    # ---- 8. w9 sha256 side files
    for f in ("prereg_rule_s_v3.sha256", "rule_s_v3.sha256"):
        with open(os.path.join(R6, "w9_rules3", f)) as fh:
            h, name = fh.read().split()[:2]
        chk(rows, f"w9_rules3/{f}", "w9_rules3/" + name, h, "w9_side_files")
    # ---- 9. prereg v3 internal provenance pins (v2 base etc.)
    b = PR["base"]
    chk(rows, "prereg.base.v2_file_sha256", "w6_rigorous/prereg_rule_s.json", b["v2_file_sha256"], "prereg.base")
    chk(rows, "prereg.base.v2_rule_s_py_sha256", "w6_rigorous/rule_s.py", b["v2_rule_s_py_sha256"], "prereg.base")
    with open(os.path.join(R6, "w6_rigorous", "prereg_rule_s.json")) as fh:
        V2 = json.load(fh)
    can2 = L.canonical_sha256(V2["rule"])
    rows.append(dict(group="prereg.base", what="prereg.base.v2_rule_canonical_sha256 (own canonical of v2 rule)",
                     path="w6_rigorous/prereg_rule_s.json#rule", expected=b["v2_rule_canonical_sha256"], actual=can2,
                     exists=True, match=can2 == b["v2_rule_canonical_sha256"]))
    # v3 'rule' vs v2 'rule': only the declared fields may differ
    diff_keys = sorted(k for k in set(PR["rule"]) | set(V2["rule"]) if PR["rule"].get(k) != V2["rule"].get(k))
    ind_diff = sorted(k for k in set(PR["rule"]["independence"]) | set(V2["rule"].get("independence", {}))
                      if PR["rule"]["independence"].get(k) != V2["rule"].get("independence", {}).get(k))
    pv = PR["provenance"]
    chk(rows, "prereg.provenance.rule_s_py_sha256", "w6_rigorous/rule_s.py", pv["rule_s_py_sha256"], "prereg.provenance")
    chk(rows, "prereg.provenance.s1_visfit_sha256", "w6_rigorous/out/s1_visfit.json", pv["s1_visfit_sha256"], "prereg.provenance")
    chk(rows, "prereg.provenance.s2_prereg_sha256", "w6_rigorous/out/s2_prereg.json", pv["s2_prereg_sha256"], "prereg.provenance")
    chk(rows, "prereg.provenance.s2b_round2_sha256", "w6_rigorous/out/s2b_prereg_round2.json", pv["s2b_round2_sha256"],
        "prereg.provenance")
    am = PR["amendment"]
    chk(rows, "prereg.amendment.s5c_stress_sha256", "w6_rigorous/out/s5c_stress.json", am["s5c_stress_sha256"],
        "prereg.amendment")
    chk(rows, "prereg.amendment.v1_file_sha256", "w6_rigorous/prereg_rule_s_v1.json", am["v1_file_sha256"], "prereg.amendment")
    # ---- 10. operator-side manifest -> circuit files; lib side file
    with open(os.path.join(R6, "w8_hdirect", "qasm", "manifest.json")) as fh:
        MF = json.load(fh)
    man_rows = []
    for c in MF["circuits"]:                    # operator side: aggregated only (no per-ID hash in the output)
        chk(man_rows, "w8 manifest circuit (operator side)", "w8_hdirect/" + c["file"], c["sha256"], "operator_manifest")
    rows.append(dict(group="operator_manifest", what=f"{len(man_rows)} manifest circuits: sha256 of qasm file == manifest",
                     path="w8_hdirect/qasm/*.qasm (aggregated)", expected=f"{len(man_rows)} matches",
                     actual=f"{sum(r['match'] for r in man_rows)} matches", exists=True,
                     match=all(r["match"] for r in man_rows)))
    with open(os.path.join(R6, "w8_hdirect", "lib", "LIB_SHA256")) as fh:
        lib_txt = fh.read().split()
    chk(rows, "w8 lib/LIB_SHA256", "w8_hdirect/lib/lib_hdirect_T5_by_table.json", lib_txt[0], "w8_lib")
    man_ids = sorted(c["id"] for c in MF["circuits"])
    camp_ids = sorted({p["id"] for j in C["jobs"] for p in j["pubs"] if p["role"] != "cal"})
    # ---- 11. pin coverage: what the decision-path code reads (static)
    dp = {k: static_reads(os.path.join(R6, k)) for k in
          ("w10_tools/analyst/analyst.py", "w9_rules3/rule_s_v3.py", "w10_tools/referee/referee.py",
           "w10_tools/budget/budget.py", "w10_tools/operator/export_shots.py", "w10_tools/referee/circuit_audit.py")}
    repo_imports = {k: [m for m in v["imports"] if os.path.exists(os.path.join(R6, os.path.dirname(k), m + ".py"))]
                    for k, v in dp.items()}
    # code fields of the campaign must point at pinned files
    code_fields = {k: C[k]["code"].split(":")[0] for k in ("gate", "job_b_validity", "outcome_table")}
    code_pinned = {k: v in C["pins"] for k, v in code_fields.items()}
    t1_sha = L.sha256_file(cpath)
    n_bad = sum(not r["match"] for r in rows)
    dec_rows = [r for r in rows if r["group"] in ("registration", "campaign.pins", "campaign.rule", "campaign.analyst",
                                                    "allowlist_v4", "w9_side_files", "prereg")]
    out = dict(
        tag=tag, campaign_file=L.rel(cpath), campaign_sha256_start=t0_sha, campaign_sha256_end=t1_sha, campaign_sha256_published=published[0],
        n_checks=len(rows), n_mismatch=n_bad,
        n_decision_pins=len(dec_rows), n_decision_pin_mismatch=sum(not r["match"] for r in dec_rows),
        mismatches=[r for r in rows if not r["match"]],
        embedded_constants=emb, embedded_constants_agree_with_registration=emb_ok,
        calibration_circuits_pinned=cal_cov, campaign_code_fields_pinned=code_pinned,
        manifest_ids_equal_campaign_ids=man_ids == camp_ids, n_manifest_circuits=len(man_ids),
        rule_v3_vs_v2_changed_rule_keys=diff_keys, rule_v3_vs_v2_changed_independence_keys=ind_diff,
        decision_path_static=dp, decision_path_repo_imports=repo_imports,
        rows=rows)
    L.dumpj(out, os.path.join(HERE, "out", f"h2_pins_{tag}.json"))
    print("campaign sha256 start/end", t0_sha[:12], t1_sha[:12], "published", published[0][:12])
    print("checks", len(rows), "mismatches", n_bad, "| decision pins", len(dec_rows), "mismatch",
          out["n_decision_pin_mismatch"])
    for r in out["mismatches"]:
        print("  MISMATCH", r["group"], r["what"], r["path"], (r["expected"] or "")[:12], (r["actual"] or "-")[:12])
    print("embedded constants agree:", emb_ok, "| cal circuits pinned:", cal_cov, "| code fields pinned:", code_pinned)
    print("manifest ids == campaign ids:", out["manifest_ids_equal_campaign_ids"], "| v3 vs v2 changed rule keys:",
          diff_keys, "independence:", ind_diff)
    print("repo imports of decision code:", repo_imports)


if __name__ == "__main__":
    main()
