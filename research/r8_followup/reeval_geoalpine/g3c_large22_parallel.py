"""G3c - the 22-bit part of g3b split into parallel chunks (same statistic as g3b).

Usage:
  python -I g3c_large22_parallel.py chunk <external_repo_dir> <out_part_json> <chunk_id> <n_perm> <n_other>
  python -I g3c_large22_parallel.py combine <out_json> <part1.json> [<part2.json> ...]

Each chunk uses its own seed (20261207 + 100 * chunk_id) for the permutations of v and for
the random other keys; combine pools the permutation replicas and other-key scores.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_lib as L  # noqa: E402
from g3b_large_keyaligned import Scorer  # noqa: E402

LAB, REL, N_ORD, D, T, PTW = "P0-IBM-22bit-t12", "results/_ibm_22bit_t12_counts.json", 2098699, 1999171, 12, 23


def chunk(repo, out, cid, n_perm, n_other):
    _, counts = L.load_counts(os.path.join(repo, REL))
    u, v, _ = L.expand_shots(counts, T, PTW)
    sc = Scorer(u, N_ORD, T)
    obs = sc.score(v, D)
    rng = np.random.default_rng(20261207 + 100 * cid)
    null = [sc.score(v[rng.permutation(len(v))], D) for _ in range(n_perm)]
    others = rng.choice(np.arange(1, N_ORD), size=n_other, replace=False)
    others = [int(k) for k in others if k != D]
    so = [sc.score(v, k) for k in others]
    json.dump({"chunk": cid, "S_true": obs, "null": null, "other_keys": others, "other_scores": so,
               "N": int(len(u)), "window_c": int(len(sc.offs)), "mean_j_window_mass": float(sc.A.sum(1).mean())},
              open(out, "w"), indent=1)
    print("chunk", cid, "S_true", obs, "n_null", len(null), flush=True)


def combine(out, parts):
    P = [json.load(open(p)) for p in parts]
    obs = P[0]["S_true"]
    assert all(abs(p["S_true"] - obs) < 1e-12 for p in P)
    null = np.concatenate([p["null"] for p in P])
    so = np.concatenate([p["other_scores"] for p in P])
    res = {LAB: dict(N=P[0]["N"], n=N_ORD, d=D, t=T, window_c=P[0]["window_c"], S_true=obs,
                     null_mean=float(null.mean()), null_sd=float(null.std()), n_perm=int(len(null)),
                     p_perm=(1 + int((null >= obs).sum())) / (1 + len(null)),
                     other_keys_mean=float(so.mean()), other_keys_sd=float(so.std()),
                     rank_true_among=f"{1 + int((so > obs).sum())}/{len(so) + 1}",
                     mean_j_window_mass=P[0]["mean_j_window_mass"], parts=parts)}
    json.dump(res, open(out, "w"), indent=1)
    print(res)


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "chunk":
        chunk(a[2], a[3], int(a[4]), int(a[5]), int(a[6]))
    else:
        combine(a[2], a[3:])
