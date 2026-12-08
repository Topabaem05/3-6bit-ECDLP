"""check_user_package.py -- guide step 0.6: is THIS directory the one user package the frozen registration pins?

  r6py $PKG/tools/check_user_package.py --registration $REG --registration-sha256 <sha256 read back from the PUBLIC record>

Checks (M4H decision H-D8 item 4; V-eval5 P1 / B1 / G1 / G7), all before any other guide step:
  R1  the registration file has the sha256 given (and the one in its .sha256 record next to it, when that file exists)
  R2  the registration names THIS directory as the operator package (operator_chain.package) and every chain path it
      registers (modules, probe circuits, re-blind rule / tool / checker, rule module, guide documents) lies inside it
  R3  every regular file of this directory is pinned by the registration with the same sha256, and every pin inside
      this directory exists -- a stale or edited copy (for example w14_campaign_v4_2/package) is refused
  R4  no __pycache__ directory, no .pyc / .pyo file, no symbolic link, no other file type in this directory
  R5  this Python runs isolated (-I) without writing bytecode (-B) and with a pycache prefix (the r6py function)
--show also prints the registered numbers the guide refers to (caps, tolerances, required remaining allowance, probe
rules, placement filters and simulated region, usage re-reads, windows, version pins, job tag prefix): the guide's
tables quote the v4.3.2 baseline values; THIS output is authoritative for the registration given.
Prints PACKAGE OK or PACKAGE REFUSED with the reasons; exit 0 / 1.  Standard library only; reads no sealed file,
contacts nothing, writes nothing.
"""
import argparse
import hashlib
import json
import os
import re
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)


def find_r6(start):
    p = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(p, "w11_campaign_v4", "campaign_v4.json")) and \
                os.path.isdir(os.path.join(p, "w10_tools")):
            return p
        q = os.path.dirname(p)
        if q == p:
            raise SystemExit("PACKAGE REFUSED: research/r6_m4_redesign not found above this package")
        p = q


def sha_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def registered_paths(c):
    """Every chain path the registration names (relative to r6_m4_redesign)."""
    oc = c.get("operator_chain") or {}
    out = {}
    for k, v in (oc.get("modules") or {}).items():
        out[f"operator_chain.modules.{k}"] = v.get("file")
    pc = (oc.get("settings") or {}).get("probe_circuits") or {}
    if pc.get("dir"):
        out["operator_chain.settings.probe_circuits.dir"] = pc["dir"]
    for k in ("rule_file", "tool", "checker"):
        v = (oc.get("reblind") or {}).get(k)
        if v:
            out[f"operator_chain.reblind.{k}"] = v
    for k in ("rule_file", "tool_file", "check_file"):
        v = (c.get("reblind_derivation") or {}).get(k)
        if v:
            out[f"reblind_derivation.{k}"] = v
    v = ((c.get("theory") or {}).get("v4_2_rule_note") or {}).get("note_file")
    if v:
        out["theory.v4_2_rule_note.note_file"] = v
    for blk in ("duplicate_key_block", "randomisation_statistic", "outcome_table"):
        code = (c.get(blk) or {}).get("code")
        if code:
            out[f"{blk}.code"] = str(code).split(":")[0].strip()
    for k in (oc.get("documents") or {}):
        out[f"operator_chain.documents.{k}"] = os.path.join(oc.get("package", ""), k)
    for k in ("tool", "env_helper"):
        v = (oc.get("package_check") or {}).get(k)
        if v:
            out[f"operator_chain.package_check.{k}"] = v
    v = (oc.get("integrity") or {}).get("launcher")
    if v:
        out["operator_chain.integrity.launcher"] = v
    v = (c.get("calibration_prejob") or {}).get("module_file")
    if v:
        out["calibration_prejob.module_file"] = v
    return out


