"""h1_d_kf.py -- V-eval3 / H1: key-free control circuit KF -- product law noiselessly and under the assumed noise.

  * own branch density-matrix simulator (h1lib.DM, closed-form channels, SPEC section 6 semantics) validated
    (a) noiseless DM == own state-vector law, (b) against the producer's dmsim laws (out/laws_dmsim.npz, comparison
    only) for KF and all 12 target/KAT files under K-median and K-median-x2.5 (laws compared per file ID; no key used)
  * KF law under the 9 settings: mutual information I(u;v) [nats/shot], TVD to the product of its marginals,
    max |P - PaPb|, N*I for N = 8,192 (upper bound of the expected log-growth of the independence e-value)
  * noise-component decomposition of the KF residual dependence (K-median: readout only, e1 only, e2 only,
    T1/T2 only, e2 + T1/T2)
  * timing match KF vs targets (own ASAP schedule, K-median and K-slow): stage measurement times, durations, CZ
Aggregated by role only.
"""
import collections
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1lib as H  # noqa: E402

N_CAMPAIGN = 8192


def law_dm(ops, s):
    return H.law_from_probs256(H.DM(s).run(ops).probs256())


def main():
    t0 = time.time()
    man = json.load(open(os.path.join(H.W8, "qasm", "manifest.json")))
    roles = {c["id"]: c["role"] for c in man["circuits"]}
    ops = {}
    for cid in roles:
        ops[cid], _ = H.load_qasm3(os.path.join(H.W8, "qasm", cid + ".qasm"))
    kf_id = [c for c, r in roles.items() if r == "kf"][0]
    prod = np.load(os.path.join(H.W8, "out", "laws_dmsim.npz"))
    out = {}

    # ---------------- validation of the own DM simulator
    val = collections.defaultdict(float)
    for cid in roles:
        p_sv = H.law_from_probs256(H.sim_noiseless(ops[cid]))
        p_dm0 = law_dm(ops[cid], H.setting("noiseless"))
        val["noiseless_DM_vs_statevector_max_tvd"] = max(val["noiseless_DM_vs_statevector_max_tvd"],
                                                         H.tvd(p_sv, p_dm0))
    for sname in ("K-median", "K-median-x2.5", "K-slow", "K-mcm5"):
        for cid in roles:
            L = law_dm(ops[cid], H.setting(sname))
            ref = prod[cid + "|" + sname]
            key = "vs_producer_dmsim_max_abs_" + sname + ("_kf" if roles[cid] == "kf" else "_targets_kats")
            val[key] = max(val[key], float(np.abs(L - ref).max()))
            val["sum_minus_1_max"] = max(val["sum_minus_1_max"], abs(L.sum() - 1))
    out["dm_validation"] = dict(val)

    # ---------------- KF under the 9 settings
    kf = {}
    for sname in H.SETTINGS9:
        L = law_dm(ops[kf_id], H.setting(sname))
        mi = H.mutual_info(L)
        mx, tvp = H.product_dev(L)
        ref = prod[kf_id + "|" + sname]
        kf[sname] = dict(I_nats_per_shot=mi, N_times_I=N_CAMPAIGN * mi, tvd_to_product=tvp, max_abs_dev_product=mx,
                         P_u0=float(L.sum(1)[0]), producer_dmsim_I=H.mutual_info(ref),
                         max_abs_diff_vs_producer=float(np.abs(L - ref).max()))
    out["kf_noisy"] = kf
    out["kf_noisy_max_I"] = max(v["I_nats_per_shot"] for v in kf.values())
    out["kf_noisy_max_N_I"] = max(v["N_times_I"] for v in kf.values())
    out["independence_threshold_log_1e7"] = float(np.log(1e7))

    # ---------------- decomposition (K-median)
    base = H.setting("K-median")
    variants = {
        "readout only": dict(base, e1=0.0, e2=0.0, T1=None, T2=None),
        "e1 only": dict(base, e2=0.0, ero=0.0, T1=None, T2=None),
        "e2 only": dict(base, e1=0.0, ero=0.0, T1=None, T2=None),
        "T1/T2 only": dict(base, e1=0.0, e2=0.0, ero=0.0),
        "e2 + T1/T2": dict(base, e1=0.0, ero=0.0),
        "all (K-median)": base,
    }
    dec = {}
    for name, s in variants.items():
        L = law_dm(ops[kf_id], s)
        dec[name] = dict(I_nats_per_shot=H.mutual_info(L), tvd_to_product=H.product_dev(L)[1])
    out["kf_decomposition_K_median"] = dec

    # ---------------- timing
    tim = {}
    for sname in ("K-median", "K-slow"):
        s = H.setting(sname)
        mts = {cid: H.schedule_times(ops[cid], s) for cid in roles}
        tgt = [cid for cid, r in roles.items() if r != "kf"]
        mean_m = np.mean([mts[c][0] for c in tgt], axis=0)
        kf_m = np.array(mts[kf_id][0])
        tim[sname] = dict(kf_duration_us=mts[kf_id][1] * 1e6,
                          target_kat_duration_us_range=[min(mts[c][1] for c in tgt) * 1e6,
                                                        max(mts[c][1] for c in tgt) * 1e6],
                          max_abs_stage_measure_time_diff_vs_target_mean_ns=float(np.abs(kf_m - mean_m).max() * 1e9))
    cz_kf = sum(1 for o in ops[kf_id] if o[0] == "cz")
    cz_t = [sum(1 for o in ops[c] if o[0] == "cz") for c in roles if roles[c] != "kf"]
    used = sorted({q for o in ops[kf_id] if o[0] == "cz" for q in o[1:]})
    tim["cz_kf"] = cz_kf
    tim["cz_targets_kats_range"] = [min(cz_t), max(cz_t)]
    tim["cz_targets_kats_median"] = float(np.median(cz_t))
    tim["kf_local_qubits_touched_by_cz"] = used
    tim["kf_cz_touching_control"] = sum(1 for o in ops[kf_id] if o[0] == "cz" and H.CTRL in o[1:])
    out["timing"] = tim
    out["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(HERE, "out", "h1_d_kf.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
