"""c3_secrets_check.py -- w13 package check (copy of w12 check c3, adapted to the fixed package; T2 now expects no
leftover .gitignore): independent test of the re-blinding tool (package secrets part) in SCRATCH git
repositories (never the real repository), an attacker's-eye analysis of the public files, extra tamper cases, and the
integration of the re-blinded registration with the guide scripts (chain R) and the hardened tools (chain T).

Run: python -I -B c3_secrets_check.py <scratch_dir> <out_json>
  <scratch_dir> must lie OUTSIDE the repository.  git runs only inside <scratch_dir> (GIT_CEILING_DIRECTORIES,
  private HOME, no system/global config).  Sealed material exists only under <scratch_dir>; out_json holds counts
  and booleans only (no IDs, no keys, no salt).  Nothing is submitted to IBM; no credentials.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

REPO = "/Users/topamini/code/양자연구"
R6REL = "research/r6_m4_redesign"
PKGREL = "w13_campaign_v4_1/package"
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
SCR = os.path.abspath(sys.argv[1])
OUT = os.path.abspath(sys.argv[2])
assert not os.path.realpath(SCR).startswith(os.path.realpath(REPO)), "scratch must be outside the repository"
t0 = time.time()
res = {"cases": {}}
ENV = dict(PATH="/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin", HOME=os.path.join(SCR, "home"),
           GIT_CEILING_DIRECTORIES=SCR, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
           GIT_AUTHOR_NAME="chk", GIT_AUTHOR_EMAIL="chk@invalid", GIT_COMMITTER_NAME="chk",
           GIT_COMMITTER_EMAIL="chk@invalid", LANG="C", TMPDIR=os.path.join(SCR, "tmp"), OMP_NUM_THREADS="1")
os.makedirs(ENV["HOME"], exist_ok=True)
os.makedirs(ENV["TMPDIR"], exist_ok=True)


def case(name, ok, **info):
    res["cases"][name] = dict(ok=bool(ok), **info)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {json.dumps(info, sort_keys=True, default=str)[:1500]}", flush=True)


def run(cmd, cwd, env=None, timeout=900):
    r = subprocess.run(cmd, cwd=cwd, env=env or ENV, capture_output=True, text=True, timeout=timeout)
    return r


def git(repo, *a):
    r = run(["git", "-C", repo, *a], cwd=repo)
    if r.returncode:
        raise RuntimeError(f"git {a[:2]} failed: {r.stderr[:200]}")
    return r.stdout


def sha(b):
    return hashlib.sha256(b).hexdigest()


def make_repo(name, root_rule=False):
    """Scratch copy of the parts of the repository that reblind.py, the guide and the tools read, as a git repo with
    everything committed and pushed to a local bare origin (= the real repository's state: all of it public)."""
    base = os.path.join(SCR, name)
    sr = os.path.join(base, "repo")
    if os.path.exists(base):
        shutil.rmtree(base)
    os.makedirs(sr)
    ign = shutil.ignore_patterns("__pycache__", "*.pyc")
    for d in ("w7_campaign", "w8_hdirect", "w9_rules3", "w10_tools", "w11_campaign_v4", "w4_eval/out",
              "w4_eval/circuits", f"{PKGREL}/secrets", f"{PKGREL}/guide", f"{PKGREL}/tools", f"{PKGREL}/audit_tests"):
        shutil.copytree(os.path.join(REPO, R6REL, d), os.path.join(sr, R6REL, d), ignore=ign)
    os.makedirs(os.path.join(sr, "tools"))
    shutil.copy2(os.path.join(REPO, "tools", "autosync.sh"), os.path.join(sr, "tools", "autosync.sh"))
    gi = open(os.path.join(REPO, ".gitignore")).read()
    if root_rule:
        gi += "\n/research/r6_m4_redesign/hw_sealed/\n"
    open(os.path.join(sr, ".gitignore"), "w").write(gi)
    git(sr, "init", "-q", "-b", "main")
    git(sr, "add", "-A")
    git(sr, "commit", "-q", "-m", "baseline")
    origin = os.path.join(base, "origin.git")
    run(["git", "init", "-q", "--bare", "-b", "main", origin], cwd=base)
    git(sr, "remote", "add", "origin", origin)
    git(sr, "push", "-q", "origin", "main")
    git(sr, "update-ref", "refs/remotes/origin/main", "HEAD")
    return sr, origin


def reblind(sr, *args, env=None):
    cmd = [PY, "-I", "-B", f"{R6REL}/{PKGREL}/secrets/reblind.py", *args]
    r = run(cmd, cwd=sr, env=env)
    out = None
    try:
        out = json.loads(r.stdout[r.stdout.index("{"):])
    except Exception:
        pass
    return r.returncode, out, (r.stdout + r.stderr)[-600:]


def autosync_once(sr):
    r = run(["/bin/bash", os.path.join(sr, "tools", "autosync.sh"), "once", "chk sync"], cwd=sr)
    return r.returncode


def remote_paths(origin):
    r = run(["git", "--git-dir", origin, "ls-tree", "-r", "--name-only", "main"], cwd=SCR)
    return r.stdout.split("\n") if r.returncode == 0 else []


def remote_blobs_containing(origin, needles):
    """Count objects in the bare origin whose content contains any needle (all objects, not only HEAD)."""
    r = run(["git", "--git-dir", origin, "cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objecttype)"],
            cwd=SCR)
    hits = 0
    for ln in r.stdout.split("\n"):
        if not ln.strip() or not ln.endswith("blob"):
            continue
        oid = ln.split()[0]
        b = subprocess.run(["git", "--git-dir", origin, "cat-file", "-p", oid], env=ENV, capture_output=True).stdout
        if any(n.encode() in b for n in needles):
            hits += 1
    return hits


try:
    # ====================================================================== 1. honest prepare in a scratch repo
    sr, origin = make_repo("r1")
    rc, out, tail = reblind(sr, "prepare", "--blinding", "analyst-blinded", "--leakscan", "require")
    ok = rc == 0 and out and out.get("ok")
    res["prepare"] = dict(rc=rc, ok=bool(ok), git_check=(out or {}).get("git_check"),
                          leak_scan=(out or {}).get("leak_scan"))
    if not ok:
        res["prepare_tail"] = tail
        raise RuntimeError("prepare failed")
    run_label = out["run_label"]
    pub = out["public_dir"]
    sealed = out["sealed_run_dir"]
    commitment = out["commitment_sha256"]
    case("S1_prepare_in_scratch_repo", True, n_reblinded=out["n_reblinded"])
    sync_rc = autosync_once(sr)
    paths = remote_paths(origin)
    n_sealed_remote = sum(1 for p in paths if "/hw_sealed/" in p)
    n_public_remote = sum(1 for p in paths if "/hw_public/" in p)
    sealed_files = []
    for dp, dn, fn in os.walk(sealed):
        for f in fn:
            sealed_files.append(os.path.join(dp, f))
    secret = json.load(open(os.path.join(sealed, "referee", "commitment_secret.json")))
    smap = json.load(open(os.path.join(sealed, "referee", "sealed_map.json")))
    # needles = VALUES that exist only in the sealed run (field names also occur in the public tool source code)
    needles = [secret["salt_hex"]] + [e["qasm_sha256"] for e in smap["circuits"].values()] + \
              [sha(open(p, "rb").read()) for p in sealed_files if p.endswith(".json")] + \
              [sha(json.dumps(smap, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode())]
    hits = remote_blobs_containing(origin, needles)
    case("S2_autosync_pushes_no_sealed_material", sync_rc == 0 and n_sealed_remote == 0 and hits == 0
         and n_public_remote >= 5, sealed_files_on_disk=len(sealed_files), sealed_paths_in_remote=n_sealed_remote,
         remote_blobs_with_sealed_values=hits, public_paths_in_remote=n_public_remote)
    rc2, out2, _ = reblind(sr, "verify-public", "--public-dir", pub)
    case("S3_verify_public", rc2 == 0, rc=rc2)

    # ====================================================================== 2. attacker's view of the public files
    new_ids = {i: e["role"] for i, e in smap["circuits"].items()}
    key_of = {i: e.get("key") for i, e in smap["circuits"].items()}
    old_of = {i: e["registered_id"] for i, e in smap["circuits"].items()}
    pub_text = {f: open(os.path.join(pub, f), encoding="utf-8").read() for f in sorted(os.listdir(pub))}
    allpub = "\n".join(pub_text.values())
    # (a) every 64-hex digest in the public files must be explainable by a PUBLIC preimage
    # an attacker sees the whole public repository: every file, its sha256, and every digest written in it
    known = {}
    for dp, dn, fn in os.walk(sr):
        if "/hw_sealed" in dp or "/.git" in dp or dp.endswith(".git"):
            continue
        for f in fn:
            p = os.path.join(dp, f)
            b = open(p, "rb").read()
            known[sha(b)] = "sha256 of a public file"
            if os.sep + "hw_public" + os.sep in p:
                continue
            for d in re.findall(rb"\b[0-9a-f]{64}\b", b):
                known.setdefault(d.decode(), "digest written in a public repository file")
    known[commitment] = "commitment"
    digests = set(re.findall(r"\b[0-9a-f]{64}\b", allpub))
    unexplained = sorted(d for d in digests if d not in known)
    # where do unexplained digests sit (JSON key paths only, no values)
    where = []
    for f, txt in pub_text.items():
        for d in unexplained:
            if d in txt:
                try:
                    obj = json.loads(txt)
                except ValueError:
                    where.append(f"{f}:text")
                    continue
                stack = [("", obj)]
                while stack:
                    pth, o = stack.pop()
                    if isinstance(o, dict):
                        stack += [(f"{pth}.{k}", v) for k, v in o.items()]
                    elif isinstance(o, list):
                        stack += [(f"{pth}[]", v) for v in o]
                    elif o == d or (isinstance(o, str) and d in o):
                        where.append(f"{f}:{pth}")
    # candidate SEALED preimages an attacker could rebuild without the salt
    # sealed files whose bytes are also public (the CAL circuit copies) are not secrets
    sealed_digests = {sha(open(p, "rb").read()) for p in sealed_files}
    sealed_digests = {d for d in sealed_digests if known.get(d) != "sha256 of a public file"}
    sealed_digests |= {e["qasm_sha256"] for e in smap["circuits"].values()}
    canon = json.dumps(smap, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    sealed_digests.add(sha(canon))
    # renamed-circuit candidates: every old circuit with its ID line replaced by every new ID (169 combinations)
    man = json.load(open(os.path.join(sr, R6REL, "w8_hdirect", "qasm", "manifest.json")))
    old_txt = {c["id"]: open(os.path.join(sr, R6REL, "w8_hdirect", c["file"]), "rb").read() for c in man["circuits"]}
    cand = {}
    for o, t in old_txt.items():
        for n in new_ids:
            cand[sha(t.replace(f"// file id: {o}".encode(), f"// file id: {n}".encode()))] = (o, n)
    leaked_sealed = sorted(d for d in digests if d in sealed_digests)
    leaked_renamed = sorted(d for d in digests if d in cand)
    # (b) no exposed (old) ID and no sealed string value appears in the public files
    old_in_pub = sum(1 for o in old_txt if o in allpub)
    sealed_strings = {secret["salt_hex"]} | {v for e in smap["circuits"].values() for k, v in e.items()
                                             if isinstance(v, str) and k not in ("role", "qasm_file") and len(v) >= 6}
    sealed_str_in_pub = sum(1 for s in sealed_strings if s in allpub)
    # (c) permutation symmetry: replacing every new ID by its role token (and every old ID by its role token in the
    #     base registration) must give identical text for the derived vs base registration
    base_reg = open(os.path.join(sr, R6REL, "w11_campaign_v4", "campaign_v4.json"), encoding="utf-8").read()
    der_name = [f for f in pub_text if f.startswith("campaign")][0]
    der = json.loads(pub_text[der_name])
    bj = json.loads(base_reg)

    def norm(obj, tokens):
        s = json.dumps(obj, sort_keys=True)
        for i, r in tokens.items():
            s = s.replace(f'"{i}"', f'"<{r}>"')
        return s
    old_role = {old_of[n]: r for n, r in new_ids.items()}
    nb = json.loads(norm(bj, old_role))
    nd = json.loads(norm(der, new_ids))
    diff_keys = sorted(k for k in set(nb) | set(nd) if nb.get(k) != nd.get(k))
    jobs_equal = nb["jobs"] == nd["jobs"]
    sorted_ok = True
    for j in der["jobs"]:
        cur, block = None, []
        for p in j["pubs"] + [dict(role=None, id=None)]:
            if p["role"] != cur:
                if cur in ("target", "kat", "kf") and block != sorted(block):
                    sorted_ok = False
                cur, block = p["role"], []
            block.append(p["id"])
    # (d) key order not recoverable from the public PUB order: Spearman correlation of target keys vs position
    tpos = [p["id"] for p in der["jobs"][1]["pubs"] if p["role"] == "target"]
    ranks = [key_of[i] for i in tpos]
    case("S4_public_files_attacker_view",
         not unexplained and not leaked_sealed and not leaked_renamed and old_in_pub == 0 and sealed_str_in_pub == 0
         and jobs_equal and sorted_ok,
         n_digests=len(digests), unexplained_digests=len(unexplained), unexplained_at=sorted(set(where)),
         sealed_digests_in_public=len(leaked_sealed),
         renamed_circuit_digests_in_public=len(leaked_renamed), old_ids_in_public=old_in_pub,
         sealed_strings_in_public=sealed_str_in_pub, derived_vs_base_top_level_diffs=diff_keys,
         jobs_identical_after_role_normalisation=jobs_equal, role_blocks_sorted=sorted_ok,
         public_files=sorted(pub_text))
    res["attack_note"] = ("positions of targets in the derived Job B follow the sort order of fresh random IDs; "
                          "key sequence is recorded only as a boolean check here")
    res["target_keys_in_public_order_is_sorted"] = ranks == sorted(ranks)

    # ====================================================================== 3. opening
    op = os.path.join(SCR, "r1", "opening.json")
    rcn, _, tn = reblind(sr, "open", "--sealed-run-dir", sealed, "--out", op)
    rco, _, _ = reblind(sr, "open", "--sealed-run-dir", sealed, "--out", op, "--confirm-unblind")
    rcv, outv, tv = reblind(sr, "verify-opening", "--public-dir", pub, "--opening", op, "--deep")
    o = json.load(open(op))
    bad = {}
    # tamper: exchange the keys of two targets with different keys (salt unchanged)
    o2 = json.loads(json.dumps(o))
    circ = o2.get("sealed_map", o2).get("circuits") if isinstance(o2.get("sealed_map"), dict) else None
    if circ:
        ts = [i for i, e in circ.items() if e["role"] == "target"]
        a, b = ts[0], [t for t in ts if circ[t]["key"] != circ[ts[0]]["key"]][0]
        circ[a]["key"], circ[b]["key"] = circ[b]["key"], circ[a]["key"]
        p2 = op + ".t1"
        json.dump(o2, open(p2, "w"))
        bad["target_keys_exchanged"] = reblind(sr, "verify-opening", "--public-dir", pub, "--opening", p2, "--deep")[0]
    # second honest run: its opening must not verify against the first run's public files
    rc_b, out_b, _ = reblind(sr, "prepare", "--blinding", "analyst-blinded", "--leakscan", "off",
                             "--run-label", "chk-second")
    if rc_b == 0:
        op_b = os.path.join(SCR, "r1", "opening_b.json")
        reblind(sr, "open", "--sealed-run-dir", out_b["sealed_run_dir"], "--out", op_b, "--confirm-unblind")
        bad["other_run_opening"] = reblind(sr, "verify-opening", "--public-dir", pub, "--opening", op_b, "--deep")[0]
    case("S5_opening", rcn != 0 and rco == 0 and rcv == 0 and all(v != 0 for v in bad.values()),
         open_without_flag_rc=rcn, open_rc=rco, verify_deep_rc=rcv, tampered_rc=bad,
         opening_has_salt=("salt_hex" in json.dumps(o)))

    # ====================================================================== 4. extra tamper cases on prepare
    t = {}
    rc, _, tail = reblind(sr, "prepare", "--blinding", "analyst-blinded", "--run-label", "../../escape")
    t["T1_label_path_traversal_refused"] = rc != 0 and not os.path.exists(os.path.join(sr, "research", "escape"))
    # T2: sealed root is a symlink to a TRACKED directory
    link = os.path.join(sr, R6REL, "hw_sealed_link")
    os.symlink(os.path.join(sr, R6REL, "w10_tools"), link)
    before = set(os.listdir(os.path.join(sr, R6REL, "w10_tools")))
    rc, _, tail2 = reblind(sr, "prepare", "--blinding", "analyst-blinded", "--sealed-root", link,
                           "--run-label", "chk-t2")
    after = set(os.listdir(os.path.join(sr, R6REL, "w10_tools")))
    t["T2_symlinked_sealed_root_into_tracked_dir_refused"] = rc != 0
    t["T2_leftover_entries_in_tracked_dir"] = sorted(after - before)
    os.unlink(link)
    # T3: git missing from PATH with --git-check require
    env_nogit = dict(ENV, PATH="/nonexistent")
    rc, _, _ = reblind(sr, "prepare", "--blinding", "analyst-blinded", "--run-label", "chk-t3", env=env_nogit)
    t["T3_no_git_refused"] = rc != 0 and not os.path.exists(os.path.join(sr, R6REL, "hw_sealed", "chk-t3"))
    # T4: --git-check off inside the work tree: does anything sealed reach the remote?
    rc, out4, _ = reblind(sr, "prepare", "--blinding", "analyst-blinded", "--run-label", "chk-t4", "--git-check",
                          "off", "--leakscan", "off")
    autosync_once(sr)
    t["T4_git_check_off_inside_repo_rc"] = rc
    t["T4_sealed_paths_in_remote"] = sum(1 for p in remote_paths(origin) if "/hw_sealed/" in p)
    # T5: parent hw_sealed/.gitignore with '*' and a negation line; nested run-level '*' must still protect
    gi = os.path.join(sr, R6REL, "hw_sealed", ".gitignore")
    open(gi, "w").write("*\n!*/\n!**/sealed_map.json\n!**/operator_manifest.json\n")
    rc, out5, _ = reblind(sr, "prepare", "--blinding", "analyst-blinded", "--run-label", "chk-t5", "--leakscan", "off")
    autosync_once(sr)
    t["T5_negated_parent_gitignore_rc"] = rc
    t["T5_sealed_paths_in_remote"] = sum(1 for p in remote_paths(origin) if "/hw_sealed/" in p)
    # T6: public root inside the sealed root
    rc, _, _ = reblind(sr, "prepare", "--blinding", "analyst-blinded", "--run-label", "chk-t6", "--public-root",
                       os.path.join(sr, R6REL, "hw_sealed", "pub"))
    t["T6_public_inside_sealed_refused"] = rc != 0
    # T7: re-use of a run label
    rc, _, _ = reblind(sr, "prepare", "--blinding", "analyst-blinded", "--run-label", run_label)
    t["T7_label_reuse_refused"] = rc != 0
    ok = (t["T1_label_path_traversal_refused"] and t["T2_symlinked_sealed_root_into_tracked_dir_refused"]
          and not t["T2_leftover_entries_in_tracked_dir"] and t["T3_no_git_refused"]
          and t["T4_sealed_paths_in_remote"] == 0 and t["T5_sealed_paths_in_remote"] == 0
          and t["T6_public_inside_sealed_refused"] and t["T7_label_reuse_refused"])
    case("S6_extra_prepare_tampers", ok, **t)

    # ====================================================================== 5. integration with the guide (chain R)
    rel = lambda p: os.path.relpath(p, os.path.join(sr, R6REL))     # noqa: E731
    files = os.listdir(pub)
    cfg = {"protocol": "campaign v4 rev 1, re-blinded instance (check part dry run)",
           "campaign": rel(os.path.join(pub, der_name)),
           "campaign_sha256": out["derived_registration_sha256"],
           "revisions": None,
           "manifest": rel(os.path.join(sealed, "operator", "operator_manifest.json")),
           "manifest_base": rel(os.path.join(sealed, "operator")),
           "sealed": rel(os.path.join(sealed, "referee", "sealed_map.json")),
           "allowlist": rel(os.path.join(pub, [f for f in files if "allowlist" in f][0]))}
    cpath = os.path.join(SCR, "r1", "guide_reblinded_config.json")
    json.dump(cfg, open(cpath, "w"), indent=1)
    gref = os.path.join(sr, R6REL, PKGREL, "guide", "ref")
    ws = os.path.join(SCR, "r1", "ws_pre")
    r = run([PY, "-I", "-B", "s0_preflight.py", "--ws", ws, "--config-template", cpath], cwd=gref)
    pre_ok = r.returncode == 0
    res["guide_preflight_tail"] = [ln for ln in (r.stdout + r.stderr).splitlines() if "REFUSED" in ln or "OK" in ln
                                   or "pins" in ln or "circuits" in ln][-8:]
    ws2 = os.path.join(SCR, "r1", "ws_selftest")
    outj = os.path.join(SCR, "r1", "selftest_reblinded.json")
    r2 = run([PY, "-I", "-B", "selftest_offline.py", "--ws", ws2, "--config-template", cpath, "--out", outj],
             cwd=gref, timeout=900)
    st = json.load(open(outj)) if os.path.exists(outj) else {}
    failed_steps = [s.get("step") or s.get("name") for s in st.get("steps", []) if not s.get("as_expected", s.get("ok", True))]
    res["guide_selftest_tail"] = (r2.stdout + r2.stderr).splitlines()[-6:]
    case("I1_guide_chainR_with_reblinded_registration", pre_ok and r2.returncode == 0 and st.get("ok") is True,
         preflight_rc=r.returncode, selftest_rc=r2.returncode, selftest_ok=st.get("ok"),
         outcome=(st.get("outcome") or {}).get("outcome") if isinstance(st.get("outcome"), dict) else st.get("outcome"),
         failed_steps=failed_steps[:6])

    # ====================================================================== 6. integration with the tools (chain T)
    tools = os.path.join(sr, R6REL, PKGREL, "tools")
    adir = os.path.join(SCR, "r1", "adir_chainT")
    os.makedirs(adir)
    allow = json.load(open(os.path.join(pub, [f for f in files if "allowlist" in f][0])))
    for m in allow["fixed_members"]:
        src = m["source"].split()[0]
        p = os.path.join(sr, R6REL, src)
        if not os.path.exists(p) or sha(open(p, "rb").read()) != m["sha256"]:
            p = os.path.join(pub, m["file"])
        shutil.copy2(p, os.path.join(adir, m["file"]))
    shutil.copy2(os.path.join(pub, der_name), os.path.join(adir, der_name))
    r3 = run([PY, "-I", "-B", os.path.join(tools, "preflight", "run_analyst.py"), "--analyst-dir", adir,
              "--allowlist", os.path.join(pub, [f for f in files if "allowlist" in f][0]),
              "--campaign-sha256", out["derived_registration_sha256"], "--check-only"], cwd=SCR)
    tail3 = (r3.stdout + r3.stderr).strip().splitlines()[-3:]
    # same directory but with the campaign file under the allow-list's per-campaign name
    shutil.copy2(os.path.join(pub, der_name), os.path.join(adir, "campaign_v4.json"))
    os.remove(os.path.join(adir, der_name))
    r4 = run([PY, "-I", "-B", os.path.join(tools, "preflight", "run_analyst.py"), "--analyst-dir", adir,
              "--allowlist", os.path.join(pub, [f for f in files if "allowlist" in f][0]),
              "--campaign-sha256", out["derived_registration_sha256"], "--check-only"], cwd=SCR)
    tail4 = (r4.stdout + r4.stderr).strip().splitlines()[-3:]
    case("I2_tools_chainT_preflight_with_reblinded_registration", r3.returncode == 0 or r4.returncode == 0,
         rc_derived_name=r3.returncode, tail_derived_name=tail3, rc_campaign_v4_name=r4.returncode,
         tail_campaign_v4_name=tail4)
finally:
    res["sec"] = round(time.time() - t0, 1)
    res["all_ok"] = all(v["ok"] for v in res["cases"].values()) if res["cases"] else False
    with open(OUT, "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True, default=str)
    print("ALL_OK", res["all_ok"], "sec", res["sec"])
