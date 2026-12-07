"""s2c_chain_errors.py -- identity of w11sim with the PINNED tool chain on ERROR paths (complements s2b; task items 2/5).

Simulation only.  s2b compared honest campaigns (success / partial / gate STOP).  The pipeline-error results (s5) also
rely on w11sim's handling of canary STOP, SWAP_ALARM, Job B invalidation and FALSE certification.  Here the same per-shot
records (with the error injected by s5's hooks) go through export_shots -> analyze (isolated allow-list directory) ->
referee, and every decision is compared with w11sim's.  Cases (K-median):
  E2 transposition in A and B (canary + SWAP_ALARM STOP), E5+E7 in B only (Job B invalid),
  E6 sign error (PIPELINE_ERROR STOP), one-stage-wrong single-target circuit with the largest count-level false-cert
  rate (FALSE_CERTIFICATION without the audit), an invisible-to-CALA/CALB record permutation (CALC/CALD STOP), and
  (K-layered) a G<->Q swap in Job B only (strict replica rule of revision 1 -> Job B invalid).
Mismatch counts only (no IDs, no keys).  Output: out/s2c_chain_errors.json
Run: OMP_NUM_THREADS=1 TMPDIR=<scratch> /Users/topamini/code/양자연구/.venv/bin/python -I s2c_chain_errors.py [T]
"""
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w11lib as L  # noqa: E402
import w11sim as WS  # noqa: E402
import s2b_chain_check as B2  # noqa: E402
import s5_pipeline_errors as P5  # noqa: E402


def pick_stage_case(rs, setting="K-median"):
    s0b = L.loadj(os.path.join(L.OUT, "s0b_stage_errors.json"))
    z = np.load(os.path.join(L.OUT, "stage_error_laws.npz"))
    S, _ = L.rule()
    best, bp = None, -1.0
    for e in s0b["per_error"]:
        lim = e[setting]["limit_key_by_true_key_in_key_order"]
        for d in range(1, 11):
            if lim[d - 1] != d:
                P = np.asarray(z[f"s{e['stage']}|m{e['m']}|d{d}|{setting}"], float)
                rng = np.random.default_rng(L.seed_of(f"s2c|pick|{e['stage']}|{e['m']}|{d}"))
                full, d0, d1 = S.sample_split(P, 8192, 200, rng, rs.split_num, rs.split_den)
                r = rs.decide_batch(full, d0, d1, return_pairs=False)
                p = float(((r["cert_key"] != 0) & (r["cert_key"] != d)).mean())
                if p > bp:
                    best, bp = dict(kind="stage_single", stage=e["stage"], m=e["m"], d=d), p
    return best, bp


