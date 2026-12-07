"""c1_protocol.py -- own end-to-end simulation of campaign v4 rev 1 and of the recommended mitigation
(KF-G at alpha_KF = 1e-3 + frame consistency F-C, 2 frames x 8,192 shots, FRAME_ALARM) under key-free record noise.

Every PUB (targets, frames, KATs in A and their B replicas, KF in A and B, CALA..CALD) gets the same noise law
(1 - eps) P + eps M#P (record map M), as in the stress track.  Rows are i.i.d. inside a PUB and PUBs are independent, so
a table is D0 ~ Mult(n0, P), D1 ~ Mult(n1, P) (index split t mod 8 < 2 -> D0).  Order guard: not simulated (it only
blocks, so leaving it out can only raise the false-certification count; see c4_orderguard.py for its firing rate).

Gate / validity / referee logic is re-implemented from campaign_v4.json (rev 1, strict replica) and the frame
procedure from THEOREM_FRAME.md section 0.1.  Counterfactual Job B: B is always sampled; reported outcomes use only
campaigns whose gate says RUN_B.

Usage: python -I -B c1_protocol.py SETTING NOISE EPS T CHUNK_SEED_TAG OUT.json [targets_only]
"""
import json
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import clib as C  # noqa: E402

ALPHA_KFG = 1e-3


def job_pubs(camp, name):
    for j in camp["jobs"]:
        if j["name"] == name:
            return j["pubs"]
    raise KeyError(name)


