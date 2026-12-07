"""i3_e2e.py -- w14 PART integrate, step 3: the COMPLETE operator procedure of the Korean guide, end to end, against the
v4.2 DRAFT (campaign_v4_2_DRAFT.json), on throw-away RE-BLINDED instances of it, with the chain's STUB IBM runtime.

Everything up to (not including) the campaign submissions runs on qiskit-aer through the stub exactly as in the chain's
mandatory rehearsal (probes and the pre-job noiseless); the returns of Job A and Job B are drawn from the EXACT dmsim
laws of the submitted circuits under a SPEC noise setting (tools/stub_law.py: the circuit's law is recognised from the
circuit itself, never from a sealed map).  Nothing is submitted to IBM; no credential; no IBM account call.

Phases (each writes out/i3_<phase>.json; no file ID, no key, no ID -> key pairing in any output):
  honest  --setting K-median|K-layered|K-median-x1.5 --reps N
          one complete guide run (re-blind -> derive_check -> preflight -> smoke -> backend -> layout -> ISA -> audits ->
          seed check -> probes P1, P1b, P2 -> PRE -> A -> analyst -> gate -> release -> B -> analyst -> verify -> final
          -> open -> package -> recheck; the referee's export-fidelity re-fetch before gate and final, fix F13)
          + N further campaigns from the checkpoint after the pre-job (A .. final) with
          fresh law seeds
  suite   the chain rehearsal's failure branches B01..B38 (package rehearsal_v42.py, unchanged) with K-median returns,
          B10 / B15 / B25 re-implemented for the DRAFT's registered usage reads (30), and the integrate branches I01..
          (every v4.1 tamper case of w13 check c4b / the w13 guide self-tests not already covered, data-level pipeline
          errors, and the new v4.2 cases C1-C3, NaN usage, ambiguous submission, no-data close-out, duplicate key)
Usage: $PY -I -B i3_e2e.py --phase honest --setting K-median --reps 9 --base <scratch> --out out/i3_honest_K-median.json
       $PY -I -B i3_e2e.py --phase suite --base <scratch> --out out/i3_suite.json [--only I01,B27]
"""
import argparse
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "chain", "guide", "ref")
sys.path.insert(0, REF)
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, HERE)
import hwlib as H  # noqa: E402
import rehearsal_v42 as RH  # noqa: E402
import stub_law  # noqa: E402

RH.STUB = stub_law
PY = sys.executable
R6 = H.R6_DEFAULT
DRAFT = os.path.join(HERE, "campaign_v4_2_DRAFT.json")
V41 = os.path.join(R6, "w13_campaign_v4_1", "campaign_v4_1.json")
LAW_FILES = {"x1": ("w8_hdirect/out/laws_dmsim.npz",
                    "d8b3d88f28ffa7f90ab5b325de86753eba3b0a95a1bff55965fc299d78dd66ea"),
             "cal_x4": ("w11_campaign_v4/out/cal_laws_x4.npz",
                        "f44a6df8f97c4b6aa27b50946464c58879d0360ba1c4865b7fe382a01fdf77a4")}
NO_LOOP = 45


