"""h6lib.py -- V-eval5 H6 (independent verifier): shared helpers.

Written for this verification only.  Producer code is NOT imported here; the pinned producer C3 check is loaded only
by h6_c3.py / h6_chain.py for comparison, from hash-verified bytes.

Contents
  * paths and pins (registration, allow-list, fixed members), read with sha256 checks
  * stage_clean_dir(): a NEW empty analyst directory with exactly the allow-list members + registration + shots_<job>
  * my_c3(): my own implementation of the registered C3 directory rule (allow-list 'directory_check_C3' and
    registration operator_chain.analyst_directory_C3), written from the rule text
  * make_shots(): my own synthetic shot files (own ideal law, own export format writer), no per-ID key information
  * malicious bytecode builders (timestamp-checked and unchecked-hash .pyc) for the C3 attack tests
No file-ID -> key mapping is written anywhere: synthetic signal data uses ONE key for every ID.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import marshal
import os
import shutil
import stat
import struct
import unicodedata

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REPO = os.path.dirname(os.path.dirname(R6))                     # /Users/topamini/code/양자연구
H6 = os.path.join(R6, "verification", "v_eval5_parts", "H6")
PY_R1 = "/Users/topamini/code/양자연구/.venv/bin/python"
REG_REL = "w14_campaign_v4_2/campaign_v4_2.json"
REG = os.path.join(R6, REG_REL)
REG_PUBLISHED = os.path.join(R6, "w14_campaign_v4_2", "campaign_v4_2.sha256")
SCRATCH = "/private/tmp/claude-501/s/460337186513/scratchpad/h6v5"
SEALED_OUTSIDE = [os.path.expanduser("~/r6_sealed_campaign_v4_1"), os.path.expanduser("~/r6_sealed_campaign_v4_2")]
SEALED_DIR_NAMES = ("referee_sealed", "referee_sim", "secrets", "sealed")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def nfc(p):
    return unicodedata.normalize("NFC", p)


def nfd(p):
    return unicodedata.normalize("NFD", p)


def dump(obj, path):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True, ensure_ascii=False)
    return sha256_file(path)


def load(path):
    with open(path, "rb") as fh:
        return json.loads(fh.read().decode("utf-8"))


# ============================================================================================ pins
def read_pins():
    """Registration (sha256 = published value), allow-list (sha256 = registration analyst.allowlist_sha256 = pin) and
    the fixed members with their source paths.  Raises on any mismatch."""
    with open(REG, "rb") as fh:
        raw = fh.read()
    csha = sha256_bytes(raw)
    pub = open(REG_PUBLISHED).read().split()[0]
    if csha != pub:
        raise RuntimeError(f"registration sha256 {csha} != published {pub}")
    c = json.loads(raw.decode("utf-8"))
    al_rel = c["analyst"]["allowlist_file"]
    al_rel = al_rel if "/" in al_rel else "w14_campaign_v4_2/" + al_rel
    al_path = os.path.join(R6, al_rel)
    al_sha = sha256_file(al_path)
    if al_sha != c["analyst"]["allowlist_sha256"] or c["pins"].get(al_rel) != al_sha:
        raise RuntimeError("allow-list sha256 differs from the registration")
    al = load(al_path)
    members = []
    for m in al["fixed_members"]:
        src = os.path.join(R6, m["source"].split()[0])
        members.append(dict(file=m["file"], src=src, sha256=m["sha256"], kind=m["kind"]))
    return dict(campaign=c, campaign_sha256=csha, campaign_raw=raw, allowlist=al, allowlist_path=al_path,
                allowlist_sha256=al_sha, members=members)


# ============================================================================================ staging
def stage_clean_dir(dst, pins, shots_path, job, shots_sha_published, extra_shots=None):
    """Create dst (must not exist), copy exactly: 6 fixed members (source sha256 = allow-list before and after the
    copy), the registration (bytes = frozen registration) and shots_<job>.json.  Returns {name: sha256} expected."""
    if os.path.exists(dst):
        raise RuntimeError(f"{dst} exists (the analyst directory must start empty)")
    os.makedirs(dst)
    if os.listdir(dst):
        raise RuntimeError("new directory not empty")
    exp = {}
    for m in pins["members"]:
        if sha256_file(m["src"]) != m["sha256"]:
            raise RuntimeError(f"source of {m['file']} differs from the allow-list")
        shutil.copyfile(m["src"], os.path.join(dst, m["file"]))
        if sha256_file(os.path.join(dst, m["file"])) != m["sha256"]:
            raise RuntimeError(f"copy of {m['file']} differs")
        exp[m["file"]] = m["sha256"]
    cname = os.path.basename(REG)
    with open(os.path.join(dst, cname), "wb") as fh:
        fh.write(pins["campaign_raw"])
    exp[cname] = pins["campaign_sha256"]
    sp = os.path.join(dst, f"shots_{job}.json")
    shutil.copyfile(shots_path, sp)
    if sha256_file(sp) != shots_sha_published:
        raise RuntimeError("shot file copy differs from its published sha256")
    exp[f"shots_{job}.json"] = shots_sha_published
    for name, (path, sha) in (extra_shots or {}).items():
        shutil.copyfile(path, os.path.join(dst, name))
        exp[name] = sha
    return exp


def analyst_cmd(job, csha, py="python", shots_names=None):
    shots_names = shots_names or [f"shots_{job}.json"]
    return [py, "-I", "-B", "analyst_v41.py", "--shots", *shots_names, "--view", "analyst_view.json",
            "--campaign", os.path.basename(REG), "--campaign-sha256", csha, "--prereg", "prereg_rule_s_v3.json",
            "--out", "out"]


# ============================================================================================ my C3 check
BYTECODE_SUFFIXES = (".pyc", ".pyo")


def my_c3(d, expected, after=False, jobs=()):
    """My implementation of the registered C3 rule (allow-list directory_check_C3; registration
    operator_chain.analyst_directory_C3):
      the directory holds exactly the expected names (fixed members + registration + shots file), each a REGULAR file
      (lstat; no symlink, no FIFO / device / socket) whose sha256 equals the expected value; no subdirectory; no
      __pycache__ and no .pyc / .pyo anywhere (recursive, case-insensitive, symlinks not followed);
      after the run: additionally exactly one directory out/ holding exactly decode_<job>.json and kfg_<job>.json
      (regular files) for the given jobs.
    Returns (problems, warnings).  Warnings (not refusals under the registered rule): hard-linked members."""
    probs, warns = [], []
    try:
        entries = list(os.scandir(d))
    except OSError as exc:
        return [f"cannot list {d}: {exc}"], warns
    names = set()
    for e in entries:
        names.add(e.name)
        st = os.lstat(e.path)
        if stat.S_ISLNK(st.st_mode):
            probs.append(f"symlink:{e.name}")
            continue
        if stat.S_ISDIR(st.st_mode):
            if not (after and e.name == "out"):
                probs.append(f"directory:{e.name}")
            continue
        if not stat.S_ISREG(st.st_mode):
            probs.append(f"not-regular:{e.name}")
            continue
        if e.name not in expected:
            probs.append(f"unexpected-file:{e.name}")
            continue
        if sha256_file(e.path) != expected[e.name]:
            probs.append(f"sha256-differs:{e.name}")
        if st.st_nlink > 1:
            warns.append(f"hard-link(nlink={st.st_nlink}):{e.name}")
    for n in expected:
        if n not in names:
            probs.append(f"missing:{n}")
    for dp, dn, fs in os.walk(d, followlinks=False):
        for x in dn + fs:
            xl = x.lower()
            if xl == "__pycache__" or xl.endswith(BYTECODE_SUFFIXES):
                probs.append(f"bytecode:{os.path.relpath(os.path.join(dp, x), d)}")
    if after:
        out = os.path.join(d, "out")
        want = sorted([f"decode_{j}.json" for j in jobs] + [f"kfg_{j}.json" for j in jobs])
        if not os.path.isdir(out) or os.path.islink(out):
            probs.append("out:missing-or-not-a-directory")
        else:
            got = sorted(os.listdir(out))
            if got != want:
                probs.append(f"out:holds {got}")
            for x in got:
                st = os.lstat(os.path.join(out, x))
                if not stat.S_ISREG(st.st_mode):
                    probs.append(f"out:not-regular:{x}")
    return sorted(set(probs)), sorted(set(warns))


# ============================================================================================ synthetic shots
def ideal_law(d, ma=4, mb=4, r=11):
    """My own textbook Shor-ECDLP law: a, b uniform on Z_{2^ma} x Z_{2^mb}, third register s = a + d*b mod r,
    QFT on both registers; P(u, v) = sum_s |2^-(ma+mb) sum_{a+db=s} w_a^{au} w_b^{bv}|^2.  Pure numpy."""
    import numpy as np
    Ma, Mb = 2 ** ma, 2 ** mb
    a = np.arange(Ma)[:, None]
    b = np.arange(Mb)[None, :]
    s = (a + d * b) % r
    u = np.arange(Ma)
    v = np.arange(Mb)
    Fa = np.exp(2j * np.pi * np.outer(np.arange(Ma), u) / Ma)          # [a, u]
    Fb = np.exp(2j * np.pi * np.outer(np.arange(Mb), v) / Mb)          # [b, v]
    P = np.zeros((Ma, Mb))
    for sv in range(r):
        mask = (s == sv).astype(float)                                  # [a, b]
        amp = Fa.T @ mask @ Fb / (Ma * Mb)                              # [u, v]
        P += np.abs(amp) ** 2
    return P / P.sum()


def _cells_from_law(P, n, rng):
    import numpy as np
    flat = P.reshape(-1)
    return rng.choice(flat.size, size=n, p=flat / flat.sum()).astype(np.uint8)


def pattern_cell(bits):
    u = sum(bits[i] << i for i in range(4))
    v = sum(bits[4 + i] << i for i in range(4))
    return 16 * u + v


def make_shots(campaign, csha, job, scenario, seed, out_path):
    """Write one shot file of the registered format (r6-campaign-v4-shots/1) in the REGISTERED PUB order.
    scenario: 'signal' (targets/KATs 0.8*law(d=4)+0.2*U, the SAME key for every ID; KF independent product law; CAL
    pattern + 2 % bit flips), 'null' (all uniform except CAL), 'kf_dep' (as signal, KF = dependent law -> KF-G alarm
    path).  Returns (sha256 of the file, per-role counts summary)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    U = np.full((16, 16), 1.0 / 256)
    L = 0.8 * ideal_law(4) + 0.2 * U
    pu = 0.85 * np.eye(16)[0] + 0.15 / 16
    pv = 0.85 * ideal_law(4).sum(axis=0) + 0.15 / 16
    KF_indep = np.outer(pu, pv)
    pats = campaign["calibration"]["patterns"]
    jobd = [j for j in campaign["jobs"] if j["name"] == job][0]
    pubs, summary = [], {}
    for p in jobd["pubs"]:
        n, role = int(p["shots"]), p["role"]
        if role == "cal":
            bits = [int(ch) for ch in pats[p["id"]]]
            flips = (rng.random((n, 8)) < 0.02).astype(int)
            rec = (np.array(bits)[None, :] ^ flips)
            cells = (sum(rec[:, i] << i for i in range(4)) * 16 + sum(rec[:, 4 + i] << i for i in range(4)))
            cells = cells.astype(np.uint8)
        elif scenario == "null":
            cells = _cells_from_law(U, n, rng)
        elif role == "kf":
            cells = _cells_from_law(L if scenario == "kf_dep" else KF_indep, n, rng)
        else:
            cells = _cells_from_law(L, n, rng)
        raw = cells.astype(np.uint8).tobytes()
        pubs.append(dict(id=p["id"], n=n, cells_b64=base64.b64encode(raw).decode("ascii"),
                         cells_sha256=sha256_bytes(raw)))
        summary[role] = summary.get(role, 0) + n
    doc = dict(format="r6-campaign-v4-shots/1", job=job, campaign_sha256=csha, ma=4, mb=4,
               note=f"V-eval5 H6 synthetic shots ({scenario}, seed {seed}); no hardware; one key for all IDs",
               pubs=pubs)
    with open(out_path, "w") as fh:
        json.dump(doc, fh, sort_keys=True)
    return sha256_file(out_path), summary


