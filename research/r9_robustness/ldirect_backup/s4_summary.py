"""s4_summary.py -- aggregate the OC chunks (out/chunks/*.npz) into out/s4_summary.json: per (design, N, setting)
outcome counts, Wilson intervals, stop / invalid reasons, per-key rates (KEY order), KF-G statistics, H3 threshold
checks, expected QPU usage (R5 model, out/s5_budget.json), L-direct vs H-direct comparison, and consistency of this
track's H-direct numbers with the frozen v4.1 OC (w13 protocol out/p3_oc.json, aggregated file).
Run: python -I -B s4_summary.py
"""
import sys

sys.dont_write_bytecode = True
import glob  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from scipy.stats import fisher_exact  # noqa: E402

import ldlib as LD  # noqa: E402

H3 = {"K-median": 0.99, "K-layered": 0.95, "K-median-x1.5": 0.90}
PAT = re.compile(r"([LH])_N(\d+)_(.+)_(\d{6})\.npz$")


def main():
    cells = {}
    for f in sorted(glob.glob(os.path.join(LD.OUT, "chunks", "*.npz"))):
        if f.endswith(".tmp.npz"):
            continue
        m = PAT.search(os.path.basename(f))
        des, N, s, st = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
        z = np.load(f)
        cells.setdefault((des, N, s), []).append((st, {k: z[k] for k in z.files}))
    bud = LD.loadj(os.path.join(LD.OUT, "s5_budget.json"))
    out = dict(note="KEY order d = 1..10; no file IDs", cells={})
    for (des, N, s), lst in sorted(cells.items()):
        lst.sort(key=lambda t: t[0])
        a = LD.merge([b for _, b in lst])
        sm = LD.summarize(a, f"{LD.DESIGNS[des]}|N={N}|{s}")
        bN = bud["by_N"].get(str(N))
        if bN:
            cc = bN["designs"][LD.DESIGNS[des]]["costs_s"]
            pr = sm["n_run_B"] / sm["trials"]
            sm["qpu_usage_s"] = {k: dict(mean=cc["A"][k] + pr * cc["B"][k], path_A=cc["A"][k], path_A_B=cc["A->B"][k])
                                 for k in cc["A"]}
            sm["cap_sums_s"] = dict(path_A=bN["cap_sum_A"], path_A_B=bN["cap_sum_A_B"],
                                    mean=bN["cap_sum_A"] + pr * (bN["cap_sum_A_B"] - bN["cap_sum_A"]))
        if s in H3:
            sm["h3_threshold"] = H3[s]
            sm["h3_pass_point"] = sm["p_success"] >= H3[s]
            sm["h3_pass_wilson_lower"] = sm["wilson95_success"][0] >= H3[s]
        out["cells"][f"{des}|{N}|{s}"] = sm
        print(f"{des} N={N:6d} {s:15s} T={sm['trials']:6d} succ={sm['n_success']:6d} p={sm['p_success']:.4f} "
              f"W=[{sm['wilson95_success'][0]:.4f},{sm['wilson95_success'][1]:.4f}] stopA={sm['n_stop_at_A']:5d} "
              f"invB={sm['n_invalid_B']:5d} part={sm['outcomes']['partial']:5d} FC={sm['false_cert_campaigns_reported']} "
              f"rawFC={sm['raw_B_false_cert_tables_total']} KFG A/B={sm['kfg_alarms_A']}/{sm['kfg_alarms_B_all_trials']} "
              f"kat={sm['gate_kat_pass_rate_by_k']}", flush=True)
    # comparison L vs H at the registered N
    comp = {}
    for s in ["K-median", "K-layered", "K-median-x1.5", "K-median-x2", "K-good", "K-slow", "K-mcm3", "K-mcm5",
              "K-median-x2.5"]:
        kl, kh = f"L|8192|{s}", f"H|8192|{s}"
        if kl in out["cells"] and kh in out["cells"]:
            L_, H_ = out["cells"][kl], out["cells"][kh]
            tab = [[L_["n_success"], L_["trials"] - L_["n_success"]], [H_["n_success"], H_["trials"] - H_["n_success"]]]
            comp[s] = dict(L_p_success=L_["p_success"], L_wilson=L_["wilson95_success"], H_p_success=H_["p_success"],
                           H_wilson=H_["wilson95_success"], difference_H_minus_L=H_["p_success"] - L_["p_success"],
                           fisher_two_sided_p=float(fisher_exact(tab)[1]),
                           L_stop_at_A=L_["p_stop_at_A"], H_stop_at_A=H_["p_stop_at_A"],
                           L_false_cert=L_["false_cert_campaigns_reported"], H_false_cert=H_["false_cert_campaigns_reported"],
                           L_mean_pess_per_pub_s=L_.get("qpu_usage_s", {}).get("pess_per_pub", {}).get("mean"),
                           H_mean_pess_per_pub_s=H_.get("qpu_usage_s", {}).get("pess_per_pub", {}).get("mean"))
    out["comparison_N8192"] = comp
    # frozen v4.1 OC (w13 protocol p3_oc.json): this track's H-direct vs the frozen numbers
    p3 = LD.loadj(os.path.join(LD.W13P, "out", "p3_oc.json"))
    cons = {}
    for s, v in p3["scenarios"].items():
        kh = f"H|8192|{s}"
        if kh in out["cells"]:
            mine = out["cells"][kh]
            tab = [[mine["n_success"], mine["trials"] - mine["n_success"]],
                   [v["v41"]["n_success"], v["trials"] - v["v41"]["n_success"]]]
            cons[s] = dict(this_track=[mine["n_success"], mine["trials"]], frozen_p3=[v["v41"]["n_success"], v["trials"]],
                           fisher_two_sided_p=float(fisher_exact(tab)[1]))
    out["hdirect_vs_frozen_p3_oc"] = cons
    # previous L-direct report (w11 s7, no KF, N = 16,384 / 40,960) for reference
    s7 = LD.loadj(os.path.join(LD.W11, "out", "s7_ldirect.json"))
    out["w11_s7_ldirect_no_kf"] = {N: {s: dict(p_success=v["p_success"], trials=v["trials"])
                                       for s, v in o["scenarios"].items()} for N, o in s7["by_N"].items()}
    # N needed (L-direct): smallest scanned N meeting each H3 threshold (point and Wilson lower)
    need = {}
    for s, thr in H3.items():
        ok_pt, ok_w = None, None
        for N in sorted({int(k.split("|")[1]) for k in out["cells"] if k.startswith("L|")}):
            c = out["cells"].get(f"L|{N}|{s}")
            if c is None:
                continue
            if ok_pt is None and c["p_success"] >= thr:
                ok_pt = N
            if ok_w is None and c["wilson95_success"][0] >= thr:
                ok_w = N
        need[s] = dict(threshold=thr, smallest_scanned_N_point=ok_pt, smallest_scanned_N_wilson_lower=ok_w)
    out["ldirect_N_needed_scan"] = need
    out["false_cert_reported_total"] = {d: sum(v["false_cert_campaigns_reported"] for k, v in out["cells"].items()
                                               if k.startswith(d + "|")) for d in ("L", "H")}
    out["raw_B_false_cert_tables_total"] = {d: sum(v["raw_B_false_cert_tables_total"] for k, v in out["cells"].items()
                                                   if k.startswith(d + "|")) for d in ("L", "H")}
    out["campaigns_total"] = {d: sum(v["trials"] for k, v in out["cells"].items() if k.startswith(d + "|"))
                              for d in ("L", "H")}
    out["kfg_alarms_total"] = {d: dict(A=sum(v["kfg_alarms_A"] for k, v in out["cells"].items() if k.startswith(d + "|")),
                                       B=sum(v["kfg_alarms_B_all_trials"] for k, v in out["cells"].items()
                                             if k.startswith(d + "|"))) for d in ("L", "H")}
    LD.dumpj(out, os.path.join(LD.OUT, "s4_summary.json"))
    print("comparison", {s: (round(v["L_p_success"], 4), round(v["H_p_success"], 4)) for s, v in comp.items()})
    print("H vs frozen", cons)
    print("N needed", need)
    print("totals", out["campaigns_total"], "FC", out["false_cert_reported_total"], "raw", out["raw_B_false_cert_tables_total"],
          "KFG", out["kfg_alarms_total"])


if __name__ == "__main__":
    main()
