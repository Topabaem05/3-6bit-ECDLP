"""f1_seed.py -- draw the Job B PUB-order seed of campaign v4.1 into a sealed directory OUTSIDE the repository.

Protocol fragment, freeze_instructions[0]: "draw a NEW Job B order seed (pub_order_v41.new_seed) into the real sealed
map outside the repository; write its commitment into job_b_pub_order.commitment_sha256 (the draft commitment must not
be used)".  The ID -> key sealed map (w8_hdirect/referee_sealed/sealed_manifest.json) is read-only for this part, so
the seed goes into its own sealed file (block "pub_order": {seed, commitment_sha256}) that the referee passes to
referee_v41 as sealed_order.

  sealed file : ~/r6_sealed_campaign_v4_1/referee_sealed/pub_order_seed_v4_1.json (dir 0700, file 0600, O_EXCL)
  public      : freeze/out/f1_seed_commitment.json (commitment, ID-list digest, location; NEVER the seed or the order)
Idempotent: if the sealed file exists, it is only verified (the seed is never redrawn after the registration pins its
commitment).  Nothing here prints or writes the seed or the derived order.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B f1_seed.py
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

PO_REL = "w13_campaign_v4_1/protocol/pub_order_v41.py"


def load_po(frag):
    sha = frag["new_blocks"]["job_b_pub_order"]["module_sha256"]
    path = F.ab(PO_REL)
    with open(path, "rb") as fh:
        raw = fh.read()
    if F.sha256_bytes(raw) != sha:
        raise SystemExit("pub_order_v41.py differs from the fragment pin")
    spec = importlib.util.spec_from_file_location("pub_order_v41_freeze", path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def main():
    base_raw = open(F.ab(F.BASE_REL), "rb").read()
    assert F.sha256_bytes(base_raw) == F.BASE_SHA, "base registration changed"
    frag_raw = open(F.ab(F.FRAG_REL), "rb").read()
    assert F.sha256_bytes(frag_raw) == F.FRAG_SHA, "protocol fragment changed"
    base, frag = json.loads(base_raw), json.loads(frag_raw)
    PO = load_po(frag)
    jb = frag["new_blocks"]["job_b_pub_order"]["job"]
    reg = [p["id"] for j in base["jobs"] if j["name"] == jb for p in j["pubs"]]
    ids_sha = PO.ids_digest(reg)
    assert ids_sha == frag["new_blocks"]["job_b_pub_order"]["registered_ids_sha256"], "Job B ID list differs"
    if not F.REPO or F.SEALED_ROOT.startswith(F.REPO + os.sep):
        raise SystemExit("sealed root must be outside the repository")
    os.makedirs(F.SEALED_ROOT, mode=0o700, exist_ok=True)
    for d in (F.SEALED_ROOT, os.path.dirname(F.SEALED_ROOT)):
        os.chmod(d, 0o700)
    status = "verified-existing"
    if not os.path.exists(F.SEED_FILE):
        seed = PO.new_seed()
        com = PO.commitment(seed, reg)
        rec = dict(format="r6-campaign-v4.1-pub-order-seal/1", block="pub_order",
                   pub_order=dict(seed=seed, commitment_sha256=com),
                   job=jb, registered_ids_sha256=ids_sha, domain=PO.DOMAIN.decode(),
                   created=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                   note=("REFEREE ONLY.  Release the seed (or the derived order) to the operator only after the Job A "
                         "gate says RUN_B and before Job B is submitted.  Never copy into the repository.  If this file "
                         "is lost, Job B cannot be validated (INVALID, no conclusion): re-freeze before any data."))
        fd = os.open(F.SEED_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            json.dump(rec, fh, indent=1)
            fh.write("\n")
        status = "drawn"
        del seed
    rec = F.loadj(F.SEED_FILE)
    po = rec["pub_order"]
    ok = (PO.commitment(po["seed"], reg) == po["commitment_sha256"] and rec["registered_ids_sha256"] == ids_sha)
    mode = stat.S_IMODE(os.stat(F.SEED_FILE).st_mode)
    dmode = stat.S_IMODE(os.stat(F.SEALED_ROOT).st_mode)
    draft = frag["new_blocks"]["job_b_pub_order"]["commitment_sha256"]
    out = dict(status=status, commitment_sha256=po["commitment_sha256"], registered_ids_sha256=ids_sha,
               opens_commitment=bool(ok), differs_from_draft_commitment=po["commitment_sha256"] != draft,
               sealed_file_location=F.SEED_FILE.replace(os.path.expanduser("~"), "~"),
               outside_repository=not F.SEED_FILE.startswith(F.REPO + os.sep),
               file_mode=oct(mode), dir_mode=oct(dmode), module_sha256=frag["new_blocks"]["job_b_pub_order"]["module_sha256"],
               note="the seed and the derived order are never written outside the sealed file")
    assert ok and mode == 0o600 and dmode == 0o700 and out["differs_from_draft_commitment"]
    F.dumpj(out, os.path.join(F.OUT, "f1_seed_commitment.json"))
    print(json.dumps({k: out[k] for k in ("status", "commitment_sha256", "opens_commitment", "file_mode",
                                           "outside_repository")}))


if __name__ == "__main__":
    main()
