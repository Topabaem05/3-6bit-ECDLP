"""s3b_identity.py -- identity checks of this track's campaign path (ldlib.gate_v41 / job_b_v41 / simulate_job).

1. Referee identity: on the same simulated PUB results, ldlib's gate / Job B validity equal the frozen vectorised
   referee functions w11sim.gate_arrays / w11sim.job_b_arrays (rev 1, strict replica) element-wise, and the v4.1
   composition (run_B = rev-1 RUN_B and not KF-G(A); invalid = rev-1 invalid or KF-G(B)) equals v41sim's rule.
   The referee functions receive a stand-in law object whose key() maps this track's own PUB LABELS (T1.., K2, K3)
   to keys; no delivered file ID is involved.
2. Per-table identity: for a subset of tables, the vectorised analyst quantities (rule S v3 d_hat / certification /
   independence, order guard, KF-G log E, canary) equal the per-table paths rule_s_v3.RuleS.decide_cells,
   w11lib.order_guard and kfg_v41.kfg_table.
Output: out/s3b_identity.json.  Run: OMP_NUM_THREADS=2 python -I -B s3b_identity.py
"""
import sys

sys.dont_write_bytecode = True
import os  # noqa: E402
import time  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import ldlib as LD  # noqa: E402

WS, WL, KG = LD.WS, LD.WL, LD.KG


class LabelKeys:
    def __init__(self, cs):
        self.k = {p["label"]: p["key"] for j in cs["jobs"].values() for p in j["pubs"]}

    def key(self, label):
        return self.k[label]


def sim_keep(cs, job, laws, T, rng, rs):
    res, cells_keep = {}, {}
    for p in job["pubs"]:
        cells = WS.draw_cells(laws.law(p), p["shots"], T, rng)
        pc = WL.pattern_cell(p["pattern"]) if p["role"] == "cal" else None
        r = dict(role=p["role"], key=p["key"], **WS.analyse_pub(rs, cells, p["role"], pc, cs["guard"]))
        if p["role"] == "kf":
            r["kfg_logE"] = LD.kfg_cells(cells)
        res[p["label"]] = r
        cells_keep[p["label"]] = cells
    return res, cells_keep


def main():
    t0 = time.time()
    c41 = LD.load_campaign_v41()
    cs = LD.campaign_structure(c41)
    lk = LabelKeys(cs)
    out = dict(referee={}, per_table={})
    n_bad_total = 0
    for des, setting, T in (("L", "K-median", 200), ("L", "K-layered", 400), ("L", "K-median-x1.5", 200),
                            ("H", "K-median", 200), ("H", "K-median-x2", 200)):
        rs = LD.WL.rule(LD.DESIGNS[des])[1]
        laws = LD.KeyLaws(des, setting)
        rng = np.random.default_rng(LD.seed_of(f"r9ld-identity|{des}|{setting}"))
        J = cs["jobs"]
        resA, cA = sim_keep(cs, J["A"], laws, T, rng, rs)
        resB, cB = sim_keep(cs, J["B"], laws, T, rng, rs)
        mine_g = LD.gate_v41(cs, J["A"], resA, T)
        mine_b = LD.job_b_v41(cs, J["B"], resB, T)
        jA = dict(name="A", pubs=[dict(id=p["label"], role=p["role"]) for p in J["A"]["pubs"]])
        jB = dict(name="B", pubs=[dict(id=p["label"], role=p["role"]) for p in J["B"]["pubs"]])
        cfake = dict(gate=dict(require_kf=True), job_b_validity=dict(strict_replica=True))
        ref_g = WS.gate_arrays(cfake, jA, resA, lk, T)
        ref_b = WS.job_b_arrays(cfake, jB, resB, lk, T)
        kfgA = resA["KF"]["kfg_logE"] >= KG.threshold()
        kfgB = resB["KF"]["kfg_logE"] >= KG.threshold()
        chk = dict(
            run_b_rev1=bool(np.array_equal(mine_g["run_b_rev1"], ref_g["run_b"])),
            run_b_v41=bool(np.array_equal(mine_g["run_b"], ref_g["run_b"] & ~kfgA)),
            gate_flags=all(bool(np.array_equal(mine_g[k], ref_g[k])) for k in
                           ("canary_fail", "swap", "pipe", "kf_alarm", "order_guard", "kat_not_certified")),
            kat_verdicts=all(bool(np.array_equal(mine_g["kat_v"][k], ref_g["kat_v"][k])) for k in LD.KAT_KEYS),
            invalid_rev1=bool(np.array_equal(mine_b["invalid_rev1"], ref_b["invalid"])),
            invalid_v41=bool(np.array_equal(mine_b["invalid"], ref_b["invalid"] | kfgB)),
            n_ok=bool(np.array_equal(mine_b["n_ok"], ref_b["n_ok"])),
            n_false=bool(np.array_equal(mine_b["n_false"], ref_b["n_false"])),
            per_key=all(bool(np.array_equal(mine_b["ok_by_key"][:, d - 1], ref_b["per_key_ok"][d])) and
                        bool(np.array_equal(mine_b["false_by_key"][:, d - 1], ref_b["per_key_false"][d]))
                        for d in LD.KEYS))
        # per-table scalar paths on the first 12 trials of every PUB
        bad = 0
        ntab = 0
        for res, cells, job in ((resA, cA, J["A"]), (resB, cB, J["B"])):
            for p in job["pubs"]:
                for t in range(12):
                    x = cells[p["label"]][t].astype(np.int64)
                    r = res[p["label"]]
                    ntab += 1
                    og = WL.order_guard(x, *cs["guard"])
                    ok = og == bool(r["og"][t])
                    if p["role"] == "cal":
                        modal = int(np.argmax(np.bincount(x, minlength=256)))
                        ok &= (modal == WL.pattern_cell(p["pattern"])) == bool(r["canary_ok"][t])
                    else:
                        dd = rs.decide_cells(x)
                        ok &= dd["d_hat"] == int(r["d_hat"][t]) and dd["certified"] == bool(r["cert_s"][t]) and \
                            dd["indep_reject"] == bool(r["indep"][t])
                        ok &= int(r["cert_key"][t]) == (dd["cert_key"] if not og else 0)
                    if p["role"] == "kf":
                        kt = KG.kfg_table(x)
                        ok &= abs(kt["log_E"] - float(r["kfg_logE"][t])) <= 1e-9
                    bad += 0 if ok else 1
        chk["per_table_checked"] = ntab
        chk["per_table_mismatches"] = bad
        chk["all_equal"] = all(v for k, v in chk.items() if isinstance(v, bool)) and bad == 0
        n_bad_total += 0 if chk["all_equal"] else 1
        chk["trials"] = T
        chk["run_b_count"] = int(mine_g["run_b"].sum())
        chk["invalid_in_run"] = int((mine_g["run_b"] & mine_b["invalid"]).sum())
        out["referee"][f"{LD.DESIGNS[des]}|{setting}"] = chk
        print(des, setting, chk, flush=True)
    out["all_cells_equal"] = n_bad_total == 0
    out["sec"] = round(time.time() - t0, 1)
    LD.dumpj(out, os.path.join(LD.OUT, "s3b_identity.json"))
    print("all equal", out["all_cells_equal"], out["sec"], "s")


if __name__ == "__main__":
    main()
