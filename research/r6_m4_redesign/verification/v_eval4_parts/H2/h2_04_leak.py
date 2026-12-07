"""h2_04_leak.py -- V-eval4 / H2: own leak search (file ID <-> key, including insertion order) over the WHOLE repository.

Truth (IN MEMORY ONLY): keys of the 13 registered circuits from this part's own simulation of the operator-side QASM
(h2truth.py); the L-direct reserve IDs (not registered in v4.1) are checked the same way as a secondary set.  One
in-memory comparison with the W8 sealed manifest is recorded as a COUNT only.  No ID -> key relation, no per-ID
property and no ID-ordered key-dependent list is written anywhere.
File classes: sealed (any path component containing 'sealed': content not read), operator (circuit / ops / per-ID
law files and manifests, which may legitimately carry per-circuit data), analyst (allow-list members, registration),
own (this directory), in-progress (other v_eval4 parts), public (everything else).
"""
from __future__ import annotations

import collections
import json
import os
import sys
import time

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h2lib as L  # noqa: E402
import h2leak as D  # noqa: E402
import h2truth as T  # noqa: E402

SKIP_DIRS = {".git", ".venv", "__pycache__"}
R6REL = "research/r6_m4_redesign/"
OPERATOR_PREFIX = (R6REL + "w8_hdirect/qasm/", R6REL + "w8_hdirect/ops/", R6REL + "w8_hdirect/ldirect/qasm/",
                   R6REL + "w8_hdirect/ldirect/ops/", R6REL + "w8_hdirect/out/aer/")
OPERATOR_FILES = {R6REL + "w8_hdirect/ldirect/manifest.json"}


def build_truth(manifest_rel, roles_from, registered_order, base_dir):
    man = L.loadj(L.ab(manifest_rel))
    laws, cz, fsha, roles = {}, {}, {}, {}
    for m in man["circuits"]:
        txt = open(os.path.join(base_dir, m["file"])).read()
        P, info = T.simulate(txt)
        laws[m["id"]] = P
        cz[m["id"]] = info["cz"]
        fsha[m["id"]] = L.sha_f(os.path.join(base_dir, m["file"]))
        roles[m["id"]] = roles_from.get(m["id"], m.get("role"))
    lk = {d: T.key_law(d, +1) for d in range(1, 11)}
    keys, diag = {}, dict(max_min_tvd=0.0, min_second_tvd=1.0)
    for cid, P in laws.items():
        if roles[cid] == "kf":
            keys[cid] = None
            diag["kf_product_tvd"] = T.product_tvd(P)
            continue
        ds = sorted((T.tvd(P, lk[d]), d) for d in lk)
        keys[cid] = ds[0][1]
        diag["max_min_tvd"] = max(diag["max_min_tvd"], ds[0][0])
        diag["min_second_tvd"] = min(diag["min_second_tvd"], ds[1][0])
    pts = {d: T.mul(d) for d in range(1, 11)}
    tr = D.Truth(roles, keys, cz, fsha, lk, pts, registered_order)
    kat = sorted(keys[i] for i in roles if roles[i] == "kat")
    tg = sorted(keys[i] for i in roles if roles[i] == "target")
    diag["kat_keyset"] = kat
    diag["targets_cover_1_10"] = tg == list(range(1, 11))
    # sanity (boolean only): the canonical sorted-ID order of the targets is not key-monotone
    ks = [keys[i] for i in tr.targets]
    diag["sorted_target_order_not_key_monotone"] = all(abs(D.kendall([D.FUNCS[f](k) for k in ks])) < 0.8 for f in D.FUNCS)
    del laws
    return tr, diag


def classify(rel):
    parts = rel.split("/")
    if any("sealed" in p.lower() for p in parts[:-1]) or "sealed" in parts[-1].lower() and "manifest" in parts[-1].lower():
        return "sealed"
    if rel.startswith(R6REL + "verification/v_eval4_parts/H2/"):
        return "own"
    if rel.startswith(R6REL + "verification/v_eval4_parts/"):
        return "in-progress"
    if rel.startswith(OPERATOR_PREFIX) or rel in OPERATOR_FILES:
        return "operator"
    if rel.startswith(R6REL + "w8_hdirect/out/") and rel.endswith(".npz"):
        return "operator"
    if rel in (R6REL + "w8_hdirect/qasm/manifest.json",):
        return "operator"
    return "public"


