"""h6_static.py -- H6 verifier: static checks of the staged analyst closure files (own code).

AST checks of analyst.py / rule_s_v3.py (imports, dynamic code, file access, path literals, sys.path, environment,
forbidden identifiers, modular arithmetic), byte-level absolute-path scan of every staged file, JSON structure scan for
ID -> key linkage, comparison with forbidden files (dmsim, compilers, referee, decoder ...) by sha256 and by defined
function names, and a content-free size comparison with the sealed directories (os.stat only; sealed files are NOT
opened).
"""
from __future__ import annotations

import ast
import glob
import json
import os
import re

from h6lib import R6, REPO, sha256_file

ABS_PATTERNS = [rb"/Users/", rb"/home/", rb"/private/", rb"/tmp/", rb"/var/folders", rb"/opt/", rb"C:\\",
                "양자연구".encode(), rb"r6_m4_redesign", rb"file://", rb"~/"]
FORBIDDEN_TOKENS = ["dmsim", "qiskit", "aer", "scipy", "decoder", "sealed", "referee", "manifest", "qasm",
                    "compile_hdirect", "compile_strict", "w8lib", "w10lib", "w11lib", "w11sim", "lib_hdirect",
                    "circuit", "noise", "ec_add", "ec_double", "ec_mul", "dlog", "scalar_mul", "public_point", "mkpt",
                    "point", "curve", "sim_truth", "by_id", "secret"]
SUSPICIOUS_ARG_NAMES = {"Q", "G", "point", "circuit", "qasm", "sealed", "key", "k", "secret", "noise_model", "law"}


def _docstring_nodes(tree):
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                ids.add(id(first.value))
    return ids


def ast_audit(path):
    src = open(path, "rb").read()
    tree = ast.parse(src)
    docs = _docstring_nodes(tree)
    imports, dyn, opens, strs, names, mods, funcs, sysp, env = set(), [], [], [], set(), [], [], [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                imports.add(a.name)
        elif isinstance(node, ast.ImportFrom):
            imports.add(("." * node.level) + (node.module or ""))
        elif isinstance(node, ast.Call):
            f = node.func
            fname = f.id if isinstance(f, ast.Name) else (ast.unparse(f) if isinstance(f, ast.Attribute) else None)
            if fname in ("exec", "eval", "compile", "__import__", "open", "getattr", "setattr", "globals", "vars") or \
                    (fname and (fname.startswith(("importlib", "os.system", "subprocess", "socket", "os.popen",
                                                  "os.exec", "os.spawn", "ctypes", "urllib", "shutil", "os.remove",
                                                  "os.unlink", "os.rename", "os.listdir", "os.scandir", "os.walk",
                                                  "glob", "os.makedirs", "os.mkdir", "pickle", "marshal")))):
                rec = dict(call=fname, line=node.lineno, src=ast.unparse(node)[:160])
                (opens if fname == "open" else dyn).append(rec)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            strs.append((node.lineno, node.value))
        elif isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
            full = ast.unparse(node)
            if full.startswith("sys.path") or full in ("sys.meta_path", "sys.path_hooks", "sys.modules"):
                sysp.append(dict(line=node.lineno, expr=full))
            if full.startswith(("os.environ", "os.getenv", "os.putenv")):
                env.append(dict(line=node.lineno, expr=full))
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            if not (isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)):     # skip "%" formatting
                mods.append(dict(line=node.lineno, expr=ast.unparse(node)[:120]))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = [a.arg for a in node.args.args + node.args.kwonlyargs + node.args.posonlyargs]
            funcs.append(dict(name=node.name, line=node.lineno, args=args))
    path_like = [(ln, s) for ln, s in strs if re.search(r"(^/|^~|[A-Za-z]:\\|\.\./|/)", s) and len(s) < 200]
    file_consts = sorted({s for _, s in strs if re.search(r"\.(py|json|qasm|npz|npy|pkl|txt|csv)$", s)})
    lower_code_tokens = {n.lower() for n in names} | {imp.lower() for imp in imports} | \
                        {s.lower() for _, s in strs}
    tok_hits = {}
    for t in FORBIDDEN_TOKENS:
        hits = sorted(x for x in lower_code_tokens if t in x)
        if hits:
            tok_hits[t] = hits[:12]
    sus_args = sorted({(f["name"], a) for f in funcs for a in f["args"] if a in SUSPICIOUS_ARG_NAMES})
    return dict(imports=sorted(imports), dynamic_calls=dyn, open_calls=opens, path_like_strings=path_like,
                file_name_constants=file_consts, sys_path_or_modules=sysp, environment=env,
                forbidden_token_hits_in_code=tok_hits, modulo_ops=mods,
                functions=[f["name"] for f in funcs], suspicious_arg_names=sus_args)


def abs_path_scan(path):
    b = open(path, "rb").read()
    return {p.decode("utf-8", "replace"): b.count(p) for p in ABS_PATTERNS if b.count(p)}


