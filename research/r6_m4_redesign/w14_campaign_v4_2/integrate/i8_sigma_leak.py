"""i8_sigma_leak.py -- w14 PART integrate, orchestrator item 1 (V-theory42 code B-1, THEOREM_v4_2 B4 requirements 6, 7)
and item 2 / 3 unit checks.  Simulation only; nothing is submitted; no credential.

  $PY -I -B i8_sigma_leak.py --base <scratch outside the repository> --out out/i8_sigma_leak.json

L1  NEGATIVE CONTROL: the ORIGINAL PART chain tool (w14_campaign_v4_2/package/secrets/reblind_v4x.py, v1, read only)
    on the frozen v4.1 registration -> the enumeration attack (tools/t_sigma_leak_enum.py, all 10! x 2! assignments)
    recovers sigma from the public files; the recovered assignment equals the instance's sealed map (compared inside
    the leak-scan code through the pinned referee loader; never printed).
L2  FIXED TOOL: the integrate tool (v2) on the v4.2 DRAFT -> the same enumeration finds nothing, no per-ID circuit
    hash is public, the tool's own leak scan reports 0 unkeyed sigma-dependent leaves; derive_check public / psi /
    operator PASS without the SIGMA seal; sigma mode PASS.
L3  TOOL LEAK SCAN NEGATIVE CONTROLS: the v2 derivation with an injected public field (a) = the v1 unsalted operator
    manifest sha256, (b) = sha256 of the canonical SIGMA map, (c) = a sigma-dependent value under a harmless name ->
    leak_scan() reports a finding for each (the tool would refuse to write); the clean derivation -> no finding.
L4  DERIVE_CHECK NEGATIVE CONTROLS on copies of the L2 instance: (a) operator_manifest_sha256 (unsalted) added to the
    public reblinding block (derived sha re-recorded) -> FAIL (extra key, unclassified hex); (b) an unsalted digest
    hidden in the registration text -> FAIL (unclassified hex); (c) the SIGMA seal changed -> sigma mode FAIL; (d) the
    PSI seal changed -> psi mode FAIL.
U1  referee_v42 / rule_v42_extras v2 NOT COMPUTED path through the referee: target_statuses_v42 with the exact
    computation forced to fail -> same statuses, block and outcome, p = NOT COMPUTED (in-process, synthetic IDs).
No ID, no key is printed or written (counts and verdicts only).
"""
import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W14 = os.path.dirname(HERE)
R6 = os.path.dirname(W14)
SEC = os.path.join(HERE, "chain", "secrets")
sys.path.insert(0, SEC)
import reblind_v4x as RB  # noqa: E402

PY = sys.executable
DRAFT = os.path.join(HERE, "campaign_v4_2_DRAFT.json")
V41 = os.path.join(R6, "w13_campaign_v4_1", "campaign_v4_1.json")
V41_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
TOOL_V1 = os.path.join(W14, "package", "secrets", "reblind_v4x.py")
ENUM = os.path.join(HERE, "tools", "t_sigma_leak_enum.py")


