"""h6lib.py -- H6 verifier (V-eval3 part H6) helpers: allow-list staging, synthetic shot files, closure classification.

Own code.  No producer module is imported here.  Sealed files are never opened (only their directory listing and
os.stat sizes are used).  Synthetic data use the verifier's own Fejer-law implementation and a CONSTANT synthetic key
for every target/KAT table (no file-ID -> key information exists or is produced).
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import shutil
import stat as statmod

import numpy as np

REPO = "/Users/topamini/code/양자연구"
R6 = os.path.join(REPO, "research", "r6_m4_redesign")
W10 = os.path.join(R6, "w10_tools")
W11 = os.path.join(R6, "w11_campaign_v4")
ALLOWLIST_V4 = os.path.join(W11, "analyst_allowlist_v4.json")
CAMPAIGN = os.path.join(W11, "campaign_v4.json")
CAMPAIGN_SHA_FILE = os.path.join(W11, "campaign_v4.sha256")
SHOT_FORMAT = "r6-campaign-v4-shots/1"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


# ------------------------------------------------------------------------------------------------ allow-list
def allowlist_sources():
    """Fixed members of analyst_allowlist_v4.json -> [(file name, absolute source path, pinned sha256)].
    The 'source' field is 'w10_tools/analyst/x (= ...)' or 'w11_campaign_v4/x'; only the first token is used."""
    al = json.load(open(ALLOWLIST_V4))
    out = []
    for m in al["fixed_members"]:
        src_rel = m["source"].split()[0]
        out.append((m["file"], os.path.join(R6, src_rel), m["sha256"]))
    return al, out


def frozen_campaign_sha():
    line = open(CAMPAIGN_SHA_FILE).read().split()
    return line[0]


def stage_analyst_dir(dst, extra_files=None, campaign_src=None, campaign_pin=None):
    """Copy ONLY the allow-list members (fixed members + campaign_v4.json) into the EMPTY directory dst; verify every
    source and every copy against the pinned sha256.  extra_files: {name: bytes} (per-campaign shot files) written
    next to them.  Returns a staging record."""
    os.makedirs(dst, exist_ok=True)
    if os.listdir(dst):
        raise RuntimeError("staging directory is not empty")
    al, members = allowlist_sources()
    rec = dict(dir=dst, members=[])
    for name, src, pin in members:
        s_src = sha256_file(src)
        shutil.copyfile(src, os.path.join(dst, name))          # plain bytes copy, no metadata, no symlink
        s_dst = sha256_file(os.path.join(dst, name))
        rec["members"].append(dict(file=name, source_rel=os.path.relpath(src, R6), pinned=pin, source_sha256=s_src,
                                   copy_sha256=s_dst, ok=(s_src == pin == s_dst)))
    csrc = campaign_src or CAMPAIGN
    cs = campaign_pin or frozen_campaign_sha()
    shutil.copyfile(csrc, os.path.join(dst, "campaign_v4.json"))
    c_dst = sha256_file(os.path.join(dst, "campaign_v4.json"))
    rec["members"].append(dict(file="campaign_v4.json", source_rel=os.path.relpath(csrc, R6),
                               pinned=cs, source_sha256=sha256_file(csrc), copy_sha256=c_dst, ok=(c_dst == cs)))
    for name, data in (extra_files or {}).items():
        with open(os.path.join(dst, name), "wb") as fh:
            fh.write(data)
        rec["members"].append(dict(file=name, source_rel="(synthetic, H6 generator)", pinned=None,
                                   source_sha256=None, copy_sha256=sha256_bytes(data), ok=True))
    rec["all_ok"] = all(m["ok"] for m in rec["members"])
    listing = sorted(os.listdir(dst))
    rec["listing"] = listing
    rec["no_symlinks"] = all(not os.path.islink(os.path.join(dst, f)) for f in listing)
    rec["all_regular"] = all(statmod.S_ISREG(os.lstat(os.path.join(dst, f)).st_mode) for f in listing)
    return rec


# ------------------------------------------------------------------------------------------------ synthetic data
def fejer(M, x):
    x = np.asarray(x, dtype=float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-14
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


def ideal_law(d, ma=4, mb=4, r=11):
    """P(x = 16u + v | d) of ideal semiclassical Shor-ECDLP (own implementation)."""
    Ma, Mb = 1 << ma, 1 << mb
    P = np.zeros((Ma, Mb))
    for k in range(r):
        fu = fejer(Ma, k / r - np.arange(Ma) / Ma)
        fv = fejer(Mb, (k * d % r) / r - np.arange(Mb) / Mb)
        P += np.outer(fu, fv)
    P /= r
    return P.ravel() / P.sum()


def mix(P, eta):
    return eta * P + (1 - eta) / P.size


def product_law(eta=0.7):
    """key-free product law: u, v independent, each concentrated on 0 (identity oracle) plus uniform noise."""
    pu = np.full(16, (1 - eta) / 16)
    pu[0] += eta
    return np.outer(pu, pu).ravel()


def cal_cells(pattern, n, flip, rng):
    bits = np.array([int(c) for c in pattern])
    rec = np.tile(bits, (n, 1)) ^ (rng.random((n, 8)) < flip)
    u = sum(rec[:, i] << i for i in range(4))
    v = sum(rec[:, 4 + i] << i for i in range(4))
    return (16 * u + v).astype(np.int64)


def law_cells(Q, n, rng):
    return rng.choice(256, size=n, p=Q / Q.sum()).astype(np.int64)


def make_shot_file(campaign, job, cells_by_id, campaign_sha=None, drop=None, short=None):
    """Shot file in the r6-campaign-v4-shots/1 format (API.md section 3), PUBs in the registered order."""
    jd = [j for j in campaign["jobs"] if j["name"] == job][0]
    pubs = []
    for idx, p in enumerate(jd["pubs"]):
        if drop and p["id"] in drop:
            continue
        cells = cells_by_id[p["id"]]
        if short and p["id"] in short:
            cells = cells[:-1]
        raw = cells.astype(np.uint8).tobytes()
        pubs.append(dict(index=idx, id=p["id"], n=int(len(cells)), cells_b64=base64.b64encode(raw).decode("ascii"),
                         cells_sha256=sha256_bytes(raw), metadata_id_checked=True, shots_registered=int(p["shots"])))
    out = dict(format=SHOT_FORMAT, job=job, campaign_sha256=campaign_sha, ma=4, mb=4, registers=dict(a="ca", b="cb"),
               record_convention="ca[i] -> bit i, cb[i] -> bit 4+i; u = sum ca[i] 2^i, v = sum cb[i] 2^i; x = 16u+v",
               row_order="synthetic i.i.d. rows (H6 verifier)", exporter_sha256="synthetic-H6", pubs=pubs)
    return json.dumps(out, indent=1).encode()


def synthetic_cells(campaign, scenario, seed, d_syn=4, eta=0.8):
    """{job: {id: cells}}.  scenario 'signal': every target and KAT table from the SAME law mix(P(.|d_syn), eta)
    (one constant synthetic key, so no ID carries distinct key information); KF from a key-free product law; CAL from
    the public pattern with 2 % bit flips.  scenario 'null': target/KAT/KF tables uniform."""
    rng = np.random.default_rng(seed)
    pats = campaign["calibration"]["patterns"]
    Qs = mix(ideal_law(d_syn), eta)
    U = np.full(256, 1 / 256)
    out = {}
    for j in campaign["jobs"]:
        cj = {}
        for p in j["pubs"]:
            n = int(p["shots"])
            if p["role"] == "cal":
                cj[p["id"]] = cal_cells(pats[p["id"]], n, 0.02, rng)
            elif scenario == "signal":
                cj[p["id"]] = law_cells(product_law() if p["role"] == "kf" else Qs, n, rng)
            else:
                cj[p["id"]] = law_cells(U, n, rng)
        out[j["name"]] = cj
    return out


# ------------------------------------------------------------------------------------------------ classification
def roots_for(log):
    info = log["info"]
    base = nfc(info["base_prefix"])
    pref = nfc(info["prefix"])
    np_dirs = set()
    for name, m in log["new_modules"].items():
        if name == "numpy" and m.get("file"):
            np_dirs.add(nfc(os.path.dirname(m["file"])))
    return dict(analyst=nfc(info["analyst_dir"]), stdlib=os.path.join(base, "lib", "python3.11"),
                base=base, prefix=pref, site=os.path.join(pref, "lib", "python3.11", "site-packages"),
                numpy=sorted(np_dirs)[0] if np_dirs else None, repo=nfc(REPO),
                venv=nfc(os.path.join(REPO, ".venv")))


def nfc(p):
    """NFC-normalised realpath (macOS tools may print the Korean path component in NFD)."""
    import unicodedata
    return unicodedata.normalize("NFC", os.path.realpath(p)) if p else p


def _under(p, root):
    return root is not None and (p == root or p.startswith(root.rstrip("/") + "/"))


def classify_path(p, roots, cwd):
    if p is None or p.startswith("<fd"):
        return "fd"
    q = p if os.path.isabs(p) else os.path.join(cwd, p)
    q = nfc(q)
    if _under(q, roots["analyst"]):
        return "analyst_dir"
    if roots["numpy"] and _under(q, roots["numpy"]):
        return "numpy"
    if _under(q, roots["stdlib"]):
        return "stdlib"
    if _under(q, roots["site"]):
        return "site_packages_other" if q != roots["site"] else "site_packages_dir"
    if _under(q, roots["prefix"]):
        return "venv_other"
    if _under(q, roots["base"]):
        return "python_base_other"
    if _under(q, roots["repo"]):
        return "REPO_NON_RUNTIME"
    if q.startswith("/dev/"):
        return "dev"
    return "OTHER"


CLOSURE_PHASES = ("analyst-load", "analyze", "cli")


def analyse_log(log, allowed_in_dir, forbidden_sha, forbidden_names, rule_tamper_marker=None):
    """Classify one audited run.  Returns a summary dict with violations listed."""
    roots = roots_for(log)
    cwd = roots["analyst"]
    ev = [e for e in log["events"] if e[0] in CLOSURE_PHASES]
    opens = [e for e in ev if e[1] == "open"]
    cls_open = {}
    viol = []
    analyst_files_opened = set()
    writes = []
    openers = {}
    cache_probes = []
    for _, _, path, mode, flags, imm, org in opens:
        c = classify_path(path, roots, cwd)
        cls_open[c] = cls_open.get(c, 0) + 1
        is_write = (mode is not None and any(ch in str(mode) for ch in "wax+")) or \
                   (isinstance(flags, int) and (flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)))
        if c == "analyst_dir":
            full = nfc(path if os.path.isabs(path) else os.path.join(cwd, path))
            rel = os.path.relpath(full, cwd)
            who = _short(imm, roots, cwd)
            openers.setdefault(rel + (" [w]" if is_write else ""), set()).add(who)
            if not is_write and not os.path.exists(full) and rel.startswith("__pycache__/") and \
                    str(imm).startswith("<frozen importlib"):
                cache_probes.append(rel)               # import-system probe of an absent bytecode cache (-B)
                continue
            analyst_files_opened.add((rel, "w" if is_write else "r"))
            if is_write and not (rel.startswith("out/decode_") and rel.endswith(".json")):
                viol.append(f"write in analyst dir outside out/decode_*.json: {rel}")
            if not is_write and rel not in allowed_in_dir:
                viol.append(f"read of non-allow-listed file in analyst dir: {rel}")
        elif c in ("REPO_NON_RUNTIME", "OTHER", "site_packages_other", "venv_other"):
            viol.append(f"open outside allowed roots [{c}]: {path}")
        elif is_write:
            viol.append(f"write outside analyst out dir [{c}]: {path}")
    listings = []
    for e in ev:
        if e[1] in ("os.listdir", "os.scandir", "glob.glob", "glob.glob/2", "os.walk", "os.fwalk"):
            c = classify_path(e[2] if e[2] not in (None, "None") else cwd, roots, cwd)
            listings.append((e[1], c))
            if c in ("REPO_NON_RUNTIME", "OTHER", "site_packages_other", "venv_other"):
                viol.append(f"directory listing outside allowed roots [{c}]: {e[2]}")
    bad_events = [e for e in ev if e[1].startswith(("subprocess.", "os.system", "os.exec", "os.posix_spawn",
                                                    "os.spawn", "os.fork", "socket.", "urllib.", "http.",
                                                    "ftplib.", "smtplib.", "webbrowser.", "pty.", "sqlite3.",
                                                    "os.remove", "os.unlink", "os.rename", "os.rmdir",
                                                    "shutil.", "os.symlink", "os.link", "os.chmod", "os.chdir",
                                                    "sys.settrace", "sys.addaudithook", "os.putenv", "os.unsetenv",
                                                    "ctypes.dlopen"))]
    env_events = []
    for b in bad_events:
        who = _short(b[5], roots, cwd)
        if b[1] in ("os.putenv", "os.unsetenv") and who.startswith("numpy:"):
            env_events.append(f"{b[1]} {b[2]} by {who}")   # numpy's own OpenBLAS setting at import (benign)
            continue
        if b[1] == "ctypes.dlopen" and (who.startswith("numpy:") or who.startswith("stdlib:")) and \
                (b[2] in (None, "None") or classify_path(str(b[2]), roots, cwd) in ("numpy", "stdlib", "python_base_other")):
            env_events.append(f"{b[1]} {b[2]} by {who}")
            continue
        viol.append(f"forbidden event in closure: {b[1]} {b[2]} by {who}")
    mkdirs = [e[2] for e in ev if e[1] == "os.mkdir"]
    for m in mkdirs:
        if classify_path(m, roots, cwd) != "analyst_dir":
            viol.append(f"mkdir outside analyst dir: {m}")
    # exec / compile code objects
    exe = sorted({(e[1], classify_path(e[2], roots, cwd) if e[2] and not e[2].startswith("<") else e[2],
                   os.path.basename(e[2]) if e[2] and not e[2].startswith("<") else None, _short(e[6], roots, cwd))
                  for e in ev if e[1] in ("exec", "compile")}, key=str)
    for kind, c, base, who in exe:
        if isinstance(c, str) and c.startswith("<") and not who.startswith(("stdlib:", "numpy:", "analyst_dir:")):
            viol.append(f"{kind} of string code by {who}")
        if c == "analyst_dir" and base not in ("analyst.py", "rule_s_v3.py"):
            viol.append(f"{kind} of unexpected file in analyst dir: {base}")
        elif c not in ("analyst_dir", "stdlib", "numpy") and not (isinstance(c, str) and c.startswith("<")):
            viol.append(f"{kind} of code outside allowed roots: {c} {base}")
    # modules loaded during the closure phases
    mod_cls = {}
    mod_viol = []
    for name, m in log["new_modules"].items():
        f = m.get("file") or m.get("origin")
        if name in ("analyst",) or name.startswith("rule_s_v3"):
            c = classify_path(f, roots, cwd) if f and os.path.isabs(str(f)) else "analyst_dir"
        elif f in (None, "built-in", "frozen") or (f and not os.path.isabs(str(f))):
            c = "builtin_or_frozen"
        else:
            c = classify_path(f, roots, cwd)
        mod_cls.setdefault(c, []).append(name)
        top = name.split(".")[0]
        if top in forbidden_names:
            mod_viol.append(name)
        if c not in ("stdlib", "numpy", "builtin_or_frozen", "analyst_dir"):
            mod_viol.append(f"{name} [{c}] {f}")
    for mv in mod_viol:
        viol.append(f"module outside stdlib/numpy/analyst: {mv}")
    top_new = sorted({n.split(".")[0] for n in log["new_modules"]})
    non_std = sorted(t for t in top_new if t not in _stdlib_names() and t not in ("numpy", "analyst")
                     and not t.startswith("rule_s_v3"))
    if non_std:
        viol.append(f"non-stdlib top-level modules: {non_std}")
    # sha256 of every non-stdlib, non-numpy file opened, compared with forbidden files (dmsim, compilers, referee ...)
    sha_hits = []
    for rel, rw in sorted(analyst_files_opened):
        p = os.path.join(cwd, rel)
        if rw == "r" and os.path.isfile(p):
            s = sha256_file(p)
            if s in forbidden_sha:
                sha_hits.append((rel, forbidden_sha[s]))
    for h in sha_hits:
        viol.append(f"opened file equals forbidden file: {h}")
    # executed Python functions in analyst / rule code
    funcs = {}
    venv_hook = []
    for ph, fn, name, cnt in log["calls"]:
        if ph not in CLOSURE_PHASES:
            continue
        c = classify_path(fn, roots, cwd) if fn and not fn.startswith("<") else fn
        if c == "analyst_dir":
            funcs.setdefault(os.path.basename(fn), {})[name] = funcs.get(os.path.basename(fn), {}).get(name, 0) + cnt
        elif str(fn).endswith("site-packages/_virtualenv.py"):
            venv_hook.append(f"_virtualenv.py:{name} x{cnt}")   # R1 runtime: uv/virtualenv meta-path hook from .pth
        elif c not in ("stdlib", "numpy") and not (isinstance(c, str) and c.startswith("<")) and \
                not str(fn).endswith("driver.py"):
            viol.append(f"Python function executed outside allowed roots: {fn}:{name}")
    marker = None
    if rule_tamper_marker:
        marker = os.path.exists(os.path.join(cwd, rule_tamper_marker))
        if marker:
            viol.append("tampered rule code was executed (marker file exists)")
    # import attempts (audit 'import' events) in the closure phases: failed attempts and forbidden names
    attempted = [e[2] for e in ev if e[1] == "import"]
    loaded = set(log["new_modules"]) | set(log["pre_modules"])
    failed = sorted({n for n in attempted if n not in loaded})
    forb_att = sorted({n for n in attempted if n.split(".")[0] in forbidden_names})
    for n in forb_att:
        viol.append(f"attempted import of forbidden module: {n}")
    # every event of every phase (incl. harness) that names a path inside the repository
    repo = roots["repo"]
    venv = roots["venv"]
    rp_all, rp_nonvenv = 0, []
    for e in log["events"]:
        for x in (e[2], e[5] if len(e) > 5 else None):
            if isinstance(x, str) and x.startswith("/"):
                q = nfc(x.rpartition(":")[0] if (x is not e[2]) else x)
                if _under(q, repo):
                    rp_all += 1
                    if not _under(q, venv):
                        rp_nonvenv.append(f"{e[0]}:{e[1]}:{x}")
    for x in rp_nonvenv:
        if not x.startswith(("harness:", "post:")):
            viol.append(f"repository path (outside the runtime venv) in closure event: {x}")
    pre_non_std = {n: m["file"] for n, m in log["pre_modules"].items()
                   if m.get("file") and classify_path(m["file"], roots, cwd) not in ("stdlib", "builtin_or_frozen")}
    return dict(status=log["status"], error_type=log["error_type"], error_message=log["error_message"],
                result=log["result"], roots={k: (v if k != "repo" else "<repo root>") for k, v in roots.items()
                                             if k in ("stdlib", "numpy", "site")},
                n_open_events=len(opens), open_classes=cls_open, analyst_dir_files=sorted(analyst_files_opened),
                listings=sorted({f"{a}:{b}" for a, b in listings}), exec_compile=[list(x) for x in exe],
                module_classes={k: len(v) for k, v in mod_cls.items()},
                analyst_dir_modules=sorted(mod_cls.get("analyst_dir", [])), top_level_new_modules=top_new,
                executed_functions=funcs, pre_loaded_non_stdlib=pre_non_std, rule_tamper_marker_exists=marker,
                analyst_dir_openers={k: sorted(v) for k, v in sorted(openers.items())},
                import_cache_probes_absent=sorted(set(cache_probes)), benign_runtime_events=sorted(set(env_events)),
                runtime_venv_hook_calls=venv_hook, import_attempts=len(attempted), import_attempts_failed=failed,
                forbidden_import_attempts=forb_att, events_naming_repo_path_all_phases=rp_all,
                events_naming_repo_path_outside_venv=rp_nonvenv[:20], violations=viol)


def _short(loc, roots, cwd):
    """'file:function' -> 'class:basename:function' (class from classify_path)."""
    if not loc or loc == "None":
        return "none"
    fn, _, func = str(loc).rpartition(":")
    if fn.startswith("<"):
        return f"{fn}:{func}"
    return f"{classify_path(fn, roots, cwd)}:{os.path.basename(fn)}:{func}"


_STD = None


def _stdlib_names():
    global _STD
    if _STD is None:
        import sys
        _STD = set(sys.stdlib_module_names) | {"__main__", "__future__"}
    return _STD
