"""V-synth step 1: independent SPEC section 2 / section 8 check of every producer block file.

Uses only vs_lib (own EC arithmetic, own unitary builder).  Reads the JSON files read-only.
Output: out/blocks_check.json
"""
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vs_lib as V  # noqa: E402

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)
IDENT = list(range(16))


def norm_ops(ops):
    out = []
    for op in ops:
        if op[0] == "rz":
            out.append(("rz", int(op[1]), float(op[2])))
        elif op[0] in ("sx", "x"):
            out.append((op[0], int(op[1])))
        elif op[0] == "cz":
            out.append(("cz", int(op[1]), int(op[2])))
        else:
            out.append(tuple(op))
    return out


def check_block(blk, expect_point=None, expect_policy=None, identity_frames=False, domain=None,
                first_stage=False):
    res = {"problems": []}
    layout = blk["layout"]
    control = int(blk["control"])
    rq = [int(q) for q in blk["register_qubits"]]
    fin, fout = [int(v) for v in blk["frame_in"]], [int(v) for v in blk["frame_out"]]
    pt = V.as_point(blk["constant"]["point"])
    if not V.on_curve(pt) or pt is None:
        res["problems"].append(f"constant {pt} not an affine curve point")
    if expect_point is not None and pt != expect_point:
        res["problems"].append(f"constant {pt} != expected {expect_point}")
    if expect_policy is not None and blk.get("policy") != expect_policy:
        res["problems"].append(f"policy {blk.get('policy')} != {expect_policy}")
    if identity_frames and (fin != IDENT or fout != IDENT):
        res["problems"].append("frames are not identity (lexicographic) as the policy requires")
    if first_stage and fin[0] != 0:
        res["problems"].append("first stage frame_in[0] != 0 (register does not start at O)")
    ops = norm_ops(blk["ops"])
    probs, cz, czd = V.check_ops(ops, layout)
    res["problems"] += probs
    res["cz"], res["cz_depth"] = cz, czd
    if blk.get("cz") != cz:
        res["problems"].append(f"cz field {blk.get('cz')} != counted {cz}")
    if blk.get("cz_depth") != czd:
        res["problems"].append(f"cz_depth field {blk.get('cz_depth')} != counted {czd}")
    if not probs:
        U = V.unitary(ops)
        sc = V.spec_check(U, pt, control, rq, fin, fout, domain=domain)
        res["max_abs_dev"] = sc.get("max_abs_dev")
        res["global_phase"] = sc.get("global_phase")
        res["problems"] += sc["problems"]
        if not sc["ok"] and not sc["problems"]:
            res["problems"].append(f"deviation {sc.get('max_abs_dev'):.3e} above tolerance")
        if domain is None:
            comp = sc["completion"]
            res["completion_c0"] = [comp[0][l] for l in range(11, 16)]
            res["completion_c1"] = [comp[1][l] for l in range(11, 16)]
            res["c0_completion_identity"] = res["completion_c0"] == [11, 12, 13, 14, 15]
        else:
            res["constrained_columns"] = sc["constrained_columns"]
        if domain is not None:
            # informational: is the R-block also exact on the full domain?
            full = V.spec_check(U, pt, control, rq, fin, fout, domain=None)
            res["also_full_domain_exact"] = bool(full["ok"])
    res["ok"] = not res["problems"]
    return res


