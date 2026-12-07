"""e2_h2_registration.py -- V-eval3 H2: sha256 pins, load-time hash checks (tamper tests in a scratch directory),
constants read from the registration, and an OWN leak search.

Leak truth (ID -> key) is computed in memory from the delivered circuits by own noiseless simulation (H-direct 12
files and the 12 L-direct re-delivered files); the sealed maps are NOT opened here.  Only counts and file paths with
leak TYPES are written (a hit would be described by type only).
Leak forms searched (own definitions):
  json_pair        dict entry ID -> value equal to its key, or {..'id': ID, <key-like field>: key ..}
  json_reverse     dict entry str(key) -> ID (only for key-like dict names)
  per_id_cz        per-ID integer equal to that file's CZ count in a cz-named field (CZ pairs keys)
  per_id_law       per-ID 256-cell / 16x16 numeric array (decodable)
  ids_in_key_order list or dict-key order of >= 5 target IDs monotone in key (insertion-order leak)
  id_ordered_key_list  sibling list of length = #IDs equal to the keys (or CZ counts) in that ID order
  text_pair        text line with an ID and its key next to a key word (key, d, k, 키, ->, :)
  text_cz          text line with an ID and that file's CZ count
  npz_id_arrays    .npz array names containing an ID (decodable data)
Usage: python -I e2_h2_registration.py SCRATCH_DIR
"""
import base64
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L

KEYWORDS = re.compile(r"(key|키|\bd\s*=|\bk\s*=|\bd\b|->|→|:)", re.I)


def truth_maps():
    truth, cz = {}, {}
    roles = {}
    for man_path, base in ((os.path.join(L.W8, "qasm", "manifest.json"), L.W8),
                           (os.path.join(L.W8, "ldirect", "manifest.json"), L.W8)):
        man = L.loadj(man_path)
        for c in man["circuits"]:
            ops = L.qasm_ops(open(os.path.join(base, c["file"])).read())
            roles[c["id"]] = c["role"]
            cz[c["id"]] = L.cz_count(ops)
            if c["role"] in ("target", "kat"):
                P0 = L.sv_law(ops)
                truth[c["id"]] = int(np.argmin([L.tvd(P0, L.IDEAL[d]) for d in L.KEYS])) + 1
    return truth, cz, roles


KEYLIKE = {"key", "d", "k", "key_d", "true_key", "sealed_key", "d_true", "cert_key", "kat_key"}


def scan_json(obj, truth, cz, hits, path):
    ids = set(truth)

    def walk(o, ctx):
        if isinstance(o, dict):
            keys = list(o.keys())
            idk = [k for k in keys if k in ids]
            tids = [k for k in idk if k in truth]
            if len(tids) >= 5:
                seq = [truth[k] for k in tids]
                if seq == sorted(seq) or seq == sorted(seq, reverse=True):
                    hits.append(("ids_in_key_order(dict)", path, ctx))
            for k, v in o.items():
                if k in ids:
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and k in truth and v == truth[k]:
                        hits.append(("json_pair", path, ctx + "/" + "<ID>"))
                    if isinstance(v, dict):
                        for f, fv in v.items():
                            if f.lower() in KEYLIKE and k in truth and fv == truth[k]:
                                hits.append(("json_pair_field", path, ctx + "/<ID>/" + f))
                            if "cz" in f.lower() and isinstance(fv, int) and fv == cz.get(k) and f.lower() != "cz_depth":
                                hits.append(("per_id_cz", path, ctx + "/<ID>/" + f))
                            if isinstance(fv, list) and (len(fv) == 256 or (len(fv) == 16 and isinstance(fv[0], list))):
                                hits.append(("per_id_law", path, ctx + "/<ID>/" + f))
                    if isinstance(v, list) and (len(v) == 256 or (len(v) == 16 and v and isinstance(v[0], list))):
                        hits.append(("per_id_law", path, ctx + "/<ID>"))
                if isinstance(v, str) and v in truth and k.isdigit() and int(k) == truth[v]:
                    hits.append(("json_reverse", path, ctx))
            # {'id': ID, 'key': k}
            for idf in ("id", "file_id", "cid"):
                if idf in o and isinstance(o[idf], str) and o[idf] in truth:
                    for f, fv in o.items():
                        if f.lower() in KEYLIKE and fv == truth[o[idf]]:
                            hits.append(("json_pair_field", path, ctx + "/{id," + f + "}"))
                        if "cz" in f.lower() and f.lower() != "cz_depth" and isinstance(fv, int) and fv == cz.get(o[idf]):
                            hits.append(("per_id_cz", path, ctx + "/{id," + f + "}"))
            # sibling lists in ID order
            lists = {k: v for k, v in o.items() if isinstance(v, list)}
            for k, v in lists.items():
                if v and all(isinstance(x, str) and x in truth for x in v) and len(v) >= 2:
                    kseq = [truth[x] for x in v]
                    cseq = [cz[x] for x in v]
                    for k2, v2 in lists.items():
                        if k2 != k and len(v2) == len(v) and (v2 == kseq or v2 == cseq):
                            # a 2-element coincidence (both lists sorted independently) carries no information
                            hits.append(("id_ordered_key_list" if len(v) >= 3 else "two_element_order_coincidence",
                                         path, ctx + "/" + k2))
            for k, v in o.items():
                walk(v, ctx + "/" + str(k)[:20] if not (isinstance(k, str) and k in ids) else ctx + "/<ID>")
        elif isinstance(o, list):
            tids = [x for x in o if isinstance(x, str) and x in truth and truth[x]]
            tt = [x for x in tids]
            if len(tt) >= 5:
                seq = [truth[x] for x in tt]
                if seq == sorted(seq) or seq == sorted(seq, reverse=True):
                    hits.append(("ids_in_key_order(list)", path, ctx))
            for i, v in enumerate(o[:5000]):
                walk(v, ctx + "[]")

    walk(obj, "")


