"""J4 (judge V-eval4): re-check of the per-ID circuit-hash leak that H2 reported, plus a self-scan.

H2 found that v_eval4_parts/H8/out/t0_snapshot_before.json listed the sha256 of every ID-named circuit / ops file
(with the public compiler this recovers the keys).  This script builds, in memory only, the set of sha256 values of
the ID-named files (w8_hdirect/qasm, w8_hdirect/ops, w8_hdirect/ldirect/qasm, w8_hdirect/ldirect/ops) and searches
every text file of verification/v_eval4_parts/ and verification/v_eval4/ for those values (full 64-hex and the
8-hex prefix).  It also searches this judge directory for any registered file ID pattern.  Output: counts only.
"""
import glob
import hashlib
import json
import os
import re
import sys
import time

ROOT = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
OUT = os.path.join(ROOT, "verification/v_eval4/out/j4_leak.json")
IDPAT = re.compile(r"W8[0-9A-Z]{4}")
HEX = re.compile(r"[0-9a-f]{8,64}")
TEXT_EXT = {".json", ".md", ".txt", ".py", ".log", ".sh", ".csv", ".tsv", ".qasm", ""}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    files = []
    for d in ("w8_hdirect/qasm", "w8_hdirect/ops", "w8_hdirect/ldirect/qasm", "w8_hdirect/ldirect/ops"):
        for p in glob.glob(os.path.join(ROOT, d, "*")):
            if IDPAT.fullmatch(os.path.splitext(os.path.basename(p))[0]):
                files.append(p)
    full = {sha(p) for p in files}
    pref = {h[:8] for h in full}
    scan_roots = [os.path.join(ROOT, "verification/v_eval4_parts"), os.path.join(ROOT, "verification/v_eval4")]
    n_files, full_hits, pref_hits = 0, [], []
    for r in scan_roots:
        for dp, dn, fn in os.walk(r):
            dn[:] = [x for x in dn if x != "__pycache__"]
            for f in fn:
                p = os.path.join(dp, f)
                if os.path.splitext(f)[1] not in TEXT_EXT or os.path.getsize(p) > 50_000_000:
                    continue
                if p == OUT:
                    continue
                n_files += 1
                txt = open(p, encoding="utf-8", errors="replace").read()
                toks = set(HEX.findall(txt))
                nf = sum(1 for t in toks if t in full)
                npf = sum(1 for t in toks if len(t) >= 8 and t[:8] in pref and t not in full)
                if nf:
                    full_hits.append({"file": os.path.relpath(p, ROOT), "n": nf})
                if npf:
                    pref_hits.append({"file": os.path.relpath(p, ROOT), "n": npf})
    own = os.path.join(ROOT, "verification/v_eval4")
    own_id_hits = 0
    for dp, dn, fn in os.walk(own):
        for f in fn:
            p = os.path.join(dp, f)
            if p == OUT or f.endswith((".pyc",)):
                continue
            own_id_hits += len(IDPAT.findall(open(p, encoding="utf-8", errors="replace").read()))
    res = {"time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "id_named_files_hashed": len(files), "distinct_hashes": len(full),
           "h8_snapshot_file_exists": os.path.exists(os.path.join(
               ROOT, "verification/v_eval4_parts/H8/out/t0_snapshot_before.json")),
           "text_files_scanned": n_files, "files_with_full_hash": full_hits,
           "files_with_8hex_prefix_only": pref_hits, "own_dir_file_id_pattern_hits": own_id_hits}
    json.dump(res, open(OUT, "w"), indent=1)
    print(json.dumps(res, indent=1))
    return 0 if not full_hits and own_id_hits == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
