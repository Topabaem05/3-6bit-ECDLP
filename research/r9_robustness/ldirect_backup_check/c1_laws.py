"""c1_laws.py -- independent checker (r9 / ldirect_backup_check): exact per-KEY laws of L-direct and H-direct.

Simulation only.  Own code paths:
  * own EC arithmetic on y^2 = x^3 + 2x + 6 over F_7 (G = (1,3)): Q_d = [d]G by repeated addition (d = 1..10);
  * per-key circuits from the PINNED coordinate-only compilers (inputs: curve, G, Q coordinates only):
      L-direct: w6_ldirect/compile_strict.py      H-direct: w8_hdirect/compile_hdirect.py
  * own noise-setting table (typed from SPEC section 6 + W5 x_f definition; cross-checked against w8lib.SETTINGS);
  * exact laws with R1 dmsim.BranchDM (the SPEC simulator), own record -> (u, v) conversion;
  * own eta* (W2 projection re-implemented: argmax_eta sum Q log(eta P_d + (1-eta) Qa x Qb)), compared to W2's;
  * class-(ii) margins and per-shot growth with the frozen rule S v3 module (design-specific constants).
Key-free controls:
  * KF of H-direct: the delivered KF circuit (the PUB with public role 'kf' in campaign_v4_1.json; its ID is read
    at run time, not written here) -> own dmsim law;
  * KF-L: NO L-direct KF was ever delivered; the producer's KF-L ops (ldirect_backup/out/kf_ldirect_ops.json) are read
    and simulated here with dmsim (own law); it is the producer's construction (stated in RESULTS.md);
  * CALA..CALD from their registered QASM files -> own dmsim laws.
Comparison with delivered ID-keyed laws is done as UNLABELLED multisets in memory (no ID -> key pairing is formed
on disk or printed).  referee_sealed/ is never opened.
Output: out/c1_laws.npz (keys '<design>|<key or KF/CALx>|<setting>'), out/c1_laws.json
"""
import importlib.util
import json
import math
import os
import sys
import time

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
RES = "/Users/topamini/code/양자연구/research"
R6 = os.path.join(RES, "r6_m4_redesign")
PROD = os.path.join(RES, "r9_robustness", "ldirect_backup")

# ------------------------------------------------------------------ audit: refuse any sealed path
_OPENED = []


def _audit(event, args):
    if event == "open":
        p = str(args[0])
        _OPENED.append(p)
        if "referee_sealed" in p:
            raise RuntimeError("refused: sealed path " + p)


sys.addaudithook(_audit)


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


sys.path.insert(0, os.path.join(RES, "r1_qasm_audit"))
import dmsim  # noqa: E402

RS = load_mod("rule_s_v3", os.path.join(R6, "w9_rules3", "rule_s_v3.py"))
CL = load_mod("compile_strict", os.path.join(R6, "w6_ldirect", "compile_strict.py"))
CH = load_mod("compile_hdirect", os.path.join(R6, "w8_hdirect", "compile_hdirect.py"))

# ------------------------------------------------------------------ own EC arithmetic
P_, A_, B_ = 7, 2, 6
G = (1, 3)


def ec_add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % P_ == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_) * pow(2 * y1, -1, P_) % P_
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P_) % P_
    x3 = (lam * lam - x1 - x2) % P_
    return (x3, (lam * (x1 - x3) - y1) % P_)


def multiples():
    out, Pt = {}, None
    for d in range(1, 12):
        Pt = ec_add(Pt, G)
        out[d] = Pt
    assert out[11] is None and all(out[d] is not None for d in range(1, 11))
    for d in range(1, 11):
        x, y = out[d]
        assert (y * y - (x ** 3 + A_ * x + B_)) % P_ == 0
    return {d: out[d] for d in range(1, 11)}


