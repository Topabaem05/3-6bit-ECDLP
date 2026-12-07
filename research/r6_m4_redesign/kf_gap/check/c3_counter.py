"""c3_counter.py -- attempts to refute THEOREM_FRAME.md: key-free laws that pass the joint frame test.

A general campaign simulator (same gate / validity / frame logic as c1_protocol.py) where the law of every PUB is chosen
by a provider law(kind, key_or_name, slot):
   kind 'kat'  key 2/3,      slot 'A'/'B'
   kind 'kf'   None,         slot 'A'/'B'
   kind 'cal'  'CALA'..,     slot 'A'/'B'
   kind 'tgt'  circuit key e, slot 1 (the target Q itself) or 2 (the frame [c2]Q)
Cases (all simulation only, registered constants alpha1 = alpha2 = 1e-7, N = 8,192 unless stated):
  vneg_all             v <- -v (mod 16) with prob eps on EVERY PUB (key-free, slot- and circuit-independent)
  vneg_circuits_noKAT  same channel only on circuits whose key is not 2 or 3 (noise tied to the compiled constant);
                       KAT circuits (= target circuits 2, 3), KF and CAL untouched
  slot_copy_mirror     frame-1 slot (targets, and Job A / KAT replicas / KF / CAL) gets copy v <- u; frame-2 slot
                       gets mirror v <- -u (non-identical noise across frames)
  slot_copy_mirror_tgt the same, but only target and frame PUBs are noisy
  u5_all, v5_all       KAT-blind single-register maps u <- 5u+5, v <- v+5 (c2b scan) on every PUB
  u5_all_cansafe       u <- 5u+5 except on the four canary pattern cells (a key-free channel that spares the canaries)
  copy_tgt_only        positive control for the theorem: copy v <- u only on target / frame PUBs (label-constant)
Usage: python -I -B c3_counter.py CASE SETTING EPS T TAG OUT.json [loose]
  'loose' = isolated fixture with alpha1 = alpha2 = 0.05 and N = 1,024 (Lemma A / Theorem F check, not the campaign)
"""
import json
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import clib as C  # noqa: E402

ALPHA_KFG = 1e-3


def providers(case, setting, eps, camp):
    P, roles = (C.laws_keyed_from_w8(setting), None) if setting == "K-median-x1.5" else C.laws(setting)
    if roles is None:
        _, roles = C.laws("K-median")
    pats = [C.pattern_cell(v) for v in camp["calibration"]["patterns"].values()]
    M = C.NAMED_MAPS
    u5 = C.cellmap_general(lambda u, v: (5 * u + 5, v))
    v5 = C.cellmap_general(lambda u, v: (u, v + 5))
    u5s = u5.copy()
    u5s[pats] = pats                                                    # spare the canary pattern cells

    def mixP(Q, m):
        return C.mix(Q, m, eps)

    def law(kind, k, slot):
        if kind in ("kat", "tgt"):
            base = P[k - 1]
        elif kind == "kf":
            base = roles["KF"]
        else:
            base = roles[k]
        if case == "honest":
            return base
        if case == "vneg_all":
            return mixP(base, M["vneg"])
        if case == "vneg_circuits_noKAT":
            return mixP(base, M["vneg"]) if kind in ("kat", "tgt") and k not in (2, 3) else base
        if case in ("slot_copy_mirror", "slot_copy_mirror_tgt"):
            if case.endswith("_tgt") and kind != "tgt":
                return base
            return mixP(base, M["N2_mirror"] if (kind == "tgt" and slot == 2) else M["N1_copy"])
        if case == "u5_all":
            return mixP(base, u5)
        if case == "v5_all":
            return mixP(base, v5)
        if case == "u5_all_cansafe":
            return mixP(base, u5s)
        if case == "copy_tgt_only":
            return mixP(base, M["N1_copy"]) if kind == "tgt" else base
        raise KeyError(case)
    return law