def show(c):
    """The registered numbers the guide refers to (read from the registration, nothing computed)."""
    b, oc = c.get("budget") or {}, c.get("operator_chain") or {}
    st = oc.get("settings") or {}
    caps = dict(b.get("caps") or {})
    for j in c.get("jobs") or []:
        caps.setdefault(j["name"], j.get("max_execution_time_s"))
    out = dict(caps_s=caps, reserves_s=b.get("reserves"), tolerance_s=b.get("tolerance_s"),
               p2_tolerance_s=b.get("p2_tolerance_s"), hard_limit_s=b.get("limit_s"), allowance_s=b.get("allowance_s"),
               capB_min_s=b.get("capB_min_s"), allowance_window_days=b.get("allowance_window_days"),
               required_remaining_s=(b.get("minimum_remaining_allowance_s") or {}).get("by_declared_probe_set"),
               probe_jobs=st.get("probe_jobs"), probe_rules=oc.get("probe_rules"), layout=st.get("layout"),
               transpile=st.get("transpile"), usage_reads=st.get("usage"), windows_h=st.get("windows_h"),
               runtime=st.get("runtime"), job_tags=st.get("job_tags"), sampler=st.get("sampler"))
    print("REGISTERED NUMBERS (authoritative; the guide's tables quote v4.3.2 baseline values):")
    print(json.dumps(out, indent=1, ensure_ascii=False, sort_keys=True))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--registration", required=True)
    ap.add_argument("--registration-sha256", required=True, help="sha256 READ BACK from the public record")
    ap.add_argument("--show", action="store_true", help="also print the registered numbers the guide refers to")
    a = ap.parse_args(argv)
    R6 = find_r6(PKG)
    pkg_rel = os.path.relpath(PKG, R6)
    P = []
    # R1
    want = a.registration_sha256.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", want):
        raise SystemExit("PACKAGE REFUSED: --registration-sha256 must be 64 hex digits")
    reg = os.path.abspath(os.path.expanduser(a.registration))
    got = sha_file(reg)
    if got != want:
        P.append(f"R1 registration sha256 {got} != the value given {want}")
    side = reg[:-5] + ".sha256" if reg.endswith(".json") else None
    if side and os.path.exists(side):
        rec = open(side).read().split()
        if not rec or rec[0].lower() != got:
            P.append(f"R1 {os.path.basename(side)} does not record the registration's sha256")
    c = json.load(open(reg))
    pins = c.get("pins") or {}
    # R2
    oc = c.get("operator_chain") or {}
    if oc.get("package") != pkg_rel:
        P.append(f"R2 the registration's operator package is {oc.get('package')!r}, not this directory {pkg_rel!r} "
                 "(use the registered package only)")
    for k, v in registered_paths(c).items():
        if not v or not (v == pkg_rel or v.startswith(pkg_rel + "/")):
            P.append(f"R2 {k} = {v!r} lies outside this package")
    # R3 + R4
    seen = set()
    n_files = 0
    for dp, dn, fs in os.walk(PKG, followlinks=False):
        for d in list(dn):
            full = os.path.join(dp, d)
            if d == "__pycache__":
                P.append(f"R4 bytecode directory {os.path.relpath(full, R6)} (delete it; run only through r6py)")
            if os.path.islink(full):
                P.append(f"R4 symbolic link {os.path.relpath(full, R6)}")
                dn.remove(d)
        for f in fs:
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, R6)
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
                P.append(f"R4 not a regular file: {rel}")
                continue
            if f.endswith((".pyc", ".pyo")):
                P.append(f"R4 bytecode file {rel}")
                continue
            n_files += 1
            seen.add(rel)
            pin = pins.get(rel)
            if pin is None:
                P.append(f"R3 file not pinned by the registration: {rel}")
            elif sha_file(full) != pin:
                P.append(f"R3 file differs from its pin: {rel}")
    for k in pins:
        if k.startswith(pkg_rel + "/") and k not in seen:
            P.append(f"R3 pinned file missing from this package: {k}")
    # R5
    fl = sys.flags
    pfx = getattr(sys, "pycache_prefix", None)
    if not (fl.isolated and fl.dont_write_bytecode and pfx):
        P.append("R5 run this check (and every guide command) through r6py: python -I -B -X pycache_prefix=<empty dir> "
                 f"(now isolated={fl.isolated}, dont_write_bytecode={fl.dont_write_bytecode}, "
                 f"pycache_prefix={pfx!r})")
    elif os.path.isdir(pfx) and os.listdir(pfx):
        P.append(f"R5 pycache_prefix directory {pfx} is not empty ({len(os.listdir(pfx))} entries; must stay empty)")
    print(f"package      : {PKG}")
    print(f"registration : {reg}  sha256 {got}  revision {c.get('revision')}  amendment {c.get('amendment_revision')}")
    print(f"files        : {n_files} regular files checked against {sum(1 for k in pins if k.startswith(pkg_rel + '/'))} "
          "pins of this package")
    if P:
        print("PACKAGE REFUSED:")
        for p in P[:60]:
            print("  - " + p)
        if len(P) > 60:
            print(f"  ... {len(P) - 60} more")
        return 1
    print("PACKAGE OK: this is the registered user package; every file equals its pin; no bytecode")
    if a.show:
        show(c)
    return 0


if __name__ == "__main__":
    sys.exit(main())
