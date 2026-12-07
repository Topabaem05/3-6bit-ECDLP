"""m3_combine.py -- campaign-level false-certification and honest success probabilities of the v4 protocol and of each
mitigation, computed EXACTLY from the per-PUB Monte Carlo distributions of m2_mc.py (PUBs are independent draws).

Protocol model (campaign_v4.json, simulation of the decision path; canary / order guard / pipeline alarms are not
triggered by i.i.d. record-level stress and are omitted):
  Job A gate : every KAT k PASS (certifies k), KF no alarm.
  Job B valid: every replica KAT certifies its key (strict replica rule), KF replica no alarm; with frames, optionally no
               FRAME_ALARM (both frames of a target certified but inconsistent).
  target     : single frame: certified label; frames (c_1 = 1, c_2 uniform on {2..10}, secret, per target): reported
               key l_1 iff frame 2 certifies c_2 l_1 (consistency).  Inversion frame: frame 2 = swapped register order
               (circuit of d^-1, mechanism direction swapped), consistency l_2 = l_1^-1.
  campaign FC: gate and valid and >= 1 target reported with a wrong key.
Configurations: see CONFIGS.

Usage: python -I -B m3_combine.py out/m3_combine.json
"""
from __future__ import annotations

import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mlib as M  # noqa: E402

INV = M.INV
CS = list(range(2, 11))

CONFIGS = {
    # name: dict(kats, kf ('frozen' | ('kfg', alpha)), N_kf_A, frames (1|2|'inv'), N_frame, frame_alarm)
    "v4": dict(kats=(2, 3), kf="frozen", NkfA=8192, frames=1, Nf=8192, alarm=False),
    "v4_noKF": dict(kats=(2, 3), kf="none", NkfA=8192, frames=1, Nf=8192, alarm=False),
    "v4_noKAT": dict(kats=(), kf="frozen", NkfA=8192, frames=1, Nf=8192, alarm=False),
    "a_KF32k": dict(kats=(2, 3), kf="frozen", NkfA=32768, frames=1, Nf=8192, alarm=False),
    "b_KFrule_a0.05": dict(kats=(2, 3), kf=("ruleEI", 0.05), NkfA=8192, frames=1, Nf=8192, alarm=False),
    "b_KFG_a1e-3": dict(kats=(2, 3), kf=("kfg", 1e-3), NkfA=8192, frames=1, Nf=8192, alarm=False),
    "b_KFG_a0.05": dict(kats=(2, 3), kf=("kfg", 0.05), NkfA=8192, frames=1, Nf=8192, alarm=False),
    "ab_KFG32k_a1e-3": dict(kats=(2, 3), kf=("kfg", 1e-3), NkfA=32768, frames=1, Nf=8192, alarm=False),
    "c_KAT2347": dict(kats=(2, 3, 4, 7), kf="frozen", NkfA=8192, frames=1, Nf=8192, alarm=False),
    "c_KAT23457": dict(kats=(2, 3, 4, 5, 7), kf="frozen", NkfA=8192, frames=1, Nf=8192, alarm=False),
    "d_inversion": dict(kats=(2, 3), kf="frozen", NkfA=8192, frames="inv", Nf=8192, alarm=False),
    "F2_4096": dict(kats=(2, 3), kf="frozen", NkfA=8192, frames=2, Nf=4096, alarm=False),
    "F2_8192": dict(kats=(2, 3), kf="frozen", NkfA=8192, frames=2, Nf=8192, alarm=False),
    "F2_4096_alarm": dict(kats=(2, 3), kf="frozen", NkfA=8192, frames=2, Nf=4096, alarm=True),
    "F2_8192_alarm": dict(kats=(2, 3), kf="frozen", NkfA=8192, frames=2, Nf=8192, alarm=True),
    "F2_4096_alarm+KFG": dict(kats=(2, 3), kf=("kfg", 1e-3), NkfA=8192, frames=2, Nf=4096, alarm=True),
    "F2_8192_alarm+KFG": dict(kats=(2, 3), kf=("kfg", 1e-3), NkfA=8192, frames=2, Nf=8192, alarm=True),
    # single mechanisms in isolation (no KAT gate, no KF): what each mechanism alone achieves
    "solo_KFG_a1e-3": dict(kats=(), kf=("kfg", 1e-3), NkfA=8192, frames=1, Nf=8192, alarm=False),
    "solo_KFG32k_a1e-3": dict(kats=(), kf=("kfg", 1e-3), NkfA=32768, frames=1, Nf=8192, alarm=False),
    "solo_F2_4096": dict(kats=(), kf="none", NkfA=8192, frames=2, Nf=4096, alarm=False),
    "solo_F2_4096_alarm": dict(kats=(), kf="none", NkfA=8192, frames=2, Nf=4096, alarm=True),
    "solo_F2_8192_alarm": dict(kats=(), kf="none", NkfA=8192, frames=2, Nf=8192, alarm=True),
    "solo_inversion": dict(kats=(), kf="none", NkfA=8192, frames="inv", Nf=8192, alarm=False),
    "solo_KAT23": dict(kats=(2, 3), kf="none", NkfA=8192, frames=1, Nf=8192, alarm=False),
    "solo_KAT2347": dict(kats=(2, 3, 4, 7), kf="none", NkfA=8192, frames=1, Nf=8192, alarm=False),
}


