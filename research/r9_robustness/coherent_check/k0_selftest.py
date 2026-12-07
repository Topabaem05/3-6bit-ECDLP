"""k0_selftest.py -- checker self-tests (simulation only).

S1  zero coherent error: my CkDM laws vs the dmsim reference laws that are KEY-indexed (w4_eval s2_noise.npz, keys
    'H-direct|T5|4,4|d|<setting>') and W5 ('primary_m44|d|<setting>') -> max TVD
S2  KF / CALA / CALB vs w8 laws_dmsim.npz entries of PUBLIC-role IDs (KF role, CAL) and CALC / CALD vs w11 cal_laws_x4
S3  my compiled circuit set vs the delivered ops (w8_hdirect/ops/*.json) AS A SET, in memory: every delivered target /
    KAT ops equals one of my T1..T10 (bit-exact), the two KAT files equal {T2, T3} as a set; nothing per ID is printed
    or written
S4  analytic coherent infidelities (OR, CP) and the RB assignment error from my gate matrices
S5  coherent-only noiseless check: CkDM with zero incoherent noise and OR / CP / RB vs an own pure-state branch
    simulation (state vectors per record) -> max |dP|
Output: out/k0_selftest.json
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

import cklib as K  # noqa: E402


def tvd(a, b):
    a = np.asarray(a, float).ravel()
    b = np.asarray(b, float).ravel()
    return 0.5 * float(np.abs(a / a.sum() - b / b.sum()).sum())


def sv_branch_law(ops, eps=0.0, xmult=2.0, phi=0.0, theta=0.0, axis="y"):
    """Own pure-state branch simulator (no incoherent noise): psi[B, 32] per record."""
    U = dict(sx=K.rxm(eps) @ K.SXM, x=K.rxm(xmult * eps) @ K.XM)
    Rm = K.rym if axis == "y" else K.rxm
    psi = np.zeros((1, 32), complex)
    psi[0, 0] = 1
    rec = np.zeros(1, np.int64)
    idx = np.arange(32)

    def g1(ps, M, q):
        B = ps.shape[0]
        T = ps.reshape(B, 32 >> (q + 1), 2, 1 << q)
        return np.einsum("ab,xhbl->xhal", M, T).reshape(B, 32)

    def mat(o):
        return K.rzm(o[2]) if o[0] == "rz" else U[o[0]]
    for o in ops:
        if o[0] == "cz":
            a, b = o[1], o[2]
            m = ((idx >> a) & 1) & ((idx >> b) & 1)
            psi = psi * np.where(m == 1, -np.exp(1j * phi), 1.0)[None]
        elif o[0] in ("rz", "sx", "x"):
            psi = g1(psi, mat(o), o[1])
        elif o[0] == "measure":
            q, bit = o[1], K.bitpos(o[2])
            if theta:
                psi = g1(psi, Rm(-theta), q)
            z = (idx >> q) & 1
            p0, p1 = psi * (z == 0)[None], psi * (z == 1)[None]
            psi = np.concatenate([p0, p1])
            if theta:
                psi = g1(psi, Rm(theta), q)
            rec = np.concatenate([rec, rec | (1 << bit)])
        elif o[0] == "if":
            bit = K.bitpos(o[1])
            sel = ((rec >> bit) & 1) == 1
            for oo in o[2]:
                psi[sel] = g1(psi[sel], mat(oo), oo[1])
    P = np.zeros(256)
    np.add.at(P, 16 * (rec & 15) + (rec >> 4), (np.abs(psi) ** 2).sum(1))
    return P


def main():
    t0 = time.time()
    out = {}
    C = K.circuits()
    # S1
    W4 = np.load(os.path.join(K.R6, "w4_eval", "out", "s2_noise.npz"))
    W5 = np.load(os.path.join(K.R6, "w5_campaign", "out", "s2_dists.npz"))
    s1 = {}
    for nm, s in (("K-median", K.setting("K-median")), ("K-layered", K.setting("K-layered")),
                  ("K-mcm3", K.setting("K-mcm3")), ("K-good", K.setting("K-good"))):
        mx = 0.0
        for d in range(1, 11):
            P = K.law(C[f"T{d}"], s)
            mx = max(mx, tvd(P, W4[f"H-direct|T5|4,4|{d}|{nm}"]))
        s1[nm] = mx
    w5k = sorted({k.split("|")[2] for k in W5.files if k.startswith("primary_m44|")})
    for nm in w5k:
        if nm.startswith("K-median-x"):
            f = float(nm.split("x")[-1])
            s = K.setting("K-median", f=f)
            mx = 0.0
            for d in (1, 4, 7, 10):
                mx = max(mx, tvd(K.law(C[f"T{d}"], s), W5[f"primary_m44|{d}|{nm}"]))
            s1["W5 " + nm] = mx
    out["S1_targets_vs_dmsim_keyindexed_max_tvd"] = s1
    print("S1", s1, flush=True)
    # S2 (public-role IDs only: KF and CAL)
    camp = json.load(open(os.path.join(K.R6, "w13_campaign_v4_1", "campaign_v4_1.json")))
    jA = [j for j in camp["jobs"] if j["name"] == "A"][0]
    kf_id = [p["id"] for p in jA["pubs"] if p["role"] == "kf"][0]
    L8 = np.load(os.path.join(K.W8, "out", "laws_dmsim.npz"))
    X4 = np.load(os.path.join(K.R6, "w11_campaign_v4", "out", "cal_laws_x4.npz"))
    s2 = {}
    for nm, f in (("K-median", 1.0), ("K-median-x1.5", 1.5), ("K-median-x2", 2.0)):
        s = K.setting("K-median", f=f)
        s2[nm] = dict(KF=tvd(K.law(C["KF"], s), L8[f"{kf_id}|{nm}"]),
                      CALA=tvd(K.law(C["CALA"], s), L8[f"CALA|{nm}"]),
                      CALB=tvd(K.law(C["CALB"], s), L8[f"CALB|{nm}"]),
                      CALC=tvd(K.law(C["CALC"], s), X4[f"CALC|{nm}"]),
                      CALD=tvd(K.law(C["CALD"], s), X4[f"CALD|{nm}"]))
    out["S2_kf_cal_vs_dmsim_tvd"] = s2
    print("S2", s2, flush=True)
    # S3 delivered ops as a set (in memory only)
    def norm_ops(lst):
        o2 = []
        for o in lst:
            if o[0] == "if":
                o2.append(("if", (str(o[1][0]), int(o[1][1])), norm_ops(o[2])))
            elif o[0] == "measure":
                o2.append(("measure", int(o[1]), (str(o[2][0]), int(o[2][1]))))
            elif o[0] == "rz":
                o2.append(("rz", int(o[1]), float(o[2])))
            elif o[0] == "cz":
                o2.append(("cz", int(o[1]), int(o[2])))
            else:
                o2.append((o[0], int(o[1])))
        return o2
    mine = {d: repr(norm_ops(C[f"T{d}"])) for d in range(1, 11)}
    roles = {p["id"]: p["role"] for j in camp["jobs"] for p in j["pubs"]}
    tgt_hits, kat_hits, kf_eq = [], [], None
    for cid, role in roles.items():
        if role not in ("target", "kat", "kf"):
            continue
        ops = norm_ops(json.load(open(os.path.join(K.W8, "ops", cid + ".json")))["ops"])
        r = repr(ops)
        if role == "kf":
            kf_eq = r == repr(norm_ops(C["KF"]))
            continue
        hit = [d for d in mine if mine[d] == r]
        (tgt_hits if role == "target" else kat_hits).append(hit[0] if len(hit) == 1 else None)
    out["S3_delivered_ops_set"] = dict(
        targets_match_my_T1_T10_as_set=sorted(x for x in tgt_hits if x) == list(range(1, 11)),
        kats_match_my_T2_T3_as_set=sorted(x for x in kat_hits if x) == [2, 3],
        kf_equal_build_kf=kf_eq)
    del tgt_hits, kat_hits
    print("S3", out["S3_delivered_ops_set"], flush=True)
    # S4 analytic
    e, ph, th = 0.077, 0.094, 0.525
    r_sx = K.avg_infid_1q(K.rxm(e) @ K.SXM, K.SXM)
    F = abs((3 + np.exp(1j * ph)) / 4) ** 2
    r_cz = (4 / 5) * (1 - F)
    out["S4_analytic"] = dict(r_sx_at_0p077=r_sx, formula_2_3_sin2=2 / 3 * math.sin(e / 2) ** 2,
                              r_cz_at_0p094=r_cz, formula_0p3_1mcos=0.3 * (1 - math.cos(ph)),
                              p_ro_at_0p525=math.sin(th / 2) ** 2,
                              r_x_at_2eps=K.avg_infid_1q(K.rxm(2 * e) @ K.XM, K.XM))
    print("S4", out["S4_analytic"], flush=True)
    # S5 pure coherent vs own state-vector branches
    z = K.setting("zero")
    s5 = {}
    for nm, coh in (("OR", dict(eps=0.11)), ("CP", dict(phi=0.13)), ("RB", dict(theta=0.6)),
                    ("RBx", dict(theta=1.0, rb_axis="x")), ("ALL", dict(eps=-0.05, phi=0.07, theta=0.3))):
        mx = 0.0
        for c in ("T1", "T6", "KF", "CALT", "KF0"):
            P = K.law(C[c], z, **coh)
            kw = dict(eps=coh.get("eps", 0.0), phi=coh.get("phi", 0.0), theta=coh.get("theta", 0.0),
                      axis=coh.get("rb_axis", "y"))
            Q = sv_branch_law(C[c], **kw)
            mx = max(mx, float(np.abs(P - Q).max()))
        s5[nm] = mx
    out["S5_pure_coherent_dm_vs_statevector_max_abs"] = s5
    print("S5", s5, flush=True)
    out["pass"] = (max(s1.values()) < 1e-10 and max(max(v.values()) for v in s2.values()) < 1e-10
                   and all(out["S3_delivered_ops_set"].values()) and max(s5.values()) < 1e-10)
    out["sec"] = time.time() - t0
    K.dumpj(out, os.path.join(HERE, "out", "k0_selftest.json"))
    print("PASS", out["pass"], "sec", round(out["sec"], 1))


if __name__ == "__main__":
    main()