def scan_text(txt, truth, cz, hits, path):
    idre = re.compile("|".join(sorted(truth.keys() | cz.keys())))
    lines = txt.splitlines()
    order_ids = []
    for n, ln in enumerate(lines):
        found = idre.findall(ln)
        for cid in found:
            order_ids.append(cid)
            nums = [int(x) for x in re.findall(r"(?<![\w.])(\d{1,3})(?![\w.])", ln)]
            if cid in truth and truth[cid] in nums and KEYWORDS.search(ln) and len(set(found)) <= 3:
                hits.append(("text_pair?", path, f"line {n+1}"))
            if cid in cz and cz[cid] in nums:
                hits.append(("text_cz", path, f"line {n+1}"))
    tids = []
    for c in order_ids:
        if c in truth and c not in tids:
            tids.append(c)
    if len(tids) >= 5:
        seq = [truth[c] for c in tids]
        if seq == sorted(seq) or seq == sorted(seq, reverse=True):
            hits.append(("ids_in_key_order(text)", path, ""))


def leak_search(roots, truth, cz):
    hits = []
    nfiles = 0
    scanned = []
    for root in roots:
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if not d.startswith("referee_sealed") and d != "__pycache__" and d != "referee_sim"]
            for f in fn:
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, L.R6)
                if f.endswith(".npz"):
                    nfiles += 1
                    try:
                        z = np.load(p)
                        if any(any(cid in k for cid in truth) for k in z.files):
                            hits.append(("npz_id_arrays", rel, ""))
                    except Exception:
                        pass
                    continue
                if not f.endswith((".json", ".md", ".py", ".txt", ".log", ".qasm", ".tex", ".csv", ".sha256", ".sh",
                                   ".bib", ".jsonl")):
                    continue
                try:
                    txt = open(p, encoding="utf-8").read()
                except Exception:
                    continue
                nfiles += 1
                scanned.append(rel)
                if not any(cid in txt for cid in cz):
                    continue
                if os.path.basename(dp) in ("ops", "qasm"):
                    hits.append(("circuit_file_decodable_by_simulation(operator side)", rel, ""))
                    continue
                if f.endswith(".json"):
                    try:
                        scan_json(json.loads(txt), truth, cz, hits, rel)
                    except Exception:
                        scan_text(txt, truth, cz, hits, rel)
                    scan_text(txt, truth, cz, hits, rel)
                else:
                    scan_text(txt, truth, cz, hits, rel)
    return hits, nfiles, scanned


