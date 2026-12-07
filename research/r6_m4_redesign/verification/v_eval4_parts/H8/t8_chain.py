"""t8_chain.py -- identity of the own vectorised emulation (h8pipe) with the PINNED file-level v4.1 chain, and the v4.1
tamper / operator faults that exist only at file level.

Chain per campaign (all pinned modules sha256-checked):
  own data (h8pipe.gen_cells, random key placement) -> fake SamplerPubResult (BitArray ca/cb, circuit metadata id)
  -> Job B: pub_order_v41.derive_order(seed) submission order -> operator_v41.reorder_to_registered
  -> export_shots(..., campaign_path, require_metadata_id=True)  [w10, pinned]
  -> analyst_v41.analyze_v41 in an empty directory holding only the allow-list files (+ campaign, shots)
  -> referee_v41.campaign_referee_v41 (KF-G recheck, PUB-order verification, public commitments)
Own side: h8pipe.evaluate on the same cells + own KF-G (loop implementation) + own PUB-order derivation.
A SIMULATION-ONLY derived registration (scratch) differs from the frozen one ONLY in job_b_pub_order.commitment_sha256
(= commitment of a fresh seed of this test); the frozen sealed seed is never read.  Synthetic sealed maps (random key
placement, unrelated to the real map) live in a scratch referee_sealed/ directory that is deleted at the end."""
import copy
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h8lib as L  # noqa: E402
import h8pipe as H  # noqa: E402

TAG = sys.argv[1] if len(sys.argv) > 1 else "main"
SCR = os.path.join(L.SCRATCH, f"chain_{TAG}")


def fake_results(cells_rows, ids):
    from qiskit.primitives.containers import BitArray, DataBin, SamplerPubResult
    out = []
    for x, cid in zip(cells_rows, ids):
        x = np.asarray(x, np.int64)
        A = BitArray(((x >> 4) & 15).astype(np.uint8)[:, None], 4)
        B = BitArray((x & 15).astype(np.uint8)[:, None], 4)
        out.append(SamplerPubResult(DataBin(ca=A, cb=B, shape=()), metadata={"circuit_metadata": {"id": cid}}))
    return out


