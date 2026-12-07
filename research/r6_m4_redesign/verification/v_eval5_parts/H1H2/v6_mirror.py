"""v6_mirror.py -- build a scratch MIRROR of research/r6_m4_redesign for mutation tests: real directories, one symlink per
file to the original (no file content is copied, so no sealed map is duplicated; __pycache__ / .pyc are skipped).
A mutation test replaces ONE symlink by a mutated real copy and restores the symlink afterwards.  The repository itself
is never written.  Layout: $VSCR/mirror/research/r6_m4_redesign (so the chain's repo root is $VSCR/mirror).
"""
from __future__ import annotations

import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402

MIRROR_ROOT = os.path.join(V.SCR, "mirror")
MR6 = os.path.join(MIRROR_ROOT, "research", "r6_m4_redesign")


def build():
    if os.path.exists(MIRROR_ROOT):
        shutil.rmtree(MIRROR_ROOT)
    n_dir, n_link = 0, 0
    skip = os.path.join(V.R6, "verification", "v_eval5_parts")
    for dp, dn, fs in os.walk(V.R6, followlinks=False):
        dn[:] = [d for d in dn if d != "__pycache__" and not os.path.join(dp, d).startswith(skip)]
        rel = os.path.relpath(dp, V.R6)
        md = os.path.join(MR6, rel)
        os.makedirs(md, exist_ok=True)
        n_dir += 1
        for f in fs:
            if f.endswith((".pyc", ".pyo")):
                continue
            src = os.path.join(dp, f)
            os.symlink(src, os.path.join(md, f))
            n_link += 1
    return n_dir, n_link


if __name__ == "__main__":
    nd, nl = build()
    print(json.dumps(dict(mirror=MR6, n_dirs=nd, n_file_symlinks=nl), indent=1))
