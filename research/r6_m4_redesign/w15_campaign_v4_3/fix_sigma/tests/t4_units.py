"""t4_units.py -- fix_sigma unit / negative-control checks on the workspaces of the fixed-chain rehearsal (run AFTER
rehearsal_v42.py --phase all of the test chain).  Works on COPIES (scratch) where it writes; never prints an ID or a key.

  U1  hygiene_scan negative controls: a copy of the happy return/public is clean; injecting the plain operator-manifest
      sha256, a 16-hex prefix of a per-ID circuit hash, the v4.2-style full run-file digest, the ISA-manifest sha256 or
      the sha256 of a referee-side file is detected (one label each)
  U2  load_sigma_checked refuses when no verdict is due (copy of checkpoint T3: Job A analysed, Job B not submitted);
      no sigma_seal_opened record is written
  U3  submit_job refuses the targets job on an instance burned by ANOTHER attempt (in memory: other attempt id; a
      dummy sampler must not be called, no intent written); with the attempt's own id the burn check passes
  U4  audit receipts A / B carry no isa_manifest_sha256; the operator-side binding files carry it and match
  U5  ISA texts and QPY files carry no new ID (so the sorted job_isa_digest in public receipts / job records is
      sigma-invariant)
  U6  preflight.json of every packaged workspace: run-file inventory in public form (no absolute-path key, the
      manifest only as the registered salted commitment); RUN_FILES digest = preflight digest
  U7  instance ledger: burn kinds present after the happy path, no new ID in the ledger text
  U8  outcome.json: sigma_seal 'closed' exactly in the workspaces without Job B data

  $PY -I -B tests/t4_units.py --run <rehearsal base> --instance <inst> --scratch <dir> --out out/t4_units.json
"""
import argparse
import copy
import importlib.util
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FS = os.path.dirname(HERE)
REF = os.path.join(FS, "testchain", "chain", "guide", "ref")
sys.dont_write_bytecode = True
sys.path.insert(0, REF)
spec = importlib.util.spec_from_file_location("hwlib", os.path.join(REF, "hwlib.py"))
H = importlib.util.module_from_spec(spec)
sys.modules["hwlib"] = H
spec.loader.exec_module(H)


