"""e1_laws.py -- own exact laws of every circuit the v4.1 procedure runs (W8 targets/KATs/KF, CALA..CALD, pre-job
KF0/CALZ/CALT/CALZXT) under the 9 SPEC settings, with integrity and sanity checks.

Writes out/laws.npz (target and KAT-file laws indexed BY KEY, never by file ID) and out/e1_laws.json (aggregates only).
The producer simulator (r1_qasm_audit/dmsim.py) is imported ONLY in compare_dmsim() for a side-by-side check.
Usage: python -I e1_laws.py
"""
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import h3lib as H  # noqa: E402

OUT = os.path.join(HERE, "out")


def circuit_table(c):
    """[(role, id, path, pinned_sha)] of everything the v4.1 procedure submits (pre-job, A, B)."""
    man_path = os.path.join(H.R6, "w8_hdirect/qasm/manifest.json")
    if H.sha256_file(man_path) != c["pins"]["w8_hdirect/qasm/manifest.json"]:
        raise RuntimeError("W8 manifest sha256 differs from the registration pin")
    man = json.load(open(man_path))
    rows = []
    for e in man["circuits"]:
        rows.append((e["role"], e["id"], os.path.join(H.R6, "w8_hdirect", e["file"]), e["sha256"]))
    for cid, rel in c["calibration"]["circuits"].items():
        rows.append(("cal", cid, os.path.join(H.R6, rel), c["pins"][rel]))
    for p in c["calibration_prejob"]["pubs"]:
        rel = p["circuit"]
        if c["pins"][rel] != p["sha256"]:
            raise RuntimeError("pre-job pin mismatch inside the registration")
        rows.append(("prejob", p["id"], os.path.join(H.R6, rel), p["sha256"]))
    return rows


def _job(args):
    path, scen = args
    ops = H.parse_qasm(open(path).read())
    nz = None if scen == "noiseless" else H.SCEN[scen]
    P, dur, im = H.exact_law(ops, nz)
    return path, scen, P, dur, im


def compare_dmsim(rows, scens):
    """side-by-side with the producer's R1 dmsim (comparison only)."""
    sys.path.insert(0, os.path.join(os.path.dirname(H.R6), "r1_qasm_audit"))
    import dmsim  # noqa

    def conv(o):
        if o[0] == "meas":
            return ("measure", o[1], ("ca" if o[2] < 4 else "cb", o[2] % 4))
        if o[0] == "if":
            return ("if", ("ca" if o[1] < 4 else "cb", o[1] % 4), [conv(p) for p in o[2]])
        return o

    out = {}
    r = np.arange(256)
    for role, cid, path, _ in rows:
        dops = [conv(o) for o in H.parse_qasm(open(path).read())]
        for s in scens:
            p = H.SCEN[s]
            nz = dmsim.Noise(e1=p["e1"], e2=p["e2"], e_ro=p["e_ro"], T1=p["T1"], T2=p["T2"], t1q=p["t1q"],
                             t2q=p["t2q"], t_meas=p["t_meas"], t_ff=p["t_ff"])
            p256 = dmsim.BranchDM(nz).run_ops(dops).probs256()
            Q = np.zeros(256)
            Q[16 * (r & 15) + (r >> 4)] = p256
            out[(path, s)] = Q
    return out


