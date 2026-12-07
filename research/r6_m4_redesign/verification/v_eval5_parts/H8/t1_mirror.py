"""t1_mirror.py -- provenance of the scratch mirror of the repository tree (copy, never modified in place except by the
named tamper experiments of t3, which work on separate per-experiment copies).

Every mirrored file is compared with the original (sha256); the registration pins are re-hashed inside the mirror.
Output: out/t1_mirror.json (counts and digests only).
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as L  # noqa: E402


def main():
    m = L.tree_hashes(L.MIRROR_R6)
    diff, missing = [], []
    for rel, sha in m.items():
        p = os.path.join(L.R6, rel)
        if not os.path.exists(p):
            missing.append(rel)
        elif L.sha256_file(p) != sha:
            diff.append(rel)
    c = L.loadj(os.path.join(L.MIRROR_R6, L.REG_REL))
    bad = [k for k, v in c["pins"].items() if L.sha256_file(os.path.join(L.MIRROR_R6, k)) != v]
    out = dict(time=L.now(), mirror=L.MIRROR_R6, n_files=len(m), digest=L.digest_of_map(m),
               files_differing_from_original=len(diff), files_without_original=len(missing),
               registration_sha256=L.sha256_file(os.path.join(L.MIRROR_R6, L.REG_REL)), pins_bad_in_mirror=bad,
               excluded=["verification/", "paper/", "__pycache__", "*.pyc"],
               method="rsync -a of research/r6_m4_redesign into the session scratch; chain R finds its r6 root as the "
                      "nearest ancestor holding w11_campaign_v4/campaign_v4.json and w10_tools/, so the mirrored chain "
                      "runs on the mirrored (identical) files")
    L.dumpj(out, os.path.join(L.OUT, "t1_mirror.json"))
    print(out)


if __name__ == "__main__":
    main()
