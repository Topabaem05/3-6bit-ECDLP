"""f0_snapshot.py -- aggregate digests of the read-only trees (w8-w12, verification, kf_gap, and the other w13 parts).

Run once BEFORE any freeze work (label "before") and once at the end (label "after"); f9_results.py compares them.
Only (n_files, digest) per tree is written: no per-file list (file names under w8_hdirect/qasm carry circuit IDs).
The theory part's directory gets one expected new file from this part (theory/THEOREM_v4_1.md, written by PART freeze
because the theory part's write was stopped); it is excluded from the theory digest so the comparison shows that no
EXISTING file there changed.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B f0_snapshot.py before|after
"""
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402


def main():
    label = sys.argv[1]
    assert label in ("before", "after")
    t0 = time.time()
    snap = F.snapshot(exclude=(F.THEOREM_REL,))
    out = dict(label=label, time=time.strftime("%Y-%m-%dT%H:%M:%S%z"), excluded=[F.THEOREM_REL], trees=snap,
               base_registration_sha256=F.sha256_file(F.ab(F.BASE_REL)),
               fragment_sha256=F.sha256_file(F.ab(F.FRAG_REL)), sec=round(time.time() - t0, 1))
    F.dumpj(out, os.path.join(F.OUT, f"f0_snapshot_{label}.json"))
    print(label, {k: v["n_files"] for k, v in snap.items()}, out["sec"], "s")


if __name__ == "__main__":
    main()
