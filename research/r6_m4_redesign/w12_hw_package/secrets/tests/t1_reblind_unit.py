"""t1_reblind_unit.py -- unit and adversarial tests of reblind.py (w12 secrets).

 a  two independent prepare runs: fresh IDs follow the scheme, are distinct, disjoint from every exposed ID and from
    every alphanumeric token of the W8 / W10 / W11 trees; salts and commitments differ between runs
 b  renamed circuits: each sealed file equals its registered file except the single "// file id:" line (independent
    re-check through the opened map); permissions 0600 / 0700; '.gitignore' = '*' in the sealed root and run
    directory; one common mtime for all circuit files
 c  opening: refused without --confirm-unblind; the honest opening verifies (deep: registered delivery under fresh
    names); 9 tampered openings are all rejected
 d  input tampering (copied inputs in scratch): clean copy passes; 7 single-byte / single-field tampers are refused
    with nothing written; reused run label and nested roots refused
 e  rollback: a failure injected after the sealed files are written removes every directory the run created
 f  why the salt: an attacker with the public files and the (exposed) old repository recovers the fresh-ID map from
    published per-ID hashes (169 hashes) and from an UNSALTED digest of the sealed map by enumerating the 10! * 2!
    possible maps (time capped); the salted commitment rejects even the true map without the salt
Output: ../out/t1_reblind_unit.json (counts and verdicts only)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I tests/t1_reblind_unit.py
"""
import copy
import hashlib
import itertools
import json
import math
import os
import re
import shutil
import stat
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

