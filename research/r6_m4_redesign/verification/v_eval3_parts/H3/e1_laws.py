"""e1_laws.py -- H3: own exact laws of the delivered circuits (13 W8 files + CALA..CALD) under 9 noise settings.

Own parser + own schedule + own branch density matrices (h3lib).  Cross-checks (aggregated, no ID-key pairs written):
  * own text parser == qiskit.qasm3.loads walker (all 17 files)
  * pinned sha256 of every circuit file (operator manifest / campaign pins)
  * noiseless law vs own Fejer law -> key of every file (kept in memory only)
  * own laws vs V-eval vlib.DM (vlib's own loader and schedule) for every file at K-median and K-mcm5
  * own laws vs the producer's dmsim laws (w8_hdirect/out/laws_dmsim.npz), max |diff| over everything
Output: out/e1_laws_bykey.npz  (targets in KEY order 1..10, KATs in key order (2, 3), KF, CAL in name order; no IDs)
        out/e1_laws.json      (aggregates only)
"""
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h3lib as H  # noqa: E402

R6 = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CAMP = os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def load_inputs():
    camp = json.load(open(CAMP))
    man = json.load(open(os.path.join(R6, "w8_hdirect", "qasm", "manifest.json")))
    files = {}
    for c in man["circuits"]:
        files[c["id"]] = dict(path=os.path.join(R6, "w8_hdirect", c["file"]), role=c["role"], sha=c["sha256"])
    for name, rel in camp["calibration"]["circuits"].items():
        files[name] = dict(path=os.path.join(R6, rel), role="cal", sha=camp["pins"][rel])
    return camp, man, files


def task(args):
    fid, path, scen = args
    ops = H.parse_qasm_text(open(path).read())
    prm = H.ZERO if scen == "noiseless" else H.setting(scen)
    p, dur = H.law256(ops, prm)
    return fid, scen, p, dur


