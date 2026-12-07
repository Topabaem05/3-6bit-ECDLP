"""s2_aggregate.py -- aggregate out/runs/<scenario>/chunk_*.json into out/s2_summary.json (key-free / key-order only).

Campaign-level rates use the M1 = 40 stage-1 campaigns of every device (equal weight per device; unbiased for the
scenario mixture).  Per-device P(success) uses stage 1 + the refinement stage (200 campaigns when 0 < successes < 40).
Pre-job: exact P(START | device) (rules P1-P4; P0 integrity and P5 budget assumed to pass) and one sampled verdict per
campaign (2x2 table against that campaign's counterfactual outcome).
Run: python -I -B s2_aggregate.py
"""
import glob
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import hlib as H  # noqa: E402
import scenarios as SC  # noqa: E402

GOOD = 0.9


def load(name):
    d = os.path.join(H.OUT, "runs", name.replace("/", "_"))
    items = []
    for f in sorted(glob.glob(os.path.join(d, "chunk_*.json"))):
        items += H.loadj(f)["items"]
    return items


def auc(score, label):
    """P(score of a positive > score of a negative) + 1/2 P(tie) (Mann-Whitney); label True = positive."""
    s = np.asarray(score, float)
    y = np.asarray(label, bool)
    if y.all() or (~y).all():
        return None
    from scipy.stats import rankdata
    r = rankdata(s)
    n1, n0 = y.sum(), (~y).sum()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def campaign_block(S):
    """S: list of stage summaries.  Campaign-level rates."""
    T = sum(s["T"] for s in S)
    g = lambda k: sum(s[k] for s in S)  # noqa: E731
    nrun = g("n_run_b")
    pj = lambda k: sum(s["prejob"][k] for s in S)  # noqa: E731
    fc_rep = g("sum_false_reported")
    fc_camp = g("n_fc_reported")
    fc_raw = g("sum_false_raw")
    ntab = g("n_target_tables_raw")
    stopA = {k: sum(s["stopA"][k] for s in S) for k in S[0]["stopA"]}
    invB = {k: sum(s["invalidB"][k] for s in S) for k in S[0]["invalidB"]}
    dns = {}
    for s in S:
        for k, v in s["prejob"]["dns_reasons"].items():
            dns[k] = dns.get(k, 0) + v
    st_s, st_f, dn_s, dn_f = pj("start_success"), pj("start_fail"), pj("dns_success"), pj("dns_fail")
    out = dict(
        campaigns=T,
        p_start_sampled=pj("n_start") / T,
        p_run_b=nrun / T, p_run_b_wilson=H.wilson(nrun, T),
        p_job_b_valid=g("n_valid") / T, p_job_b_valid_given_run_b=(g("n_valid") / nrun) if nrun else None,
        p_success=g("n_success") / T, p_success_wilson=H.wilson(g("n_success"), T),
        p_start_and_success=pj("start_and_success") / T, p_start_and_success_wilson=H.wilson(pj("start_and_success"), T),
        p_partial=g("n_partial") / T,
        expected_correct_certifications=g("sum_ok_reported") / T,
        expected_correct_certifications_if_started=None,
        false_cert_reported_per_campaign=fc_rep / T,
        false_cert_reported_campaigns=fc_camp,
        false_cert_reported_upper95_per_campaign=H.upper95(fc_camp, T),
        false_cert_raw_target_tables=fc_raw, target_tables_raw=ntab,
        false_cert_raw_upper95_per_table=H.upper95(fc_raw, ntab),
        stop_at_A_fraction={k: v / T for k, v in stopA.items()},
        job_b_invalid_fraction_of_run_b={k: (v / nrun if nrun else None) for k, v in invB.items()},
        prejob_dns_reasons_fraction={k: v / T for k, v in dns.items()},
        prejob_2x2_campaigns=dict(start_success=st_s, start_not_success=st_f, dns_success=dn_s, dns_not_success=dn_f,
                                  p_success_given_start=st_s / (st_s + st_f) if st_s + st_f else None,
                                  p_success_given_dns=dn_s / (dn_s + dn_f) if dn_s + dn_f else None,
                                  p_dns_given_not_success=dn_f / (dn_f + st_f) if dn_f + st_f else None,
                                  p_dns_given_success=dn_s / (dn_s + st_s) if dn_s + st_s else None),
        p_cert_correct_raw_by_key_in_key_order=[sum(s["per_key_ok_raw"][i] for s in S) / T for i in range(10)])
    return out


