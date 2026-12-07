"""t7: the pinned producer tool chain (export_shots -> analyst.analyze -> referee.campaign_referee, all systems under
test) on the SAME per-shot data as the own pipeline, with injected pipeline errors.  Synthetic IDs in a temporary
campaign copy (pins of analyst view adjusted), synthetic sealed map held in memory; temporary files deleted.
For every trial: own outcome (own rule S, guard, canary, referee) vs producer outcome; counts of disagreements.
Usage: python -I t7_chain.py SCENARIO TRIALS SEED.  Writes out/t7_chain_<SCENARIO>.json."""
import importlib.util
import json
import os
import secrets
import shutil
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402
import t6_pipeline as T6  # noqa: E402

from qiskit.primitives.containers import BitArray, DataBin, SamplerPubResult, PrimitiveResult  # noqa: E402


def load_mod(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


EX = load_mod(os.path.join(H.ROOT, "w10_tools", "operator", "export_shots.py"), "ex_p")
AN = load_mod(os.path.join(H.ROOT, "w10_tools", "analyst", "analyst.py"), "an_p")
RF = load_mod(os.path.join(H.ROOT, "w10_tools", "referee", "referee.py"), "rf_p")
RV = load_mod(os.path.join(H.ROOT, "w11_campaign_v4", "referee_v4.py"), "rv_p")      # rev 1 wrapper (strict replica)
camp = T6.CAMP


def outcome_class(o):
    """producer campaign outcome -> own class names"""
    return o


def main():
    scn, T, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    rng = np.random.default_rng([seed, 77])
    SCR = "/private/tmp/claude-501/s/460337186513/scratchpad"
    TMP = tempfile.mkdtemp(prefix="h8_t7_", dir=SCR)
    t0 = time.time()
    # synthetic campaign copy
    syn = json.loads(json.dumps(camp))
    idm = {}
    for j in syn["jobs"]:
        for p in j["pubs"]:
            if p["role"] == "cal":
                continue
            if p["id"] not in idm:
                idm[p["id"]] = "Y" + secrets.token_hex(3).upper()
            p["id"] = idm[p["id"]]
    view = json.load(open(os.path.join(H.ROOT, "w11_campaign_v4", "analyst_view.json")))
    view["target_ids"] = [idm[c] for c in view["target_ids"]]
    view["kat_ids"] = [idm[c] for c in view["kat_ids"]]
    view["kf_id"] = idm[view["kf_id"]]
    vpath = os.path.join(TMP, "view.json")
    json.dump(view, open(vpath, "w"))
    syn["analyst"]["analyst_view_sha256"] = H.sha256_file(vpath)
    cpath = os.path.join(TMP, "camp.json")
    json.dump(syn, open(cpath, "w"))
    A = syn["jobs"][0]["pubs"]
    B = syn["jobs"][1]["pubs"]
    errors = [("E0 normal", {}), ("E2 transposed", dict(rec=H.SIG_TRANSPOSE)), ("E4 string reversed", dict(rec=H.SIG_STRING_REV)),
              ("E5 product", dict(rec="product")), ("E7 sorted", dict(rec="sort")), ("cb shift", dict(rec="shift")),
              ("E1 swap data-only", dict(circuit="swap")), ("E6 bsign data-only", dict(circuit="bsign")),
              ("E1 swap in Job B only, data-only (audit missed)", dict(circuit="swap", circ_jobs="B")),
              ("E2 in B only", dict(rec=H.SIG_TRANSPOSE, rec_jobs="B")),
              ("equal-bit permutation (CALA/CALB-invisible)", dict(rec=(0, 1, 2, 4, 3, 5, 6, 7))),
              ("KAT PUB truncated in Job A (cut job)", dict(trunc=("A", "kat"))),
              ("target PUB truncated in Job B (cut job)", dict(trunc=("B", "target")))]
    if T6.EL is not None:
        errors.append(("single target (key 3) stage b1 constant [7]Q instead of [4]Q, data-only (no audit)",
                       dict(circuit="stage|5|7", single=3)))
    out = dict(scenario=scn, trials_per_error=T, rows=[])
    for name, spec in errors:
        dis = dis1 = 0
        hist_p1 = {}
        hist_o1 = {}
        fc_p1 = 0
        hist_p = {}
        hist_o = {}
        fc_p = 0
        for t in range(T):
            keys = rng.permutation(10) + 1
            sealed = {"circuits": {}}
            ti = [p["id"] for p in B if p["role"] == "target"]
            for c, k in zip(ti, keys):
                sealed["circuits"][c] = dict(role="target", key=int(k))
            ki = [p["id"] for p in A if p["role"] == "kat"]
            kk = rng.permutation([2, 3])
            for c, k in zip(ki, kk):
                sealed["circuits"][c] = dict(role="kat", key=int(k))
            sealed["circuits"][[p["id"] for p in A if p["role"] == "kf"][0]] = dict(role="kf", key=None)
            single = None
            if spec.get("single"):
                single = int(spec["single"])
            L = T6.Laws(scn, circuit_error=spec.get("circuit"), single=single, circ_jobs=spec.get("circ_jobs", "AB"),
                        audit=False)
            rec = spec.get("rec")
            rj = spec.get("rec_jobs", "AB")

            def law_of(p, jname):
                if p["role"] == "cal":
                    return L.cal[p["id"]]
                if p["role"] == "kf":
                    return L.kf
                k = sealed["circuits"][p["id"]]["key"]
                return L.kat(k, jname) if p["role"] == "kat" else L.target(k, jname)

            def make_job(pubs, jname):
                rows = {}
                cut_done = False
                for p in pubs:
                    r = T6.sample(law_of(p, jname), 1, int(p["shots"]), rng)
                    if jname in rj:
                        r = T6.transform(r, rec, rng)
                    rows[p["id"]] = r[0]
                    tr = spec.get("trunc")
                    if tr and tr[0] == jname and tr[1] == p["role"] and not cut_done:
                        rows[p["id"]] = r[0][: int(p["shots"]) // 2]
                        cut_done = True
                prs = []
                for p in pubs:
                    x = rows[p["id"]]
                    prs.append(SamplerPubResult(DataBin(ca=BitArray((x >> 4).astype(np.uint8)[:, None], 4),
                                                        cb=BitArray((x & 15).astype(np.uint8)[:, None], 4)),
                                                metadata={"circuit_metadata": {"id": p["id"]}}))
                path = os.path.join(TMP, f"shots_{jname}.json")
                EX.export_shots(PrimitiveResult(prs, metadata={}), [p["id"] for p in pubs], path, jname,
                                campaign_path=cpath, require_metadata_id=True)
                return rows, path

            rowsA, pA = make_job(A, "A")
            decA = AN.analyze([pA], vpath, cpath, H.PREREG, os.path.join(TMP, "dec"))["A"]
            # own Job A decision on the same rows
            ok_can = all(bool(H.canary_ok_rows(rowsA[c][None, :], camp["calibration"]["patterns"][c])[0])
                         for c in camp["calibration"]["patterns"])
            guard = any(bool(H.order_guard_rows(rowsA[p["id"]][None, :])[0]) for p in A)
            verd = []
            kfal = False
            for p in A:
                if p["role"] == "kat":
                    a = T6.analyze(rowsA[p["id"]][None, :])
                    verd.append(H.kat_verdict(int(a["cert"][0]), sealed["circuits"][p["id"]]["key"]))
                if p["role"] == "kf":
                    a = T6.analyze(rowsA[p["id"]][None, :])
                    kfal = bool(a["cert_before"][0] != 0 or a["indep"][0] or a["guard"][0])
            alarm = (not ok_can) or guard or kfal or any(v in ("SWAP_ALARM", "PIPELINE_ERROR") for v in verd)
            alarm = alarm or any(len(rowsA[p["id"]]) != int(p["shots"]) for p in A)        # rule [0] incomplete job
            own_runB = (not alarm) and all(v == "PASS" for v in verd)
            decs = {"A": decA}
            shots = {"A": pA}
            if own_runB or RF.gate_decision(decA, RF.referee_kat(decA, sealed, syn), syn,
                                            RF.referee_canary(pA, syn))["action"] == "RUN_B":
                rowsB, pB = make_job(B, "B")
                decs["B"] = AN.analyze([pB], vpath, cpath, H.PREREG, os.path.join(TMP, "dec"))["B"]
                shots["B"] = pB
            prod = RF.campaign_referee(decs, sealed, syn, shot_files=shots)
            prod1 = RV.campaign_referee(decs, sealed, syn, shot_files=shots)
            # own outcome
            if alarm:
                own = "no-conclusion"
            elif not own_runB:
                own = "no-conclusion"
            else:
                bad = not all(bool(H.canary_ok_rows(rowsB[c][None, :], camp["calibration"]["patterns"][c])[0])
                              for c in camp["calibration"]["patterns"])
                bad = bad or any(len(rowsB[p["id"]]) != int(p["shots"]) for p in B)       # validity rule [0]
                n_ok = n_bad = 0
                repl_nc = False
                for p in B:
                    a = T6.analyze(rowsB[p["id"]][None, :])
                    if p["role"] == "cal":
                        bad |= bool(H.order_guard_rows(rowsB[p["id"]][None, :])[0])
                        continue
                    if p["role"] == "kat":
                        v = H.kat_verdict(int(a["cert"][0]), sealed["circuits"][p["id"]]["key"])
                        bad |= v in ("SWAP_ALARM", "PIPELINE_ERROR") or bool(a["guard"][0])
                        repl_nc |= v == "NOT_CERTIFIED"
                    elif p["role"] == "kf":
                        bad |= bool(a["cert_before"][0] != 0 or a["indep"][0] or a["guard"][0])
                    else:
                        k = sealed["circuits"][p["id"]]["key"]
                        c = int(a["cert"][0])
                        n_ok += int(c == k)
                        n_bad += int(c != 0 and c != k)
                own1 = None
                if (not bad) and repl_nc:
                    own1 = "no-conclusion"
                if bad:
                    own = "no-conclusion"
                elif n_bad:
                    own = "failure-false-certification"
                elif n_ok == 10:
                    own = "success"
                elif n_ok:
                    own = "partial"
                else:
                    own = "no-conclusion"
            if alarm or not own_runB:
                own1 = own
            elif own1 is None:
                own1 = own
            hist_p1[prod1["outcome"]] = hist_p1.get(prod1["outcome"], 0) + 1
            hist_o1[own1] = hist_o1.get(own1, 0) + 1
            dis1 += int(prod1["outcome"] != own1)
            fc_p1 += int(prod1["outcome"] == "failure-false-certification")
            hist_p[prod["outcome"]] = hist_p.get(prod["outcome"], 0) + 1
            hist_o[own] = hist_o.get(own, 0) + 1
            dis += int(prod["outcome"] != own)
            fc_p += int(prod["outcome"] == "failure-false-certification")
        out["rows"].append(dict(error=name, trials=T,
                                rev0=dict(disagreements=dis, producer=hist_p, own=hist_o, producer_false_cert=fc_p),
                                rev1=dict(disagreements=dis1, producer=hist_p1, own=hist_o1, producer_false_cert=fc_p1)))
        print(name, "rev0", hist_p, hist_o, dis, "| rev1", hist_p1, hist_o1, dis1, round(time.time() - t0, 1), flush=True)
    shutil.rmtree(TMP)
    out["temporary_files_deleted"] = not os.path.exists(TMP)
    out["seconds"] = time.time() - t0
    json.dump(out, open(os.path.join(H.HERE, "out", f"t7_chain_{scn}.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