def main():
    t0 = time.time()
    camp, man, files = load_inputs()
    out = dict(campaign_sha256=sha(CAMP))
    # --- pins
    pin_ok = {}
    for fid, f in files.items():
        pin_ok[fid] = sha(f["path"]) == f["sha"]
    out["circuit_files"] = len(files)
    out["circuit_sha256_match"] = int(sum(pin_ok.values()))
    out["manifest_sha256_matches_campaign_pin"] = sha(os.path.join(R6, "w8_hdirect", "qasm", "manifest.json")) == \
        camp["pins"]["w8_hdirect/qasm/manifest.json"]
    # roles agree with campaign
    reg = {p["id"]: p["role"] for j in camp["jobs"] for p in j["pubs"]}
    out["roles_agree_with_campaign"] = all(reg.get(fid) == f["role"] for fid, f in files.items())
    # --- parser cross-check
    same = 0
    ncz = []
    for fid, f in files.items():
        txt = open(f["path"]).read()
        a = H.parse_qasm_text(txt)
        b = H.walk_qasm3(txt)
        same += int(H.ops_equal(a, b))
        if f["role"] != "cal":
            ncz.append(sum(1 for o in a if o[0] == "cz"))
    out["parser_equal_qiskit_walker"] = f"{same}/{len(files)}"
    out["cz_range_w8_files"] = [min(ncz), max(ncz)]
    # --- laws
    scens = ["noiseless"] + H.SCENARIOS
    jobs = [(fid, f["path"], s) for s in scens for fid, f in files.items()]
    nproc = int(os.environ.get("H3_NPROC", "4"))
    with Pool(nproc) as pool:
        res = pool.map(task, jobs, chunksize=1)
    law = {(fid, s): p for fid, s, p, d in res}
    dur = {(fid, s): d for fid, s, p, d in res}
    # --- keys from the noiseless laws (memory only)
    key = {}
    worst_right, best_wrong = 0.0, 9.0
    for fid, f in files.items():
        if f["role"] in ("target", "kat"):
            tv = [H.tvd(law[(fid, "noiseless")], H.fejer_law(d)) for d in range(1, 11)]
            d = int(np.argmin(tv)) + 1
            key[fid] = d
            worst_right = max(worst_right, tv[d - 1])
            best_wrong = min(best_wrong, min(t for i, t in enumerate(tv) if i != d - 1))
    tg = sorted(key[f] for f in files if files[f]["role"] == "target")
    kt = sorted(key[f] for f in files if files[f]["role"] == "kat")
    out["noiseless"] = dict(max_tvd_to_own_fejer_true_key=worst_right, min_tvd_to_wrong_key=best_wrong,
                            target_keys_cover_1_to_10=tg == list(range(1, 11)),
                            kat_keys_equal_registered_set=kt == sorted(camp["kat_key_set"]))
    kf = [f for f in files if files[f]["role"] == "kf"][0]
    pk = law[(kf, "noiseless")]
    out["noiseless"]["kf_mass_at_cell0"] = float(pk[0])
    # CAL noiseless: point mass at the pattern cell
    calok = []
    for c, bits in camp["calibration"]["patterns"].items():
        calok.append(float(law[(c, "noiseless")][H.pattern_cell(bits)]))
    out["noiseless"]["cal_mass_at_pattern_cell_min"] = min(calok)
    # KAT file law vs target file law of the same key (all settings)
    dk = 0.0
    for fid in files:
        if files[fid]["role"] == "kat":
            twin = [t for t in files if files[t]["role"] == "target" and key[t] == key[fid]][0]
            for s in scens:
                dk = max(dk, float(np.abs(law[(fid, s)] - law[(twin, s)]).max()))
    out["max_abs_diff_kat_law_vs_same_key_target_law"] = dk
    # --- vlib cross-check (K-median, K-mcm5, every file)
    sys.path.insert(0, os.path.join(R6, "verification", "v_eval"))
    import vlib
    vmax = 0.0
    vdur = 0.0
    for s in ("K-median", "K-mcm5"):
        prm = dict(vlib.SETTINGS[s])
        for fid, f in files.items():
            vops, phys, qc = vlib.load_qasm(f["path"], phys=H.T5_PHYS)
            pv, dv = vlib.dm_branches(vops, prm)
            pv = H.rec_to_cell(pv)
            vmax = max(vmax, float(np.abs(pv - law[(fid, s)]).max()))
            vdur = max(vdur, abs(dv - dur[(fid, s)]))
    out["own_vs_vlib_DM"] = dict(settings=["K-median", "K-mcm5"], files=len(files), max_abs_diff=vmax,
                                 max_duration_diff_s=vdur)
    # --- producer dmsim laws (comparison only)
    z = np.load(os.path.join(R6, "w8_hdirect", "out", "laws_dmsim.npz"))
    pmax = 0.0
    ncmp = 0
    for nm in z.files:
        fid, s = nm.split("|")
        if (fid, s) in law:
            pmax = max(pmax, float(np.abs(z[nm].reshape(256) - law[(fid, s)]).max()))
            ncmp += 1
    out["own_vs_producer_dmsim"] = dict(arrays_compared=ncmp, max_abs_diff=pmax)
    # --- durations
    dd = [dur[(f, "K-median")] for f in files if files[f]["role"] != "cal"]
    dc = [dur[(f, "K-median")] for f in files if files[f]["role"] == "cal"]
    out["durations_us_K-median"] = dict(w8_files=[min(dd) * 1e6, max(dd) * 1e6], cal=[min(dc) * 1e6, max(dc) * 1e6])
    dsl = [dur[(f, "K-slow")] for f in files if files[f]["role"] != "cal"]
    out["durations_us_K-slow"] = dict(w8_files=[min(dsl) * 1e6, max(dsl) * 1e6])
    # --- arrays by key (no IDs)
    S = H.SCENARIOS
    tgt = np.zeros((len(S), 10, 256))
    kat = np.zeros((len(S), 2, 256))
    kfl = np.zeros((len(S), 256))
    cal = np.zeros((len(S), 4, 256))
    katkeys = sorted(camp["kat_key_set"])
    calnames = ["CALA", "CALB", "CALC", "CALD"]
    for si, s in enumerate(S):
        for fid, f in files.items():
            if f["role"] == "target":
                tgt[si, key[fid] - 1] = law[(fid, s)]
            elif f["role"] == "kat":
                kat[si, katkeys.index(key[fid])] = law[(fid, s)]
            elif f["role"] == "kf":
                kfl[si] = law[(fid, s)]
            else:
                cal[si, calnames.index(fid)] = law[(fid, s)]
    np.savez(os.path.join(HERE, "out", "e1_laws_bykey.npz"), target=tgt, kat=kat, kf=kfl, cal=cal,
             scenarios=np.array(S), kat_keys=np.array(katkeys), cal_names=np.array(calnames))
    # --- margins and KF structure (aggregated by key)
    prereg = json.load(open(os.path.join(R6, "w9_rules3", "prereg_rule_s_v3.json")))
    rs = H.RuleS3(prereg)
    marg = {}
    kfinfo = {}
    for si, s in enumerate(S):
        m = [rs.margins(tgt[si, d - 1], d) for d in range(1, 11)]
        mk = [rs.margins(kat[si, i], katkeys[i]) for i in range(2)]
        marg[s] = dict(min_raw_target=min(x[0] for x in m), min_norm_target=min(x[1] for x in m),
                       argmin_key=int(np.argmin([x[1] for x in m]) + 1), min_norm_kat=min(x[1] for x in mk),
                       norm_by_key=[round(x[1], 6) for x in m])
        P = kfl[si].reshape(16, 16)
        prod = np.outer(P.sum(1), P.sum(0))
        with np.errstate(divide="ignore", invalid="ignore"):
            mi = float(np.nansum(np.where(P > 0, P * np.log(P / prod), 0.0)))
        kfinfo[s] = dict(mass_cell0=float(P[0, 0]), tvd_to_product_of_marginals=H.tvd(P.ravel(), prod.ravel()),
                         mutual_information_nats=mi)
    out["class_ii_margins_own_rule"] = marg
    out["kf_noisy_law"] = kfinfo
    out["elapsed_s"] = time.time() - t0
    json.dump(out, open(os.path.join(HERE, "out", "e1_laws.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ("class_ii_margins_own_rule", "kf_noisy_law")}, indent=1))


if __name__ == "__main__":
    main()
