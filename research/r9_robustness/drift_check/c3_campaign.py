"""c3_campaign.py -- own end-to-end campaign v4.1 simulator (re-implemented from the registration text
campaign_v4_1.json 'gate' / 'job_b_validity' / 'calibration' / 'order_guard' / 'kf_g' blocks and THEOREM_v4_2 A0.1),
with per-row noise state (drift), sequential execution, Job B PUB order uniformly random per campaign, and the v4.2
duplicate-key rule (a) (THEOREM_v4_2 B1.1) evaluated on the same records.

Per row t of a PUB the shot is in the 'bad' state with probability s(job, role, tau, row) (0/1 for windows, a fraction
for shot mixtures), else in the 'good' state; cells are sampled from the corresponding exact law of that circuit.
Decisions: frozen rule S v3 (pinned), own order guard (A0.1) (cross-checked against analyst.order_guard on a sample),
pinned kfg_v41.kfg_log_e, canary = modal cell equals the registered pattern cell.
Run: OMP_NUM_THREADS=1 python -I -B c3_campaign.py <scenario> [n_campaigns]"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import chklib as C  # noqa: E402

KM = C.KM
CAMP = C.campaign()
PATS = CAMP["calibration"]["patterns"]
PAT_CELL = {nm: 16 * sum(int(p[i]) << i for i in range(4)) + sum(int(p[4 + i]) << i for i in range(4))
            for nm, p in PATS.items()}
KAT_KEYS = (2, 3)
# Job A (registered order) and Job B PUB lists: (name, role, shots, circuit)
JOB_A = [("KAT2", "kat", 8192, 2), ("KAT3", "kat", 8192, 3), ("KF", "kf", 8192, "KF"), ("CALA", "cal", 8192, "CALA"),
         ("CALB", "cal", 8192, "CALB"), ("CALC", "cal", 2048, "CALC"), ("CALD", "cal", 2048, "CALD")]
JOB_B = [(f"t{d}", "target", 8192, d) for d in C.KEYS] + \
        [("KAT2r", "kat", 8192, 2), ("KAT3r", "kat", 8192, 3), ("KFr", "kf", 8192, "KF")] + \
        [(nm, "cal", 2048, nm) for nm in ("CALA", "CALB", "CALC", "CALD")]
NTOT_B = sum(p[2] for p in JOB_B)
W_PUB = 8192 / NTOT_B
assert NTOT_B == 114688
# registration consistency
_ra = [(p["role"], p["shots"]) for p in CAMP["jobs"][0]["pubs"]]
_rb = [(p["role"], p["shots"]) for p in CAMP["jobs"][1]["pubs"]]
assert sorted(_ra) == sorted((r, s) for _, r, s, _ in JOB_A)
assert sorted(_rb) == sorted((r, s) for _, r, s, _ in JOB_B)


def scen(name):
    """-> (bad prm, s-function(job, role, tau, rows, P) -> (N,), trial-param sampler)."""
    zero = lambda job, role, tau, rows, P: np.zeros(len(rows))  # noqa: E731
    if name == "base_KM":
        return KM, zero, None
    if name.startswith("AB_A1_B"):
        f = float(name.split("B")[-1])
        return C.scaled(f), (lambda job, role, tau, rows, P: np.full(len(rows), 1.0 if job == "B" else 0.0)), None
    if name.startswith("X_e01_") and name.endswith("_pubwin_B"):
        e = float(name.split("_")[2])

        def s(job, role, tau, rows, P):
            if job != "B":
                return np.zeros(len(rows))
            return ((tau >= P["ws"]) & (tau < P["ws"] + W_PUB)).astype(float)
        return C.ro_fail(e), s, (lambda rng: {"ws": rng.uniform(0, 1 - W_PUB)})
    if name.startswith("X_e01_") and name.endswith("_shotmix0.7_B"):
        e = float(name.split("_")[2])
        return C.ro_fail(e), (lambda job, role, tau, rows, P: np.full(len(rows), 0.7 if job == "B" else 0.0)), None
    if name == "ADV_e01_0.6_shotmix0.7_targets":
        return C.ro_fail(0.6), (lambda job, role, tau, rows, P:
                                np.full(len(rows), 0.7 if (job == "B" and role == "target") else 0.0)), None
    if name == "ADV_e01_0.6_D1rows_mix_targets":
        return C.ro_fail(0.6), (lambda job, role, tau, rows, P:
                                np.where((rows % 8) < 2, 0.0, 0.93) if (job == "B" and role == "target")
                                else np.zeros(len(rows))), None
    raise SystemExit("unknown scenario " + name)


class Sampler:
    def __init__(self, prm_bad):
        self.cdf = {}
        for nm in C.KEYS + ["KF", "CALA", "CALB", "CALC", "CALD"]:
            for tag, prm in (("G", KM), ("X", prm_bad)):
                P = C.law_of(nm, prm)
                c = np.cumsum(P)
                c[-1] = 1.0 + 1e-12
                self.cdf[(nm, tag)] = c

    def cells(self, circ, s, rng):
        N = len(s)
        u = rng.random(N)
        bad = rng.random(N) < s
        out = np.searchsorted(self.cdf[(circ, "G")], u, side="right")
        if bad.any():
            out[bad] = np.searchsorted(self.cdf[(circ, "X")], u[bad], side="right")
        return np.minimum(out, 255).astype(np.int64)


def og_flag(cells, z=8.0, frac=0.01):
    return C.order_guard_stats(cells, z, frac)


def counts(cells):
    m0 = (np.arange(len(cells)) % 8) < 2
    full = np.bincount(cells, minlength=256)
    d0 = np.bincount(cells[m0], minlength=256)
    return full, d0, full - d0


def run(name, n, seed_tag=None):
    prm_bad, sfun, tp = scen(name)
    S = Sampler(prm_bad)
    rng = np.random.default_rng(C.seed_of("c3|" + (seed_tag or name)))
    rs = C.rule()
    # storage
    A_tab = {k: [] for k in ("KAT2", "KAT3", "KF")}
    B_tab = {k: [] for k in [p[0] for p in JOB_B if p[1] != "cal"]}
    A_og, B_og = [], []                     # dict per campaign: name -> flag
    A_can, B_can = [], []
    t0 = time.time()
    for c in range(n):
        P = tp(rng) if tp else {}
        # ---- Job A (registered order, sequential)
        off = 0
        ogA, canA = {}, True
        NA = sum(p[2] for p in JOB_A)
        for nm, role, N, circ in JOB_A:
            rows = np.arange(N)
            tau = (off + rows) / NA
            cells = S.cells(circ, sfun("A", role, tau, rows, P), rng)
            off += N
            ogA[nm] = og_flag(cells)
            if role == "cal":
                canA = canA and int(np.argmax(np.bincount(cells, minlength=256))) == PAT_CELL[nm]
            else:
                A_tab[nm].append(counts(cells))
        A_og.append(ogA)
        A_can.append(canA)
        # ---- Job B (uniform random order, sequential)
        order = rng.permutation(len(JOB_B))
        off = 0
        ogB, canB = {}, True
        for i in order:
            nm, role, N, circ = JOB_B[i]
            rows = np.arange(N)
            tau = (off + rows) / NTOT_B
            cells = S.cells(circ, sfun("B", role, tau, rows, P), rng)
            off += N
            ogB[nm] = og_flag(cells)
            if role == "cal":
                canB = canB and int(np.argmax(np.bincount(cells, minlength=256))) == PAT_CELL[nm]
            else:
                B_tab[nm].append(counts(cells))
        B_og.append(ogB)
        B_can.append(canB)
    t_sample = time.time() - t0

    def dec(lst):
        f = np.array([x[0] for x in lst])
        d0 = np.array([x[1] for x in lst])
        d1 = np.array([x[2] for x in lst])
        r = rs.decide_batch(f, d0, d1, return_pairs=False)
        return r, d0, d1

    thr_kfg = C.KG.threshold()
    # ---- Job A gate
    rA = {k: dec(v) for k, v in A_tab.items()}
    katA_cert = {}
    for k, d in (("KAT2", 2), ("KAT3", 3)):
        r = rA[k][0]
        og = np.array([o[k] for o in A_og])
        ck = np.where(og, 0, r["cert_key"])
        katA_cert[k] = (ck, r["cert_key"], d)
    rkf, kd0, kd1 = rA["KF"]
    kfgA = C.KG.kfg_log_e(kd0, kd1) >= thr_kfg
    any_ogA = np.array([any(o.values()) for o in A_og])
    canA = np.array(A_can)
    kf_alarmA = rkf["certified"] | rkf["indep_reject"] | np.array([o["KF"] for o in A_og])
    wrongA = np.zeros(n, bool)
    passA = np.ones(n, bool)
    for k, (ck, ck_raw, d) in katA_cert.items():
        wrongA |= (ck_raw != 0) & (ck_raw != d)
        passA &= (ck == d)
    run_b = canA & ~wrongA & ~kf_alarmA & ~any_ogA & passA & ~kfgA
    # ---- Job B
    rB = {k: dec(v) for k, v in B_tab.items()}
    canB = np.array(B_can)
    inv = ~canB
    why = dict(canary=(~canB).copy())
    rep_wrong = np.zeros(n, bool)
    rep_uncert = np.zeros(n, bool)
    for k, d in (("KAT2r", 2), ("KAT3r", 3)):
        r = rB[k][0]
        og = np.array([o[k] for o in B_og])
        ck = np.where(og, 0, r["cert_key"])
        rep_wrong |= (r["cert_key"] != 0) & (r["cert_key"] != d)
        rep_uncert |= (ck != d)
    rkfb, bd0, bd1 = rB["KFr"]
    kf_alarmB = rkfb["certified"] | rkfb["indep_reject"] | np.array([o["KFr"] for o in B_og])
    kfgB = C.KG.kfg_log_e(bd0, bd1) >= thr_kfg
    og_nontarget = np.array([any(v for kk, v in o.items() if not kk.startswith("t")) for o in B_og])
    why.update(replica_wrong=rep_wrong, replica_uncertified=rep_uncert, kf_alarm=kf_alarmB, kfg=kfgB,
               og_nontarget=og_nontarget)
    inv = inv | rep_wrong | rep_uncert | kf_alarmB | kfgB | og_nontarget
    valid = ~inv
    rep = run_b & valid
    # targets
    Ck = np.zeros((n, 10), int)
    raw_wrong = np.zeros((n, 10), bool)
    tog = np.zeros((n, 10), bool)
    for d in C.KEYS:
        r = rB[f"t{d}"][0]
        og = np.array([o[f"t{d}"] for o in B_og])
        tog[:, d - 1] = og
        raw_wrong[:, d - 1] = (r["cert_key"] != 0) & (r["cert_key"] != d)
        Ck[:, d - 1] = np.where(og, 0, r["cert_key"])
    truth = np.arange(1, 11)[None, :]
    fc41 = rep[:, None] & (Ck != 0) & (Ck != truth)
    # rule (a)
    Cp = Ck.copy()
    for c in range(n):
        vals, cnt = np.unique(Ck[c][Ck[c] != 0], return_counts=True)
        for v, m in zip(vals, cnt):
            if m >= 2:
                Cp[c][Ck[c] == v] = 0
    fc42 = rep[:, None] & (Cp != 0) & (Cp != truth)
    success = rep & np.all(Ck == truth, axis=1)
    res = dict(
        scenario=name, n=n, P_RUN_B=float(run_b.mean()), P_success=float(success.mean()),
        raw_wrong_tables=int(raw_wrong.sum()), raw_wrong_by_key=raw_wrong.sum(0).tolist(),
        reported_fc_tables_v41=int(fc41.sum()), reported_fc_campaigns_v41=int(fc41.any(1).sum()),
        reported_fc_campaigns_v41_wilson95=C.wilson(int(fc41.any(1).sum()), n),
        reported_fc_by_key_v41=fc41.sum(0).tolist(),
        reported_fc_tables_v42a=int(fc42.sum()), reported_fc_campaigns_v42a=int(fc42.any(1).sum()),
        target_og_alarms=int(tog.sum()), target_og_blocked_raw_wrong=int((tog & raw_wrong).sum()),
        kfg_alarms_A=int(kfgA.sum()), kfg_alarms_B=int(kfgB.sum()), jobB_invalid=int(inv.sum()),
        invalid_reasons={k: int(v.sum()) for k, v in why.items()},
        raw_wrong_in_invalid_B=int((raw_wrong & inv[:, None]).sum()),
        seconds_sampling=t_sample, seconds=time.time() - t0)
    return res


if __name__ == "__main__":
    name = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
    t0 = time.time()
    res = run(name, n)
    C.dumpj(res, os.path.join(C.OUT, f"c3_{name}.json"))
    print({k: v for k, v in res.items() if k not in ("raw_wrong_by_key",)})