def load_all():
    res = {}
    for p in sorted(glob.glob(os.path.join(M.OUT, "m2_*.json"))):
        res.update(json.load(open(p))["results"])
    circ, kf, inv = {}, {}, {}
    for v in res.values():                       # repetitions ("repX" extras) of the same setting are merged
        swap = v["extra"] == "swapdir"
        k = (v["family"], float(v["eps"]), v["setting"], int(v["N"]))
        if v["kind"] == "circ":
            tgt = inv if swap else circ
            H = {int(e): np.array(h, float) for e, h in v["label_hist"].items()}
            if k in tgt:
                for e in H:
                    tgt[k]["H"][e] += H[e]
                tgt[k]["T"] += v["T"]
            else:
                tgt[k] = dict(H=H, T=v["T"])
        elif v["kind"] == "kf":
            if k in kf:
                kf[k]["T"] += v["T"]
                c0, c1 = kf[k]["counts"], v["counts"]
                for a in ("frozen_alarm", "cert_any"):
                    c0[a] += c1[a]
                for a in ("ruleEI_ge", "kfg_ge", "frozen_or_kfg"):
                    for t in c0[a]:
                        c0[a][t] += c1[a][t]
            else:
                kf[k] = json.loads(json.dumps(v))
    for tgt in (circ, inv):
        for k, v in tgt.items():
            v["P"] = {e: h / v["T"] for e, h in v["H"].items()}
    return circ, kf, inv


def kf_alarm(kfrec, spec):
    if spec == "none":
        return 0.0
    T = kfrec["T"]
    c = kfrec["counts"]
    if spec == "frozen":
        return c["frozen_alarm"] / T
    kind, a = spec
    if kind == "kfg":
        return c["frozen_or_kfg"][str(a)] / T
    if kind == "ruleEI":                      # rule-S certification needs E_I >= 1/alpha2, so the union of the frozen
        return c["ruleEI_ge"][str(a)] / T     # alarm and {E_I >= 1/a} (a >= alpha2) is exactly {E_I >= 1/a}
    raise ValueError(spec)


def conservative(rec):
    """honest lower-bound version of a circ record: P(correct label) -> Wilson 95 % lower bound, the rest unchanged."""
    out = dict(T=rec["T"], P={})
    for e, P in rec["P"].items():
        Q = P.copy()
        Q[e] = M.wilson(int(round(P[e] * rec["T"])), rec["T"])[0]
        out["P"][e] = Q
    return out


def evaluate(cfg, circ, kf, inv, fam, eps, setting, lower=False):
    """returns dict of probabilities (None if inputs missing).  lower=True: honest success lower bound (Wilson lower
    bound for every PUB's correct-label probability and Wilson upper bound for KF alarms)."""
    N8 = circ.get((fam, eps, setting, 8192))
    Nf = circ.get((fam, eps, setting, cfg["Nf"]))
    if lower and N8 is not None and Nf is not None:
        N8, Nf = conservative(N8), conservative(Nf)
    kfA = kf.get((fam, eps, setting, cfg["NkfA"]))
    kfB = kf.get((fam, eps, setting, 8192))
    if N8 is None or Nf is None or (cfg["kf"] != "none" and (kfA is None or kfB is None)):
        return None
    P8, PF = N8["P"], Nf["P"]
    kat_pass = float(np.prod([P8[k][k] for k in cfg["kats"]])) if cfg["kats"] else 1.0
    aA = kf_alarm(kfA, cfg["kf"]) if cfg["kf"] != "none" else 0.0
    aB = kf_alarm(kfB, cfg["kf"]) if cfg["kf"] != "none" else 0.0
    if lower:
        if cfg["kf"] != "none":
            aA = M.wilson(int(round(aA * kfA["T"])), kfA["T"])[1]
            aB = M.wilson(int(round(aB * kfB["T"])), kfB["T"])[1]
    gate = kat_pass * (1 - aA)
    valid_base = kat_pass * (1 - aB)               # strict replica rule + KF replica (same law, new draws)
    fc, ok, alarm = {}, {}, {}
    for d in M.KEYS:
        if cfg["frames"] == 1:
            fc[d] = float(sum(PF[d][l] for l in M.KEYS if l != d))
            ok[d] = float(PF[d][d])
            alarm[d] = 0.0
        elif cfg["frames"] == "inv":
            I = inv.get((fam, eps, setting, 8192))
            if I is None and fam == "none":
                I = circ.get((fam, eps, setting, 8192))     # honest: swapped-order record law modelled as key d^-1 law
            if I is None:
                return None
            Pi = I["P"][INV[d]]
            fc[d] = float(sum(PF[d][l] * Pi[INV[l]] for l in M.KEYS if l != d))
            ok[d] = float(PF[d][d] * Pi[INV[d]])
            alarm[d] = float(sum(PF[d][l1] * Pi[l2] for l1 in M.KEYS for l2 in M.KEYS if l2 != INV[l1])) \
                if cfg["alarm"] else 0.0
        else:
            f_, o_, a_ = 0.0, 0.0, 0.0
            for c in CS:
                e = (c * d) % 11
                f_ += sum(PF[d][l] * PF[e][(c * l) % 11] for l in M.KEYS if l != d)
                o_ += PF[d][d] * PF[e][e]
                if cfg["alarm"]:
                    a_ += sum(PF[d][l1] * PF[e][l2] for l1 in M.KEYS for l2 in M.KEYS if l2 != (c * l1) % 11)
            fc[d], ok[d], alarm[d] = f_ / 9, o_ / 9, a_ / 9
    no_alarm = float(np.prod([1 - alarm[d] for d in M.KEYS]))
    no_alarm_no_fc = float(np.prod([1 - alarm[d] - fc[d] for d in M.KEYS]))
    p_any_fc_valid = no_alarm - no_alarm_no_fc                 # P(no frame alarm and >= 1 FC)
    camp_fc = gate * valid_base * p_any_fc_valid
    succ = gate * valid_base * float(np.prod([ok[d] for d in M.KEYS]))
    return dict(gate=gate, kat_pass=kat_pass, kf_alarm_A=aA, kf_alarm_B=aB, valid=valid_base * no_alarm,
                target_fc_mean=float(np.mean([fc[d] for d in M.KEYS])), target_fc_max=float(max(fc.values())),
                target_fc_and_kf_pass=float(np.mean([fc[d] for d in M.KEYS])) * (1 - aA),
                campaign_fc=camp_fc, success=succ, frame_alarm_any=1 - no_alarm)