def run(args):
    r = subprocess.run([PY, "-I", "-B"] + args, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def enum(inst, base, name, check_sealed=False):
    jp = os.path.join(base, f"enum_{name}.json")
    rc, out = run([ENUM, "--instance", inst, "--workers", "8", "--json", jp] + (["--check-sealed"] if check_sealed else []))
    d = json.load(open(jp))
    return dict(exit=rc, sigma_recoverable=d["sigma_recoverable"], n_recovered=d["n_recovered"],
                per_id_circuit_hash_hits=d["per_id_circuit_hash_hits"],
                every_assignment_enumerated=d["every_assignment_enumerated"],
                templates={k: v["n_matches"] for k, v in d["templates"].items()},
                n_assignments=max(v["n_assignments"] for v in d["templates"].values()),
                recovered_equals_sealed=d.get("recovered_equals_sealed"), sec=d["sec"])


def dc(inst, modes):
    args = [os.path.join(SEC, "derive_check.py"), "--instance", inst]
    for m in modes:
        args += ["--mode", m]
    rc, out = run(args)
    fails = sorted(line.split(":")[0].strip() for line in out.splitlines() if line.strip().endswith(": False"))
    return dict(exit=rc, failed_checks=fails)


def rewrite_derived(inst, fn):
    p = os.path.join(inst, "public", "campaign_reblinded.json")
    D = json.load(open(p))
    fn(D)
    os.chmod(p, 0o644)
    b = RB.dump_bytes(D)
    with open(p, "wb") as fh:
        fh.write(b)
    ip = os.path.join(inst, "INSTANCE.json")
    I = json.load(open(ip))
    I["derived_sha256"] = RB.sha_b(b)
    with open(ip, "w") as fh:
        json.dump(I, fh, indent=1)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    base = os.path.abspath(a.base)
    if RB.outside_git(base):
        raise SystemExit("REFUSED: --base must be outside the repository")
    if os.path.exists(base):
        shutil.rmtree(base)
    os.makedirs(base)
    t0 = time.time()
    out = {}
    # ---------------------------------------------------------------- L1 negative control (v1 tool, read only)
    v1 = os.path.join(base, "inst_v1")
    rc, txt = run([TOOL_V1, "prepare", "--registration", V41, "--registration-sha256", V41_SHA, "--out", v1])
    out["L1_v1_tool_instance_made"] = rc == 0
    out["L1_v1_enumeration"] = enum(v1, base, "v1", check_sealed=True)
    out["L1_ok"] = bool(out["L1_v1_enumeration"]["sigma_recoverable"] and
                        out["L1_v1_enumeration"]["recovered_equals_sealed"] and
                        out["L1_v1_enumeration"]["n_recovered"] == 1)
    # ---------------------------------------------------------------- L2 fixed tool on the DRAFT
    v2 = os.path.join(base, "inst_v2")
    rc, txt = run([os.path.join(SEC, "reblind_v4x.py"), "prepare", "--registration", DRAFT, "--registration-sha256",
                   RB.sha_f(DRAFT), "--out", v2])
    out["L2_v2_instance_made"] = rc == 0
    scan = json.load(open(os.path.join(v2, "INSTANCE.json")))["leak_scan"]
    out["L2_tool_leak_scan"] = scan
    out["L2_v2_enumeration"] = enum(v2, base, "v2")
    out["L2_derive_check"] = {"+".join(m): dc(v2, m) for m in (["public"], ["psi", "operator"], ["sigma", "operator"])}
    out["L2_ok"] = bool(out["L2_v2_instance_made"] and not out["L2_v2_enumeration"]["sigma_recoverable"] and
                        out["L2_v2_enumeration"]["every_assignment_enumerated"] and
                        scan["n_unkeyed_sigma_dependent"] == 0 and
                        all(v["exit"] == 0 for v in out["L2_derive_check"].values()))
    # ---------------------------------------------------------------- L3 tool leak-scan negative controls (in process)
    inp = RB.load_inputs(os.path.abspath(DRAFT), RB.sha_f(DRAFT), RB.RULE_DEFAULT)
    dr = RB.draw(inp)
    clean = RB.derive(inp, dr)
    f0, s0 = RB.leak_scan(inp, dr, clean)
    orig_derive = RB.derive

    def injected(field_fn):
        def d2(inp_, dr_):
            o = orig_derive(inp_, dr_)
            D = copy.deepcopy(o["D"])
            D["reblinding"]["x_injected"] = field_fn(o)
            o["D"], o["D_b"] = D, RB.dump_bytes(D)
            o["public"]["public/campaign_reblinded.json"] = o["D_b"]
            return o
        return d2
    neg = {}
    for name, fn in (("v1_unsalted_operator_manifest_sha256", lambda o: RB.sha_b(o["operator"]["operator/manifest.json"])),
                     ("sha256_canonical_sigma_map", lambda o: RB.sha_b(RB.canonical(json.loads(
                         o["sigma"]["referee_sigma/sigma_map.json"].decode())))),
                     ("sigma_dependent_value_harmless_name", lambda o: sum(k * i for i, (nid, (r, k)) in enumerate(
                         sorted(o["assign"].items())) if r == "target"))):
        RB.derive = injected(fn)
        try:
            o = RB.derive(inp, dr)
            f, s_ = RB.leak_scan(inp, dr, o)
        finally:
            RB.derive = orig_derive
        neg[name] = dict(n_findings=len(f), detected=bool(f), unkeyed=s_["n_unkeyed_sigma_dependent"])
    out["L3_clean"] = dict(n_findings=len(f0), scan=s0)
    out["L3_negative_controls"] = neg
    out["L3_ok"] = bool(not f0 and all(v["detected"] for v in neg.values()))
    # ---------------------------------------------------------------- L4 derive_check negative controls (copies)
    l4 = {}
    c1 = os.path.join(base, "inst_v2_l4a")
    shutil.copytree(v2, c1)
    rewrite_derived(c1, lambda D: D["reblinding"].__setitem__(
        "operator_manifest_sha256", RB.sha_f(os.path.join(c1, "operator", "manifest.json"))))
    l4["a_unsalted_manifest_hash_in_block"] = dc(c1, ["public"])
    c2 = os.path.join(base, "inst_v2_l4b")
    shutil.copytree(v2, c2)
    rewrite_derived(c2, lambda D: D.__setitem__("title", D["title"] + " " + RB.sha_f(
        os.path.join(c2, "operator", "manifest.json"))))
    l4["b_unsalted_digest_in_text"] = dc(c2, ["public"])
    c3 = os.path.join(base, "inst_v2_l4c")
    shutil.copytree(v2, c3)
    sp = os.path.join(c3, "referee_sigma", "sigma_map.json")
    os.chmod(sp, 0o600)
    sm = json.load(open(sp))
    ids = sorted(sm["circuits"])
    sm["circuits"][ids[0]]["key"], sm["circuits"][ids[1]]["key"] = sm["circuits"][ids[1]]["key"], \
        sm["circuits"][ids[0]]["key"]
    with open(sp, "wb") as fh:
        fh.write(RB.dump_bytes(sm))
    l4["c_sigma_seal_changed"] = dc(c3, ["sigma", "operator"])
    c4 = os.path.join(base, "inst_v2_l4d")
    shutil.copytree(v2, c4)
    pp = os.path.join(c4, "referee_psi", "psi_map.json")
    os.chmod(pp, 0o600)
    pm = json.load(open(pp))
    ks = sorted(k for k, v in pm["circuits"].items() if v["role"] == "kat")
    pm["circuits"][ks[0]]["key"], pm["circuits"][ks[1]]["key"] = pm["circuits"][ks[1]]["key"], \
        pm["circuits"][ks[0]]["key"]
    with open(pp, "wb") as fh:
        fh.write(RB.dump_bytes(pm))
    l4["d_psi_seal_changed"] = dc(c4, ["psi", "operator"])
    out["L4_derive_check_negative"] = l4
    out["L4_ok"] = bool(
        l4["a_unsalted_manifest_hash_in_block"]["exit"] == 1 and
        {"reblinding_keys_exactly_registered", "digest_policy_no_unclassified_hex",
         "no_unsalted_operator_manifest_field"} <= set(l4["a_unsalted_manifest_hash_in_block"]["failed_checks"]) and
        l4["b_unsalted_digest_in_text"]["exit"] == 1 and
        "digest_policy_no_unclassified_hex" in l4["b_unsalted_digest_in_text"]["failed_checks"] and
        l4["c_sigma_seal_changed"]["exit"] == 1 and "sigma_opens_commitment" in l4["c_sigma_seal_changed"]["failed_checks"]
        and l4["d_psi_seal_changed"]["exit"] == 1 and "psi_opens_commitment" in l4["d_psi_seal_changed"]["failed_checks"])
    # ---------------------------------------------------------------- U1 NOT COMPUTED through the v2 module
    sys.path.insert(0, os.path.join(HERE, "rule"))
    import rule_v42_extras as RX  # noqa: E402
    ids10 = [f"T{i:02d}" for i in range(10)]
    sig = {t: i + 1 for i, t in enumerate(ids10)}
    certs = {"all_correct": dict(sig), "J_and_DUP": {**sig, "T09": 9}, "one_false": {**sig, "T00": 2, "T01": 0},
             "none": {t: None for t in ids10}}
    u1 = {}
    orig_nc = RX.null_counts
    for name, c in certs.items():
        good = RX.target_statuses_v42(c, sig)
        RX.null_counts = lambda *x, **k: (_ for _ in ()).throw(ValueError("forced disagreement"))
        try:
            bad = RX.target_statuses_v42(c, sig)
        finally:
            RX.null_counts = orig_nc
        same = all(good[k] == bad[k] for k in ("status", "outcome", "n_blocked", "n_false_removed", "n_correct_removed"))
        u1[name] = dict(outcome=good["outcome"], p=good["randomisation"]["p"], p_forced=bad["randomisation"]["p"],
                        statuses_and_outcome_unchanged=same)
    out["U1_not_computed"] = u1
    out["U1_ok"] = all(v["statuses_and_outcome_unchanged"] and v["p_forced"] == "NOT COMPUTED" for v in u1.values()) \
        and u1["J_and_DUP"]["outcome"] == "partial (DUPLICATE_KEY)"
    out["all_ok"] = all(out[k] for k in ("L1_ok", "L2_ok", "L3_ok", "L4_ok", "U1_ok"))
    out["sec"] = round(time.time() - t0, 1)
    out["draft_sha256"] = RB.sha_f(DRAFT)
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({k: out[k] for k in ("L1_ok", "L2_ok", "L3_ok", "L4_ok", "U1_ok", "all_ok", "sec")}))
    shutil.rmtree(base)
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
