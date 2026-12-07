#!/usr/bin/env python3
"""public_scan.py -- REFEREE-side leak scan of the public files of a re-blinded hardware run (w12_hw_package/secrets).

Runs the pinned leak scanner (vendor/leakscan.py = w10_tools/leakscan.py, sha256 19c98152...; checked against the
registration pin before it is executed) over the public directory with the UNION of the fresh sealed map and the old
(exposed) referee map, and adds checks the scanner does not make:

  sealed_value      a sealed per-ID string (registered ID, per-ID hash, per-circuit secret, any value >= 12 chars or a
                    64-hex digest of the fresh or old map) appears anywhere in a public file
  sealed_digest     the sha256 of a sealed file (renamed circuit, operator manifest, sealed map, secret) or the UNSALTED
                    canonical digest of the sealed map appears in a public file (such digests can be brute-forced over
                    the ~10!*2 possible maps, so they link IDs as well as the map itself)
  old_id_token      a registered (old, exposed) ID appears as a token
  unsorted_ids      the first-appearance order of the fresh IDs of one role in a file is not sorted (any other order may
                    follow the registered order, which is public, and so link fresh to old IDs)

The report lists only counts, leak types and file names; never an ID, a key or a mapping.
Usage:
  python -I public_scan.py --public-dir D --sealed-run-dir S [--old-sealed F ...] [--json OUT]
  python -I public_scan.py --scan-paths P [P ...] --sealed F [--sealed F ...] [--json OUT]   (any files, old maps)
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys

def _find_r6(start):
    """research/r6_m4_redesign = the nearest ancestor holding w11_campaign_v4/campaign_v4.json and w10_tools/
    (w13 package layout: three levels above a part; the old w12 layout: two).  Added in w13 PART fixes."""
    p = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(p, "w11_campaign_v4", "campaign_v4.json")) and \
                os.path.isdir(os.path.join(p, "w10_tools")):
            return p
        q = os.path.dirname(p)
        if q == p:
            raise RuntimeError(f"research/r6_m4_redesign not found above {start}")
        p = q


HERE = os.path.dirname(os.path.abspath(__file__))
R6_DEFAULT = _find_r6(HERE)
VENDOR_LEAKSCAN = os.path.join(HERE, "vendor", "leakscan.py")
LEAKSCAN_PIN_KEY = "w10_tools/leakscan.py"
LEAKSCAN_SHA256 = "19c9815234ca4419a661ed7f617ae09d15e2de16ccdf3bd017955dec4f07a1c9"
TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
HEX64_RE = re.compile(r"[0-9a-f]{64}")
QASM_RE = re.compile(r"(?m)^\s*OPENQASM\s+[23]")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def load_leakscan(expected=LEAKSCAN_SHA256):
    with open(VENDOR_LEAKSCAN, "rb") as fh:
        raw = fh.read()
    sha = sha256_bytes(raw)
    if sha != expected or sha != LEAKSCAN_SHA256:
        raise RuntimeError(f"vendored leakscan.py sha256 {sha} is not the pinned {expected}")
    spec = importlib.util.spec_from_file_location("leakscan_pinned_vendor", VENDOR_LEAKSCAN)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, VENDOR_LEAKSCAN, "exec"), mod.__dict__)       # execute exactly the hashed bytes
    return mod, sha


def _flat(v):
    if isinstance(v, dict):
        for x in v.values():
            yield from _flat(x)
    elif isinstance(v, list):
        for x in v:
            yield from _flat(x)
    else:
        yield v


def sealed_values(sealed_paths):
    """-> (ids, roles {id: role}, forbidden substrings) of the given sealed maps."""
    ids, roles, forb = set(), {}, set()
    for p in sealed_paths:
        with open(p) as fh:
            s = json.load(fh)
        circ = s.get("circuits", s)
        for cid, ent in circ.items():
            ids.add(str(cid))
            if isinstance(ent, dict):
                roles[str(cid)] = ent.get("role")
                for a, v in ent.items():
                    if a in ("role", "note"):
                        continue
                    for x in _flat(v):
                        if isinstance(x, str) and (len(x) >= 12 or HEX64_RE.fullmatch(x)):
                            forb.add(x)
                        if a == "registered_id" and isinstance(x, str):
                            forb.add(x)
    return ids, roles, forb


def iter_public_files(paths):
    for p in paths:
        if os.path.isfile(p):
            yield p
            continue
        for root, dirs, files in os.walk(p):
            dirs[:] = sorted(d for d in dirs if d not in ("__pycache__", ".git"))
            for f in sorted(files):
                yield os.path.join(root, f)


def run_scan(public_dir, new_sealed_path, old_sealed_paths, cfg=None, r6_dir=None, sealed_run_dir=None,
             extra_paths=()):
    """Scan public_dir (and extra_paths).  new_sealed_path may be None (then only old maps: e.g. scanning reports)."""
    expected = LEAKSCAN_SHA256
    public_hashes = set()
    if cfg is not None:
        r6_dir = r6_dir or R6_DEFAULT
        with open(os.path.join(r6_dir, cfg["base_registration"]["file"]), "rb") as fh:
            reg = json.loads(fh.read().decode("utf-8"))
        expected = reg["pins"][LEAKSCAN_PIN_KEY]
        public_hashes = set(HEX64_RE.findall(json.dumps(reg)))       # already public (e.g. CAL circuit pins)
    LS, ls_sha = load_leakscan(expected)
    sealed_paths = ([new_sealed_path] if new_sealed_path else []) + list(old_sealed_paths)
    paths = ([public_dir] if public_dir else []) + list(extra_paths)
    res = LS.scan(sealed_paths, paths, include_sealed=False)
    fresh_ids, fresh_roles, fresh_forb = sealed_values([new_sealed_path]) if new_sealed_path else (set(), {}, set())
    old_ids, _old_roles, old_forb = sealed_values(old_sealed_paths)
    old_ids -= fresh_ids
    forb = set(fresh_forb) | set(old_forb)
    digests = set()
    if new_sealed_path:
        with open(new_sealed_path) as fh:
            sm = json.load(fh)
        digests.add(sha256_bytes(canonical(sm)))
    if sealed_run_dir:
        sec_path = os.path.join(sealed_run_dir, "referee", "commitment_secret.json")
        if os.path.exists(sec_path):
            with open(sec_path) as fh:
                forb.add(json.load(fh)["salt_hex"])
        for root, _d, files in os.walk(sealed_run_dir):
            if ".public_staging" in root.split(os.sep):
                continue
            for f in files:
                digests.add(sha256_file(os.path.join(root, f)))
    digests -= public_hashes
    extra = []
    n = 0
    for fp in iter_public_files(paths):
        n += 1
        name = os.path.relpath(fp, public_dir) if public_dir and fp.startswith(public_dir) else os.path.basename(fp)
        with open(fp, "rb") as fh:
            raw = fh.read()
        fsha = sha256_bytes(raw)
        if fsha in digests:
            extra.append(dict(path=name, type="sealed_file_copy"))
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            extra.append(dict(path=name, type="binary_file"))
            continue
        if QASM_RE.search(text) and fsha not in public_hashes:
            extra.append(dict(path=name, type="circuit_text"))      # a circuit reveals its key classically (r = 11)
        toks = TOKEN_RE.findall(text) + TOKEN_RE.findall(os.path.basename(fp))
        if set(toks) & old_ids:
            extra.append(dict(path=name, type="old_id_token"))
        if any(s in text for s in forb):
            extra.append(dict(path=name, type="sealed_value"))
        if set(HEX64_RE.findall(text)) & digests:
            extra.append(dict(path=name, type="sealed_digest"))
        if fresh_roles:
            first = []
            for t in toks:
                if t in fresh_roles and t not in first:
                    first.append(t)
            for r in set(fresh_roles.values()):
                seq = [t for t in first if fresh_roles[t] == r]
                if len(seq) >= 2 and seq != sorted(seq):
                    extra.append(dict(path=name, type="unsorted_ids", role=r))
    by_type = dict(res["by_type"])
    for x in extra:
        by_type["extra:" + x["type"]] = by_type.get("extra:" + x["type"], 0) + 1
    return dict(n_files_scanned=res["n_files_scanned"], n_findings=res["n_findings"], by_type=by_type,
                files_flagged=sorted({x["path"] for x in res["findings"]} | {x["path"] for x in extra}),
                findings=res["findings"], extra_failures=extra, leakscan_sha256=ls_sha,
                n_sealed_maps=len(sealed_paths), n_ids_in_sealed=res["n_ids_in_sealed"], n_keyed=res["n_keyed"],
                n_extra_files=n)


def public_summary(res):
    """Counts only (safe to publish)."""
    return dict(format="r6-hw-reblind-public-scan/1", leakscan_sha256=res["leakscan_sha256"],
                n_files_scanned=res["n_files_scanned"], n_findings=res["n_findings"],
                n_extra_failures=len(res["extra_failures"]), n_sealed_maps=res["n_sealed_maps"],
                n_ids_in_sealed=res["n_ids_in_sealed"],
                checks=["leakscan (pinned) over the union of the fresh and the old referee maps",
                        "sealed per-ID values", "sealed-file and unsalted sealed-map digests", "registered-ID tokens",
                        "sorted first appearance of fresh IDs per role"])


def main(argv=None):
    ap = argparse.ArgumentParser(description="leak scan of re-blinded public files (prints counts and types only)")
    ap.add_argument("--public-dir", default=None)
    ap.add_argument("--sealed-run-dir", default=None)
    ap.add_argument("--old-sealed", action="append", default=None)
    ap.add_argument("--scan-paths", nargs="*", default=[])
    ap.add_argument("--sealed", action="append", default=[])
    ap.add_argument("--config", default=os.path.join(HERE, "reblind_config.json"))
    ap.add_argument("--r6-dir", default=R6_DEFAULT)
    ap.add_argument("--json", default=None)
    a = ap.parse_args(argv)
    with open(a.config) as fh:
        cfg = json.load(fh)
    old = a.old_sealed if a.old_sealed is not None else [os.path.join(a.r6_dir, cfg["source_sealed_map"]["file"])]
    new = os.path.join(a.sealed_run_dir, "referee", "sealed_map.json") if a.sealed_run_dir else None
    if a.public_dir is None and not a.scan_paths:
        ap.error("give --public-dir or --scan-paths")
    res = run_scan(a.public_dir, new, old + list(a.sealed), cfg=cfg, r6_dir=a.r6_dir, sealed_run_dir=a.sealed_run_dir,
                   extra_paths=a.scan_paths)
    out = public_summary(res)
    out.update(by_type=res["by_type"], files_flagged=res["files_flagged"])
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))
    return 1 if (res["n_findings"] or res["extra_failures"]) else 0


if __name__ == "__main__":
    sys.exit(main())
