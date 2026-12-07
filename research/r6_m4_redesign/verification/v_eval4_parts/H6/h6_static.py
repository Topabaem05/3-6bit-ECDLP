"""h6_static.py -- static checks of the v4.1 analyst allow-list (H6 verifier; own code).

  * pins: allow-list sha256 = registration pins; every fixed member's source = allow-list sha256 = registration pin(s);
    embedded sha256 constants inside the code files; draft allow-list fixed members = final ones;
  * AST of the four code files: imports, dynamic code, file opens, sys/env manipulation, string constants that look
    like absolute paths or name forbidden material, modulo operations, integer constants, function names;
  * JSON files of the analyst directory: structural scan for anything that pairs a registered ID with a key;
  * sha256 of every allow-list member vs a set of forbidden repository files (key / circuit / law / referee / operator /
    simulator code, circuits, law files) -- equality only;  function-name overlap with forbidden code;
  * sealed directories: names and os.stat sizes ONLY (no content is opened): no allow-list member has a sealed file's
    name or size.
Usage: python -I -B h6_static.py OUT.json
"""
from __future__ import annotations

import ast
import fnmatch
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h6lib as L  # noqa: E402

SEALED_DIRS = [
    os.path.join(L.R6, "w5_campaign/referee_sealed"), os.path.join(L.R6, "w6_ldirect/referee_sealed"),
    os.path.join(L.R6, "w8_hdirect/referee_sealed"), os.path.join(L.R6, "w11_campaign_v4/referee_sealed"),
    os.path.join(L.R6, "w7_campaign/referee_sim"), os.path.join(L.R6, "w13_campaign_v4_1/protocol/referee_sealed"),
    os.path.join(L.SEALED_HOME, "referee_sealed"),
]
FORBIDDEN_PATTERNS = ["*dmsim*.py", "compile_*.py", "kf_build*.py", "referee*.py", "operator*.py", "v41sim.py",
                      "v41lib.py", "prejob*.py", "pub_order*.py", "export*.py", "budget*.py", "leakscan*.py",
                      "decoder*.py", "circuit_audit*.py", "isa_audit*.py", "reblind*.py", "physlib*.py",
                      "stresslib*.py", "*mlib*.py", "*clib*.py", "*m2_mc*.py", "hwmodel*.py", "*.qasm", "*.npz",
                      "*laws*.json", "*sealed*.json", "manifest*.json", "aer*.py", "*sim*.py"]
SKIP_DIRS = {".venv", "__pycache__", ".git", "referee_sealed", "referee_sim", "node_modules"}
SUSPECT_WORDS = ["sealed", "manifest", ".qasm", ".npz", "dmsim", "referee", "qiskit", "scipy", "decoder", "laws",
                 "secret", "seed", "/Users", "/home", "/private", "/tmp", "양자연구", "file://", "r6_m4_redesign"]


