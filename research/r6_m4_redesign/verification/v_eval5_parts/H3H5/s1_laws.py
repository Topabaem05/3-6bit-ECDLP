"""s1_laws.py -- own exact laws (h3h5lib.Sim) of every circuit the v4.2 decision path runs, 9 SPEC settings.

Circuits: Job A/B W8 delivery (10 targets, 2 KATs, KF) with sha256 = registered manifest, CALA..CALD, pre-job KF0, CALZ,
CALT, CALZXT (registration calibration_prejob sha256), probes PRB_ALIGN / PRB_PAT / PRB_PATC (probe manifest).
The key a W8 file implements is determined IN MEMORY from its own noiseless law (TVD to the own Fejer laws); the saved
file is indexed by key / role only (no file ID).  Producer dmsim laws are read for comparison only (max |diff|).
Output: laws/laws_own.npz, out/s1_laws.json.
"""
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h3h5lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = L.R6


def circuits():
    reg = json.load(open(L.REG))
    man = json.load(open(os.path.join(R6, "w8_hdirect/qasm/manifest.json")))
    out = []
    mans = {c["id"]: c for c in man["circuits"]}
    pubs = {p["id"]: p["role"] for j in reg["jobs"] for p in j["pubs"]}
    for cid, role in sorted(pubs.items()):
        if role == "cal":
            path = os.path.join(R6, reg["calibration"]["circuits"][cid])
            want = reg["pins"][reg["calibration"]["circuits"][cid]]
        else:
            path = os.path.join(R6, "w8_hdirect", mans[cid]["file"])
            want = mans[cid]["sha256"]
        out.append(dict(id=cid, role=role, path=path, sha_ok=L.sha256_file(path) == want))
    for p in reg["calibration_prejob"]["pubs"]:
        path = os.path.join(R6, p["circuit"])
        out.append(dict(id=p["id"], role="prejob", path=path, sha_ok=L.sha256_file(path) == p["sha256"]))
    pdir = os.path.join(R6, reg["operator_chain"]["settings"]["probe_circuits"]["dir"])
    pm = json.load(open(os.path.join(pdir, "probe_manifest.json")))
    pm_ok = L.sha256_file(os.path.join(pdir, "probe_manifest.json")) == \
        reg["operator_chain"]["settings"]["probe_circuits"]["manifest_sha256"]
    pmc = {c.get("id", c.get("name")): c for c in pm.get("circuits", [])} if isinstance(pm.get("circuits"), list) \
        else pm.get("circuits", {})
    for cid in ("PRB_ALIGN", "PRB_PAT", "PRB_PATC"):
        path = os.path.join(pdir, cid + ".qasm")
        want = None
        ent = pmc.get(cid) if isinstance(pmc, dict) else None
        if isinstance(ent, dict):
            want = ent.get("sha256")
        out.append(dict(id=cid, role="probe", path=path,
                        sha_ok=(want == L.sha256_file(path)) if want else None, manifest_ok=pm_ok))
    return out


def work(args):
    cid, path, setting = args
    ops = L.parse_qasm(path)
    s = L.NOISELESS if setting == "noiseless" else setting
    P, dur, tr = L.exact_law(ops, s)
    ncz = sum(1 for o in ops if o[0] == "cz")
    return cid, setting, P, dur, tr, ncz


