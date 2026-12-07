"""V-F1b / RE-GEO core: problem reconstruction, circuit constants, exact reproduction of their S1/S2 p-values,
negative-control table, and the success flag under noise.

usage: python -I v2_geo_core.py <external_repo_dir> <out.json> [noise_reps=2000]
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

N_PERM = 3000
S1_SEED = 20260529
S2_SEED = 20260601


def find_datasets(res_dir):
    """Order of hnp_score_matrix.find_datasets (read as text)."""
    out = []
    for lab, f in [("IBM-P1", "shor_4bit_t6_1024shots_hnp_ibm_phase1.json"), ("IBM-R1", "shor_4bit_t6_1024shots_hnp_ibm_rep1.json"),
                   ("IBM-R2", "shor_4bit_t6_1024shots_hnp_ibm_rep2.json"), ("IBM-R3", "shor_4bit_t6_1024shots_hnp_ibm_rep3.json")]:
        out.append((lab, "ibm_kingston", os.path.join(res_dir, f)))
    h2 = []
    for f in os.listdir(res_dir):
        if (f.startswith("shor_4bit_t6_") and "_hnp_h2-1e_" in f) or (f.startswith("shor_azure_4bit_t6_") and "quantinuum.sim.h2-1e_" in f):
            if "h2-1sc" in f or f.startswith("_pending"):
                continue
            shots = int(f.split("shots")[0].split("_")[-1])
            h2.append((shots, os.path.join(res_dir, f)))
    for shots, p in sorted(h2):
        out.append((f"H2-{shots}-{os.path.basename(p)[-14:-5]}", "quantinuum_h2-1e", p))
    return out


def reduced_jk(counts, t, pt_w, n):
    """parse_shots: skip wrong-length strings; j, k reduced mod n; file order."""
    j, k = [], []
    for bs, c in counts.items():
        b = bs.replace(" ", "")
        if len(b) != 2 * t + pt_w:
            continue
        k += [int(b[:t], 2) % n] * c
        j += [int(b[t:2 * t], 2) % n] * c
    return np.array(j, dtype=np.int64), np.array(k, dtype=np.int64)


def s1_test(j, k, n, t, dc, tab, seed=S1_SEED, n_perm=N_PERM):
    """significance_test: rng = default_rng(seed); each iteration rng.permutation(k). Statistic from 7x7 tables."""
    def stat(kk):
        T = np.bincount(j * n + kk, minlength=n * n).astype(float)
        scores = (tab @ T) / len(j)
        return float(L.best_dc_z(scores[None, :], dc)[0])
    obs = stat(k)
    rng = np.random.default_rng(seed)
    null = np.empty(n_perm)
    for i in range(n_perm):
        null[i] = stat(rng.permutation(k))
    p = (1 + int(np.count_nonzero(null <= obs))) / (1 + n_perm)
    return obs, p


def s2_parse(counts, t):
    jf, kf = [], []
    for bs, c in counts.items():
        b = bs.replace(" ", "")
        if len(b) < 2 * t:
            continue
        kf += [int(b[:t], 2)] * c
        jf += [int(b[t:2 * t], 2)] * c
    return np.array(jf, dtype=np.int64), np.array(kf, dtype=np.int64)


def bitrev(x, nb):
    return np.array([int(format(int(v), f"0{nb}b")[::-1], 2) for v in x], dtype=np.int64)


def s2_test(jf, kf, n, M, rev, d_true, seed=S2_SEED, n_perm=N_PERM):
    nb = M.bit_length() - 1
    jj = bitrev(jf, nb) if rev else jf
    kk_all = bitrev(kf, nb) if rev else kf
    sj = L.index_map(jj, n, M)
    sk_all = L.index_map(kk_all, n, M)

    def frac(sk):
        T = np.bincount(sj * n + sk, minlength=n * n).reshape(n, n).astype(float)
        return float(L.s2_dclass_frac_from_table(T, n, d_true))
    obs = frac(sk_all)
    rng = np.random.default_rng(seed)
    null = np.empty(n_perm)
    for i in range(n_perm):
        perm_kf = rng.permutation(kf)          # their code permutes the raw full-width kf
        kk = bitrev(perm_kf, nb) if rev else perm_kf
        null[i] = frac(L.index_map(kk, n, M))
    p = (1 + int(np.count_nonzero(null >= obs))) / (1 + n_perm)
    return obs, p, float(null.mean())


def hnp_success(j, k, n, t, d_true, top_k=10):
    """hnp_recover_with_verification logic: sort d in [0,n) by squared residual score, verify top_k and anti partners."""
    M = 1 << t
    peaks = np.array(sorted({(s * M + n // 2) // n % M for s in range(n)}))
    half = M // 2
    scores = []
    for d in range(n):
        v = (j + d * k) % M
        diff = (v[:, None] - peaks[None, :]) % M
        diff = np.where(diff <= half, diff, diff - M)
        scores.append(float((np.abs(diff).min(axis=1) ** 2).mean()))
    order = sorted(range(n), key=lambda d: scores[d])  # stable, like sorted(..., key=score)
    seen = set()
    for d in order[:top_k]:
        for c in (d, (n - d) % n):
            if c in seen:
                continue
            seen.add(c)
            if c == 0:
                continue
            if c == d_true:          # verify(c): c*G == Q  <=>  c == d (n prime)
                return True, c
    return False, None


def main(repo, out, noise_reps=2000):
    t0 = time.time()
    res_dir = os.path.join(repo, "results")
    R = {"repo": repo}
    # ------------------------------------------------ 1. challenges and constants
    ch = L.read_challenges(os.path.join(repo, "code_text/src/challenges.py.txt"))
    recon = {}
    for bits, ts in [(4, [6, 3]), (6, [8]), (19, [12, 14]), (22, [12])]:
        c = ch[bits]
        ok_dG = L.ec_mul(c["d"], c["G"], c["p"]) == c["Q"]
        ok_nG = L.ec_mul(c["n"], c["G"], c["p"]) is None
        prime = L.is_prime(c["n"])
        consts = {t: L.index_constants(c, t) for t in ts}
        recon[bits] = {**{k: c[k] for k in ("p", "n", "G", "Q", "d")}, "dG_eq_Q": ok_dG, "nG_eq_O": ok_nG, "n_prime": prime,
                       "k_register_constants_index_of_2iQ": {t: v[:8] for t, v in consts.items()},
                       "first_constant_equals_d": all(v[0] == c["d"] for v in consts.values())}
    # enumeration check for m=3 (index_of = position in [O, G, 2G, ...])
    c4 = ch[4]
    elems = [None]
    cur = c4["G"]
    for _ in range(1, c4["n"]):
        elems.append(cur)
        cur = L.ec_add(cur, c4["G"], c4["p"])
    recon[4]["enumeration_index_of_Q"] = elems.index(c4["Q"])
    recon[4]["Q_equals_minus_G"] = (c4["Q"][0] == c4["G"][0] and (c4["Q"][1] + c4["G"][1]) % c4["p"] == 0)
    R["reconstruction"] = recon

    # ------------------------------------------------ 2. S1 exact reproduction
    n, t, pt_w = 7, 6, 3
    sq, nll = L.s1_tables(n, t)
    ds = find_datasets(res_dir)
    runs = []
    for lab, plat, path in ds:
        blob = json.load(open(path))
        j, k = reduced_jk(blob["counts"], blob.get("t", 6), pt_w, n)
        d_true = blob.get("expected_d", n - 1)
        runs.append({"label": lab, "platform": plat, "path": os.path.basename(path), "j": j, "k": k, "d_true": d_true,
                     "counts": blob["counts"], "t": blob.get("t", 6)})
    s1 = {}
    for r in runs:
        dc = {r["d_true"], (n - r["d_true"]) % n}
        o_sq, p_sq = s1_test(r["j"], r["k"], n, t, dc, sq)
        o_lr, p_lr = s1_test(r["j"], r["k"], n, t, dc, nll)
        s1[r["label"]] = {"file": r["path"], "shots": int(len(r["j"])), "z_sq": o_sq, "p_sq": p_sq, "p_LR": p_lr}
    pooled = {}
    for plat in ("ibm_kingston", "quantinuum_h2-1e"):
        b = [r for r in runs if r["platform"] == plat]
        j = np.concatenate([r["j"] for r in b])
        k = np.concatenate([r["k"] for r in b])
        dc = {b[0]["d_true"], (n - b[0]["d_true"]) % n}
        _, p_sq = s1_test(j, k, n, t, dc, sq)
        _, p_lr = s1_test(j, k, n, t, dc, nll)
        # negative-control table: every +-d class
        negc = {}
        for d in [0, 1, 2, 3]:
            cls = {d, (n - d) % n}
            negc[str(sorted(cls))] = {"p_sq": s1_test(j, k, n, t, cls, sq)[1], "p_LR": s1_test(j, k, n, t, cls, nll)[1]}
        pooled[plat] = {"shots": int(len(j)), "p_sq": p_sq, "p_LR": p_lr, "negative_control_all_classes": negc}
    R["S1_per_run"] = s1
    R["S1_pooled"] = pooled

    # ------------------------------------------------ 3. S2 exact reproduction
    big = [r for r in runs if "230" in r["label"]][0]
    jf, kf = s2_parse(big["counts"], big["t"])
    cal = {}
    for rev in (False, True):
        nb = 6
        jj = bitrev(jf, nb) if rev else jf
        kk = bitrev(kf, nb) if rev else kf
        T = np.bincount(L.index_map(jj, n, 64) * n + L.index_map(kk, n, 64), minlength=49).reshape(7, 7)
        cal[str(rev)] = float(L.s2_dclass_frac_from_table(T.astype(float), n, 6))
    rev = max((False, True), key=lambda r: cal[str(r)])
    s2 = {"calibration_dclass_frac": cal, "rev_chosen": rev, "per_run": {}, "pooled": {}}
    per_plat = {}
    for r in runs:
        jf, kf = s2_parse(r["counts"], r["t"])
        obs, p, nm = s2_test(jf, kf, n, 1 << r["t"], rev, r["d_true"])
        s2["per_run"][r["label"]] = {"dclass": obs, "null_mean": nm, "p": p}
        per_plat.setdefault(r["platform"], []).append((jf, kf))
    for plat, lst in per_plat.items():
        jf = np.concatenate([a for a, _ in lst])
        kf = np.concatenate([b for _, b in lst])
        obs, p, nm = s2_test(jf, kf, n, 64, rev, 6)
        s2["pooled"][plat] = {"shots": int(len(jf)), "dclass": obs, "null_mean": nm, "p": p}
    R["S2"] = s2

    # ------------------------------------------------ 4. success flag
    sc = json.load(open(os.path.join(res_dir, "shor_azure_4bit_t6_16shots_quantinuum.sim.h2-1sc_66f235c2fbaf.json")))
    j, k = reduced_jk(sc["counts"], 6, 3, 7)
    ok, rec = hnp_success(j, k, 7, 6, 6)
    R["syntax_checker_file"] = {"target": sc.get("target"), "counts": sc["counts"], "file_success": sc.get("success"),
                                "file_recovered_d": sc.get("recovered_d"), "our_hnp_rule_success": ok, "our_recovered": rec}
    rng = np.random.default_rng(5)
    succ7 = sum(hnp_success(rng.integers(0, 64, 1024) % 7, rng.integers(0, 64, 1024) % 7, 7, 6, 6)[0] for _ in range(noise_reps))
    succ31 = 0
    for _ in range(noise_reps):
        jj = rng.integers(0, 256, 1024) % 31
        kk = rng.integers(0, 256, 1024) % 31
        succ31 += hnp_success(jj, kk, 31, 8, 18)[0]
    R["success_flag_uniform_noise"] = {"n7_t6_N1024": {"success": int(succ7), "reps": noise_reps},
                                       "n31_t8_N1024": {"success": int(succ31), "reps": noise_reps, "rate": succ31 / noise_reps,
                                                        "wilson95": L.wilson(succ31, noise_reps)}}
    # file-level success flags as recorded
    flags = {}
    for f in sorted(os.listdir(res_dir)):
        if f.endswith(".json"):
            try:
                b = json.load(open(os.path.join(res_dir, f)))
            except Exception:
                continue
            if isinstance(b, dict) and "success" in b:
                flags[f] = {"success": b.get("success"), "recovered_d": b.get("recovered_d"), "expected_d": b.get("expected_d"),
                            "backend": b.get("backend") or b.get("target"), "shots": b.get("shots")}
    R["file_success_flags"] = flags
    R["elapsed_sec"] = time.time() - t0
    json.dump(R, open(out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps({"recon": {b: {k: v[k] for k in ("dG_eq_Q", "nG_eq_O", "n_prime", "first_constant_equals_d")} for b, v in recon.items()},
                      "m3_consts": recon[4]["k_register_constants_index_of_2iQ"]}, default=str))
    print("S1 per run:", {k: (v["shots"], round(v["p_sq"], 4), round(v["p_LR"], 4)) for k, v in s1.items()})
    print("S1 pooled:", {k: (v["shots"], round(v["p_sq"], 4), round(v["p_LR"], 4)) for k, v in pooled.items()})
    print("negctl:", {k: v["negative_control_all_classes"] for k, v in pooled.items()})
    print("S2:", cal, rev, {k: (round(v["dclass"], 3), round(v["null_mean"], 3), round(v["p"], 4)) for k, v in s2["pooled"].items()})
    print("S2 per run:", {k: round(v["p"], 4) for k, v in s2["per_run"].items()})
    print("syntax:", R["syntax_checker_file"])
    print("noise:", R["success_flag_uniform_noise"])
    print("elapsed", R["elapsed_sec"])


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]) if len(a) > 3 else 2000)