class Chain:
    def __init__(self, c):
        self.c = c
        if os.path.exists(SCR):
            shutil.rmtree(SCR)
        for d in ("analyst", "referee_sealed", "operator", "public"):
            os.makedirs(os.path.join(SCR, d))
        os.chmod(os.path.join(SCR, "referee_sealed"), 0o700)
        self.EX = L.load_sut("w10_tools/operator/export_shots.py", "export_shots_sut_chain")
        po = c["job_b_pub_order"]
        self.PO = L.load_sut(po["module_file"], "pub_order_sut_chain", po["module_sha256"])
        self.OP = L.load_sut(po["operator_module_file"], "operator_sut_chain", po["operator_module_sha256"])
        self.regB = [p["id"] for j in c["jobs"] if j["name"] == "B" for p in j["pubs"]]
        self.regA = [p["id"] for j in c["jobs"] if j["name"] == "A" for p in j["pubs"]]
        # fresh seed + simulation-only derived registration (only the commitment differs)
        self.seed = self.PO.new_seed()
        com = self.PO.commitment(self.seed, self.regB)
        assert com == L.own_commitment(self.seed, self.regB)
        d = copy.deepcopy(c)
        d["job_b_pub_order"]["commitment_sha256"] = com
        d["status"] = "SIMULATION-ONLY derived test registration of verifier H8 (commitment of a fresh test seed)"
        self.reg_path = os.path.join(SCR, "analyst", "campaign_v4_1.json")
        with open(self.reg_path, "w") as fh:
            json.dump(d, fh, indent=1)
        self.reg_sha = L.sha256_file(self.reg_path)
        self.d = d
        # analyst allow-list files (byte copies, sha256 checked)
        al = L.loadj(os.path.join(L.R6, "w13_campaign_v4_1/analyst_allowlist_v4_1.json"))
        src = {"analyst.py": "w10_tools/analyst/analyst.py", "rule_s_v3.py": "w10_tools/analyst/rule_s_v3.py",
               "prereg_rule_s_v3.json": "w10_tools/analyst/prereg_rule_s_v3.json",
               "analyst_view.json": "w11_campaign_v4/analyst_view.json",
               "kfg_v41.py": "w13_campaign_v4_1/protocol/kfg_v41.py",
               "analyst_v41.py": "w13_campaign_v4_1/protocol/analyst_v41.py"}
        for m in al["fixed_members"]:
            dst = os.path.join(SCR, "analyst", m["file"])
            shutil.copyfile(os.path.join(L.R6, src[m["file"]]), dst)
            assert L.sha256_file(dst) == m["sha256"], m["file"]
        self.AV = L.load_sut(os.path.relpath(os.path.join(SCR, "analyst", "analyst_v41.py"), L.R6),
                             "analyst_v41_sut_chain", c["kf_g"]["wrapper_sha256"])
        self.RV = L.load_sut("w13_campaign_v4_1/protocol/referee_v41.py", "referee_v41_sut_chain")
        self.ctxR = self.RV.Ctx(self.reg_path, self.reg_sha, L.R6)
        self.n = 0

    def run(self, cells_by_job, target_keys, tamper=None, shots_fault=None, keep=False):
        """One campaign through the pinned chain.  Returns (referee result, info)."""
        self.n += 1
        wd = os.path.join(SCR, "analyst", f"run{self.n}")
        os.makedirs(wd)
        info = {}
        paths = {}
        # ---- Job A: registered order
        cellsA = [r["cells"][0] for r in cells_by_job["A"]]
        resA = fake_results(cellsA, self.regA)
        paths["A"] = os.path.join(wd, "shots_A.json")
        self.EX.export_shots(resA, self.regA, paths["A"], "A", campaign_path=self.reg_path, require_metadata_id=True)
        # ---- Job B: derived submission order, reorder by metadata id, export in registered order
        sub = self.PO.derive_order(self.seed, self.regB)
        info["own_order_equal"] = sub == L.own_derive_order(self.seed, self.regB)
        byid = {r["id"]: r["cells"][0] for r in cells_by_job["B"]}
        if tamper == "submitted_registered_order":
            sub = list(self.regB)
        if tamper == "submitted_two_swapped":
            sub = list(sub)
            sub[0], sub[1] = sub[1], sub[0]
        resB_sub = fake_results([byid[i] for i in sub], sub)
        returned = list(sub)
        resB_reg, ret_ids = self.OP.reorder_to_registered(resB_sub, sub, self.regB)
        paths["B"] = os.path.join(wd, "shots_B.json")
        self.EX.export_shots(resB_reg, self.regB, paths["B"], "B", campaign_path=self.reg_path,
                             require_metadata_id=True)
        rec = self.OP.submission_record("B", self.reg_sha, self.regB, sub, ret_ids, ibm_job_id="SIMULATED")
        if tamper == "returned_order_differs":
            rec = dict(rec, returned_metadata_ids=list(reversed(ret_ids)))
        if tamper == "record_missing":
            rec = None
        # ---- analyst (empty directory with allow-list files + campaign + shots)
        outd = os.path.join(wd, "out")
        os.makedirs(outd)
        an = self.AV.analyze_v41([paths["A"], paths["B"]], os.path.join(SCR, "analyst", "analyst_view.json"),
                                 self.reg_path, os.path.join(SCR, "analyst", "prereg_rule_s_v3.json"), outd,
                                 self.reg_sha)
        decodes = {j: an[j]["decode"] for j in an}
        kfgs = {j: an[j]["kfg"] for j in an}
        published = {j: dict(decode=decodes[j]["commitment_sha256"], kfg=kfgs[j]["commitment_sha256"]) for j in an}
        # ---- shot-file level faults after the analysis
        if shots_fault == "B_cell_changed":
            s = L.loadj(paths["B"])
            import base64
            import hashlib
            for r in s["pubs"]:
                if r["id"] == [p["id"] for p in self.d["jobs"][1]["pubs"] if p["role"] == "kf"][0]:
                    raw = bytearray(base64.b64decode(r["cells_b64"]))
                    raw[5] = (raw[5] + 1) % 256
                    r["cells_b64"] = base64.b64encode(bytes(raw)).decode()
                    r["cells_sha256"] = hashlib.sha256(bytes(raw)).hexdigest()
            with open(paths["B"], "w") as fh:
                json.dump(s, fh, indent=1)
        # ---- sealed map (synthetic, scratch referee_sealed) + order seal
        circ = {}
        for jn in ("A", "B"):
            for r in cells_by_job[jn]:
                if r["role"] in ("target", "kat"):
                    circ[r["id"]] = dict(role=r["role"], key=int(r["ident"]))
                elif r["role"] == "kf":
                    circ[r["id"]] = dict(role="kf", key=None)
        sealed = dict(circuits=circ, pub_order=dict(seed=self.seed, commitment_sha256=self.d["job_b_pub_order"]
                                                    ["commitment_sha256"]))
        sealed_order = sealed["pub_order"]
        if tamper == "seal_other_seed":
            sealed_order = dict(seed=self.PO.new_seed())
        if tamper == "seal_missing":
            sealed_order = {}
            sealed.pop("pub_order")
        sp = os.path.join(SCR, "referee_sealed", f"sealed_{self.n}.json")
        with open(sp, "w") as fh:
            json.dump(sealed, fh)
        os.chmod(sp, 0o600)
        # ---- tampering of KF-G files / public record
        if tamper == "published_missing":
            published = {}
        if tamper == "published_kfg_other":
            published["A"] = dict(published["A"], kfg="0" * 64)
        if tamper == "published_decode_other_B":
            published["B"] = dict(published["B"], decode="1" * 64)
        if tamper == "kfg_A_missing":
            kfgs.pop("A")
        if tamper == "kfg_B_missing":
            kfgs.pop("B")
        if tamper == "kfg_A_given_as_B":
            kfgs["B"] = kfgs["A"]
        if tamper in ("kfg_A_logE_lowered_recommitted", "kfg_A_alarm_erased_public_too"):
            k = copy.deepcopy(kfgs["A"])
            for cid in k["kf"]:
                k["kf"][cid]["log_E"] = -50.0
                k["kf"][cid]["alarm"] = False
            k["alarm"] = False
            k["reasons"] = []
            core = {kk: vv for kk, vv in k.items() if kk != "commitment_sha256"}
            k["commitment_sha256"] = self.AV.kfg_commitment(core)
            kfgs["A"] = k
            if tamper == "kfg_A_alarm_erased_public_too":
                published["A"] = dict(published["A"], kfg=k["commitment_sha256"])
        if tamper == "kfg_A_field_changed_not_recommitted":
            k = copy.deepcopy(kfgs["A"])
            k["alpha_KF"] = 0.5
            kfgs["A"] = k
        res = self.RV.campaign_referee_v41(self.ctxR, decodes, kfgs, sp, paths, rec,
                                          sealed_order if sealed_order else None, published)
        # own KF-G (loop implementation) on the exported cells vs referee recomputation
        info["kfg_own"] = {}
        for jn in ("A", "B"):
            kfrow = [r for r in cells_by_job[jn] if r["role"] == "kf"][0]
            info["kfg_own"][jn] = L.own_kfg_log_e(kfrow["cells"][0])
        info["kfg_pinned_file"] = {jn: list(v["kfg"]["kf"].values())[0].get("log_E") for jn, v in an.items()
                                   for _ in [0]}
        info["sealed_path"] = sp
        if keep:
            info.update(decodes=decodes, kfgs=kfgs, paths=paths, rec=rec, sealed_order=sealed_order,
                        published=published, wd=wd, sealed=sealed)
        else:
            shutil.rmtree(wd)
        return res, info


