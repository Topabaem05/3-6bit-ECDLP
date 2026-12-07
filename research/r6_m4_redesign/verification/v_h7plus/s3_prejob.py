"""s3_prejob -- campaign v4.1 calibration PRE-JOB circuits (KF0, CALZ, CALT, CALZXT; registered QASM files, sha256
checked against the campaign block) re-simulated OUTSIDE dmsim / PhysBranchDM with the own Aer construction
(prejob_aer.py) and compared with the exact PhysBranchDM laws (kf_gap/physics/physlib.py, read-only import).

Configs: 4 circuits x 9 SPEC settings x {nominal (dmsim model), corner C* (pL_cz 1e-3 base leakage model, q0 1 %,
q1 2 %; the point that sets the registered count thresholds)}, plus negative controls (deliberately wrong Aer
semantics, same shot count) that show what the comparison can detect.
Mode 'aer': chunked, resumable Aer counts -> out/aer_pre/<mech>/<setting>/<circuit>/c<k>.npy (record-indexed).
Mode 'analyze': exact laws, TVD vs multinomial null, chi2; per rule: mean per-shot statistic (Aer vs exact, z), P(count >
registered threshold) for 2,048 shots from the per-shot pmf by exact convolution (Aer pmf vs exact pmf, parametric
bootstrap CI), direct 2,048-shot replicates cut from a random permutation of the Aer shots; modal cell; report-only
statistics; P(DO_NOT_START by the rules) per (mech, setting).  -> out/s3_prejob.json
Usage: python -I s3_prejob.py aer M chunk threads | python -I s3_prejob.py analyze
"""
import glob
import importlib.util
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hplib as L  # noqa: E402
import prejob_aer as PA  # noqa: E402

H = L.H
CIRC = ["KF0", "CALZ", "CALT", "CALZXT"]
CORNER = dict(pL_cz=1e-3, q0=0.01, q1=0.02)
MECHS = {"nominal": {}, "corner": CORNER}
NEG = {   # negative controls: (circuit, setting, aer_extra, exact_extra, what is wrong in the Aer semantics)
    "NC1_q0q1_swapped_CALZ": ("CALZ", "K-median", dict(pL_cz=1e-3, q0=0.02, q1=0.01), CORNER, "q0 and q1 swapped"),
    "NC1_q0q1_swapped_CALT": ("CALT", "K-median", dict(pL_cz=1e-3, q0=0.02, q1=0.01), CORNER, "q0 and q1 swapped"),
    "NC2_p21_0.5_KF0": ("KF0", "K-mcm5", dict(CORNER, p21=0.5), CORNER, "leaked readout P(1|2) = 0.5 not 0.9"),
    "NC3_no_leaked_dephasing_KF0": ("KF0", "K-median", dict(CORNER, leak_cz="none"), CORNER,
                                    "no partner dephasing by a leaked-control CZ"),
    "NC4_no_decay_KF0": ("KF0", "K-median", dict(CORNER, T_L=math.inf), CORNER, "no |2> -> |1> decay (T_L = inf)"),
}
NSHOT = 2048


def physlib():
    p = os.path.join(L.ROOT, "kf_gap", "physics", "physlib.py")
    spec = importlib.util.spec_from_file_location("physlib_ro", p)
    m = importlib.util.module_from_spec(spec)
    sys.modules["physlib_ro"] = m
    spec.loader.exec_module(m)
    return m, L.sha256_file(p)