def sha_f(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load(p):
    with open(p) as fh:
        return json.load(fh)


# ============================================================================================ instance + law mode
def derive_instance(base, name):
    """reblind_v4x prepare on the DRAFT (integrate copy of the tool) + derive_check public and referee mode."""
    inst = os.path.join(base, name)
    if os.path.exists(inst):
        shutil.rmtree(inst)
    dsha = sha_f(DRAFT)
    tool = os.path.join(HERE, "chain", "secrets", "reblind_v4x.py")
    chk = os.path.join(HERE, "chain", "secrets", "derive_check.py")
    r = subprocess.run([PY, "-I", "-B", tool, "prepare", "--registration", DRAFT, "--registration-sha256", dsha,
                        "--out", inst], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("reblind prepare failed: " + (r.stdout + r.stderr)[-800:])
    res = {}
    for mode in ("public", "referee"):
        jp = os.path.join(base, f"{name}_derive_check_{mode}.json")
        args = [PY, "-I", "-B", chk, "--instance", inst, "--json", jp] + (["--mode", "psi", "--mode", "operator"]
                                                                          if mode == "referee" else [])
        rr = subprocess.run(args, capture_output=True, text=True)
        d = load(jp)
        res[mode] = dict(exit=rr.returncode, ok=d.get("ok"),
                         checks={k: v for k, v in d.items() if isinstance(v, bool)})
    i = load(os.path.join(inst, "INSTANCE.json"))
    return inst, dict(derived_sha256=i["derived_sha256"], base_sha256=i["base_registration"]["sha256"],
                      derive_check=res)


def law_mode(inst, setting, seed, jobs=("A", "B")):
    """Public inputs only: roles of the instance IDs (derived registration), candidate circuits by role (v4.1
    registration), the exact-law files (sha256-checked by the stub)."""
    D = load(os.path.join(inst, "public", "campaign_reblinded.json"))
    roles = {p["id"]: p["role"] for j in D["jobs"] for p in j["pubs"] if p["role"] in ("target", "kat", "kf")}
    F41 = load(V41)
    cands = {r: sorted({p["id"] for j in F41["jobs"] for p in j["pubs"] if p["role"] == r})
             for r in ("target", "kat", "kf")}
    lf = {k: [os.path.join(R6, rel), s] for k, (rel, s) in LAW_FILES.items()}
    return dict(setting=setting, seed=int(seed), jobs=list(jobs), roles=roles, candidates=cands, law_files=lf)


def outcome_summary(ws):
    o = H.load_json(os.path.join(ws, "publish", "outcome.json")) if os.path.exists(
        os.path.join(ws, "publish", "outcome.json")) else None
    g = H.load_json(os.path.join(ws, "publish", "gate_A.json")) if os.path.exists(
        os.path.join(ws, "publish", "gate_A.json")) else None
    if o is None:
        return dict(outcome=None, gate=None if g is None else dict(action=g.get("gate_action"), next=g.get("next")))
    pt = o.get("per_target_sorted_by_key") or []
    rnd = o.get("randomisation") or {}
    return dict(outcome=o.get("outcome"), reason=(o.get("reason") or "")[:200],
                n_certified_correct=o.get("n_certified_correct"), n_false_reported=o.get("n_false_reported"),
                per_key=[(r.get("key"), r.get("outcome")) for r in pt],
                all_keys_correct=bool(pt) and all(r.get("outcome") == "CERTIFIED_CORRECT" for r in pt),
                duplicate=None if not o.get("duplicate") else {k: o["duplicate"].get(k) for k in
                                                                ("flag", "n_blocked", "n_false_removed",
                                                                 "n_correct_removed")},
                randomisation=None if not rnd else {k: rnd.get(k) for k in ("M_obs", "r_certified", "p", "p_float")},
                c1=o.get("c1"),
                gate=None if g is None else dict(action=g.get("gate_action"), reasons=g.get("gate_reasons"),
                                                 next=g.get("next"), cap_B=g.get("cap_next_s"),
                                                 kfg_logE_A=(g.get("kfg") or {}).get("log_E"),
                                                 kfg_alarm_A=(g.get("kfg") or {}).get("alarm")))


def law_diag(stub):
    p = os.path.join(stub, "_law_diag.jsonl")
    if not os.path.exists(p):
        return []
    with open(p) as fh:
        return [json.loads(x) for x in fh if x.strip()]


# ============================================================================================ rehearsal extension
class E2E(RH.Rehearsal):
    def __init__(self, base, inst, law, only=None):
        a = argparse.Namespace(base=base, registration=DRAFT, registration_sha256=sha_f(DRAFT), instance=inst,
                               seed_file=None, only=only, phase="all", out=None)
        self.law = law
        super().__init__(a)

    def stub(self, name, control=None):
        d = os.path.join(self.base, "stubs", name)
        self.rm(d)
        os.makedirs(d)
        ctl = json.loads(json.dumps(RH.DEFAULT_CONTROL))
        ctl["law_mode"] = copy.deepcopy(self.law)
        ctl.update(control or {})
        stub_law.write(d, ctl)
        return d

    # ------------------------------------------------------------------------------------------ helpers
    def loop(self, stub, script, args, tag, stop_when, limit=NO_LOOP):
        """Re-run a usage read until stop_when(exit code, ws) is true (the registered bounded re-read)."""
        n, last = 0, None
        while n < limit:
            rec, _ = self.call(stub, script, *args, expect=None, tag=f"{tag} #{n + 1}")
            n += 1
            last = rec["exit"]
            if stop_when(last):
                break
        return n, last

    def campaign_from(self, ckpt, name, control_update=None, a_fetch_pending=True, tamper_hook=None):
        """From a checkpoint after the pre-job START (T2): Job A -> analyst -> gate -> release -> B -> analyst ->
        verify -> final -> open.  Returns (ws, stub, summary)."""
        ws, st = self.from_ckpt(ckpt, name, control_update)
        rf = self.rf(ws)
        self.call(st, "s4d_submit.py", "--ws", ws, "plan", "--job", "A", tag=f"{name} plan A")
        self.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rf,
                  tag=f"{name} submit A")
        if a_fetch_pending:
            self.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", expect=3, tag=f"{name} A queued")
        self.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "A", expect=None, tag=f"{name} fetch A")
        rec = H.load_json(H.record_path(ws, "A"))
        if rec.get("fetch_outcome") != "EXPORTED":
            self.call(st, "s4g_referee.py", "--ws", ws, "final", tag=f"{name} close-out")
            return ws, st, outcome_summary(ws)
        if tamper_hook:
            tamper_hook("after_fetch_A", ws, st)
        self.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "A", tag=f"{name} analyst prepare A")
        self.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "A", tag=f"{name} analyst run A")
        if tamper_hook:
            tamper_hook("after_analyst_A", ws, st)
        self.call(st, "s4g_referee.py", "--ws", ws, "gate", *self.pubfiles(ws, ["A"]), tag=f"{name} gate")
        nx = H.load_json(os.path.join(ws, "operator", "next_cap_B.json"))
        if nx["action"] != "SUBMIT":
            self.call(st, "s4g_referee.py", "--ws", ws, "final", *self.pubfiles(ws, ["A"]), tag=f"{name} final (A only)")
            return ws, st, outcome_summary(ws)
        self.call(st, "s4p_order.py", "--ws", ws, "release", tag=f"{name} release")
        self.call(st, "s4c_audit.py", "--ws", ws, "--job", "B", tag=f"{name} audit B again (guide 7.1)")
        self.call(st, "s4d_submit.py", "--ws", ws, "submit", "--job", "B", "--confirm", "B", "--public-run-files",
                  self.rf(ws), tag=f"{name} submit B")
        self.call(st, "s4e_fetch.py", "--ws", ws, "fetch", "--job", "B", expect=None, tag=f"{name} fetch B")
        rec = H.load_json(H.record_path(ws, "B"))
        if rec.get("fetch_outcome") != "EXPORTED":
            self.call(st, "s4g_referee.py", "--ws", ws, "final", *self.pubfiles(ws, ["A"]), tag=f"{name} final")
            return ws, st, outcome_summary(ws)
        self.call(st, "s4e_fetch.py", "--ws", ws, "usage", "--job", "B", tag=f"{name} usage B")
        if tamper_hook:
            tamper_hook("after_fetch_B", ws, st)
        self.call(st, "s4f_analyst.py", "--ws", ws, "prepare", "--job", "B", tag=f"{name} analyst prepare B")
        self.call(st, "s4f_analyst.py", "--ws", ws, "run", "--job", "B", tag=f"{name} analyst run B")
        if tamper_hook:
            tamper_hook("after_analyst_B", ws, st)
        self.call(st, "s4p_order.py", "--ws", ws, "verify", expect=None, tag=f"{name} order verify")
        self.call(st, "s4g_referee.py", "--ws", ws, "final", *self.pubfiles(ws, ["A", "B"]), tag=f"{name} final")
        self.call(st, "s4p_order.py", "--ws", ws, "open", expect=None, tag=f"{name} open")
        return ws, st, outcome_summary(ws)


