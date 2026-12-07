"""s6_package.py -- guide step 6: assemble the return package for the paper, with SHA256SUMS and a leak scan.

Usage (only AFTER the final verdict):
  $PY -I s6_package.py --ws $WS

Layout of $WS/return/:
  public/          registration hash, run config, preflight, backend checks, calibration snapshots, layout choice,
                   probe reports, audit receipts, job records (job ids, caps, usage, options), shots_<job>.json,
                   decode_<job>.json, commitments, gate summary, outcome.json (ID-free, per target sorted by key)
  operator_side/   ISA QASM/QPY + isa_manifest.json (per-ID circuit hashes), raw IBM results, plans, analyst logs
  referee_sealed/  audit_<job>.json, referee_gate_*.json, referee_final.json (pair IDs with keys)
  SHA256SUMS       sha256 of every file above
Refuses to package a file that looks like a credential or account identifier (API key / token fields, instance CRN,
qiskit-ibm.json).  Runs the PINNED leakscan.py on public/ (decode files excluded: they pair IDs with CERTIFIED keys
by design) with the sealed map as input; any finding blocks the package.
"""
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
        raise SystemExit("REFUSED: package only after the final referee verdict (s4g_referee.py final)")
    R = P["ret"]
    if os.path.exists(R):
        raise SystemExit(f"REFUSED: {R} exists; move it away first")
    pub, ops, sea = (os.path.join(R, d) for d in ("public", "operator_side", "referee_sealed"))
    for d in (pub, ops, sea):
        os.makedirs(d)
    plan = []
    op = P["operator"]
    for f in sorted(os.listdir(op)):
        src = os.path.join(op, f)
        if os.path.isdir(src):
            continue
        if f.startswith(("preflight", "backend", "backends_", "calib_", "layout_choice", "audit_receipt_", "job_",
                         "next_cap_")):
            plan.append((src, os.path.join(pub, f)))
        else:
            plan.append((src, os.path.join(ops, f)))
    for f in sorted(os.listdir(P["probe"])):
        src = os.path.join(P["probe"], f)
        if f.endswith(("_report.json", "_report_offline.json", "_plan.json", "_record.json")):
            plan.append((src, os.path.join(pub, "probe", f)))
        else:
            plan.append((src, os.path.join(ops, "probe", f)))
    for f in sorted(os.listdir(P["isa"])):
        plan.append((os.path.join(P["isa"], f), os.path.join(ops, "isa", f)))
    # w13 (v4.1): calibration pre-job (outside the campaign; no key): plan / record / report public, ISA files and the
    # raw result operator side
    cdir = os.path.join(op, "calib")
    if os.path.isdir(cdir):
        for dp, _dn, fs in os.walk(cdir):
            for f in sorted(fs):
                src = os.path.join(dp, f)
                rel = os.path.relpath(src, cdir)
                dst = pub if f in ("calib_plan.json", "calib_record.json", "calib_report.json") else ops
                plan.append((src, os.path.join(dst, "calib", rel)))
    for d in (P["publish"], P["handoff"]):
        for f in sorted(os.listdir(d)):
            plan.append((os.path.join(d, f), os.path.join(pub, f)))
    for f in sorted(os.listdir(P["sealed"])):
        plan.append((os.path.join(P["sealed"], f), os.path.join(sea, f)))
    plan.append((os.path.join(ws, "run_config.json"), os.path.join(pub, "run_config.json")))
    bad = [(s, m) for s, _ in plan for m in [scan_secret(s)] if m]
    if bad:
        shutil.rmtree(R)
        raise SystemExit("REFUSED: possible credential/account data in: " + "; ".join(f"{s} ({m})" for s, m in bad))
    for s, d in plan:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copyfile(s, d)
    with open(os.path.join(pub, "campaign.sha256"), "w") as fh:
        fh.write(f"{csha}  {os.path.basename(cpath)}\n")
    # leak scan of the public part (pinned scanner, sealed map as input; decode files excluded by design)
    LS = H.rp(cfg, cfg["modules"]["leakscan"])
    if H.sha256_file(LS) != campaign["pins"][cfg["modules"]["leakscan"]]:
        raise SystemExit("REFUSED: leakscan.py differs from its pin")
    targets = [os.path.join(dp, f) for dp, _dn, fs in os.walk(pub) for f in fs if not f.startswith("decode_")]
    out_json = os.path.join(R, "leakscan_public.json")
    r = subprocess.run([a.python, "-I", LS, "--sealed", H.rp(cfg, cfg["sealed"]), *targets, "--json", out_json,
                        "--rel-to", R], capture_output=True, text=True)
    sums = []
    for dp, _dn, fs in os.walk(R):
        for f in sorted(fs):
            p = os.path.join(dp, f)
            sums.append(f"{H.sha256_file(p)}  {os.path.relpath(p, R)}")
    with open(os.path.join(R, "SHA256SUMS"), "w") as fh:
        fh.write("\n".join(sorted(sums, key=lambda s: s.split("  ", 1)[1])) + "\n")
    H.say(f"package {R}: public {sum(1 for _ in os.walk(pub))} dirs, files total {len(sums)}; leakscan exit "
          f"{r.returncode} ({'clean' if r.returncode == 0 else 'FINDINGS: see leakscan_public.json'})")
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
