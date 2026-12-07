"""m4_direct.py -- direct end-to-end simulation (one table per PUB per trial, joint over the whole campaign) of the v4
protocol and of selected mitigations, to cross-check m3_combine.py.  Simulation only.

Per trial: Job A = KATs (8,192 each), KF (frozen alarm; optional KF-G at alpha_KF), [CAL/canary not simulated: not
affected by i.i.d. record-level stress]; gate = all KATs PASS and no KF alarm.  Job B = 10 targets (1 frame, or 2 frames
with c_2 ~ U{2..10} per target and trial), replica KATs (strict: must certify their key), KF replica; FRAME_ALARM
(optional) invalidates Job B.  Outcome: success / false certification / other.

Usage: python -I -B m4_direct.py <out_json> <spec_json>
spec_json: list of {"config": name, "family": f, "eps": e, "setting": s, "T": n}
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mlib as M  # noqa: E402
from m2_mc import kfg, seed_of  # noqa: E402

CONFIGS = {
    "v4": dict(kats=(2, 3), kfg=None, frames=1, Nf=8192, alarm=False),
    "b_KFG_a1e-3": dict(kats=(2, 3), kfg=1e-3, frames=1, Nf=8192, alarm=False),
    "F2_4096_alarm": dict(kats=(2, 3), kfg=None, frames=2, Nf=4096, alarm=True),
    "F2_8192_alarm": dict(kats=(2, 3), kfg=None, frames=2, Nf=8192, alarm=True),
    "F2_4096_alarm+KFG": dict(kats=(2, 3), kfg=1e-3, frames=2, Nf=4096, alarm=True),
    "F2_8192_alarm+KFG": dict(kats=(2, 3), kfg=1e-3, frames=2, Nf=8192, alarm=True),
    "v4_noKAT": dict(kats=(), kfg=None, frames=1, Nf=8192, alarm=False),
    "solo_KFG_a1e-3": dict(kats=(), kfg=1e-3, frames=1, Nf=8192, alarm=False),
    "solo_F2_8192_alarm": dict(kats=(), kfg=None, frames=2, Nf=8192, alarm=True, kf=False),
}


def run(rs, S, cfg, fam, eps, setting, T, rng):
    law = {e: M.stress(M.target_law(e, setting), fam, eps) for e in M.KEYS}
    kfl = M.stress(M.kf_law(setting), fam, eps)

    def labels(e, N, n):
        if n == 0:
            return np.zeros(0, int)
        full, d0, d1 = M.sample(law[e], N, n, rng, S)
        return rs.decide_batch(full, d0, d1, return_pairs=False)["cert_key"]

    def kf_alarm():
        if not cfg.get("kf", True):
            return np.zeros(T, bool)
        full, d0, d1 = M.sample(kfl, 8192, T, rng, S)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        a = (r["cert_key"] != 0) | (r["log_EI"] >= rs.thr2)
        if cfg["kfg"] is not None:
            a |= kfg(d0, d1) >= np.log(1 / cfg["kfg"])
        return a

    gate = np.ones(T, bool)
    for k in cfg["kats"]:
        gate &= labels(k, 8192, T) == k
    kfA = kf_alarm()
    gate &= ~kfA
    valid = np.ones(T, bool)
    for k in cfg["kats"]:
        valid &= labels(k, 8192, T) == k
    valid &= ~kf_alarm()
    any_fc = np.zeros(T, bool)
    all_ok = np.ones(T, bool)
    alarm = np.zeros(T, bool)
    n_fc_targets = 0
    for d in M.KEYS:
        l1 = labels(d, cfg["Nf"], T)
        if cfg["frames"] == 1:
            rep = l1
        else:
            c2 = rng.integers(2, 11, T)
            e = (c2 * d) % 11
            l2 = np.zeros(T, int)
            for ee in M.KEYS:
                idx = np.where(e == ee)[0]
                l2[idx] = labels(ee, cfg["Nf"], len(idx))
            cons = (l1 != 0) & (l2 == (c2 * l1) % 11)
            rep = np.where(cons, l1, 0)
            if cfg["alarm"]:
                alarm |= (l1 != 0) & (l2 != 0) & ~cons
        fc = (rep != 0) & (rep != d)
        n_fc_targets += int(fc.sum())
        any_fc |= fc
        all_ok &= rep == d
    validB = valid & ~alarm
    camp_fc = gate & validB & any_fc
    succ = gate & validB & all_ok
    return dict(T=T, gate_pass=int(gate.sum()), kfA_alarm=int(kfA.sum()), validB=int((gate & validB).sum()),
                campaign_fc=int(camp_fc.sum()), campaign_fc_wilson=M.wilson(int(camp_fc.sum()), T),
                success=int(succ.sum()), success_wilson=M.wilson(int(succ.sum()), T),
                target_fc_unconditional=n_fc_targets / (10 * T), frame_alarm=int(alarm.sum()))


def main(out, spec_path):
    S, rs = M.load_rule()
    spec = json.load(open(spec_path))
    res = []
    t0 = time.time()
    for sp in spec:
        cfg = CONFIGS[sp["config"]]
        key = f"m4|{sp['config']}|{sp['family']}|{sp['eps']}|{sp['setting']}|{sp['T']}"
        rng = np.random.default_rng(seed_of(key))
        r = run(rs, S, cfg, sp["family"], float(sp["eps"]), sp["setting"], int(sp["T"]), rng)
        r.update(sp)
        res.append(r)
        print(json.dumps(r), round(time.time() - t0, 1), flush=True)
        M.dumpj(dict(results=res, seconds=round(time.time() - t0, 1)), out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
