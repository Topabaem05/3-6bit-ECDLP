"""t0: validate the own simulator, parser and mini-compiler (no file-ID -> key mapping is written).

1. parse the 13 delivered QASM files (own text parser) and cross-check op counts with qiskit.qasm3.loads;
2. own noiseless law -> key of each file (in memory only); KF must be a product law;
3. own mini-compiler with (G, [k]G) must reproduce the delivered ops of the file whose noiseless key is k
   (count of exact matches, aggregated);
4. own K-median / K-good / K-layered laws vs the producer's laws_dmsim.npz (side-by-side, compared by array name in
   memory; only the max TVD is reported);
5. CAL laws (own simulator) and the noiseless pattern cells.
Writes out/t0_validate.json (aggregates) and out/laws_by_key.npz (laws indexed by KEY / role, no IDs).
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402

t_start = time.time()
OUT = os.path.join(H.HERE, "out")
camp = json.load(open(H.CAMPAIGN))
ids_t = [p["id"] for p in camp["jobs"][1]["pubs"] if p["role"] == "target"]
ids_k = [p["id"] for p in camp["jobs"][0]["pubs"] if p["role"] == "kat"]
id_kf = [p["id"] for p in camp["jobs"][0]["pubs"] if p["role"] == "kf"][0]
res = {}

# 1. parse + qiskit cross-check
from qiskit import qasm3  # noqa: E402

ops_by_id = {}
n_ops_agree = 0
for cid in ids_t + ids_k + [id_kf]:
    txt = open(os.path.join(H.QASM_DIR, cid + ".qasm")).read()
    ops = H.parse_qasm_text(txt)
    ops_by_id[cid] = ops
    qc = qasm3.loads(txt)
    cnt_q = {}

    def walk(circ):
        for ins in circ.data:
            nm = ins.operation.name
            if nm == "if_else":
                cnt_q["if"] = cnt_q.get("if", 0) + 1
                walk(ins.operation.blocks[0])
            else:
                cnt_q[nm] = cnt_q.get(nm, 0) + 1
    walk(qc)
    cnt_m = {}

    def walk2(lst):
        for o in lst:
            cnt_m[o[0]] = cnt_m.get(o[0], 0) + 1
            if o[0] == "if":
                walk2(o[2])
    walk2(ops)
    n_ops_agree += int(cnt_q == cnt_m)
res["parse"] = dict(files=13, op_counts_agree_with_qiskit_qasm3=n_ops_agree)

# 2. noiseless keys (memory only)
key_of = {}
tv_best = []
tv_second = []
for cid in ids_t + ids_k:
    P, _ = H.law_of_ops(ops_by_id[cid], "noiseless")
    tv = [H.tvd(P, H.ideal_law(k)) for k in range(1, 11)]
    o = np.argsort(tv)
    key_of[cid] = int(o[0]) + 1
    tv_best.append(tv[o[0]])
    tv_second.append(tv[o[1]])
Pkf0, _ = H.law_of_ops(ops_by_id[id_kf], "noiseless")
res["noiseless"] = dict(max_tvd_to_own_fejer=max(tv_best), min_tvd_to_second_key=min(tv_second),
                        target_keys_cover_1_to_10=sorted(key_of[c] for c in ids_t) == list(range(1, 11)),
                        kat_keys_sorted=sorted(key_of[c] for c in ids_k),
                        kf_tvd_to_product=H.tvd(Pkf0, H.product_law(Pkf0)),
                        kf_u_is_zero=float(Pkf0.reshape(16, 16)[0].sum()))

# 3. mini-compiler reproduces delivered ops
mc = H.MiniCompiler()


def ops_equal(a, b):
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x[0] != y[0]:
            return False
        if x[0] == "if":
            if x[1] != y[1] or not ops_equal(x[2], y[2]):
                return False
        elif x[0] == "rz":
            if x[1] != y[1] or abs(x[2] - y[2]) > 1e-12:
                return False
        elif x[1:] != y[1:]:
            return False
    return True


n_match = 0
placements = set()
for cid in ids_t + ids_k:
    k = key_of[cid]
    ops, info = mc.compile_GQ(H.G_PT, H.ec_mul(k, H.G_PT))
    placements.add(info["placement"])
    n_match += int(ops_equal(ops, ops_by_id[cid]))
res["mini_compiler"] = dict(lib_sha256=mc.lib_sha, lib_pinned=camp["pins"]["w8_hdirect/lib/lib_hdirect_T5_by_table.json"],
                            files_reproduced_exactly=n_match, of=12, placements=sorted(placements))

# 4. noisy laws vs producer (side by side)
settings = ["K-median", "K-good", "K-layered", "K-mcm5"]
prod = np.load(os.path.join(H.ROOT, "w8_hdirect", "out", "laws_dmsim.npz"))
laws_key = {s: np.zeros((10, 256)) for s in settings}
laws_kf = {}
cmp = {}
t0 = time.time()
for s in settings:
    mx = 0.0
    for cid in ids_t + ids_k + [id_kf]:
        P, dur = H.law_of_ops(ops_by_id[cid], s)
        name = f"{cid}|{s}"
        if name in prod.files:
            Q = np.asarray(prod[name], float).reshape(-1)
            mx = max(mx, H.tvd(P, Q / Q.sum()))
        if cid in ids_t:
            laws_key[s][key_of[cid] - 1] = P
        elif cid == id_kf:
            laws_kf[s] = P
            cmp.setdefault("kf_mutual_info", {})[s] = float(np.sum(P * np.log(np.maximum(P, 1e-300) /
                                                                                 np.maximum(H.product_law(P), 1e-300))))
    cmp[s] = mx
# KAT files have the same law as the target of the same key (same compile); check
kat_vs_target = 0.0
for cid in ids_k:
    P, _ = H.law_of_ops(ops_by_id[cid], "K-median")
    kat_vs_target = max(kat_vs_target, H.tvd(P, laws_key["K-median"][key_of[cid] - 1]))
res["noisy_laws"] = dict(max_tvd_own_vs_producer_laws_dmsim=cmp, kat_law_vs_same_key_target_tvd=kat_vs_target,
                         seconds_per_law=(time.time() - t0) / (len(settings) * 13))

# 5. CAL laws
cal = {}
for name, path in camp["calibration"]["circuits"].items():
    ops = H.load_qasm_ops(os.path.join(H.ROOT, path))
    cal[name] = {s: H.law_of_ops(ops, s)[0] for s in settings + ["noiseless"]}
res["cal"] = {n: dict(noiseless_modal=int(np.argmax(cal[n]["noiseless"])),
                      pattern_cell=H.pattern_cell(camp["calibration"]["patterns"][n]),
                      p_pattern_K_median=float(cal[n]["K-median"][H.pattern_cell(camp["calibration"]["patterns"][n])]),
                      p_runner_up_K_median=float(np.sort(cal[n]["K-median"])[-2]),
                      p_pattern_K_mcm5=float(cal[n]["K-mcm5"][H.pattern_cell(camp["calibration"]["patterns"][n])]))
            for n in cal}
calprod = np.load(os.path.join(H.ROOT, "w11_campaign_v4", "out", "cal_laws_x4.npz"))
mxc = 0.0
for n in cal:
    for s in settings:
        for nm in calprod.files:
            if n in nm and nm.endswith(s):
                Q = np.asarray(calprod[nm], float).reshape(-1)
                if Q.size == 256:
                    mxc = max(mxc, H.tvd(cal[n][s], Q / Q.sum()))
res["cal_vs_producer_max_tvd"] = mxc
res["cal_producer_names_sample"] = sorted(calprod.files)[:6]

save = {}
for s in settings:
    save[f"target_by_key|{s}"] = laws_key[s]
    save[f"kf|{s}"] = laws_kf[s]
    for n in cal:
        save[f"cal|{n}|{s}"] = cal[n][s]
np.savez_compressed(os.path.join(OUT, "laws_by_key.npz"), **save)
res["seconds"] = time.time() - t_start
json.dump(res, open(os.path.join(OUT, "t0_validate.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
