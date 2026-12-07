"""t1_laws.py -- own noiseless laws of every registered circuit (13 delivered, CALA..CALD, pre-job KF0, CALZ, CALT,
CALZXT), own key identification (in memory only), comparison with the pinned ideal laws and with the producer's exact
noisy laws (W8 dmsim / X4 CAL) that the pipeline simulation (t7) uses as input data.
Writes KEY-indexed laws only (out/laws_by_key.npz: no file ID)."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h8lib as L  # noqa: E402

SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2",
            "K-median-x2.5"]


def delivered(c):
    man = L.loadj(os.path.join(L.R6, "w8_hdirect/qasm/manifest.json"))
    out = {}
    for row in man["files"] if "files" in man else man["circuits"]:
        cid = row["id"]
        p = os.path.join(L.R6, "w8_hdirect/qasm", f"{cid}.qasm")
        txt = open(p).read()
        if L.sha256_bytes(txt.encode()) != row["sha256"]:
            raise RuntimeError("delivered file differs from manifest")
        out[cid] = txt
    return out


def identify(c):
    """Own key identification of the delivered circuits (memory only).  Returns {id: (role, key, own law)}."""
    roles = {p["id"]: p["role"] for j in c["jobs"] for p in j["pubs"]}
    ideal = {d: L.ideal_key_law(d) for d in L.KEYS}
    res = {}
    texts = delivered(c)
    for cid, txt in texts.items():
        P = L.law_of_text(txt)
        role = roles[cid]
        if role in ("target", "kat"):
            tv = {d: L.tvd(P, ideal[d]) for d in L.KEYS}
            best = min(tv, key=tv.get)
            second = sorted(tv.values())[1]
            res[cid] = dict(role=role, key=best, law=P, tvd_best=tv[best], tvd_second=second)
        else:
            res[cid] = dict(role=role, key=None, law=P, tvd_best=L.tvd(P, L.ideal_kf_law()), tvd_second=None,
                            product_tvd=L.product_tvd(P))
    return res


def main():
    t0 = time.time()
    c, csha = L.registration()
    RS = L.load_sut("w9_rules3/rule_s_v3.py", "rule_s_v3_sut")
    # own ideal laws vs pinned rule module's ideal laws (comparison only)
    ideal_cmp = max(L.tvd(L.ideal_key_law(d), RS.ideal_joint(d, 4, 4, 11)) for d in L.KEYS)
    ideal_min_sep = min(L.tvd(L.ideal_key_law(a), L.ideal_key_law(b)) for a in L.KEYS for b in L.KEYS if a < b)
    ident = identify(c)
    tg = sorted(v["key"] for v in ident.values() if v["role"] == "target")
    kt = sorted(v["key"] for v in ident.values() if v["role"] == "kat")
    kf = [v for v in ident.values() if v["role"] == "kf"]
    deliv = dict(n=len(ident), target_keys_sorted=tg, kat_keys_sorted=kt,
                 targets_cover_1_10=tg == L.KEYS, kats_equal_registered=kt == sorted(c["kat_key_set"]),
                 max_tvd_to_own_ideal_key_law=max(v["tvd_best"] for v in ident.values() if v["key"]),
                 min_tvd_to_second_key=min(v["tvd_second"] for v in ident.values() if v["key"]),
                 kf_tvd_to_delta_u0_x_F16=kf[0]["tvd_best"], kf_product_tvd=kf[0]["product_tvd"],
                 kf_mass_u0=float(kf[0]["law"].reshape(16, 16)[0].sum()))
    # CAL and pre-job circuits
    cal = {}
    for name, rel in c["calibration"]["circuits"].items():
        P = L.law_of_text(open(os.path.join(L.R6, rel)).read())
        exp = L.pattern_cell(c["calibration"]["patterns"][name])
        cal[name] = dict(expected_cell=exp, mass_expected=float(P[exp]), argmax=int(P.argmax()))
    pre = {}
    for p in c["calibration_prejob"]["pubs"]:
        txt = open(os.path.join(L.R6, p["circuit"])).read()
        P = L.law_of_text(txt)
        pre[p["id"]] = dict(expected_cell=int(p["expected_cell"]), mass_expected=float(P[int(p["expected_cell"])]),
                            argmax=int(P.argmax()))
    # producer noisy laws (input data of t7): compare with own noiseless laws, key-indexed outputs only
    z = np.load(os.path.join(L.R6, "w8_hdirect/out/laws_dmsim.npz"))
    zc = np.load(os.path.join(L.R6, "w11_campaign_v4/out/cal_laws_x4.npz"))
    data_sha = dict(laws_dmsim=L.sha256_file(os.path.join(L.R6, "w8_hdirect/out/laws_dmsim.npz")),
                    cal_laws_x4=L.sha256_file(os.path.join(L.R6, "w11_campaign_v4/out/cal_laws_x4.npz")))
    ideal = {d: L.ideal_key_law(d) for d in L.KEYS}
    store, noisy = {}, {}
    for s in SETTINGS:
        rows = dict(target=[None] * 10, kat={}, kf=None)
        for cid, v in ident.items():
            P = np.clip(np.asarray(z[f"{cid}|{s}"], float).ravel(), 0, None)
            P /= P.sum()
            if v["role"] == "target":
                store[f"target|{v['key']}|{s}"] = P
                tv = {d: L.tvd(P, ideal[d]) for d in L.KEYS}
                rows["target"][v["key"] - 1] = dict(tvd_noisy_vs_own_noiseless=L.tvd(P, v["law"]),
                                                    nearest_ideal_key_is_own_key=min(tv, key=tv.get) == v["key"])
            elif v["role"] == "kat":
                store[f"kat|{v['key']}|{s}"] = P
                rows["kat"][v["key"]] = dict(tvd_noisy_vs_own_noiseless=L.tvd(P, v["law"]))
            else:
                store[f"kf|{s}"] = P
                rows["kf"] = dict(tvd_noisy_vs_own_noiseless=L.tvd(P, v["law"]), product_tvd=L.product_tvd(P))
        for name in c["calibration"]["patterns"]:
            src = z if name in ("CALA", "CALB") else zc
            P = np.clip(np.asarray(src[f"{name}|{s}"], float).ravel(), 0, None)
            P /= P.sum()
            store[f"cal|{name}|{s}"] = P
            rows.setdefault("cal", {})[name] = dict(
                mass_pattern=float(P[L.pattern_cell(c["calibration"]["patterns"][name])]),
                argmax_is_pattern=int(P.argmax()) == L.pattern_cell(c["calibration"]["patterns"][name]))
        noisy[s] = dict(
            target_tvd_range=[min(r["tvd_noisy_vs_own_noiseless"] for r in rows["target"]),
                              max(r["tvd_noisy_vs_own_noiseless"] for r in rows["target"])],
            target_nearest_ideal_is_own_key=sum(r["nearest_ideal_key_is_own_key"] for r in rows["target"]),
            kat_tvd={k: r["tvd_noisy_vs_own_noiseless"] for k, r in rows["kat"].items()},
            kf=rows["kf"], cal=rows["cal"])
    np.savez_compressed(os.path.join(L.OUT, "laws_by_key.npz"), **store)
    out = dict(registration_sha256=csha, own_ideal_vs_pinned_rule_ideal_max_tvd=ideal_cmp,
               own_ideal_min_pairwise_tvd=ideal_min_sep, delivered=deliv, cal=cal, prejob=pre,
               producer_noisy_laws=noisy, data_sha256=data_sha,
               laws_by_key_sha256=L.sha256_file(os.path.join(L.OUT, "laws_by_key.npz")),
               note="key-indexed only; the ID -> key identification is kept in memory", seconds=time.time() - t0)
    L.dumpj(out, os.path.join(L.OUT, "t1_laws.json"))
    print(json.dumps(dict(ideal_cmp=ideal_cmp, deliv=deliv, cal=cal, pre=pre), indent=1))
    for s in ("K-median", "K-layered", "K-good"):
        print(s, json.dumps(noisy[s])[:600])


if __name__ == "__main__":
    main()
