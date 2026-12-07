"""s2b_chain_check.py -- identity of the vectorised simulator (w11sim) with the PINNED tool chain (task item 2).

Simulation only.  For sample trials the SAME per-shot records that w11sim drew are pushed through the registered chain:
  qiskit SamplerPubResult (BitArray ca / cb, circuit metadata id)            [w10_tools/w10lib.pub_result]
  -> operator export_shots(..., require_metadata_id=True)                   [w10_tools/operator/export_shots.py, pinned]
  -> analyst.analyze() loaded from an ISOLATED directory that holds only the allow-list files
                                                                             [w10_tools/analyst/analyst.py, pinned]
  -> referee gate_decision (+ referee canary recheck) and campaign_referee  [w10_tools/referee/referee.py + w11_campaign_v4/referee_v4.py, pinned]
and every decision is compared with w11sim's: gate action, outcome, per-table certified key, d_hat, log E_I, KAT
verdicts, KF alarm, canary, order guard, validity.  Mismatch counts only are written (no IDs, no keys).
Also: a closure audit of one analyst run in a subprocess (python -I -B, audit hook on open/import) from the isolated
directory: files opened outside that directory other than the Python standard library and numpy must be zero.
Output: out/s2b_chain_check.json
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I s2b_chain_check.py [trials_per_scenario]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w11lib as L  # noqa: E402
import w11sim as WS  # noqa: E402

SCEN = ["K-median", "K-layered", "K-median-x1.5", "K-median-x2", "K-good"]
TMP = os.environ.get("TMPDIR", "/tmp")


def isolated_dir(c):
    d = tempfile.mkdtemp(prefix="x4_analyst_", dir=TMP)
    allow = L.loadj(os.path.join(HERE, "analyst_allowlist_v4.json"))
    src = {"analyst.py": os.path.join(L.W10, "analyst", "analyst.py"),
           "rule_s_v3.py": os.path.join(L.W10, "analyst", "rule_s_v3.py"),
           "prereg_rule_s_v3.json": os.path.join(L.W10, "analyst", "prereg_rule_s_v3.json"),
           "analyst_view.json": os.path.join(HERE, "analyst_view.json"),
           "campaign_v4.json": os.path.join(HERE, "campaign_v4.json")}
    for m in allow["fixed_members"]:
        shutil.copyfile(src[m["file"]], os.path.join(d, m["file"]))
        assert L.sha256_file(os.path.join(d, m["file"])) == m["sha256"]
    shutil.copyfile(src["campaign_v4.json"], os.path.join(d, "campaign_v4.json"))
    return d


def main():
    T = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    t0 = time.time()
    c, csha = WS.load_campaign()
    laws = WS.Laws("x1")
    S, rs = L.rule()
    W10L = L.load_mod(os.path.join(L.W10, "w10lib.py"), "w10lib_x4")
    EX = L.load_mod(os.path.join(L.W10, "operator", "export_shots.py"), "export_shots_x4")
    RF = L.load_mod(os.path.join(L.W10, "referee", "referee.py"), "referee_x4")
    sealed = os.path.join(L.W8, "referee_sealed", "sealed_manifest.json")
    RV4 = L.load_mod(os.path.join(HERE, "referee_v4.py"), "referee_v4_x4")
    iso = isolated_dir(c)
    AN = L.load_mod(os.path.join(iso, "analyst.py"), "analyst_isolated_x4")
    cpath = os.path.join(iso, "campaign_v4.json")
    J = WS.jobs_of(c)
    mism = dict(gate_action=0, outcome=0, n_ok=0, n_false=0, invalid=0, table_cert_key=0, table_d_hat=0, kat_verdict=0,
                kf_alarm=0, canary=0, order_guard=0, export_refused=0)
    max_dlogEI = 0.0
    n_tables = n_trials = n_b = 0
    outcomes = {}
    work = tempfile.mkdtemp(prefix="x4_chain_", dir=TMP)
    for s in SCEN:
        b = WS.run_batch(c, laws, s, T, f"s2b|{csha[:16]}|{s}", rs, keep_cells=True)
        bpos = {int(t): i for i, t in enumerate(b["b_idx"])}
        for t in range(T):
            n_trials += 1
            decodes, shots = {}, {}
            for jn in ("A", "B"):
                if jn == "B" and t not in bpos:
                    break
                cells_src = b["cellsA"] if jn == "A" else b["cellsB"]
                row = t if jn == "A" else bpos[t]
                prs, ids = [], []
                for p in J[jn]["pubs"]:
                    x = np.asarray(cells_src[p["id"]][row], np.int64)
                    prs.append(W10L.pub_result(x >> 4, x & 15, p["id"], with_metadata=True))
                    ids.append(p["id"])
                sp = os.path.join(work, f"shots_{jn}.json")
                try:
                    ex = EX.export_shots(prs, ids, sp, jn, campaign_path=cpath, require_metadata_id=True)
                except ValueError:
                    mism["export_refused"] += 1
                    break
                shots[jn] = ex
                dec = AN.analyze([sp], os.path.join(iso, "analyst_view.json"), cpath,
                                 os.path.join(iso, "prereg_rule_s_v3.json"), os.path.join(work, "dec"),
                                 expected_campaign_sha256=csha)[jn]
                decodes[jn] = dec
                # table-level comparison with w11sim
                resJ = b["resA"] if jn == "A" else None
                for p in J[jn]["pubs"]:
                    tb = dec["tables"][p["id"]]
                    if p["role"] == "cal":
                        continue
                    n_tables += 1
                    if jn == "A":
                        r = resJ[p["id"]]
                        ck, dh, le = int(r["cert_key"][row]), int(r["d_hat"][row]), float(r["log_EI"][row])
                        ogf = bool(r["og"][row])
                    else:
                        # recompute w11sim's per-table quantities for the B row (w11sim keeps only aggregates for B)
                        x = np.asarray(cells_src[p["id"]][row:row + 1], np.int64)
                        r = WS.analyse_pub(rs, x, p["role"], None, (8.0, 0.01))
                        ck, dh, le, ogf = int(r["cert_key"][0]), int(r["d_hat"][0]), float(r["log_EI"][0]), bool(r["og"][0])
                    mism["table_cert_key"] += int(ck != int(tb["cert_key"]))
                    mism["table_d_hat"] += int(dh != int(tb["d_hat"]))
                    mism["order_guard"] += int(ogf != bool(tb["order_guard"]["flag"]))
                    max_dlogEI = max(max_dlogEI, abs(le - float(tb["log_EI"])))
                if jn == "A":
                    kat = RF.referee_kat(dec, sealed, c)
                    g = RF.gate_decision(dec, kat, c, RF.referee_canary(ex, c))
                    mism["gate_action"] += int((g["action"] == "RUN_B") != bool(b["run_b"][t]))
                    for cid, kr in kat.items():
                        k = kr["k"]
                        mine = WS.VERDICTS[int(b["gate"]["kat_v"][k][t])]
                        mism["kat_verdict"] += int(kr["verdict"] != mine)
                    mism["kf_alarm"] += int(bool(dec["job_flags"]["kf_alarm"]) != bool(b["gate"]["kf_alarm"][t]))
                    mism["canary"] += int((not dec["job_flags"]["canary_ok"]) != bool(b["gate"]["canary_fail"][t]))
            if mism["export_refused"]:
                continue
            res = RV4.campaign_referee(decodes, sealed, c, shot_files=shots)
            outcomes[res["outcome"]] = outcomes.get(res["outcome"], 0) + 1
            mism["outcome"] += int(res["outcome"] != b["outcome"][t])
            mism["n_ok"] += int(int(res.get("n_certified_correct", 0)) != int(b["n_ok"][t] if t in bpos else 0))
            mism["n_false"] += int(int(res.get("n_false_raw", 0)) != int(b["n_false_raw"][t]))
            if t in bpos:
                n_b += 1
                inv_ref = res["trail"][-1].get("validity") == "INVALID"
                mism["invalid"] += int(inv_ref != bool(b["invalid"][t]))
        print(s, "done", dict(mism), round(time.time() - t0, 1), flush=True)
    shutil.rmtree(work, ignore_errors=True)
    # ---------------------------------------------------------------- closure audit (one subprocess run)
    b = WS.run_batch(c, laws, "K-median", 1, f"s2b|closure|{csha[:16]}", rs, keep_cells=True)
    prs = [W10L.pub_result(np.asarray(b["cellsA"][p["id"]][0], np.int64) >> 4,
                           np.asarray(b["cellsA"][p["id"]][0], np.int64) & 15, p["id"]) for p in J["A"]["pubs"]]
    EX.export_shots(prs, [p["id"] for p in J["A"]["pubs"]], os.path.join(iso, "shots_A.json"), "A",
                    campaign_path=cpath, require_metadata_id=True)
    runner = (
        "import sys, os, json\n"
        "log = []\n"
        "def hook(ev, args):\n"
        "    if ev == 'open': log.append(('open', str(args[0])))\n"
        "    elif ev == 'import': log.append(('import', str(args[0])))\n"
        "sys.addaudithook(hook)\n"
        "import importlib.util\n"
        "spec = importlib.util.spec_from_file_location('analyst', 'analyst.py')\n"
        "A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)\n"
        "A.analyze(['shots_A.json'], 'analyst_view.json', 'campaign_v4.json', 'prereg_rule_s_v3.json', 'dec')\n"
        "json.dump(log, open('audit_log.json', 'w'))\n")
    with open(os.path.join(iso, "run_audit.py"), "w") as fh:
        fh.write(runner)
    pr = subprocess.run([L.PY, "-I", "-B", "run_audit.py"], cwd=iso, capture_output=True, text=True)
    log = json.load(open(os.path.join(iso, "audit_log.json"))) if pr.returncode == 0 else []
    import numpy as _np
    stdlib = os.path.dirname(os.__file__)
    npdir = os.path.dirname(_np.__file__)
    isor = os.path.realpath(iso)
    bad_open = sorted({p for ev, p in log if ev == "open" and not (
        os.path.realpath(p).startswith(isor) or p.startswith(stdlib) or os.path.realpath(p).startswith(os.path.realpath(stdlib))
        or os.path.realpath(p).startswith(os.path.realpath(npdir)) or p in ("audit_log.json",)
        or not os.path.isabs(p))})
    rel_open = sorted({os.path.basename(p) for ev, p in log if ev == "open" and (
        not os.path.isabs(p) or os.path.realpath(p).startswith(isor))})
    imports = sorted({p.split(".")[0] for ev, p in log if ev == "import"})
    forbidden = [m for m in imports if m in ("qiskit", "qiskit_aer", "scipy", "dmsim", "decoder", "w7lib", "w8lib",
                                             "w10lib", "w11lib", "referee", "circuit_audit", "rule_s")]
    shutil.rmtree(iso, ignore_errors=True)
    out = dict(campaign_sha256=csha, scenarios=SCEN, trials_per_scenario=T, n_trials=n_trials, n_trials_with_B=n_b,
               n_rule_s_tables_compared=n_tables, mismatches=mism, max_abs_delta_logEI=max_dlogEI,
               referee_outcomes=outcomes, identical=bool(all(v == 0 for v in mism.values()) and max_dlogEI < 1e-9),
               closure_audit=dict(returncode=pr.returncode, files_opened_in_isolated_dir=rel_open,
                                  opened_outside_isolated_dir_stdlib_numpy=bad_open, top_level_imports=imports,
                                  forbidden_imports=forbidden, stderr_tail=pr.stderr[-300:]),
               sec=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, "s2b_chain_check.json"))
    print("identical", out["identical"], mism, "max dlogEI", max_dlogEI, "| closure bad", bad_open, "forbidden", forbidden,
          "| sec", out["sec"])


if __name__ == "__main__":
    main()
