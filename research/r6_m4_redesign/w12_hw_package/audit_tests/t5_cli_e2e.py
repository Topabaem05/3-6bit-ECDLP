"""t5_cli_e2e.py -- end-to-end test of the referee CLI (referee_isa_audit.py) as the user would run it.

Operator step: transpile the Job A / Job B circuits for the primary snapshot's chosen placement and write them with
referee_isa_audit.export_isa into a WORK directory outside the repository (argument; ID-named ISA files never enter
the repository).  Referee step: run the CLI as a subprocess (python -I) for Job A, Job B, and Job B with one target
replaced by a faulty compile (stage b1 constant x7) -> expected exit codes 0, 0, 2.  The sealed CLI outputs go to
WORK/referee_sealed/; only exit codes, verdicts and alarm counts are stored here.
Output: out/t5_cli_e2e.json
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I t5_cli_e2e.py WORK_DIR
"""
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402
import faults as F  # noqa: E402
import hwmodel as H  # noqa: E402
import referee_isa_audit as RA  # noqa: E402
import runner as RN  # noqa: E402

SEED = 20261207


def main():
    work = os.path.abspath(sys.argv[1])
    if work.startswith(C.R6):
        raise SystemExit("WORK_DIR must be outside the repository")
    t0 = time.time()
    si = RN.snapshot(SEED)
    phys = si["ranked"][0]["phys"]
    isa = {}
    for n, e in RN.circuits().items():
        isa[e["cid"]] = H.transpile_to(RN.loaded(n), si["backend"], phys, 1, 11)
    good = os.path.join(work, "isa_good")
    RA.export_isa(isa, good)
    bad = os.path.join(work, "isa_bad")
    if os.path.exists(bad):
        shutil.rmtree(bad)
    shutil.copytree(good, bad)
    tgt = sorted(RN.names(["target"]), key=lambda n: RN.circuits()[n]["key"])[6]
    e = RN.circuits()[tgt]
    ops = F.stage_const_ops(C.compiler(), RN.G, e["Q"], 5, 7)
    fisa = H.transpile_to(RN.ops_to_circuit(ops), si["backend"], phys, 1, 11)
    RA.export_isa({e["cid"]: fisa}, bad)
    sealed = os.path.join(C.W8, "referee_sealed", "sealed_manifest.json")
    runs = []
    for label, job, d in (("A", "A", good), ("B", "B", good), ("B_one_faulty_target", "B", bad),
                          ("A_wrong_placement_argument", "A", good)):
        pl = phys if label != "A_wrong_placement_argument" else si["ranked"][1]["phys"]
        outs = os.path.join(work, "referee_sealed", f"cli_{label}.json")
        outp = os.path.join(work, f"cli_{label}_public.json")
        w0 = time.perf_counter()
        p = subprocess.run([C.PY, "-I", os.path.join(HERE, "referee_isa_audit.py"), "--job", job, "--isa-dir", d,
                            "--placement", ",".join(map(str, pl)), "--sealed", sealed, "--out-sealed", outs,
                            "--out-public", outp], capture_output=True, text=True, timeout=900,
                           env=dict(os.environ, OMP_NUM_THREADS="1"))
        pub = C.loadj(outp) if os.path.exists(outp) else None
        runs.append(dict(label=label, exit_code=p.returncode, verdict=pub and pub["verdict"],
                         n_circuits=pub and pub["n_circuits"], n_alarm=pub and pub["n_alarm"],
                         failed_checks=pub and pub["failed_checks"], wall_s=round(time.perf_counter() - w0, 1),
                         public_has_no_id=bool(pub) and not any(c in open(outp).read() for c in isa)))
    out = dict(purpose="referee CLI end to end (operator export -> referee audit -> exit code)", runs=runs,
               expected_exit_codes=dict(A=0, B=0, B_one_faulty_target=2, A_wrong_placement_argument=2),
               ok=[r["exit_code"] for r in runs] == [0, 0, 2, 2] and all(r["public_has_no_id"] for r in runs),
               note="ISA files and sealed outputs were written outside the repository (WORK_DIR); not kept here",
               sec=round(time.time() - t0, 1))
    C.dumpj(out, os.path.join(C.OUT, "t5_cli_e2e.json"))
    print(out)


if __name__ == "__main__":
    main()
