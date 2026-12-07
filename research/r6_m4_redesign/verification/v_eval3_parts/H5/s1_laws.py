"""s1_laws.py -- H5: own laws of the delivered H-direct circuits (13 files) under the 9 SPEC settings.

1. own noiseless branch state-vector simulator -> which key each target/KAT file carries (kept IN MEMORY only),
   KF noiseless law vs delta(u=0) x F16(1/32 - v/16);
2. own exact branch density-matrix simulator -> 13 x 9 noisy laws;
3. side-by-side comparison with the producer's dmsim laws (w8_hdirect/out/laws_dmsim.npz) -- aggregated only;
4. writes out/laws_h5.npz with arrays named 'key<d>|<setting>' (targets, key order) and 'KF|<setting>'.
   No file ID is written next to a key anywhere.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

import h5lib as H


def main():
    t0 = time.time()
    tids, kids, kfid = H.roles()
    S = H.settings()
    ideal = {d: H.ideal_uv(d) for d in H.KEYS}
    u = np.arange(16)
    kf_ideal = np.zeros((16, 16))
    kf_ideal[0] = H.fej(16, 1 / 32 - u / 16)
    prod = np.load(os.path.join(H.ROOT, "w8_hdirect", "out", "laws_dmsim.npz"))

    # ---- noiseless: key identification (memory only)
    key_of = {}
    tvd_true, tvd_next = [], []
    for fid in tids + kids:
        P = H.sv_noiseless(H.load_ops(fid))
        tv = {d: 0.5 * np.abs(P - ideal[d]).sum() for d in H.KEYS}
        d = min(tv, key=tv.get)
        key_of[fid] = d
        tvd_true.append(tv[d])
        tvd_next.append(min(v for k, v in tv.items() if k != d))
    tkeys = sorted(key_of[f] for f in tids)
    kkeys = sorted(key_of[f] for f in kids)
    Pkf = H.sv_noiseless(H.load_ops(kfid))
    kf_tvd = 0.5 * np.abs(Pkf - kf_ideal).sum()
    kf_mi0 = H.mutual_info(Pkf)

    # ---- noisy laws (own DM) and comparison with producer laws
    laws = {}
    cmp_max = {"target": 0.0, "kat": 0.0, "kf": 0.0}
    kat_vs_target = 0.0
    dm0_max = 0.0
    for fid in tids + kids + [kfid]:
        ops = H.load_ops(fid)
        P0 = H.MyDM(None).run(ops)
        ref0 = kf_ideal if fid == kfid else ideal[key_of[fid]]
        dm0_max = max(dm0_max, 0.5 * np.abs(P0 - ref0).sum())
        role = "kf" if fid == kfid else ("kat" if fid in kids else "target")
        for s in H.SETTING_ORDER:
            P = H.MyDM(S[s]).run(ops)
            Q = prod[fid + "|" + s]
            cmp_max[role] = max(cmp_max[role], float(np.abs(P - Q).max()))
            if role == "kf":
                laws["KF|" + s] = P
            elif role == "target":
                laws["key%d|%s" % (key_of[fid], s)] = P
            else:
                laws["_kat%d|%s" % (key_of[fid], s)] = P
    for d in kkeys:
        for s in H.SETTING_ORDER:
            kat_vs_target = max(kat_vs_target, float(np.abs(laws["_kat%d|%s" % (d, s)] - laws["key%d|%s" % (d, s)]).max()))
    save = {k: v for k, v in laws.items() if not k.startswith("_")}
    # write arrays in sorted name order (key order), never in file-ID order
    np.savez(os.path.join(H.OUT, "laws_h5.npz"), **{k: save[k] for k in sorted(save)})

    # ---- KF law diagnostics per setting
    kf_diag = {}
    for s in H.SETTING_ORDER:
        P = laws["KF|" + s]
        Q = np.outer(P.sum(1), P.sum(0))
        kf_diag[s] = dict(MI_nats_per_shot=H.mutual_info(P), tvd_to_product=float(0.5 * np.abs(P - Q).sum()),
                          N_times_MI_at_8192=8192 * H.mutual_info(P), sum=float(P.sum()), min=float(P.min()))
    res = dict(
        noiseless=dict(target_keys_sorted=tkeys, kat_keys_sorted=kkeys, max_tvd_true_key=float(max(tvd_true)),
                       min_tvd_other_key=float(min(tvd_next)), kf_tvd_to_product_formula=float(kf_tvd),
                       kf_noiseless_MI=kf_mi0, own_dm_zero_noise_max_tvd=float(dm0_max)),
        own_dm_vs_producer_dmsim_maxabs=cmp_max,
        kat_law_minus_target_law_same_key_maxabs=kat_vs_target,
        kf_noisy_law=kf_diag,
        n_laws=len(laws), seconds=round(time.time() - t0, 1),
        note="key identification done in memory with the own noiseless simulator; nothing links file IDs to keys")
    json.dump(res, open(os.path.join(H.OUT, "s1_laws.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
