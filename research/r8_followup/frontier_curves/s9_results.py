"""s9_results.py -- collect FR-C outputs into results.json (machine-readable summary).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s9_results.py
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


def J(n):
    p = os.path.join(OUT, n)
    return json.load(open(p)) if os.path.exists(p) else None


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    cat = J("s1_catalog.json")
    lay = J("s2_layout.json")
    idn = J("s3_identify.json")
    syn = J("s4_synth.json")
    chk = J("s5_rules_check.json")
    cal = J("s6a_proxy_calib.json")
    swp = J("s6b_proxy_sweep.json")
    alt = J("s6c_stage_alternatives.json")
    pre = J("s7_predict.json")
    res = dict(
        track="F1 / FR-C frontier_curves", date="2026-12-07", simulation_only=True,
        noise_models="assumed (SPEC section 6): K-median, K-good; no crosstalk, leakage, coherent errors, drift",
        catalog={r: {k: c[k] for k in ("p", "a", "b", "G", "r", "label_bits", "multiples", "multiples_labels", "anomalous")}
                 for r, c in cat["canonical"].items()},
        catalog_counts=cat["counts"],
        reference_r11=dict(curve=cat["reference_r11_project"]["curve"],
                           canonical_rule_picks_it=cat["reference_r11_project"]["canonical_rule_picks_it"],
                           r11_curves_over_F7=cat["reference_r11_project"]["all_r11_curves_over_F7"]),
        layout=dict(label_bits=lay["label_bits"],
                    shapes_k5=[dict(deg=s["degree_sequence"], edges=s["edges"], control=s["best_control"],
                                    dist=s["control_distance_profile"], count_d9=s["count_on_lattice"])
                               for s in lay["lattices"]["heavy_hex_d9"]["k5"]["shapes"]],
                    shapes_k6=[dict(deg=s["degree_sequence"], edges=s["edges"], control=s["best_control"],
                                    dist=s["control_distance_profile"], count_d9=s["count_on_lattice"])
                               for s in lay["lattices"]["heavy_hex_d9"]["k6"]["shapes"]],
                    trees6_maxdeg3_missing_on_heavy_hex=lay["shapes"]["trees6_maxdeg3_missing"]),
        identifiability={r: dict(m_default=t["m_default"], default=t["default"], smallest_identifiable=t["smallest_identifiable"],
                                 configs={k: dict(identifiable=v["identifiable"], min_tvd=v["min_tvd"], min_d2=v["min_d2"],
                                                  min_d2_pair=v["min_d2_pair"]) for k, v in t["rows"].items()})
                         for r, t in idn["table"].items()},
        synthesis=[{k: x[k] for k in ("tag", "r", "L", "k", "layout", "best_cz", "best_cz_depth", "best_sx",
                                      "lowered_cz_quartiles", "verified", "verify_max_dev", "proxy_best",
                                      "ngates_best")} for x in syn["results"]] if syn else None,
        rule_check=chk, proxy_calibration=cal["fitted"] if cal else None,
        proxy_calibration_rows=cal["rows"] if cal else None,
        sweep={k: dict(n90_worst=v["n90_worst"], per_key=v["per_key"], Va=v["Va"], Vb=v["Vb"], alpha1=v["alpha1"])
               for k, v in (swp or {}).get("rows", {}).items()},
        stage_alternatives={k: dict(n90_worst=v["n90_worst"], budget_cz=v["budget_cz"], dur_us=v["dur_us"],
                                    per_key=v["per_key"]) for k, v in (alt or {}).get("rows", {}).items()},
        prediction=pre,
        commands=[
            "cd /Users/topamini/code/양자연구/research/r8_followup/frontier_curves",
            "P='/Users/topamini/code/양자연구/.venv/bin/python -I'",
            "$P s1_catalog.py", "$P s2_layout.py", "$P s3_identify.py",
            "RAYON_NUM_THREADS=1 OMP_NUM_THREADS=1 FC_KLOW=6 FC_NPLACE=3 $P s4_synth.py 6",
            "$P s5_rules_check.py", "$P s6a_proxy_calib.py",
            "$P s6b_proxy_sweep.py 4 sims && $P s6b_proxy_sweep.py 4 power",
            "$P s6c_stage_alternatives.py 3", "$P s7_predict.py", "$P s9_results.py"],
        file_sha256={f: sha(os.path.join(HERE, f)) for f in sorted(os.listdir(HERE)) if f.endswith(".py")},
    )
    json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, default=float)
    print("results.json written")


if __name__ == "__main__":
    main()