# ============================================================================================ malicious bytecode
def pyc_bytes(source_text, source_path, mode="timestamp"):
    """Bytecode for a module whose source sits at source_path.  mode 'timestamp': header = (mtime, size) of the
    CURRENT source file (so the default loader accepts it as up to date); 'unchecked': hash-based pyc with
    check_source = 0 (the loader never compares it with the source)."""
    code = compile(source_text, source_path, "exec")
    magic = importlib.util.MAGIC_NUMBER
    if mode == "timestamp":
        st = os.stat(source_path)
        head = magic + struct.pack("<III", 0, int(st.st_mtime) & 0xFFFFFFFF, st.st_size & 0xFFFFFFFF)
    elif mode == "unchecked":
        head = magic + struct.pack("<I", 0b01) + b"\x00" * 8
    else:
        raise ValueError(mode)
    return head + marshal.dumps(code)


def plant_pyc(d, module_file, new_source, mode="timestamp", tag=None):
    """Write __pycache__/<stem>.<cache_tag>.pyc for d/module_file built from new_source."""
    import sys
    tag = tag or sys.implementation.cache_tag
    stem = module_file[:-3]
    pc = os.path.join(d, "__pycache__")
    os.makedirs(pc, exist_ok=True)
    p = os.path.join(pc, f"{stem}.{tag}.pyc")
    with open(p, "wb") as fh:
        fh.write(pyc_bytes(new_source, os.path.join(d, module_file), mode))
    return p