def main():
    t0 = time.time()
    circ = circuits()
    jobs = [(c["id"], c["path"], s) for c in circ for s in ["noiseless"] + L.SETTING_ORDER]
    with Pool(14) as pool:
        res = pool.map(work, jobs, chunksize=1)
    laws = {(cid, s): (P, dur, tr, ncz) for cid, s, P, dur, tr, ncz in res}
    roles = {c["id"]: c["role"] for c in circ}
    # ---- key identification in memory (never written with the ID)
    ideal = {d: L.ideal_law(d) for d in range(1, 11)}
    keyof, best, second = {}, [], []
    for cid, role in roles.items():
        if role not in ("target", "kat"):
            continue
        P = laws[(cid, "noiseless")][0]
        tv = sorted((0.5 * np.abs(P - ideal[d]).sum(), d) for d in range(1, 11))
        keyof[cid] = tv[0][1]
        best.append(tv[0][0])
        second.append(tv[1][0])
    tkeys = sorted(keyof[c] for c, r in roles.items() if r == "target")
    kkeys = sorted(keyof[c] for c, r in roles.items() if r == "kat")
    reg = json.load(open(L.REG))
    checks = dict(
        sha256_all_ok=all(c["sha_ok"] in (True, None) for c in circ),
        sha256_detail={c["id"]: c["sha_ok"] for c in circ},
        target_keys_are_bijection_onto_1_10=tkeys == list(range(1, 11)),
        kat_key_set=kkeys, kat_key_set_registered=reg["kat_key_set"],
        noiseless_tvd_true_key_max=float(max(best)), noiseless_tvd_second_key_min=float(min(second)),
        trace_min=float(min(v[2] for v in laws.values())), trace_max=float(max(v[2] for v in laws.values())))
    # KAT law == target law of the same key (in memory)
    kat_vs_target = 0.0
    for c, r in roles.items():
        if r != "kat":
            continue
        t = next(x for x, rr in roles.items() if rr == "target" and keyof[x] == keyof[c])
        for s in L.SETTING_ORDER:
            kat_vs_target = max(kat_vs_target, float(np.abs(laws[(c, s)][0] - laws[(t, s)][0]).max()))
    checks["kat_law_minus_same_key_target_law_max"] = kat_vs_target
    # KF noiseless law: product?
    Pkf = next(laws[(c, "noiseless")][0] for c, r in roles.items() if r == "kf").reshape(16, 16)
    checks["kf_noiseless_product_tvd"] = float(0.5 * np.abs(Pkf - np.outer(Pkf.sum(1), Pkf.sum(0))).sum())
    checks["kf_noiseless_P_u0"] = float(Pkf.sum(1)[0])
    # expected cells of CAL / pre-job / probe circuits (noiseless)
    pats = dict(reg["calibration"]["patterns"])
    exp_cells = {k: L.pattern_cell(v) for k, v in pats.items()}
    exp_cells.update({p["id"]: int(p["expected_cell"]) for p in reg["calibration_prejob"]["pubs"]})
    exp_cells.update({k: L.pattern_cell(v) for k, v in reg["operator_chain"]["probe_rules"]["expected_patterns"].items()})
    noiseless_mass = {}
    for cid, x in exp_cells.items():
        noiseless_mass[cid] = float(laws[(cid, "noiseless")][0][x])
    checks["noiseless_mass_at_expected_cell"] = noiseless_mass
    Pal = laws[("PRB_ALIGN", "noiseless")][0].reshape(16, 16)
    checks["PRB_ALIGN_noiseless_P_u_eq_v"] = float(np.trace(Pal))
    # ---- comparison with producer dmsim laws (comparison only)
    comp = {}
    z = np.load(os.path.join(R6, "w8_hdirect/out/laws_dmsim.npz"))
    zc = np.load(os.path.join(R6, "w11_campaign_v4/out/cal_laws_x4.npz"))
    zk = np.load(os.path.join(R6, "w8_hdirect/out/kf0_laws_dmsim.npz"))
    diffs = []
    for (cid, s), v in laws.items():
        if s == "noiseless":
            continue
        for zz in (z, zc, zk):
            k = f"{cid}|{s}"
            if k in zz.files:
                diffs.append((float(np.abs(v[0] - zz[k].ravel()).max()), cid, s))
    comp["n_compared"] = len(diffs)
    comp["max_abs_diff"] = max(d[0] for d in diffs)
    comp["circuits_compared"] = sorted({d[1] for d in diffs})
    comp["settings_compared"] = sorted({d[2] for d in diffs})
    # ---- class (ii) margins with my own statistic (key-indexed)
    rs = L.RuleS3()
    margins = {}
    for s in L.SETTING_ORDER:
        mm = []
        for c, r in roles.items():
            if r != "target":
                continue
            d = keyof[c]
            Ef = rs.f @ laws[(c, s)][0]
            mm.append(min(Ef[d - 1] - Ef[j] for j in range(10) if j != d - 1))
        margins[s] = dict(min=float(min(mm)), max=float(max(mm)))
    # ---- KF noisy law dependence
    kfdep = {}
    for s in L.SETTING_ORDER:
        P = next(laws[(c, s)][0] for c, r in roles.items() if r == "kf").reshape(16, 16)
        Q = np.outer(P.sum(1), P.sum(0))
        with np.errstate(divide="ignore", invalid="ignore"):
            mi = float(np.nansum(np.where(P > 0, P * np.log(P / Q), 0)))
        kfdep[s] = dict(tvd_to_marginal_product=float(0.5 * np.abs(P - Q).sum()), mutual_information_nats=mi)
    # ---- save key-indexed laws (no IDs)
    save, durs = {}, {}
    for (cid, s), v in laws.items():
        r = roles[cid]
        if r == "target":
            name = f"key{keyof[cid]}"
        elif r == "kat":
            continue                    # identical to the target law of the same key (checked above)
        elif r == "kf":
            name = "KF"
        else:
            name = cid
        save[f"{name}|{s}"] = v[0]
        durs[f"{name}|{s}"] = v[1]
    os.makedirs(os.path.join(HERE, "laws"), exist_ok=True)
    np.savez_compressed(os.path.join(HERE, "laws", "laws_own.npz"), **save)
    ncz = {}
    for cid, r in roles.items():
        nm = f"key{keyof[cid]}" if r == "target" else ("KF" if r == "kf" else (None if r == "kat" else cid))
        if nm:
            ncz[nm] = laws[(cid, "K-median")][3]
    out = dict(script="s1_laws.py", seconds=round(time.time() - t0, 1), n_circuits=len(circ),
               settings=L.SETTING_ORDER, checks=checks, comparison_with_producer_dmsim=comp,
               class_ii_margin_own_statistic=margins, kf_noisy_dependence=kfdep,
               durations_us={k: round(v * 1e6, 4) for k, v in durs.items() if k.endswith("|K-median") or
                             k.endswith("|K-slow")}, cz_counts=ncz,
               laws_file_sha256=L.sha256_file(os.path.join(HERE, "laws", "laws_own.npz")),
               note="laws indexed by key / role only; the ID -> key correspondence was used in memory only")
    json.dump(out, open(os.path.join(HERE, "out", "s1_laws.json"), "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("seconds", "checks", "comparison_with_producer_dmsim",
                                          "class_ii_margin_own_statistic")}, indent=1))


if __name__ == "__main__":
    main()
