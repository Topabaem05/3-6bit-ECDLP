"""s0_validate -- H7 preparatory checks (own code; producer code imported ONLY for side-by-side comparison).

(A) own rule S v3 (MyRuleS3) vs producer w9_rules3/rule_s_v3.py on many tables (pair min log E, log E_I, decisions)
(B) own QASM walker + own schedule + own exact branch DM vs the w8_hdirect dmsim laws (K-median), all 13 files
(C) own Aer construction (coin readout) on a readout-sensitive test circuit vs own exact DM and vs dmsim; negative
    control with the wrong readout semantics; shot branching on/off; Aer memory order diagnostic
Outputs aggregated numbers only (no file IDs next to any key).  -> out/s0_validate.json
"""
import importlib.util
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h7lib as H  # noqa: E402

OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)


def load_producer_rule():
    spec = importlib.util.spec_from_file_location("rule_s_v3_prod", os.path.join(H.W9, "rule_s_v3.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def campaign_roles():
    c = json.load(open(os.path.join(H.W11, "campaign_v4.json")))
    roles = {}
    for job in c["jobs"]:
        for p in job["pubs"]:
            if p["role"] in ("target", "kat", "kf"):
                roles.setdefault(p["id"], p["role"])
    return roles


def part_A(rng, laws_by_role):
    P = load_producer_rule()
    prod = P.RuleS(design="H-direct/T5/(4,4)")
    mine = H.MyRuleS3()
    res = dict(n_tables=0, max_abs_pair=0.0, max_abs_LI=0.0, n_LI_gt_1e6=0, decision_mismatch=0, dhat_mismatch=0,
               n_cert_mine=0, n_cert_prod=0, near_threshold_tables=0)
    Ns = [8, 16, 64, 256, 512, 1024, 1536, 2048, 4096, 8192]
    laws = []
    for role, L in laws_by_role:
        laws.append((role, L))
    laws.append(("uniform", np.full(256, 1 / 256)))
    for role, L in laws_by_role[:4]:
        laws.append(("product_of_marginals", H.product_marg(L)[0]))
    for role, L in laws:
        for N in Ns:
            T = 200 if N <= 2048 else 60
            c = np.cumsum(L / L.sum())
            c[-1] = 1.0
            x = np.minimum(np.searchsorted(c, rng.random((T, N)), side="right"), 255)
            full, d0, d1 = mine.counts_from_cells_batch(x)
            a = mine.decide(full, d0, d1)
            b = prod.decide_batch(full, d0, d1)
            dp = np.abs(a["Lm"] - b["pair_min_log_e"])
            res["max_abs_pair"] = max(res["max_abs_pair"], float(np.nanmax(dp)))
            dl = np.abs(a["LI"] - b["log_EI"])
            res["max_abs_LI"] = max(res["max_abs_LI"], float(np.max(dl)))
            res["n_LI_gt_1e6"] += int((dl > 1e-6).sum())
            res["decision_mismatch"] += int((a["cert_key"] != b["cert_key"]).sum())
            res["dhat_mismatch"] += int((a["dhat"] != b["d_hat"]).sum())
            res["n_cert_mine"] += int(a["cert"].sum())
            res["n_cert_prod"] += int(b["certified"].sum())
            near = (np.abs(a["Lm"].max(1) - mine.thr1) < 2.0) | (np.abs(a["LI"] - mine.thr2) < 2.0)
            res["near_threshold_tables"] += int(near.sum())
            res["n_tables"] += T
    # check of constants against the producer object (same numbers?)
    res["theta_max_abs_diff"] = float(np.max(np.abs(np.sort(mine.theta) - np.sort(prod.theta))))
    res["thr1"] = mine.thr1
    res["thr2"] = mine.thr2
    res["prereg_sha256"] = mine.prereg_sha256
    return res


def part_B(roles):
    man = json.load(open(os.path.join(H.W8, "qasm", "manifest.json")))
    z = np.load(os.path.join(H.W8, "out", "laws_dmsim.npz"))
    out = {"per_role": {}, "n_files": 0, "sha_ok": 0}
    ids = sorted(roles)                                  # alphabetical; nothing key-related is written per ID
    for e in man["circuits"]:
        if e["id"] in roles:
            if H.sha256_file(os.path.join(H.W8, e["file"])) == e["sha256"]:
                out["sha_ok"] += 1
    for fid in ids:
        ops = H.load_qasm_ops(os.path.join(H.W8, "qasm", f"{fid}.qasm"))
        ev, dur = H.schedule(ops, H.K_MEDIAN)
        P = H.rec256_to_cells(H.ExactDM().run(ev, H.K_MEDIAN))
        L = z[f"{fid}|K-median"].ravel()
        r = out["per_role"].setdefault(roles[fid], dict(n=0, max_abs_diff=0.0, max_tvd=0.0, dur_us=[], n_events=[],
                                                        n_cz=[], n_meas=[], n_if=[]))
        r["n"] += 1
        r["max_abs_diff"] = max(r["max_abs_diff"], float(np.max(np.abs(P - L))))
        r["max_tvd"] = max(r["max_tvd"], H.tvd(P, L))
        r["dur_us"].append(round(dur * 1e6, 4))
        r["n_events"].append(len(ev))
        r["n_cz"].append(sum(1 for o in ops if o[0] == "cz"))
        r["n_meas"].append(sum(1 for o in ops if o[0] == "measure"))
        r["n_if"].append(sum(1 for o in ops if o[0] == "if"))
        out["n_files"] += 1
    for r in out["per_role"].values():                   # sort the lists so no file order survives
        for k in ("dur_us", "n_events", "n_cz", "n_meas", "n_if"):
            r[k] = sorted(r[k])
    return out


def test_ops():
    """Readout-sensitive test: stage 0 prepares the control in |1> (a misread record leaves it in |1> after the
    conditional reset under the SPEC semantics, but not under 'state = record'); stages 1-2 add rotations, CZ
    entanglement, phase corrections on old bits and fresh conditional resets; two spectator measurements."""
    hh = [("rz", 1, math.pi / 2), ("sx", 1), ("rz", 1, math.pi / 2)]
    ops = [("x", 1), ("sx", 0), ("cz", 1, 0), ("rz", 0, 0.7), ("sx", 0), ("cz", 1, 0),
           ("measure", 1, 0), ("if", 0, [("x", 1)])]
    ops += [("sx", 1), ("rz", 1, 0.3), ("cz", 1, 2), ("sx", 2), ("cz", 1, 2), ("if", 0, [("rz", 1, -math.pi / 2)]),
            ("measure", 1, 1), ("if", 1, [("x", 1)])]
    ops += hh + [("cz", 1, 3), ("x", 3), ("cz", 1, 3), ("rz", 1, 0.9), ("cz", 1, 0)]
    ops += [("if", 0, [("rz", 1, -math.pi / 4)]), ("if", 1, [("rz", 1, -math.pi / 2)])]
    ops += hh + [("measure", 1, 2), ("if", 2, [("x", 1)])]
    ops += [("x", 1), ("measure", 1, 3), ("if", 3, [("x", 1)])]
    ops += [("measure", 0, 4), ("measure", 2, 5)]
    return ops


def part_C(rng):
    prm = dict(e2=0.03, e1=0.01, e_ro=0.3, T1=20e-6, T2=10e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
    ops = test_ops()
    ev, dur = H.schedule(ops, prm)
    exact = H.ExactDM().run(ev, prm)                    # 256 records (bits 0..4 used)
    # dmsim (comparison only)
    sys.path.insert(0, os.path.abspath(os.path.join(H.ROOT, "..", "r1_qasm_audit")))
    import dmsim  # noqa: E402
    nz = dmsim.Noise(e1=prm["e1"], e2=prm["e2"], e_ro=prm["e_ro"], T1=prm["T1"], T2=prm["T2"], t1q=prm["t1q"],
                     t2q=prm["t2q"], t_meas=prm["t_meas"], t_ff=prm["t_ff"])
    dops = [(o[0], o[1], ("ca", o[2])) if o[0] == "measure" else
            (("if", ("ca", o[1]), o[2]) if o[0] == "if" else o) for o in ops]
    dm = dmsim.BranchDM(nz).run_ops(dops).probs256()
    res = dict(test="4 control measurements (first from |1>) + fresh conditional resets + phase corrections on old "
                    "bits + 2 spectator measurements; e_ro 0.3, e2 0.03, e1 0.01, T1/T2 20/10 us",
               exact_vs_dmsim_max_abs=float(np.max(np.abs(exact - dm))), duration_us=dur * 1e6)
    runs = []
    for name, readout, shots, branching in [("coin_branching", "coin", 400_000, True),
                                            ("coin_branching_seed2", "coin", 400_000, True),
                                            ("coin_branching_seed3", "coin", 400_000, True),
                                            ("coin_per_shot", "coin", 20_000, False),
                                            ("coin_per_shot_seed2", "coin", 20_000, False),
                                            ("coin_per_shot_seed3", "coin", 20_000, False),
                                            ("wrong_semantics_branching", "wrong", 400_000, True),
                                            ("wrong_semantics_per_shot", "wrong", 20_000, False)]:
        qc = H.aer_circuit(ev, prm, readout=readout, nbits=8)
        t0 = time.time()
        rec = H.run_aer(qc, shots, seed=int(rng.integers(1 << 30)), threads=4, branching=branching)
        dt = time.time() - t0
        emp = np.bincount(rec, minlength=256) / len(rec)
        obs = H.tvd(emp, exact)
        null = H.multinomial_tvd_null(exact, len(rec), 400, rng)
        p = (1 + int((null >= obs).sum())) / (len(null) + 1)
        adj = float(np.mean(rec[1:] == rec[:-1]))
        runs.append(dict(name=name, shots=shots, seconds=round(dt, 1), tvd=obs, null_q99=float(np.quantile(null, 0.99)),
                         p_null=p, adjacent_same_raw=adj, adjacent_same_iid=float((exact ** 2).sum())))
    res["aer_runs"] = runs
    # pooled 4 x 10^6 shots with WIDELY separated seeds (Aer uses seed_simulator + shot index per shot, so seeds
    # s and s+1 give almost the same sample; see seed_adjacency below)
    qc = H.aer_circuit(ev, prm, readout="coin", nbits=8)
    chunks = []
    for k in range(4):
        rec = H.run_aer(qc, 1_000_000, seed=300_000_000 + k * 10_000_000, threads=4)
        chunks.append(np.bincount(rec, minlength=256))
    chunks = np.array(chunks, float)
    tot = chunks.sum(0)
    n = tot.sum()
    obs = H.tvd(tot / n, exact)
    null = H.multinomial_tvd_null(exact, n, 200, rng)
    m = exact > 0
    from scipy.stats import chi2 as C
    chi = float((((tot - n * exact) ** 2)[m] / (n * exact[m])).sum())
    pool = tot / n
    E = chunks.sum(1)[:, None] * pool[None, :]
    mm = pool > 0
    hom = float((((chunks - E) ** 2)[:, mm] / E[:, mm]).sum())
    res["aer_pooled_4e6"] = dict(shots=int(n), tvd=obs, null_q99=float(np.quantile(null, 0.99)),
                                 p_null=(1 + int((null >= obs).sum())) / (len(null) + 1), chi2=chi, df=int(m.sum() - 1),
                                 p_chi2=float(C.sf(chi, m.sum() - 1)), chunk_homogeneity_chi2=hom,
                                 chunk_homogeneity_df=int(3 * (mm.sum() - 1)),
                                 p_homogeneity=float(C.sf(hom, 3 * (mm.sum() - 1))))
    # seed adjacency diagnostic
    a = np.bincount(H.run_aer(qc, 100_000, seed=2000, threads=4), minlength=256)
    b = np.bincount(H.run_aer(qc, 100_000, seed=2001, threads=4), minlength=256)
    c = np.bincount(H.run_aer(qc, 100_000, seed=987654, threads=4), minlength=256)
    res["seed_adjacency"] = dict(shots=100_000, L1_counts_seed_s_vs_s_plus_1=int(np.abs(a - b).sum()),
                                 L1_counts_seed_s_vs_far=int(np.abs(a - c).sum()),
                                 note="Aer per-shot seeds are seed_simulator + shot index: runs whose seed ranges "
                                      "[seed, seed + shots) overlap reuse random streams. H7 chunks use seeds spaced "
                                      ">= 10^7 apart.")
    return res


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "C":          # re-run only part C and merge
        rng = np.random.default_rng(20261207_77)
        path = os.path.join(OUT, "s0_validate.json")
        out = json.load(open(path))
        out["C_aer_validation"] = part_C(rng)
        print("C", json.dumps(out["C_aer_validation"], indent=1), flush=True)
        json.dump(out, open(path, "w"), indent=1)
        return
    if len(sys.argv) > 1 and sys.argv[1] == "A":          # re-run only part A (rule cross-check) and merge
        rng = np.random.default_rng(20261207_71)
        path = os.path.join(OUT, "s0_validate.json")
        out = json.load(open(path))
        roles = campaign_roles()
        z = np.load(os.path.join(H.W8, "out", "laws_dmsim.npz"))
        laws_by_role = [(roles[f], z[f"{f}|K-median"].ravel()) for f in sorted(roles)]
        laws_by_role += [("K-layered:" + roles[f], z[f"{f}|K-layered"].ravel()) for f in sorted(roles)[:4]]
        laws_by_role += [("x2.5:" + roles[f], z[f"{f}|K-median-x2.5"].ravel()) for f in sorted(roles)[:4]]
        out["A_rule_crosscheck"] = part_A(rng, laws_by_role)
        out["A_rule_crosscheck"]["note"] = "re-run after switching the own eta solver to bracketed Newton"
        print("A", out["A_rule_crosscheck"], flush=True)
        json.dump(out, open(path, "w"), indent=1)
        return
    rng = np.random.default_rng(20261207_7)
    roles = campaign_roles()
    t0 = time.time()
    out = dict(campaign_sha256=H.sha256_file(os.path.join(H.W11, "campaign_v4.json")))
    out["B_exact_vs_dmsim"] = part_B(roles)
    print("B", json.dumps(out["B_exact_vs_dmsim"])[:600], flush=True)
    z = np.load(os.path.join(H.W8, "out", "laws_dmsim.npz"))
    laws_by_role = [(roles[f], z[f"{f}|K-median"].ravel()) for f in sorted(roles)]
    laws_by_role += [("K-layered:" + roles[f], z[f"{f}|K-layered"].ravel()) for f in sorted(roles)[:4]]
    laws_by_role += [("x2.5:" + roles[f], z[f"{f}|K-median-x2.5"].ravel()) for f in sorted(roles)[:4]]
    out["A_rule_crosscheck"] = part_A(rng, laws_by_role)
    print("A", out["A_rule_crosscheck"], flush=True)
    out["C_aer_validation"] = part_C(rng)
    print("C", json.dumps(out["C_aer_validation"], indent=1), flush=True)
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(os.path.join(OUT, "s0_validate.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
