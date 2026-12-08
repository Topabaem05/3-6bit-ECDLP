"""s0_preflight.py -- guide step 1.4: BUILD, VALIDATE and FIX the run configuration of one attempt ($WS), then hash every
run file into $WS/publish/RUN_FILES.sha256 (publish it before any data).

Usage (hardware: a RE-BLINDED instance made by secrets/reblind_v4x.py right before the run; V-eval4 C4):
  $PY -I s0_preflight.py --ws $WS --instance $INST --campaign-sha256 <sha256 of the derived registration, read back
        from the PUBLIC record> [--account-name r6-open] [--prior-attempt-ws <earlier $WS> ...]
Rehearsal only (submits only to the stub runtime; guide 1.2; the stub is put on sys.path by rehearsal_v44.py or by
the `r6stub` function that `rehearsal_v44.py --phase stubenv` prints):
  $PY -I -B s0_preflight.py --ws $WS --rehearsal --instance $RH/inst --campaign-sha256 HEX      # re-blinded rehearsal
  $PY -I -B s0_preflight.py --ws $WS --rehearsal --campaign F --campaign-sha256 HEX --seed-file F [--sealed-map F]
Re-check an existing workspace (no change):
  $PY -I s0_preflight.py --ws $WS --recheck

There is no template to fill: every path and number is derived from the registration (and the instance).  The
configuration is validated BEFORE anything is written; an existing run_config.json is never replaced -- a different
configuration needs a NEW workspace (one workspace = one attempt).  Checks: workspace outside the repository and any
git work tree; started through verified_run.py with no bytecode, link, extra file or pin difference in the
package and no bytecode in the workspace or the instance (v4.3, H-D8 item 2); versions (hardware:
qiskit-ibm-runtime = registered pin, qiskit = registered version); registration
sha256; v4.x blocks; budget parse (budget_v44); every module pin; hardened-audit pins (C2); analyst view and
allow-list sha256 = registration; operator manifest = registration binding (an instance: its SALTED commitment,
fix F8); every delivered circuit = manifest; pre-job and probe circuits; PSI seal, SIGMA seal and Job B seed OUTSIDE
the repository with mode 0600 (hardware; fix F9: the SIGMA seal is only checked for presence and mode here, never
opened); the pinned derive_check.py in modes public + psi + operator (never sigma); earlier attempts of the same
registration inside the registered allowance window (budget.allowance_window_days, fix F6; their counted usage enters
rule H).  Prints counts only (no ID, no key).
w15 FIXER sigma (V-eval5 H2-f; THEOREM_v4_2 B4 requirements 3, 6): operator/preflight.json and RUN_FILES.sha256 hold
the run-file inventory in PUBLIC form only (S1: the operator manifest as its salted commitment, no plain hash of it and
no digest over one; preflight.json is published in every return package, also of a stopped attempt).  INSTANCE REUSE
RULE (S4): a NEW workspace on an instance is refused when the instance is BURNED -- its USE_LEDGER.jsonl (or an earlier
workspace of the same derived registration given by --prior-attempt-ws) records that the SIGMA seal was opened or that
sigma-dependent material left the operator side (targets-job submission intent, user-recorded release); the next
attempt then needs a NEW re-blind.  An unburned instance (attempt stopped before Job B, closed out without SIGMA) may be
reused; the new attempt is recorded in the ledger.
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import importlib
import json
import os
import platform
import secrets
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402

BOOT = globals().get("__r6_verified__")          # set by verified_run.py (v4.3, H-D8 item 2)


def versions():
    out = dict(python=sys.version.split()[0], platform=platform.platform())
    for m in ("qiskit", "numpy", "qiskit_aer", "qiskit_qasm3_import", "qiskit_ibm_runtime"):
        try:
            mod = importlib.import_module(m)
            out[m] = getattr(mod, "__version__", "present")
            if m == "qiskit_ibm_runtime" and getattr(mod, "__r6_stub__", False):
                out[m] = "STUB " + str(out[m])
        except Exception:
            out[m] = None
    return out


def _abs(p):
    return os.path.abspath(os.path.expanduser(p))


def _rel_or_abs(path):
    a = _abs(path)
    return os.path.relpath(a, H.R6_DEFAULT) if H.inside(a, H.R6_DEFAULT) else a


def build_config(a, ws):
    campaign_path = None
    inst = None
    if a.instance:
        idir = _abs(a.instance)
        inst = H.load_json(os.path.join(idir, "INSTANCE.json"))
        if inst.get("format") != "r6-reblind-v4x-instance/2":
            raise SystemExit("REFUSED: not a reblind_v4x v2 instance directory (v1 instances published an unsalted "
                             "operator-manifest hash: derive a new instance with the registered tool)")
        campaign_path = os.path.join(idir, inst["derived_registration"])
    else:
        if not a.campaign:
            raise SystemExit("REFUSED: give --instance (hardware) or --rehearsal --campaign")
        campaign_path = _abs(a.campaign)
    csha = H.parse_hex(a.campaign_sha256, "--campaign-sha256")
    campaign, _ = H.read_registration(campaign_path, csha)
    for blk in ("kf_g", "job_b_pub_order", "calibration_prejob"):
        if not (campaign.get(blk) or {}).get("enabled"):
            raise SystemExit(f"REFUSED: registration has no enabled {blk} block (chain R v4.4 needs a v4.x registration)")
    mods = H.module_paths(campaign)
    cfg = dict(format=H.CONFIG_FORMAT, chain=H.CHAIN, created_utc=H.now_utc(), rehearsal=bool(a.rehearsal),
               r6_dir=H.R6_DEFAULT, repo_root=H.REPO_DEFAULT, package=H.PKG_REL, ws=ws,
               campaign=_rel_or_abs(campaign_path), campaign_sha256=csha,
               registration_revision=campaign.get("revision"), modules=mods,
               hardened_audit=dict(files=list(campaign["hardware_package"]["hardened_audit"]["files"])),
               account_name=a.account_name, attempt_id=secrets.token_hex(6))
    rb = campaign.get("reblinding")
    if inst:
        if not rb:
            raise SystemExit("REFUSED: the instance registration has no 'reblinding' block")
        idir = _abs(a.instance)
        j = lambda k: os.path.join(idir, k)  # noqa: E731
        cfg.update(instance=idir, base_registration_sha256=rb["derived_from_sha256"],
                   manifest=j(inst["operator"]["manifest"]), manifest_base=j(inst["operator"]["base"]),
                   manifest_commitment_sha256=rb["operator_manifest_commitment_sha256"],
                   manifest_secret=j(inst["operator"]["secret"]), analyst_view=j(inst["public"]["analyst_view"]),
                   allowlist=j(inst["public"]["allowlist"]), psi_map=j(inst["psi"]["map"]),
                   psi_secret=j(inst["psi"]["secret"]), pub_order_seed=j(inst["psi"]["seed"]),
                   sigma_map=j(inst["sigma"]["map"]), sigma_secret=j(inst["sigma"]["secret"]))
    else:
        if rb:
            raise SystemExit("REFUSED: a derived (re-blinded) registration needs --instance")
        view = H._pin_key_with_sha(campaign, campaign["analyst"]["analyst_view_sha256"])
        allow = H._pin_key_with_sha(campaign, campaign["analyst"]["allowlist_sha256"])
        if not a.seed_file:
            raise SystemExit("REFUSED: --seed-file (sealed Job B order seed) is required without --instance")
        cfg.update(instance=None, base_registration_sha256=csha, manifest="w8_hdirect/qasm/manifest.json",
                   manifest_base="w8_hdirect", manifest_sha256=campaign["pins"]["w8_hdirect/qasm/manifest.json"],
                   analyst_view=view, allowlist=allow,
                   sealed_map=_rel_or_abs(a.sealed_map or os.path.join(H.R6_DEFAULT,
                                                                        "w8_hdirect/referee_sealed/sealed_manifest.json")),
                   pub_order_seed=_abs(a.seed_file))
    return cfg, campaign


def validate(cfg, campaign, ws, a):
    """Every problem that would stop a later step, found before anything is written."""
    P = []
    for k, v in cfg.items():
        if isinstance(v, str) and "<" in v and ">" in v:
            P.append(f"placeholder in {k}")
    P += H.outside_repo_problems(ws, cfg["repo_root"])
    try:
        BV = H._exec_verified(H.rp(cfg, cfg["modules"]["budget_v44"]),
                              H.module_sha(campaign, "budget_v44", cfg["modules"]["budget_v44"]) or
                              H.sha256_file(H.rp(cfg, cfg["modules"]["budget_v44"])), "pf_budget_v44")
        R = BV.rules(campaign)
    except Exception as exc:
        return P + [f"budget block not usable: {exc}"], None, None
    for key, rel in cfg["modules"].items():
        if rel is None or not os.path.exists(H.rp(cfg, rel)):
            P.append(f"module {key} missing ({rel})")
            continue
        sha = H.module_sha(campaign, key, rel)
        if sha is None and key not in ("budget_v44", "referee_v44"):
            P.append(f"module {key} ({rel}) is not pinned by the registration")
        elif sha is not None and H.sha256_file(H.rp(cfg, rel)) != sha:
            P.append(f"module {key} differs from its registered sha256")
    for rel in cfg["hardened_audit"]["files"]:
        pin = campaign["pins"].get(rel)
        if pin is None or not os.path.exists(H.rp(cfg, rel)) or H.sha256_file(H.rp(cfg, rel)) != pin:
            P.append(f"hardened-audit file {os.path.basename(rel)} missing / not pinned / differs (C2)")
    for k, want in (("analyst_view", campaign["analyst"]["analyst_view_sha256"]),
                    ("allowlist", campaign["analyst"]["allowlist_sha256"])):
        if not cfg.get(k) or not os.path.exists(H.rp(cfg, cfg[k])) or H.sha256_file(H.rp(cfg, cfg[k])) != want:
            P.append(f"{k} missing or differs from the registration")
    try:                                                   # fix F8: salted commitment for an instance
        if not os.path.exists(H.rp(cfg, cfg["manifest"])) or not H.manifest_ok(cfg):
            P.append("operator manifest missing or differs from its registration binding")
    except (Exception, SystemExit) as exc:
        P.append(f"operator manifest binding not checkable: {type(exc).__name__}")
    if not P:
        allow = H.load_json(H.rp(cfg, cfg["allowlist"]))
        names = {m["file"] for m in allow.get("fixed_members", [])}
        for need in ("analyst_v44.py", "rule_s_v4.py", "prereg_rule_s_v4.json", "kfg_v44.py", "rule_v44_guards.py",
                     "analyst_view.json"):
            if need not in names:
                P.append(f"allow-list lacks {need}")
        try:
            src = H.all_circuit_sources(cfg, campaign)
            ids = {str(p["id"]) for j in campaign["jobs"] for p in j["pubs"]}
            if not ids <= set(src):
                P.append("a registered PUB ID has no delivered circuit")
            bad = sum(1 for cid in ids if not (os.path.exists(src[cid][0]) and src[cid][1]
                                               and H.sha256_file(src[cid][0]) == src[cid][1]))
            if bad:
                P.append(f"{bad} delivered circuit(s) differ from the manifest / pins")
        except SystemExit as exc:
            P.append(str(exc))
        try:
            H.prejob_block(cfg, campaign)
            H.probe_circuits_files(cfg, campaign)
        except SystemExit as exc:
            P.append(str(exc))
    sealed_keys = ("psi_map", "psi_secret", "pub_order_seed", "sigma_map", "sigma_secret", "manifest_secret") \
        if cfg.get("instance") else ("sealed_map", "pub_order_seed")
    for k in sealed_keys:
        p = H.rp(cfg, cfg[k]) if cfg.get(k) else None
        if not p or not os.path.exists(p):
            P.append(f"{k} missing")
            continue
        if not cfg["rehearsal"]:
            P += [f"{k}: {x}" for x in H.outside_repo_problems(p, cfg["repo_root"])]
            if os.stat(p).st_mode & 0o077:
                P.append(f"{k}: file mode allows group/other access (chmod 600)")
    if not cfg["rehearsal"] and not cfg.get("instance"):
        P.append("hardware runs need a re-blinded instance (--instance; V-eval4 C4: the v4.1 IDs are exposed)")
    P += registered_run_file_problems(cfg, campaign)
    P += reblind_derivation_problems(cfg, campaign)
    P += H.integrity_problems(cfg, campaign, ws)                    # v4.3 (H-D8 item 2): bytecode, links, pins
    if not BOOT:
        P.append("not started through guide/ref/verified_run.py (python -I -B -X pycache_prefix=<empty>, "
                 "verified bytes; v4.3 H-D8 item 2)")
    st = H.settings(campaign)
    v = versions()
    if not cfg["rehearsal"]:
        rt = st["runtime"]
        got = v["qiskit_ibm_runtime"]                      # v4.3 (V-eval5 G4): say what is wrong and what to do
        if isinstance(got, str) and got.startswith("STUB "):
            P.append(f"the imported qiskit_ibm_runtime is the rehearsal STUB (it reports {got[5:]}), not the real "
                     f"package: a hardware workspace needs the real qiskit-ibm-runtime {rt['pin']} (OPERATOR_GUIDE_KO.md section 1.1); a "
                     "stub walk needs --rehearsal (OPERATOR_GUIDE_KO.md section 1.2 (d))")
        elif got is None:
            P.append(f"qiskit-ibm-runtime is not installed in this Python ({sys.executable}): install the registered "
                     f"pin {rt['pin']} in the operating venv (OPERATOR_GUIDE_KO.md section 1.1)")
        elif not H._semver_ge(got, (0, 52)):
            P.append(f"qiskit-ibm-runtime {got} installed does not satisfy the registered pin {rt['pin']} "
                     "(>= 0.52.0; OPERATOR_GUIDE_KO.md section 1.1)")
        if v["qiskit"] != rt["qiskit"]:
            P.append(f"qiskit {v['qiskit']} != registered {rt['qiskit']}")
    pj = R["jobs"]
    probe_reg = st["probe_jobs"]
    for name in ("P1", "P1b", "P2"):
        if name in pj and pj[name].get("shots") is not None and \
                sum(s for _c, s in probe_reg[name]) != int(pj[name]["shots"]):
            P.append(f"probe {name}: settings shots differ from the registered budget job")
    return P, BV, R


def registered_run_file_problems(cfg, campaign):
    """w14 PART integrate fix F1.  A registration that declares operator_chain.run_files_pinned (v4.3.2) pins every
    file chain R executes or reads; each must equal its REGISTRATION pin before anything is written (RUN_FILES.sha256
    alone only fixes the files at preflight time, not against the registration)."""
    oc = campaign.get("operator_chain") or {}
    if not oc.get("run_files_pinned"):
        return []
    try:
        files = H.inventory_files(cfg, campaign)
    except (Exception, SystemExit) as exc:
        return [f"run-file inventory not computable: {exc}"]
    unpinned, differ = [], []
    for rel in files:
        if os.path.isabs(rel):
            continue                       # instance files: checked against the (derived) registration above
        pin = campaign["pins"].get(rel)
        if pin is None:
            unpinned.append(rel)
        elif not os.path.exists(H.rp(cfg, rel)) or H.sha256_file(H.rp(cfg, rel)) != pin:
            differ.append(rel)
    out = []
    if unpinned:
        out.append(f"{len(unpinned)} run file(s) not pinned by the registration (operator_chain.run_files_pinned): "
                   + ", ".join(os.path.basename(x) for x in unpinned[:6]))
    if differ:
        out.append(f"{len(differ)} run file(s) differ from their registration pin: "
                   + ", ".join(os.path.basename(x) for x in differ[:6]))
    return out


def reblind_derivation_problems(cfg, campaign):
    """w14 PART integrate fix F2.  With a registered derivation rule (block reblind_derivation): an instance must have
    been derived by the registered tool under the registered rule, and the pinned derive_check.py (modes public + psi + operator;
    never sigma, fix F9) must
    pass on it before the workspace is configured."""
    rd = campaign.get("reblind_derivation")
    rb = campaign.get("reblinding")
    if not rd:
        return []
    out = []
    for k in ("rule_file", "tool_file", "check_file"):
        rel = rd.get(k)
        pin = rd.get(k.replace("_file", "_sha256"))
        if not rel or campaign["pins"].get(rel) != pin or not os.path.exists(H.rp(cfg, rel)) or \
                H.sha256_file(H.rp(cfg, rel)) != pin:
            out.append(f"reblind_derivation.{k} missing, not pinned or differs from its pin")
    if out or not cfg.get("instance"):
        return out
    if rb.get("rule_sha256") != rd["rule_sha256"]:
        out.append("the instance was derived under an UNREGISTERED derivation rule (reblinding.rule_sha256)")
    if rb.get("tool_sha256") != rd["tool_sha256"]:
        out.append("the instance was derived by an UNREGISTERED re-blind tool (reblinding.tool_sha256)")
    try:
        RBm = H._exec_verified(H.rp(cfg, rd["tool_file"]), rd["tool_sha256"], "reblind_v4x")
        DC = H._exec_verified(H.rp(cfg, rd["check_file"]), rd["check_sha256"], "pf_derive_check")
        res = DC.check(cfg["instance"], ("public", "psi", "operator"))      # fix F9: never the SIGMA seal
        if not res.get("ok"):
            bad = sorted(k for k, v in res.items() if v is False)
            out.append("derive_check.py (modes public + psi + operator) FAILS on the instance: " + ", ".join(bad[:6]))
        _ = RBm
    except (Exception, SystemExit) as exc:
        out.append(f"derive_check.py could not run on the instance: {type(exc).__name__}: {exc}"[:300])
    return out


def prior_attempts(cfg, campaign, BV, R, dirs):
    out = []
    for d in dirs:
        d = _abs(d)
        if not os.path.exists(os.path.join(d, "run_config.json")):           # integrate fix F15: clean refusal
            raise SystemExit(f"REFUSED: --prior-attempt-ws {d} holds no run_config.json (not an attempt workspace); "
                             "nothing written")
        pc = H.load_json(os.path.join(d, "run_config.json"))
        if pc.get("base_registration_sha256") != cfg["base_registration_sha256"]:
            raise SystemExit(f"REFUSED: {d} belongs to another registration")
        lp = os.path.join(d, "operator", "ledger.json")
        led = H.load_json(lp) if os.path.exists(lp) else dict(entries=[])
        cnt, n = 0.0, 0
        for e in led["entries"]:
            if H.age_h(e["submit_time_utc"]) > 24 * H.window_days(campaign):       # integrate fix F6
                continue
            name = e["job"].split("#")[0]
            job = R["jobs"].get(name) or dict(reserve_s=float(e["cap_s"]), tol_s=R["tol"])
            if not R["jobs"].get(name, {}).get("counted_in_480", True):
                continue
            cnt += BV.counted_usage(job, e["cap_s"], e.get("usage_s"))[0]
            n += 1
        out.append(dict(ws=d, ledger_sha256=H.sha256_file(lp) if os.path.exists(lp) else None, counted_s=cnt,
                        n_entries_in_window=n))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True, help="run workspace OUTSIDE the repository (one workspace = one attempt)")
    ap.add_argument("--instance", default=None, help="reblind_v4x output directory (hardware)")
    ap.add_argument("--campaign", default=None, help="registration file (rehearsal only)")
    ap.add_argument("--campaign-sha256", default=None, help="registration sha256 READ BACK from the public record")
    ap.add_argument("--seed-file", default=None, help="sealed Job B order seed (rehearsal only)")
    ap.add_argument("--sealed-map", default=None, help="sealed ID map (rehearsal only)")
    ap.add_argument("--rehearsal", action="store_true", help="rehearsal workspace: submits only to the stub runtime")
    ap.add_argument("--account-name", default=None)
    ap.add_argument("--prior-attempt-ws", action="append", default=[], help="earlier workspace of this registration")
    ap.add_argument("--recheck", action="store_true")
    a = ap.parse_args(argv)
    ws = _abs(a.ws)
    cfg_path = os.path.join(ws, "run_config.json")
    if a.recheck:
        cfg = H.load_config(ws, verify=True)
        campaign, _, _ = H.load_campaign(cfg)
        H.say(f"RECHECK OK: configuration and {len(H.inventory(cfg, campaign, ws))} run files equal the preflight record")
        return 0
    if not a.campaign_sha256:
        raise SystemExit("REFUSED: --campaign-sha256 (read back from the public record) is required")
    probs = H.outside_repo_problems(ws, H.REPO_DEFAULT)
    if probs:
        raise SystemExit("REFUSED: " + "; ".join(probs))
    cfg, campaign = build_config(a, ws)
    problems, BV, R = validate(cfg, campaign, ws, a)
    if BV is not None and not problems:
        cfg["prior_attempts"] = prior_attempts(cfg, campaign, BV, R, a.prior_attempt_ws)
    if problems:
        H.say("PREFLIGHT REFUSED (nothing written):")
        for p in problems:
            H.say("  - " + p)
        return 1
    if not os.path.exists(cfg_path) and cfg.get("instance"):      # w15 FIXER sigma S4: instance reuse rule
        burned = H.instance_burn_reasons(cfg["instance"], cfg["campaign_sha256"],
                                         [_abs(x) for x in a.prior_attempt_ws])
        if burned:
            H.say("PREFLIGHT REFUSED (nothing written): the instance is BURNED -- " + "; ".join(burned[:4]))
            H.say("  a burned instance is never used again (THEOREM_v4_2 B4 requirement 3): make a NEW re-blinded instance "
                  "(reblind_v4x.py prepare, guide section 2) and a new $WS")
            return 1
    if os.path.exists(cfg_path):
        old = H.load_json(cfg_path)
        strip = lambda c: {k: v for k, v in c.items() if k not in ("created_utc", "attempt_id")}  # noqa: E731
        if H.canonical(strip(old)) != H.canonical(strip(cfg)):
            raise SystemExit("REFUSED: this workspace already holds a DIFFERENT configuration; a changed configuration "
                             "needs a new workspace (one workspace = one attempt; guide 1.4)")
        cfg = old
        H.say("existing run_config.json is identical (kept)")
    else:
        H.make_workspace(ws)
        H.dump_json(cfg, cfg_path)
        H.instance_record(cfg, ws, "attempt_started", reused=bool(H.instance_uses(cfg["instance"]))
                          if cfg.get("instance") else False)
    H.make_workspace(ws)
    rf = H.write_run_files(ws, cfg, campaign)
    v = versions()
    st = H.settings(campaign)
    out = dict(step="s0_preflight", time_utc=H.now_utc(), ws=ws, versions=v, rehearsal=cfg["rehearsal"],
               registration=dict(sha256=cfg["campaign_sha256"], revision=campaign.get("revision"),
                                 budget_mode=R["mode"], reblinded=bool(campaign.get("reblinding"))),
               run_files=rf, run_files_form="public (w15 FIXER sigma S1: operator manifest as salted commitment only)",
               prior_window_counted_s=sum(x["counted_s"] for x in cfg.get("prior_attempts", [])),
               settings_source="registration operator_chain" if campaign.get("operator_chain") else "chain defaults",
               runtime_pin=st["runtime"]["pin"], verified_boot=BOOT, ok=True)
    sha = H.dump_json(out, os.path.join(ws, "operator", "preflight.json"))
    H.event(ws, "preflight", ok=True, rehearsal=cfg["rehearsal"], run_files_digest=rf["digest"])
    H.say(f"workspace          : {ws} (outside the repository){'  REHEARSAL' if cfg['rehearsal'] else ''}")
    H.say(f"python / qiskit    : {v['python']} / {v['qiskit']}   aer {v['qiskit_aer']}   runtime {v['qiskit_ibm_runtime']} "
          f"(registered pin {st['runtime']['pin']})")
    H.say(f"registration       : {cfg['campaign_sha256']}  revision {campaign.get('revision')}  budget {R['mode']}  "
          f"re-blinded {bool(campaign.get('reblinding'))}")
    H.say(f"prior attempts     : {len(cfg.get('prior_attempts', []))}, counted in window "
          f"{out['prior_window_counted_s']:.1f} s")
    H.say(f"run files          : {len(rf['sha256'])} hashed; set digest {rf['digest']}")
    H.say(f"PUBLISH NOW        : publish/RUN_FILES.sha256 (sha256 {rf['publish_file_sha256']}) before any data; "
          "then pass the value READ BACK from the public copy as --public-run-files")
    H.say(f"PREFLIGHT OK  ->  {os.path.join(ws, 'operator', 'preflight.json')}  sha256 {sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
