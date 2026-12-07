"""c4_results.py -- r9 / coherent: aggregates every point file into results.json and out/tables.md (simulation only).

Reads out/points/*.json (c1_scan.py), out/c0_selftest.json, out/c2_aer.json, out/c3_fcstress.json and the cached
laws (for law-level diagnostics that older point files do not carry).  Writes results.json (machine readable) and
out/tables.md (Korean tables pasted into RESULTS.md by c5_report.py).  Key-indexed values only; no file IDs.
Run: OMP_NUM_THREADS=2 python -I -B c4_results.py
"""
import glob
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import cohlib as C  # noqa: E402

PARAM = {"OR": "eps", "ORe": "eps", "CP": "phi", "RB": "theta", "RBx": "theta", "ALL": "s"}
E1, E2, ERO = 2.5e-4, 2.0e-3, 1.5e-2
LABEL_KO = {
    "A_canary": "카나리아(A)", "A_KAT_wrong_key": "KAT 관문: 틀린 키(A)", "A_KF_alarm": "KF 경보(A)",
    "A_order_guard": "순서 감시(A)", "A_KAT_not_certified": "KAT 관문: 미인증(A)", "A_KF_G": "KF-G(A)",
    "A_other": "기타(A)", "B_canary": "카나리아(B)", "B_replica_KAT": "복제 KAT(B)", "B_KF_alarm": "KF 경보(B)",
    "B_order_guard": "순서 감시(B)", "B_KF_G": "KF-G(B)", "B_other_invalid": "기타 무효(B)",
    "valid_false_certification": "거짓 인증", "success": "성공", "valid_partial": "유효·일부 인증",
    "valid_no_certification": "유효·인증 없음"}
PRE_KO = {"P1_modal_KF0": "P1 KF0 최빈", "P1_modal_CALZ": "P1 CALZ 최빈", "P1_modal_CALT": "P1 CALT 최빈",
          "P1_modal_CALZXT": "P1 CALZXT 최빈", "S_leak": "P2 S_leak", "S_q0": "P3 S_q0", "S_q1": "P4 S_q1"}


def equiv(kind, kw):
    """Average gate infidelity (or assignment error) of the coherent error and its ratio to the K-median value."""
    out = {}
    if kw["eps_sx"]:
        out["r_sx"] = (2 / 3) * math.sin(kw["eps_sx"] / 2) ** 2
        out["r_x"] = (2 / 3) * math.sin(kw["eps_x"] / 2) ** 2
        out["r_sx_over_e1"] = out["r_sx"] / E1
    if kw["phi_cz"]:
        F = abs((3 + np.exp(1j * kw["phi_cz"])) / 4) ** 2
        out["r_cz"] = 1 - (4 * F + 1) / 5
        out["r_cz_over_e2"] = out["r_cz"] / E2
    if kw["theta_ro"]:
        out["p_assign"] = math.sin(kw["theta_ro"] / 2) ** 2
        out["p_assign_over_ero"] = out["p_assign"] / ERO
    return out


_RS = {}


def rs():
    if not _RS:
        import cohcamp as K
        _RS["rs"] = K.campaign()[2]
    return _RS["rs"]


def law_diag(spec):
    laws = C.get_laws(spec)
    R = rs()
    wadv, gw = [], []
    for d in C.KEYS:
        Q = C.norm(laws[f"d{d}"])
        E = R.f @ Q
        wadv.append(max(min(float(E[j] - E[i]) for i in range(10) if i != j) for j in range(10) if j != d - 1))
        gw.append(max(R.growth(Q, j) for j in C.KEYS if j != d))
    return dict(wrong_key_strict_advantage_max=max(wadv), n_keys_with_wrong_key_g_maximizer=sum(a > 0 for a in wadv),
                wrong_key_growth_max=max(gw), n_keys_wrong_key_growth_positive=sum(g > 0 for g in gw))