def fixed_summary(name, items):
    S = [it["stage1"] for it in items]
    first = [it for it in items if "prejob_exact" in it][0]
    out = dict(type="fixed", **campaign_block(S))
    out.update(prejob_exact_p_start=min(1.0, max(0.0, first["prejob_exact"]["p_start"])),
               prejob_exact_rules={k: dict(p_exceed=v["p_exceed"], mean_count=v["mean_count"], thr=v["thr"])
                                   for k, v in first["prejob_exact"]["rules"].items()},
               prejob_p1_max_fail=max(v["p_fail_union_bound"] for v in first["prejob_exact"]["p1"].values()),
               eta_star_min=min(first["eta_star_by_key"]), eta_star_max=max(first["eta_star_by_key"]),
               kf_mi=first["kf_mi"], kf0_p_expected=first["kf0_p_expected"], params=first["params"])
    return out


def random_summary(name, items):
    sc = SC.ALL[name]
    D = len(items)
    S1 = [it["stage1"] for it in items]
    out = dict(type="random", devices=D, scenario=sc, **campaign_block(S1))
    p = np.array([it["p_success_est"] for it in items])
    n = np.array([it["n_campaigns_all"] for it in items])
    k = np.array([it["n_success_all"] for it in items])
    good = p >= GOOD
    lo = np.array([H.wilson(int(a), int(b))[0] for a, b in zip(k, n)])
    hi = np.array([H.wilson(int(a), int(b))[1] for a, b in zip(k, n)])
    uncertain = (lo < GOOD) & (hi >= GOOD)
    pst = np.clip(np.array([it["prejob_exact"]["p_start"] for it in items]), 0.0, 1.0)
    eta_min = np.array([min(min(it["eta_star_by_key"]), min(it["eta_star_B_by_key"] or [1.0])) for it in items])
    kf0 = np.array([it["kf0_p_expected"] for it in items])
    score = np.array([it["info"]["score_A"] for it in items])
    ctrl_ro = np.array([0.5 * (it["params_A"]["e01"][1] + it["params_A"]["e10"][1]) for it in items])
    hist_edges = [0, 0.01, 0.1, 0.5, 0.9, 0.99, 1.0000001]
    hist = np.histogram(p, bins=hist_edges)[0]
    # all false certifications (stage 1 + 2)
    S_all = S1 + [it["stage2"] for it in items if it["stage2"]]
    fc_rep_all = sum(s["n_fc_reported"] for s in S_all)
    camp_all = sum(s["T"] for s in S_all)
    fc_raw_all = sum(s["sum_false_raw"] for s in S_all)
    tab_all = sum(s["n_target_tables_raw"] for s in S_all)
    # device-level 2x2 with the exact P(START | device) (expected counts)
    dev2x2 = dict(good_start=float(pst[good].sum()), good_dns=float((1 - pst[good]).sum()),
                  bad_start=float(pst[~good].sum()), bad_dns=float((1 - pst[~good]).sum()))
    dev2x2.update(p_dns_given_bad=dev2x2["bad_dns"] / (~good).sum() if (~good).any() else None,
                  p_dns_given_good=dev2x2["good_dns"] / good.sum() if good.any() else None,
                  p_good_given_start=dev2x2["good_start"] / pst.sum() if pst.sum() > 0 else None,
                  p_good_given_dns=dev2x2["good_dns"] / (1 - pst).sum() if (1 - pst).sum() > 0 else None,
                  devices_flagged_p_start_lt_0_5=int((pst < 0.5).sum()))
    # tags of bad devices
    def tagged(it, t):
        return any(t in x for x in it["params_A"]["tags"]) if it["params_A"]["tags"] else False

    def etagged(it):
        return any("bad_cz" in x for x in it["params_A"]["etags"]) if it["params_A"]["etags"] else False
    has_bad = np.array([tagged(it, "tls") or tagged(it, "ro") or etagged(it) for it in items])
    # eta bins (cliff)
    eb = [0, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.1, 0.15, 1]
    eta_bins = []
    for a, b in zip(eb[:-1], eb[1:]):
        m = (eta_min >= a) & (eta_min < b)
        if m.any():
            eta_bins.append(dict(eta_min_range=[a, b], devices=int(m.sum()), mean_p_success=float(p[m].mean()),
                                 frac_good=float(good[m].mean())))
    out.update(
        p_success_device_mean=float(p.mean()),
        p_success_device_quantiles={q: float(np.quantile(p, q)) for q in (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)},
        p_success_device_hist=dict(edges=hist_edges[:-1] + [1.0], counts=[int(x) for x in hist]),
        p_good_day=float(good.mean()), p_good_day_wilson=H.wilson(int(good.sum()), D),
        good_day_uncertain_devices=int(uncertain.sum()),
        p_good_day_bounds_from_uncertain=[float((good & ~uncertain).mean()), float((good | uncertain).mean())],
        p_start_exact_device_mean=float(pst.mean()), p_start_exact_device_min=float(pst.min()),
        prejob_2x2_devices_expected=dev2x2,
        auc_good_day=dict(kf0_p_expected=auc(kf0, good), eta_star_min=auc(eta_min, good),
                          neg_placement_score=auc(-score, good), prejob_p_start=auc(pst, good),
                          neg_control_readout=auc(-ctrl_ro, good)),
        frac_devices_with_bad_element=float(has_bad.mean()),
        frac_bad_days_with_bad_element=float(has_bad[~good].mean()) if (~good).any() else None,
        p_good_day_given_bad_element=float(good[has_bad].mean()) if has_bad.any() else None,
        p_good_day_given_no_bad_element=float(good[~has_bad].mean()) if (~has_bad).any() else None,
        eta_star_min_quantiles={q: float(np.quantile(eta_min, q)) for q in (0.05, 0.25, 0.5, 0.75, 0.95)},
        frac_devices_eta_below={"x1.5_min_0.0716": float((eta_min < 0.0716).mean()),
                                "0.05": float((eta_min < 0.05).mean()),
                                "x2_min_0.0331": float((eta_min < 0.0331).mean())},
        eta_bins=eta_bins,
        false_cert_all_stages=dict(campaigns=camp_all, reported_campaigns=fc_rep_all,
                                   reported_upper95_per_campaign=H.upper95(fc_rep_all, camp_all),
                                   raw_target_tables=tab_all, raw_false=fc_raw_all,
                                   raw_upper95_per_table=H.upper95(fc_raw_all, tab_all)),
        kf_mi_max=float(max(it["kf_mi"] for it in items)),
        expected_correct_certifications_device_quantiles={
            q: float(np.quantile([it["stage1"]["sum_ok_reported"] / it["stage1"]["T"] for it in items], q))
            for q in (0.05, 0.25, 0.5)},
        selection_info=(dict(mean_reported_score=float(np.mean([it["info"]["reported_score"] for it in items])),
                             mean_reported_median_score=float(np.mean([it["info"]["reported_score_median"]
                                                                       for it in items])),
                             mean_actual_score_run=float(score.mean()))
                        if sc.get("select") else None),
        sec_total=float(sum(it["sec"]["total"] for it in items)))
    return out


