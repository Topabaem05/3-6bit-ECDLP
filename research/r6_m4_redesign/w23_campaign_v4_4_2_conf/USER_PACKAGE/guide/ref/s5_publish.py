"""s5_publish.py -- publication helper (guide section 0.3): what to publish when, staging, and READ-BACK verification.

The place is the USER's choice (U-3), one of two concrete options:
  option 1  a public GitHub gist (one gist per attempt; every edit is a time-stamped revision)
  option 2  a public repository of the user's choice, cloned OUTSIDE the research repository (one directory per attempt;
            every commit is time-stamped; read back through the commit-pinned raw URL)
Usage:
  r6py $G/s5_publish.py --ws $WS list                          # artefacts due now + exact commands for both options
  r6py $G/s5_publish.py --ws $WS stage --to <dir outside $WS and outside the research repository>
  r6py $G/s5_publish.py --ws $WS readback --downloaded $RB/<file>                     # $RB outside $WS and $INST
  r6py $G/s5_publish.py readback-instance --instance $INST --downloaded $RB0/<file>   # BEFORE s0_preflight (no $WS yet)
readback-instance (v4.3, V-eval5 G5 / m1): the four public files of a re-blinded instance are published right after
re-blinding, before any workspace exists; the download is compared with $INST/public/<file> and, for the derived
registration, the value for `s0_preflight.py --campaign-sha256` is printed.  The download directory ($RB0) must be
outside $INST, the research repository and every git work tree.
readback compares the sha256 of the copy DOWNLOADED from the public place with the local publish/ file and prints the
value (or the --public-file argument) that the next step needs.  Nothing here uploads, downloads or calls IBM; the user
runs the printed gh / git / curl commands.
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402

# (file in $WS/publish, moment, which later step reads it back)
TABLE = [
    ("RUN_FILES.sha256", "after s0_preflight, before the first QPU job", "--public-run-files <sha256 of the download>"),
    ("probe_declaration.json", "before probe P1", "record only"),
    ("probe_P1.json", "after P1 (before PRE)", "record only"),
    ("probe_P1b.json", "after P1b, if declared", "record only"),
    ("probe_P2.json", "after P2, if declared", "record only"),
    ("calib_report.json", "after the pre-job verdict, before Job A", "record only"),
    ("shots_PRE.sha256", "with calib_report.json", "record only"),
    ("shots_A.sha256", "after Job A's export, before the analysis", "--public-file (refetch / gate / final)"),
    ("commitments_A.txt", "after the analysis of A, BEFORE the gate", "--public-file (gate / final)"),
    ("refetch_A.json", "after the referee's re-fetch of A (export fidelity), before the gate", "record only (v4.3+)"),
    ("gate_A.json", "after the gate, before Job B", "record only"),
    ("shots_B.sha256", "after Job B's export", "--public-file (refetch / final)"),
    ("submission_B.json", "with shots_B.sha256", "--public-file (verify / refetch / final / open)"),
    ("commitments_B.txt", "after the analysis of B, BEFORE the final verdict", "--public-file (final)"),
    ("refetch_B.json", "after the referee's re-fetch of B (export fidelity), before the final verdict",
     "record only (v4.3+)"),
    ("dupblock_B.json", "written by `final` before unsealing; publish with outcome.json", "record only"),
    ("outcome.json", "after the final verdict (or the close-out)", "record only"),
    ("PUB_ORDER_B.opening.json", "after the final verdict", "record only"),
]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", default=None)
    ap.add_argument("cmd", choices=["list", "stage", "readback", "readback-instance"])
    ap.add_argument("--to", default=None)
    ap.add_argument("--downloaded", default=None)
    ap.add_argument("--instance", default=None, help="re-blinded instance directory (readback-instance only)")
    a = ap.parse_args(argv)
    if a.cmd == "readback-instance":
        return readback_instance(a)
    if not a.ws:
        raise SystemExit(f"REFUSED: {a.cmd} needs --ws $WS")
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    P = H.ws_paths(ws)
    run = f"r6-v442-{cfg['attempt_id']}"
    if a.cmd == "list":
        H.say(f"registration (published before preflight): sha256 {cfg['campaign_sha256']}")
        if cfg.get("instance"):                            # v4.3 (G5): the instance's public files come first
            ip = os.path.join(cfg["instance"], "public")
            for f in INSTANCE_PUBLIC:
                q = os.path.join(ip, f)
                st = f"sha256 {H.sha256_file(q)}" if os.path.exists(q) else "MISSING"
                H.say(f"  {f:<26} {st:<80} | right after re-blinding, before s0_preflight | readback-instance")
        for f, when, use in TABLE:
            p = os.path.join(P["publish"], f)
            state = f"READY sha256 {H.sha256_file(p)}" if os.path.exists(p) else "not yet"
            H.say(f"  {f:<26} {state:<80} | {when} | {use}")
        H.say("\noption 1 (public gist; the user runs):")
        H.say(f"  gh gist create --public -d \"{run}\" $WS/publish/RUN_FILES.sha256      # first file; note the gist id")
        H.say("  gh gist edit <gist-id> --add $WS/publish/<file>                         # every later file")
        H.say("  mkdir -p $RB && curl -fsSL https://gist.githubusercontent.com/<user>/<gist-id>/raw/<file> -o $RB/<file>")
        H.say("option 2 (public repository of your choice, cloned OUTSIDE the research repository):")
        H.say(f"  mkdir -p <clone>/{run} && cp $WS/publish/<file> <clone>/{run}/ && git -C <clone> add {run} && "
              f"git -C <clone> commit -m \"{run}: <file>\" && git -C <clone> push")
        H.say(f"  mkdir -p $RB && curl -fsSL https://raw.githubusercontent.com/<user>/<repo>/$(git -C <clone> rev-parse HEAD)/{run}/<file> "
              "-o $RB/<file>")
        H.say("then: r6py $G/s5_publish.py --ws $WS readback --downloaded $RB/<file>")
        return 0
    if a.cmd == "stage":
        if not a.to:
            raise SystemExit("stage needs --to <dir>")
        dst = os.path.abspath(os.path.expanduser(a.to))
        if H.inside(dst, ws) or H.inside(dst, cfg["repo_root"]):
            raise SystemExit("REFUSED: the staging directory must be outside $WS and outside the research repository")
        os.makedirs(os.path.join(dst, run), exist_ok=True)
        n = 0
        for f, _w, _u in TABLE:
            p = os.path.join(P["publish"], f)
            if os.path.exists(p):
                shutil.copyfile(p, os.path.join(dst, run, f))
                n += 1
        H.say(f"staged {n} file(s) into {os.path.join(dst, run)} (commit / gist them yourself)")
        return 0
    if not a.downloaded:
        raise SystemExit("readback needs --downloaded <file downloaded from the public place>")
    dl = os.path.abspath(os.path.expanduser(a.downloaded))
    name = os.path.basename(dl)
    local = os.path.join(P["publish"], name)
    if not os.path.exists(local):
        raise SystemExit(f"REFUSED: no local publish/{name} to compare with")
    if not os.path.isfile(dl):
        raise SystemExit(f"REFUSED: downloaded public copy not found at {dl}")
    if os.path.realpath(dl) == os.path.realpath(local):
        raise SystemExit("REFUSED: that is the local file, not the downloaded public copy")
    if os.path.samefile(dl, local):
        raise SystemExit("REFUSED: that file is hardlinked to the local file, not an independent downloaded public copy")
    if H.inside(dl, ws):
        raise SystemExit("REFUSED: download the public copy into $RB (outside $WS), not inside $WS")
    if cfg.get("instance") and H.inside(dl, cfg["instance"]):
        raise SystemExit("REFUSED: download the public copy into $RB (outside $INST), not inside $INST")
    s_dl, s_lo = H.sha256_file(dl), H.sha256_file(local)
    if s_dl != s_lo:
        raise SystemExit(f"READ-BACK FAILED: the public copy of {name} differs from the local file "
                         f"({s_dl} != {s_lo}); do not continue until the public copy is right")
    H.event(ws, "readback", file=name, sha256=s_dl)
    H.say(f"READ-BACK OK: {name} sha256 {s_dl}")
    if name == "RUN_FILES.sha256":
        H.say(f"  next steps take: --public-run-files {s_dl}")
    elif (name.startswith(("commitments_", "shots_")) and name not in ("shots_PRE.sha256",)) or \
            (name.startswith("submission_") and name.endswith(".json")):
        H.say(f"  referee steps take: --public-file {dl}")
    else:
        H.say("  record only (no later step reads this value)")
    return 0


INSTANCE_PUBLIC = ("campaign_reblinded.json", "analyst_view.json", "analyst_allowlist.json", "COMMITMENTS.txt")


def readback_instance(a):
    """v4.3 (V-eval5 REHEARSE m1 / G5): read-back check of the re-blinded instance's public files (no $WS yet)."""
    if not a.instance or not a.downloaded:
        raise SystemExit("readback-instance needs --instance $INST --downloaded $RB0/<file>")
    inst = os.path.abspath(os.path.expanduser(a.instance))
    dl = os.path.abspath(os.path.expanduser(a.downloaded))
    name = os.path.basename(dl)
    if name not in INSTANCE_PUBLIC:
        raise SystemExit(f"REFUSED: {name} is not one of the instance's public files {list(INSTANCE_PUBLIC)}")
    if H.inside(dl, inst):
        raise SystemExit("REFUSED: that file lies inside $INST; download the public copy to $RB0 (outside $INST)")
    probs = H.outside_repo_problems(dl, H.REPO_DEFAULT)
    if probs:
        raise SystemExit("REFUSED: " + "; ".join(probs))
    local = os.path.join(inst, "public", name)
    if not os.path.exists(local):
        raise SystemExit(f"REFUSED: no {local} (is --instance the reblind_v4x output directory?)")
    if not os.path.isfile(dl):
        raise SystemExit(f"REFUSED: downloaded public copy not found at {dl}")
    if os.path.samefile(dl, local):
        raise SystemExit("REFUSED: that file is hardlinked to the local file, not an independent downloaded public copy")
    s_dl, s_lo = H.sha256_file(dl), H.sha256_file(local)
    if s_dl != s_lo:
        raise SystemExit(f"READ-BACK FAILED: the public copy of {name} differs from $INST/public/{name} "
                         f"({s_dl} != {s_lo}); do not continue until the public copy is right")
    H.say(f"READ-BACK OK: {name} sha256 {s_dl}")
    if name == "campaign_reblinded.json":
        inst_rec = H.load_json(os.path.join(inst, "INSTANCE.json"))
        if inst_rec.get("derived_sha256") != s_dl:
            raise SystemExit("REFUSED: INSTANCE.json names another derived registration sha256")
        H.say(f"  s0_preflight.py takes: --campaign-sha256 {s_dl}")
    else:
        H.say("  record only (s0_preflight / derive_check check it against the derived registration)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
