"""t5_leakscan.py -- tests of leakscan.py (track X3).  Reports ONLY paths, leak types and counts.

(1) known leaks (W6b sealed map, referee input): w7_campaign/campaign_v3.json (p_by_key written in file-ID order) and
    verification/v_eval2 reports must be flagged;
(2) clean synthetic files (fresh synthetic sealed map in a temporary referee_sealed/): a registration-like JSON with
    per-key tables sorted by key, aggregated values and per-ID decisions without keys, a markdown report, an npz of
    aggregated arrays, and the analyst-visible files of the X3 fixture builder -> 0 findings;
(3) each leak type injected into an otherwise clean synthetic file -> detected (one variant per type, 20 random maps);
(4) informational scans (no verdict): the whole r6_m4_redesign tree with the W6b map; the W8 (X1, in progress)
    non-sealed files with the W8 map; this directory (self-scan) with both maps.
Output: out/t5_leakscan.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I tests/t5_leakscan.py
"""
import json
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
W10 = os.path.dirname(HERE)
sys.path.insert(0, W10)
import numpy as np  # noqa: E402
import leakscan as LS  # noqa: E402
import w10lib as W  # noqa: E402

R6 = W.R6
SEALED_W6B = os.path.join(R6, "w6_ldirect", "referee_sealed", "sealed_manifest.json")
SEALED_W8 = os.path.join(R6, "w8_hdirect", "referee_sealed", "sealed_manifest.json")
t0 = time.time()
res = {}


def summary(r):
    return dict(n_files_scanned=r["n_files_scanned"], n_findings=r["n_findings"], by_type=r["by_type"],
                files_flagged=r["files_flagged"])


# ------------------------------------------------------------------ (1) known leaks
r1 = LS.scan([SEALED_W6B], [os.path.join(R6, "w7_campaign", "campaign_v3.json"), os.path.join(R6, "verification", "v_eval2")],
             rel_to=R6)
camp_types = sorted({x["type"] for x in r1["findings"] if x["path"] == "w7_campaign/campaign_v3.json"})
camp_pbk = any(x["path"] == "w7_campaign/campaign_v3.json" and x["type"] == "key_order_follows_id_order" and "p_by_key" in x["detail"]
               for x in r1["findings"])
veval_files = sorted({x["path"] for x in r1["findings"] if x["path"].startswith("verification/v_eval2")})
gf = LS.scan([SEALED_W6B], [os.path.join(R6, "goldfish_review_report.md")], rel_to=R6)
res["goldfish_review_report"] = dict(by_type=gf["by_type"], note="mappings there are redacted ([생략]); one single "
                                     "key-ID pair remains (found by text_pair_single_review)")
res["known_leaks"] = dict(campaign_v3_flagged_types=camp_types, campaign_v3_p_by_key_order_flagged=camp_pbk,
                          v_eval2_files_flagged=veval_files, n_v_eval2_files_flagged=len(veval_files),
                          v_eval2_report_flagged="verification/v_eval2/VERIFICATION.md" in veval_files,
                          by_type=r1["by_type"], findings=[dict(path=x["path"], type=x["type"], detail=x["detail"])
                                                           for x in r1["findings"]])
print("(1) campaign_v3:", camp_types, camp_pbk, "| v_eval2 files flagged:", len(veval_files), flush=True)