def new_ids(inst):
    I = H.load_json(os.path.join(inst, "INSTANCE.json"))
    D = H.load_json(os.path.join(inst, I["derived_registration"]))
    return sorted({p["id"] for j in D["jobs"] for p in j["pubs"] if p["role"] in ("target", "kat", "kf")})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--instance", required=True)
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    run, inst, scr = (os.path.abspath(x) for x in (a.run, a.instance, a.scratch))
    if os.path.exists(scr):
        shutil.rmtree(scr)
    os.makedirs(scr)
    wsd = os.path.join(run, "ws")
    happy = os.path.join(wsd, "happy")
    out = {}
    ids = new_ids(inst)
    # ---------------------------------------------------------------- U1
    cfg = H.load_config(happy)
    camp, _, _ = H.load_campaign(cfg)
    forb = H.sigma_dependent_digests(cfg, camp, happy)
    inv = {v: k for k, v in forb.items()}
    pick = {}
    for v, lb in forb.items():
        pick.setdefault(lb, v)
    pub = os.path.join(scr, "u1_public")
    shutil.copytree(os.path.join(happy, "return", "public"), pub)
    clean = H.hygiene_scan([pub], forb)
    u1 = dict(n_forbidden_values=len(forb), labels=sorted(set(forb.values())), clean_findings=clean["n_findings"],
              injected={})
    for lb, v in sorted(pick.items()):
        for form in ("full", "prefix16"):
            d = os.path.join(scr, "u1_inj")
            if os.path.exists(d):
                shutil.rmtree(d)
            shutil.copytree(pub, d)
            p = os.path.join(d, "preflight.json")
            o = H.load_json(p)
            o["x_injected"] = v if form == "full" else v[:16]
            H.dump_json(o, p)
            r = H.hygiene_scan([d], forb)
            u1["injected"][f"{lb} [{form}]"] = dict(n_findings=r["n_findings"],
                                                     detected=any(f["label"] == lb or f["kind"] == "truncated prefix"
                                                                  for f in r["findings"]))
    u1["ok"] = clean["n_findings"] == 0 and all(x["detected"] for x in u1["injected"].values()) and \
        {"operator manifest: plain sha256", "per-ID delivered circuit sha256",
         "v4.2 full run-file digest (plain operator-manifest sha256 inside)", "ISA manifest: plain sha256",
         "referee-side file sha256 ($WS/referee_sealed)"} <= set(forb.values())
    _ = inv
    out["U1_hygiene_scan_negative_controls"] = u1
    # ---------------------------------------------------------------- U2
    t3 = os.path.join(scr, "u2_ws")
    shutil.copytree(os.path.join(run, "ckpt", "T3", "ws"), t3)
    led0 = len(H.instance_uses(inst))
    cfg3 = H.load_config(t3)
    camp3, _, _ = H.load_campaign(cfg3)
    try:
        H.load_sigma_checked(cfg3, camp3, t3)
        refused, msg = False, ""
    except SystemExit as exc:
        refused, msg = True, str(exc)
    led1 = H.instance_uses(inst)
    out["U2_sigma_refused_without_verdict_due"] = dict(
        refused=refused, reason_ok="no verdict is due" in msg, verdict_due=H.verdict_due(camp3, t3),
        ledger_unchanged=len(led1) == led0, ok=refused and "no verdict is due" in msg and len(led1) == led0)
    # ---------------------------------------------------------------- U3
    calls = []

    class Dummy:
        def run(self, pubs):
            calls.append(len(pubs))

            class J:
                def job_id(self):
                    return "stub-dummy-u3"
            return J()
    t3b = os.path.join(scr, "u3_ws")
    shutil.copytree(os.path.join(run, "ckpt", "T3", "ws"), t3b)
    other = dict(cfg3, attempt_id="0" * 12)
    try:
        H.submit_job(t3b, other, camp3, "B", Dummy(), [], ["t"], dict(cap_s=1))
        r1, m1 = False, ""
    except SystemExit as exc:
        r1, m1 = True, str(exc)
    calls_after_refusal = len(calls)
    intent_written = os.path.exists(H.intent_path(t3b, "B"))
    burned_by = sorted({u["kind"] for u in H.instance_uses(inst) if u.get("burn")})
    own_ok = None
    try:
        H.submit_job(t3b, cfg3, camp3, "B", Dummy(), [], ["t"], dict(cap_s=1))
        own_ok = True
    except SystemExit as exc:
        own_ok = f"refused: {str(exc)[:80]}"
    out["U3_targets_submission_refused_on_foreign_burn"] = dict(
        refused=r1, reason_ok="BURNED by another attempt" in m1, dummy_called_on_refusal=calls_after_refusal > 0,
        intent_written_on_refusal=intent_written, instance_burn_kinds=burned_by, own_attempt_passes=own_ok is True,
        n_sampler_calls=len(calls), ok=r1 and "BURNED by another attempt" in m1 and not intent_written and
        calls_after_refusal == 0 and own_ok is True and len(calls) == 1)
    # ---------------------------------------------------------------- U4
    u4 = {}
    for j in ("A", "B", "PRE"):
        rc = H.load_json(os.path.join(happy, "operator", f"audit_receipt_{j}.json"))
        bp = os.path.join(happy, "operator", "isa", f"audit_binding_{j}.json")
        bd = H.load_json(bp) if os.path.exists(bp) else None
        u4[j] = dict(receipt_has_isa_manifest_sha256="isa_manifest_sha256" in rc,
                     binding_file=bd is not None,
                     binding_matches=None if bd is None else bd["isa_manifest_sha256"] == H.sha256_file(
                         os.path.join(happy, "operator", "isa", "isa_manifest.json")) and bd["receipt_time_utc"] ==
                     rc["time_utc"])
    u4["ok"] = all(not u4[j]["receipt_has_isa_manifest_sha256"] and u4[j]["binding_file"] and u4[j]["binding_matches"]
                   for j in ("A", "B")) and u4["PRE"]["receipt_has_isa_manifest_sha256"] and not u4["PRE"]["binding_file"]
    out["U4_receipts_without_isa_manifest_hash"] = u4
    # ---------------------------------------------------------------- U5
    rx = re.compile("|".join(re.escape(i) for i in ids))
    n_files, n_qasm_with_id, n_qpy_with_id = 0, 0, 0
    for name in sorted(os.listdir(wsd)):
        d = os.path.join(wsd, name, "operator", "isa")
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            if f.endswith((".qasm", ".qpy")):
                n_files += 1
                b = open(os.path.join(d, f), "rb").read()
                if rx.search(b.decode("latin-1")):
                    if f.endswith(".qasm"):
                        n_qasm_with_id += 1
                    else:
                        n_qpy_with_id += 1
    out["U5_isa_files_id_free"] = dict(n_files=n_files, n_qasm_with_id=n_qasm_with_id, n_qpy_with_id=n_qpy_with_id,
                                       ok=n_files > 0 and n_qasm_with_id == 0 and n_qpy_with_id == 0)
    # ---------------------------------------------------------------- U6
    u6 = dict(n=0, bad=[])
    for name in sorted(os.listdir(wsd)):
        p = os.path.join(wsd, name, "operator", "preflight.json")
        if not os.path.exists(p):
            continue
        pre = H.load_json(p)
        c = H.load_json(os.path.join(wsd, name, "run_config.json"))
        inv_ = pre["run_files"]["sha256"]
        u6["n"] += 1
        ok = not any(os.path.isabs(k) for k in inv_) and \
            (not c.get("instance") or inv_.get(H.MANIFEST_PUBLIC_KEY) == c["manifest_commitment_sha256"]) and \
            pre["run_files"]["digest"] == H.inventory_digest(inv_)
        rf = open(os.path.join(wsd, name, "publish", "RUN_FILES.sha256")).read()
        ok = ok and f"(public form): {pre['run_files']['digest']}" in rf
        if not ok:
            u6["bad"].append(name)
    u6["ok"] = u6["n"] > 0 and not u6["bad"]
    out["U6_preflight_public_form"] = u6
    # ---------------------------------------------------------------- U7
    led = H.instance_uses(inst)
    txt = open(H.instance_ledger_path(inst)).read()
    kinds = {}
    for u in led:
        kinds[u["kind"]] = kinds.get(u["kind"], 0) + 1
    out["U7_instance_ledger"] = dict(kinds=kinds, n_burn=sum(1 for u in led if u.get("burn")),
                                     ids_in_ledger=bool(rx.search(txt)),
                                     mode=oct(os.stat(H.instance_ledger_path(inst)).st_mode & 0o777),
                                     ok={"sigma_seal_opened", "targets_job_submission_intent"} <= set(kinds) and
                                     not rx.search(txt) and (os.stat(H.instance_ledger_path(inst)).st_mode & 0o077) == 0)
    # ---------------------------------------------------------------- U8
    u8 = {}
    for name in sorted(os.listdir(wsd)):
        p = os.path.join(wsd, name, "publish", "outcome.json")
        if not os.path.exists(p):
            continue
        o = H.load_json(p)
        cfgx = H.load_json(os.path.join(wsd, name, "run_config.json"))
        campx = H.load_json(H.rp(cfgx, cfgx["campaign"]))
        due = H.verdict_due(campx, os.path.join(wsd, name))
        seal = str(o.get("sigma_seal", ""))
        u8[name] = dict(verdict_due=due, sigma_seal=seal.split(" ")[0] if seal else None,
                        ok=(seal.startswith("opened") if due else seal.startswith("closed")))
    out["U8_outcome_sigma_seal"] = dict(rows=u8, ok=bool(u8) and all(v["ok"] for v in u8.values()))
    out["all_ok"] = all(v.get("ok") for v in out.values() if isinstance(v, dict))
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: (v.get("ok") if isinstance(v, dict) else v) for k, v in out.items()}, indent=1))
    shutil.rmtree(scr)
    _ = copy
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