def main():
    res = dict(upstream_sha256=H.UPSTREAM, campaign_sha256=H.CAMPAIGN_SHA, good_threshold=GOOD, scenarios={})
    for name in SC.ORDER:
        items = load(name)
        if not items:
            continue
        sc = SC.ALL[name]
        res["scenarios"][name] = fixed_summary(name, items) if sc["type"] == "fixed" else random_summary(name, items)
        r = res["scenarios"][name]
        print(f"{name:22s} N {r['campaigns']:6d} P(START) {r['p_start_sampled']:.3f} RUN_B {r['p_run_b']:.3f} "
              f"valid {r['p_job_b_valid']:.3f} succ {r['p_success']:.4f} start&succ {r['p_start_and_success']:.4f} "
              f"E[ok] {r['expected_correct_certifications']:.2f} FC {r['false_cert_reported_campaigns']} "
              f"rawFC {r['false_cert_raw_target_tables']}/{r['target_tables_raw']}"
              + (f" | good {r['p_good_day']:.3f} [{r['good_day_uncertain_devices']} unc] Pst {r['p_start_exact_device_mean']:.3f}"
                 if sc["type"] == "random" else ""), flush=True)
    res["pooled_random"] = pooled(SC.RANDOM)
    print("pooled", {k: v for k, v in res["pooled_random"].items() if k in ("devices", "auc_good_day")})
    H.dumpj(res, os.path.join(H.OUT, "s2_summary.json"))