def main():
    t0 = time.time()
    report = {"w1a": {}, "w1b_lconj": {}, "w1b_lmerged": {}, "w1c": {}}
    # ---------------- W1a (L-direct)
    for path in sorted(glob.glob(f"{R6}/w1a_direct/blocks/block_k*_*.json")
                       + glob.glob(f"{R6}/w1a_direct/blocks/common_*/block_k*.json")):
        m = re.search(r"block_k(\d+)", os.path.basename(path))
        k = int(m.group(1))
        blk = json.load(open(path))
        r = check_block(blk, expect_point=V.mul(k, V.G), expect_policy="L-direct", identity_frames=True,
                        first_stage=True)
        r["layout"], r["register_qubits"] = blk["layout"], blk["register_qubits"]
        if "common_" in path:
            lay = path.split("common_")[1].split("/")[0]
            if blk["layout"] != lay:
                r["problems"].append("layout mismatch with directory")
                r["ok"] = False
        report["w1a"][os.path.relpath(path, R6)] = r
    # common sets must share register_qubits
    for lay in ("T5", "path5"):
        rqs = {tuple(v["register_qubits"]) for p, v in report["w1a"].items() if f"common_{lay}/" in p}
        report[f"w1a_common_{lay}_register_qubits"] = [list(x) for x in rqs]
    # ---------------- W1b L-conj
    for path in sorted(glob.glob(f"{R6}/w1b_conj/blocks/lconj_*_C*.json")):
        m = re.search(r"lconj_(\w+)_C(\d+)\.json", os.path.basename(path))
        k = int(m.group(2))
        blk = json.load(open(path))
        r = check_block(blk, expect_point=V.mul(k, V.G), expect_policy="L-conj", identity_frames=True,
                        first_stage=True)
        r["layout"], r["register_qubits"] = blk["layout"], blk["register_qubits"]
        report["w1b_lconj"][os.path.relpath(path, R6)] = r
    # ---------------- W1b L-merged (lists of stage blocks; frames chain across the run)
    for path in sorted(glob.glob(f"{R6}/w1b_conj/blocks/lmerged_*_m*_d*.json")):
        m = re.search(r"lmerged_(\w+)_m(\d)(\d)_d(\d+)\.json", os.path.basename(path))
        lay, ma, mb, d = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
        Q = V.mul(d, V.G)  # verifier side only: expected stage constants
        expect = [V.double_n(V.G, ma - 1 - j) for j in range(ma)] + [V.double_n(Q, mb - 1 - j) for j in range(mb)]
        names = [f"a{j}" for j in range(ma)] + [f"b{j}" for j in range(mb)]
        blks = json.load(open(path))
        rr = {"stages": [], "problems": []}
        if len(blks) != ma + mb:
            rr["problems"].append(f"{len(blks)} stages, expected {ma + mb}")
        for i, blk in enumerate(blks[: ma + mb]):
            r = check_block(blk, expect_point=expect[i], expect_policy="L-merged", identity_frames=False,
                            first_stage=(i == 0))
            if blk.get("stage") != names[i]:
                r["problems"].append(f"stage name {blk.get('stage')} != {names[i]}")
                r["ok"] = False
            if i > 0 and [int(v) for v in blks[i - 1]["frame_out"]] != [int(v) for v in blk["frame_in"]]:
                rr["problems"].append(f"frame chain broken between stage {i - 1} and {i}")
            if blk["register_qubits"] != blks[0]["register_qubits"] or blk["control"] != blks[0]["control"] \
                    or blk["layout"] != lay:
                rr["problems"].append(f"stage {i}: placement/layout differs inside the run")
            rr["stages"].append({k: r[k] for k in ("ok", "cz", "cz_depth", "max_abs_dev", "problems") if k in r})
        rr["ok"] = not rr["problems"] and all(s["ok"] for s in rr["stages"])
        rr["cz_total"] = sum(s.get("cz", 0) for s in rr["stages"])
        rr["cz_per_stage"] = [s.get("cz") for s in rr["stages"]]
        report["w1b_lmerged"][os.path.relpath(path, R6)] = rr
    # ---------------- W1c R-variant (domain check with domains computed here from G)
    for path in sorted(glob.glob(f"{R6}/w1c_reachable/blocks/R_ma*_a*_*_rq*.json")):
        m = re.search(r"R_ma(\d)_a(\d)_(\w+)_rq(\d{4})\.json", os.path.basename(path))
        ma, k, lay, rqs = int(m.group(1)), int(m.group(2)), m.group(3), [int(c) for c in m.group(4)]
        blk = json.load(open(path))
        D = V.domain_D(ma, k)
        r = check_block(blk, expect_point=V.a_constant(ma, k), expect_policy="L-direct", identity_frames=True,
                        domain=set(D), first_stage=(k == 0))
        if sorted(int(v) for v in blk.get("domain", [])) != D:
            r["problems"].append(f"domain field {blk.get('domain')} != computed D_k {D}")
        if [int(q) for q in blk["register_qubits"]] != rqs:
            r["problems"].append("register_qubits differ from file name")
        if blk["layout"] != lay:
            r["problems"].append("layout differs from file name")
        r["ok"] = not r["problems"]
        r.update({"m_a": ma, "stage": k, "layout": lay, "register_qubits": rqs, "domain": D,
                  "search_status": blk.get("search", {}).get("status")})
        report["w1c"][os.path.relpath(path, R6)] = r
    # ---------------- summary
    summ = {}
    for key in ("w1a", "w1b_lconj", "w1b_lmerged", "w1c"):
        items = report[key]
        n = len(items)
        bad = [p for p, v in items.items() if not v["ok"]]
        if key == "w1b_lmerged":
            devs = [s.get("max_abs_dev", 0) or 0 for v in items.values() for s in v["stages"]]
            nst = sum(len(v["stages"]) for v in items.values())
        else:
            devs = [v.get("max_abs_dev", 0) or 0 for v in items.values()]
            nst = n
        summ[key] = {"files": n, "stage_blocks": nst, "failures": len(bad), "failed_files": bad[:20],
                     "max_abs_dev": max(devs) if devs else None}
    report["summary"] = summ
    report["elapsed_s"] = time.time() - t0
    json.dump(report, open(os.path.join(OUT, "blocks_check.json"), "w"), indent=1, default=str)
    print(json.dumps(summ, indent=1))
    for lay in ("T5", "path5"):
        print(lay, "common register_qubits:", report[f"w1a_common_{lay}_register_qubits"])
    print("elapsed", report["elapsed_s"])


if __name__ == "__main__":
    main()
