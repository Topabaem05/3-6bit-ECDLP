"""V-F1b / RE-GEO: key-aligned permutation test on the 19- and 22-bit ibm_fez runs with the EXACT ideal law.

Ideal two-register law (point register r = (j + d k) mod n, j, k uniform on [0, M), inverse QFT_M on both):
  M^2 P_d(u, v) = sum_{Delta in L_d, |Dj|,|Dk| < M} (M-|Dj|)(M-|Dk|)/M^2 * cos(2 pi (Dj u + Dk v)/M),
  L_d = {(Dj, Dk): Dj + d Dk = 0 mod n}.  (n > 2M here, so at most one Dj per Dk.)
Statistic S_d = mean_t M^2 P_d(u_t, v_t); permutation null shuffles v against u (exact level for a fixed statistic).

usage: python -I v4_geo_large.py <external_repo_dir> <out.json> [n_perm=5000] [n_other=100]
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import vgeo_lib as L  # noqa: E402


def lattice_weights(n, d, M):
    dk = np.arange(-(M - 1), M)
    dj0 = (-d * dk) % n
    out_dk, out_dj = [], []
    for cand in (dj0, dj0 - n):
        ok = np.abs(cand) < M
        out_dk.append(dk[ok])
        out_dj.append(cand[ok])
    dk = np.concatenate(out_dk)
    dj = np.concatenate(out_dj)
    w = (M - np.abs(dj)) * (M - np.abs(dk)) / float(M) ** 2
    return dj, dk, w


def kernel_table(n, d, M, Uu, Vv, chunk=128):
    """K[iu, iv] = M^2 P_d(Uu[iu], Vv[iv]) via one length-M FFT per distinct u."""
    dj, dk, w = lattice_weights(n, d, M)
    # group by dk (unique per dk because n > 2M)
    assert len(np.unique(dk)) == len(dk)
    K = np.empty((len(Uu), len(Vv)), dtype=np.float32)
    for s in range(0, len(Uu), chunk):
        uu = Uu[s:s + chunk]
        C = np.zeros((len(uu), M), dtype=np.complex128)
        ph = np.exp(2j * np.pi * np.outer(uu, dj) / M) * w[None, :]       # (chunk, nvec)
        for grp in (dk >= 0, dk < 0):         # within each group dk % M is distinct (dk in (-M, M))
            C[:, dk[grp] % M] += ph[:, grp]
        row = np.fft.ifft(C, axis=1) * M      # sum_dk c(dk) e^{+2 pi i dk v / M}
        K[s:s + chunk] = row.real[:, Vv].astype(np.float32)
    return K, len(w)


def run_test(u, v, n, d, M, n_perm, rng):
    Uu, iu = np.unique(u, return_inverse=True)
    Vv, iv = np.unique(v, return_inverse=True)
    K, nvec = kernel_table(n, d, M, Uu, Vv)
    obs = float(K[iu, iv].mean(dtype=np.float64))
    null = np.empty(n_perm)
    for i in range(n_perm):
        null[i] = K[iu, iv[rng.permutation(len(iv))]].mean(dtype=np.float64)
    p = (1 + int(np.sum(null >= obs))) / (1 + n_perm)
    return {"S": obs, "null_mean": float(null.mean()), "null_sd": float(null.std()), "p": p, "n_perm": n_perm,
            "z": (obs - float(null.mean())) / float(null.std()), "n_lattice_vectors": nvec}


def bitrev(x, nb):
    x = np.asarray(x, dtype=np.int64)
    out = np.zeros_like(x)
    for i in range(nb):
        out |= ((x >> i) & 1) << (nb - 1 - i)
    return out


def main(repo, out, n_perm=5000, n_other=100):
    t0 = time.time()
    res = os.path.join(repo, "results")
    ch = L.read_challenges(os.path.join(repo, "code_text/src/challenges.py.txt"))
    rng = np.random.default_rng(31337)
    O = {"n_perm": n_perm}
    # ---- self-test of the closed form against brute force on a small instance
    n_s, d_s, t_s = 37, 11, 4
    M_s = 1 << t_s
    brute = L.exact_law_uvr(n_s, d_s, t_s).sum(axis=2) * M_s ** 2
    Kt, _ = kernel_table(n_s, d_s, M_s, np.arange(M_s), np.arange(M_s))
    O["selftest_closed_form_vs_fft_maxabs"] = float(np.abs(Kt - brute).max())
    O["selftest_sum_P"] = float(Kt.sum() / M_s ** 2)
    for lab, f, bits, t in [("19bit_t12", "_ibm_19bit_t12_counts.json", 19, 12), ("19bit_t14", "_ibm_19bit_t14_counts.json", 19, 14),
                            ("22bit_t12", "_ibm_22bit_t12_counts.json", 22, 12)]:
        blob = json.load(open(os.path.join(res, f)))
        c = ch[bits]
        n, d = c["n"], c["d"]
        M = 1 << t
        m1 = (n - 1).bit_length() + 1
        lens = sorted({len(k) for k in blob["counts"]})
        u, v, r = L.parse_full(blob["counts"], t, m1)
        entry = {"n": n, "d": d, "t": t, "bitstring_lengths": lens, "expected_len": 2 * t + m1, "N": int(len(u)),
                 "meta_expected_d": blob.get("meta", {}).get("expected_d"), "meta_shots": blob.get("meta", {}).get("shots")}
        entry["true_key"] = run_test(u, v, n, d, M, n_perm, rng)
        entry["true_key_bitreversed_registers"] = run_test(bitrev(u, t), bitrev(v, t), n, d, M, min(n_perm, 2000), rng)
        # ideal-law power check (22/19 t=12 only: sample from the exact law on the full grid)
        if t == 12:
            Kfull, _ = kernel_table(n, d, M, np.arange(M), np.arange(M))
            Pfull = np.clip(Kfull.astype(np.float64), 0, None).ravel()
            Pfull /= Pfull.sum()
            cells = rng.choice(M * M, size=len(u), p=Pfull)
            uu, vv = cells // M, cells % M
            entry["selftest_ideal_sample_S"] = float(Kfull[uu, vv].mean(dtype=np.float64))
            uu, vv = rng.integers(0, M, len(u)), rng.integers(0, M, len(u))
            entry["selftest_uniform_sample_S"] = float(Kfull[uu, vv].mean(dtype=np.float64))
            entry["ideal_E_S"] = float((Pfull * Kfull.ravel()).sum())
        # rank among random other keys (same statistic, no permutation)
        others = rng.integers(1, n, n_other)
        Uu, iu = np.unique(u, return_inverse=True)
        Vv, iv = np.unique(v, return_inverse=True)
        So = []
        for dd in others:
            if dd == d:
                continue
            K, _ = kernel_table(n, int(dd), M, Uu, Vv)
            So.append(float(K[iu, iv].mean(dtype=np.float64)))
        So = np.array(So)
        entry["other_keys"] = {"count": int(len(So)), "rank_of_true_from_top": int(1 + np.sum(So > entry["true_key"]["S"])),
                               "mean": float(So.mean()), "sd": float(So.std())}
        O[lab] = entry
        print(lab, json.dumps(entry, default=str)[:900], flush=True)
    O["elapsed_sec"] = time.time() - t0
    json.dump(O, open(out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("selftest", O["selftest_closed_form_vs_fft_maxabs"], O["selftest_sum_P"], "elapsed", O["elapsed_sec"])


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]) if len(a) > 3 else 5000, int(a[4]) if len(a) > 4 else 100)