def budgets():
    out = {}
    for name, cfg in CONFIGS.items():
        nf = 2 if cfg["frames"] in (2, "inv") else 1
        jobs = M.campaign_jobs(n_kat=len(cfg["kats"]) if cfg["kats"] else 0, N_kf=cfg["NkfA"], n_frames=nf,
                               N_frame=cfg["Nf"])
        out[name] = M.budget_report(jobs)
    return out


def main(out):
    circ, kf, inv = load_all()
    stress_keys = sorted({(k[0], k[1]) for k in circ if k[0] != "none" and k[2] == "K-median"})
    fams = sorted({k[0] for k in stress_keys})
    table = {}
    worst = {}
    for name, cfg in CONFIGS.items():
        rows = []
        for fam, eps in stress_keys:
            r = evaluate(cfg, circ, kf, inv, fam, eps, "K-median")
            if r is not None:
                rows.append(dict(family=fam, eps=eps, **r))
        table[name] = rows
        w = {}
        for fam in fams:
            fr = [r for r in rows if r["family"] == fam]
            if not fr:
                continue
            b = max(fr, key=lambda r: r["campaign_fc"])
            bt = max(fr, key=lambda r: r["target_fc_mean"])
            w[fam] = dict(max_campaign_fc=b["campaign_fc"], at_eps=b["eps"], gate=b["gate"], valid=b["valid"],
                          max_target_fc_mean=bt["target_fc_mean"], at_eps_target=bt["eps"],
                          max_target_fc_and_kf_pass=max(r["target_fc_and_kf_pass"] for r in fr))
        worst[name] = dict(by_family=w, overall_max_campaign_fc=max((x["max_campaign_fc"] for x in w.values()), default=None),
                           worst_family=max(w, key=lambda f: w[f]["max_campaign_fc"]) if w else None)
    honest = {}
    for name, cfg in CONFIGS.items():
        honest[name] = {}
        for setting in ("K-median", "K-layered", "K-median-x1.5"):
            r = evaluate(cfg, circ, kf, inv, "none", 0.0, setting)
            if r is not None:
                lo = evaluate(cfg, circ, kf, inv, "none", 0.0, setting, lower=True)
                r["success_lower95_conservative"] = lo["success"]
                r["T_per_pub"] = circ[("none", 0.0, setting, 8192)]["T"]
            honest[name][setting] = r
    M.dumpj(dict(configs=CONFIGS, worst=worst, honest=honest, budget=budgets(), table=table), out)
    print(f"{'config':24s} {'worstFC':>10s} {'family':>10s} {'P(succ) Kmed':>13s} {'Klay':>8s} {'x1.5':>8s} {'caps':>6s} {'pess AB':>8s} ok")
    B = budgets()
    for name in CONFIGS:
        h = honest[name]
        def g(s):
            return f"{h[s]['success']:.4f}" if h.get(s) else "  n/a "
        wv = worst[name]['overall_max_campaign_fc']
        print(f"{name:24s} {wv:>10.2e} {str(worst[name]['worst_family']):>10s} "
              f"{g('K-median'):>13s} {g('K-layered'):>8s} {g('K-median-x1.5'):>8s} {B[name]['sum_caps_s']:>6} "
              f"{B[name]['path_AB_cost_s']['pess_per_pub']:>8.1f} {B[name]['hard_ok']}")


if __name__ == "__main__":
    main(sys.argv[1])
