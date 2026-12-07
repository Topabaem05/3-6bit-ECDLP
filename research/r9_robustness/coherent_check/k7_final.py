"""k7_final.py -- assemble results.json (checker verdict) from out/k0, k2, k4, k5, k6 and results_raw.json."""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cklib as K  # noqa: E402


def J(p):
    return json.load(open(os.path.join(HERE, p)))


def main():
    raw, k0, k2, k4, k5, k6 = (J("results_raw.json"), J("out/k0_selftest.json"), J("out/k2_lawcmp.json"),
                               J("out/k4_misc.json"), J("out/k5_fcstress.json"), J("out/k6_pointcmp.json"))
    C = raw["curves"]

    def th(g, k):
        return C[g]["thr_campaign"][k]
    pre = raw["prejob"]
    base = {r["x"]: r["p_success"] for r in C["baseline"]["rows"]}
    widen = {f: th("pure " + f, "x50") / th(f if f != "RB" else "RB", "x50")
             for f in ("OR+", "OR-", "CP+", "CP-", "RB")}
    rechecked = [
        dict(quantity="OR 50 % point on K-median (+/-)", producer="0.077 / 0.081",
             mine=f"{th('OR+','x50'):.4f} / {th('OR-','x50'):.4f}", agree=True),
        dict(quantity="OR P>=0.99 up to (+/-); success 0 from", producer="0.064 / 0.071; 0.09",
             mine=f"{th('OR+','x99'):.4f} / {th('OR-','x99'):.4f}; P = 0 at 0.09 (both signs)", agree=True),
        dict(quantity="CP 50 % point on K-median (+/-)", producer="0.094 / 0.096",
             mine=f"{th('CP+','x50'):.4f} (0.0939 on the producer's grid) / {th('CP-','x50'):.4f}", agree=True),
        dict(quantity="CP P>=0.99 up to (+/-); success 0 from", producer="0.080 / 0.082; 0.11",
             mine=f"{th('CP+','x99'):.4f} / {th('CP-','x99'):.4f}; P = 0 at 0.11", agree=True),
        dict(quantity="RB(y) 50 % point on K-median; P>=0.99 up to; 0 from", producer="0.525; 0.457; 0.6",
             mine=f"{th('RB','x50'):.4f} (extra grid point 0.525: P = 0.600); {th('RB','x99'):.4f}; P = 0 at 0.6",
             agree=True),
        dict(quantity="pure coherent 50 % points OR+/OR-/CP+/CP-/RB", producer="0.108/0.116/0.127/0.142/0.635",
             mine="/".join(f"{th('pure ' + g, 'x50'):.4f}" for g in ("OR+", "OR-", "CP+", "CP-", "RB")), agree=True),
        dict(quantity="'without incoherent noise the limits are 25-35 % wider' (F1)", producer="25-35 %",
             mine=", ".join(f"{g} +{100 * (v - 1):.0f} %" for g, v in widen.items()), agree=False),
        dict(quantity="baseline K-median x f P(success) 1 / 1.5 / 1.6 / 1.7 / 1.8 / 2",
             producer="1.0000 / 0.9995 / 0.9835 / 0.6515 / 0.0375 / 0.0000",
             mine=" / ".join(f"{base[f]:.4f}" for f in (1.0, 1.5, 1.6, 1.7, 1.8, 2.0)), agree=True),
        dict(quantity="baseline f99 / f50", producer="1.56 / 1.72",
             mine=f"{[r for r in raw['producer_comparison'] if r['quantity'] == 'baseline f99'][0]['mine']:.3f} / "
                  f"{[r for r in raw['producer_comparison'] if r['quantity'] == 'baseline f50'][0]['mine']:.3f}",
             agree=True),
        dict(quantity="damage ratio CP / RB / OR", producer="2.77-2.89 / 1.90 / 1.23-1.35",
             mine=f"{raw['damage_ratio']['CP-']['ratio']:.2f}-{raw['damage_ratio']['CP+']['ratio']:.2f} / "
                  f"{raw['damage_ratio']['RB']['ratio']:.2f} / {raw['damage_ratio']['OR-']['ratio']:.2f}-"
                  f"{raw['damage_ratio']['OR+']['ratio']:.2f}", agree=True),
        dict(quantity="combined OR+CP+RB s99 / s50", producer="0.51 / 0.645 (grid 0.5, 0.6, 0.7)",
             mine=f"{th('ALL','x99'):.3f} / {th('ALL','x50'):.3f} (grid 0.5, 0.55, 0.6, 0.65, 0.7; P(0.55) = "
                  f"{[r for r in C['ALL']['rows'] if abs(r['x'] - 0.55) < 1e-9][0]['p_success']:.4f})", agree=False),
        dict(quantity="combined mixed-sign s50; OR+CP only P at s = 0.7", producer="0.60; 0.875",
             mine=f"{th('ALL mixed','x50'):.3f} (refined grid); "
                  f"{C['OR+CP']['rows'][0]['p_success']:.4f}", agree=True),
        dict(quantity="reported false certifications, coherent scenarios", producer="0 / 314,000 (UB 9.5e-6)",
             mine=f"{raw['pooled']['false_cert_campaigns']} / {raw['pooled']['coherent_campaigns']} "
                  f"(UB {raw['pooled']['upper95_per_campaign']:.1e}); counterfactual wrong-key target tables "
                  f"{raw['pooled']['counterfactual_wrong_key_target_tables']} / {raw['pooled']['target_tables']}",
             agree=True),
        dict(quantity="FC stress: wrong key favoured, passes 9 pair tests, blocked by independence test",
             producer="182 pairs / 42 points; 55 pairs pass in some table; 0 false in 312,800 tables",
             mine=f"{k5['n_pairs_g_wrong_positive']} pairs at {k5['n_scenarios_with_positive']} of the producer's "
                  f"scenarios (per-scenario counts identical); "
                  f"{sum(1 for r in k5['rows'] if r['p_wrong_passes_all9'] > 0)} pairs pass in some table, "
                  f"{k5['n_pairs_wrong_passes_eq_1']} in all; independence reject max {k5['max_p_indep_reject']}; "
                  f"0 false in {k5['total_tables']} tables", agree=True),
        dict(quantity="pre-job DNS 50 % point RB(y)", producer="theta ~ 0.15",
             mine=f"{pre['RB']['x50']:.3f} (P(DNS) at 0.15 = "
                  f"{[d for x, d in zip(pre['RB']['x'], pre['RB']['p_do_not_start']) if abs(x - 0.15) < 1e-9][0]})",
             agree=False),
        dict(quantity="pre-job DNS 50 % point OR (+/-)", producer="~0.18 (0.177)",
             mine=f"{pre['OR']['x50']:.3f} / {pre['OR-']['x50']:.3f}", agree=True),
        dict(quantity="pre-job CP", producer="never", mine="P(DNS) = 0 for phi up to pi", agree=True),
        dict(quantity="pre-job RBx; combined s; OR+CP", producer="between 1.3 and 1.6; ~0.35; never",
             mine=f"between 1.45 (0) and 1.6 (0.999); {pre['ALL']['x50']:.3f}; P(DNS) = 0 at s = 0.7", agree=True),
        dict(quantity="stop attribution structure", producer="SWAP/PIPELINE, KF alarm, OG 0; KF-G never deciding; "
             "canary only RB >= 0.65 / RBx >= 1.6",
             mine=f"flags over {raw['pooled']['all_campaigns']} campaigns: {raw['flags_total']}; KF-G alarms only at "
                  "RB 0.6 (1, with KAT not certified) and RB 0.7 (542, all with canary failure); canary only at "
                  "RB 0.65 (pure), 0.7, RBx 1.6", agree=True),
        dict(quantity="simulator cross-check", producer="Aer: 30 comparisons, worst ratio 1.03",
             mine=f"own simulator vs producer laws: {k2['n_laws']} laws, {k2['n_scenarios']} scenarios, max TVD "
                  f"{k2['max_tvd_all']:.1e} (only combined points with 5th-decimal parameter rounding; others <= 2e-14)",
             agree=True),
        dict(quantity="F8 KF MI at OR eps = 0.03; KF-G log E", producer="1.2e-3 nats/shot; max ~ -22",
             mine=f"{k4['F8_KF_mi_nats_per_shot_by_eps']['0.03']:.2e}; median {k4['F8_kfg_logE_at_eps_0p03']['median']:.1f}, "
                  f"max {k4['F8_kfg_logE_at_eps_0p03']['max']:.1f} of 2,000, 0 alarms", agree=True),
        dict(quantity="F9 prejob_v41.report CALZXT_minus_CALZ_err never produced", producer="bug",
             mine=f"confirmed: key present = {k4['F9']['has_CALZXT_minus_CALZ_err']}", agree=True),
    ]
    out = dict(
        verdict="PARTLY CONFIRMED",
        summary=("All simulator laws agree with the producer's to machine precision; every per-point probability "
                 "agrees within Monte Carlo error (60 common points, max |z| 2.29); 0 false certifications confirmed. "
                 "Not confirmed as stated: combined s99 (0.51 -> 0.55) and pre-job RB(y) DNS 50 % point (0.15 -> 0.18) "
                 "are coarse-grid interpolation artefacts; the F1 sentence '25-35 % wider' does not match the "
                 "producer's own 50 % points (20-48 %)."),
        rechecked=rechecked, selftest=k0, law_comparison=k2, point_comparison=dict(k6, rows=k6["rows"]),
        misc=k4, fc_stress=dict(k5, rows=k5["rows"]), aggregates=raw,
        constraints=dict(simulation_only=True, ibm=False, credentials=False, git=False, cores="<= 2",
                         referee_sealed_read=False, file_id_to_key_mapping_written=False))
    K.dumpj(out, os.path.join(HERE, "results.json"))
    for r in rechecked:
        print(("OK " if r["agree"] else "XX ") + r["quantity"], "|", r["producer"], "|", r["mine"])


if __name__ == "__main__":
    main()
