"""t3_chain.py -- chain R v4.2 end to end on the FROZEN registration with the verifier's stub runtime, plus fault
branches.  Usage: python -I -B t3_chain.py <phase> [--setting K-median] [--tag name]

phase happy   : full guide (reblind instance -> preflight -> smoke -> backend -> layout -> ISA -> audits -> probes ->
                PRE -> A -> analyst -> refetch -> gate -> B -> analyst -> refetch -> final -> package), checkpoints
                saved under SCR/ckpt/<tag>/.
Branch phases are in t4_branches.py (they start from these checkpoints).
Outputs (ID-free): out/t3_<tag>.json; step log in SCR (paths may hold IDs).
"""
import argparse
import os
import shutil
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chainlib as C  # noqa: E402
import h8lib as L  # noqa: E402
import stubctl as SC  # noqa: E402


def ckpt(tag, name, ws, stub):
    d = os.path.join(L.SCR, "ckpt", tag, name)
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d)
    shutil.copytree(ws, os.path.join(d, "ws"))
    shutil.copytree(stub, os.path.join(d, "stub"))


def happy(tag, setting, family=None, scope="all", extra_control=None):
    base = os.path.join(L.SCR, "runs", tag)
    if os.path.exists(base):
        shutil.rmtree(base)
    os.makedirs(base)
    R = SC.Runner(base, "steps.log")
    inst = os.path.join(L.SCR, "inst", tag)
    os.makedirs(os.path.dirname(inst), exist_ok=True)
    info = C.make_instance(R, inst)
    roles = C.public_roles(info["derived"])
    ctl = dict(version="0.51.0", setting=setting, seed=abs(hash(tag)) % (2 ** 31), family=family, scope=scope,
               target_ids=sorted(c for c, r in roles.items() if r == "target"), cal_cells=C.cal_cells(info["derived"]),
               pending_reads={"A": 1}, usage_pending_reads={"P1": 1, "PRE": 1})
    ctl.update(extra_control or {})
    stub = SC.make_stub(os.path.join(base, "stub"), ctl)
    ws = os.path.join(base, "ws")
    C.setup(R, stub, ws, info, inst)
    C.audits_and_order(R, stub, ws)
    ckpt(tag, "T_audited", ws, stub)
    # probes with the registered waiting behaviour (P1: one pending usage read -> exit 4, then usage)
    R.call(stub, "s3_probe.py", "--ws", ws, "declare", "--set", "P1,P1b,P2", tag="probe declare")
    rfh = C.rf_hex(ws)
    for j in ("P1", "P1b", "P2"):
        R.call(stub, "s3_probe.py", "--ws", ws, "build", "--job", j, "--backend", C.BK, tag=f"{j} build")
    ckpt(tag, "T_probes_built", ws, stub)
    R.call(stub, "s3_probe.py", "--ws", ws, "submit", "--job", "P1", "--backend", C.BK, "--confirm", "P1",
           "--public-run-files", rfh, tag="P1 submit")
    R.call(stub, "s3_probe.py", "--ws", ws, "fetch", "--job", "P1", expect=4, tag="P1 fetch (usage pending)")
    R.call(stub, "s3_probe.py", "--ws", ws, "usage", "--job", "P1", tag="P1 usage")
    for j in ("P1b", "P2"):
        R.call(stub, "s3_probe.py", "--ws", ws, "submit", "--job", j, "--backend", C.BK, "--confirm", j,
               "--public-run-files", rfh, tag=f"{j} submit")
        R.call(stub, "s3_probe.py", "--ws", ws, "fetch", "--job", j, tag=f"{j} fetch")
    ckpt(tag, "T_probed", ws, stub)
    R.call(stub, "s3c_calib.py", "--ws", ws, "build", "--backend", C.BK, tag="PRE build")
    R.call(stub, "s4c_audit.py", "--ws", ws, "--job", "PRE", tag="audit PRE")
    ckpt(tag, "T_pre_audited", ws, stub)
    R.call(stub, "s3c_calib.py", "--ws", ws, "submit", "--backend", C.BK, "--confirm", "PRE", "--public-run-files",
           rfh, tag="PRE submit")
    R.call(stub, "s3c_calib.py", "--ws", ws, "fetch", expect=4, tag="PRE fetch (usage pending)")
    R.call(stub, "s3c_calib.py", "--ws", ws, "usage", tag="PRE usage")
    R.call(stub, "s3c_calib.py", "--ws", ws, "evaluate", tag="PRE evaluate")
    ckpt(tag, "T_pre_done", ws, stub)
    R.call(stub, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", tag="A plan")
    R.call(stub, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rfh,
           tag="A submit")
    R.call(stub, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", expect=3, tag="A fetch (queued)")
    R.call(stub, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", tag="A fetch")
    R.call(stub, "s4e_fetch.py", "--ws", ws, "usage", "--job", "A", expect=None, tag="A usage")
    ckpt(tag, "T_A_fetched", ws, stub)
    C.analyst(R, stub, ws, "A")
    ckpt(tag, "T_A_analysed", ws, stub)
    grec, gout = C.gate(R, stub, ws, expect=None)
    ckpt(tag, "T_gated", ws, stub)
    res = dict(tag=tag, setting=setting, family=family, scope=scope, gate_exit=grec["exit"],
               gate_line=[l for l in gout.splitlines() if "GATE" in l][-2:])
    if grec["exit"] == 0 and any("RUN_B" in l for l in gout.splitlines()):
        C.job_b(R, stub, ws)
        ckpt(tag, "T_B_fetched", ws, stub)
        C.analyst(R, stub, ws, "B")
        ckpt(tag, "T_B_analysed", ws, stub)
        C.final(R, stub, ws, expect=None)
    else:
        C.final(R, stub, ws, jobs=("A",), expect=None, refetch=False)
    R.call(stub, "s6_package.py", "--ws", ws, expect=None, tag="package")
    R.call(stub, "s5_publish.py", "--ws", ws, "list", expect=None, tag="publish list")
    R.call(stub, "s0_preflight.py", "--ws", ws, "--recheck", expect=None, tag="recheck")
    o = C.outcome(ws) or {}
    res.update(outcome=o.get("outcome"), n_certified_correct=o.get("n_certified_correct"),
               n_false_reported=o.get("n_false_reported"), duplicate=o.get("duplicate"),
               randomisation=o.get("randomisation"), c1=o.get("c1"), export=o.get("export"),
               psi_phase=o.get("psi_phase"),
               steps=[{k: s[k] for k in ("tag", "script", "exit", "expected", "ok", "seconds")} for s in R.steps],
               n_steps=len(R.steps), n_steps_unexpected=sum(not s["ok"] for s in R.steps))
    L.dumpj(res, os.path.join(L.OUT, f"t3_{tag}.json"))
    print({k: v for k, v in res.items() if k != "steps"})
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("phase")
    ap.add_argument("--setting", default="K-median")
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()
    if a.phase == "happy":
        happy(a.tag or f"happy_{a.setting}", a.setting)
