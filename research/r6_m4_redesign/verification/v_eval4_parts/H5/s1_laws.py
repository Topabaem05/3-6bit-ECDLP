"""s1_laws.py -- V-eval4 / H5: noise laws used by the null simulation (model inputs), with checks.

Sources (read in place, never modified):
  verification/v_eval3_parts/H5/out/laws_h5.npz   key-indexed laws (own DM of an earlier independent verifier):
                                                   'key<d>|<setting>' and 'KF|<setting>'  (no file IDs)
  w8_hdirect/out/laws_dmsim.npz                    producer dmsim laws, ID-indexed: used ONLY in memory for an
                                                   aggregated set-wise cross-check and for the CALA/CALB laws
  w11_campaign_v4/out/cal_laws_x4.npz              CALC/CALD laws
Writes laws/laws_v41_h5.npz (key-indexed + KF + CAL only; no file ID) and out/s1_laws.json (aggregates only).
Own checks: class-(ii) margin of every key law under the own rule-S statistic (label check), KF law structure
(mutual information, distance to the product of its marginals, best key margin), ideal-law sanity.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h5lib as H  # noqa: E402

SRC_KEY = os.path.join(H.R6, "verification", "v_eval3_parts", "H5", "out", "laws_h5.npz")
SRC_DM = os.path.join(H.R6, "w8_hdirect", "out", "laws_dmsim.npz")
SRC_CAL = os.path.join(H.R6, "w11_campaign_v4", "out", "cal_laws_x4.npz")


def main():
    t0 = time.time()
    reg, rsha = H.load_registration()
    pre, psha = H.load_prereg(reg)
    rs = H.RuleS3(pre)
    zk = np.load(SRC_KEY)
    zd = np.load(SRC_DM)
    zc = np.load(SRC_CAL)
    laws, res = {}, {}
    # ---- ideal sanity (own)
    ideal = np.array([H.ideal_law(d) for d in H.KEYS])
    res["ideal_sum_max_dev"] = float(np.abs(ideal.sum(1) - 1).max())
    res["ideal_marginals_key_independent_max_dev"] = float(max(
        np.abs(H.marg(ideal[d])[0] - H.marg(ideal[0])[0]).max() for d in range(10)))
    res["kf_ideal_is_product"] = bool(abs(H.mutual_info(H.kf_ideal_law())) < 1e-12)
    res["kf_ideal_P_v0_v1"] = [float(H.kf_ideal_law()[0]), float(H.kf_ideal_law()[1])]
    # ---- key-indexed laws + label check + cross-check with producer laws (aggregated)
    cross = {}
    margins, kfinfo = {}, {}
    for s in H.SETTINGS:
        mine = {}
        for d in H.KEYS:
            a = np.asarray(zk[f"key{d}|{s}"], float).ravel()
            mine[f"key{d}"] = a / a.sum()
        a = np.asarray(zk[f"KF|{s}"], float).ravel()
        mine["KF"] = a / a.sum()
        for k, v in mine.items():
            laws[f"{k}|{s}"] = v
        for c in ("CALA", "CALB"):
            a = np.asarray(zd[f"{c}|{s}"], float).ravel()
            laws[f"{c}|{s}"] = a / a.sum()
        for c in ("CALC", "CALD"):
            a = np.asarray(zc[f"{c}|{s}"], float).ravel()
            laws[f"{c}|{s}"] = a / a.sum()
        # producer ID-indexed laws: nearest key-indexed law (memory only; only aggregates are kept)
        ents = [k for k in zd.files if k.endswith("|" + s) and not k.startswith("CAL")]
        names = list(mine)
        M = np.array([mine[n] for n in names])
        best_diff, hits, min_second = 0.0, {}, np.inf
        for e in ents:
            q = np.asarray(zd[e], float).ravel()
            q = q / q.sum()
            dif = np.abs(M - q[None, :]).max(1)
            i = int(dif.argmin())
            best_diff = max(best_diff, float(dif[i]))
            hits[names[i]] = hits.get(names[i], 0) + 1
            second = float(np.sort(dif)[1])
            min_second = min(min_second, second)
            if second < 1e3 * max(float(dif[i]), 1e-15):
                raise RuntimeError("ambiguous nearest law")
        cross[s] = dict(n_producer_laws=len(ents), max_abs_diff_to_nearest=best_diff,
                        min_abs_diff_to_second_nearest=min_second,
                        n_distinct_matched=len(hits), multiplicity_sorted=sorted(hits.values()),
                        keys_2_3_matched_twice=bool(hits.get("key2") == 2 and hits.get("key3") == 2),
                        kf_matched_once=bool(hits.get("KF") == 1))
        # own label check: class-(ii) margin min_j E_Q[f_d - f_j] of the law labelled key d
        Ef = rs.f @ np.array([mine[f"key{d}"] for d in H.KEYS]).T          # (10 stat j, 10 law d)
        mg = [float(min(Ef[d - 1, d - 1] - Ef[j, d - 1] for j in range(10) if j != d - 1)) for d in H.KEYS]
        margins[s] = dict(min_margin=min(mg), argmin_key_law=int(np.argmin(mg)) + 1,
                          all_positive=bool(min(mg) > 0))
        q = mine["KF"]
        a, b = H.marg(q)
        prod = np.outer(a[0], b[0]).ravel()
        Efk = rs.f @ q
        kmg = [float(min(Efk[d - 1] - Efk[j] for j in range(10) if j != d - 1)) for d in H.KEYS]
        kfinfo[s] = dict(mi_nats_per_shot=H.mutual_info(q), tvd_to_product_of_marginals=float(0.5 * np.abs(q - prod).sum()),
                         P_u0=float(a[0][0]), best_key_margin=max(kmg), n_keys_positive_margin=int(sum(m > 0 for m in kmg)))
    os.makedirs(os.path.dirname(H.LAWS_FILE), exist_ok=True)
    np.savez(H.LAWS_FILE, **laws)
    out = dict(task="V-eval4 H5 s1_laws", registration_sha256=rsha, prereg_sha256=psha,
               sources={os.path.relpath(p, H.R6): H.sha256_file(p) for p in (SRC_KEY, SRC_DM, SRC_CAL)},
               output=dict(file=os.path.relpath(H.LAWS_FILE, H.HERE), sha256=H.sha256_file(H.LAWS_FILE),
                           n_arrays=len(laws), names_pattern="key<d>|<s>, KF|<s>, CAL[A-D]|<s> (no file ID)"),
               ideal=res, cross_check_vs_producer_dmsim=cross, key_law_class_ii_margins=margins, kf_law=kfinfo,
               summary=dict(max_abs_diff_vs_producer=max(v["max_abs_diff_to_nearest"] for v in cross.values()),
                            all_settings_11_distinct=all(v["n_distinct_matched"] == 11 for v in cross.values()),
                            all_key_laws_positive_margin=all(v["all_positive"] for v in margins.values()),
                            min_key_margin=min(v["min_margin"] for v in margins.values()),
                            kf_mi_range=[min(v["mi_nats_per_shot"] for v in kfinfo.values()),
                                         max(v["mi_nats_per_shot"] for v in kfinfo.values())],
                            kf_best_key_margin_max=max(v["best_key_margin"] for v in kfinfo.values())),
               seconds=round(time.time() - t0, 2))
    os.makedirs(H.OUT, exist_ok=True)
    with open(os.path.join(H.OUT, "s1_laws.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out["summary"], indent=1), out["seconds"], "s")


if __name__ == "__main__":
    main()
