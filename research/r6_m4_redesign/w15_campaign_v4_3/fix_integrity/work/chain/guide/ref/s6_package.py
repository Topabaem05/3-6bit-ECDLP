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
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.realpath(__file__)), "verified_run.py"), _os.path.realpath(__file__)] + _sys.argv[1:])
import argparse
import os
import re
import shutil
import subprocess
import sys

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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("--python", default=sys.executable)
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, cpath = H.load_campaign(cfg)
    P = H.ws_paths(ws)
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
    opened = os.path.join(P["sealed"], "opened_map.json")             # fix F9: written by the final verdict
    if not os.path.exists(opened):
        H.dump_json(dict(H.merged_map(H.load_psi_checked(cfg, campaign), H.load_sigma_checked(cfg, campaign, ws)),
                         side="REFEREE ONLY (opened after the final verdict / close-out)"), opened)
    r = subprocess.run(H.launcher_cmd(cfg, a.python, LS) + ["--sealed", opened, *targets, "--json",   # v4.3: verified
                        out_json, "--rel-to", R], capture_output=True, text=True)                 # bytes (H-D8 2)
    sums = []
    for dp, _dn, fs in os.walk(R):
        for f in sorted(fs):
            p = os.path.join(dp, f)
            sums.append(f"{H.sha256_file(p)}  {os.path.relpath(p, R)}")
    with open(os.path.join(R, "SHA256SUMS"), "w") as fh:
        fh.write("\n".join(sorted(sums, key=lambda s: s.split("  ", 1)[1])) + "\n")
    H.event(ws, "package", leakscan_exit=r.returncode)
    H.say(f"package {R}: {len(sums)} files; leakscan exit {r.returncode} "
          f"({'clean' if r.returncode == 0 else 'FINDINGS: see leakscan_public.json'})")
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