# ------------------------------------------------------------------ (2)+(3) synthetic clean and leaky files
tmp = tempfile.mkdtemp(prefix="x3_t5_")
try:
    def synth_map(rng):
        ids = []
        while len(ids) < 13:
            c = W.new_id(rng, "Q")
            if c not in ids:
                ids.append(c)
        keys = list(range(1, 11))
        rng.shuffle(keys)
        circ = {ids[i]: dict(role="target", key=keys[i], cz=300 + 2 * ((keys[i] * 7) % 11),
                             qasm_sha256=W.A.sha256_bytes(ids[i].encode())) for i in range(10)}
        circ[ids[10]] = dict(role="kat", key=2, cz=300 + 2 * 3, qasm_sha256=W.A.sha256_bytes(ids[10].encode()))
        circ[ids[11]] = dict(role="kat", key=3, cz=300 + 2 * 10, qasm_sha256=W.A.sha256_bytes(ids[11].encode()))
        circ[ids[12]] = dict(role="kf", key=None, cz=330, qasm_sha256=W.A.sha256_bytes(ids[12].encode()))
        return {"circuits": circ}

    def clean_files(d, sm, rng):
        circ = sm["circuits"]
        tg = sorted(c for c, v in circ.items() if v["role"] == "target")
        kat = sorted(c for c, v in circ.items() if v["role"] == "kat")
        kf = [c for c, v in circ.items() if v["role"] == "kf"][0]
        reg = dict(jobs=[dict(name="A", pubs=[dict(id=c, role="kat", shots=8192) for c in kat] + [dict(id=kf, role="kf", shots=8192)]),
                         dict(name="B", pubs=[dict(id=c, role="target", shots=8192) for c in tg])],
                   per_key_power={str(k): round(float(rng.random()), 4) for k in range(1, 11)},
                   per_key_margin=[[k, round(float(rng.random()), 4)] for k in range(1, 11)],
                   decisions={c: dict(N=8192, certified=bool(rng.random() < 0.9), n_pass=1, log_EI=round(float(rng.random() * 50), 3),
                                      order_guard=False, rank=int(rng.integers(1, 11))) for c in tg},
                   aggregate=dict(p_all10=0.9993, n_false=0, keys_sorted=list(range(1, 11))))
        W.dumpj(reg, os.path.join(d, "clean_registration.json"))
        lines = ["# clean report", "", "| ID | N | certified | rank |", "|:--|--:|:--|--:|"]
        lines += [f"| {c} | 8192 | {'yes' if rng.random() < 0.9 else 'no'} | {int(rng.integers(1, 11))} |" for c in tg]
        lines += ["", "Per-key table (sorted by key):", "", "| key | P(cert) |", "|--:|--:|"]
        lines += [f"| {k} | {rng.random():.4f} |" for k in range(1, 11)]
        lines += ["", "IDs (sorted): " + ", ".join(tg), "", f"Job A ran {kat[0]} and {kat[1]} with 8,192 shots each."]
        with open(os.path.join(d, "clean_report.md"), "w") as fh:
            fh.write("\n".join(lines))
        np.savez(os.path.join(d, "clean_aggregate.npz"), p_by_key=rng.random(10), counts_total=rng.integers(0, 100, 256))
        return tg, kat, kf

    def leaky(kind, d, sm, rng):
        circ = sm["circuits"]
        tg = sorted(c for c, v in circ.items() if v["role"] == "target")
        K = {c: circ[c]["key"] for c in tg}
        p = os.path.join(d, f"leak_{kind}.json")
        if kind == "json_pair":
            W.dumpj({"map": {c: K[c] for c in tg}}, p)
        elif kind == "json_records":
            W.dumpj({"rows": [dict(id=c, key=K[c], N=8192) for c in tg]}, p)
        elif kind == "json_reverse_pair":
            W.dumpj({"by_key": {str(K[c]): c for c in tg}}, p)
        elif kind == "key_order_follows_id_order":
            W.dumpj({"p_by_key": {str(K[c]): 0.99 for c in tg}}, p)
        elif kind == "ids_in_key_order":
            W.dumpj({"order": sorted(tg, key=lambda c: K[c])}, p)
        elif kind == "text_pair":
            p = p.replace(".json", ".md")
            with open(p, "w") as fh:
                fh.write("mapping: " + ", ".join(f"{c}→{K[c]}" for c in tg[:6]) + "\n")
        elif kind == "table_column":
            p = p.replace(".json", ".md")
            with open(p, "w") as fh:
                fh.write("| file | key | N |\n|:--|--:|--:|\n" + "\n".join(f"| {c} | {K[c]} | 8192 |" for c in tg) + "\n")
        elif kind == "sealed_attribute_cz":
            W.dumpj({"resources": {c: dict(cz=circ[c]["cz"], N=8192) for c in tg}}, p)
        elif kind == "decodable_counts_json":
            W.dumpj({"tables": {c: (rng.multinomial(4096, W.laws("K-median")[K[c]])).tolist() for c in tg}}, p)
        elif kind == "decodable_npz":
            p = p.replace(".json", ".npz")
            np.savez(p, **{f"{c}|K-median": W.laws("K-median")[K[c]].reshape(16, 16) for c in tg})
        elif kind == "text_point":
            p = p.replace(".json", ".txt")
            pts = LS.POINTS
            with open(p, "w") as fh:
                fh.write("\n".join(f"{c}: Q = ({pts[K[c]][0]}, {pts[K[c]][1]})" for c in tg[:5]) + "\n")
        elif kind == "hash_near_id":
            W.dumpj({"files": [dict(fid=c, sha=circ[c]["qasm_sha256"]) for c in tg[:3]]}, p)
        elif kind == "filename_pair":
            dd = os.path.join(d, "per_file")
            os.makedirs(dd, exist_ok=True)
            for c in tg:
                W.dumpj(dict(N=8192), os.path.join(dd, f"{c}_d{K[c]}.json"))
            p = dd
        elif kind == "single_strong_pair":
            p = p.replace(".json", ".md")
            c = tg[3]
            with open(p, "w") as fh:
                fh.write(f"The weakest margin is again key {K[c]} ({c}; see line 12).\n")
        elif kind == "key_order_text_line":
            p = p.replace(".json", ".md")
            with open(p, "w") as fh:
                fh.write("keys in run order: " + ", ".join(str(K[c]) for c in tg) + "\n")
        return p

    KINDS = ["json_pair", "json_records", "json_reverse_pair", "key_order_follows_id_order", "ids_in_key_order", "text_pair",
             "table_column", "sealed_attribute_cz", "decodable_counts_json", "decodable_npz", "text_point", "hash_near_id",
             "filename_pair", "key_order_text_line", "single_strong_pair"]
    EXPECT = {"json_pair": "json_pair", "json_records": "json_pair", "json_reverse_pair": "json_reverse_pair",
              "key_order_follows_id_order": "key_order_follows_id_order", "ids_in_key_order": "ids_in_key_order",
              "text_pair": "text_pair", "table_column": "table_column", "sealed_attribute_cz": "sealed_attribute",
              "decodable_counts_json": "decodable_data", "decodable_npz": "decodable_data", "text_point": "text_point",
              "hash_near_id": "sealed_attribute", "filename_pair": "text_pair", "key_order_text_line": "key_order_follows_id_order",
              "single_strong_pair": "text_pair_single_review"}
    clean_findings, clean_files_n = 0, 0
    detect = {k: 0 for k in KINDS}
    fx_findings = 0
    REPS = 20
    for rep in range(REPS):
        rng = random.Random(W.seed_of(f"t5-{rep}"))
        nrng = np.random.default_rng(W.seed_of(f"t5n-{rep}"))
        d = os.path.join(tmp, f"rep{rep}")
        os.makedirs(os.path.join(d, "referee_sealed"))
        sm = synth_map(rng)
        sp = os.path.join(d, "referee_sealed", "sealed.json")
        W.dumpj(sm, sp)
        cd = os.path.join(d, "clean")
        os.makedirs(cd)
        clean_files(cd, sm, nrng)
        rc = LS.scan([sp], [cd])
        clean_findings += rc["n_findings"]
        clean_files_n += rc["n_files_scanned"]
        for kind in KINDS:
            ld = os.path.join(d, "leak_" + kind)
            os.makedirs(ld)
            clean_files(ld, sm, np.random.default_rng(W.seed_of(f"t5c-{rep}")))
            leaky(kind, ld, sm, nrng)
            rl = LS.scan([sp], [ld])
            if any(x["type"] == EXPECT[kind] for x in rl["findings"]):
                detect[kind] += 1
        # analyst-visible files of the X3 fixture builder must be clean (its own synthetic map)
        fxd = os.path.join(d, "fixture")
        fx = W.build_fixture(fxd, W.seed_of(f"t5fx-{rep}"))
        rf = LS.scan([fx["sealed"]], [fx["view"], fx["campaign"]])
        fx_findings += rf["n_findings"]
    res["synthetic"] = dict(reps=REPS, clean_files_scanned=clean_files_n, clean_findings=clean_findings,
                            fixture_analyst_files_findings=fx_findings,
                            detection_by_leak_type={k: f"{v}/{REPS}" for k, v in detect.items()},
                            all_detected=all(v == REPS for v in detect.values()))
    print("(2)(3)", res["synthetic"], flush=True)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# ------------------------------------------------------------------ (4) informational scans
