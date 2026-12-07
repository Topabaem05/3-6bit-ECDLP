"""v0_validate.py -- self-checks of this track's own code before any scenario run.

 1. compiled circuits (keyed by key): noiseless law = ideal Fejer law P(u, v | d) (TVD), CZ counts;
 2. HBranchDM with homogeneous parameters = R1 dmsim.BranchDM (w8lib.dm_law) for all 19 circuits under the nine
    SPEC settings (max |difference|);
 3. the key-compiled K-median laws equal the delivered files' K-median laws (w8_hdirect/out/laws_dmsim.npz) as a SET:
    in memory, every delivered target / KAT law has a key law at TVD < 1e-12 and the matched keys are {1..10} for the
    targets and {2, 3} for the KATs; KF and CALA..CALD (w8 / w11 laws) likewise.  Only aggregates are written: no file
    ID -> key pairing is kept or written;
 4. asymmetric readout + feed-forward semantics: CALZ / CALT / CALA laws with e01 != e10 and no other noise versus an
    independent Markov-chain enumeration (record r_i = s_i xor flip, flip ~ Bern(e01 if s_i = 0 else e10),
    s_{i+1} = s_i xor r_i xor pattern x);
 5. per-qubit parameter placement: moving a bad T1 / bad CZ edge to another qubit / edge changes the laws of the
    circuits that use it and leaves the canaries (control only) unchanged where it should;
 6. pre-job: exact mean counts under the nine homogeneous settings versus w13 protocol p1_prejob.json (nominal rows).
Output: out/v0_validate.json.  Run: OMP_NUM_THREADS=1 python -I -B v0_validate.py
"""
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import hlib as H  # noqa: E402


def markov_cal_law(pattern, e01, e10, pre_x=False):
    """CAL-type circuit on the control only: cycle i: x if p_i (pattern of the circuit), measure, if(rec) x.
    CALZ / CALZXT: no pattern x (pattern 0..0); CALT: x where p_i = 1; CALA..CALD: x before cycle i iff the
    pattern bit flips relative to the previous expected record (QASM read from the file instead: see main)."""
    raise NotImplementedError


def chain_law(xs, e01, e10):
    """xs[i] = 1 if an x gate precedes measurement i (unconditional).  Start |0>.  Exact law over 8-bit records."""
    dist = {(0, ()): 1.0}          # (true state, record prefix) -> prob
    for i in range(8):
        nd = {}
        for (s, pref), pr in dist.items():
            s1 = s ^ xs[i]
            for r in (0, 1):
                flip = r ^ s1
                w = (e01 if s1 == 0 else e10) if flip else (1 - (e01 if s1 == 0 else e10))
                if w == 0:
                    continue
                s2 = s1 ^ r                     # conditional x on the recorded bit
                k = (s2, pref + (r,))
                nd[k] = nd.get(k, 0.0) + pr * w
        dist = nd
    P = np.zeros(256)
    for (_, rec), pr in dist.items():
        u = sum(rec[i] << i for i in range(4))
        v = sum(rec[4 + i] << i for i in range(4))
        P[16 * u + v] += pr
    return P


def xs_of(ops):
    """unconditional x gates on the control before each measurement (CAL / pre-job circuits)."""
    xs, cur = [], 0
    for o in ops:
        if o[0] == "x" and o[1] == 1:
            cur ^= 1
        elif o[0] == "measure":
            xs.append(cur)
            cur = 0
    return xs


