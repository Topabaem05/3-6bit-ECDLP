"""t0_integrity.py -- registration sha256, every pin of campaign_v4_1.json, and a snapshot of the read-only trees.
usage: t0_integrity.py before|after"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as L  # noqa: E402

MODE = sys.argv[1] if len(sys.argv) > 1 else "before"


def snapshot():
    """sha256 of every file under research/r6_m4_redesign except the parallel v_eval4_parts verifiers and caches."""
    rows = {}
    skip = os.path.join(L.R6, "verification", "v_eval4_parts")
    for root, dirs, files in os.walk(L.R6):
        if root.startswith(skip):
            continue
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in files:
            if f.endswith(".pyc"):
                continue
            p = os.path.join(root, f)
            rows[os.path.relpath(p, L.R6)] = L.sha256_file(p)
    return rows


def main():
    raw = open(L.REG_PATH, "rb").read()
    sha = L.sha256_bytes(raw)
    c = json.loads(raw.decode("utf-8"))
    pins = c["pins"]
    bad = [rel for rel, s in pins.items() if L.sha256_file(os.path.join(L.R6, rel)) != s]
    extra = {}
    # block-level module pins
    extra["kf_g.module"] = (c["kf_g"]["module_file"], c["kf_g"]["module_sha256"])
    extra["kf_g.wrapper"] = (c["kf_g"]["wrapper_file"], c["kf_g"]["wrapper_sha256"])
    extra["pub_order.module"] = (c["job_b_pub_order"]["module_file"], c["job_b_pub_order"]["module_sha256"])
    extra["pub_order.operator"] = (c["job_b_pub_order"]["operator_module_file"],
                                   c["job_b_pub_order"]["operator_module_sha256"])
    extra["prejob.module"] = (c["calibration_prejob"]["module_file"], c["calibration_prejob"]["module_sha256"])
    for p in c["calibration_prejob"]["pubs"]:
        extra[f"prejob.{p['id']}"] = (p["circuit"], p["sha256"])
    extra["amendment.fragment"] = (c["amendment"]["fragment"]["file"], c["amendment"]["fragment"]["sha256"])
    extra["base_registration"] = (c["base_registration"]["file"], c["base_registration"]["sha256"])
    extra["theory.document"] = (c["theory"]["document"], c["theory"]["document_sha256"])
    extra["theory.v_proof2"] = (c["theory"]["v_proof2"]["file"], c["theory"]["v_proof2"]["sha256"])
    for fid, d in c["hardware_package"]["fix_files_sha256"].items():
        for rel, s in d.items():
            extra[f"fix{fid}:{rel}"] = (rel, s)
    for rel, s in c["design_screens"].items():
        extra[f"screen:{rel}"] = (rel, s)
    bad_extra = [k for k, (rel, s) in extra.items() if L.sha256_file(os.path.join(L.R6, rel)) != s]
    # hardened audit files listed in the registration must all be pinned
    ha_files = c["hardware_package"]["hardened_audit"]["files"]
    ha_unpinned = [f for f in ha_files if f not in pins]
    # registered Job B ID digest
    import hashlib
    regB = [p["id"] for j in c["jobs"] if j["name"] == "B" for p in j["pubs"]]
    ids_digest = hashlib.sha256(json.dumps(regB, separators=(",", ":")).encode()).hexdigest()
    snap = snapshot()
    out = dict(mode=MODE, registration_sha256=sha, registration_sha256_expected_start=L.REG_SHA_START,
               registration_unchanged=sha == L.REG_SHA_START, n_pins=len(pins), pins_bad=bad,
               n_block_pins=len(extra), block_pins_bad=bad_extra, hardened_audit_files_unpinned=ha_unpinned,
               jobB_registered_ids_sha256=ids_digest,
               jobB_ids_digest_matches=ids_digest == c["job_b_pub_order"]["registered_ids_sha256"],
               snapshot_n_files=len(snap))
    # per-file hashes stay OUTSIDE the repository (some paths carry circuit IDs next to their file sha256)
    L.dumpj(snap, os.path.join(L.SCRATCH, f"t0_snapshot_{MODE}.json"))
    import hashlib
    out["snapshot_digest"] = hashlib.sha256(json.dumps(snap, sort_keys=True).encode()).hexdigest()
    if MODE == "after":
        before = L.loadj(os.path.join(L.SCRATCH, "t0_snapshot_before.json"))
        changed = sorted(k for k in before if k in snap and before[k] != snap[k])
        removed = sorted(k for k in before if k not in snap)
        added = sorted(k for k in snap if k not in before)
        out.update(changed=changed, removed=removed, added=added)
    L.dumpj(out, os.path.join(L.HERE, "out", f"t0_integrity_{MODE}.json"))
    print(json.dumps({k: v for k, v in out.items() if k not in ("added",)}, indent=1)[:3000])
    if MODE == "after":
        print("added files:", len(out["added"]), out["added"][:20])


if __name__ == "__main__":
    main()