RB = C.load(C.REBLIND, "reblind_t1")
CFG = json.load(open(C.CONFIG))
res = {}
t0 = time.time()
tmp = C.scratch("w12s_t1_")
try:
    # ------------------------------------------------------------------------------------------------ a
    runs = {}
    for lab in ("u1", "u2"):
        rc, out = C.prepare(os.path.join(tmp, "hw_sealed"), os.path.join(tmp, "hw_public"), lab)
        runs[lab] = (rc, out)
    ok_runs = all(rc == 0 and o.get("ok") for rc, o in runs.values())
    pm = {lab: json.load(open(os.path.join(tmp, "hw_public", lab, "public_manifest.json"))) for lab in runs}
    sm = {lab: json.load(open(os.path.join(tmp, "hw_sealed", lab, "referee", "sealed_map.json"))) for lab in runs}
    sec = {lab: json.load(open(os.path.join(tmp, "hw_sealed", lab, "referee", "commitment_secret.json")))
           for lab in runs}
    scheme = CFG["id_scheme"]
    fresh = {lab: [i for r in CFG["reblind_roles"] for i in pm[lab]["ids_by_role"][r]] for lab in runs}
    tokens = set()
    for sub in ("w8_hdirect", "w10_tools", "w11_campaign_v4", "w7_campaign", "verification"):
        for root, dirs, files in os.walk(os.path.join(C.R6, sub)):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in files:
                if os.path.splitext(f)[1] in (".json", ".qasm", ".py", ".md", ".txt", ".log"):
                    p = os.path.join(root, f)
                    if os.path.getsize(p) < 20_000_000:
                        tokens |= set(re.findall(r"[A-Za-z0-9]+", open(p, errors="replace").read()))
    exposed = set()
    for rel in CFG["exposed_id_sources"]:
        p = os.path.join(C.R6, rel)
        if os.path.exists(p):
            exposed |= RB.harvest_ids(json.load(open(p)))
    res["a_fresh_ids"] = dict(
        runs_ok=ok_runs,
        n_per_run=[len(fresh[lab]) for lab in runs],
        scheme_ok=all(RB.id_matches_scheme(i, scheme) for lab in runs for i in fresh[lab]),
        letters_only=all(i.isalpha() and i.isupper() for lab in runs for i in fresh[lab]),
        distinct_within_run=all(len(set(fresh[lab])) == len(fresh[lab]) for lab in runs),
        overlap_between_runs=len(set(fresh["u1"]) & set(fresh["u2"])),
        overlap_with_exposed_ids=sum(len(set(fresh[lab]) & exposed) for lab in runs),
        n_exposed_ids_checked=len(exposed),
        overlap_with_repo_tokens=sum(len(set(fresh[lab]) & tokens) for lab in runs),
        n_repo_tokens=len(tokens),
        salts_differ=sec["u1"]["salt_hex"] != sec["u2"]["salt_hex"],
        salt_bytes=[len(bytes.fromhex(sec[lab]["salt_hex"])) for lab in runs],
        commitments_differ=pm["u1"]["commitment"]["sha256"] != pm["u2"]["commitment"]["sha256"],
        cal_ids_unchanged=all(pm[lab]["ids_by_role"]["cal"] == ["CALA", "CALB", "CALC", "CALD"] for lab in runs),
        lists_sorted=all(pm[lab]["ids_by_role"][r] == sorted(pm[lab]["ids_by_role"][r]) for lab in runs
                         for r in pm[lab]["ids_by_role"]),
        id_entropy_bits=round(scheme["length"] * math.log2(len(scheme["alphabet"])), 1))
    # ------------------------------------------------------------------------------------------------ b
    lab = "u1"
    srun = os.path.join(tmp, "hw_sealed", lab)
    man = json.load(open(os.path.join(C.R6, CFG["source_manifest"]["file"])))
    man_by_id = {c["id"]: c for c in man["circuits"]}
    n_one_line, n_files = 0, 0
    for new, ent in sm[lab]["circuits"].items():
        old = ent["registered_id"]
        a = open(os.path.join(C.R6, CFG["source_manifest"]["base_dir"], man_by_id[old]["file"])).read().split("\n")
        b = open(os.path.join(srun, ent["qasm_file"])).read().split("\n")
        diff = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
        n_files += 1
        n_one_line += int(len(a) == len(b) and len(diff) == 1 and b[diff[0]] == f"// file id: {new}"
                          and old not in "\n".join(b))
    modes_files, modes_dirs = set(), set()
    for root, dirs, files in os.walk(os.path.join(tmp, "hw_sealed")):
        modes_dirs.add(oct(stat.S_IMODE(os.stat(root).st_mode)))
        for f in files:
            modes_files.add(oct(stat.S_IMODE(os.stat(os.path.join(root, f)).st_mode)))
    circ_dir = os.path.join(srun, "operator", "circuits")
    mtimes = {os.stat(os.path.join(circ_dir, f)).st_mtime for f in os.listdir(circ_dir)}
    gi = [open(os.path.join(d, ".gitignore")).read() for d in (os.path.join(tmp, "hw_sealed"), srun)]
    res["b_files"] = dict(n_renamed=n_files, n_exactly_one_line_changed=n_one_line, sealed_file_modes=sorted(modes_files),
                          sealed_dir_modes=sorted(modes_dirs), gitignore_bodies_star=all(g == "*\n" for g in gi),
                          n_distinct_circuit_mtimes=len(mtimes), n_circuit_files=len(os.listdir(circ_dir)))
    # ------------------------------------------------------------------------------------------------ c
    op_path = os.path.join(tmp, "opening_u1.json")
    r = C.run([C.PY, "-I", C.REBLIND, "open", "--sealed-run-dir", srun, "--out", op_path])
    refused_without_flag = r.returncode == 2 and not os.path.exists(op_path)
    r = C.run([C.PY, "-I", C.REBLIND, "open", "--sealed-run-dir", srun, "--out", op_path, "--confirm-unblind"])
    opened = r.returncode == 0 and os.path.exists(op_path)
    pub_u1 = os.path.join(tmp, "hw_public", "u1")
    honest = RB.verify_opening(pub_u1, op_path, CFG, C.R6, deep=True)
    honest_wrong_pub = RB.verify_opening(os.path.join(tmp, "hw_public", "u2"), op_path, CFG, C.R6, deep=True)
    op = json.load(open(op_path))

    def tampered(fn):
        o = copy.deepcopy(op)
        fn(o)
        p = os.path.join(tmp, "op_t.json")
        json.dump(o, open(p, "w"))
        return RB.verify_opening(pub_u1, p, CFG, C.R6, deep=True)["ok"]

    circ = op["sealed_map"]["circuits"]
    tg = sorted(i for i, e in circ.items() if e["role"] == "target")
    kt = sorted(i for i, e in circ.items() if e["role"] == "kat")

    def swap(o, a, b, f):
        c = o["sealed_map"]["circuits"]
        c[a][f], c[b][f] = c[b][f], c[a][f]

    def flip_salt(o):
        s = bytearray(bytes.fromhex(o["salt_hex"]))
        s[0] ^= 1
        o["salt_hex"] = s.hex()

    def swap_full(o, a, b):            # consistent swap of registered ID, key and hashes (a different, valid-looking map)
        for f in ("key", "registered_id", "registered_qasm_sha256", "cz", "cz_depth", "register_qubits"):
            if f in o["sealed_map"]["circuits"][a]:
                swap(o, a, b, f)
    cases = {
        "swap_two_target_keys": lambda o: swap(o, tg[0], tg[1], "key"),
        "swap_two_kat_keys": lambda o: swap(o, kt[0], kt[1], "key"),
        "flip_one_salt_bit": flip_salt,
        "duplicate_registered_id": lambda o: o["sealed_map"]["circuits"][tg[0]].__setitem__(
            "registered_id", o["sealed_map"]["circuits"][tg[1]]["registered_id"]),
        "drop_one_circuit": lambda o: o["sealed_map"]["circuits"].pop(tg[0]),
        "change_run_label": lambda o: o["sealed_map"].__setitem__("run_label", "other"),
        "change_one_qasm_sha256": lambda o: o["sealed_map"]["circuits"][tg[0]].__setitem__("qasm_sha256", "0" * 64),
        "consistent_swap_of_two_targets": lambda o: swap_full(o, tg[0], tg[1]),
        "kf_given_a_key": lambda o: o["sealed_map"]["circuits"][[i for i, e in circ.items() if e["role"] == "kf"][0]]
        .__setitem__("key", 1),
    }
    rejected = {k: not tampered(f) for k, f in cases.items()}
    res["c_opening"] = dict(refused_without_confirm_flag=refused_without_flag, opened=opened,
                            honest_verifies=honest["ok"], honest_deep=honest["deep"],
                            honest_against_other_run_rejected=not honest_wrong_pub["ok"],
                            tampered_rejected=rejected, n_tampered=len(cases), n_rejected=sum(rejected.values()))
    # ------------------------------------------------------------------------------------------------ d
    reg = json.load(open(os.path.join(C.R6, CFG["base_registration"]["file"])))
    need = {CFG["base_registration"]["file"], CFG["base_analyst_view"]["file"], CFG["base_allowlist"]["file"],
            CFG["source_manifest"]["file"], CFG["source_sealed_map"]["file"]}
    need |= {os.path.join(CFG["source_manifest"]["base_dir"], c["file"]) for c in man["circuits"]}
    need |= set(reg["calibration"]["circuits"].values())
    need |= {r for r in CFG["exposed_id_sources"] if os.path.exists(os.path.join(C.R6, r))}

    def fake_r6(name):
        root = os.path.join(tmp, name)
        for rel in need:
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            shutil.copy2(os.path.join(C.R6, rel), os.path.join(root, rel))
        return root

    def flip_byte(path, pos=200):
        b = bytearray(open(path, "rb").read())
        b[pos] ^= 0x01
        open(path, "wb").write(bytes(b))

    def edit_json(path, fn):
        o = json.load(open(path))
        fn(o)
        open(path, "w").write(json.dumps(o, indent=1))

    one_qasm = os.path.join(CFG["source_manifest"]["base_dir"], man["circuits"][3]["file"])
    tampers = {
        "clean_copy (control)": None,
        "qasm_one_byte": lambda r: flip_byte(os.path.join(r, one_qasm)),
        "qasm_manifest_field": lambda r: edit_json(os.path.join(r, CFG["source_manifest"]["file"]),
                                                   lambda o: o.__setitem__("note", o["note"] + " ")),
        "registration_one_byte": lambda r: flip_byte(os.path.join(r, CFG["base_registration"]["file"]), 300),
        "analyst_view_field": lambda r: edit_json(os.path.join(r, CFG["base_analyst_view"]["file"]),
                                                  lambda o: o.__setitem__("note", "x")),
        "allowlist_field": lambda r: edit_json(os.path.join(r, CFG["base_allowlist"]["file"]),
                                               lambda o: o.__setitem__("title", "x")),
        "old_sealed_map_field": lambda r: edit_json(os.path.join(r, CFG["source_sealed_map"]["file"]),
                                                    lambda o: o.__setitem__("note", "x")),
        "cal_circuit_one_byte": lambda r: flip_byte(os.path.join(r, reg["calibration"]["circuits"]["CALC"]), 100),
    }
    d_out = {}
    for i, (name, fn) in enumerate(tampers.items()):
        root = fake_r6(f"fake_r6_{i}")
        if fn:
            fn(root)
        sroot, proot = os.path.join(root, "hw_sealed"), os.path.join(root, "hw_public")
        rc, out = C.prepare(sroot, proot, "t", r6_dir=root, leakscan="off")
        left = (os.path.exists(os.path.join(sroot, "t")), os.path.exists(os.path.join(proot, "t")))
        d_out[name] = dict(rc=rc, ok=bool(out.get("ok")), refused=rc == 2, nothing_written=(not any(left)) if rc else None)
        shutil.rmtree(root)
    rc_reuse, out_reuse = C.prepare(os.path.join(tmp, "hw_sealed"), os.path.join(tmp, "hw_public"), "u1")
    rc_nest, out_nest = C.prepare(os.path.join(tmp, "nest"), os.path.join(tmp, "nest", "pub"), "n1")
    res["d_inputs"] = dict(cases=d_out,
                           control_passes=d_out["clean_copy (control)"]["ok"],
                           all_tampers_refused=all(v["refused"] and v["nothing_written"] for k, v in d_out.items()
                                                   if not k.startswith("clean")),
                           reused_label_refused=rc_reuse == 2, nested_roots_refused=rc_nest == 2)
    # ------------------------------------------------------------------------------------------------ e
    import argparse
    sroot_e = os.path.join(tmp, "e_sealed")
    proot_e = os.path.join(tmp, "e_public")
    orig = RB.verify_public_dir
    RB.verify_public_dir = lambda *a, **k: dict(ok=False, failures=["injected"], n_files=0)
    try:
        RB.prepare(argparse.Namespace(config=None, r6_dir=None, run_label="e1", sealed_root=sroot_e,
                                      public_root=proot_e, git_check="off", leakscan="off",
                                      blinding="analyst-blinded"))
        raised = False
    except RB.ReblindError:
        raised = True
    finally:
        RB.verify_public_dir = orig
    res["e_rollback"] = dict(failure_raised=raised, sealed_root_removed=not os.path.exists(sroot_e),
                             public_root_absent=not os.path.exists(os.path.join(proot_e, "e1")))
    # ------------------------------------------------------------------------------------------------ f
    # attacker view: public manifest of run u1 + the exposed repository (old manifest, old QASM, old referee map)
    pmu = pm["u1"]
    old_sealed = json.load(open(os.path.join(C.R6, CFG["source_sealed_map"]["file"])))["circuits"]
    old_ids = sorted(man_by_id)
    rx = re.compile(CFG["qasm_id_comment"]["regex"])
    old_lines = {o: open(os.path.join(C.R6, CFG["source_manifest"]["base_dir"], man_by_id[o]["file"])).read().split("\n")
                 for o in old_ids}

    def renamed_sha(old, new):
        ls = [f"// file id: {new}" if rx.fullmatch(x) else x for x in old_lines[old]]
        return hashlib.sha256("\n".join(ls).encode()).hexdigest()
    true = {n: e["registered_id"] for n, e in sm["u1"]["circuits"].items()}       # tester's ground truth
    # f1: published per-ID hashes (counterfactual leak) -> 169 hashes
    published = {n: e["qasm_sha256"] for n, e in sm["u1"]["circuits"].items()}
    t1 = time.time()
    rec = {}
    for n, h in published.items():
        rec[n] = [o for o in old_ids if renamed_sha(o, n) == h]
    okey = {o: old_sealed[o].get("key") for o in old_ids}
    # two circuit bodies occur twice (a KAT and the target with the same key): the registered ID can be ambiguous,
    # the key is not
    f1 = dict(hashes_computed=len(published) * len(old_ids),
              keys_recovered=sum(true[n] in c and len({okey[o] for o in c}) == 1 for n, c in rec.items()),
              registered_ids_unique=sum(c == [true[n]] for n, c in rec.items()),
              n_ambiguous_same_key_bodies=sum(len(c) > 1 for c in rec.values()), of=len(true),
              sec=round(time.time() - t1, 2))
    # f2: an UNSALTED canonical digest of the sealed map (counterfactual) -> enumerate role-preserving maps
    sm_true = sm["u1"]
    target_digest = hashlib.sha256(RB.canonical(sm_true)).hexdigest()
    roles = {r: pmu["ids_by_role"][r] for r in CFG["reblind_roles"]}
    old_by_role = {r: sorted(o for o in old_ids if old_sealed[o]["role"] == r) for r in CFG["reblind_roles"]}
    frag = {}
    for r in CFG["reblind_roles"]:
        for n in roles[r]:
            for o in old_by_role[r]:
                k = old_sealed[o].get("key")
                ent = dict(role=r, key=None if k in (None, 0, "") else int(k), registered_id=o,
                           registered_qasm_sha256=man_by_id[o]["sha256"], qasm_sha256=renamed_sha(o, n),
                           qasm_file=f"operator/circuits/{n}.qasm")
                ent.update({a: old_sealed[o][a] for a in CFG["sealed_passthrough"] if a in old_sealed[o]})
                frag[(n, o)] = json.dumps(n) + ":" + RB.canonical(ent).decode()
    skeleton = dict(sm_true)
    skeleton["circuits"] = "@@C@@"
    pre, post = RB.canonical(skeleton).decode().split('"@@C@@"')
    pre, post = pre.encode(), post.encode()
    all_new = sorted(n for r in roles for n in roles[r])
    cap_s = float(os.environ.get("W12_T1_CAP_S", "420"))
    t2 = time.time()
    tried, found, capped = 0, None, False
    fixed_kf = {roles["kf"][0]: old_by_role["kf"][0]}
    for kp in itertools.permutations(old_by_role["kat"]):
        if found or capped:
            break
        kmap = dict(zip(roles["kat"], kp))
        for tp in itertools.permutations(old_by_role["target"]):
            tried += 1
            m = dict(zip(roles["target"], tp))
            m.update(kmap)
            m.update(fixed_kf)
            body = ",".join(frag[(n, m[n])] for n in all_new).encode()
            if hashlib.sha256(pre + b"{" + body + b"}" + post).hexdigest() == target_digest:
                found = m
                break
            if tried % 200000 == 0 and time.time() - t2 > cap_s:
                capped = True
                break
    el = time.time() - t2
    space = 1
    for r in CFG["reblind_roles"]:
        space *= math.factorial(len(old_by_role[r]))
    f2 = dict(search_space=space, tried=tried, sec=round(el, 1), rate_per_s=round(tried / max(el, 1e-9)),
              found=found is not None, found_is_true_map=(found == true) if found else None, capped=capped,
              full_space_sec_estimate=round(space / max(tried / max(el, 1e-9), 1), 1))
    # f3: the salted commitment gives the attacker no test: the true map without the salt does not reproduce C
    m_true = {n: true[n] for n in all_new}
    body = ",".join(frag[(n, m_true[n])] for n in all_new).encode()
    unsalted_true = hashlib.sha256(pre + b"{" + body + b"}" + post).hexdigest()
    zero_salt = RB.commitment_of(sm_true, bytes(32))
    f3 = dict(attacker_digest_of_true_map_equals_unsalted=unsalted_true == target_digest,
              true_map_unsalted_equals_commitment=unsalted_true == pmu["commitment"]["sha256"],
              true_map_zero_salt_equals_commitment=zero_salt == pmu["commitment"]["sha256"],
              true_map_true_salt_equals_commitment=RB.commitment_of(sm_true, bytes.fromhex(sec["u1"]["salt_hex"]))
              == pmu["commitment"]["sha256"], salt_space_bits=8 * RB.SALT_BYTES)
    res["f_why_salt"] = dict(per_id_hashes=f1, unsalted_digest_enumeration=f2, salted_commitment=f3)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