def ast_report(path):
    with open(path, "rb") as fh:
        src = fh.read()
    tree = ast.parse(src, filename=path)
    imports, calls, mods, consts, strs, funcs, sysattr = [], {}, [], set(), [], [], []
    parents = {}
    for node in ast.walk(tree):
        for ch in ast.iter_child_nodes(node):
            parents[ch] = node

    def scope(n):
        p = parents.get(n)
        while p is not None and not isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            p = parents.get(p)
        return "module" if p is None else p.name

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                imports.append([a.name, scope(node)])
        elif isinstance(node, ast.ImportFrom):
            imports.append([f"{node.module} ({','.join(a.name for a in node.names)})", scope(node)])
        elif isinstance(node, ast.Call):
            name = ast.unparse(node.func)
            for key in ("open", "compile", "exec", "eval", "__import__", "spec_from_file_location", "exec_module",
                        "module_from_spec", "makedirs", "mkdir", "remove", "unlink", "system", "Popen", "run",
                        "socket", "CDLL", "listdir", "scandir", "walk", "glob", "chdir", "getenv", "putenv"):
                if name == key or name.endswith("." + key):
                    calls.setdefault(name, []).append([node.lineno, scope(node)])
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            if not (isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)):
                mods.append([node.lineno, ast.unparse(node)])
        elif isinstance(node, ast.Constant):
            if isinstance(node.value, int) and not isinstance(node.value, bool):
                consts.add(node.value)
            elif isinstance(node.value, str):
                low = node.value
                hits = [w for w in SUSPECT_WORDS if w.lower() in low.lower()]
                if hits:
                    strs.append([node.lineno, hits, node.value[:120]])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.append(node.name)
        elif isinstance(node, ast.Attribute):
            full = ast.unparse(node)
            if full.startswith(("sys.path", "sys.modules", "os.environ", "sys.meta_path", "sys.path_hooks")):
                sysattr.append([node.lineno, full])
    return dict(sha256=L.sha256_bytes(src), lines=src.count(b"\n"), imports=imports, calls=calls, modulo_ops=mods,
                int_constants=sorted(consts), suspicious_strings=strs, functions=sorted(set(funcs)),
                sys_env_attrs=sysattr)


def json_id_scan(path, ids):
    """Find dicts keyed by a registered ID and (ID, int) pairs in lists; report what the ID is attached to."""
    data = L.load_json(path)
    found = []

    def walk(o, where):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ids:
                    found.append(dict(where=where, kind="dict_key_is_id",
                                      value_type=type(v).__name__,
                                      value_fields=sorted(v.keys()) if isinstance(v, dict) else None,
                                      int_1_10=isinstance(v, int) and 1 <= v <= 10))
                walk(v, where + "/" + str(k))
            vals = [v for v in o.values() if isinstance(v, str) and v in ids]
            if vals:
                found.append(dict(where=where, kind="dict_holds_id", fields=sorted(o.keys())))
        elif isinstance(o, list):
            if len(o) == 2 and any(isinstance(x, str) and x in ids for x in o) and any(isinstance(x, int) for x in o):
                found.append(dict(where=where, kind="id_int_pair"))
            for i, v in enumerate(o):
                walk(v, where + f"[{i}]")

    walk(data, "")
    kinds = {}
    for f in found:
        key = f["kind"] + ":" + ",".join(f.get("fields") or f.get("value_fields") or [f.get("value_type") or ""])
        kinds[key] = kinds.get(key, 0) + 1
    return dict(n_found=len(found), kinds=kinds,
                any_id_to_int_1_10=any(f.get("int_1_10") for f in found),
                any_id_int_pair=any(f["kind"] == "id_int_pair" for f in found),
                field_sets_holding_ids=sorted({",".join(f["fields"]) for f in found if f["kind"] == "dict_holds_id"}))


def forbidden_files():
    out = []
    roots = [L.R6, os.path.join(L.REPO, "research")]
    seen = set()
    for root in roots:
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if d not in SKIP_DIRS]
            if "/verification/v_eval4_parts/H6" in dp:
                continue
            for fn in fns:
                if any(fnmatch.fnmatch(fn, p) for p in FORBIDDEN_PATTERNS):
                    p = os.path.join(dp, fn)
                    if p in seen:
                        continue
                    seen.add(p)
                    out.append(p)
    return out