def row_of(r):
    sp, kw = r["spec"], r["kw"]
    v = r["campaign"]["v41"]
    att = r["campaign"]["attribution_v41_exclusive"]
    T = r["trials"]
    nons = {k: n for k, n in att.items() if k != "success" and n > 0}
    dom = sorted(nons.items(), key=lambda kv: -kv[1])
    pj = r["prejob"]
    flags = pj["flag_prob_mc"]
    dg = dict(r["diag"])
    if "wrong_key_growth_max" not in dg:
        dg.update(law_diag(sp))
    kind = sp.get("kind", "none")
    val = float(sp[PARAM[kind]]) if kind in PARAM and kind != "ALL" else None
    return dict(
        tag=r["tag"], base=sp["base"], kind=kind, value=val, spec=sp, kw=kw, trials=T, equiv=equiv(kind, kw),
        p_start=pj["p_start"], p_do_not_start=pj["p_do_not_start"], prejob_flags=flags,
        prejob_dominant=max(flags.items(), key=lambda kv: kv[1])[0] if max(flags.values()) > 0 else None,
        prejob_expect=pj["expectations"], prejob_report_only=pj["report_only_expected"],
        p_run_b=v["p_run_b"], p_valid_and_run=v["p_valid_and_run"], p_valid_given_run=v["p_valid_given_run"],
        n_success=v["n_success"], p_success=v["p_success"], cp95_success=v["cp95_success"],
        p_success_incl_prejob=pj["p_start"] * v["p_success"],
        expected_correct_certs=v["expected_correct_certs"],
        expected_correct_certs_incl_prejob=pj["p_start"] * v["expected_correct_certs"],
        expected_correct_raw=v["expected_correct_certs_raw_counterfactual"],
        false_cert_tables_reported=v["false_cert_tables_reported"],
        false_cert_per_campaign=v["false_cert_per_campaign"],
        false_cert_per_campaign_upper95=v["false_cert_per_campaign_upper95"],
        false_cert_campaigns=v["false_cert_campaigns_reported"],
        p_false_cert_campaign_upper95=v["p_false_cert_campaign_upper95"],
        raw_false_cert_tables_counterfactual=v["raw_false_cert_tables_counterfactual"],
        attribution=att, dominant_stop=[(k, n / T) for k, n in dom[:3]],
        gate_A=r["campaign"]["gate_A"], stop_B=v["stop_B_reasons_given_run"], defences=v["defences_raw_false"],
        diag=dg, n_ok_hist_valid=r["campaign"]["n_ok_hist_valid_v41"],
        p_cert_correct_by_key_reported_in_key_order=v["p_cert_correct_by_key_reported_in_key_order"],
        rev1=dict(p_success=r["campaign"]["v4"]["p_success"],
                  false_cert_tables_reported=r["campaign"]["v4"]["false_cert_tables_reported"]))


def crossing(xs, ys, level):
    """Smallest x where the piecewise-linear curve through (xs, ys) (xs increasing) first falls below level."""
    for i in range(1, len(xs)):
        if ys[i - 1] >= level > ys[i]:
            return xs[i - 1] + (ys[i - 1] - level) * (xs[i] - xs[i - 1]) / (ys[i - 1] - ys[i])
    return None


def rising(xs, ys, level):
    for i in range(1, len(xs)):
        if ys[i - 1] < level <= ys[i]:
            return xs[i - 1] + (level - ys[i - 1]) * (xs[i] - xs[i - 1]) / (ys[i] - ys[i - 1])
    return None


