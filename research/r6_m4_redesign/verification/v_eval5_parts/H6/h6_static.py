"""h6_static.py -- V-eval5 H6 part 0: pins, C3 rule text and static closure checks (independent verifier code).

1. registration sha256 = published value; allow-list sha256 = registration analyst.allowlist_sha256 = pins entry;
   every fixed member: source sha256 = allow-list = every registration field that pins it; members = v4.1 members.
2. C3 rule text: allow-list directory_check_C3, registration operator_chain.analyst_directory_C3, the pinned chain
   script s4f_analyst.py (sha256 = pin) and the Korean guide / checklist lines that state it.
3. AST of the four code members: imports, dynamic code, sys.path / environment use, absolute paths.
4. JSON members (registration, analyst view, prereg): no (file ID, key) pairing.
5. No member is byte-equal to a forbidden-category file of the repository (simulator, compiler, referee, re-blind,
   operator, budget, decoder, ... ; files under sealed directories are NOT opened, only their names are listed).
6. Runtime R1: site-packages path hooks (.pth) and editable installs.
Writes out/static.json.
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h6lib as L  # noqa: E402

FORBIDDEN_NAME = re.compile(r"(dmsim|compile_|referee|reblind|derive_check|kf_build|decoder|leakscan|export_shots|"
                            r"isa_audit|circuit_audit|prejob|pub_order|operator|hwlib|budget|stub_runtime|v41sim|"
                            r"v41lib|sim42|rule_v42_extras|s4[a-z]_|rehearsal|aer|qasm)", re.I)


def ast_scan(path):
    src = open(path).read()
    tree = ast.parse(src)
    imports, dyn, sysmod, absstr = set(), [], [], []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                imports.add(a.name)
        elif isinstance(n, ast.ImportFrom):
            imports.add(n.module or "")
        elif isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
            if name in ("exec", "eval", "compile", "__import__", "import_module", "spec_from_file_location",
                        "exec_module", "module_from_spec", "system", "popen", "Popen", "run", "dlopen", "CDLL"):
                dyn.append(f"{name}@{n.lineno}")
        elif isinstance(n, ast.Attribute):
            if isinstance(n.value, ast.Name) and n.value.id == "sys" and n.attr in ("path", "modules", "meta_path",
                                                                                     "path_hooks"):
                sysmod.append(f"sys.{n.attr}@{n.lineno}")
            if isinstance(n.value, ast.Name) and n.value.id == "os" and n.attr in ("environ", "getenv", "putenv"):
                sysmod.append(f"os.{n.attr}@{n.lineno}")
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            s = n.value
            if any(t in s for t in ("/Users", "/home", "/private", "/tmp/", "양자연구", "file://", "referee_sealed",
                                    "r6_sealed")):
                absstr.append(s[:80])
    std = set(sys.stdlib_module_names)
    nonstd = sorted(i for i in imports if i.split(".")[0] not in std and i.split(".")[0] != "numpy")
    return dict(imports=sorted(imports), non_stdlib_numpy_imports=nonstd, dynamic_calls=dyn, sys_env_use=sysmod,
                absolute_or_sealed_strings=absstr)


def id_key_pairs(obj, ids):
    """(file ID, key 1..10) pairings in a JSON object: a dict entry ID -> int 1..10, or one dict / list that holds
    both an ID string and an int 1..10 as direct children (except a PUB record {id, role, shots})."""
    hits = []

    def walk(o, path):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ids and isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 10:
                    hits.append(f"{path}/{k}={v}")
            vals = list(o.values())
            if any(isinstance(v, str) and v in ids for v in vals) and \
                    any(isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 10 for v in vals):
                hits.append(f"{path} holds an ID and a small int")
            for k, v in o.items():
                walk(v, f"{path}/{k}")
        elif isinstance(o, list):
            if any(isinstance(v, str) and v in ids for v in o) and \
                    any(isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 10 for v in o):
                hits.append(f"{path} list holds an ID and a small int")
            for i, v in enumerate(o):
                walk(v, f"{path}[{i}]")
    walk(obj, "")
    return hits


def main():
    pins = L.read_pins()
    c, csha = pins["campaign"], pins["campaign_sha256"]
    al = pins["allowlist"]
    out = dict(registration=dict(path=L.REG_REL, sha256=csha, published=open(L.REG_PUBLISHED).read().split()[0]),
               allowlist=dict(path=os.path.relpath(pins["allowlist_path"], L.R6), sha256=pins["allowlist_sha256"],
                              registration_field=c["analyst"]["allowlist_sha256"],
                              pin=c["pins"].get(os.path.relpath(pins["allowlist_path"], L.R6)),
                              freeze_block=c["freeze"]["allowlist"]))
    # 1. members
    fields = {"analyst.py": [c["analyst"]["module_sha256"]],
              "analyst_view.json": [c["analyst"]["analyst_view_sha256"]],
              "analyst_v41.py": [c["analyst"]["entry_point_sha256"], c["kf_g"]["wrapper_sha256"]],
              "kfg_v41.py": [c["kf_g"]["module_sha256"]],
              "rule_s_v3.py": [c["rule"]["module_sha256"]],
              "prereg_rule_s_v3.json": [c["rule"]["prereg_sha256"]]}
    mem = []
    for m in pins["members"]:
        rel = os.path.relpath(m["src"], L.R6)
        s = L.sha256_file(m["src"])
        mem.append(dict(file=m["file"], source=rel, source_sha256=s, allowlist_sha256=m["sha256"],
                        registration_fields=fields.get(m["file"]), pin=c["pins"].get(rel),
                        all_equal=(s == m["sha256"] and all(x == s for x in fields.get(m["file"], [])) and
                                   c["pins"].get(rel) == s)))
    out["members"] = mem
    out["members_all_equal"] = all(x["all_equal"] for x in mem)
    v41 = L.load(os.path.join(L.R6, "w13_campaign_v4_1", "analyst_allowlist_v4_1.json"))
    out["members_equal_v41_allowlist"] = [{k: m[k] for k in ("file", "source", "sha256", "kind")}
                                          for m in v41["fixed_members"]] == \
                                         [{k: m[k] for k in ("file", "source", "sha256", "kind")}
                                          for m in al["fixed_members"]]
    out["allowlist_provenance_base_sha256_ok"] = L.sha256_file(os.path.join(
        L.R6, "w13_campaign_v4_1", "analyst_allowlist_v4_1.json")) == al["provenance"]["base_sha256"]
    # 2. C3 rule text and its implementation
    s4f_rel = "w14_campaign_v4_2/integrate/chain/guide/ref/s4f_analyst.py"
    hw_rel = "w14_campaign_v4_2/integrate/chain/guide/ref/hwlib.py"
    s4f_src = open(os.path.join(L.R6, s4f_rel)).read()
    guide = open(os.path.join(L.R6, "w14_campaign_v4_2/integrate/chain/guide/OPERATOR_GUIDE_KO.md")).read()
    check = open(os.path.join(L.R6, "w14_campaign_v4_2/integrate/chain/guide/CHECKLIST_KO.md")).read()
    out["c3_rule"] = dict(
        allowlist_text=al["directory_check_C3"], registration_text=c["operator_chain"]["analyst_directory_C3"],
        s4f_sha256=L.sha256_file(os.path.join(L.R6, s4f_rel)), s4f_pin=c["pins"].get(s4f_rel),
        hwlib_sha256=L.sha256_file(os.path.join(L.R6, hw_rel)), hwlib_pin=c["pins"].get(hw_rel),
        s4f_imports_hwlib_by_normal_import="import hwlib as H" in s4f_src,
        s4f_record_has_no_c3="def commit_record" in s4f_src and
                             "c3_check" not in s4f_src.split("if a.cmd == \"record\":")[1].split("return 0")[0],
        s4f_run_command_from_prepared_json='prep["command"][1:]' in s4f_src,
        guide_lines=[ln.strip() for ln in guide.splitlines() if ("C3" in ln or "pycache" in ln or ".pyc" in ln)
                     and len(ln) < 400][:8],
        guide_chain_invocations_without_B=sorted({ln.strip()[:60] for ln in guide.splitlines()
                                                  if re.search(r"\$PY -I \$G/s4", ln)})[:6],
        checklist_lines=[ln.strip() for ln in check.splitlines() if "C3" in ln or "s4f" in ln][:4],
        chain_ref_pycache_exists=os.path.exists(os.path.join(L.R6, os.path.dirname(s4f_rel), "__pycache__")))
    # 3. AST of code members (repository sources = the bytes copied)
    out["ast"] = {m["file"]: ast_scan(m["src"]) for m in pins["members"] if m["file"].endswith(".py")}
    # 4. JSON members: ID/key pairings
    ids = {str(p["id"]) for j in c["jobs"] for p in j["pubs"]}
    view = L.load([m["src"] for m in pins["members"] if m["file"] == "analyst_view.json"][0])
    prereg = L.load([m["src"] for m in pins["members"] if m["file"] == "prereg_rule_s_v3.json"][0])
    out["id_key_pairs"] = dict(registration=id_key_pairs(c, ids), analyst_view=id_key_pairs(view, ids),
                               prereg=id_key_pairs(prereg, ids), n_ids=len(ids),
                               view_keys=sorted(view.keys()))
    # 5. forbidden-category files: sha256 equality with members (sealed directories: names only, never opened)
    member_sha = {m["sha256"]: m["file"] for m in pins["members"]}
    sealed_dirs, n_forbidden, equal = [], 0, []
    for dp, dn, fs in os.walk(L.R6):
        parts = set(os.path.relpath(dp, L.R6).split(os.sep))
        if parts & set(L.SEALED_DIR_NAMES):
            sealed_dirs.append(os.path.relpath(dp, L.R6))
            dn[:] = []
            continue
        if "verification" in parts and "v_eval5_parts" in parts:
            dn[:] = []
            continue
        dn[:] = [x for x in dn if x not in ("__pycache__", ".git")]
        for f in fs:
            if f.endswith((".qasm", ".npz")) or (f.endswith(".py") and FORBIDDEN_NAME.search(f)):
                p = os.path.join(dp, f)
                n_forbidden += 1
                s = L.sha256_file(p)
                if s in member_sha:
                    equal.append((os.path.relpath(p, L.R6), member_sha[s]))
    out["forbidden_category"] = dict(n_files_hashed=n_forbidden, member_equal=equal,
                                     sealed_dirs_names_only=sorted(sealed_dirs)[:40], n_sealed_dirs=len(sealed_dirs))
    # 6. runtime R1 path hooks
    sp = os.path.join(L.REPO, ".venv", "lib", "python3.11", "site-packages")
    pth = {f: open(os.path.join(sp, f)).read().strip()[:200] for f in os.listdir(sp) if f.endswith(".pth")}
    editable = [f for f in os.listdir(sp) if f.startswith("__editable__") or f.endswith(".egg-link")]
    direct = []
    for f in os.listdir(sp):
        du = os.path.join(sp, f, "direct_url.json")
        if f.endswith(".dist-info") and os.path.exists(du):
            direct.append((f, open(du).read()[:200]))
    out["runtime_R1"] = dict(pth_files=pth, editable_installs=editable, direct_url=direct)
    out["registration_sha256_end"] = L.sha256_file(L.REG)
    L.dump(out, os.path.join(L.H6, "out", "static.json"))
    print(json.dumps(dict(members_all_equal=out["members_all_equal"],
                          members_equal_v41=out["members_equal_v41_allowlist"],
                          allowlist_ok=out["allowlist"]["sha256"] == out["allowlist"]["registration_field"]
                          == out["allowlist"]["pin"],
                          s4f_pin_ok=out["c3_rule"]["s4f_sha256"] == out["c3_rule"]["s4f_pin"],
                          ast={k: (v["non_stdlib_numpy_imports"], v["dynamic_calls"], v["sys_env_use"],
                                   v["absolute_or_sealed_strings"]) for k, v in out["ast"].items()},
                          id_key_pairs={k: v for k, v in out["id_key_pairs"].items() if k != "view_keys"},
                          forbidden=dict(n=n_forbidden, equal=equal, n_sealed_dirs=len(sealed_dirs)),
                          runtime=out["runtime_R1"], c3=out["c3_rule"]["guide_chain_invocations_without_B"],
                          record_no_c3=out["c3_rule"]["s4f_record_has_no_c3"]), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