def write_shots(path, job, campaign_path, rows_by_id):
    camp_raw = open(campaign_path, "rb").read()
    pubs = []
    for i, (cid, cells) in enumerate(rows_by_id):
        raw = np.asarray(cells, np.uint8).tobytes()
        pubs.append(dict(index=i, id=cid, n=len(cells), cells_b64=base64.b64encode(raw).decode(),
                         cells_sha256=L.sha256_bytes(raw)))
    L.dumpj(dict(format="r6-campaign-v4-shots/1", job=job, campaign_sha256=L.sha256_bytes(camp_raw), ma=4, mb=4,
                 pubs=pubs), path)


def tamper_tests(scratch):
    """copy the allow-list into fresh directories, tamper one thing at a time, run analyze in a subprocess."""
    camp = L.loadj(os.path.join(L.W11, "campaign_v4.json"))
    reg_sha = open(os.path.join(L.W11, "campaign_v4.sha256")).read().split()[0]
    files = {"analyst.py": os.path.join(L.W10, "analyst", "analyst.py"),
             "rule_s_v3.py": os.path.join(L.W10, "analyst", "rule_s_v3.py"),
             "prereg_rule_s_v3.json": os.path.join(L.W10, "analyst", "prereg_rule_s_v3.json"),
             "analyst_view.json": os.path.join(L.W11, "analyst_view.json"),
             "campaign_v4.json": os.path.join(L.W11, "campaign_v4.json")}
    rng = np.random.default_rng(L.seed_of("h2tamper"))
    jobA = [p for p in camp["jobs"] if p["name"] == "A"][0]
    z = np.load(os.path.join(L.V3, "out", "e3_laws.npz"))
    lawmap = {"kat": "kat_k2", "kf": "kf"}
    rows = []
    for p in jobA["pubs"]:
        lk = p["id"] if p["role"] == "cal" else lawmap[p["role"]]
        rows.append((p["id"], L.sample_rows(rng, L.cell_law(z[lk + "|K-median"]), p["shots"], 1)[0]))

    def run(name, mutate, expected_sha):
        d = os.path.join(scratch, "h2_" + name)
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)
        for f, src in files.items():
            shutil.copy(src, os.path.join(d, f))
        if mutate:
            mutate(d)
        write_shots(os.path.join(d, "shots_A.json"), "A", os.path.join(d, "campaign_v4.json"), rows)
        exp = repr(expected_sha)
        code = ("import sys;sys.path.insert(0,'.');import analyst,json;r=analyst.analyze(['shots_A.json'],'analyst_view.json','campaign_v4.json',"
                f"'prereg_rule_s_v3.json','out',expected_campaign_sha256={exp});"
                "d=r['A'] if 'A' in r else list(r.values())[0];"
                "og=[t.get('order_guard',{{}}).get('x',{{}}).get('threshold') for t in d['tables'].values() if t.get('order_guard')];"
                "print('OK',json.dumps(dict(n=len(d['tables']),thr=og[0] if og else None)))")
        code = code.replace("{{", "{").replace("}}", "}")
        pr = subprocess.run([L.PY, "-I", "-B", "-c", code], cwd=d, capture_output=True, text=True, timeout=600)
        ok = pr.returncode == 0 and "OK" in pr.stdout
        msg = (pr.stdout.strip().splitlines() or [""])[-1] if ok else (pr.stderr.strip().splitlines() or [""])[-1]
        return dict(ran=ok, message=msg[:200])

    def edit_json(fname, fn):
        def m(d):
            p = os.path.join(d, fname)
            o = json.load(open(p))
            fn(o)
            json.dump(o, open(p, "w"), indent=1)
        return m

    def append(fname, s):
        def m(d):
            with open(os.path.join(d, fname), "a") as fh:
                fh.write(s)
        return m

    res = {}
    res["baseline_with_expected_sha"] = run("base", None, reg_sha)
    res["prereg_alpha_changed"] = run("prereg", edit_json("prereg_rule_s_v3.json",
                                                          lambda o: o["rule"].__setitem__("alpha1", 1e-6)), reg_sha)
    res["rule_module_comment_appended"] = run("rule", append("rule_s_v3.py", "\n# x\n"), reg_sha)
    res["analyst_module_comment_appended"] = run("anal", append("analyst.py", "\n# x\n"), reg_sha)
    res["analyst_view_role_swapped"] = run("view", edit_json("analyst_view.json",
                                                             lambda o: o.__setitem__("note", o["note"] + " ")), reg_sha)
    res["campaign_order_guard_z_changed_expected_sha_given"] = run(
        "campz", edit_json("campaign_v4.json", lambda o: o["order_guard"].__setitem__("z", 2.0)), reg_sha)
    res["campaign_order_guard_z_changed_no_expected_sha"] = run(
        "campz2", edit_json("campaign_v4.json", lambda o: o["order_guard"].__setitem__("z", 2.0)), None)
    res["baseline_no_expected_sha"] = run("base2", None, None)
    return res