info = {}
rr = LS.scan([SEALED_W6B], [R6], rel_to=R6)
info["r6_tree_with_w6b_map"] = summary(rr)
if os.path.exists(SEALED_W8):
    r8 = LS.scan([SEALED_W8], [os.path.join(R6, "w8_hdirect")], rel_to=R6)
    info["w8_hdirect_snapshot_with_w8_map"] = dict(summary(r8), note="X1 work in progress at scan time; snapshot only",
                                                   findings=[dict(path=x["path"], type=x["type"], detail=x["detail"])
                                                             for x in r8["findings"]])
    av = os.path.join(R6, "w8_hdirect", "analyst_view.json")
    info["w8_analyst_view_findings"] = LS.scan([SEALED_W8], [av])["n_findings"] if os.path.exists(av) else None
maps = [SEALED_W6B] + ([SEALED_W8] if os.path.exists(SEALED_W8) else [])
self_scan = {os.path.basename(os.path.dirname(os.path.dirname(m))): LS.scan([m], [W10], rel_to=R6)["n_findings"] for m in maps}
info["self_scan_w10_tools"] = self_scan
res["informational"] = info
print("(4) r6 tree:", info["r6_tree_with_w6b_map"]["n_findings"], "findings in",
      len(info["r6_tree_with_w6b_map"]["files_flagged"]), "files; w8:",
      info.get("w8_hdirect_snapshot_with_w8_map", {}).get("by_type"), "analyst_view:", info.get("w8_analyst_view_findings"),
      "self:", self_scan, flush=True)

res["all_ok"] = bool(camp_pbk and res["known_leaks"]["v_eval2_report_flagged"] and res["known_leaks"]["n_v_eval2_files_flagged"] >= 5 and
                     res["synthetic"]["clean_findings"] == 0 and res["synthetic"]["fixture_analyst_files_findings"] == 0 and
                     res["synthetic"]["all_detected"] and all(v == 0 for v in self_scan.values()))
res["sec"] = round(time.time() - t0, 1)
W.dumpj(res, os.path.join(W10, "out", "t5_leakscan.json"))
print("ALL_OK", res["all_ok"], "sec", res["sec"])
