"""f1_seed.py -- w17 / PART freeze: draw a FRESH Job B PUB-order seed for campaign v4.3.2
into a sealed file OUTSIDE the repository; only its commitment goes into the registration.

Idempotent: if the sealed file exists it is only verified (never redrawn once committed).
Run: PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B f1_seed.py
"""
import importlib.util
import json
import os
import stat
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402


def load_po(sha: str):
    path = F.ab(F.PO_REL)
    raw = open(path, "rb").read()
    if F.sha256_bytes(raw) != sha:
        raise SystemExit("pub_order_v41.py differs from the DRAFT pin")
    spec = importlib.util.spec_from_file_location("pub_order_v41_w17freeze", path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def main():
    raw = open(F.ab(F.DRAFT_REL), "rb").read()
    if F.sha256_bytes(raw) != F.DRAFT_SHA:
        raise SystemExit("DRAFT sha256 mismatch")
    d = json.loads(raw)
    po_blk = d["job_b_pub_order"]
    assert po_blk["module_file"] == F.PO_REL and d["pins"][F.PO_REL] == po_blk["module_sha256"]
    PO = load_po(po_blk["module_sha256"])
    reg = [p["id"] for j in d["jobs"] if j["name"] == po_blk["job"] for p in j["pubs"]]
    ids_sha = PO.ids_digest(reg)
    assert ids_sha == po_blk["registered_ids_sha256"], "Job B ID list differs from registered digest"

    if F.SEALED_ROOT.startswith(F.REPO + os.sep) or F.SEALED_ROOT.startswith(F.R6):
        raise SystemExit("sealed root must be outside the repository")
    os.makedirs(F.SEALED_ROOT, mode=0o700, exist_ok=True)
    for dd in (F.SEALED_TOP, F.SEALED_ROOT):
        os.chmod(dd, 0o700)

    status = "verified-existing"
    if not os.path.exists(F.SEED_FILE):
        seed = PO.new_seed()
        com = PO.commitment(seed, reg)
        rec = dict(
            format="r6-campaign-v4.3.2-pub-order-seal/1",
            block="pub_order",
            pub_order=dict(seed=seed, commitment_sha256=com),
            job=po_blk["job"],
            registered_ids_sha256=ids_sha,
            domain=PO.DOMAIN.decode(),
            module_sha256=po_blk["module_sha256"],
            created=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            note=(
                "REFEREE ONLY. Canonical campaign v4.3.2 registration (w17 PART freeze, Decision H-D8b). "
                "A hardware run uses a re-blinded instance whose own seed (PSI seal) replaces this one; "
                "this file is never copied into the repository."
            ),
        )
        fd = os.open(F.SEED_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, indent=1)
            fh.write("\n")
        os.chmod(F.SEED_FILE, 0o600)
        status = "drawn"
        del seed

    rec = F.loadj(F.SEED_FILE)
    po = rec["pub_order"]
    ok = PO.commitment(po["seed"], reg) == po["commitment_sha256"] and rec["registered_ids_sha256"] == ids_sha
    mode = stat.S_IMODE(os.stat(F.SEED_FILE).st_mode)
    dmodes = {
        F.SEALED_TOP.replace(os.path.expanduser("~"), "~"): oct(stat.S_IMODE(os.stat(F.SEALED_TOP).st_mode)),
        F.SEALED_ROOT.replace(os.path.expanduser("~"), "~"): oct(stat.S_IMODE(os.stat(F.SEALED_ROOT).st_mode)),
    }
    out = dict(
        status=status,
        commitment_sha256=po["commitment_sha256"],
        registered_ids_sha256=ids_sha,
        n_job_b_ids=len(reg),
        opens_commitment=bool(ok),
        differs_from_v41_commitment=po["commitment_sha256"] != F.V41_COMMITMENT,
        differs_from_v42_commitment=po["commitment_sha256"] != F.V42_COMMITMENT,
        differs_from_v43_commitment=po["commitment_sha256"] != F.V43_COMMITMENT,
        differs_from_v431_commitment=po["commitment_sha256"] != F.V431_COMMITMENT,
        differs_from_draft_commitment=po["commitment_sha256"] != po_blk["commitment_sha256"],
        sealed_file_location=F.SEED_FILE_SHOWN,
        outside_repository=not F.SEED_FILE.startswith(F.REPO + os.sep),
        file_mode=oct(mode),
        dir_modes=dmodes,
        module_file=F.PO_REL,
        module_sha256=po_blk["module_sha256"],
        domain=PO.DOMAIN.decode(),
        note="the seed and the derived order are never written outside the sealed file",
    )
    del po, rec
    assert ok and mode == 0o600 and all(v == "0o700" for v in dmodes.values())
    assert (
        out["differs_from_v41_commitment"]
        and out["differs_from_v42_commitment"]
        and out["differs_from_v43_commitment"]
        and out["differs_from_v431_commitment"]
        and out["differs_from_draft_commitment"]
    )
    os.makedirs(F.OUT, exist_ok=True)
    F.dumpj(out, os.path.join(F.OUT, "f1_seed_commitment.json"))
    print(json.dumps({
        k: out[k] for k in (
            "status", "commitment_sha256", "opens_commitment", "file_mode",
            "outside_repository", "differs_from_v41_commitment",
            "differs_from_v42_commitment", "differs_from_v43_commitment", "differs_from_v431_commitment",
        )
    }))


if __name__ == "__main__":
    main()
