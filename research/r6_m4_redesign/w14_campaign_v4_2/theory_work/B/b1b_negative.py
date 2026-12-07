"""b1b_negative.py -- negative control for b1_dup_block.py: a 'repair' variant (keep the first of each duplicate group,
re-assign the others to the smallest unused keys) creates new certifications.  The same pointwise checks must find
violations of L1 (only blocks), showing the checks are not vacuous.  n = 5, exhaustive.
Usage: python -I -B b1b_negative.py OUT.json
"""
import itertools
import json
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402


def repair(c, n):
    out = list(c)
    used = set()
    seen = set()
    for i, k in enumerate(c):
        if k and k in seen:
            out[i] = -1
        elif k:
            seen.add(k)
    used = {k for k in out if k > 0}
    free = [k for k in range(1, n + 1) if k not in used]
    for i, k in enumerate(out):
        if k == -1:
            out[i] = free.pop(0)
    return out


n = 5
S = list(itertools.permutations(range(1, n + 1)))
viol_L1 = 0
viol_new_false = 0
pairs = 0
for c in itertools.product(range(n + 1), repeat=n):
    cp = repair(c, n)
    if any(not (x == 0 or x == y) for x, y in zip(cp, c)):
        viol_L1 += 1
    for s in S:
        pairs += 1
        for t in range(n):
            if cp[t] and cp[t] != s[t] and not (c[t] and c[t] != s[t]):
                viol_new_false += 1
                break
res = dict(n=n, variant="repair (re-assign duplicates)", C_with_changed_values=viol_L1,
           pairs_with_new_false_certification=viol_new_false, pairs=pairs,
           detected=(viol_L1 > 0 and viol_new_false > 0))
json.dump(res, open(sys.argv[1] if len(sys.argv) > 1 else "out/b1b_negative.json", "w"), indent=1)
print(res)