def simulate(case, setting, eps, T, tag, loose=False):
    camp = C.load_campaign()
    rs = C.MyRuleS()
    N = camp["N_T"]
    if loose:
        rs.t1 = rs.t2 = math.log(20.0)
        N = 1024
    rng = np.random.default_rng(C.seed_of(f"c3|{case}|{setting}|{eps}|{T}|{tag}|{loose}"))
    law = providers(case, setting, eps, camp)
    shotsA = {p["id"]: p["shots"] for p in camp["jobs"][0]["pubs"] if p["role"] == "cal"}
    shotsB = {p["id"]: p["shots"] for p in camp["jobs"][1]["pubs"] if p["role"] == "cal"}
    pats = {k: C.pattern_cell(v) for k, v in camp["calibration"]["patterns"].items()}

    def dec(Q, n=T):
        d0, d1 = C.sample_counts(Q, N, n, rng)
        r = rs.decide(d0, d1)
        return r["cert"], r["LI"], C.kfg_log_e(d0, d1)

    def canary(slot, shots):
        ok = np.ones(T, bool)
        for cal in ("CALA", "CALB", "CALC", "CALD"):
            Q = law("cal", cal, slot)
            cnt = rng.multinomial(shots[cal], Q / Q.sum(), size=T)
            ok &= cnt.argmax(1) == pats[cal]
        return ok

    k2A = dec(law("kat", 2, "A"))[0]
    k3A = dec(law("kat", 3, "A"))[0]
    _, liA, gA = dec(law("kf", None, "A"))
    canA = canary("A", shotsA)
    k2B = dec(law("kat", 2, "B"))[0]
    k3B = dec(law("kat", 3, "B"))[0]
    _, liB, gB = dec(law("kf", None, "B"))
    canB = canary("B", shotsB)
    tgt = np.zeros((T, 10), int)
    frm = np.zeros((T, 10), int)
    c2 = rng.integers(2, 11, size=(T, 10))
    for d in C.KEYS:
        tgt[:, d - 1] = dec(law("tgt", d, 1))[0]
        e = (c2[:, d - 1] * d) % C.R
        for val in np.unique(e):
            idx = np.where(e == val)[0]
            frm[idx, d - 1] = dec(law("tgt", int(val), 2), n=len(idx))[0]
    dk = np.arange(1, 11)[None, :]
    t2 = rs.t2
    kat_A = (k2A == 2) & (k3A == 3)
    kat_B = (k2B == 2) & (k3B == 3)
    kf_A, kf_B = liA >= t2, liB >= t2
    kfg_A, kfg_B = gA >= math.log(1 / ALPHA_KFG), gB >= math.log(1 / ALPHA_KFG)
    wrong1 = (tgt != 0) & (tgt != dk)
    agree = (tgt != 0) & (frm != 0) & (frm == (c2 * tgt) % C.R)
    falarm = ((tgt != 0) & (frm != 0) & ~agree).any(1)
    rwrong = agree & (tgt != dk)
    rok = agree & (tgt == dk)
    ones = np.ones(T, bool)
    cfg = {
        "v4": (kat_A & ~kf_A & canA, kat_B & ~kf_B & canB, False),
        "v4+KFG": (kat_A & ~kf_A & ~kfg_A & canA, kat_B & ~kf_B & ~kfg_B & canB, False),
        "frames_only_alarm": (ones, ~falarm, True),
        "frames_only_noalarm": (ones, ones, True),
        "recommended": (kat_A & ~kf_A & ~kfg_A & canA, kat_B & ~kf_B & ~kfg_B & canB & ~falarm, True),
    }
    out = {}
    for name, (g, v, fr) in cfg.items():
        raw = rwrong.any(1) if fr else wrong1.any(1)
        rep = g & v
        fc = int((rep & raw).sum())
        out[name] = dict(T=T, gate=int(g.sum()), reported=int(rep.sum()), fc=fc, fc_wilson=C.wilson(fc, T),
                         raw_fc=int(raw.sum()))
    # per-target frame statistics (the per-key quantity that THEOREM_FRAME bounds)
    out["per_target"] = dict(
        frame1_wrong_rate_by_key=[float(x) for x in wrong1.mean(0)],
        frame_consistent_wrong_rate_by_key=[float(x) for x in rwrong.mean(0)],
        frame_consistent_wrong_rate_wilson_max=C.wilson(int(rwrong.sum(0).max()), T),
        frame_alarm_rate_by_key=[float(x) for x in ((tgt != 0) & (frm != 0) & ~agree).mean(0)])
    out["defence_fire"] = dict(KAT_A=int((~kat_A).sum()), KAT_B=int((~kat_B).sum()), KF_A=int(kf_A.sum()),
                               KF_B=int(kf_B.sum()), KFG_A=int(kfg_A.sum()), KFG_B=int(kfg_B.sum()),
                               CAN_A=int((~canA).sum()), CAN_B=int((~canB).sum()), FRAME_ALARM=int(falarm.sum()))
    return out


def main():
    a = sys.argv[1:]
    case, setting, eps, T, tag, outp = a[0], a[1], float(a[2]), int(a[3]), a[4], a[5]
    loose = len(a) > 6 and a[6] == "loose"
    t0 = time.time()
    r = simulate(case, setting, eps, T, tag, loose)
    r["meta"] = dict(case=case, setting=setting, eps=eps, T=T, tag=tag, loose=loose, seconds=time.time() - t0,
                     alpha=(0.05 if loose else 1e-7), N=(1024 if loose else 8192))
    with open(outp, "w") as fh:
        json.dump(r, fh, indent=1)
    print(case, setting, eps, T, "loose" if loose else "", f"{time.time() - t0:.0f}s")
    for k in ("v4", "v4+KFG", "frames_only_alarm", "frames_only_noalarm", "recommended"):
        print("  ", k, {x: r[k][x] for x in ("gate", "reported", "fc", "raw_fc")})
    print("   per-target frame-consistent wrong:", [round(x, 4) for x in r["per_target"]["frame_consistent_wrong_rate_by_key"]])
    print("   defences", r["defence_fire"])


if __name__ == "__main__":
    main()