# ============================================================================================ phase honest
def phase_honest(a):
    base = os.path.join(os.path.abspath(a.base), f"honest_{a.setting}")
    probs = H.outside_repo_problems(base, H.REPO_DEFAULT)
    if probs:
        raise SystemExit("REFUSED: " + "; ".join(probs))
    if os.path.exists(base):
        shutil.rmtree(base)
    os.makedirs(base)
    t0 = time.time()
    inst, irec = derive_instance(base, "inst")
    law = law_mode(inst, a.setting, a.seed)
    E = E2E(os.path.join(base, "run"), inst, law)
    ws, st, rfh = E.happy()
    runs = [dict(run="full_guide", seed=a.seed, **outcome_summary(ws), law_diag=law_diag(st),
                 steps_ok=all(s["ok"] for s in E.steps), n_steps=len(E.steps))]
    for k in range(a.reps):
        seed = a.seed + 1000 * (k + 1)
        n0 = len(E.steps)
        ws2, st2, summ = E.campaign_from("T2", f"rep{k + 1}", dict(law_mode=dict(law, seed=seed)))
        runs.append(dict(run=f"from_T2_rep{k + 1}", seed=seed, **summ, law_diag=law_diag(st2),
                         steps_ok=all(s["ok"] for s in E.steps[n0:]), n_steps=len(E.steps) - n0))
        E.rm(ws2)
        E.rm(st2)
        print(f"[{a.setting}] rep {k + 1}: {summ.get('outcome')} {summ.get('n_certified_correct')}", flush=True)
    out = dict(format="w14-integrate-e2e-honest/1", setting=a.setting, time_utc=H.now_utc(), instance=irec,
               draft_sha256=sha_f(DRAFT), n_campaigns=len(runs), runs=runs,
               n_success=sum(r["outcome"] == "success" for r in runs),
               n_false_reported_total=sum(int(r.get("n_false_reported") or 0) for r in runs),
               all_steps_ok=all(s["ok"] for s in E.steps), n_steps=len(E.steps),
               failed_steps=[s for s in E.steps if not s["ok"]][:10], seconds=round(time.time() - t0, 1))
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps({k: out[k] for k in ("setting", "n_campaigns", "n_success", "n_false_reported_total",
                                           "all_steps_ok", "seconds")}))
    return 0 if out["all_steps_ok"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--phase", required=True, choices=["honest", "suite"])
    ap.add_argument("--setting", default="K-median")
    ap.add_argument("--reps", type=int, default=0)
    ap.add_argument("--seed", type=int, default=20261207)
    ap.add_argument("--base", required=True)
    ap.add_argument("--only", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.phase == "honest":
        return phase_honest(a)
    import i3_suite
    return i3_suite.phase_suite(a, sys.modules[__name__])


if __name__ == "__main__":
    sys.exit(main())