def family_summary(rows, zero_row):
    """rows of one (base, kind, sign), sorted by |value|; zero_row = the same base without coherent error."""
    rows = sorted(rows, key=lambda x: abs(x["value"]))
    xs = [0.0] + [abs(x["value"]) for x in rows]
    ps = [zero_row["p_success"]] + [x["p_success"] for x in rows]
    pd = [zero_row["p_do_not_start"]] + [x["p_do_not_start"] for x in rows]
    last99 = None
    for x, p in zip(xs, ps):
        if p >= 0.99:
            last99 = x
        else:
            break
    zero_from = None
    for i in range(len(xs)):
        if all(p == 0 for p in ps[i:]):
            zero_from = xs[i]
            break
    out = dict(x=xs, p_success=ps, p_do_not_start=pd, last_grid_value_p_ge_0_99=last99,
               x99=crossing(xs, ps, 0.99), x90=crossing(xs, ps, 0.90), x50=crossing(xs, ps, 0.50),
               first_grid_value_success_0=zero_from, prejob_x50=rising(xs, pd, 0.5), prejob_x05=rising(xs, pd, 0.05),
               false_cert_reported_total=sum(x["false_cert_tables_reported"] for x in rows),
               campaigns_total=sum(x["trials"] for x in rows),
               raw_false_counterfactual_total=sum(x["raw_false_cert_tables_counterfactual"] for x in rows))
    return out


