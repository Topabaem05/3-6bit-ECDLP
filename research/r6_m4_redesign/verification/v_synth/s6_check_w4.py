"""V-synth step 6: check the blocks W4 actually uses.

(A) every block of W4's rebuilt W1a library (w4_eval/out/lib_w1a_cache.json; W4 rebuilds W1a blocks for all 24
    register assignments from W1a's candidate rows, so these are NOT the W1a block files checked in s1);
(B) every full circuit in w4_eval/circuits/ops/*.json: the stage constants must be the public doubling chains of G
    and Q, the per-stage template must be the SPEC pattern, and every stage block is cut out of the circuit ops and
    re-verified with the own builder (SPEC section 2, or section 8 for W1c R-variant a-stages with D_k computed here).
    L-merged stage blocks carry non-identity frames that the circuit file does not record; they are matched op-for-op
    against the W1b L-merged block files (verified in s1).
Output: out/w4_check.json
"""
import glob
import hashlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vs_lib as V  # noqa: E402
import s1_check_blocks as S1  # noqa: E402

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
W4 = f"{R6}/w4_eval"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
CTRL = {"T5": 1, "path5": 2}


def is_H(seg, q):
    return (len(seg) == 3 and seg[0][0] == "rz" and seg[0][1] == q and abs(float(seg[0][2]) - math.pi / 2) < 1e-12
            and seg[1][0] == "sx" and seg[1][1] == q and seg[2][0] == "rz" and seg[2][1] == q
            and abs(float(seg[2][2]) - math.pi / 2) < 1e-12)


def same_ops(a, b, tol=1e-12):
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x[0] != y[0] or list(x[1:2]) != list(y[1:2]):
            return False
        if x[0] == "rz" and abs(float(x[2]) - float(y[2])) > tol:
            return False
        if x[0] == "cz" and int(x[2]) != int(y[2]):
            return False
    return True


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]


