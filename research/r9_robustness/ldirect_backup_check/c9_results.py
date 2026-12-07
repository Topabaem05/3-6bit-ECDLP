"""c9_results.py -- independent checker: results.json from out/c1_laws.json, c3_summary.json, c4_checks.json,
c5_budget.json (key order only, no file IDs)."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


def lj(n):
    with open(os.path.join(OUT, n)) as fh:
        return json.load(fh)


def main():
    c1, c3, c4, c5 = lj("c1_laws.json"), lj("c3_summary.json"), lj("c4_checks.json"), lj("c5_budget.json")
    cells = c3["cells"]

    def row(k):
        r = cells[k]
        return dict(trials=r["trials"], n_success=r["n_success"], p_success=r["p_success"], wilson95=r["wilson95"],
                    outcomes=r["outcomes"], n_stop_at_A=r["n_stop_at_A"], n_invalid_B_in_run=r["n_invalid_B_in_run"],
                    gate_kat_pass_rate=r["gate_kat_pass_rate"], product_estimate=r["product_estimate"],
                    false_cert_raw_tables=r["false_cert_raw_tables"], kf_alarms=[r["kf_frozen_alarms"], r["kf_g_alarms"]],
                    producer=r.get("producer", {}).get("n_success"), producer_trials=r.get("producer", {}).get("trials"),
                    fisher_p_vs_producer=r.get("fisher_p_vs_producer"))
    diag = {d: {s: dict(eta_star=[round(v["eta_star_min"], 4), round(v["eta_star_max"], 4)],
                        growth_min=v["growth_min"], growth_argmin_key=v["growth_argmin_key"], naive_N=v["naive_N"],
                        classii_margin_min=v["classii_margin_min"])
                for s, v in c1["diag"][d].items()} for d in ("L", "H")}
    res = dict(
        track="r9 / ldirect_backup_check (independent checker of r9 / ldirect_backup)",
        date="2026-12-07", simulation_only=True,
        laws=dict(compare=c1["compare"], kf=c1["kf"], meta=c1["meta"], settings_equal_w8lib=c1["settings_equal_w8lib"]),
        diagnostics=diag,
        oc_cells={k: row(k) for k in sorted(cells)},
        totals=c3["totals"], ldirect_scan=c3["ldirect_scan"],
        side_checks=c4, budget=c5)
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print("results.json written:", len(res["oc_cells"]), "OC cells")


if __name__ == "__main__":
    main()
