#!/usr/bin/env python3
"""s1_targets.py - write out/targets.txt: one line "k{k} pi(0) ... pi(10)" per constant [k]G (lexicographic labels)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import kG, pi_used  # noqa
with open(os.path.join(HERE, "out/targets.txt"), "w") as fh:
    for k in range(1, 11):
        fh.write(f"k{k} " + " ".join(map(str, pi_used(kG(k)))) + "\n")
print(open(os.path.join(HERE, "out/targets.txt")).read())