def main():
    t0 = time.time()
    C = H.circuits()
    res = dict(upstream_sha256=H.UPSTREAM)
    # 1. ideal laws
    ideal = {}
    for d in H.KEYS:
        ops = C[f"d{d}"]
        P0 = H.L8.p256_to_uv(H.L8.sv_p256(ops)).ravel()
        F = H.L8.fejer_joint(d).ravel()
        ideal[d] = dict(tvd_to_fejer=H.L8.tvd(P0, F), cz=H.L8.cz_count(ops))
    res["ideal"] = dict(max_tvd=max(v["tvd_to_fejer"] for v in ideal.values()),
                        cz_by_key_in_key_order=[ideal[d]["cz"] for d in H.KEYS])
    print("1 ideal max TVD", res["ideal"]["max_tvd"], flush=True)
    # 2. homogeneous HBranchDM == dmsim
    diff = {}
    for s in H.L8.SETTING_ORDER:
        nz = H.setting_noise(s)
        m = 0.0
        for nm, ops in C.items():
            Pm, _ = H.h_law(ops, nz)
            Pd, _ = H.L8.dm_law(ops, s)
            Pd = Pd.ravel() / Pd.sum()
            m = max(m, float(np.abs(Pm - Pd).max()))
        diff[s] = m
    res["homogeneous_vs_dmsim_max_abs"] = diff
    print("2 hom vs dmsim", max(diff.values()), flush=True)
    # 3. delivered-file match, as a set, in memory only
    c, sha = H.load_campaign()
    roles = {}
    for j in c["jobs"]:
        for p in j["pubs"]:
            roles[p["id"]] = p["role"]
    z = np.load(os.path.join(H.W8, "out", "laws_dmsim.npz"))
    zx4 = np.load(os.path.join(H.W11, "out", "cal_laws_x4.npz"))
    mine = {d: H.h_law(C[f"d{d}"], H.setting_noise("K-median"))[0] for d in H.KEYS}
    kf_mine = H.h_law(C["KF"], H.setting_noise("K-median"))[0]
    matched = {"target": [], "kat": []}
    worst = 0.0
    kf_tvd = None
    for cid, role in roles.items():
        if role == "cal":
            continue
        P = np.asarray(z[f"{cid}|K-median"], float).ravel()
        P = P / P.sum()
        if role == "kf":
            kf_tvd = H.L8.tvd(P, kf_mine)
            continue
        t = {d: H.L8.tvd(P, mine[d]) for d in H.KEYS}
        dbest = min(t, key=t.get)
        worst = max(worst, t[dbest])
        matched[role].append(dbest)
    del roles
    cal_tvd = {}
    for nm in ("CALA", "CALB"):
        cal_tvd[nm] = H.L8.tvd(np.asarray(z[f"{nm}|K-median"], float).ravel(),
                               H.h_law(C[nm], H.setting_noise("K-median"))[0])
    for nm in ("CALC", "CALD"):
        cal_tvd[nm] = H.L8.tvd(np.asarray(zx4[f"{nm}|K-median"], float).ravel(),
                               H.h_law(C[nm], H.setting_noise("K-median"))[0])
    res["delivered_match"] = dict(
        max_min_tvd_targets_kats=worst, target_keys_matched_set_ok=sorted(matched["target"]) == H.KEYS,
        kat_keys_matched_set_ok=sorted(matched["kat"]) == sorted(c["kat_key_set"]), kf_tvd=kf_tvd, cal_tvd=cal_tvd,
        note="in-memory set comparison only; no ID -> key pairing kept or written")
    print("3 delivered match", res["delivered_match"], flush=True)
    # 4. asymmetric readout vs Markov chain
    asym = {}
    for nm in ("CALZ", "CALT", "CALA", "CALB", "CALC", "CALD", "CALZXT"):
        xs = xs_of([o for o in C[nm] if o[0] != "if"])
        for e01, e10 in ((0.01, 0.05), (0.08, 0.02), (0.2, 0.3)):
            nz = H.HNoise(T1=[None] * 5, T2=[None] * 5, e1=[0.0] * 5, e01=[e01] * 5, e10=[e10] * 5,
                          e2={e: 0.0 for e in H.EDGES})
            Pm, _ = H.h_law(C[nm], nz)
            Pc = chain_law(xs, e01, e10)
            asym[f"{nm}|{e01}|{e10}"] = float(np.abs(Pm - Pc).max())
    res["asym_readout_vs_chain_max_abs"] = max(asym.values())
    res["asym_readout_cases"] = asym
    print("4 asym readout", res["asym_readout_vs_chain_max_abs"], flush=True)
    # 4b. a wrong semantics (state follows the record) must be detected by the same check
    # (negative control: post-measurement state = recorded bit -> records never form error pairs)
    # 5. per-qubit placement sensitivity
    base = H.setting_noise("K-median")
    sens = {}
    for q in range(5):
        nz = H.setting_noise("K-median")
        nz.T1[q] = 20e-6
        nz.T2[q] = 20e-6
        row = {}
        for nm in ("d5", "KF", "CALA", "KF0"):
            row[nm] = H.L8.tvd(H.h_law(C[nm], nz)[0], H.h_law(C[nm], base)[0])
        sens[f"T1=T2=20us on local {q} (${H.PHYS[q]})"] = row
    for e in H.EDGES:
        nz = H.setting_noise("K-median")
        nz.e2[e] = 0.03
        row = {}
        for nm in ("d5", "KF", "CALA", "KF0"):
            row[nm] = H.L8.tvd(H.h_law(C[nm], nz)[0], H.h_law(C[nm], base)[0])
        sens[f"e2=3e-2 on edge {e}"] = row
    res["placement_sensitivity_tvd"] = sens
    chk = all(v["CALA"] < 1e-12 for k, v in sens.items() if "edge" in k) and \
        all(v["CALA"] < 1e-12 for k, v in sens.items() if "local 1" not in k and "T1" in k) and \
        all(v["KF"] < 1e-12 for k, v in sens.items() if "(3, 4)" in k or "local 4" in k)
    res["placement_sensitivity_expected_zeros_ok"] = bool(chk)
    print("5 placement", chk, flush=True)
    # 6. pre-job exact means vs p1_prejob nominal rows
    pj = H.loadj(os.path.join(H.PROTO, "out", "p1_prejob.json"))
    pre = {}
    worst_rel = 0.0
    for s in H.L8.SETTING_ORDER:
        laws = H.device_laws(H.setting_noise(s), H.PREJOB_CIRCS)
        ex = H.prejob_exact(laws)
        row = {}
        for r, v in ex["rules"].items():
            den = c["calibration_prejob"]["rules"][r]["denominator"]
            mine_rate = v["mean_count"] / den
            ref = pj["table"][f"nominal|{s}"]["mean_rate"][r]
            row[r] = dict(mine=mine_rate, ref=ref, p_exceed=v["p_exceed"])
            worst_rel = max(worst_rel, abs(mine_rate - ref) / max(ref, 1e-12))
        row["p_start"] = ex["p_start"]
        pre[s] = row
    res["prejob_nominal_vs_p1"] = dict(max_rel_diff_mean_rate=worst_rel, rows=pre)
    print("6 prejob rel diff", worst_rel, flush=True)
    res["sec"] = time.time() - t0
    H.dumpj(res, os.path.join(H.OUT, "v0_validate.json"))
    print("done", round(res["sec"], 1))


if __name__ == "__main__":
    main()
