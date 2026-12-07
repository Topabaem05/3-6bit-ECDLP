"""s0_validate -- pre-checks of the V-H7+ producer.
  A  noise settings: hplib.SETTINGS == w8_hdirect/w8lib.SETTINGS == kf_gap/physics/physlib.SETTINGS (9 settings)
  B  delivered files: blind decode in memory (role counts, key sets, noiseless TVD), KAT circuit == target circuit of
     the same key (op lists compared in memory; only the count is written)
  D  negative control of the H-direct Aer path on a real delivered circuit: readout="wrong" (post-measurement state =
     record) vs the dmsim law at 4 x 10^5 shots (and the correct construction at the same shot count)
  F  pinned modules: KF-G (kfg_v41.py) and prejob_v41.py sha256 = campaign v4.1 pins; campaign sha256
  G  point set: the 57 steep points of the V-eval3 H7 grid (verification/v_eval3/out/e8_h7_aer.json, exact-law P in
     [0.2, 0.9] at 2,000 tables; labels role_k<key>) + boundary candidates (2,000-table P in [0.15, 0.2) or (0.9, 0.95]);
     P(dmsim) of every boundary candidate at 20,000 tables (same CRN seeds as s2) -> out/points.json
     (all 57 + boundary candidates inside [0.2, 0.9]; the 57 are classified again from their s2 20,000-table P)
Usage: python -I s0_validate.py [A,B,D,F,G]
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hplib as L  # noqa: E402

H = L.H
CAMPAIGN_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"


def part_A():
    sys.path.insert(0, L.W8)
    import w8lib as W8L
    import importlib.util
    spec = importlib.util.spec_from_file_location("physlib_ro", os.path.join(L.ROOT, "kf_gap", "physics", "physlib.py"))
    P = importlib.util.module_from_spec(spec)
    sys.modules["physlib_ro"] = P
    spec.loader.exec_module(P)
    bad = []
    for s in L.SETTING_ORDER:
        for src, S in (("w8lib", W8L.SETTINGS), ("physlib", P.SETTINGS)):
            a, b = L.SETTINGS[s], S[s]
            for k in a:
                if abs(a[k] - b[k]) > 1e-18 * max(1.0, abs(a[k])):
                    bad.append((s, src, k))
    return dict(settings=L.SETTING_ORDER, mismatches=bad, ok=not bad)


def part_B():
    dl = L.delivered()
    roles = {}
    for d in dl:
        roles[d["role"]] = roles.get(d["role"], 0) + 1
    tk = sorted(d["key"] for d in dl if d["role"] == "target")
    kk = sorted(d["key"] for d in dl if d["role"] == "kat")
    same = 0
    for d in dl:
        if d["role"] != "kat":
            continue
        t = [x for x in dl if x["role"] == "target" and x["key"] == d["key"]][0]
        same += int(repr(t["ops"]) == repr(d["ops"]))
    return dict(n_files=len(dl), roles=roles, target_keys=tk, kat_keys=kk,
                max_noiseless_tvd_to_own_ideal=max(d["noiseless_tvd"] for d in dl if d["role"] != "kf"),
                min_noiseless_tvd_to_second_ideal=min(d["noiseless_tvd_second"] for d in dl if d["role"] != "kf"),
                kat_ops_identical_to_target_of_same_key=f"{same}/{len(kk)}")


def part_D(shots=400_000):
    out = {}
    lab, s = "target_k1", "K-median"
    law = L.dmsim_law(lab, s)
    prm = L.SETTINGS[s]
    ev, _ = H.schedule(L.by_label()[lab]["ops"], prm)
    rng = np.random.default_rng(L.seed_of("s0D"))
    for ro, fam in (("coin", 7), ("wrong", 8)):
        qc = H.aer_circuit(ev, prm, readout=ro)
        t = time.time()
        C = L.rec_counts_to_cells(L.run_aer_counts(qc, shots, L.aer_seed(0, 0, family=fam), threads=1))
        obs = H.tvd(C / shots, law)
        null = np.array([H.tvd(rng.multinomial(shots, law) / shots, law) for _ in range(200)])
        out[ro] = dict(shots=shots, tvd=obs, null_q99=float(np.quantile(null, 0.99)),
                       p_null=(1 + int((null >= obs).sum())) / 201, seconds=round(time.time() - t, 1))
    out["setting"] = s
    out["circuit"] = "delivered target circuit of key 1 (label only)"
    return out


def part_F():
    camp = json.load(open(os.path.join(L.W13, "campaign_v4_1.json")))
    pins = camp["pins"]
    r = dict(campaign_sha256=L.sha256_file(os.path.join(L.W13, "campaign_v4_1.json")))
    r["campaign_sha256_ok"] = r["campaign_sha256"] == CAMPAIGN_SHA
    for k in ("w13_campaign_v4_1/protocol/kfg_v41.py", "w13_campaign_v4_1/protocol/prejob_v41.py",
              "w9_rules3/rule_s_v3.py", "w9_rules3/prereg_rule_s_v3.json"):
        p = os.path.join(L.ROOT, k)
        pin = pins.get(k)
        if pin is None:
            pin = pins.get(k.replace("w9_rules3", "w10_tools/analyst"))
        r[k] = dict(sha256=L.sha256_file(p), pin=pin, ok=(pin is None or L.sha256_file(p) == pin))
    r["N_T"] = camp["N_T"]
    r["kat_key_set"] = camp["kat_key_set"]
    r["h7lib_vendor_sha256_ok"] = L.sha256_file(os.path.join(L.HERE, "vendor", "h7lib.py")) == L.H7LIB_SHA
    return r


def part_G(T=20000):
    src = os.path.join(L.ROOT, "verification", "v_eval3", "out", "e8_h7_aer.json")
    d = json.load(open(src))
    cand = []
    for r in d["runs"]:
        if r["label"] == "kf":
            continue
        for c in r["curve"]:
            p = c["P_exact"]
            if 0.2 <= p <= 0.9:
                cand.append(dict(setting=r["setting"], label=r["label"], N=c["N"], P2000_veval3=p, set="steep57",
                                 dP_veval3_2000=c["dP"]))
            elif 0.15 <= p < 0.2 or 0.9 < p <= 0.95:
                cand.append(dict(setting=r["setting"], label=r["label"], N=c["N"], P2000_veval3=p, set="boundary",
                                 dP_veval3_2000=c["dP"]))
    assert sum(c["set"] == "steep57" for c in cand) == 57
    t0 = time.time()
    for c in cand:
        if c["set"] == "steep57":          # all 57 are analysed in s2; their 20,000-table P comes from s2
            c["P_dmsim_20000"] = None
            c["in_steep_at_20000"] = None
            continue
        key = L.by_label()[c["label"]]["key"]
        law = L.dmsim_law(c["label"], c["setting"])
        dec = L.crn_decisions([law], c["N"], T, L.seed_of(f"s2crn|{c['setting']}|{c['label']}|{c['N']}"), key=key)
        c["P_dmsim_20000"] = float(dec[0]["ok"].mean())
        c["in_steep_at_20000"] = bool(L.STEEP[0] <= c["P_dmsim_20000"] <= L.STEEP[1])
        print(c["setting"], c["label"], c["N"], c["set"], c["P2000_veval3"], round(c["P_dmsim_20000"], 4),
              round(time.time() - t0), "s", flush=True)
    pts = [c for c in cand if c["set"] == "steep57" or c["in_steep_at_20000"]]
    for c in pts:
        if c["set"] == "boundary":
            c["set"] = "boundary_in"
    L.dumpj(dict(source=os.path.relpath(src, L.ROOT), source_sha256=L.sha256_file(src), T=T, candidates=cand,
                 points=pts), os.path.join(L.OUT, "points.json"))
    return dict(n_candidates=len(cand), n_points=len(pts),
                boundary_now_inside=[(c["setting"], c["label"], c["N"], round(c["P_dmsim_20000"], 4)) for c in pts
                                     if c["set"] == "boundary_in"])


def main():
    parts = sys.argv[1].split(",") if len(sys.argv) > 1 else ["A", "B", "D", "F", "G"]
    path = os.path.join(L.OUT, "s0_validate.json")
    res = json.load(open(path)) if os.path.exists(path) else {}
    for p in parts:
        t = time.time()
        r = globals()[f"part_{p}"]()
        r["seconds"] = round(time.time() - t, 1)
        res[p] = r
        L.dumpj(res, path)
        print(p, json.dumps(r, default=str)[:1500], flush=True)


if __name__ == "__main__":
    main()
