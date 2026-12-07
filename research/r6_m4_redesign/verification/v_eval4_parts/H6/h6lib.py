"""h6lib.py -- library of the H6 verifier (campaign v4.1 analyst isolation).  Written for this check; no producer
code is imported here.

Parts: paths and pins, staging of an empty analyst directory, the operator-side pre-flight check, synthetic shot files
(own Fejer law, own exporter), an independent KF-G implementation (pure Python, from the registration's text), and
the classifier of the audit logs written by h6_driver.py.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import shutil
import tempfile
import unicodedata

import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REPO = "/Users/topamini/code/양자연구"
W13 = os.path.join(R6, "w13_campaign_v4_1")
CAMPAIGN = os.path.join(W13, "campaign_v4_1.json")
CAMPAIGN_SHA_FILE = os.path.join(W13, "campaign_v4_1.sha256")
ALLOWLIST = os.path.join(W13, "analyst_allowlist_v4_1.json")
SEALED_HOME = "/Users/topamini/r6_sealed_campaign_v4_1"
PY_R1 = os.path.join(REPO, ".venv/bin/python")
FIXED = ("analyst.py", "rule_s_v3.py", "prereg_rule_s_v3.json", "analyst_view.json", "kfg_v41.py", "analyst_v41.py")
PER_CAMPAIGN = ("campaign_v4_1.json", "shots_A.json", "shots_B.json")
CODE_FILES = ("analyst.py", "rule_s_v3.py", "kfg_v41.py", "analyst_v41.py")
OUT_NAMES = ("decode_A.json", "decode_B.json", "kfg_A.json", "kfg_B.json")
SHOT_FORMAT = "r6-campaign-v4-shots/1"


def nfc(p):
    return unicodedata.normalize("NFC", p) if isinstance(p, str) else p


def nfd(p):
    return unicodedata.normalize("NFD", p)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    with open(p, "rb") as fh:
        return sha256_bytes(fh.read())


def registered_sha():
    with open(CAMPAIGN_SHA_FILE) as fh:
        return fh.read().split()[0]


def load_json(p):
    with open(p, "rb") as fh:
        return json.loads(fh.read().decode("utf-8"))


def allowlist_members():
    al = load_json(ALLOWLIST)
    out = []
    for m in al["fixed_members"]:
        src = m["source"].split()[0]
        out.append(dict(file=m["file"], source=src, source_abs=os.path.join(R6, src), sha256=m["sha256"],
                        kind=m["kind"]))
    return al, out


# ============================================================================================ staging
def stage_analyst_dir(base, shot_bytes, campaign_bytes=None, tag="run"):
    """New EMPTY directory under `base`; byte copies of the 6 fixed allow-list members (sha256 checked against the
    allow-list before and after the copy), the frozen campaign file and the given shot files.  Returns (dir, manifest)."""
    _, mem = allowlist_members()
    d = tempfile.mkdtemp(prefix=f"adir_{tag}_", dir=base)
    if os.listdir(d):
        raise RuntimeError("staging dir not empty")
    man = {}
    for m in mem:
        with open(m["source_abs"], "rb") as fh:
            raw = fh.read()
        if sha256_bytes(raw) != m["sha256"]:
            raise RuntimeError(f"source {m['source']} != allow-list pin")
        dst = os.path.join(d, m["file"])
        with open(dst, "wb") as fh:
            fh.write(raw)
        if sha256_file(dst) != m["sha256"]:
            raise RuntimeError("copy mismatch")
        man[m["file"]] = m["sha256"]
    if campaign_bytes is None:
        with open(CAMPAIGN, "rb") as fh:
            campaign_bytes = fh.read()
    with open(os.path.join(d, "campaign_v4_1.json"), "wb") as fh:
        fh.write(campaign_bytes)
    man["campaign_v4_1.json"] = sha256_bytes(campaign_bytes)
    for name, raw in shot_bytes.items():
        with open(os.path.join(d, name), "wb") as fh:
            fh.write(raw)
        man[name] = sha256_bytes(raw)
    return d, man


def preflight(adir, expected_shots=("shots_A.json", "shots_B.json")):
    """Operator-side check BEFORE the analyst runs (this verifier's own rule): the directory holds exactly the
    allow-list files (regular files, no links, no sub-directories), every fixed member has its allow-list sha256 and
    the campaign file has the published registration sha256.  Returns (ok, problems)."""
    _, mem = allowlist_members()
    want = set(m["file"] for m in mem) | {"campaign_v4_1.json"} | set(expected_shots)
    probs = []
    names = set(os.listdir(adir))
    for n in sorted(names - want):
        probs.append(f"extra entry {n}")
    for n in sorted(want - names):
        probs.append(f"missing {n}")
    for n in sorted(names & want):
        p = os.path.join(adir, n)
        if os.path.islink(p):
            probs.append(f"symlink {n}")
        elif not os.path.isfile(p):
            probs.append(f"not a regular file {n}")
    for m in mem:
        p = os.path.join(adir, m["file"])
        if os.path.isfile(p) and sha256_file(p) != m["sha256"]:
            probs.append(f"sha256 {m['file']} != allow-list")
    p = os.path.join(adir, "campaign_v4_1.json")
    if os.path.isfile(p) and sha256_file(p) != registered_sha():
        probs.append("campaign sha256 != published registration sha256")
    return (not probs), probs


# ============================================================================================ synthetic data
R = 11
MA = MB = 4


def fejer16(x):
    """F_16(x) = (sin(16 pi x) / (16 sin(pi x)))^2 with period 1 and F(0) = 1 (own implementation)."""
    x = np.asarray(x, float)
    f = x - np.floor(x + 0.5)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-14
    out[nz] = (np.sin(16 * np.pi * f[nz]) / (16 * np.sin(np.pi * f[nz]))) ** 2
    return out


def shor_law(d):
    """P[x = 16 u + v | d] = (1/r) sum_k F16(k/r - u/16) F16(k d / r - v/16)  (own implementation)."""
    P = np.zeros((16, 16))
    u = np.arange(16)
    for k in range(R):
        a = fejer16(k / R - u / 16)
        b = fejer16(((k * d) % R) / R - u / 16)
        P += np.outer(a, b)
    P /= R
    return (P / P.sum()).ravel()


def kf_product_law(eps=0.15):
    """Product law of the delivered KF under product noise: (1-eps) delta(u=0) + eps U  x  (1-eps) F16(1/32 - v/16) + eps U."""
    pu = np.full(16, eps / 16)
    pu[0] += 1 - eps
    fv = fejer16(1 / 32 - np.arange(16) / 16)
    fv = fv / fv.sum()
    pv = (1 - eps) * fv + eps / 16
    return np.outer(pu, pv).ravel()


def kf_diag_law(boost=0.6):
    P = np.ones((16, 16))
    P[np.arange(16), np.arange(16)] += boost
    return (P / P.sum()).ravel()


def cal_cells(bits, n, rng, flip=0.02):
    b = np.array(bits)[None, :] ^ (rng.random((n, 8)) < flip)
    u = sum(b[:, i].astype(np.int64) << i for i in range(4))
    v = sum(b[:, 4 + i].astype(np.int64) << i for i in range(4))
    return 16 * u + v


def scenario_laws(scen, syn_key=4):
    U = np.full(256, 1 / 256)
    sig = 0.8 * shor_law(syn_key) + 0.2 * U
    if scen == "signal":
        return dict(target=sig, kat=sig, kf=kf_product_law())
    if scen == "null":
        return dict(target=U, kat=U, kf=U)
    if scen == "kf_dependent":
        return dict(target=sig, kat=sig, kf=0.5 * shor_law(syn_key) + 0.5 * U)
    if scen == "kf_diag":
        return dict(target=sig, kat=sig, kf=kf_diag_law())
    raise ValueError(scen)


def make_shot_files(campaign_bytes, scen, seed, syn_key=4, campaign_sha_field="registered", short_kf=None):
    """Own exporter: {name: bytes} for shots_A.json and shots_B.json in the REGISTERED PUB order of the campaign file.
    The same synthetic key is used for every target and KAT table (no ID carries key information)."""
    camp = json.loads(campaign_bytes.decode("utf-8"))
    pats = camp["calibration"]["patterns"]
    laws = scenario_laws(scen, syn_key)
    rng = np.random.default_rng(seed)
    csha = sha256_bytes(campaign_bytes) if campaign_sha_field == "registered" else campaign_sha_field
    files = {}
    for job in camp["jobs"]:
        pubs = []
        for idx, p in enumerate(job["pubs"]):
            n = int(p["shots"])
            if p["role"] == "cal":
                cells = cal_cells([int(c) for c in pats[p["id"]]], n, rng)
            else:
                cells = rng.choice(256, size=n, p=laws[p["role"]])
            if short_kf and job["name"] == short_kf and p["role"] == "kf":
                cells = cells[: n - 1]
            raw = np.asarray(cells, dtype=np.uint8).tobytes()
            pubs.append(dict(index=idx, id=p["id"], n=int(len(cells)), cells_b64=base64.b64encode(raw).decode("ascii"),
                             cells_sha256=sha256_bytes(raw), metadata_id_checked=True, shots_registered=n))
        out = dict(format=SHOT_FORMAT, job=job["name"], ma=MA, mb=MB, registers=dict(a="ca", b="cb"),
                   row_order="synthetic i.i.d. rows (H6 verifier)", exporter_sha256="h6-verifier-synthetic",
                   pubs=pubs)
        if csha is not None:
            out["campaign_sha256"] = csha
        files[f"shots_{job['name']}.json"] = json.dumps(out, indent=1).encode()
    return files


# ============================================================================================ independent KF-G
def kfg_log_e_indep(cells, num=2, den=8, lams=(0.1, 0.3, 0.5, 0.8)):
    """Independent KF-G (pure Python loops, from the registration's kf_g.statistic text)."""
    c0 = [0] * 256
    c1 = [0] * 256
    for t, x in enumerate(cells):
        if t % den < num:
            c0[int(x)] += 1
        else:
            c1[int(x)] += 1
    n0, n1 = sum(c0), sum(c1)
    a0 = [(sum(c0[16 * u + v] for v in range(16)) + 0.5) / (n0 + 8) for u in range(16)]
    b0 = [(sum(c0[16 * u + v] for u in range(16)) + 0.5) / (n0 + 8) for v in range(16)]
    a1 = [sum(c1[16 * u + v] for v in range(16)) for u in range(16)]
    b1 = [sum(c1[16 * u + v] for u in range(16)) for v in range(16)]
    den_ll = math.fsum(c * math.log(c / n1) for c in a1 if c > 0) + math.fsum(c * math.log(c / n1) for c in b1 if c > 0)
    lls = []
    for lam in lams:
        s = []
        for x in range(256):
            if c1[x]:
                u, v = divmod(x, 16)
                q = lam * (c0[x] + 0.5) / (n0 + 128) + (1 - lam) * a0[u] * b0[v]
                s.append(c1[x] * math.log(q))
        lls.append(math.fsum(s))
    m = max(lls)
    return m + math.log(math.fsum(math.exp(l - m) for l in lls) / len(lls)) - den_ll


# ============================================================================================ log classification
FORBIDDEN_MODULE_ROOTS = (
    "qiskit", "qiskit_aer", "qiskit_ibm_runtime", "qiskit_qasm3_import", "scipy", "sympy", "mqt", "pandas", "torch",
    "dmsim", "decoder", "referee", "referee_v4", "referee_v41", "referee_hw", "circuit_audit", "circuit_audit_w10",
    "compile_hdirect", "compile_ldirect", "kf_build", "v41sim", "v41lib", "prejob_v41", "pub_order_v41", "operator_v41",
    "export_shots", "export_hw", "budget", "budget_hw", "leakscan", "w10lib", "flib", "mlib", "clib", "physlib",
    "stresslib", "m2_mc", "isa_audit", "referee_isa_audit", "hwmodel", "common", "reblind", "hwlib", "tlib", "rule_s",
)


def runtime_roots(sysinfo):
    base = os.path.realpath(sysinfo["base_prefix"])
    prefix = os.path.realpath(sysinfo["prefix"])
    stdlib = os.path.join(base, "lib", "python3.11")
    site = os.path.join(prefix, "lib", "python3.11", "site-packages")
    return dict(base=nfc(base), prefix=nfc(prefix), stdlib=nfc(stdlib), site=nfc(site),
                numpy=nfc(os.path.join(site, "numpy")), lib_dynload=nfc(os.path.join(stdlib, "lib-dynload")))


def _under(p, root):
    return p == root or p.startswith(root.rstrip("/") + "/")


def classify_path(p, cwd, adir, harness, roots):
    if isinstance(p, int):
        return "fd"
    if p is None:
        return "none"
    if not os.path.isabs(p):
        p = os.path.join(cwd, p)
    rp = nfc(os.path.realpath(p))
    ap = nfc(os.path.abspath(p))
    adir_r = nfc(os.path.realpath(adir))
    if _under(ap, adir_r) or _under(ap, nfc(os.path.abspath(adir))):
        return "analyst_dir" if _under(rp, adir_r) else "analyst_dir_link_outside"
    if _under(rp, nfc(os.path.realpath(harness))):
        return "harness"
    if _under(rp, roots["numpy"]):
        return "numpy"
    if _under(rp, roots["site"]):
        return "site_other"
    if _under(rp, roots["stdlib"]):
        return "stdlib"
    if _under(rp, roots["base"]):
        return "python_base"
    if rp.startswith("/dev/"):
        return "dev"
    return "other"


def analyse_log(log, adir, harness, cwd, out_dir, entry_name="analyst_v41.py"):
    """Return dict(counts..., violations=[...]) for one driver log."""
    roots = runtime_roots(log["sys"])
    viol = []
    adir_abs = nfc(os.path.realpath(adir))
    out_abs = nfc(os.path.realpath(out_dir)) if os.path.isabs(out_dir) else nfc(os.path.realpath(os.path.join(cwd, out_dir)))
    allowed_read = set(FIXED) | set(PER_CAMPAIGN)
    allowed_out = set(OUT_NAMES)
    opens = {}
    ad_files_read, ad_files_written, pyc_probes = {}, {}, []
    repo_events = 0
    repo_outside_runtime = 0
    sealed_hits = 0
    for e in log["events"]:
        if e["phase"] not in ("load", "run"):
            continue
        blob = json.dumps(e, ensure_ascii=False)
        if REPO in nfc(blob) or nfd(REPO) in blob:
            repo_events += 1
            paths = [e.get("path"), e.get("filename")] + [a for a in e.get("args", []) if isinstance(a, str)]
            for p in paths:
                if isinstance(p, str) and (REPO in nfc(p)):
                    rp = nfc(os.path.realpath(p)) if os.path.isabs(p) else p
                    if not (_under(rp, roots["prefix"]) or _under(rp, roots["base"])):
                        repo_outside_runtime += 1
        if "sealed" in blob.lower() or nfc(SEALED_HOME) in nfc(blob):
            sealed_hits += 1
        if e["ev"] == "open":
            cat = classify_path(e.get("path"), cwd, adir, harness, roots)
            mode = str(e.get("mode") or "r")
            flags = e.get("flags") or 0
            writing = any(c in mode for c in "wax+") or (flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)) != 0
            opens[cat] = opens.get(cat, 0) + 1
            p = e.get("path")
            full = p if (isinstance(p, str) and os.path.isabs(p)) else os.path.join(cwd, str(p))
            full = nfc(os.path.realpath(full))
            if cat == "analyst_dir":
                rel = os.path.relpath(full, adir_abs)
                if writing:
                    if os.path.dirname(full) == out_abs and os.path.basename(full) in allowed_out:
                        ad_files_written[rel] = ad_files_written.get(rel, 0) + 1
                    else:
                        viol.append(("write_outside_outputs", rel))
                else:
                    if rel in allowed_read:
                        ad_files_read[rel] = ad_files_read.get(rel, 0) + 1
                    elif rel.startswith("__pycache__/") and rel.endswith(".pyc") and not e.get("exists"):
                        pyc_probes.append(rel)
                    else:
                        viol.append(("read_non_allowlisted_in_analyst_dir", rel, bool(e.get("exists"))))
            elif cat in ("stdlib", "numpy", "python_base", "dev"):
                if writing and cat != "dev":
                    viol.append(("write_runtime", full))
                if cat == "python_base" and not full.endswith((".dylib", ".so")):
                    viol.append(("open_python_base_other", full))
            elif cat == "harness":
                fr = e.get("frames") or []
                if not fr or "h6_driver.py" not in fr[0]:
                    viol.append(("harness_file_opened_by_non_driver", full))
            else:
                viol.append(("open_outside_allowed_roots", cat, full))
        elif e["ev"] == "import":
            mod = str(e.get("module"))
            root = mod.split(".")[0]
            if root in FORBIDDEN_MODULE_ROOTS:
                viol.append(("forbidden_import_attempt", mod))
        elif e["ev"] in ("exec", "compile"):
            fn = e.get("code") if e["ev"] == "exec" else e.get("filename")
            fn = str(fn)
            if fn.startswith("<code "):
                fn = fn[6:].rsplit(":", 1)[0]
            if fn.startswith("<") or fn in ("None",):
                continue
            cat = classify_path(fn, cwd, adir, harness, roots)
            if cat == "analyst_dir":
                if os.path.basename(fn) not in CODE_FILES and os.path.basename(fn) != "bad_analyst.py":
                    viol.append((e["ev"] + "_non_code_file_in_analyst_dir", fn))
            elif cat not in ("stdlib", "numpy", "harness"):
                viol.append((e["ev"] + "_outside_allowed_roots", cat, fn))
        elif e["ev"] in ("os.listdir", "os.scandir"):
            p = e.get("args", [None])[0]
            p = "." if p in (None, "None") else p
            cat = classify_path(p, cwd, adir, harness, roots)
            if cat not in ("analyst_dir", "stdlib", "numpy", "site_other", "python_base"):
                viol.append(("listdir_outside", cat, p))
        elif e["ev"].startswith(("subprocess.", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork",
                                 "os.kill", "socket.", "urllib.", "http.", "ftplib.", "smtplib.", "webbrowser.",
                                 "os.remove", "os.unlink", "os.rmdir", "os.rename", "shutil.rmtree", "os.symlink",
                                 "os.link", "os.chmod", "os.truncate", "os.putenv", "os.unsetenv", "pty.",
                                 "sqlite3.", "marshal.load", "pickle.find_class", "mmap.")):
            if e["ev"] in ("os.putenv", "os.unsetenv") and any("OPENBLAS" in str(a) for a in e.get("args", [])):
                continue
            if e["ev"] == "marshal.loads" and (e.get("frames") or [""])[0].startswith("<frozen importlib._bootstrap_external>"):
                continue
            viol.append(("forbidden_event", e["ev"], e.get("args")))
        elif e["ev"] == "os.mkdir":
            p = (e.get("args") or [None])[0]
            pp = p if (isinstance(p, str) and os.path.isabs(p)) else os.path.join(cwd, str(p))
            if nfc(os.path.realpath(pp)) != out_abs:
                viol.append(("mkdir_not_out_dir", p))
        elif e["ev"] == "ctypes.dlopen":
            a = e.get("args", [None])[0]
            if a not in (None, "None"):
                viol.append(("ctypes_dlopen", a))
    # executed functions
    call_cats = {}
    calls_by_file = {}
    for fn, name, cnt in log["calls"]:
        if fn.startswith("<"):
            cat = "frozen_or_string"
        elif os.path.basename(fn) == "_virtualenv.py" and _under(nfc(os.path.realpath(fn)), roots["site"]):
            cat = "venv_import_hook"
        else:
            cat = classify_path(fn, cwd, adir, harness, roots)
        call_cats[cat] = call_cats.get(cat, 0) + cnt
        if cat == "analyst_dir":
            calls_by_file.setdefault(os.path.basename(fn), set()).add(name)
        elif cat not in ("stdlib", "numpy", "harness", "frozen_or_string", "python_base", "venv_import_hook"):
            viol.append(("function_outside_allowed_roots", cat, fn, name))
    # modules
    start = set(log["startup_modules"])
    mod_cats = {}
    ad_mods = []
    new_mods = [m for m in log["modules_end"] if m not in start]
    for m in new_mods:
        info = log["modules_end"][m]
        f = info.get("file") or info.get("origin")
        if f in (None, "built-in", "frozen") or (isinstance(f, str) and not os.path.isabs(f)):
            cat = "builtin_frozen"
        else:
            cat = classify_path(f, cwd, adir, harness, roots)
        mod_cats[cat] = mod_cats.get(cat, 0) + 1
        if cat == "analyst_dir":
            ad_mods.append(m)
        if m.split(".")[0] in FORBIDDEN_MODULE_ROOTS:
            viol.append(("forbidden_module_loaded", m))
        if cat not in ("builtin_frozen", "stdlib", "numpy", "analyst_dir", "python_base"):
            viol.append(("module_outside_allowed_roots", m, cat, f))
    return dict(opens=opens, analyst_dir_reads=ad_files_read, analyst_dir_writes=ad_files_written,
                pyc_probes=sorted(set(pyc_probes)), n_events=len(log["events"]),
                n_import_events=sum(1 for e in log["events"] if e["ev"] == "import" and e["phase"] in ("load", "run")),
                failed_or_all_imports=sorted({str(e.get("module")) for e in log["events"]
                                              if e["ev"] == "import" and e["phase"] in ("load", "run")}),
                repo_path_events=repo_events, repo_paths_outside_runtime=repo_outside_runtime,
                sealed_string_events=sealed_hits, call_categories=call_cats,
                functions_in_analyst_dir={k: sorted(v) for k, v in calls_by_file.items()},
                new_module_categories=mod_cats, n_new_modules=len(new_mods), analyst_dir_modules=sorted(ad_mods),
                event_types=sorted({e["ev"] for e in log["events"] if e["phase"] in ("load", "run")}),
                violations=viol)


def classify_dyld(stderr_text, roots, adir):
    """dyld image paths printed by DYLD_PRINT_LIBRARIES ("dyld[pid]: /path")."""
    cats = {}
    bad = []
    other_msgs = 0
    for line in stderr_text.splitlines():
        if not line.startswith("dyld["):
            continue
        p = line.split("]", 1)[1].lstrip(":").strip()
        if p.startswith("<") and ">" in p:
            p = p.split(">", 1)[1].strip()
        if not p.startswith("/"):
            other_msgs += 1
            continue
        rp = nfc(os.path.realpath(p))
        if rp.startswith(("/usr/lib/", "/System/")) or p.startswith(("/usr/lib/", "/System/")):
            c = "system"
        elif _under(rp, roots["numpy"]):
            c = "numpy"
        elif _under(rp, roots["base"]):
            c = "python"
        else:
            c = "other"
            bad.append(rp)
        cats[c] = cats.get(c, 0) + 1
    cats["non_image_messages"] = other_msgs
    return cats, bad


def scan_ids(text, ids):
    return sum(text.count(i) for i in ids)
