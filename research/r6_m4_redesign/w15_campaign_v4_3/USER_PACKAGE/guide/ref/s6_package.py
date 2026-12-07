"""s6_package.py -- guide step 6: return package for the paper (after the final verdict or the close-out), with
SHA256SUMS and the pinned leak scan.

Usage:  $PY -I s6_package.py --ws $WS

$WS/return/public/          everything in publish/, preflight + backend checks + snapshots + layout choice + probe
                            reports + PRE plan / report + audit receipts + job records (job ids, caps, usage, options) +
                            ledger + events + api smoke records + shot files + decode / KF-G files (EXCEPTION: decode files
                            pair IDs with CERTIFIED keys by design; after the final verdict this is public; they are
                            excluded from the leak scan, which looks for SEALED keys)
$WS/return/operator_side/   ISA QASM/QPY + isa_manifest.json (per-ID circuit hashes; KAT circuits equal the key-2/key-3
                            target circuits, so these stay private until the user decides otherwise), raw results,
                            plans, analyst logs
$WS/return/referee_sealed/  audits, gate, final verdict (pair IDs with keys)
Refuses a file that looks like a credential or account identifier (API key / token fields, instance CRN,
qiskit-ibm.json): remove that file from $WS (it should never have been written there), re-run; if the IBM API key was
ever written into $WS, rotate it in the IBM Cloud console (guide 6.3).

w15 FIXER sigma (V-eval5 H2-f; THEOREM_v4_2 B4 requirements 3, 6, 12):
  * PUBLISHABLE part = return/public/ + return/SHA256SUMS (lists ONLY the publishable files) + return/leakscan_public.json
    + return/sigma_hygiene.json.  operator_side/ and referee_sealed/ are PRIVATE; each has its own SHA256SUMS inside (v4.2
    listed their per-ID / sealed file hashes in the one top-level SHA256SUMS).  Publishing any private part (or handing
    it over) BURNS the instance: record it with `--record-burn "<what>"` (guide section 2).
  * the SIGMA seal is NEVER opened here (v4.2 opened it for the leak scan of a close-out).  The leak scan uses
    referee_sealed/opened_map.json when the final verdict wrote it (a verdict was due); otherwise a temporary map
    (PSI seal + the audits' label-invariant target binding, no seal read) inside a 0700 directory under referee_sealed/,
    deleted right after the scan and never packaged.
  * sigma-hygiene scan: every unsalted sigma-dependent value the operator / referee side holds (hwlib
    sigma_dependent_digests: plain / canonical sha256 of the operator manifest and of the ISA manifest, per-ID circuit /
    ISA / QPY hashes, the v4.2-style run-file digest, sha256 of every referee-side file) is searched in every publishable
    file (full value or a >= 12-hex prefix).  Any finding -> exit 1 (do not publish; report).
  * return/sigma_hygiene.json (publishable; counts, labels, no value, no ID): SIGMA seal state, verdict due, instance
    burn state, scan results.  Exit 0 only if both scans are clean and the SIGMA seal was opened only with a verdict due.
Usage (record a release of private material; writes nothing else):  $PY -I s6_package.py --ws $WS --record-burn "<what>"
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402

SECRET_PATTERNS = [re.compile(p, re.I) for p in (r'"(api_?key|token|password|secret)"\s*:', r"crn:v1:",
                                                  r"qiskit-ibm\.json")]
PUBLIC_OPERATOR = ("preflight", "backend", "backends_", "calib_", "layout_choice", "audit_receipt_", "job_",
                   "next_cap_", "ledger", "events", "api_smoke_", "intent_", "reconcile_", "pub_order_check")


def scan_secret(path):
    try:
        with open(path, "r", errors="ignore") as fh:
            txt = fh.read()
    except Exception:
        return None
    for p in SECRET_PATTERNS:
        if p.search(txt):
            return p.pattern
    return None


def sums(paths, rel_to):
    out = []
    for p in paths:
        out.append(f"{H.sha256_file(p)}  {os.path.relpath(p, rel_to)}")
    return "\n".join(sorted(out, key=lambda x: x.split("  ", 1)[1])) + "\n"


def files_under(d):
    return [os.path.join(dp, f) for dp, _dn, fs in os.walk(d) for f in sorted(fs)]


def scan_map(cfg, campaign, ws, P):
    """(path, kind, tmpdir) of the ID -> key map for the pinned leak scan.  Never opens the SIGMA seal."""
    opened = os.path.join(P["sealed"], "opened_map.json")              # written by the final verdict (verdict due)
    if os.path.exists(opened):
        return opened, "opened map (SIGMA opened by the final verdict)", None
    tmp = tempfile.mkdtemp(prefix=".s6_scanmap_", dir=P["sealed"])
    os.chmod(tmp, 0o700)
    psi = H.load_psi_checked(cfg, campaign)
    m = {"circuits": dict(psi["circuits"])}
    t = H.targets_job(campaign)
    tids = [str(p["id"]) for p in H.job_by_name(campaign, t)["pubs"] if p["role"] == "target"] if t else []
    bound = H.circuit_bound_keys(cfg, campaign, tids) if tids else {}  # label-invariant, operator side, no seal
    for cid, k in bound.items():
        if isinstance(k, int):
            m["circuits"][cid] = dict(role="target", key=k)
    p = os.path.join(tmp, "scan_map.json")
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump(dict(m, side="REFEREE ONLY (temporary scan map; SIGMA seal closed; deleted after the scan)"), fh)
    return p, "PSI seal + label-invariant target binding (SIGMA seal CLOSED: no verdict due)", tmp


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--record-burn", default=None, help="record that private sigma-dependent material left the operator "
                                                         "side (burns the instance); nothing else is done")
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, cpath = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    if a.record_burn is not None:
        if not cfg.get("instance"):
            raise SystemExit("REFUSED: this workspace has no re-blinded instance")
        H.instance_record(cfg, ws, "user_recorded_release", what=str(a.record_burn)[:200])
        H.say("instance BURNED (recorded in $INST/USE_LEDGER.jsonl): a new attempt needs a new re-blinded instance")
        return 0
    if not os.path.exists(os.path.join(P["publish"], "outcome.json")):
        raise SystemExit("REFUSED: package only after the final verdict or the close-out (s4g_referee.py final)")
    R = P["ret"]
    if os.path.exists(R):
        raise SystemExit(f"REFUSED: {R} exists; move it away first")
    pub, ops, sea = (os.path.join(R, d) for d in ("public", "operator_side", "referee_sealed"))
    plan = []
    for dp, _dn, fs in os.walk(P["operator"]):
        for f in sorted(fs):
            src = os.path.join(dp, f)
            rel = os.path.relpath(src, P["operator"])
            top = rel.split(os.sep)[0]
            public = (os.sep not in rel and f.startswith(PUBLIC_OPERATOR)) or \
                (top == "probe" and f.endswith(("_report.json", "_report_offline.json", "_plan.json"))) or \
                (top == "calib" and f in ("calib_plan.json", "calib_report.json"))
            plan.append((src, os.path.join(pub if public else ops, rel)))
    for d in (P["publish"], P["handoff"]):
        for f in sorted(os.listdir(d)):
            if os.path.isfile(os.path.join(d, f)):
                plan.append((os.path.join(d, f), os.path.join(pub, f)))
    for f in sorted(os.listdir(P["sealed"])):
        if os.path.isfile(os.path.join(P["sealed"], f)):
            plan.append((os.path.join(P["sealed"], f), os.path.join(sea, f)))
    plan.append((os.path.join(ws, "run_config.json"), os.path.join(pub, "run_config.json")))
    bad = [(s, m) for s, _ in plan for m in [scan_secret(s)] if m]
    if bad:
        raise SystemExit("REFUSED: possible credential/account data in: " + "; ".join(f"{s} ({m})" for s, m in bad)
                         + "  -> delete that file from $WS (it must not exist there), re-run; rotate the API key if it "
                           "was ever written (guide 6.3)")
    for d in (pub, ops, sea):
        os.makedirs(d)
    for s, d in plan:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copyfile(s, d)
    with open(os.path.join(pub, "campaign.sha256"), "w") as fh:
        fh.write(f"{csha}  {os.path.basename(cpath)}\n")
    LS = H.rp(cfg, cfg["modules"]["leakscan"])
    if H.sha256_file(LS) != campaign["pins"][cfg["modules"]["leakscan"]]:
        raise SystemExit("REFUSED: leakscan.py differs from its pin")
    targets = [os.path.join(dp, f) for dp, _dn, fs in os.walk(pub) for f in fs
               if not f.startswith(("decode_", "kfg_", "dupblock_"))]
    out_json = os.path.join(R, "leakscan_public.json")
    smap, map_kind, tmp = scan_map(cfg, campaign, ws, P)              # never opens the SIGMA seal (S3)
    try:
        r = subprocess.run(H.launcher_cmd(cfg, a.python, LS) + ["--sealed", smap, *targets, "--json",   # v4.3: verified
                            out_json, "--rel-to", R], capture_output=True, text=True)                   # bytes (H-D8 2)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    # ------------------------------------------------------------------ sums: publishable part / private parts
    with open(os.path.join(R, "SHA256SUMS"), "w") as fh:
        fh.write(sums(files_under(pub) + [out_json], R))
    for d in (ops, sea):
        body = sums(files_under(d), d)
        with open(os.path.join(d, "SHA256SUMS"), "w") as fh:
            fh.write(body)
    # ------------------------------------------------------------------ sigma hygiene (S5)
    forbidden = H.sigma_dependent_digests(cfg, campaign, ws)
    publishable = [pub, os.path.join(R, "SHA256SUMS"), out_json]
    hyg = H.hygiene_scan(publishable, forbidden, rel_to=R)
    ev = H.events(ws)
    sigma_opened = any(e.get("step") == "sigma_seal_opened" for e in ev)
    due = H.verdict_due(campaign, ws)
    burned = H.instance_burn_reasons(cfg["instance"]) if cfg.get("instance") else []
    rep = dict(format="r6-return-sigma-hygiene/1", time_utc=H.now_utc(), campaign_sha256=csha,
               publishable=["public/", "SHA256SUMS", "leakscan_public.json", "sigma_hygiene.json"],
               private=["operator_side/ (own SHA256SUMS)", "referee_sealed/ (own SHA256SUMS)"],
               verdict_due=due, sigma_seal_opened=sigma_opened, sigma_opened_only_with_verdict_due=(not sigma_opened) or due,
               leakscan_map=map_kind, leakscan_exit=r.returncode,
               instance=None if not cfg.get("instance") else dict(burned=bool(burned), n_burn_records=len(burned),
                                                                  reusable_for_a_new_attempt=not burned),
               hygiene=dict(n_files=hyg["n_files"], n_forbidden_values=hyg["n_forbidden_values"],
                            n_findings=hyg["n_findings"], findings=hyg["findings"],
                            note="forbidden = every unsalted sigma-dependent digest of the operator / referee side "
                                 "(hwlib.sigma_dependent_digests); searched as full value and as >= 12-hex prefix"))
    H.dump_json(rep, os.path.join(R, "sigma_hygiene.json"))
    ok = r.returncode == 0 and hyg["n_findings"] == 0 and rep["sigma_opened_only_with_verdict_due"]
    H.event(ws, "package", leakscan_exit=r.returncode, hygiene_findings=hyg["n_findings"], sigma_opened=sigma_opened,
            verdict_due=due)
    H.instance_record(cfg, ws, "package", hygiene_findings=hyg["n_findings"], leakscan_exit=r.returncode)
    n = len(files_under(R))
    H.say(f"package {R}: {n} files; leakscan exit {r.returncode} "
          f"({'clean' if r.returncode == 0 else 'FINDINGS: see leakscan_public.json'}); sigma hygiene "
          f"{hyg['n_findings']} finding(s) over {hyg['n_forbidden_values']} forbidden values")
    H.say(f"  SIGMA seal: {'opened by the final verdict' if sigma_opened else 'CLOSED'} (verdict due: {due}); leak-scan "
          f"map: {map_kind}")
    if cfg.get("instance"):
        H.say("  instance: " + ("BURNED -- a new attempt needs a NEW re-blind" if burned else
                                "not burned -- reusable for a new attempt (guide section 2); keep operator_side/ and "
                                "referee_sealed/ private (publishing them burns it: --record-burn)"))
    H.say("  publish ONLY: return/public/, return/SHA256SUMS, return/leakscan_public.json, return/sigma_hygiene.json")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