def prejob_module():
    p = os.path.join(L.W13, "protocol", "prejob_v41.py")
    camp = json.load(open(os.path.join(L.W13, "campaign_v4_1.json")))
    sh = L.sha256_file(p)
    assert sh == camp["calibration_prejob"]["module_sha256"]
    spec = importlib.util.spec_from_file_location("prejob_v41_pinned", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m, camp


def circuits(camp):
    out = {}
    for pub in camp["calibration_prejob"]["pubs"]:
        cid = pub["id"]
        path = os.path.join(L.ROOT, pub["circuit"])
        assert L.sha256_file(path) == pub["sha256"], cid
        out[cid] = dict(path=path, ops=H.load_qasm_ops(path), expected_cell=int(pub["expected_cell"]))
    return out


def configs():
    cf = []
    for mech in MECHS:
        for s in L.SETTING_ORDER:
            for cid in CIRC:
                cf.append((mech, s, cid, MECHS[mech]))
    for name, (cid, s, ax, ex, why) in NEG.items():
        cf.append((name, s, cid, ax))
    return cf


def chunk_dir(mech, s, cid):
    return os.path.join(L.OUT, "aer_pre", mech, s, cid)


def mode_aer(M, chunk, threads):
    _, camp = prejob_module()
    circ = circuits(camp)
    t0 = time.time()
    for i, (mech, s, cid, ax) in enumerate(configs()):
        d = chunk_dir(mech, s, cid)
        os.makedirs(d, exist_ok=True)
        nch = (M + chunk - 1) // chunk
        todo = [k for k in range(nch) if not os.path.exists(os.path.join(d, f"c{k:04d}.npy"))]
        if not todo:
            continue
        qc, info = PA.aer_circuit_phys(circ[cid]["ops"], L.SETTINGS[s], ax)
        for k in todo:
            n = min(chunk, M - k * chunk)
            ta = time.time()
            cnt = L.run_aer_counts(qc, n, L.aer_seed(i, k, family=2), threads=threads)
            assert cnt.sum() == n
            tmp = os.path.join(d, f"c{k:04d}.tmp.npy")
            np.save(tmp, cnt)
            os.replace(tmp, os.path.join(d, f"c{k:04d}.npy"))
            print(f"{mech} {s} {cid} chunk {k + 1}/{nch} {time.time() - ta:.1f}s total {time.time() - t0:.0f}s "
                  f"qubits {info['n_qubits']}", flush=True)
    print("aer done", round(time.time() - t0), "s", flush=True)


# ------------------------------------------------------------------ analysis helpers
def conv_trunc(pmf, n, K):
    """pmf of the sum of n i.i.d. copies of a non-negative integer variable, EXACT on 0..K-1 (truncated
    repeated squaring; a non-negative summand never moves mass below its value, so no renormalisation)."""
    base = np.clip(np.asarray(pmf, float), 0, None)[:K]
    out = np.zeros(K)
    out[0] = 1.0
    while n:
        if n & 1:
            out = np.convolve(out, base)[:K]
        n >>= 1
        if n:
            base = np.convolve(base, base)[:K]
    return out


def p_exceed(pmf, thr, n=NSHOT):
    """P(sum of n shots > thr)."""
    return float(max(0.0, 1.0 - conv_trunc(pmf, n, thr + 1).sum()))


def quantile_count(pmf, alpha, n=NSHOT, K=1200):
    """smallest k with P(S > k) <= alpha (as p1_prejob.quantile_count)."""
    cdf = np.cumsum(conv_trunc(pmf, n, K))
    ok = np.nonzero(1.0 - cdf <= alpha)[0]
    assert len(ok), "increase K"
    return int(ok[0])


def h_pmf(cells_dist, hvec):
    pmf = np.zeros(int(hvec.max()) + 1)
    np.add.at(pmf, hvec, cells_dist)
    return pmf


def mode_analyze():
    t0 = time.time()
    P, phys_sha = physlib()
    PJ, camp = prejob_module()
    import w8lib as W8L  # put on sys.path by physlib (read-only)
    circ = circuits(camp)
    rules = camp["calibration_prejob"]["rules"]
    hv = {r: np.asarray(PJ.STATS[r](), np.int64) for r in rules}
    from scipy.stats import chi2 as C2
    res = dict(physlib_sha256=phys_sha, prejob_module_sha256=L.sha256_file(os.path.join(L.W13, "protocol",
                                                                                         "prejob_v41.py")),
               corner=CORNER, rules={r: dict(circuit=v["circuit"], count_threshold=v["count_threshold"])
                                     for r, v in rules.items()},
               circuits={cid: dict(sha256=L.sha256_file(c["path"]), expected_cell=c["expected_cell"])
                         for cid, c in circ.items()},
               configs={}, negative_controls={})
    exact_cache = {}

    def exact(cid, s, ex):
        key = (cid, s, json.dumps(ex, sort_keys=True, default=str))
        if key not in exact_cache:
            ops_d = W8L.load_qasm_ops(circ[cid]["path"])[0]
            kw = {k: v for k, v in ex.items()}
            Pex = P.law(ops_d, s, P.PhysExtra(**kw)).ravel()
            exact_cache[key] = Pex / Pex.sum()
        return exact_cache[key]

    def compare(mech, s, cid, ax, ex):
        files = sorted(glob.glob(os.path.join(chunk_dir(mech, s, cid), "c[0-9][0-9][0-9][0-9].npy")))
        if not files:
            return None
        C = np.sum([L.rec_counts_to_cells(np.load(f)) for f in files], axis=0)
        M = int(C.sum())
        emp = C / M
        law = exact(cid, s, ex)
        rng = np.random.default_rng(L.seed_of(f"s3|{mech}|{s}|{cid}"))
        obs = H.tvd(emp, law)
        null = np.array([H.tvd(rng.multinomial(M, law) / M, law) for _ in range(400)])
        # chi2 on cells with expected count >= 5; all other cells pooled into one bin (the CAL laws put ~all mass on a
        # few cells, so the raw 256-cell chi2 is not chi2-distributed: one count in a cell of expected 1e-6 adds 1e6)
        Ex = M * law
        m = Ex >= 5
        Ob = np.r_[C[m], C[~m].sum()]
        Eb = np.r_[Ex[m], Ex[~m].sum()]
        keep = Eb > 0
        chi = float((((Ob - Eb) ** 2)[keep] / Eb[keep]).sum())
        lumped = int(C[law <= 1e-300].sum())
        o = dict(aer_shots=M, tvd=obs, tvd_null_q99=float(np.quantile(null, 0.99)),
                 tvd_ratio_to_q99=obs / float(np.quantile(null, 0.99)),
                 tvd_p_null=(1 + int((null >= obs).sum())) / (len(null) + 1),
                 chi2=chi, df=int(keep.sum() - 1), p_chi2=float(C2.sf(chi, keep.sum() - 1)),
                 chi2_bins=int(keep.sum()), aer_counts_in_pooled_bin=int(C[~m].sum()),
                 expected_in_pooled_bin=float(Ex[~m].sum()), aer_counts_in_zero_law_cells=lumped)
        exp_cell = circ[cid]["expected_cell"]
        o["modal_cell_aer"] = int(np.argmax(C))
        o["modal_cell_exact"] = int(np.argmax(law))
        o["modal_ok"] = o["modal_cell_aer"] == exp_cell and o["modal_cell_exact"] == exp_cell
        nrep = M // NSHOT
        perm = L.expand_perm(C, np.random.default_rng(L.seed_of(f"s3perm|{mech}|{s}|{cid}")))
        reps = perm[: nrep * NSHOT].reshape(nrep, NSHOT).astype(np.int64)
        modal_fail = int(sum(np.bincount(r, minlength=256).argmax() != exp_cell for r in reps))
        o["direct_prejobs"] = nrep
        o["direct_modal_fail"] = modal_fail
        o["rules"] = {}
        for r, rv in rules.items():
            if rv["circuit"] != cid:
                continue
            h = hv[r]
            thr = int(rv["count_threshold"])
            pa, pe = h_pmf(emp, h), h_pmf(law, h)
            mean_a, mean_e = float((np.arange(len(pa)) * pa).sum()), float((np.arange(len(pe)) * pe).sum())
            var_a = float(((np.arange(len(pa)) - mean_a) ** 2 * pa).sum())
            se = math.sqrt(var_a / M)
            Pa, Pe = p_exceed(pa, thr), p_exceed(pe, thr)
            boot = []
            for _ in range(200):
                pb = rng.multinomial(M, pa) / M
                boot.append(p_exceed(pb, thr))
            boot = np.array(boot)
            # null: Aer-sized samples from the exact per-shot pmf (spread of P_exceed estimates under H0)
            nullp = np.array([p_exceed(rng.multinomial(M, pe) / M, thr) for _ in range(200)])
            hs = h[reps].sum(1)
            o["rules"][r] = dict(threshold=thr, per_shot_mean_aer=mean_a, per_shot_mean_exact=mean_e,
                                 d_mean=mean_a - mean_e, se_mean=se, z_mean=(mean_a - mean_e) / se if se > 0 else 0.0,
                                 ci95_d_mean=[mean_a - mean_e - 1.96 * se, mean_a - mean_e + 1.96 * se],
                                 P_exceed_aer=Pa, P_exceed_exact=Pe, d_P_exceed=Pa - Pe,
                                 P_exceed_aer_boot95=[float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))],
                                 P_exceed_null95_under_exact=[float(np.quantile(nullp, 0.025)),
                                                              float(np.quantile(nullp, 0.975))],
                                 direct_exceed=int((hs > thr).sum()), direct_expected=nrep * Pe,
                                 direct_count_mean=float(hs.mean()), direct_count_max=int(hs.max()),
                                 exact_count_mean=NSHOT * mean_e)
        # report-only statistics (pinned prejob_v41.report on counts)
        o["report_aer"] = PJ.report({cid: C})
        o["report_exact"] = PJ.report({cid: law * 1e12})
        return o

    for mech, s, cid, ax in configs():
        if mech in NEG:
            continue
        o = compare(mech, s, cid, ax, MECHS[mech])
        if o is not None:
            res["configs"][f"{mech}|{s}|{cid}"] = o
            print(mech, s, cid, round(o["tvd_ratio_to_q99"], 3), round(o["tvd_p_null"], 3),
                  {r: (round(v["z_mean"], 2), f"{v['P_exceed_aer']:.2e}", f"{v['P_exceed_exact']:.2e}")
                   for r, v in o["rules"].items()}, round(time.time() - t0), "s", flush=True)
    for name, (cid, s, ax, ex, why) in NEG.items():
        o = compare(name, s, cid, ax, ex)
        if o is not None:
            o["what_is_wrong"] = why
            res["negative_controls"][name] = o
            print(name, round(o["tvd_ratio_to_q99"], 3), round(o["tvd_p_null"], 4), round(o["p_chi2"], 6),
                  {r: round(v["z_mean"], 2) for r, v in o["rules"].items()}, flush=True)
    # P(do not start by the rules) per (mech, setting): 1 - prod_r (1 - P_exceed_r)
    dns = {}
    for mech in MECHS:
        for s in L.SETTING_ORDER:
            pa, pe, ok = 1.0, 1.0, True
            for r, rv in rules.items():
                k = f"{mech}|{s}|{rv['circuit']}"
                if k not in res["configs"]:
                    ok = False
                    break
                pa *= 1 - res["configs"][k]["rules"][r]["P_exceed_aer"]
                pe *= 1 - res["configs"][k]["rules"][r]["P_exceed_exact"]
            if ok:
                dns[f"{mech}|{s}"] = dict(P_dns_rules_aer=1 - pa, P_dns_rules_exact=1 - pe, d=(1 - pa) - (1 - pe))
    res["P_dns_rules"] = dns
    # threshold re-derivation from the Aer corner pmfs: (1 - alpha_pre) quantile of the 2,048-shot count, max over
    # the 9 settings (registered rule), compared with the registered count threshold
    alpha = camp["calibration_prejob"]["calibration_point"]["alpha_pre_per_rule"]
    thr_re = {}
    for r, rv in rules.items():
        qa, qe = {}, {}
        for s in L.SETTING_ORDER:
            k = f"corner|{s}|{rv['circuit']}"
            if k not in res["configs"]:
                continue
            files = sorted(glob.glob(os.path.join(chunk_dir("corner", s, rv["circuit"]), "c[0-9][0-9][0-9][0-9].npy")))
            C = np.sum([L.rec_counts_to_cells(np.load(f)) for f in files], axis=0)
            for tag, dist, store in (("aer", C / C.sum(), qa), ("exact", exact(rv["circuit"], s, CORNER), qe)):
                store[s] = quantile_count(h_pmf(dist, hv[r]), alpha)
        if qa:
            thr_re[r] = dict(registered=int(rv["count_threshold"]), max_aer=max(qa.values()), max_exact=max(qe.values()),
                             per_setting_aer=qa, per_setting_exact=qe)
    res["threshold_rederivation"] = thr_re
    res["seconds"] = round(time.time() - t0, 1)
    L.dumpj(res, os.path.join(L.OUT, "s3_prejob.json"))
    print(json.dumps(thr_re, indent=0), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "aer":
        mode_aer(int(float(sys.argv[2])), int(float(sys.argv[3])), int(sys.argv[4]))
    else:
        mode_analyze()
