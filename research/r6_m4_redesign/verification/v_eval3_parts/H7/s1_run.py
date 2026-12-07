"""s1_run -- H7 worker: one delivered circuit (by campaign PUB id), K-median, own Aer re-simulation vs w8 dmsim law.

usage: python -I s1_run.py <ID> <seed_base> [chunks=2] [shots_per_chunk=1000000] [T=10000]

Everything (Aer records, blind key decode) stays in memory.  The output file out/runs/<random token>.json carries
the ROLE and aggregated metrics only: no file ID, no key, no seed.
Chunks use seeds seed_base + k * 10^7 (Aer per-shot seeds are seed_simulator + shot index; ranges never overlap).
"""
import importlib.util
import json
import math
import os
import secrets
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h7lib as H  # noqa: E402

N_GRID = [256, 384, 512, 640, 768, 1024, 1280, 1536, 2048, 3072, 4096, 8192]
N_CAMPAIGN = 8192


def role_of(fid):
    c = json.load(open(os.path.join(H.W11, "campaign_v4.json")))
    for job in c["jobs"]:
        for p in job["pubs"]:
            if p["id"] == fid:
                return p["role"]
    raise KeyError("id not in campaign")


def producer_rule():
    spec = importlib.util.spec_from_file_location("rule_s_v3_prod", os.path.join(H.W9, "rule_s_v3.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.RuleS(design="H-direct/T5/(4,4)")


def w2_decoder():
    spec = importlib.util.spec_from_file_location("w2dec", os.path.join(H.ROOT, "w2_decoder", "decoder.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def ks2(a, b):
    """two-sample KS statistic and asymptotic p (scipy)."""
    from scipy.stats import ks_2samp
    r = ks_2samp(a, b)
    return float(r.statistic), float(r.pvalue)


def main():
    fid = sys.argv[1]
    seed_base = int(sys.argv[2])
    chunks = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    spc = int(sys.argv[4]) if len(sys.argv) > 4 else 1_000_000
    T = int(sys.argv[5]) if len(sys.argv) > 5 else 10_000
    t_start = time.time()
    role = role_of(fid)
    out = dict(role=role, setting="K-median", campaign_sha256_at_run=H.sha256_file(os.path.join(H.W11, "campaign_v4.json")))
    man = json.load(open(os.path.join(H.W8, "qasm", "manifest.json")))
    ent = [e for e in man["circuits"] if e["id"] == fid][0]
    qpath = os.path.join(H.W8, ent["file"])
    out["qasm_sha256_matches_manifest"] = H.sha256_file(qpath) == ent["sha256"]

    # ---- circuit, schedule, own exact law vs dmsim law
    ops = H.load_qasm_ops(qpath)
    ev, dur = H.schedule(ops, H.K_MEDIAN)
    exact = H.rec256_to_cells(H.ExactDM().run(ev, H.K_MEDIAN))
    law = np.load(os.path.join(H.W8, "out", "laws_dmsim.npz"))[f"{fid}|K-median"].ravel().astype(float)
    law = law / law.sum()
    out["own_exact_vs_dmsim_max_abs"] = float(np.max(np.abs(exact - law)))
    out["duration_us"] = dur * 1e6
    out["n_cz"] = sum(1 for o in ops if o[0] == "cz")

    # ---- Aer
    qc = H.aer_circuit(ev, H.K_MEDIAN, readout="coin")
    recs = []
    t0 = time.time()
    for k in range(chunks):
        recs.append(H.run_aer(qc, spc, seed=seed_base + k * 10_000_000, threads=2))
    out["aer_seconds"] = round(time.time() - t0, 1)
    rec_raw = np.concatenate(recs)
    cells_raw = H.rec_to_cell(rec_raw)
    n = len(cells_raw)
    out["aer_shots"] = n
    out["adjacent_same_raw_order"] = float(np.mean(cells_raw[1:] == cells_raw[:-1]))
    out["adjacent_same_iid_expect"] = float((law ** 2).sum())
    cnt = np.bincount(cells_raw, minlength=256).astype(float)
    emp = cnt / n
    chunk_cnt = np.array([np.bincount(H.rec_to_cell(r), minlength=256) for r in recs], float)

    # ---- TVD vs multinomial null
    rng = np.random.default_rng(seed_base % (2 ** 32) + 17)
    obs = H.tvd(emp, law)
    null = H.multinomial_tvd_null(law, n, 400, rng)
    from scipy.stats import chi2 as C
    m = law > 0
    chi = float((((cnt - n * law) ** 2)[m] / (n * law[m])).sum())
    with np.errstate(divide="ignore", invalid="ignore"):
        G = 2 * float(np.where(cnt > 0, cnt * np.log(cnt / (n * law)), 0).sum())
    pool = cnt / n
    E = chunk_cnt.sum(1)[:, None] * pool[None]
    mm = pool > 0
    hom = float((((chunk_cnt - E) ** 2)[:, mm] / E[:, mm]).sum())
    out["tvd"] = dict(obs=obs, null_mean=float(null.mean()), null_q99=float(np.quantile(null, 0.99)),
                      ratio_to_q99=obs / float(np.quantile(null, 0.99)),
                      p_null=(1 + int((null >= obs).sum())) / (len(null) + 1),
                      chi2=chi, df=int(m.sum() - 1), p_chi2=float(C.sf(chi, m.sum() - 1)),
                      G=G, p_G=float(C.sf(G, m.sum() - 1)),
                      chunk_homogeneity_p=float(C.sf(hom, (chunks - 1) * (mm.sum() - 1))))

    # ---- eta (SPEC section 5 model, B = product of marginals); key decoded blindly from the dmsim law (memory only)
    eta_s, L_s = H.eta_decode(law)
    eta_h, L_h = H.eta_decode(cnt)
    dstar = int(np.argmax(L_s)) + 1
    dhat_aer = int(np.argmax(L_h)) + 1
    out["eta"] = dict(eta_star=float(eta_s[dstar - 1]), eta_hat=float(eta_h[dstar - 1]),
                      abs_diff=float(abs(eta_h[dstar - 1] - eta_s[dstar - 1])),
                      blind_key_aer_equals_dmsim=bool(dhat_aer == dstar),
                      limit_margin_per_shot=float(np.sort(L_s - (law * np.log(H.product_marg(law)[0])).sum())[-1]
                                                  - np.sort(L_s - (law * np.log(H.product_marg(law)[0])).sum())[-2]))
    if role == "kat":
        out["eta"]["kat_key_in_registered_set"] = bool(dstar in (2, 3))
    # side-by-side: W2 decoder (producer, comparison only)
    try:
        D = w2_decoder()
        pr = D.projection(law.reshape(16, 16), 4, 4)
        eta_w2_star = pr["eta_star"][dstar]
        nb = cnt.reshape(1, 16, 16)
        Bw = D.background_product(nb)
        ew, Lw = D._profile_eta(nb.reshape(1, -1), Bw, D.models(4, 4))
        out["eta"]["w2_side_by_side"] = dict(abs_diff_eta_star=float(abs(eta_w2_star - eta_s[dstar - 1])),
                                             abs_diff_eta_hat=float(abs(ew[0, dstar - 1] - eta_h[dstar - 1])),
                                             w2_limit_decision_equals=bool(pr["limit_decision"] == dstar))
    except Exception as exc:  # comparison only
        out["eta"]["w2_side_by_side"] = f"failed: {exc!r}"

    # ---- rule S v3: paired resampling (Aer empirical law vs dmsim law, common uniforms)
    rule = H.MyRuleS3()
    prng = np.random.default_rng(seed_base % (2 ** 32) + 99)
    paired = {}
    store = {}
    for N in N_GRID:
        a, b = H.paired_tables(emp, law, N, T, prng, rule)
        rec = {}
        for tag, d in (("aer", a), ("dmsim", b)):
            if role in ("target", "kat"):
                rec[f"P_cert_{tag}"] = float(np.mean(d["cert_key"] == dstar))
                rec[f"false_cert_{tag}"] = int(np.sum((d["cert_key"] != 0) & (d["cert_key"] != dstar)))
            else:
                rec[f"P_cert_{tag}"] = float(np.mean(d["cert"]))
                rec[f"P_indep_{tag}"] = float(np.mean(d["indep"]))
                rec[f"P_stop_{tag}"] = float(np.mean(d["cert"] | d["indep"]))
            rec[f"P_indep_reject_{tag}"] = float(np.mean(d["indep"]))
        rec["dP"] = rec["P_cert_aer"] - rec["P_cert_dmsim"]
        rec["discordant_tables"] = int(np.sum((a["cert_key"] != b["cert_key"])))
        rec["T"] = T
        paired[N] = rec
        if N == N_CAMPAIGN:
            store["dmsim_LI"] = b["LI"]
            store["dmsim_maxLm"] = b["Lm"].max(1)
            store["aer_rs_LI"] = a["LI"]
    out["paired"] = {str(k): v for k, v in paired.items()}

    # ---- rule S v3: direct tables from SHUFFLED Aer shots (non-overlapping, row split t mod 8 < 2 inside each table)
    perm = np.random.default_rng(seed_base % (2 ** 32) + 7).permutation(n)
    cells = cells_raw[perm]
    prod = producer_rule()
    direct = {}
    for N in N_GRID:
        nt = n // N
        X = cells[: nt * N].reshape(nt, N)
        full, d0, d1 = rule.counts_from_cells_batch(X)
        d = rule.decide_chunked(full, d0, d1)
        pb = {k: np.concatenate([prod.decide_batch(full[i:i + 2000], d0[i:i + 2000], d1[i:i + 2000])[k]
                                 for i in range(0, nt, 2000)]) for k in ("cert_key",)}
        rec = dict(tables=int(nt), producer_rule_decision_mismatch=int(np.sum(pb["cert_key"] != d["cert_key"])))
        Pd = paired[N]["P_cert_dmsim"]
        if role in ("target", "kat"):
            k = int(np.sum(d["cert_key"] == dstar))
            rec["false_cert"] = int(np.sum((d["cert_key"] != 0) & (d["cert_key"] != dstar)))
        else:
            k = int(np.sum(d["cert"]))
            rec["P_indep"] = float(np.mean(d["indep"]))
            rec["P_stop"] = float(np.mean(d["cert"] | d["indep"]))
        rec["P_cert"] = k / nt
        rec["wilson95"] = H.wilson(k, nt)
        rec["dP_vs_dmsim"] = k / nt - Pd
        # two-sample z for difference of proportions (direct Aer tables vs dmsim tables)
        p1, p2, n1, n2 = k / nt, Pd, nt, T
        se = math.sqrt(max(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2, 1e-300))
        rec["z"] = (p1 - p2) / se if se > 1e-150 else 0.0
        direct[N] = rec
        if N == N_CAMPAIGN:
            store["aer_direct_LI"] = d["LI"]
            store["aer_direct_maxLm"] = d["Lm"].max(1)
    out["direct"] = {str(k): v for k, v in direct.items()}

    # ---- distribution comparison of the decision statistics at the campaign N (direct Aer tables vs dmsim tables)
    out["stat_distributions_N8192"] = dict(
        LI_mean_dmsim=float(np.mean(store["dmsim_LI"])), LI_mean_aer_direct=float(np.mean(store["aer_direct_LI"])),
        LI_mean_aer_resampled=float(np.mean(store["aer_rs_LI"])),
        ks_LI=ks2(store["aer_direct_LI"], store["dmsim_LI"]),
        maxLm_mean_dmsim=float(np.mean(store["dmsim_maxLm"])), maxLm_mean_aer_direct=float(np.mean(store["aer_direct_maxLm"])),
        ks_maxLm=ks2(store["aer_direct_maxLm"], store["dmsim_maxLm"]),
        LI_max_dmsim=float(np.max(store["dmsim_LI"])), LI_max_aer_direct=float(np.max(store["aer_direct_LI"])))

    # ---- diagnostic: tables cut from the RAW (unshuffled) Aer order at N = 8192
    nt = n // N_CAMPAIGN
    X = cells_raw[: nt * N_CAMPAIGN].reshape(nt, N_CAMPAIGN)
    d = rule.decide(*rule.counts_from_cells_batch(X))
    raw = dict(tables=int(nt), P_indep_reject=float(np.mean(d["indep"])), P_any_cert=float(np.mean(d["cert"])))
    if role in ("target", "kat"):
        raw["P_cert_correct"] = float(np.mean(d["cert_key"] == dstar))
        raw["false_cert"] = int(np.sum((d["cert_key"] != 0) & (d["cert_key"] != dstar)))
    out["raw_order_diagnostic_N8192"] = raw

    out["seconds_total"] = round(time.time() - t_start, 1)
    out["campaign_sha256_at_end"] = H.sha256_file(os.path.join(H.W11, "campaign_v4.json"))
    rd = os.environ.get("H7_RUNDIR", os.path.join(HERE, "out", "runs"))
    os.makedirs(rd, exist_ok=True)
    tok = secrets.token_hex(6)
    json.dump(out, open(os.path.join(rd, f"run_{tok}.json"), "w"), indent=1, default=float)
    print(f"done role={role} seconds={out['seconds_total']} tvd_ratio={out['tvd']['ratio_to_q99']:.3f} "
          f"p={out['tvd']['p_null']:.3f} deta={out['eta']['abs_diff']:.5f}", flush=True)


if __name__ == "__main__":
    main()
