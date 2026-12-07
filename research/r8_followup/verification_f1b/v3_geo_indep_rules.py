"""V-F1b / RE-GEO: (a) independence permutation tests and (b) rule-S style certification, analysis A (full-width
(u,v)) and analysis B (index space (s_j, s_k)), on every small run.

usage: python -I v3_geo_indep_rules.py <external_repo_dir> <out.json> [n_perm=20000] [n_splits=500]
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
import vrs  # noqa: E402

THR_A_N7 = math.log(1e7)       # alpha1 = alpha2 = 1e-7
THR_B_N7 = math.log(1 / 5e-8)  # alpha1 = alpha2 = 5e-8 (second analysis)


def runs_table(res):
    R = []
    m3 = [("IBM-P1", "shor_4bit_t6_1024shots_hnp_ibm_phase1.json"), ("IBM-R1", "shor_4bit_t6_1024shots_hnp_ibm_rep1.json"),
          ("IBM-R2", "shor_4bit_t6_1024shots_hnp_ibm_rep2.json"), ("IBM-R3", "shor_4bit_t6_1024shots_hnp_ibm_rep3.json"),
          ("H2-16-phase1", "shor_4bit_t6_16shots_hnp_h2-1e_phase1.json"), ("H2-16-rep2", "shor_4bit_t6_16shots_hnp_h2-1e_rep2.json"),
          ("H2-16-rep3", "shor_4bit_t6_16shots_hnp_h2-1e_rep3.json"), ("H2-16-rep4", "shor_4bit_t6_16shots_hnp_h2-1e_rep4.json"),
          ("H2-230", "shor_azure_4bit_t6_230shots_quantinuum.sim.h2-1e_e5b6a654.json"),
          ("H2-syntaxchecker", "shor_azure_4bit_t6_16shots_quantinuum.sim.h2-1sc_66f235c2fbaf.json"),
          ("IonQ-aria1-1024", "shor_ionq_4bit_t6_1024shots_aria-1_67f5dc9e.json"),
          ("IonQ-forte1-1024", "shor_ionq_4bit_t6_1024shots_forte-1_06887538.json"),
          ("IonQ-aria1-256", "shor_ionq_4bit_t6_256shots_aria-1_835f7614.json")]
    for lab, f in m3:
        b = json.load(open(os.path.join(res, f)))
        u, v, r = L.parse_full(b["counts"], 6, 3)
        R.append({"label": lab, "n": 7, "t": 6, "d": 6, "u": u, "v": v, "r": r,
                  "platform": b.get("backend") or b.get("target")})
    b = json.load(open(os.path.join(res, "shor_6bit_t8_1024shots_hnp_ibm_phase2.json")))
    u, v, r = L.parse_full(b["counts"], 8, 5)
    R.append({"label": "IBM-m5", "n": 31, "t": 8, "d": 18, "u": u, "v": v, "r": r, "platform": b.get("backend")})
    b = json.load(open(os.path.join(res, "_ibm_4bit_counts.json")))
    u, v, r = L.parse_full(b["counts"], 3, 3)
    R.append({"label": "IBM-P0-t3", "n": 7, "t": 3, "d": 6, "u": u, "v": v, "r": r, "platform": b["meta"].get("backend")})
    return R


def mi_perm(a, b, A, B, rng, n_perm):
    """Permutation p for MI of (a, b) on an A x B table (shuffle b)."""
    T = np.bincount(a * B + b, minlength=A * B).reshape(A, B)
    obs = float(L.mutual_info_counts(T))
    ge = 0
    batch = 500
    done = 0
    while done < n_perm:
        k = min(batch, n_perm - done)
        P = np.argsort(rng.random((k, len(b))), axis=1)
        bb = b[P]
        idx = a[None, :] * B + bb
        Ts = np.zeros((k, A * B))
        for i in range(k):
            Ts[i] = np.bincount(idx[i], minlength=A * B)
        ge += int(np.sum(L.mutual_info_counts(Ts.reshape(k, A, B)) >= obs - 1e-12))
        done += k
    return obs, (1 + ge) / (1 + n_perm)


def main(repo, out, n_perm=20000, n_splits=500):
    t0 = time.time()
    res = os.path.join(repo, "results")
    runs = runs_table(res)
    rng = np.random.default_rng(424242)
    laws = {}
    O = {"n_perm": n_perm, "n_splits": n_splits, "runs": {}}
    for R in runs:
        n, t, d = R["n"], R["t"], R["d"]
        M = 1 << t
        u, v = R["u"], R["v"]
        N = len(u)
        entry = {"N": N, "platform": R["platform"]}
        # ---------------- (a) independence
        if N >= 2 and len(np.unique(u)) > 1 and len(np.unique(v)) > 1:
            sj, sk = L.index_map(u, n, M), L.index_map(v, n, M)
            np_ = n_perm if N <= 5000 else 2000
            entry["MI_full"] = mi_perm(u, v, M, M, rng, np_)
            entry["MI_index"] = mi_perm(sj, sk, n, n, rng, np_)
            entry["MI_residue"] = mi_perm(u % n, v % n, n, n, rng, np_)
        else:
            entry["MI_full"] = entry["MI_index"] = entry["MI_residue"] = "degenerate (one value)"
        # ---------------- (b) rule S, analyses A and B
        key = (n, t)
        if key not in laws:
            Pj = np.array([L.exact_law_uvr(n, j, t).sum(axis=2) for j in range(1, n)])     # (K, M, M)
            PjB = np.array([L.pushforward_index(Pj[i], n, M) for i in range(n - 1)])       # (K, n, n)
            refA = (Pj[0].sum(axis=1), Pj[0].sum(axis=0))
            refB = (PjB[0].sum(axis=1), PjB[0].sum(axis=0))
            if n == 7:
                aA = (1e-7, 1e-7)
                aB = (5e-8, 5e-8)
            else:
                aA = (min(1e-7, 9e-7 / (n - 2)), 1e-7)
                aB = (math.exp(-19.50), 1e-7)
            rsA = vrs.RuleS(Pj.reshape(n - 1, M * M), M, M, keys=list(range(1, n)), alpha1=aA[0], alpha2=aA[1], ref_marg=refA)
            rsB = vrs.RuleS(PjB.reshape(n - 1, n * n), n, n, keys=list(range(1, n)), alpha1=aB[0], alpha2=aB[1], ref_marg=refB)
            # key-independence of marginals (sanity)
            margdev = float(max(np.abs(Pj[i].sum(axis=1) - Pj[0].sum(axis=1)).max() for i in range(n - 1)))
            laws[key] = (rsA, rsB, margdev)
        rsA, rsB, margdev = laws[key]
        entry["law_marginal_key_dependence_maxabs"] = margdev
        cellsA = u * M + v
        cellsB = L.index_map(u, n, M) * n + L.index_map(v, n, M)
        for name, rs, cells, C in (("A", rsA, cellsA, M * M), ("B", rsB, cellsB, n * n)):
            full = np.bincount(cells, minlength=C).astype(float)
            PL = rs.pair_log_e(full)
            minpair = PL.min(axis=1)
            leis, certs = [], []
            for s in range(n_splits if N >= 100 else min(n_splits, 200)):
                _, n0, n1 = vrs.split_counts_random(cells, C, rng)
                lei = rs.log_e_indep(n0, n1)
                leis.append(lei)
                A_set = [rs.keys[jj] for jj in range(rs.K) if minpair[jj] >= math.log(1 / rs.alpha1)]
                certs.append(A_set[0] if (len(A_set) == 1 and lei >= math.log(1 / rs.alpha2)) else None)
            leis = np.array(leis)
            true_idx = d - 1
            cert_true = sum(1 for c in certs if c == d)
            cert_other = sum(1 for c in certs if c is not None and c != d)
            entry[f"rule_{name}"] = {
                "thr_pair": math.log(1 / rs.alpha1), "thr_indep": math.log(1 / rs.alpha2),
                "true_key_min_pair_log_e": float(minpair[true_idx]),
                "best_key_by_min_pair": int(rs.keys[int(np.argmax(minpair))]), "best_min_pair": float(minpair.max()),
                "log_e_indep_median": float(np.median(leis)), "log_e_indep_min": float(leis.min()), "log_e_indep_max": float(leis.max()),
                "frac_splits_certify_true": cert_true / len(certs), "frac_splits_certify_other": cert_other / len(certs),
                "splits": len(certs)}
            R[f"lei_{name}"] = leis
            R[f"PL_{name}"] = PL
        O["runs"][R["label"]] = entry
        print(R["label"], N, {k: (v if not isinstance(v, tuple) else (round(v[0], 4), round(v[1], 5))) for k, v in entry.items()
                              if k.startswith("MI")},
              {nm: (round(entry[f"rule_{nm}"]["true_key_min_pair_log_e"], 2), round(entry[f"rule_{nm}"]["log_e_indep_median"], 2),
                    entry[f"rule_{nm}"]["frac_splits_certify_true"], entry[f"rule_{nm}"]["frac_splits_certify_other"]) for nm in "AB"},
              flush=True)
    # ---------------- pooled IBM m=3 and H2 (E_I = product over runs, pair e on all shots)
    pooled = {}
    for plat, labs in (("IBM_kingston_m3", ["IBM-P1", "IBM-R1", "IBM-R2", "IBM-R3"]),
                       ("H2-1E_emulator", ["H2-16-phase1", "H2-16-rep2", "H2-16-rep3", "H2-16-rep4", "H2-230"])):
        rr = [r for r in runs if r["label"] in labs]
        rsA, rsB, _ = laws[(7, 6)]
        pe = {}
        for name, rs, C, fn in (("A", rsA, 64 * 64, lambda r: r["u"] * 64 + r["v"]),
                                ("B", rsB, 49, lambda r: L.index_map(r["u"], 7, 64) * 7 + L.index_map(r["v"], 7, 64))):
            cells = np.concatenate([fn(r) for r in rr])
            full = np.bincount(cells, minlength=C).astype(float)
            PL = rs.pair_log_e(full)
            minpair = PL.min(axis=1)
            # product of per-run E_I: use the per-run split draws, aligned by split index
            nspl = min(len(r[f"lei_{name}"]) for r in rr)
            prod = np.sum([r[f"lei_{name}"][:nspl] for r in rr], axis=0)
            # one-sample treatment (sensitivity)
            one = np.array([rs.log_e_indep(*vrs.split_counts_random(cells, C, rng)[1:]) for _ in range(200)])
            A_set = [rs.keys[jj] for jj in range(rs.K) if minpair[jj] >= math.log(1 / rs.alpha1)]
            cert = [(A_set[0] if (len(A_set) == 1 and x >= math.log(1 / rs.alpha2)) else None) for x in prod]
            pe[name] = {"N": int(len(cells)), "true_key_min_pair_log_e": float(minpair[5]), "best_key": int(rs.keys[int(np.argmax(minpair))]),
                        "A_set": A_set, "log_e_indep_product_median": float(np.median(prod)), "log_e_indep_product_min": float(prod.min()),
                        "frac_certify_6": sum(1 for c in cert if c == 6) / len(cert),
                        "frac_certify_other": sum(1 for c in cert if c not in (None, 6)) / len(cert),
                        "one_sample_log_e_indep_median": float(np.median(one)), "thr_pair": math.log(1 / rs.alpha1),
                        "thr_indep": math.log(1 / rs.alpha2)}
        pooled[plat] = pe
        print(plat, pe, flush=True)
    O["pooled"] = pooled
    O["elapsed_sec"] = time.time() - t0
    json.dump(O, open(out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("elapsed", O["elapsed_sec"])


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]) if len(a) > 3 else 20000, int(a[4]) if len(a) > 4 else 500)
