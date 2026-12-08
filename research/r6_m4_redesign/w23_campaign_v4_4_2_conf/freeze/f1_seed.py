"""f1_seed.py -- v4.4 freeze step 1: draw a FRESH Job B PUB-order seed (OS CSPRNG) and compute its public commitment.
The seed goes ONLY into a sealed file outside the repository (mode 0600 in a 0700 directory, never overwritten); the repository
receives the commitment, never the seed.
Run: PYTHONDONTWRITEBYTECODE=1 <repo>/.venv/bin/python -I -B f1_seed.py [--sealed-dir DIR] [--dry-run]
  --dry-run   draw into a temporary directory that is removed afterwards and write freeze/out/f1_seed_commitment_DRYRUN.json
Output: freeze/out/f1_seed_commitment.json (commitment, ids digest, sealed file name; no seed)."""
import argparse
import json
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sealed-dir", default=os.path.join(os.path.expanduser("~"), "r6_sealed_campaign_v4_4_2_conf", "referee_sealed"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    D = F.load_json(F.DRAFT)
    PO = F.load_pinned_module(D, D["job_b_pub_order"]["module_file"], "pub_order_freeze")
    job = D["job_b_pub_order"]["job"]
    ids = [p["id"] for j in D["jobs"] if j["name"] == job for p in j["pubs"]]
    if PO.ids_digest(ids) != D["job_b_pub_order"]["registered_ids_sha256"]:
        raise SystemExit("REFUSED: the registered Job B ID list digest differs from the registration")
    sealed_dir = tempfile.mkdtemp(prefix="r6_seed_dry_") if a.dry_run else os.path.abspath(a.sealed_dir)
    repo = os.path.abspath(os.path.join(F.R6, "..", ".."))
    if os.path.abspath(sealed_dir).startswith(repo + os.sep):
        raise SystemExit("REFUSED: the sealed seed directory must lie OUTSIDE the repository")
    path = os.path.join(sealed_dir, "pub_order_seed_v4_4_2.json")
    try:
        if os.path.exists(path):
            raise SystemExit(f"REFUSED: {path} exists (a seed is never overwritten)")
        os.makedirs(sealed_dir, mode=0o700, exist_ok=True)
        os.chmod(sealed_dir, 0o700)
        seed = PO.new_seed()
        com = PO.commitment(seed, ids)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            json.dump({"format": "r6-campaign-v4.4-pub-order-seal/1", "note": "REFEREE ONLY", "job": job, "seed": seed,
                       "commitment_sha256": com, "registered_ids_sha256": PO.ids_digest(ids)}, fh)
        # read back: the seed opens the commitment
        back = json.load(open(path))
        if PO.commitment(back["seed"], ids) != com:
            raise SystemExit("REFUSED: read-back of the sealed seed does not open the commitment")
        os.makedirs(F.OUT, exist_ok=True)
        out = {"format": "r6-campaign-v4.4-f1-seed-commitment/1", "dry_run": bool(a.dry_run), "job": job, "commitment_sha256": com,
               "registered_ids_sha256": PO.ids_digest(ids), "sealed_file_name": os.path.basename(path),
               "sealed_location": "<temporary, removed>" if a.dry_run else "outside the repository (referee only; mode 0600 in 0700)"}
        F.dump_json(out, os.path.join(F.OUT, "f1_seed_commitment_DRYRUN.json" if a.dry_run else "f1_seed_commitment.json"))
        print("commitment", com)
    finally:
        if a.dry_run:
            shutil.rmtree(sealed_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
