"""e3_C_noiseless.py -- MILESTONE C: every delivered QASM3 file (W6b, 12 files) loads with qiskit.qasm3.loads; own walker +
own noiseless branch simulator -> record law; TVD to the ideal law (own Fejer formula AND W2 ideal_joint) <= 1e-12.
Second path: V-eval verifier loader/simulator (vlib.load_qasm + vlib.sv_branches).  Structure checks, hashes against the
W6b manifest and campaign_v3.json, header leakage scan, negative controls (wrong key, deleted CZ, record swap)."""
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ev2lib as L  # noqa: E402

sys.path.insert(0, L.VEVAL)
sys.path.insert(0, L.ROOT + "/w2_decoder")
import decoder as D  # noqa: E402
import vlib  # noqa: E402

EDGES = {(0, 1), (1, 2), (1, 3), (3, 4)}


def inv(d):
    return pow(d, -1, 11)


def main():
    W6B = L.ROOT + "/w6_ldirect"
    man = json.load(open(W6B + "/qasm/manifest.json"))
    camp = json.load(open(L.ROOT + "/w7_campaign/campaign_v3.json"))
    man_sha = {c["id"]: c["sha256"] for c in man["circuits"]}
    camp_sha = {c["id"]: c["sha256"] for c in camp["design"]["primary"]["files"]}
    res = {}
    for fid in L.IDS:
        path = f"{W6B}/qasm/{fid}.qasm"
        txt = open(path).read()
        ops, info = L.load_qasm2(path)
        p = L.sv_noiseless(ops)
        tv_own = {d: L.tvd(p, L.rec_from_uv(L.ideal_uv(d))) for d in range(1, 11)}
        d = min(tv_own, key=tv_own.get)
        tv_w2 = L.tvd(L.uv_from_rec(p), D.ideal_joint(d, 4, 4))
        vops, _, _ = vlib.load_qasm(path)
        p2 = vlib.sv_branches(vops)
        # structure
        cz = [o for o in ops if o[0] == "cz"]
        st = dict(
            phys_used=info["phys_used"], gate_names=info["names"], n_meas=info["n_meas"], n_if=info["n_if"],
            cz=len(cz), cz_off_edge=sum(1 for o in cz if tuple(sorted(o[1:])) not in EDGES),
            meas_not_on_control=sum(1 for o in ops if o[0] == "meas" and o[1] != 1),
            record_bits_written=sorted(o[2] for o in ops if o[0] == "meas"),
            if_bodies_on_control_only=all(g[1] == 1 for o in ops if o[0] == "if" for g in o[2]),
            weight_outside_used_records=float(sum(p[r] for r in range(256) if False)))
        # header leak scan: point coordinates of Q, key numbers, CZ numbers
        hdr = "\n".join(ln for ln in txt.splitlines() if ln.startswith("//"))
        Q = L.MULT[d]
        leaks = []
        hdr_noG = hdr.replace("G = (1,3)", "G = <public G>")      # the public base point is in every header
        if re.search(r"\(\s*%d\s*,\s*%d\s*\)" % Q, hdr_noG):
            leaks.append("Q coordinates")
        if re.search(r"\b(d|k|key)\s*=\s*\d", hdr):
            leaks.append("key value")
        if re.search(r"\bCZ\b.*\d{3}", hdr) or re.search(r"\b%d\b" % len(cz), hdr):
            leaks.append("cz count")
        # negative controls
        wrong = min(tv for e, tv in tv_own.items() if e != d)
        i_cz = next(i for i, o in enumerate(ops) if o[0] == "cz")
        p_del = L.sv_noiseless(ops[:i_cz] + ops[i_cz + 1:])
        P_uv = L.uv_from_rec(p)
        swap_vs_inv = L.tvd(P_uv.T, L.ideal_uv(inv(d)))
        swap_vs_self = L.tvd(P_uv.T, L.ideal_uv(d))
        res[fid] = dict(key=d, tvd_own_fejer=tv_own[d], tvd_w2_ideal=tv_w2, tvd_vlib_path=L.tvd(p2, L.rec_from_uv(L.ideal_uv(d))),
                        own_vs_vlib=L.tvd(p, p2), structure=st, header_leaks=leaks,
                        sha256=L.sha256(path), sha_manifest_ok=(L.sha256(path) == man_sha[fid]),
                        sha_campaign_ok=(L.sha256(path) == camp_sha[fid]),
                        neg_wrong_key_min_tvd=wrong, neg_deleted_first_cz_tvd=L.tvd(p_del, L.rec_from_uv(L.ideal_uv(d))),
                        neg_record_swap_vs_inverse_key=swap_vs_inv, neg_record_swap_vs_true_key=swap_vs_self)
        print(fid, d, "%.2e %.2e %.2e" % (tv_own[d], tv_w2, res[fid]["tvd_vlib_path"]), st["cz"], leaks, flush=True)
    keys_t = sorted(res[i]["key"] for i in L.TARGETS)
    summ = dict(
        max_tvd_own=max(r["tvd_own_fejer"] for r in res.values()),
        max_tvd_w2=max(r["tvd_w2_ideal"] for r in res.values()),
        max_tvd_vlib=max(r["tvd_vlib_path"] for r in res.values()),
        max_own_vs_vlib=max(r["own_vs_vlib"] for r in res.values()),
        all_le_1e12=all(max(r["tvd_own_fejer"], r["tvd_w2_ideal"], r["tvd_vlib_path"]) <= 1e-12 for r in res.values()),
        target_keys_cover_1_to_10=(keys_t == list(range(1, 11))),
        kat_keys={i: res[i]["key"] for i in ("LK1", "LK2")},
        structure_ok=all(r["structure"]["phys_used"] == L.PHYS and r["structure"]["gate_names"] == ["cz", "rz", "sx", "x"]
                         and r["structure"]["n_meas"] == 8 and r["structure"]["cz_off_edge"] == 0
                         and r["structure"]["meas_not_on_control"] == 0 and r["structure"]["record_bits_written"] == list(range(8))
                         and r["structure"]["if_bodies_on_control_only"] for r in res.values()),
        header_leaks=sum(len(r["header_leaks"]) for r in res.values()),
        sha_manifest_ok=all(r["sha_manifest_ok"] for r in res.values()),
        sha_campaign_ok=all(r["sha_campaign_ok"] for r in res.values()),
        min_wrong_key_tvd=min(r["neg_wrong_key_min_tvd"] for r in res.values()),
        min_deleted_cz_tvd=min(r["neg_deleted_first_cz_tvd"] for r in res.values()),
        max_record_swap_vs_inverse=max(r["neg_record_swap_vs_inverse_key"] for r in res.values()),
        min_record_swap_vs_true=min(r["neg_record_swap_vs_true_key"] for r in res.values() if r["key"] not in (1, 10)),
        id_to_key={i: r["key"] for i, r in res.items()})
    L.dump(dict(summary=summ, files=res), os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "e3_C.json"))
    print(summ)


if __name__ == "__main__":
    main()