# ------------------------------------------------------------------ own noise table (SPEC section 6; W5 x_f)
BASE = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
SET = {"K-median": dict(BASE), "K-layered": dict(BASE, e2=3.35e-3),
       "K-good": dict(BASE, e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6),
       "K-slow": dict(BASE, t_meas=1.6e-6, t_ff=2.0e-6), "K-mcm3": dict(BASE, e_ro=3e-2),
       "K-mcm5": dict(BASE, e_ro=5e-2)}
for f in (1.5, 2.0, 2.5):
    SET[f"K-median-x{f:g}"] = dict(BASE, e1=BASE["e1"] * f, e2=BASE["e2"] * f, e_ro=BASE["e_ro"] * f,
                                   T1=BASE["T1"] / f, T2=BASE["T2"] / f)
SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2",
            "K-median-x2.5"]


def law(ops, setting=None):
    if setting is None:
        nz = dmsim.Noise()
    else:
        s = SET[setting]
        nz = dmsim.Noise(**{k: s[k] for k in ("e1", "e2", "e_ro", "T1", "T2", "t1q", "t2q", "t_meas", "t_ff")})
    sim = dmsim.BranchDM(nz).run_ops(ops)
    p = sim.probs256()
    P = np.zeros((16, 16))
    for r in range(256):                       # record r: ca bits 0..3, cb bits 4..7
        P[r & 15, r >> 4] += p[r]
    return P, max(sim.time)


def ideal(d):
    return RS.ideal_joint(d, 4, 4)


def tvd(a, b):
    return 0.5 * float(np.abs(np.asarray(a, float).ravel() - np.asarray(b, float).ravel()).sum())


def eta_star(Q, d):
    """own W2 projection: argmax over eta in [0,1] of sum Q log(eta P_d + (1-eta) B), B = Qa x Qb (golden section on
    a concave function, then a few Newton polish steps)."""
    Q = np.asarray(Q, float).ravel()
    Q = Q / Q.sum()
    Qm = Q.reshape(16, 16)
    B = np.outer(Qm.sum(1), Qm.sum(0)).ravel()
    Pd = ideal(d).ravel()
    D = Pd - B
    m = Q > 0

    def g(e):
        return float((Q[m] * D[m] / (B[m] + e * D[m])).sum())

    lo, hi = 0.0, 1.0
    if g(0.0) <= 0:
        return 0.0
    if g(1.0) >= 0:
        return 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if g(mid) > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def count_ops(ops, kind):
    n = 0
    for o in ops:
        if o[0] == kind:
            n += 1
        elif o[0] == "if":
            n += sum(1 for b in o[2] if b[0] == kind)
    return n