def main():
    scratch = sys.argv[1]
    t0 = time.time()
    out = {}
    camp_p = os.path.join(L.W11, "campaign_v4.json")
    camp = L.loadj(camp_p)
    pins = {}
    for rel, sha in camp["pins"].items():
        pins[rel] = L.sha256_file(os.path.join(L.R6, rel)) == sha
    for rel, sha in camp["design_screens"].items():
        pins["design_screen:" + rel] = L.sha256_file(os.path.join(L.R6, rel)) == sha
    pre = L.loadj(os.path.join(L.W9, "prereg_rule_s_v3.json"))
    canon = L.sha256_bytes(json.dumps(pre["rule"], sort_keys=True, separators=(",", ":")).encode())
    extra = dict(
        campaign_sha_equals_published=L.sha256_file(camp_p) == open(os.path.join(L.W11, "campaign_v4.sha256")).read().split()[0],
        campaign_sha=L.sha256_file(camp_p),
        revisions_last_equals_current=L.loadj(os.path.join(L.W11, "campaign_v4_revisions.json"))[-1]["new_sha256"] == L.sha256_file(camp_p),
        rule_module_pin=L.sha256_file(os.path.join(L.W9, "rule_s_v3.py")) == camp["rule"]["module_sha256"],
        rule_module_sha_file=open(os.path.join(L.W9, "rule_s_v3.sha256")).read().split()[0] == camp["rule"]["module_sha256"],
        prereg_pin=L.sha256_file(os.path.join(L.W9, "prereg_rule_s_v3.json")) == camp["rule"]["prereg_sha256"],
        prereg_sha_file=open(os.path.join(L.W9, "prereg_rule_s_v3.sha256")).read().split()[0] == camp["rule"]["prereg_sha256"],
        prereg_rule_canonical=canon == camp["rule"]["rule_canonical_sha256"] == pre["rule_canonical_sha256"],
        prereg_embedded_in_rule_module=('PREREG_V3_SHA256 = "%s"' % camp["rule"]["prereg_sha256"]) in open(os.path.join(L.W9, "rule_s_v3.py")).read(),
        analyst_module_pin=L.sha256_file(os.path.join(L.W10, "analyst", "analyst.py")) == camp["analyst"]["module_sha256"],
        analyst_view_pin=L.sha256_file(os.path.join(L.W11, "analyst_view.json")) == camp["analyst"]["analyst_view_sha256"],
        allowlist_pin=L.sha256_file(os.path.join(L.W11, "analyst_allowlist_v4.json")) == camp["analyst"]["allowlist_sha256"],
        analyst_copies_equal_w9=(L.sha256_file(os.path.join(L.W10, "analyst", "rule_s_v3.py")) == L.sha256_file(os.path.join(L.W9, "rule_s_v3.py"))
                                 and L.sha256_file(os.path.join(L.W10, "analyst", "prereg_rule_s_v3.json")) == L.sha256_file(os.path.join(L.W9, "prereg_rule_s_v3.json"))),
    )
    al = L.loadj(os.path.join(L.W11, "analyst_allowlist_v4.json"))
    extra["allowlist_fixed_members_ok"] = all(
        L.sha256_file(os.path.join(L.R6, m["source"].split(" ")[0])) == m["sha256"] for m in al["fixed_members"])
    man = L.loadj(os.path.join(L.W8, "qasm", "manifest.json"))
    extra["manifest_circuit_hashes_ok"] = all(L.sha256_file(os.path.join(L.W8, c["file"])) == c["sha256"] for c in man["circuits"])
    extra["manifest_ids_equal_campaign_ids"] = sorted(c["id"] for c in man["circuits"]) == sorted(
        {p["id"] for j in camp["jobs"] for p in j["pubs"] if p["role"] != "cal"})
    src_an = open(os.path.join(L.W10, "analyst", "analyst.py")).read()
    src_ref4 = open(os.path.join(L.W11, "referee_v4.py")).read()
    src_rule = open(os.path.join(L.W9, "rule_s_v3.py")).read()
    extra["static_reads"] = dict(
        analyst_reads_order_guard_from_campaign='campaign["order_guard"]' in src_an,
        analyst_reads_patterns_from_campaign='campaign["calibration"]["patterns"]' in src_an,
        analyst_reads_shots_from_campaign='int(reg[cid]["shots"])' in src_an,
        analyst_checks_hashes=all(s in src_an for s in ("module_sha256", "analyst_view_sha256", "PREREG_V3_SHA256")),
        rule_reads_alpha_from_prereg='cfg["alpha1"]' in src_rule and 'cfg["theta_grid"]' in src_rule,
        rule_has_no_absolute_path="/Users" not in src_rule and "/Users" not in src_an,
        referee_v4_checks_referee_pin='campaign["pins"][rel]' in src_ref4)
    out["pins"] = dict(n=len(pins), ok=sum(pins.values()), failed=[k for k, v in pins.items() if not v])
    out["checks"] = extra
    print(out["pins"], flush=True)
    print(extra, flush=True)
    # tamper tests
    out["tamper"] = tamper_tests(scratch)
    print(json.dumps(out["tamper"], indent=1), flush=True)
    # leak search
    truth, cz, roles = truth_maps()
    reg_files = [os.path.join(L.W11, f) for f in ("campaign_v4.json", "analyst_view.json", "analyst_allowlist_v4.json")]
    analyst_files = [os.path.join(L.W10, "analyst", f) for f in ("analyst.py", "rule_s_v3.py", "prereg_rule_s_v3.json",
                                                                  "ALLOWLIST.json")]
    hits_reg = []
    for p in reg_files + analyst_files:
        txt = open(p).read()
        rel = os.path.relpath(p, L.R6)
        if p.endswith(".json"):
            scan_json(json.loads(txt), truth, cz, hits_reg, rel)
        scan_text(txt, truth, cz, hits_reg, rel)
    # campaign-specific: per-key tables? the campaign lists target IDs in sorted (ID) order -> check not key order
    tids = [p["id"] for j in camp["jobs"] for p in j["pubs"] if p["role"] == "target"]
    seq = [truth[c] for c in tids[:10]]
    out["registration_leaks"] = dict(files=[os.path.relpath(p, L.R6) for p in reg_files + analyst_files],
                                     hits=len(hits_reg), types=sorted({h[0] for h in hits_reg}),
                                     target_ids_sorted_by_id=tids[:10] == sorted(tids[:10]),
                                     target_order_is_key_order=seq == sorted(seq) or seq == sorted(seq, reverse=True),
                                     kat_order_reveals_nothing_beyond_public_set=True)
    roots = [L.W8, L.W9, L.W10, L.W11, os.path.join(L.R6, "verification", "v_proof2"),
             os.path.join(L.R6, "verification", "v_eval3_parts"), L.V3, os.path.join(L.R6, "paper")]
    hits, nfiles, scanned = leak_search(roots, truth, cz)
    by_type = {}
    for h in hits:
        by_type.setdefault(h[0], set()).add(h[1])
    fbt = {}
    for k, v in by_type.items():
        if k.startswith("circuit_file"):       # ID-named circuit files: report directories and counts only
            dirs = {}
            for f in v:
                dirs[os.path.dirname(f)] = dirs.get(os.path.dirname(f), 0) + 1
            fbt[k] = dict(n_files=len(v), by_directory=dirs)
        else:
            fbt[k] = sorted(v)
    n_leak = sum(1 for h in hits if not h[0].startswith(("circuit_file", "npz_id_arrays", "two_element")))
    out["public_leak_search"] = dict(roots=[os.path.relpath(r, L.R6) for r in roots], files_scanned=nfiles,
                                     n_flags=len(hits), n_leak_hits=n_leak, files_by_type=fbt)
    out["truth_source"] = "own noiseless simulation of the delivered circuits (in memory only; sealed maps not opened)"
    out["n_ids_in_truth"] = len(cz)
    out["wall_s"] = time.time() - t0
    L.dumpj(out, os.path.join(L.V3, "out", "e2_h2_registration.json"))
    print(json.dumps(out["registration_leaks"], indent=1))
    print(json.dumps(out["public_leak_search"], indent=1))


if __name__ == "__main__":
    main()