def run(setting, noise, eps, T, tag, targets_only=False):
    camp = C.load_campaign()
    rs = C.MyRuleS()
    rng = np.random.default_rng(C.seed_of(f"c1|{setting}|{noise}|{eps}|{T}|{tag}|{targets_only}"))
    if setting == "K-median-x1.5":
        P = C.laws_keyed_from_w8(setting)
        _, roles = C.laws("K-median")
        z8 = C._w8()
        kf = C.role_id(camp, "kf")[0]
        roles = dict(roles)
        roles["KF"] = z8[f"{kf}|{setting}"].ravel() / z8[f"{kf}|{setting}"].sum()
        roles["CALA"] = z8[f"CALA|{setting}"].ravel() / z8[f"CALA|{setting}"].sum()
        roles["CALB"] = z8[f"CALB|{setting}"].ravel() / z8[f"CALB|{setting}"].sum()
        zc = np.load(os.path.join(C.R6, "w11_campaign_v4", "out", "cal_laws_x4.npz"))
        roles["CALC"], roles["CALD"] = zc[f"CALC|{setting}"].ravel(), zc[f"CALD|{setting}"].ravel()
    else:
        P, roles = C.laws(setting)
    if noise == "none" or eps == 0:
        Pn, Rn = P, roles
        Pt = P
    else:
        M = C.NAMED_MAPS[noise]
        Pt = C.mix(P, M, eps)
        if targets_only:                      # positive control: only target/frame PUBs get the noise
            Pn, Rn = P, roles
        else:
            Pn, Rn = Pt, {k: C.mix(v, M, eps) for k, v in roles.items()}
    pats = {k: C.pattern_cell(v) for k, v in camp["calibration"]["patterns"].items()}
    shots = {name: {p["id"] if p["role"] == "cal" else p["role"]: p["shots"] for p in job_pubs(camp, name)}
             for name in ("A", "B")}
    N = camp["N_T"]
    t2 = rs.t2

    def dec(law, n=T):
        d0, d1 = C.sample_counts(law, N, n, rng)
        r = rs.decide(d0, d1)
        return r["cert"], r["LI"], C.kfg_log_e(d0, d1)

    def canary(job):
        ok = np.ones(T, bool)
        for cal in ("CALA", "CALB", "CALC", "CALD"):
            n = shots[job][cal]
            cnt = rng.multinomial(n, Rn[cal] / Rn[cal].sum(), size=T)
            ok &= cnt.argmax(1) == pats[cal]
        return ok

    out = {}
    # ---------------- Job A
    k2A, _, _ = dec(Pn[1])
    k3A, _, _ = dec(Pn[2])
    _, liA, gA = dec(Rn["KF"])
    canA = canary("A")
    # ---------------- Job B
    k2B, _, _ = dec(Pn[1])
    k3B, _, _ = dec(Pn[2])
    _, liB, gB = dec(Rn["KF"])
    canB = canary("B")
    tgt = np.zeros((T, 10), int)
    frm = np.zeros((T, 10), int)
    c2 = rng.integers(2, 11, size=(T, 10))
    for d in C.KEYS:
        tgt[:, d - 1], _, _ = dec(Pt[d - 1])
        e = (c2[:, d - 1] * d) % C.R
        for val in np.unique(e):
            idx = np.where(e == val)[0]
            frm[idx, d - 1], _, _ = dec(Pt[val - 1], n=len(idx))
    dkeys = np.arange(1, 11)[None, :]
    # ---------------- per-PUB events
    kat_pass_A = (k2A == 2) & (k3A == 3)
    kat_pass_B = (k2B == 2) & (k3B == 3)
    kf_A, kf_B = liA >= t2, liB >= t2
    kfg_A, kfg_B = gA >= np.log(1 / ALPHA_KFG), gB >= np.log(1 / ALPHA_KFG)
    wrong_t = (tgt != 0) & (tgt != dkeys)
    agree = (tgt != 0) & (frm != 0) & (frm == (c2 * tgt) % C.R)
    frame_alarm = ((tgt != 0) & (frm != 0) & ~agree).any(1)
    rep_wrong = agree & (tgt != dkeys)
    rep_ok = agree & (tgt == dkeys)
    cfgs = {
        "v4": dict(gate=kat_pass_A & ~kf_A & canA, valid=kat_pass_B & ~kf_B & canB, frames=False),
        "v4_no_canary": dict(gate=kat_pass_A & ~kf_A, valid=kat_pass_B & ~kf_B, frames=False),
        "v4_noKAT": dict(gate=~kf_A & canA, valid=~kf_B & canB, frames=False),
        "v4+KFG": dict(gate=kat_pass_A & ~kf_A & ~kfg_A & canA, valid=kat_pass_B & ~kf_B & ~kfg_B & canB, frames=False),
        "frames_only_alarm": dict(gate=np.ones(T, bool), valid=~frame_alarm, frames=True),
        "frames_only_noalarm": dict(gate=np.ones(T, bool), valid=np.ones(T, bool), frames=True),
        "recommended": dict(gate=kat_pass_A & ~kf_A & ~kfg_A & canA,
                            valid=kat_pass_B & ~kf_B & ~kfg_B & canB & ~frame_alarm, frames=True),
        "recommended_no_canary": dict(gate=kat_pass_A & ~kf_A & ~kfg_A, valid=kat_pass_B & ~kf_B & ~kfg_B & ~frame_alarm,
                                      frames=True),
    }
    for name, c in cfgs.items():
        if c["frames"]:
            fc_raw = rep_wrong.any(1)
            allok = rep_ok.all(1)
        else:
            fc_raw = wrong_t.any(1)
            allok = (tgt == dkeys).all(1)
        rep = c["gate"] & c["valid"]
        fc = rep & fc_raw
        succ = rep & allok & ~fc_raw
        out[name] = dict(T=T, gate_pass=int(c["gate"].sum()), reported=int(rep.sum()), fc=int(fc.sum()),
                         fc_wilson=C.wilson(int(fc.sum()), T), raw_fc=int(fc_raw.sum()), success=int(succ.sum()),
                         n_false_targets=int((rep[:, None] & (rep_wrong if c["frames"] else wrong_t)).sum()))
    # factorised estimate for the frozen v4 (PUB independence): P(gate) P(valid) P(any wrong target)
    pk2, pk3 = float(np.mean(np.r_[k2A, k2B] == 2)), float(np.mean(np.r_[k3A, k3B] == 3))
    pkf = float(np.mean(np.r_[liA, liB] < t2))
    pcanA, pcanB = float(canA.mean()), float(canB.mean())
    q = wrong_t.mean(0)
    p_any = 1 - float(np.prod(1 - q))
    out["factorised_v4"] = dict(p_kat2_pass=pk2, p_kat3_pass=pk3, p_kf_quiet=pkf, p_canary_A=pcanA, p_canary_B=pcanB,
                                q_by_key=[float(x) for x in q], p_any_wrong=p_any,
                                fc=(pk2 * pk3 * pkf) ** 2 * pcanA * pcanB * p_any,
                                fc_no_canary=(pk2 * pk3 * pkf) ** 2 * p_any)
    wrong_keys = tgt[wrong_t]
    out["wrong_cert_key_hist"] = {str(k): int((wrong_keys == k).sum()) for k in C.KEYS}
    out["defence_fire"] = dict(KAT_A=int((~kat_pass_A).sum()), KAT_B=int((~kat_pass_B).sum()), KF_A=int(kf_A.sum()),
                               KF_B=int(kf_B.sum()), KFG_A=int(kfg_A.sum()), KFG_B=int(kfg_B.sum()),
                               CAN_A=int((~canA).sum()), CAN_B=int((~canB).sum()), FRAME_ALARM=int(frame_alarm.sum()))
    out["frame_stats"] = dict(frame1_wrong_cert=int(wrong_t.sum()), agree_wrong=int(rep_wrong.sum()),
                              agree_right=int(rep_ok.sum()), campaigns_with_frame_alarm=int(frame_alarm.sum()))
    return out


def main():
    a = sys.argv[1:]
    setting, noise, eps, T, tag, outp = a[0], a[1], float(a[2]), int(a[3]), a[4], a[5]
    to = len(a) > 6 and a[6] == "targets_only"
    t0 = time.time()
    r = run(setting, noise, eps, T, tag, to)
    r["meta"] = dict(setting=setting, noise=noise, eps=eps, T=T, tag=tag, targets_only=to, seconds=time.time() - t0)
    with open(outp, "w") as fh:
        json.dump(r, fh, indent=1)
    print(setting, noise, eps, T, tag, "targets_only" if to else "", f"{time.time() - t0:.0f}s")
    for k in ("v4", "v4+KFG", "frames_only_alarm", "recommended"):
        print("  ", k, {x: r[k][x] for x in ("gate_pass", "reported", "fc", "raw_fc", "success")})
    print("   factorised v4 fc", r["factorised_v4"]["fc"], "defences", r["defence_fire"])


if __name__ == "__main__":
    main()