def json_linkage_scan(path, ids):
    """Walk a JSON file: (1) dicts that use an ID as a key; (2) dicts containing an ID value and their field names;
    (3) lists of 10 integers forming a permutation of 1..10 (a key list that could be in ID order); (4) any field name
    suggesting per-ID secrets."""
    obj = json.load(open(path))
    id_keyed, id_dict_fields, perms, secret_fields = [], set(), [], []
    secret_words = ("key_of", "keys_by", "by_id", "sealed", "secret", "dlog", "point", "map", "cz_by", "sha_by")

    def walk(o, where):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ids:
                    id_keyed.append(f"{where}/{k}")
                if any(w in k.lower() for w in secret_words):
                    secret_fields.append(f"{where}/{k}")
                walk(v, f"{where}/{k}")
            if any(isinstance(v, str) and v in ids for v in o.values()):
                id_dict_fields.add(tuple(sorted(o.keys())))
        elif isinstance(o, list):
            if len(o) == 10 and all(isinstance(x, int) for x in o) and sorted(o) == list(range(1, 11)):
                perms.append(f"{where} = {o}")
            for i, v in enumerate(o):
                walk(v, f"{where}[{i}]")

    walk(obj, "")
    return dict(dicts_keyed_by_id=id_keyed, field_sets_of_dicts_holding_an_id=sorted(id_dict_fields),
                key_permutation_lists=perms, secret_like_field_names=secret_fields)


def forbidden_files():
    """Files that must NOT be in the analyst closure (not sealed; hashing them is allowed)."""
    pats = ["research/r1_qasm_audit/dmsim.py", "research/r1_qasm_audit/verification/rerun/dmsim.py",
            "research/r6_m4_redesign/w8_hdirect/*.py", "research/r6_m4_redesign/w8_hdirect/qasm/*",
            "research/r6_m4_redesign/w8_hdirect/lib/*.json", "research/r6_m4_redesign/w6_ldirect/*.py",
            "research/r6_m4_redesign/w10_tools/referee/*.py", "research/r6_m4_redesign/w10_tools/operator/*.py",
            "research/r6_m4_redesign/w10_tools/budget/*.py", "research/r6_m4_redesign/w10_tools/leakscan.py",
            "research/r6_m4_redesign/w10_tools/w10lib.py", "research/r6_m4_redesign/w11_campaign_v4/*.py",
            "research/r6_m4_redesign/w2_decoder/decoder.py", "research/r6_m4_redesign/w4_eval/*.py",
            "research/r6_m4_redesign/w1b_conj/src/*.py", "research/r6_m4_redesign/w7_campaign/*.py",
            "research/r6_m4_redesign/w7_campaign/circuits/*", "research/r6_m4_redesign/w11_campaign_v4/circuits/*",
            "research/r6_m4_redesign/w6_rigorous/*.py"]
    out = {}
    for p in pats:
        for f in glob.glob(os.path.join(REPO, p)):
            if os.path.isfile(f) and "referee_sealed" not in f and "referee_sim" not in f:
                out[sha256_file(f)] = os.path.relpath(f, REPO)
    return out


def defined_function_names(path):
    try:
        tree = ast.parse(open(path, "rb").read())
    except Exception:
        return set()
    return {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def key_code_function_overlap(staged_py):
    """Function names defined in the staged analyst code that are also defined in key-derivation / law / circuit code."""
    key_code = [os.path.join(R6, "w8_hdirect", "compile_hdirect.py"), os.path.join(R6, "w8_hdirect", "w8lib.py"),
                os.path.join(R6, "w6_ldirect", "compile_strict.py"), os.path.join(REPO, "research", "r1_qasm_audit", "dmsim.py"),
                os.path.join(R6, "w10_tools", "referee", "circuit_audit.py"), os.path.join(R6, "w11_campaign_v4", "w11sim.py"),
                os.path.join(R6, "w4_eval", "w4lib.py"), os.path.join(R6, "w1b_conj", "src", "w1b_common.py")]
    kc = set()
    for f in key_code:
        if os.path.isfile(f):
            kc |= defined_function_names(f)
    out = {}
    for p in staged_py:
        out[os.path.basename(p)] = sorted(defined_function_names(p) & kc)
    return out


def sealed_size_check(staged_files):
    """Content-free: names + os.stat sizes of every file in referee_sealed/ and referee_sim/ directories vs the sizes
    of the staged files.  Sealed files are not opened."""
    sealed = []
    for d in glob.glob(os.path.join(R6, "**", "referee_sealed"), recursive=True) + \
            glob.glob(os.path.join(R6, "**", "referee_sim"), recursive=True):
        for root, _, files in os.walk(d):
            for f in files:
                p = os.path.join(root, f)
                sealed.append((os.path.relpath(p, R6), os.stat(p).st_size))
    staged = {os.path.basename(p): os.stat(p).st_size for p in staged_files}
    same_size = [(s, n) for s, sz in sealed for n, z in staged.items() if sz == z]
    names = {os.path.basename(s) for s, _ in sealed}
    same_name = sorted(names & set(staged))
    return dict(n_sealed_files=len(sealed), sealed_dirs=sorted({os.path.dirname(s) for s, _ in sealed}),
                staged_sizes=staged, same_size_pairs=same_size, same_name=same_name)