def main():
    t0 = time.time()
    c, sha = L.registration()
    roles = {p["id"]: p["role"] for j in c["jobs"] for p in j["pubs"] if p["role"] != "cal"}
    reg_order = []
    for j in c["jobs"]:
        for p in j["pubs"]:
            if p["id"] not in reg_order:
                reg_order.append(p["id"])
    truth, diag = build_truth("w8_hdirect/qasm/manifest.json", roles, reg_order, L.ab("w8_hdirect"))
    # one in-memory comparison with the sealed manifest (count only)
    sm = L.loadj(L.ab("w8_hdirect/referee_sealed/sealed_manifest.json"))
    agree = sum(1 for i in truth.ids if (sm["circuits"][i].get("key") or None) == truth.keys[i]
                and sm["circuits"][i]["role"] == truth.roles[i])
    del sm
    diag["sealed_manifest_agreement"] = f"{agree}/{len(truth.ids)}"
    # L-direct reserve set (not registered in v4.1): secondary truth
    try:
        lman = L.loadj(L.ab("w8_hdirect/ldirect/manifest.json"))
        lroles = {m["id"]: m["role"] for m in lman["circuits"]}
        lorder = sorted(lroles, key=lambda i: (0 if lroles[i] == "target" else 1, i))
        ltruth, ldiag = build_truth("w8_hdirect/ldirect/manifest.json", lroles, lorder, L.ab("w8_hdirect"))
        sl = L.loadj(L.ab("w8_hdirect/referee_sealed/ldirect_sealed_manifest.json"))
        circ = sl.get("circuits", sl)
        lagree = sum(1 for i in ltruth.ids if i in circ and (circ[i].get("key") if isinstance(circ[i], dict) else circ[i])
                     == ltruth.keys[i])
        del sl, circ
        ldiag["sealed_manifest_agreement"] = f"{lagree}/{len(ltruth.ids)}"
    except Exception as e:  # noqa: BLE001
        ltruth, ldiag = None, dict(error=repr(e)[:200])
    print("truth (aggregates):", {k: v for k, v in diag.items()}, "| L-direct:", ldiag)

    counts = collections.defaultdict(lambda: collections.Counter())
    findings = []
    lfindings = []
    seqs, lseqs = [], []
    nfiles = 0
    id_files = {}
    for dp, dns, fns in os.walk(L.REPO):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS)
        for f in sorted(fns):
            p = os.path.join(dp, f)
            if os.path.islink(p) or not os.path.isfile(p) or f.endswith(".pyc"):
                continue
            rel = os.path.relpath(p, L.REPO)
            cls = classify(rel)
            nfiles += 1
            counts[cls]["files"] += 1
            if cls == "sealed":
                continue
            raw = open(p, "rb").read()
            fnd, sq = [], []
            D.CURRENT[0] = (cls, rel)
            info = D.scan_bytes(truth, rel, raw, fnd, sq)
            if info["n_ids"]:
                counts[cls]["files_with_registered_ids"] += 1
                id_files.setdefault(cls, []).append(rel)
            for x in fnd:
                x["class"] = cls
            findings += fnd
            seqs += [(a, b, s) for a, b, s in sq] if cls in ("public", "analyst", "own", "in-progress") else []
            if ltruth is not None:
                lf, lsq = [], []
                D.CURRENT[0] = (cls, rel, "ldirect")
                li = D.scan_bytes(ltruth, rel, raw, lf, lsq)
                if li["n_ids"]:
                    counts[cls]["files_with_ldirect_ids"] += 1
                for x in lf:
                    x["class"] = cls
                lfindings += lf
                lseqs += lsq if cls in ("public", "analyst", "own", "in-progress") else []
    # analyst class: allow-list member sources + registration files (re-label from public)
    al = L.loadj(L.ab("w13_campaign_v4_1/analyst_allowlist_v4_1.json"))
    analyst_files = {R6REL + m["source"].split(" ")[0] for m in al["fixed_members"]} | \
        {R6REL + "w13_campaign_v4_1/campaign_v4_1.json", R6REL + "w13_campaign_v4_1/campaign_v4_1.sha256",
         R6REL + "w13_campaign_v4_1/analyst_allowlist_v4_1.json", R6REL + "w9_rules3/rule_s_v3.py",
         R6REL + "w9_rules3/prereg_rule_s_v3.json"}
    for x in findings + lfindings:
        if x["file"] in analyst_files:
            x["class"] = "analyst"
    an_ids = 0
    for rel in sorted(analyst_files):
        raw = open(os.path.join(L.REPO, rel), "rb").read().decode("utf-8", errors="replace")
        an_ids += int(bool(truth.id_re.search(raw)))
    counts["analyst"]["files"] = len(analyst_files)
    counts["analyst"]["files_with_registered_ids"] = an_ids
    # S1 direct and cross-file permutation test
    D.seq_direct_checks(truth, seqs, findings)
    D.permutation_test(truth, seqs, findings)
    if ltruth is not None:
        D.seq_direct_checks(ltruth, lseqs, lfindings)
        D.permutation_test(ltruth, lseqs, lfindings)
    for x in findings + lfindings:
        x.setdefault("class", "analyst" if x["file"] in analyst_files else classify(x["file"]))

    def tally(fs):
        t = collections.defaultdict(collections.Counter)
        for x in fs:
            t[x["class"]][x["severity"]] += 1
        return {k: dict(v) for k, v in t.items()}
    sev = tally(findings)
    lsev = tally(lfindings)
    bad = [x for x in findings if x["severity"] in ("LEAK", "REVIEW") and x["class"] in ("public", "analyst", "own")]
    lbad = [x for x in lfindings if x["severity"] in ("LEAK", "REVIEW") and x["class"] in ("public", "analyst", "own")]
    res = dict(script="h2_04_leak.py", registration_sha256=sha, files_scanned=nfiles,
               classes={k: dict(v) for k, v in counts.items()}, truth_diagnostics=diag, ldirect_diagnostics=ldiag,
               n_sequences=len(seqs), n_sequences_ldirect=len(lseqs), order_stats=dict(D.ORDER_STATS),
               order_events_not_short=D.ORDER_EVENTS,
               files_with_registered_ids={k: v for k, v in id_files.items() if k not in ("operator",)},
               n_operator_files_with_registered_ids=len(id_files.get("operator", [])),
               severity_by_class=sev, severity_by_class_ldirect=lsev,
               public_analyst_own_findings=bad, public_analyst_own_findings_ldirect=lbad,
               other_findings=[x for x in findings if x not in bad],
               other_findings_ldirect=[x for x in lfindings if x not in lbad], wall_s=round(time.time() - t0, 1))
    L.dumpj(res, "h2_04_leak.json")
    print("files", nfiles, "classes", res["classes"])
    print("sequences", len(seqs), "| order stats", res["order_stats"])
    print("severity by class (registered):", sev)
    print("severity by class (L-direct):", lsev)
    for x in bad + lbad:
        print("  ", x["class"], x["severity"], x["check"], x["file"], "|", x["detail"])
    print("wall", res["wall_s"], "s")


if __name__ == "__main__":
    main()