def main():
    t0 = time.time()
    rep = dict(note="independent checker; simulation only; laws keyed by KEY; no file IDs written")
    # ---- settings cross-check against the upstream helper (read-only import)
    sys.path.insert(0, os.path.join(R6, "w8_hdirect"))
    import w8lib as W8  # noqa: E402
    diff = {s: {k: (SET[s][k], W8.SETTINGS[s][k]) for k in SET[s] if abs(SET[s][k] - W8.SETTINGS[s][k]) > 1e-18}
            for s in SETTINGS}
    rep["settings_equal_w8lib"] = all(not v for v in diff.values())
    rep["settings"] = SET
    Qs = multiples()
    rep["Q_by_key"] = {d: list(Qs[d]) for d in Qs}
    laws = {}
    meta = {}
    rsL = RS.RuleS(design="L-direct/T5/(4,4)")
    rsH = RS.RuleS(design="H-direct/T5/(4,4)")
    for design, C, rs in (("L", CL, rsL), ("H", CH, rsH)):
        cz, dur, nl = {}, {}, {}
        for d in range(1, 11):
            res = C.compile_public(7, 2, 6, G, Qs[d])
            ops = res["ops"]
            cz[d] = count_ops(ops, "cz")
            P0, _ = law(ops)
            nl[d] = tvd(P0, ideal(d))
            for s in SETTINGS:
                P, du = law(ops, s)
                assert abs(P.sum() - 1) < 1e-9 and P.min() > -1e-12
                laws[f"{design}|{d}|{s}"] = P
                if s == "K-median":
                    dur[d] = du * 1e6
        meta[design] = dict(cz_by_key=cz, noiseless_tvd_max=max(nl.values()), duration_us_K_median=dur)
        print(design, "cz", cz, "noiseless tvd max", max(nl.values()), round(time.time() - t0, 1), flush=True)
    # ---- key-free controls and calibration circuits (own dmsim laws)
    camp = json.load(open(os.path.join(R6, "w13_campaign_v4_1", "campaign_v4_1.json")))
    kf_id = next(p["id"] for j in camp["jobs"] for p in j["pubs"] if p["role"] == "kf")
    ops_kfh = W8.load_qasm_ops(os.path.join(R6, "w8_hdirect", "qasm", kf_id + ".qasm"))[0]
    kfl_raw = json.load(open(os.path.join(PROD, "out", "kf_ldirect_ops.json")))["kf_l"]
    ops_kfl = W8.to_ops(kfl_raw)
    cal_paths = {"CALA": os.path.join(R6, "w7_campaign", "circuits", "CALA.qasm"),
                 "CALB": os.path.join(R6, "w7_campaign", "circuits", "CALB.qasm"),
                 "CALC": os.path.join(R6, "w11_campaign_v4", "circuits", "CALC.qasm"),
                 "CALD": os.path.join(R6, "w11_campaign_v4", "circuits", "CALD.qasm")}
    ops_cal = {c: W8.load_qasm_ops(p)[0] for c, p in cal_paths.items()}
    kfinfo = {}
    for name, ops in (("KFH", ops_kfh), ("KFL", ops_kfl)):
        P0, _ = law(ops)
        pr0 = np.outer(P0.sum(1), P0.sum(0))
        st, probs = W8.cut_stages(ops)
        kfinfo[name] = dict(cz=count_ops(ops, "cz"), noiseless_tvd_to_product=tvd(P0, pr0),
                            cz_per_stage=[count_ops(s["ops"], "cz") for s in st], template_problems=probs)
        for s in SETTINGS:
            P, du = law(ops, s)
            laws[f"{name}|KF|{s}"] = P
            if s == "K-median":
                kfinfo[name]["duration_us_K_median"] = du * 1e6
            kfinfo[name].setdefault("mi_nats", {})[s] = float(
                (P[P > 0] * np.log(P[P > 0] / np.outer(P.sum(1), P.sum(0))[P > 0])).sum())
    rep["kf"] = kfinfo
    for c, ops in ops_cal.items():
        for s in SETTINGS:
            P, _ = law(ops, s)
            laws[f"CAL|{c}|{s}"] = P
    print("KF/CAL done", round(time.time() - t0, 1), flush=True)
    # ---- compare with delivered / upstream laws as unlabelled multisets (in memory)
    zH = np.load(os.path.join(R6, "w8_hdirect", "out", "laws_dmsim.npz"))
    zL = np.load(os.path.join(R6, "w8_hdirect", "out", "ldirect_laws_dmsim.npz"))
    zC = np.load(os.path.join(R6, "w11_campaign_v4", "out", "cal_laws_x4.npz"))
    cmp = {}
    for design, z in (("H", zH), ("L", zL)):
        ids = sorted(set(k.split("|")[0] for k in z.files) - {"CALA", "CALB"})
        worst, hist_all = 0.0, None
        for s in SETTINGS:
            mine = [laws[f"{design}|{d}|{s}"] for d in range(1, 11)]
            if design == "H":
                mine_kf = laws[f"KFH|KF|{s}"]
            matched = []
            for cid in ids:
                Pd = np.asarray(z[f"{cid}|{s}"], float)
                devs = [float(np.abs(Pd - m).max()) for m in mine]
                if design == "H":
                    devs.append(float(np.abs(Pd - mine_kf).max()))
                j = int(np.argmin(devs))
                matched.append(j)
                worst = max(worst, devs[j])
            hist = sorted(np.bincount(matched, minlength=11 if design == "H" else 10).tolist())
            hist_all = hist if hist_all is None else hist_all
            assert hist == hist_all
        cmp[design] = dict(n_delivered=len(ids), max_abs_diff=worst, sorted_match_multiplicities=hist_all)
    worst_cal = 0.0
    for c in ("CALA", "CALB"):
        for s in SETTINGS:
            worst_cal = max(worst_cal, float(np.abs(np.asarray(zH[f"{c}|{s}"]) - laws[f"CAL|{c}|{s}"]).max()))
    for c in ("CALC", "CALD"):
        for s in SETTINGS:
            worst_cal = max(worst_cal, float(np.abs(np.asarray(zC[f"{c}|{s}"]).reshape(16, 16)
                                                     - laws[f"CAL|{c}|{s}"]).max()))
    cmp["CAL_max_abs_diff"] = worst_cal
    # producer's per-key laws (compare only)
    pz = {}
    for design, fn in (("L", "laws_ldirect_by_key.npz"), ("H", "laws_hdirect_by_key.npz")):
        p = os.path.join(PROD, "out", fn)
        z = np.load(p)
        pz[design] = sorted(z.files)[:6]
        worst = 0.0
        found = 0
        for d in range(1, 11):
            for s in SETTINGS:
                for cand in (f"{d}|{s}", f"d{d}|{s}", f"{s}|{d}", f"{s}|d{d}"):
                    if cand in z.files:
                        worst = max(worst, float(np.abs(np.asarray(z[cand]).reshape(16, 16) - laws[f"{design}|{d}|{s}"]).max()))
                        found += 1
                        break
        cmp[f"producer_{design}"] = dict(found=found, max_abs_diff=worst, example_keys=pz[design])
    rep["compare"] = cmp
    print(json.dumps(cmp), flush=True)
    # ---- eta*, margins, growth
    sys.path.insert(0, os.path.join(R6, "w2_decoder"))
    import decoder as D  # noqa: E402
    diag = {}
    for design, rs in (("L", rsL), ("H", rsH)):
        rows = {}
        for s in SETTINGS:
            es, ew2, mg, gr = [], [], [], []
            for d in range(1, 11):
                P = laws[f"{design}|{d}|{s}"]
                es.append(eta_star(P, d))
                ew2.append(float(D.projection(P, 4, 4)["eta_star"][d]))
                mg.append(rs.margins(P.ravel(), d)[0])
                gr.append(rs.growth(P.ravel(), d))
            rows[s] = dict(eta_star_by_key=es, eta_star_min=min(es), eta_star_max=max(es),
                           eta_star_W2_maxdiff=max(abs(a - b) for a, b in zip(es, ew2)),
                           classii_margin_by_key=mg, classii_margin_min=min(mg), growth_by_key=gr,
                           growth_min=min(gr), growth_argmin_key=int(np.argmin(gr)) + 1,
                           naive_N=(math.log(1e7) / min(gr)) if min(gr) > 0 else None)
        diag[design] = rows
    rep["diag"] = diag
    rep["meta"] = meta
    rep["sec"] = round(time.time() - t0, 1)
    rep["opened_sealed"] = sum("referee_sealed" in p for p in _OPENED)
    np.savez_compressed(os.path.join(OUT, "c1_laws.npz"), **{k: v for k, v in laws.items()})
    with open(os.path.join(OUT, "c1_laws.json"), "w") as fh:
        json.dump(rep, fh, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    for design in ("L", "H"):
        for s in ("K-median", "K-layered", "K-median-x1.5"):
            r = diag[design][s]
            print(design, s, "eta*", round(r["eta_star_min"], 4), round(r["eta_star_max"], 4), "growth min",
                  round(r["growth_min"], 5), "key", r["growth_argmin_key"], "naiveN", r["naive_N"])
    print("done", rep["sec"], "s")


if __name__ == "__main__":
    main()
