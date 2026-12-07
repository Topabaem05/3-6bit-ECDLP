"""p4_pin_isolation.py -- V-proof2 task 4: sha256 of prereg v3 / rule_s_v3.py, v2 files unchanged, v3-vs-v2 rule diff,
static scan of rule_s_v3.py (imports, absolute paths), empty-directory run with an audit hook, tamper tests.

usage: python -I p4_pin_isolation.py
Output: out/p4_pin_isolation.json
"""
import ast
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vp2lib as V

HERE = os.path.dirname(os.path.abspath(__file__))
W9 = os.path.join(V.ROOT, "w9_rules3")
W6 = os.path.join(V.ROOT, "w6_rigorous")
PY = sys.executable


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def canon(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def dict_diff(a, b, path=""):
    """list of (path, kind) where kind in {added, removed, changed}."""
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            p = f"{path}.{k}" if path else k
            if k not in a:
                out.append((p, "added"))
            elif k not in b:
                out.append((p, "removed"))
            else:
                out += dict_diff(a[k], b[k], p)
    elif a != b:
        out.append((path, "changed"))
    return out


RUNNER = r'''
import sys, json, os, importlib.util
events = {"import": [], "open": []}
def hook(ev, args):
    if ev == "import":
        events["import"].append(str(args[0]))
    elif ev == "open":
        events["open"].append(str(args[0]))
sys.addaudithook(hook)
mod_dir, io_dir = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location("rule_s_v3", os.path.join(mod_dir, "rule_s_v3.py"))
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
import numpy as np
z = np.load(os.path.join(io_dir, "tables.npz"))
res = {}
def by_n(rs, full, d0, d1):
    Ns = full.sum(1)
    parts = {}
    for N in np.unique(Ns):
        idx = np.where(Ns == N)[0]
        parts[int(N)] = (idx, rs.decide_batch(full[idx], d0[idx], d1[idx]))
    keys = list(next(iter(parts.values()))[1].keys())
    out = {}
    for k in keys:
        first = np.asarray(next(iter(parts.values()))[1][k])
        arr = np.zeros((full.shape[0],) + first.shape[1:], dtype=first.dtype)
        for idx, r in parts.values():
            arr[idx] = np.asarray(r[k])
        out[k] = arr
    return out
for des in ["H-direct/T5/(4,4)", "L-direct/T5/(4,4)"]:
    rs = S.RuleS(design=des)
    res[des] = by_n(rs, z["full"], z["d0"], z["d1"])
np.savez(os.path.join(io_dir, "out.npz"),
         **{f"{k}|{des}": np.asarray(v) for des, r in res.items() for k, v in r.items()})
stdlib = set(sys.stdlib_module_names)
tops = sorted({m.split(".")[0] for m in events["import"]})
nonstd = [m for m in tops if m not in stdlib and not m.startswith("_")]
loaded_nonstd = sorted({m.split(".")[0] for m in sys.modules if m.split(".")[0] not in stdlib and not m.startswith("_")})
json.dump(dict(import_attempt_tops=tops, nonstd_import_attempts=nonstd, loaded_nonstd_modules=loaded_nonstd,
               opens=sorted(set(events["open"])), cwd=os.getcwd()),
          open(os.path.join(io_dir, "audit.json"), "w"), indent=1)
'''


def by_n_host(rs, full, d0, d1):
    Ns = full.sum(1)
    parts = {}
    for N in np.unique(Ns):
        idx = np.where(Ns == N)[0]
        parts[int(N)] = (idx, rs.decide_batch(full[idx], d0[idx], d1[idx]))
    keys = list(next(iter(parts.values()))[1].keys())
    out = {}
    for k in keys:
        first = np.asarray(next(iter(parts.values()))[1][k])
        arr = np.zeros((full.shape[0],) + first.shape[1:], dtype=first.dtype)
        for idx, r in parts.values():
            arr[idx] = np.asarray(r[k])
        out[k] = arr
    return out


def main():
    out = {}
    # ---------------------------------------------------------------- hashes
    pre_p = os.path.join(W9, "prereg_rule_s_v3.json")
    mod_p = os.path.join(W9, "rule_s_v3.py")
    h_pre, h_mod = sha(pre_p), sha(mod_p)
    rec_pre = open(os.path.join(W9, "prereg_rule_s_v3.sha256")).read().split()[0]
    rec_mod = open(os.path.join(W9, "rule_s_v3.sha256")).read().split()[0]
    src = open(mod_p).read()
    emb = [ln.split('"')[1] for ln in src.splitlines() if ln.startswith("PREREG_V3_SHA256")][0]
    pre = json.load(open(pre_p))
    v2 = json.load(open(os.path.join(W6, "prereg_rule_s.json")))
    out["hashes"] = dict(
        prereg_v3_file=h_pre, prereg_v3_recorded=rec_pre, prereg_v3_embedded_in_module=emb,
        prereg_v3_task_prefix_ok=h_pre.startswith("f579e5e8") and h_pre.endswith("297d"),
        prereg_v3_all_equal=(h_pre == rec_pre == emb == V.PREREG_SHA256),
        rule_s_v3_file=h_mod, rule_s_v3_recorded=rec_mod,
        rule_s_v3_task_prefix_ok=h_mod.startswith("b1f699dd") and h_mod.endswith("2fc9"),
        rule_s_v3_equal=(h_mod == rec_mod),
        rule_canonical_recomputed=canon(pre["rule"]), rule_canonical_recorded=pre["rule_canonical_sha256"],
        rule_canonical_equal=(canon(pre["rule"]) == pre["rule_canonical_sha256"]),
        v2_prereg_file=sha(os.path.join(W6, "prereg_rule_s.json")),
        v2_prereg_expected=pre["base"]["v2_file_sha256"],
        v2_rule_s_py=sha(os.path.join(W6, "rule_s.py")), v2_rule_s_py_expected=pre["base"]["v2_rule_s_py_sha256"],
        v2_rule_canonical_recomputed=canon(v2["rule"]), v2_rule_canonical_expected=pre["base"]["v2_rule_canonical_sha256"],
    )
    out["hashes"]["v2_unchanged"] = (out["hashes"]["v2_prereg_file"] == out["hashes"]["v2_prereg_expected"] and
                                     out["hashes"]["v2_rule_s_py"] == out["hashes"]["v2_rule_s_py_expected"] and
                                     out["hashes"]["v2_rule_canonical_recomputed"] ==
                                     out["hashes"]["v2_rule_canonical_expected"])
    # copies used by the analyst tool (X3), if present
    cp = os.path.join(V.ROOT, "w10_tools", "analyst")
    if os.path.isdir(cp):
        out["hashes"]["analyst_copy_rule_s_v3"] = sha(os.path.join(cp, "rule_s_v3.py")) == h_mod
        out["hashes"]["analyst_copy_prereg_v3"] = sha(os.path.join(cp, "prereg_rule_s_v3.json")) == h_pre
    # ---------------------------------------------------------------- v3 rule vs v2 rule
    d = dict_diff(v2["rule"], pre["rule"])
    out["rule_diff_v2_to_v3"] = [dict(path=p, kind=k) for p, k in d]
    allowed = {"independence.d0_key_selection", "independence.eta_solver", "geometry", "reference_marginals"}
    out["rule_diff_only_registered_fields"] = all(p in allowed or any(p.startswith(a + ".") for a in allowed)
                                                  for p, k in d) and all(k == "added" for p, k in d)
    # ---------------------------------------------------------------- static scan of rule_s_v3.py
    tree = ast.parse(src)
    imps = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imps |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            imps.add((node.module or "").split(".")[0])
    strs = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    abs_like = [s for s in strs if s.startswith("/") or "/Users" in s or ":\\" in s]
    out["static"] = dict(imports=sorted(imps), nonstd=sorted(i for i in imps if i not in sys.stdlib_module_names),
                         absolute_path_strings=abs_like, imports_sys=("sys" in imps), sys_path_text_occurrences=src.count("sys.path"),
                         open_calls=src.count("open("))
    # ---------------------------------------------------------------- empty-directory run
    rng = V.rng_of("p4|tables")
    KL = V.load_key_laws()
    fulls, d0s, d1s = [], [], []
    for (des, s) in [("H", "K-median"), ("H", "K-median-x2"), ("L", "K-median")]:
        for dkey in range(1, 11):
            for N in [9, 256, 8192]:
                f, a, b = V.sample_tables(KL[(des, s)][dkey - 1], N, 3, rng)
                fulls.append(f); d0s.append(a); d1s.append(b)
    # engineered exact tie tables (mirror-symmetric D0) at a fixed N
    mv = V.mirror_v_index()
    n0, n1 = V.split_sizes(8192)
    for dkey in range(1, 11):
        half = rng.multinomial(n0 // 2, KL[("H", "K-median")][dkey - 1], size=3)
        a = half + half[:, mv]
        b = rng.multinomial(n1, KL[("H", "K-median")][dkey - 1], size=3)
        fulls.append(a + b); d0s.append(a); d1s.append(b)
    full, d0, d1 = (np.concatenate(x) for x in (fulls, d0s, d1s))
    base = tempfile.mkdtemp(prefix="vproof2_iso_")
    try:
        mod_dir, run_dir, cwd_dir, io_dir = (os.path.join(base, x) for x in ("mod", "runner", "cwd", "io"))
        for x in (mod_dir, run_dir, cwd_dir, io_dir):
            os.makedirs(x)
        shutil.copy2(mod_p, mod_dir)
        shutil.copy2(pre_p, mod_dir)
        open(os.path.join(run_dir, "runner.py"), "w").write(RUNNER)
        np.savez(os.path.join(io_dir, "tables.npz"), full=full, d0=d0, d1=d1)
        env = {"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1", "HOME": cwd_dir}
        pr = subprocess.run([PY, "-I", "-B", os.path.join(run_dir, "runner.py"), mod_dir, io_dir], cwd=cwd_dir,
                            env=env, capture_output=True, text=True, timeout=600)
        out["isolated_run"] = dict(returncode=pr.returncode, stderr_tail=pr.stderr[-2000:],
                                   mod_dir_listing=sorted(os.listdir(mod_dir)), cwd_listing=sorted(os.listdir(cwd_dir)))
        if pr.returncode != 0:
            print(pr.stderr[-4000:])
        aud = json.load(open(os.path.join(io_dir, "audit.json")))
        # classify opened files
        site = os.path.dirname(os.path.dirname(np.__file__))
        pyroot = sys.base_prefix
        other = [p for p in aud["opens"] if not (p.startswith(site) or p.startswith(pyroot) or p.startswith(base)
                                                 or p.startswith(os.path.realpath(base)) or p.startswith("/dev/")
                                                 or p.startswith(os.path.dirname(PY)) or p.startswith("/System")
                                                 or p.startswith("/usr/lib") or p.isdigit())]
        in_base = sorted({os.path.relpath(p, base) for p in aud["opens"] if p.startswith(base) or
                          p.startswith(os.path.realpath(base))})
        out["isolated_run"].update(nonstd_import_attempts=aud["nonstd_import_attempts"],
                                   loaded_nonstd_modules=aud["loaded_nonstd_modules"],
                                   opened_in_sandbox=in_base, opened_outside_python_numpy_sandbox=other)
        # compare with an in-place run (module loaded from w9_rules3 in this process)
        spec = importlib.util.spec_from_file_location("rule_s_v3_inplace", mod_p)
        S = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(S)
        z = np.load(os.path.join(io_dir, "out.npz"))
        same = True
        diffs = {}
        for des in [V.DESIGN_H, V.DESIGN_L]:
            r = by_n_host(S.RuleS(design=des), full, d0, d1)
            for k, v in r.items():
                a = np.asarray(v)
                b = z[f"{k}|{des}"]
                eq = (a.shape == b.shape) and bool(np.array_equal(a, b, equal_nan=a.dtype.kind == "f"))
                if not eq:
                    same = False
                    diffs[f"{k}|{des}"] = float(np.nanmax(np.abs(a.astype(float) - b.astype(float))))
            # also vs my implementation
            mine = V.Rule(des).decide(full, d0, d1)
            diffs[f"mine_vs_iso_decisions_equal|{des}"] = bool(
                np.array_equal(mine["certified"], z[f"certified|{des}"]) and
                np.array_equal(mine["cert_key"], z[f"cert_key|{des}"]) and
                np.array_equal(mine["d0_key"], z[f"d0_key|{des}"]))
            diffs[f"mine_vs_iso_LI_maxabs|{des}"] = float(np.max(np.abs(mine["LI"] - z[f"log_EI|{des}"])))
        out["isolated_run"].update(tables=int(full.shape[0]), bitwise_equal_to_inplace=same, diffs=diffs,
                                   certified_count_H=int(z[f"certified|{V.DESIGN_H}"].sum()))
        # ---------------------------------------------------------------- tamper tests
        tam = {}
        bad = os.path.join(base, "bad")
        os.makedirs(bad)
        shutil.copy2(mod_p, bad)
        raw = open(pre_p, "rb").read()
        open(os.path.join(bad, "prereg_rule_s_v3.json"), "wb").write(raw.replace(b'"alpha1": 1e-07', b'"alpha1": 2e-07'))
        spec = importlib.util.spec_from_file_location("rule_s_v3_bad", os.path.join(bad, "rule_s_v3.py"))
        SB = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(SB)
        for name, fn in [
            ("altered_alpha_in_prereg", lambda: SB.RuleS(design=V.DESIGN_H)),
            ("wrong_expected_sha", lambda: S.RuleS(design=V.DESIGN_H, expected_sha256="0" * 64)),
            ("v2_prereg_file", lambda: S.RuleS(os.path.join(W6, "prereg_rule_s.json"), design=V.DESIGN_H)),
            ("unpinned_dict", lambda: S.RuleS(pre, design=V.DESIGN_H)),
            ("no_design", lambda: S.RuleS()),
        ]:
            try:
                fn()
                tam[name] = "ACCEPTED"
            except Exception as e:  # noqa: BLE001
                tam[name] = "rejected: " + type(e).__name__
        try:
            S.RuleS(design=V.DESIGN_H, expected_sha256=V.PREREG_SHA256)
            tam["correct_expected_sha"] = "accepted"
        except Exception as e:  # noqa: BLE001
            tam["correct_expected_sha"] = "REJECTED: " + type(e).__name__
        out["tamper"] = tam
    finally:
        shutil.rmtree(base, ignore_errors=True)
    out["pass"] = bool(out["hashes"]["prereg_v3_all_equal"] and out["hashes"]["rule_s_v3_equal"] and
                       out["hashes"]["prereg_v3_task_prefix_ok"] and out["hashes"]["rule_s_v3_task_prefix_ok"] and
                       out["hashes"]["rule_canonical_equal"] and out["hashes"]["v2_unchanged"] and
                       out["rule_diff_only_registered_fields"] and out["isolated_run"]["returncode"] == 0 and
                       out["isolated_run"]["bitwise_equal_to_inplace"] and
                       out["static"]["nonstd"] == ["numpy"] and not out["static"]["absolute_path_strings"] and
                       all(v.startswith("rejected") for k, v in out["tamper"].items() if k != "correct_expected_sha")
                       and out["tamper"]["correct_expected_sha"] == "accepted")
    json.dump(out, open(os.path.join(HERE, "out", "p4_pin_isolation.json"), "w"), indent=1)
    print(json.dumps(out, indent=1)[:6000])


if __name__ == "__main__":
    main()