def main():
    out = {"lib_w1a_cache": {}, "circuits": {}, "problems": []}
    # ---------------- (A) W4's W1a library
    lib_path = f"{W4}/out/lib_w1a_cache.json"
    lib = json.load(open(lib_path))
    out["lib_w1a_cache_sha256_16"] = sha(lib_path)
    pts = {V.mul(k, V.G) for k in range(1, 11)}
    nbad, worst = 0, 0.0
    lib_index = {}
    for b in lib:
        P = V.as_point(b["constant"]["point"])
        r = S1.check_block(b, expect_point=P if P in pts else (-1, -1), identity_frames=True)
        worst = max(worst, r.get("max_abs_dev") or 0)
        if not r["ok"]:
            nbad += 1
            out["problems"].append({"lib_block": [b["layout"], b["register_qubits"], P], "problems": r["problems"]})
        lib_index[(b["layout"], P, tuple(b["register_qubits"]))] = b
    keys = {(b["layout"], tuple(b["register_qubits"])) for b in lib}
    out["lib_w1a_cache"] = {"n_blocks": len(lib), "failures": nbad, "max_abs_dev": worst,
                            "layouts_x_assignments": len(keys)}
    print("W4 W1a-library blocks:", out["lib_w1a_cache"])
    # ---------------- (B) circuits
    files = sorted(glob.glob(f"{W4}/circuits/ops/*.json"))
    nstage, nbadc, worst2 = 0, 0, 0.0
    uniq = {}
    for f in files:
        c = json.load(open(f))
        name = os.path.basename(f)
        lay, ma, mb, pol = c["layout"], int(c["m_a"]), int(c["m_b"]), c["policy"]
        ctl = CTRL[lay]
        rq = [int(q) for q in c["register_qubits"]]
        G = V.as_point(c["public_input"]["G"])
        Q = V.as_point(c["public_input"]["Q"])
        probs = []
        if G != V.G:
            probs.append("public G differs")
        d = c.get("key_d_for_evaluation_only")
        if d is not None and V.mul(int(d), V.G) != Q:
            probs.append("Q != [d]G (evaluation label inconsistent)")
        want = [V.double_n(G, ma - 1 - j) for j in range(ma)] + [V.double_n(Q, mb - 1 - j) for j in range(mb)]
        if [V.as_point(s["constant"]) for s in c["stages"]] != want:
            probs.append("stage constants are not the doubling chains of G and Q")
        ops = [tuple(o) for o in c["ops"]]
        # segment at measurements
        segs, cur = [], []
        for o in ops:
            cur.append(o)
            if o[0] == "if" and cur and len(cur) >= 2 and cur[-2][0] == "measure":
                segs.append(cur)
                cur = []
        if cur:
            probs.append("trailing ops after last stage")
        if len(segs) != ma + mb:
            probs.append(f"{len(segs)} stages found, expected {ma + mb}")
        stage_res = []
        cz_total = 0
        lm = None
        if pol == "L-merged":
            lm = json.load(open(f"{R6}/w1b_conj/blocks/lmerged_{lay}_m{ma}{mb}_d{d}.json"))
        for s, seg in enumerate(segs[: ma + mb]):
            reg, i = ("ca", s) if s < ma else ("cb", s - ma)
            meas, reset = seg[-2], seg[-1]
            sp = []
            if not (meas[0] == "measure" and meas[1] == ctl and list(meas[2]) == [reg, i]):
                sp.append(f"measure wrong {meas}")
            if not (reset[0] == "if" and list(reset[1]) == [reg, i] and [tuple(x) for x in reset[2]] == [("x", ctl)]):
                sp.append(f"reset wrong {reset}")
            body = seg[:-2]
            if not is_H(body[:3], ctl) or not is_H(body[-3:], ctl):
                sp.append("H on control missing")
            corr = body[-3 - i:-3] if i else []
            for t, cop in enumerate(corr):
                if not (cop[0] == "if" and list(cop[1]) == [reg, t] and len(cop[2]) == 1 and cop[2][0][0] == "rz"
                        and cop[2][0][1] == ctl and abs(float(cop[2][0][2]) + math.pi / 2 ** (i - t)) < 1e-12):
                    sp.append(f"phase correction {t} wrong: {cop}")
            blk_ops = body[3:len(body) - 3 - i]
            if any(o[0] in ("if", "measure") for o in blk_ops):
                sp.append("classical op inside block")
            st = c["stages"][s]
            blk = {"layout": lay, "control": ctl, "register_qubits": st["register_qubits"],
                   "constant": {"point": st["constant"]}, "ops": [list(o) for o in blk_ops],
                   "frame_in": list(range(16)), "frame_out": list(range(16)), "policy": None}
            probs_ops, cz, czd = V.check_ops(blk_ops, lay)
            blk["cz"], blk["cz_depth"] = cz, czd
            cz_total += cz
            if cz != st["cz"]:
                sp.append(f"stage cz field {st['cz']} != counted {cz}")
            if [int(q) for q in st["register_qubits"]] != rq:
                sp.append("stage register_qubits differ from circuit register_qubits")
            if st["source"] == "W1c":
                k = s
                D = V.domain_D(ma, k)
                if st.get("domain") is not None and sorted(st["domain"]) != D:
                    sp.append(f"domain field {st['domain']} != computed {D}")
                if s >= ma:
                    sp.append("R-variant block used on a b-stage")
                r = S1.check_block(blk, expect_point=want[s], identity_frames=True, domain=set(D), first_stage=(s == 0))
                kind = f"R-variant D_{k}"
            elif pol == "L-merged":
                fb = lm[s]
                if not same_ops(blk_ops, [tuple(o) for o in fb["ops"]]):
                    sp.append("L-merged stage ops differ from W1b file")
                blk["frame_in"], blk["frame_out"] = fb["frame_in"], fb["frame_out"]
                r = S1.check_block(blk, expect_point=want[s], identity_frames=False, first_stage=(s == 0))
                kind = "full (L-merged frames from W1b file)"
            else:
                r = S1.check_block(blk, expect_point=want[s], identity_frames=True, first_stage=(s == 0))
                kind = "full"
                if st["source"] == "W1a":
                    lb = lib_index.get((lay, want[s], tuple(rq)))
                    if lb is None or not same_ops(blk_ops, [tuple(o) for o in lb["ops"]]):
                        sp.append("block differs from W4's W1a library entry")
            sp += r["problems"]
            hkey = hashlib.sha256(json.dumps([blk["ops"], blk["register_qubits"], blk["constant"], blk["frame_in"],
                                              blk["frame_out"], st["source"], s if st["source"] == "W1c" else -1,
                                              ma if st["source"] == "W1c" else -1]).encode()).hexdigest()
            if hkey not in uniq:
                uniq[hkey] = {"block": blk, "domain": (V.domain_D(ma, s) if st["source"] == "W1c" else None),
                              "stage_k": s, "completion": [r.get("completion_c0"), r.get("completion_c1")],
                              "where": f"{name}:{s}"}
            worst2 = max(worst2, r.get("max_abs_dev") or 0)
            nstage += 1
            stage_res.append({"stage": f"{reg[1]}{i}", "source": st["source"], "check": kind, "cz": cz,
                              "cz_depth": czd, "dev": r.get("max_abs_dev"), "ok": not sp, "problems": sp[:4]})
        if cz_total != c["cz"]:
            probs.append(f"circuit cz field {c['cz']} != sum of stage cz {cz_total} (pad?)")
        ok = not probs and all(x["ok"] for x in stage_res)
        nbadc += (not ok)
        out["circuits"][name] = {"ok": ok, "problems": probs, "stages": stage_res, "policy": pol, "layout": lay,
                                 "m": [ma, mb], "d": d, "cz": cz_total, "sha256_16": sha(f)}
    out["summary"] = {"lib_w1a_cache": out["lib_w1a_cache"], "circuits": len(files), "circuit_failures": nbadc,
                      "stage_blocks_checked": nstage, "max_abs_dev": worst2}
    out["summary"]["unique_stage_blocks"] = len(uniq)
    json.dump(out, open(os.path.join(OUT, "w4_check.json"), "w"), indent=1, default=str)
    json.dump(list(uniq.values()), open(os.path.join(OUT, "w4_stage_blocks.json"), "w"))
    print(json.dumps(out["summary"], indent=1))
    bad = [n for n, v in out["circuits"].items() if not v["ok"]]
    print("failed circuits:", bad[:10])
    for n in bad[:3]:
        v = out["circuits"][n]
        print(n, v["problems"], [x for x in v["stages"] if not x["ok"]][:2])


if __name__ == "__main__":
    main()
