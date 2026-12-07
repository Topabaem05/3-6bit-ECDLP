"""r0_snapshot.py -- w14 / PART rule: read-only snapshot of the upstream tracks (w8-w13, kf_gap, verification).

Writes logs/upstream_snapshot_<tag>.json: path -> digest = sha256(path + NUL + sha256(file)) for every regular file,
except files under a path component that contains 'sealed' (those get size only; their content is not read here).
The raw file hash is NOT written: a raw sha256 of a per-ID circuit file next to its ID is a sealed attribute for the
pinned leak scanner (first version of this script wrote raw hashes; 'convert' rewrites such a file in the digest form).
Run at the start and at the end of the part and compare (r9_results.py).
Usage: python -I -B r0_snapshot.py start|end      python -I -B r0_snapshot.py convert start
"""
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.dirname(os.path.dirname(HERE))
TRACKS = ["w8_hdirect", "w9_rules3", "w10_tools", "w11_campaign_v4", "w12_hw_package", "w13_campaign_v4_1", "kf_gap",
          "verification"]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def digest(rel, filehash):
    return hashlib.sha256((rel + "\0" + filehash).encode()).hexdigest()


def convert(tag):
    path = os.path.join(HERE, "logs", f"upstream_snapshot_{tag}.json")
    with open(path) as fh:
        d = json.load(fh)
    n = 0
    for rel, v in d["files"].items():
        if "sha256" in v:
            d["files"][rel] = dict(digest=digest(rel, v.pop("sha256")))
            n += 1
    d["converted_to_digest_form"] = n
    with open(path, "w") as fh:
        json.dump(d, fh, indent=0, sort_keys=True)
    print("converted", tag, n)


def main():
    if sys.argv[1] == "convert":
        convert(sys.argv[2])
        return
    tag = sys.argv[1]
    files = {}
    for t in TRACKS:
        for root, dirs, fns in os.walk(os.path.join(R6, t)):
            dirs.sort()
            for fn in sorted(fns):
                p = os.path.join(root, fn)
                rel = os.path.relpath(p, R6)
                if not os.path.isfile(p) or os.path.islink(p):
                    continue
                if any("sealed" in comp for comp in rel.split(os.sep)):
                    files[rel] = dict(size=os.path.getsize(p))
                else:
                    files[rel] = dict(digest=digest(rel, sha(p)))
    out = dict(tag=tag, tracks=TRACKS, n_files=len(files), files=files)
    with open(os.path.join(HERE, "logs", f"upstream_snapshot_{tag}.json"), "w") as fh:
        json.dump(out, fh, indent=0, sort_keys=True)
    print(tag, "files", len(files))


if __name__ == "__main__":
    main()