def pooled(names):
    """All random-scenario devices together: cliff in eta*, single-defect attribution, predictors."""
    items = []
    for name in names:
        for it in load(name):
            it["_scenario"] = name
            items.append(it)
    if not items:
        return {}
    p = np.array([it["p_success_est"] for it in items])
    good = p >= GOOD
    eta = np.array([min(min(it["eta_star_by_key"]), min(it["eta_star_B_by_key"] or [1.0])) for it in items])
    eb = [0, 0.02, 0.03, 0.035, 0.04, 0.045, 0.05, 0.055, 0.06, 0.07, 0.08, 0.1, 1]
    cliff = []
    for a, b in zip(eb[:-1], eb[1:]):
        m = (eta >= a) & (eta < b)
        if m.any():
            cliff.append(dict(eta_min_range=[a, b], devices=int(m.sum()), mean_p_success=float(p[m].mean()),
                              frac_good=float(good[m].mean())))
    # single bad element attribution (kind x position)
    att = {}
    for it, g in zip(items, good):
        tags = it["params_A"]["tags"] or [[]] * 5
        et = it["params_A"]["etags"] or [[]] * 4
        bad = [(t, f"q{q}") for q, ts in enumerate(tags) for t in ts if t in ("tls", "ro")]
        bad += [("cz", f"{H.EDGES[i][0]}{H.EDGES[i][1]}") for i, ts in enumerate(et) for t in ts if t == "bad_cz"]
        if it.get("params_B"):
            continue
        k = "none" if not bad else ("+".join(f"{a}@{b}" for a, b in bad) if len(bad) == 1 else "multiple")
        a = att.setdefault(k, dict(devices=0, good=0, mean_p=0.0))
        a["devices"] += 1
        a["good"] += int(g)
        a["mean_p"] += float(it["p_success_est"])
    for a in att.values():
        a["frac_good"] = a["good"] / a["devices"]
        a["mean_p"] /= a["devices"]
    pst = np.clip(np.array([it["prejob_exact"]["p_start"] for it in items]), 0.0, 1.0)
    kf0 = np.array([it["kf0_p_expected"] for it in items])
    score = np.array([it["info"]["score_A"] for it in items])
    kf0_rule = {}
    for t in (0.30, 0.35, 0.40, 0.42):
        f = kf0 < t
        kf0_rule[f"{t:.2f}"] = dict(flag_bad_days=float(f[~good].mean()) if (~good).any() else None,
                                   flag_good_days=float(f[good].mean()) if good.any() else None)
    return dict(devices=len(items), scenarios=list(names), cliff_eta_star_min=cliff,
                cliff_note="eta* = min over keys (and over Jobs A and B when B drifts) of the W2 projection",
                exploratory_kf0_rule_population=kf0_rule,
                single_bad_element_attribution=dict(sorted(att.items())),
                auc_good_day=dict(kf0_p_expected=auc(kf0, good), eta_star_min=auc(eta, good),
                                  neg_placement_score=auc(-score, good), prejob_p_start=auc(pst, good)),
                prejob=dict(bad_days=int((~good).sum()), expected_dns_on_bad_days=float((1 - pst[~good]).sum()),
                            good_days=int(good.sum()), expected_dns_on_good_days=float((1 - pst[good]).sum())))


if __name__ == "__main__":
    main()