def main(out_path):
    camp = L.load_json(L.CAMPAIGN)
    al, mem = L.allowlist_members()
    res = {}
    # ------------------------------------------------------------------ pins
    pins = camp["pins"]
    al_sha = L.sha256_file(L.ALLOWLIST)
    pin_rows = []
    reg_fields = {
        "analyst.py": [camp["analyst"]["module_sha256"], pins.get("w10_tools/analyst/analyst.py")],
        "rule_s_v3.py": [camp["rule"]["module_sha256"], pins.get("w10_tools/analyst/rule_s_v3.py"),
                         pins.get("w9_rules3/rule_s_v3.py")],
        "prereg_rule_s_v3.json": [camp["rule"]["prereg_sha256"], pins.get("w10_tools/analyst/prereg_rule_s_v3.json"),
                                  pins.get("w9_rules3/prereg_rule_s_v3.json")],
        "analyst_view.json": [camp["analyst"]["analyst_view_sha256"], pins.get("w11_campaign_v4/analyst_view.json")],
        "kfg_v41.py": [camp["kf_g"]["module_sha256"], pins.get("w13_campaign_v4_1/protocol/kfg_v41.py")],
        "analyst_v41.py": [camp["kf_g"]["wrapper_sha256"], camp["analyst"]["entry_point_sha256"],
                           pins.get("w13_campaign_v4_1/protocol/analyst_v41.py")],
    }
    for m in mem:
        src_sha = L.sha256_file(m["source_abs"])
        regs = [x for x in reg_fields[m["file"]] if x is not None]
        pin_rows.append(dict(file=m["file"], source=m["source"], source_sha256=src_sha, allowlist_sha256=m["sha256"],
                             registration_values=len(regs),
                             all_equal=bool(src_sha == m["sha256"] and all(x == src_sha for x in regs) and regs)))
    draft = L.load_json(os.path.join(L.W13, "protocol/analyst_allowlist_v4_1_DRAFT.json"))
    draft_same = [(d["file"], d["sha256"]) for d in draft["fixed_members"]] == [(m["file"], m["sha256"]) for m in mem]
    # embedded constants
    emb = {}
    a_src = open(os.path.join(L.R6, "w10_tools/analyst/analyst.py")).read()
    w_src = open(os.path.join(L.W13, "protocol/analyst_v41.py")).read()
    r_src = open(os.path.join(L.R6, "w10_tools/analyst/rule_s_v3.py")).read()
    k_src = open(os.path.join(L.W13, "protocol/kfg_v41.py")).read()

    def const(src, name):
        for node in ast.parse(src).body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
                return ast.literal_eval(node.value)
        return None

    emb["analyst_v41.ANALYST_SHA256 == pin"] = const(w_src, "ANALYST_SHA256") == camp["analyst"]["module_sha256"]
    emb["analyst.RULE_S_V3_SHA256 == pin"] = const(a_src, "RULE_S_V3_SHA256") == camp["rule"]["module_sha256"]
    emb["analyst.PREREG_V3_SHA256 == pin"] = const(a_src, "PREREG_V3_SHA256") == camp["rule"]["prereg_sha256"]
    emb["rule_s_v3.PREREG_V3_SHA256 == pin"] = const(r_src, "PREREG_V3_SHA256") == camp["rule"]["prereg_sha256"]
    emb["kfg_v41.LAMBDAS == campaign kf_g.lambdas"] = list(const(k_src, "LAMBDAS")) == camp["kf_g"]["lambdas"]
    emb["kfg_v41.ALPHA_KF == campaign alpha_KF"] = const(k_src, "ALPHA_KF") == camp["kf_g"]["alpha_KF"]
    emb["campaign threshold_log_E == ln(1/alpha_KF)"] = abs(camp["kf_g"]["threshold_log_E"] -
                                                            __import__("math").log(1 / camp["kf_g"]["alpha_KF"])) < 1e-12
    emb["kf_g.split == prereg split"] = None
    prereg = L.load_json(os.path.join(L.R6, "w10_tools/analyst/prereg_rule_s_v3.json"))
    sp = prereg.get("split") or prereg.get("sample_split")
    emb["kf_g.split == prereg split"] = dict(prereg_split_field=sp, kf_g_split=camp["kf_g"]["split"])
    res["pins"] = dict(campaign_sha256=L.sha256_file(L.CAMPAIGN), published_sha256=L.registered_sha(),
                       allowlist_sha256=al_sha,
                       allowlist_eq_registration=(al_sha == camp["analyst"]["allowlist_sha256"] ==
                                                  pins.get("w13_campaign_v4_1/analyst_allowlist_v4_1.json")),
                       members=pin_rows, draft_fixed_members_equal=draft_same, embedded_constants=emb,
                       per_campaign_members=[p["file"] for p in al["per_campaign_members"]],
                       runtime=al["runtime"])
    # ------------------------------------------------------------------ AST
    res["ast"] = {m["file"]: ast_report(m["source_abs"]) for m in mem if m["file"].endswith(".py")}
    # ------------------------------------------------------------------ JSON id scan
    ids = set()
    for j in camp["jobs"]:
        for p in j["pubs"]:
            if p["role"] != "cal":
                ids.add(p["id"])
    res["json_id_scan"] = {
        "analyst_view.json": json_id_scan(os.path.join(L.R6, "w11_campaign_v4/analyst_view.json"), ids),
        "campaign_v4_1.json": json_id_scan(L.CAMPAIGN, ids),
        "prereg_rule_s_v3.json": json_id_scan(os.path.join(L.R6, "w10_tools/analyst/prereg_rule_s_v3.json"), ids),
    }
    # ------------------------------------------------------------------ forbidden files
    fb = forbidden_files()
    fb_sha = {}
    for p in fb:
        try:
            fb_sha.setdefault(L.sha256_file(p), []).append(os.path.relpath(p, L.REPO))
        except OSError:
            pass
    member_hits = {m["file"]: fb_sha.get(m["sha256"], []) for m in mem}
    # function-name overlap with forbidden python code
    fb_funcs = {}
    for p in fb:
        if p.endswith(".py"):
            try:
                tree = ast.parse(open(p, "rb").read())
            except Exception:
                continue
            for n in ast.walk(tree):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    fb_funcs.setdefault(n.name, set()).add(os.path.basename(p))
    overlap = {}
    for f, rep in res["ast"].items():
        ov = sorted(n for n in rep["functions"] if n in fb_funcs and not n.startswith("__"))
        overlap[f] = {n: sorted(fb_funcs[n])[:6] for n in ov}
    res["forbidden"] = dict(n_forbidden_files=len(fb), n_forbidden_distinct_sha=len(fb_sha),
                            patterns=FORBIDDEN_PATTERNS, member_sha_equal_to_forbidden=member_hits,
                            n_members_equal_to_forbidden=sum(1 for v in member_hits.values() if v),
                            function_name_overlap=overlap,
                            dmsim_files=sorted(os.path.relpath(p, L.REPO) for p in fb if "dmsim" in os.path.basename(p)))
    # ------------------------------------------------------------------ sealed (names + sizes only)
    sealed = []
    for d in SEALED_DIRS:
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                st = os.stat(os.path.join(d, fn))
                sealed.append(dict(dir=d.replace(L.R6 + "/", "").replace(L.SEALED_HOME, "~/r6_sealed_campaign_v4_1"),
                                   name=fn, size=st.st_size))
    mem_sizes = {m["file"]: os.stat(m["source_abs"]).st_size for m in mem}
    clash = [s for s in sealed if s["name"] in mem_sizes or s["size"] in mem_sizes.values()]
    res["sealed"] = dict(n_sealed_entries=len(sealed), entries=sealed, name_or_size_clash_with_members=clash,
                         note="names and os.stat sizes only; no sealed content was opened")
    with open(out_path, "w") as fh:
        json.dump(res, fh, indent=1, ensure_ascii=False, default=list)
    print(json.dumps(dict(pins_ok=all(r["all_equal"] for r in pin_rows), draft_same=draft_same,
                          allowlist_eq=res["pins"]["allowlist_eq_registration"],
                          embedded=emb, members_eq_forbidden=res["forbidden"]["n_members_equal_to_forbidden"],
                          n_forbidden=len(fb), sealed=len(sealed), clash=len(clash)), indent=1, default=str))


if __name__ == "__main__":
    main(sys.argv[1])