def own_outcome(o):
    if o["stop_v41"][0]:
        return "no-conclusion", "STOP"
    if not o["v41_validB"][0]:
        return "no-conclusion", "INVALID"
    if o["v41_false_reported"][0]:
        return "failure-false-certification", "VALID"
    if o["v41_success"][0]:
        return "success", "VALID"
    if o["v41_partial"][0]:
        return "partial", "VALID"
    return "no-conclusion", "VALID"


def main():
    t0 = time.time()
    ctx = H.Ctx()
    ch = Chain(ctx.c)
    rng = np.random.default_rng(L.seed_of(f"t8_chain_{TAG}"))
    cases = []
    # data cases: (name, setting, world family, where, record fault, rec scope, kf_fault, reps)
    tgt_only = lambda role, k, job, slot: role == "target"            # noqa: E731
    data_cases = [
        ("honest", "K-median", None, None, None, ("A", "B"), None, 12),
        ("honest", "K-layered", None, None, None, ("A", "B"), None, 6),
        ("honest", "K-median-x1.5", None, None, None, ("A", "B"), None, 6),
        ("honest", "K-median-x2", None, None, None, ("A", "B"), None, 4),
        ("transpose_all", "K-median", None, None, ("cellmap", H.REC_MAPS["transpose"]), ("A", "B"), None, 3),
        ("product_B", "K-median", None, None, ("product",), ("B",), None, 3),
        ("sort_B", "K-median", None, None, ("sort",), ("B",), None, 3),
        ("rev8_B", "K-median", None, None, ("cellmap", H.REC_MAPS["rev8"]), ("B",), None, 3),
        ("kf_only_copy_0.30", "K-median", None, None, None, ("A", "B"), ("cellmap", H.cmap(lambda u, v: (u, u))), 0),
        ("map2_8_0.45", "K-median", ("map", "map2_8", 0.45), None, None, ("A", "B"), None, 6),
        ("mul10_0.4725", "K-good", ("map", "mul10", 0.4725), None, None, ("A", "B"), None, 6),
        ("copy_0.20_all", "K-median", ("map", "copy", 0.20), None, None, ("A", "B"), None, 4),
        ("copy_0.20_targets_only", "K-median", ("map", "copy", 0.20), tgt_only, None, ("A", "B"), None, 4),
    ]
    for name, setting, fam, where, rf, scope, kff, reps in data_cases:
        for _ in range(reps):
            cases.append(dict(name=name, setting=setting, fam=fam, where=where, rf=rf, scope=scope, kff=None,
                              tamper=None, shots_fault=None))
    # KF-only dependence: 30 % of KF rows copied v <- u (via a law on KF only)
    for _ in range(4):
        cases.append(dict(name="kf_only_copy_0.30", setting="K-median", fam=("map", "copy", 0.30),
                          where=lambda role, k, job, slot: role == "kf", rf=None, scope=("A", "B"), kff=None,
                          tamper=None, shots_fault=None))
    tampers = ["published_missing", "published_kfg_other", "published_decode_other_B", "kfg_A_missing",
               "kfg_B_missing", "kfg_A_given_as_B", "kfg_A_field_changed_not_recommitted", "record_missing",
               "submitted_registered_order", "submitted_two_swapped", "returned_order_differs", "seal_other_seed",
               "seal_missing"]
    for t in tampers:
        for _ in range(2):
            cases.append(dict(name=f"tamper:{t}", setting="K-median", fam=None, where=None, rf=None, scope=("A", "B"),
                              kff=None, tamper=t, shots_fault=None))
    for t in ("kfg_A_logE_lowered_recommitted", "kfg_A_alarm_erased_public_too"):
        for _ in range(2):
            cases.append(dict(name=f"tamper:{t}", setting="K-median", fam=("map", "copy", 0.30),
                              where=lambda role, k, job, slot: role == "kf", rf=None, scope=("A", "B"), kff=None,
                              tamper=t, shots_fault=None))
    for _ in range(2):
        cases.append(dict(name="shots_B_cell_changed_after_analysis", setting="K-median", fam=None, where=None, rf=None,
                          scope=("A", "B"), kff=None, tamper=None, shots_fault="B_cell_changed"))
    if TAG.startswith("mix"):
        pool = [dc for dc in data_cases if dc[7] > 0]
        settings = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2"]
        cases = []
        recs = [None, ("cellmap", H.REC_MAPS["transpose"]), ("cellmap", H.REC_MAPS["rev8"]), ("product",), ("sort",),
                ("cb_shift",), ("cellmap", H.REC_MAPS["msb_first"]), ("cellmap", H.REC_MAPS["rot_p1"])]
        fams = [None, ("map", "copy", 0.10), ("map", "copy", 0.20), ("map", "mirror", 0.15), ("map", "map2_8", 0.45),
                ("map", "mul10", 0.4725), ("carry", 0.30), ("cellmap", "vneg", 0.62), ("cellmap", "u5", 0.8)]
        wheres = [None, lambda role, k, job, slot: role == "target", lambda role, k, job, slot: role == "kf",
                  lambda role, k, job, slot: job == "B", lambda role, k, job, slot: role == "target" and k not in (2, 3)]
        for i in range(int(TAG[3:] or 300)):
            fam = fams[rng.integers(len(fams))]
            cases.append(dict(name="mix", setting=settings[rng.integers(len(settings))], fam=fam,
                              where=wheres[rng.integers(len(wheres))] if fam is not None else None,
                              rf=recs[rng.integers(len(recs))] if rng.random() < 0.4 else None,
                              scope=[("A", "B"), ("B",), ("A",)][rng.integers(3)], kff=None,
                              tamper=(tampers[rng.integers(len(tampers))] if rng.random() < 0.1 else None),
                              shots_fault=None))
    rows = []
    mism = []
    for cs in cases:
        tk = rng.permutation(np.arange(1, 11))
        w = H.World(ctx, cs["setting"], cs["fam"], cs["where"])
        cells, _ = H.gen_cells(ctx, w, 1, rng, cs["rf"], cs["scope"], "registered", None, ("A", "B"), tk)
        o = H.evaluate(ctx, cells, 1)
        own_out, own_stage = own_outcome(o)
        res, info = ch.run(cells, tk, cs["tamper"], cs["shots_fault"])
        tr = res["trail"]
        ref_stage = ("STOP" if tr[0]["action"] != "RUN_B" else
                     ("INVALID" if tr[-1].get("validity") == "INVALID" else "VALID"))
        # own expectation for file-level tampers: every tamper must block (A tampers -> STOP, B tampers -> INVALID)
        expect_block = cs["tamper"] is not None or cs["shots_fault"] is not None
        if expect_block:
            agree = res["outcome"] == "no-conclusion" and res.get("n_false_reported", 0) == 0 and \
                (ref_stage in ("STOP", "INVALID"))
        else:
            agree = (res["outcome"] == own_out) and (ref_stage == own_stage) and \
                (res.get("n_false_reported", 0) == int(o["v41_false_reported"][0]) * res.get("n_false_raw", 0))
            if ref_stage == "VALID":
                agree = agree and res["n_certified_correct"] == int(o["raw_correct"][0]) and \
                    res["n_false_raw"] == int(o["raw_false"][0])
        # KF-G: own loop vs pinned file vs referee recomputation
        dA = abs(info["kfg_own"]["A"] - float(o["A_kfg_logE"][0]))
        dB = abs(info["kfg_own"]["B"] - float(o["B_kfg_logE"][0]))
        row = dict(name=cs["name"], setting=cs["setting"], ref_outcome=res["outcome"], ref_stage=ref_stage,
                   own_outcome=own_out, own_stage=own_stage, agree=bool(agree),
                   ref_reasons=(tr[-1].get("reasons") if tr else None), n_false_reported=res.get("n_false_reported", 0),
                   kfg_own_vs_vectorised_max=max(dA, dB), order_derivation_equal=info["own_order_equal"],
                   kfgA_logE=float(o["A_kfg_logE"][0]), kfgB_logE=float(o["B_kfg_logE"][0]))
        rows.append(row)
        if not agree:
            mism.append(row)
        os.remove(info["sealed_path"])
    # aggregate (no IDs)
    agg = {}
    for r in rows:
        a = agg.setdefault(r["name"], dict(n=0, agree=0, outcomes={}, stages={}, reasons={}, n_false_reported=0))
        a["n"] += 1
        a["agree"] += r["agree"]
        a["outcomes"][r["ref_outcome"]] = a["outcomes"].get(r["ref_outcome"], 0) + 1
        a["stages"][r["ref_stage"]] = a["stages"].get(r["ref_stage"], 0) + 1
        a["n_false_reported"] += r["n_false_reported"]
        for x in (r["ref_reasons"] or []):
            a["reasons"][x] = a["reasons"].get(x, 0) + 1
    out = dict(registration_sha256=ctx.sha, derived_test_registration_sha256=ch.reg_sha, n_campaigns=len(rows),
               n_agree=sum(r["agree"] for r in rows), mismatches=mism, by_case=agg,
               kfg_own_loop_vs_pinned_vectorised_max_abs=max(r["kfg_own_vs_vectorised_max"] for r in rows),
               order_derivation_own_equal_pinned=all(r["order_derivation_equal"] for r in rows),
               seconds=time.time() - t0)
    shutil.rmtree(SCR)
    out["scratch_removed"] = not os.path.exists(SCR)
    L.dumpj(out, os.path.join(L.OUT, f"t8_chain_{TAG}.json"))
    print(json.dumps({k: v for k, v in out.items() if k != "by_case"}, indent=1, default=str)[:3000])
    for k, v in agg.items():
        print(k, v)


if __name__ == "__main__":
    main()