def main():
    recs = [C.loadj(f) for f in sorted(glob.glob(os.path.join(C.OUT, "points", "*.json")))]
    pilot = [r["tag"] for r in recs if r["trials"] < 2000]        # coarse pilot points (200 campaigns): not reported
    rows = [row_of(r) for r in recs if r["trials"] >= 2000]
    by = {r["tag"]: r for r in rows}
    out = dict(meta=dict(date="2026-12-07", campaign_sha256=C.CAMPAIGN_SHA, upstream_sha256=C.UPSTREAM,
                         note="simulation only; nothing submitted; all noise values are assumptions"))
    for nm in ("c0_selftest", "c2_aer", "c3_fcstress"):
        p = os.path.join(C.OUT, nm + ".json")
        out[nm] = C.loadj(p) if os.path.exists(p) else None
    # baseline (incoherent x_f axis)
    base_rows = sorted([r for r in rows if r["kind"] == "none" and ":" not in r["base"] and
                        (r["base"] == "K-median" or r["base"].startswith("K-median-x"))],
                       key=lambda r: 1.0 if r["base"] == "K-median" else float(r["base"][10:]))
    fx = [1.0 if r["base"] == "K-median" else float(r["base"][10:]) for r in base_rows]
    fp = [r["p_success"] for r in base_rows]
    out["baseline"] = dict(rows=base_rows, f=fx, p_success=fp, f99=crossing(fx, fp, 0.99), f90=crossing(fx, fp, 0.90),
                           f50=crossing(fx, fp, 0.5))
    # matched incoherent controls: one parameter raised, the rest K-median
    km = by.get("K-median|none")
    matched = {}
    for par, v0 in (("e2", E2), ("e1", E1), ("e_ro", ERO)):
        rr = sorted([r for r in rows if r["base"].startswith(f"K-median:{par}=")],
                    key=lambda r: float(r["base"].split("=")[1]))
        if not rr or km is None:
            continue
        xs = [v0] + [float(r["base"].split("=")[1]) for r in rr]
        ps = [km["p_success"]] + [r["p_success"] for r in rr]
        x50 = crossing(xs, ps, 0.5)
        matched[par] = dict(rows=rr, x=xs, p_success=ps, x50=x50, x99=crossing(xs, ps, 0.99),
                            increment_at_50=(x50 - v0) if x50 is not None else None)
    out["matched_incoherent"] = matched
    # coherent families
    fams = {}
    for base in ("K-median", "none"):
        zero = by.get(f"{base}|none")
        for kind in ("OR", "CP", "RB", "ORe", "RBx"):
            for sgn in (1, -1):
                rr = [r for r in rows if r["base"] == base and r["kind"] == kind and r["value"] is not None
                      and np.sign(r["value"]) == sgn]
                if not rr or zero is None:
                    continue
                key = f"{base}|{kind}|{'+' if sgn > 0 else '-'}"
                fams[key] = dict(rows=sorted(rr, key=lambda x: abs(x["value"])), summary=family_summary(rr, zero))
    out["families"] = fams
    comp = {}
    for kind, par, field in (("OR", "e1", "r_sx"), ("CP", "e2", "r_cz"), ("RB", "e_ro", "p_assign")):
        m = matched.get(par)
        for sg in ("+", "-"):
            fk = f"K-median|{kind}|{sg}"
            if fk not in fams or fams[fk]["summary"]["x50"] is None:
                continue
            x50 = fams[fk]["summary"]["x50"]
            kw = C.coh_params(dict(base="K-median", kind=kind, eps=x50, phi=x50, theta=x50))
            e = equiv(kind, kw)
            inc = m["increment_at_50"] if m else None
            comp[fk] = dict(x50=x50, coherent_equiv_at_50=e.get(field), equiv=e, matched_param=par,
                            matched_incoherent_increment_at_50=inc,
                            ratio_incoherent_over_coherent=(inc / e[field]) if inc and e.get(field) else None)
    out["coherent_vs_incoherent_at_50"] = comp
    out["combined"] = sorted([r for r in rows if r["kind"] == "ALL"], key=lambda r: r["tag"])
    comb = out["combined"]
    km0 = by.get("K-median|none")
    csum = {}
    for nm, sel in (("all_three_same_sign", lambda sp: sp["s"] > 0 and sp["theta"] != 0),
                    ("mixed_sign_eps_phi_negative", lambda sp: sp["s"] < 0),
                    ("OR_and_CP_only", lambda sp: sp["s"] > 0 and sp["theta"] == 0)):
        rr = sorted([r for r in comb if sel(r["spec"])], key=lambda r: abs(r["spec"]["s"]))
        if not rr or km0 is None:
            continue
        xs = [0.0] + [abs(r["spec"]["s"]) for r in rr]
        ps = [km0["p_success"]] + [r["p_success"] for r in rr]
        pdns = [km0["p_do_not_start"]] + [r["p_do_not_start"] for r in rr]
        csum[nm] = dict(s=xs, p_success=ps, p_do_not_start=pdns, s99=crossing(xs, ps, 0.99), s50=crossing(xs, ps, 0.5),
                        prejob_s50=rising(xs, pdns, 0.5))
    out["combined_summary"] = csum
    coh = [r for r in rows if r["kind"] != "none"]
    nfc = sum(r["false_cert_tables_reported"] for r in coh)
    ncamp = sum(r["trials"] for r in coh)
    out["pooled"] = dict(points=len(coh), campaigns=ncamp, false_cert_tables_reported=nfc,
                         false_cert_campaigns=sum(r["false_cert_campaigns"] for r in coh),
                         false_cert_per_campaign_upper95=C.poisson_upper95(nfc) / ncamp,
                         p_false_cert_campaign_upper95=C.upper95_one_sided(
                             sum(r["false_cert_campaigns"] for r in coh), ncamp),
                         raw_false_counterfactual_tables=sum(r["raw_false_cert_tables_counterfactual"] for r in coh),
                         raw_target_tables=10 * ncamp,
                         points_with_wrong_key_growth_positive=sum(1 for r in coh if r["diag"]["wrong_key_growth_max"] > 0),
                         campaigns_at_those_points=sum(r["trials"] for r in coh if r["diag"]["wrong_key_growth_max"] > 0),
                         false_cert_tables_at_those_points=sum(r["false_cert_tables_reported"] for r in coh
                                                               if r["diag"]["wrong_key_growth_max"] > 0))
    out["pilot_points_excluded_lt_2000_campaigns"] = pilot
    out["all_points"] = rows
    C.dumpj(out, os.path.join(HERE, "results.json"))
    print("points", len(rows), "coherent campaigns", ncamp, "reported FC", nfc)
    for k, f in fams.items():
        s = f["summary"]
        print(f"{k:18s} x99 {s['x99']} x50 {s['x50']} zero_from {s['first_grid_value_success_0']} "
              f"pre50 {s['prejob_x50']} FC {s['false_cert_reported_total']}")
    print("baseline f99", out["baseline"]["f99"], "f50", out["baseline"]["f50"])


if __name__ == "__main__":
    main()
