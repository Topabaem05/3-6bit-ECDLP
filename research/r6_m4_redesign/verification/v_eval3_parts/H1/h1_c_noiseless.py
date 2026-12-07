"""h1_c_noiseless.py -- V-eval3 / H1: noiseless exactness of ALL delivered files.

  path A: qasm/<ID>.qasm -> qiskit.qasm3.loads -> own walker -> own branch state-vector simulator (h1lib)
  path B: QASM3 re-parse round trip: qiskit.qasm3.dumps(loads(text)) -> loads -> own walker -> own simulator
  path C (comparison only): same ops -> r1_qasm_audit/dmsim.run_statevector_branches (shared infrastructure)
Reference: own Fejer ideal law of the key (targets / KATs) or the KF claimed law; KF also checked as a product law.
Structure checks, coverage (keys 1..10 / KAT {2,3}) and negative controls (mutated circuits must fail).
Campaign canary circuits CALA..CALD (extra): deterministic pattern cell.
Aggregated output only (no file-ID -> key mapping).
"""
import collections
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1lib as H  # noqa: E402


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def kf_claimed():
    Pm = np.zeros((16, 16))
    for v in range(16):
        Pm[0, v] = H.fejer(16, 1 / 32 - v / 16)
    return Pm


def main():
    t0 = time.time()
    from qiskit import qasm3
    sys.path.insert(0, "/Users/topamini/code/양자연구/research/r1_qasm_audit")
    import dmsim  # comparison only
    man = json.load(open(os.path.join(H.W8, "qasm", "manifest.json")))
    ideals = {d: H.ideal_law(d) for d in range(1, 11)}
    out = {}
    agg = collections.defaultdict(list)
    struct = collections.Counter()
    tkeys, kkeys = [], []
    sha_ok = 0
    kf = {}
    one_target_ops = None
    one_target_key = None
    for c in man["circuits"]:
        f = os.path.join(H.W8, "qasm", c["id"] + ".qasm")
        sha_ok += int(sha(f) == c["sha256"])
        opsA, info = H.load_qasm3(f)
        # path B: re-parse round trip
        txt2 = qasm3.dumps(qasm3.loads(info["text"]))
        tmp = os.path.join("/private/tmp/claude-501/s/460337186513/scratchpad", "rt_tmp.qasm")
        with open(tmp, "w") as fh:
            fh.write(txt2)
        opsB, infoB = H.load_qasm3(tmp)
        os.remove(tmp)
        pA = H.sim_noiseless(opsA)
        pB = H.sim_noiseless(opsB)
        pC = dmsim.run_statevector_branches(opsA)
        PA, PB, PC = (H.law_from_probs256(p) for p in (pA, pB, pC))
        # structure
        meas = [o for o in opsA if o[0] == "measure"]
        struct["files"] += 1
        struct["roundtrip_ops_identical"] += int(opsA == opsB)

        def flat(o):
            res = []
            for x in o:
                res += [x] if x[0] != "if" else [("if", x[1])] + list(x[2])
            return res
        fa, fb = flat(opsA), flat(opsB)
        same_struct = len(fa) == len(fb) and all(x[0] == y[0] and x[1] == y[1] and
                                                 (x[0] != "rz" or abs(x[2] - y[2]) < 1e-12) for x, y in zip(fa, fb))
        struct["roundtrip_structure_identical_angles_within_1e-12"] += int(same_struct)
        if same_struct:
            dmax = max([abs(x[2] - y[2]) for x, y in zip(fa, fb) if x[0] == "rz"] + [0.0])
            agg["roundtrip_max_angle_diff"].append(dmax)
        struct["eight_measurements_on_control"] += int(len(meas) == 8 and all(o[1] == H.CTRL for o in meas))
        struct["record_order_ca0_3_cb0_3"] += int([o[2] for o in meas] == [("ca", i) for i in range(4)] +
                                                  [("cb", i) for i in range(4)])
        ifs = [o for o in opsA if o[0] == "if"]
        struct["conditionals_only_on_control"] += int(all(oo[1] == H.CTRL for o in ifs for oo in o[2]))
        struct["native_gates_only"] += int(set(info["gates"]) <= {"rz", "sx", "x", "cz", "measure", "if_else"})
        struct["cz_on_T5_edges"] += int(all(tuple(sorted(o[1:])) in H.EDGES for o in opsA if o[0] == "cz"))
        struct["physical_qubits_subset_T5"] += int(info["phys_used"] <= set(H.PHYS))
        struct["cregs_ca4_cb4"] += int(info["cregs"] == [("ca", 4), ("cb", 4)])
        struct["loader_issues"] += len(info["bad"])
        if c["role"] == "kf":
            ref = kf_claimed()
            mx, tvp = H.product_dev(PA)
            kf = dict(tvd_A_vs_claimed=H.tvd(PA, ref), tvd_B_vs_claimed=H.tvd(PB, ref),
                      tvd_C_vs_claimed=H.tvd(PC, ref), product_max_abs_dev=mx, tvd_to_product_of_marginals=tvp,
                      mutual_information_nats=H.mutual_info(PA),
                      marginal_u_is_delta0=float(abs(PA.sum(1)[0] - 1.0)),
                      min_tvd_to_any_key_ideal=min(H.tvd(PA, ideals[d]) for d in ideals))
            continue
        tv = sorted((H.tvd(PA, ideals[d]), d) for d in ideals)
        d = tv[0][1]
        (tkeys if c["role"] == "target" else kkeys).append(d)
        agg[c["role"] + "_tvd_A"].append(tv[0][0])
        agg[c["role"] + "_tvd_B"].append(H.tvd(PB, ideals[d]))
        agg[c["role"] + "_tvd_C"].append(H.tvd(PC, ideals[d]))
        agg[c["role"] + "_A_vs_C"].append(H.tvd(PA, PC))
        agg[c["role"] + "_second_best"].append(tv[1][0])
        agg[c["role"] + "_cz"].append(info["gates"].get("cz", 0))
        if one_target_ops is None and c["role"] == "target":
            one_target_ops, one_target_key = opsA, d
    out["sha256_matches_manifest"] = sha_ok
    out["structure"] = dict(struct)
    out["targets_cover_1_to_10"] = sorted(tkeys) == list(range(1, 11))
    out["kat_keys"] = sorted(kkeys)
    out["tvd"] = {k_: dict(max=max(v), min=min(v)) for k_, v in agg.items() if not k_.endswith("_cz")}
    out["roundtrip_note"] = ("qiskit.qasm3.dumps rewrites angles close to pi fractions symbolically (e.g. pi/4); "
                             "max angle change over all files = %.2e rad" % max(agg["roundtrip_max_angle_diff"]))
    out["max_tvd_all_targets_kats_all_paths"] = max(max(v) for k_, v in agg.items()
                                                    if "_tvd_" in k_)
    out["cz_range_targets"] = [min(agg["target_cz"]), max(agg["target_cz"])]
    out["kf"] = kf

    # ---------------- negative controls on one target (key known in memory only)
    ops = one_target_ops
    d = one_target_key
    dinv = pow(d, -1, 11)

    def law(o):
        return H.law_from_probs256(H.sim_noiseless(o))

    def swap_regs(o):
        res = []
        for x in o:
            if x[0] == "measure":
                r, i = x[2]
                res.append(("measure", x[1], ("cb" if r == "ca" else "ca", i)))
            elif x[0] == "if":
                r, i = x[1]
                res.append(("if", ("cb" if r == "ca" else "ca", i), x[2]))
            else:
                res.append(x)
        return res
    neg = {}
    m = law(swap_regs(ops))
    neg["ca<->cb swap"] = dict(tvd_true_key=H.tvd(m, ideals[d]), tvd_inverse_key=H.tvd(m, ideals[dinv]))
    k = next(i for i, x in enumerate(ops) if x[0] == "if" and x[2][0][0] == "rz")
    neg["drop first phase correction"] = dict(tvd_true_key=H.tvd(law(ops[:k] + ops[k + 1:]), ideals[d]))
    k = next(i for i, x in enumerate(ops) if x[0] == "cz")
    neg["drop first CZ"] = dict(tvd_true_key=H.tvd(law(ops[:k] + ops[k + 1:]), ideals[d]))
    o2 = []
    for x in ops:
        if x[0] == "measure" and x[2] in (("ca", 0), ("ca", 1)):
            x = ("measure", x[1], ("ca", 1 - x[2][1]))
        elif x[0] == "if" and x[1] in (("ca", 0), ("ca", 1)):
            x = ("if", ("ca", 1 - x[1][1]), x[2])
        o2.append(x)
    neg["record bits ca0<->ca1"] = dict(tvd_true_key=H.tvd(law(o2), ideals[d]))
    k = next(i for i, x in enumerate(ops) if x[0] == "if" and x[2][0][0] == "x")
    neg["drop first conditional reset"] = dict(tvd_true_key=H.tvd(law(ops[:k] + ops[k + 1:]), ideals[d]))
    neg["closest other key ideal (min over files)"] = dict(tvd=min(min(agg["target_second_best"]),
                                                                   min(agg["kat_second_best"])))
    out["negative_controls"] = neg
    out["negative_controls_all_rejected"] = all(v.get("tvd_true_key", v.get("tvd", 1)) > 1e-3 for v in neg.values())

    # ---------------- campaign canary circuits (extra)
    cv4 = json.load(open(os.path.join(H.W11, "campaign_v4.json")))
    pats = cv4["calibration"]["patterns"]
    cal = {}
    for name, rel in cv4["calibration"]["circuits"].items():
        path = os.path.join(H.ROOT, rel)
        o, inf = H.load_qasm3(path)
        p = H.sim_noiseless(o)
        pat = pats[name]
        rec = sum(int(ch) << i for i, ch in enumerate(pat))  # pattern order ca[0..3], cb[0..3]
        cal[name] = dict(prob_pattern_cell=float(p[rec]), sha256_pin_ok=sha(path) == cv4["pins"].get(rel),
                         loader_issues=len(inf["bad"]))
    out["cal_circuits"] = cal
    out["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(HERE, "out", "h1_c_noiseless.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