a, b, c, d, e, f = (res["a_fresh_ids"], res["b_files"], res["c_opening"], res["d_inputs"], res["e_rollback"],
                    res["f_why_salt"])
checks = {
    "a_runs_ok": a["runs_ok"] and a["n_per_run"] == [13, 13],
    "a_scheme_letters_distinct": a["scheme_ok"] and a["letters_only"] and a["distinct_within_run"],
    "a_no_overlap": a["overlap_between_runs"] == 0 and a["overlap_with_exposed_ids"] == 0 and
    a["overlap_with_repo_tokens"] == 0,
    "a_salt_commitment_fresh": a["salts_differ"] and a["salt_bytes"] == [32, 32] and a["commitments_differ"],
    "a_sorted_cal_kept": a["lists_sorted"] and a["cal_ids_unchanged"],
    "b_one_line": b["n_exactly_one_line_changed"] == b["n_renamed"] == 13,
    "b_modes": b["sealed_file_modes"] == ["0o600"] and b["sealed_dir_modes"] == ["0o700"] and b["gitignore_bodies_star"],
    "b_mtime": b["n_distinct_circuit_mtimes"] == 1,
    "c_opening": c["refused_without_confirm_flag"] and c["opened"] and c["honest_verifies"] and
    c["honest_against_other_run_rejected"] and c["n_rejected"] == c["n_tampered"],
    "d_inputs": d["control_passes"] and d["all_tampers_refused"] and d["reused_label_refused"] and
    d["nested_roots_refused"],
    "e_rollback": e["failure_raised"] and e["sealed_root_removed"] and e["public_root_absent"],
    "f_per_id_hash_leaks": f["per_id_hashes"]["keys_recovered"] == 13,
    "f_unsalted_digest_leaks": (f["unsalted_digest_enumeration"]["found_is_true_map"] is True) or
    (f["unsalted_digest_enumeration"]["capped"] and f["salted_commitment"]["attacker_digest_of_true_map_equals_unsalted"]),
    "f_salted_no_test": f["salted_commitment"]["attacker_digest_of_true_map_equals_unsalted"] and
    not f["salted_commitment"]["true_map_unsalted_equals_commitment"] and
    not f["salted_commitment"]["true_map_zero_salt_equals_commitment"] and
    f["salted_commitment"]["true_map_true_salt_equals_commitment"],
}
res["checks"] = checks
res["all_ok"] = all(checks.values())
res["sec"] = round(time.time() - t0, 1)
C.dumpj(res, "t1_reblind_unit.json")
print(json.dumps(checks, indent=1))
print("ALL_OK", res["all_ok"], "sec", res["sec"], "| f2:", json.dumps(f["unsalted_digest_enumeration"]))
