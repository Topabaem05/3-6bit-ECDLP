"""ck_results.py -- machine-readable results.json of the checker (from out/ck_summary.json, out/ck_v0.json,
out/ck_v1_aer.json).  Numbers only from evidence files."""
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ck_lib as K  # noqa: E402


def loadj(p):
    with open(os.path.join(HERE, p)) as fh:
        return json.load(fh)


S = loadj("out/ck_summary.json")
V0 = loadj("out/ck_v0.json")
V1 = loadj("out/ck_v1_aer.json") if os.path.exists(os.path.join(HERE, "out/ck_v1_aer.json")) else None

rows = []
for nm, v in S["fixed"].items():
    p = S["producer"].get(nm, {})
    rows.append(dict(scenario=nm, campaigns=v["campaigns"], checker=dict(
        p_start=v["p_start"], p_run_b=v["p_run_b"], p_b_valid=v["p_b_valid"], p_success=v["p_success"],
        p_success_wilson=v["p_success_wilson"], e_correct=v["e_correct"], kat_gate_stop=v["stopA"]["kat_not_cert_only"],
        invalid_B_of_run_b=v["invalidB_frac_of_run_b"]["any"], prejob=v["pre_reasons"], eta_min=v["info"]["eta_min"],
        kf0_cell0=v["info"]["kf0_cell0"], false_cert=v["false_cert"]),
        producer=dict(p_start=p.get("p_start_sampled"), p_run_b=p.get("p_run_b"), p_b_valid=p.get("p_job_b_valid"),
                      p_success=p.get("p_success"), e_correct=p.get("expected_correct_certifications"))))
rrows = []
for nm, v in S["random"].items():
    p = S["producer"].get(nm, {})
    rrows.append(dict(scenario=nm, devices=v["devices"], campaigns_stage1=v["campaigns"], checker=dict(
        p_start=v["p_start"], p_run_b=v["p_run_b"], p_b_valid=v["p_b_valid"], p_success=v["p_success"],
        p_success_device_clustered_ci95=v["p_success_cluster_ci"], p_success_naive_wilson=v["p_success_wilson"],
        p_start_and_success=v["p_start_and_success"], e_correct=v["e_correct"], p_good_day=v["p_good_day"],
        p_good_day_wilson=v["p_good_day_wilson"], device_p_hist=v["device_p_hist"], stopA=v["stopA"],
        invalid_B_of_run_b=v["invalidB_frac_of_run_b"], prejob_reasons=v["pre_reasons"], dev2x2=v["dev2x2"],
        twobytwo_campaigns=v["twobytwo"], auc=v["auc"], frac_eta_below_x15=v["frac_eta_below_x15"],
        frac_eta_below_x2=v["frac_eta_below_x2"], p_start_device_min=v["p_start_device_min"], kf_mi_max=v["kf_mi_max"],
        kfgA_logE_max=v["kfgA_logE_max"], false_cert=v["false_cert"]),
        producer=dict(p_start=p.get("p_start_sampled"), p_run_b=p.get("p_run_b"), p_b_valid=p.get("p_job_b_valid"),
                      p_success=p.get("p_success"), p_success_wilson=p.get("p_success_wilson"),
                      p_success_device_clustered_ci95=(S["producer_cluster_ci"].get(nm) or {}).get("cluster_ci"),
                      e_correct=p.get("expected_correct_certifications"), p_good_day=p.get("p_good_day"),
                      p_good_day_wilson=p.get("p_good_day_wilson"), auc=p.get("auc_good_day"),
                      frac_eta_below=p.get("frac_devices_eta_below"))))
res = dict(
    format="r9-hetero-check/1", role="INDEPENDENT CHECKER", date="2026-12-08",
    campaign_sha256=K.CAMPAIGN_SHA, simulation_only=True, referee_sealed_read=False, id_key_mapping_written=False,
    self_validation=V0, aer_check=V1, fixed=rows, random=rrows, pooled=S.get("pooled"),
    false_cert_total=S["false_cert_total"], producer_arith=S["producer_arith"],
    producer_cluster_ci=S["producer_cluster_ci"])
K.dumpj(res, os.path.join(HERE, "results.json"))
print("written results.json")