def main():
    T = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    t0 = time.time()
    c, csha = WS.load_campaign()
    laws = WS.Laws("x1")
    S, rs = L.rule()
    P5.ctx()                                                   # loads stage / swap laws for the hooks
    W10L = L.load_mod(os.path.join(L.W10, "w10lib.py"), "w10lib_x4c")
    EX = L.load_mod(os.path.join(L.W10, "operator", "export_shots.py"), "export_shots_x4c")
    RF = L.load_mod(os.path.join(L.W10, "referee", "referee.py"), "referee_x4c")
    sealed = os.path.join(L.W8, "referee_sealed", "sealed_manifest.json")
    RV4 = L.load_mod(os.path.join(HERE, "referee_v4.py"), "referee_v4_x4c")
    iso = B2.isolated_dir(c)
    AN = L.load_mod(os.path.join(iso, "analyst.py"), "analyst_isolated_x4c")
    cpath = os.path.join(iso, "campaign_v4.json")
    J = WS.jobs_of(c)
    stage_case, stage_p = pick_stage_case(rs)
    inv_ab = P5.perm_exact()[1]
    cases = [dict(kind="E2_transpose_ca_cb", jobs=["A", "B"]), dict(kind="E5+E7_separate_and_grouped", jobs=["B"]),
             dict(kind="E6_b_phase_sign_error", jobs=["A", "B"]), stage_case,
             dict(kind="perm", sigma=list(inv_ab[0]), jobs=["A", "B"]),
             dict(kind="E1_compile_GQ_swap", jobs=["B"], setting="K-layered", T=300)]
    work = tempfile.mkdtemp(prefix="x4_chainerr_", dir=os.environ.get("TMPDIR", "/tmp"))
    res_cases = []
    for spec in cases:
        lf, cf = P5.make_hooks(spec, laws)
        st = spec.get("setting", "K-median")
        T0, T = T, spec.get("T", T)
        b = WS.run_batch(c, laws, st, T, f"s2c|{csha[:16]}|{spec['kind']}|{st}", rs, law_fn=lf, cell_fn=cf,
                         keep_cells=True)
        bpos = {int(t): i for i, t in enumerate(b["b_idx"])}
        mism = dict(gate_action=0, outcome=0, n_ok=0, n_false=0, invalid=0)
        outc = {}
        for t in range(T):
            decodes, shots = {}, {}
            for jn in ("A", "B"):
                if jn == "B" and t not in bpos:
                    break
                src = b["cellsA"] if jn == "A" else b["cellsB"]
                row = t if jn == "A" else bpos[t]
                prs = [W10L.pub_result(np.asarray(src[p["id"]][row], np.int64) >> 4,
                                       np.asarray(src[p["id"]][row], np.int64) & 15, p["id"]) for p in J[jn]["pubs"]]
                sp = os.path.join(work, f"shots_{jn}.json")
                ex = EX.export_shots(prs, [p["id"] for p in J[jn]["pubs"]], sp, jn, campaign_path=cpath,
                                     require_metadata_id=True)
                shots[jn] = ex
                dec = AN.analyze([sp], os.path.join(iso, "analyst_view.json"), cpath,
                                 os.path.join(iso, "prereg_rule_s_v3.json"), os.path.join(work, "dec"),
                                 expected_campaign_sha256=csha)[jn]
                decodes[jn] = dec
                if jn == "A":
                    g = RF.gate_decision(dec, RF.referee_kat(dec, sealed, c), c, RF.referee_canary(ex, c))
                    mism["gate_action"] += int((g["action"] == "RUN_B") != bool(b["run_b"][t]))
            r = RV4.campaign_referee(decodes, sealed, c, shot_files=shots)
            outc[r["outcome"]] = outc.get(r["outcome"], 0) + 1
            mism["outcome"] += int(r["outcome"] != b["outcome"][t])
            mism["n_ok"] += int(int(r.get("n_certified_correct", 0)) != int(b["n_ok"][t]))
            mism["n_false"] += int(int(r.get("n_false_raw", 0)) != int(b["n_false_raw"][t]))
            if t in bpos:
                mism["invalid"] += int((r["trail"][-1].get("validity") == "INVALID") != bool(b["invalid"][t]))
        res_cases.append(dict(case={k: v for k, v in spec.items() if k != "d"}, trials=T, referee_outcomes=outc,
                              b_runs_with_replica_not_certified=(int(b["jobB"]["replica_not_cert"].sum())
                                                                 if b["jobB"] is not None else 0),
                              mismatches=mism))
        T = T0
        print(spec["kind"], outc, mism, round(time.time() - t0, 1), flush=True)
    shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(iso, ignore_errors=True)
    out = dict(campaign_sha256=csha, setting="K-median", cases=res_cases, stage_case_count_level_false_rate=stage_p,
               identical=all(all(v == 0 for v in r["mismatches"].values()) for r in res_cases),
               note="the stage case's true key is not written (referee side); outcome counts are aggregates",
               sec=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, "s2c_chain_errors.json"))
    print("identical", out["identical"], "| sec", out["sec"])


if __name__ == "__main__":
    main()
