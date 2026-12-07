"""f1_seed.py -- w14 / PART freeze: draw a FRESH Job B PUB-order seed for campaign v4.2 into a sealed file OUTSIDE the
repository; only its commitment goes into the registration.

The registered Job B ID list of v4.2 is the canonical (v4.1) list, unchanged by the DRAFT.  The seed is drawn with the
pinned w13_campaign_v4_1/protocol/pub_order_v41.py (new_seed = OS CSPRNG; commitment = sha256(DOMAIN|commit|
sha256(json IDs)|seed)), the module the v4.2 registration pins for job_b_pub_order.  The v4.1 seed and commitment
(77e48611...) are NOT reused.  A hardware run never uses this seed: the user's re-blinding (reblind_derivation) replaces
the Job B IDs and draws its own seed and commitment into the instance's PSI seal; this seed only fixes the canonical
registration's order commitment.

  sealed file : ~/r6_sealed_campaign_v4_2/referee_sealed/pub_order_seed_v4_2.json (O_EXCL, file 0600, dirs 0700)
  public      : freeze/out/f1_seed_commitment.json (commitment, ID-list digest, location, modes; NEVER the seed/order)
Idempotent: if the sealed file exists it is only verified (the seed is never redrawn once the registration pins its
commitment).  Nothing here prints or writes the seed or the derived order outside the sealed file.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B f1_seed.py
"""
import json
import os
import stat
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402

V41_COMMITMENT = "77e48611c073d538fafb82ed8217d9d606964ce7f025aace663d339407e92972"


def load_po(sha):
    path = F.ab(F.PO_REL)
    with open(path, "rb") as fh:
        raw = fh.read()
    if F.sha256_bytes(raw) != sha:
        raise SystemExit("pub_order_v41.py differs from the DRAFT pin")
    import importlib.util
    spec = importlib.util.spec_from_file_location("pub_order_v41_w14freeze", path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def main():
    raw = open(F.ab(F.DRAFT_REL), "rb").read()
    if F.sha256_bytes(raw) != F.DRAFT_SHA:
        raise SystemExit("the DRAFT differs from 4c30b57e...: rebuild the freeze inputs first")
    d = json.loads(raw)
    po_blk = d["job_b_pub_order"]
    assert po_blk["module_file"] == F.PO_REL and d["pins"][F.PO_REL] == po_blk["module_sha256"]
    PO = load_po(po_blk["module_sha256"])
    reg = [p["id"] for j in d["jobs"] if j["name"] == po_blk["job"] for p in j["pubs"]]
    ids_sha = PO.ids_digest(reg)
    assert ids_sha == po_blk["registered_ids_sha256"], "Job B ID list differs from the registered digest"
    if F.SEALED_ROOT.startswith(F.REPO + os.sep) or F.SEALED_ROOT.startswith(F.R6):
        raise SystemExit("sealed root must be outside the repository")
    os.makedirs(F.SEALED_ROOT, mode=0o700, exist_ok=True)
    for dd in (F.SEALED_TOP, F.SEALED_ROOT):
        os.chmod(dd, 0o700)
    status = "verified-existing"
    if not os.path.exists(F.SEED_FILE):
        seed = PO.new_seed()
        com = PO.commitment(seed, reg)
        rec = dict(format="r6-campaign-v4.2-pub-order-seal/1", block="pub_order",
                   pub_order=dict(seed=seed, commitment_sha256=com),
                   job=po_blk["job"], registered_ids_sha256=ids_sha, domain=PO.DOMAIN.decode(),
                   module_sha256=po_blk["module_sha256"], created=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                   note=("REFEREE ONLY.  Canonical campaign v4.2 registration (w14 PART freeze).  A hardware run uses a "
                         "re-blinded instance whose own seed (PSI seal) replaces this one; this file is never copied "
                         "into the repository.  If it is lost, the canonical registration's Job B order cannot be "
                         "validated (INVALID, no conclusion): re-freeze before any data."))
        fd = os.open(F.SEED_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            json.dump(rec, fh, indent=1)
            fh.write("\n")
        os.chmod(F.SEED_FILE, 0o600)
        status = "drawn"
        del seed
    rec = F.loadj(F.SEED_FILE)
    po = rec["pub_order"]
    ok = (PO.commitment(po["seed"], reg) == po["commitment_sha256"] and rec["registered_ids_sha256"] == ids_sha)
    mode = stat.S_IMODE(os.stat(F.SEED_FILE).st_mode)
    dmodes = {F.SEALED_TOP.replace(os.path.expanduser("~"), "~"): oct(stat.S_IMODE(os.stat(F.SEALED_TOP).st_mode)),
              F.SEALED_ROOT.replace(os.path.expanduser("~"), "~"): oct(stat.S_IMODE(os.stat(F.SEALED_ROOT).st_mode))}
    out = dict(status=status, commitment_sha256=po["commitment_sha256"], registered_ids_sha256=ids_sha,
               n_job_b_ids=len(reg), opens_commitment=bool(ok),
               differs_from_v41_commitment=po["commitment_sha256"] != V41_COMMITMENT,
               differs_from_draft_commitment=po["commitment_sha256"] != po_blk["commitment_sha256"],
               sealed_file_location=F.SEED_FILE_SHOWN,
               outside_repository=not F.SEED_FILE.startswith(F.REPO + os.sep),
               file_mode=oct(mode), dir_modes=dmodes, module_file=F.PO_REL, module_sha256=po_blk["module_sha256"],
               domain=PO.DOMAIN.decode(),
               note="the seed and the derived order are never written outside the sealed file")
    del po, rec
    assert ok and mode == 0o600 and all(v == "0o700" for v in dmodes.values())
    assert out["differs_from_v41_commitment"] and out["differs_from_draft_commitment"]
    F.dumpj(out, os.path.join(F.OUT, "f1_seed_commitment.json"))
    print(json.dumps({k: out[k] for k in ("status", "commitment_sha256", "opens_commitment", "file_mode", "dir_modes",
                                           "outside_repository", "differs_from_v41_commitment")}))


if __name__ == "__main__":
    main()