def main():
    t0 = time.time()
    c, csha = H.load_campaign()
    pre = H.load_prereg(c)
    rs = H.RuleS(pre)
    rows = circuit_table(c)
    integ = []
    for role, cid, path, pin in rows:
        got = H.sha256_file(path)
        integ.append(got == pin)
    if not all(integ):
        raise RuntimeError("circuit sha256 mismatch")
    scens = ["noiseless"] + H.SCEN_ORDER
    tasks = [(path, s) for _, _, path, _ in rows for s in scens]
    res = {}
    with ProcessPoolExecutor(max_workers=10) as ex:
        for path, s, P, dur, im in ex.map(_job, tasks, chunksize=2):
            res[(path, s)] = (P, dur, im)
    t_sim = time.time() - t0
    ideal = np.array([H.ideal_law(d) for d in range(1, 11)])
    # ---- noiseless identification (in memory only)
    key_of = {}
    nl_tvd_true, nl_tvd_other = [], []
    for role, cid, path, _ in rows:
        if role not in ("target", "kat"):
            continue
        P = res[(path, "noiseless")][0]
        tv = 0.5 * np.abs(ideal - P[None, :]).sum(1)
        d = int(np.argmin(tv)) + 1
        key_of[path] = d
        nl_tvd_true.append(float(tv[d - 1]))
        nl_tvd_other.append(float(np.min(np.delete(tv, d - 1))))
    tkeys = sorted(key_of[p] for r_, _, p, _ in rows if r_ == "target")
    kkeys = sorted(key_of[p] for r_, _, p, _ in rows if r_ == "kat")
    kf_path = [p for r_, _, p, _ in rows if r_ == "kf"][0]
    Pkf0 = res[(kf_path, "noiseless")][0].reshape(16, 16)
    kf_noiseless = dict(u0_mass=float(Pkf0[0].sum()),
                        tvd_to_product=float(0.5 * np.abs(Pkf0 - np.outer(Pkf0.sum(1), Pkf0.sum(0))).sum()),
                        v_marginal_matches_F16=float(np.abs(Pkf0.sum(0) - H.fejer(16, 1 / 32 - np.arange(16) / 16)).max()))
    cal_noiseless = {}
    for role, cid, path, _ in rows:
        if role == "cal":
            P = res[(path, "noiseless")][0]
            cal_noiseless[cid] = dict(pattern_cell=H.pattern_cell(c["calibration"]["patterns"][cid]),
                                      mass_at_pattern=float(P[H.pattern_cell(c["calibration"]["patterns"][cid])]))
        if role == "prejob":
            P = res[(path, "noiseless")][0]
            exp = [p["expected_cell"] for p in c["calibration_prejob"]["pubs"] if p["id"] == cid][0]
            cal_noiseless[cid] = dict(expected_cell=exp, mass_at_expected=float(P[exp]))
    # ---- noisy diagnostics
    arrays = {}
    diag = {}
    for s in H.SCEN_ORDER:
        tl = np.zeros((10, 256))
        for r_, _, p, _ in rows:
            if r_ == "target":
                tl[key_of[p] - 1] = res[(p, s)][0]
        kl = {}
        for r_, _, p, _ in rows:
            if r_ == "kat":
                kl[key_of[p]] = res[(p, s)][0]
        arrays[f"{s}|target_by_key"] = tl
        for k in (2, 3):
            arrays[f"{s}|katfile|{k}"] = kl[k]
        Pkf = res[(kf_path, s)][0]
        arrays[f"{s}|kf"] = Pkf
        for r_, cid, p, _ in rows:
            if r_ in ("cal", "prejob"):
                arrays[f"{s}|{r_}|{cid}"] = res[(p, s)][0]
        K = Pkf.reshape(16, 16)
        prod = np.outer(K.sum(1), K.sum(0))
        with np.errstate(divide="ignore", invalid="ignore"):
            mi = float(np.nansum(np.where(K > 0, K * np.log(K / prod), 0.0)))
        durs = [res[(p, s)][1] for r_, _, p, _ in rows if r_ in ("target", "kat", "kf")]
        durc = [res[(p, s)][1] for r_, _, p, _ in rows if r_ in ("cal", "prejob")]
        margins_t = [rs.margins(tl[d - 1], d) for d in range(1, 11)]
        margins_k = [rs.margins(kl[k], k) for k in (2, 3)]
        eta_vis = None
        modal_ok = {}
        for r_, cid, p, _ in rows:
            if r_ == "cal":
                modal_ok[cid] = int(np.argmax(res[(p, s)][0])) == H.pattern_cell(c["calibration"]["patterns"][cid])
            if r_ == "prejob":
                exp = [q["expected_cell"] for q in c["calibration_prejob"]["pubs"] if q["id"] == cid][0]
                modal_ok[cid] = int(np.argmax(res[(p, s)][0])) == exp
        diag[s] = dict(
            target_min_margin_normalised=float(min(margins_t)),
            target_margins_by_key=[float(x) for x in margins_t],
            kat_min_margin=float(min(margins_k)),
            kat_file_vs_same_key_target_max_abs_diff=float(max(np.abs(kl[k] - tl[k - 1]).max() for k in (2, 3))),
            kf_tvd_to_product=float(0.5 * np.abs(K - prod).sum()),
            kf_mutual_information_nats=mi,
            kf_u0_mass=float(K[0].sum()),
            duration_us_range_w8=[1e6 * min(durs), 1e6 * max(durs)],
            duration_us_range_cal_prejob=[1e6 * min(durc), 1e6 * max(durc)],
            max_imag_trace=float(max(res[(p, s)][2] for _, _, p, _ in rows)),
            sum_minus_1_max=float(max(abs(res[(p, s)][0].sum() - 1) for _, _, p, _ in rows)),
            min_prob=float(min(res[(p, s)][0].min() for _, _, p, _ in rows)),
            modal_cell_ok=modal_ok,
            target_eta_proxy_tvd_to_uniform_min=float(min(0.5 * np.abs(tl[d] - 1 / 256).sum() for d in range(10))),
        )
    np.savez_compressed(os.path.join(OUT, "laws.npz"), **arrays)
    # ---- comparison with producer dmsim (comparison only)
    t1 = time.time()
    cmp = compare_dmsim(rows, H.SCEN_ORDER)
    dm_max = max(float(np.abs(cmp[(p, s)] - res[(p, s)][0]).max()) for (p, s) in cmp)
    t_cmp = time.time() - t1
    ops_stats = [H.op_stats(H.parse_qasm(open(p).read())) for r_, _, p, _ in rows if r_ in ("target", "kat")]
    out = dict(
        campaign_sha256=csha, n_circuits=len(rows), sha256_ok=f"{sum(integ)}/{len(integ)}",
        roles={r_: sum(1 for x in rows if x[0] == r_) for r_ in ("target", "kat", "kf", "cal", "prejob")},
        noiseless=dict(target_keys_sorted=tkeys, kat_keys_sorted=kkeys,
                       max_tvd_to_own_fejer_true_key=max(nl_tvd_true),
                       min_tvd_to_nearest_wrong_key=min(nl_tvd_other), kf=kf_noiseless, cal_prejob=cal_noiseless),
        cz_range_targets_kats=[min(o["cz"] for o in ops_stats), max(o["cz"] for o in ops_stats)],
        kf_ops=H.op_stats(H.parse_qasm(open(kf_path).read())),
        settings={s: H.SCEN[s] for s in H.SCEN_ORDER},
        diagnostics=diag,
        dmsim_side_by_side=dict(arrays=len(cmp), max_abs_diff=dm_max, seconds=t_cmp),
        seconds_simulation=t_sim,
        note="laws.npz stores target and KAT-file laws by key only; no file-ID -> key link is written. The sealed "
             "map was not opened (the key of each file is the key its own noiseless law implements).",
    )
    json.dump(out, open(os.path.join(OUT, "e1_laws.json"), "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("sha256_ok", "roles", "noiseless", "cz_range_targets_kats",
                                          "dmsim_side_by_side", "seconds_simulation")}, indent=1))
    for s in H.SCEN_ORDER:
        d = diag[s]
        print(s, "margin", round(d["target_min_margin_normalised"], 4), "kat", round(d["kat_min_margin"], 4),
              "katdiff", d["kat_file_vs_same_key_target_max_abs_diff"], "kfTVD", round(d["kf_tvd_to_product"], 6),
              "kfMI", d["kf_mutual_information_nats"], "dur", [round(x, 2) for x in d["duration_us_range_w8"]],
              "modal", all(d["modal_cell_ok"].values()), "minp", d["min_prob"])


if __name__ == "__main__":
    main()
