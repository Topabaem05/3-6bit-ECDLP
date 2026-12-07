"""Targeted adversarial deep-checks for Campaign v4.3 audit (read-only on all targets)."""
import hashlib
import importlib.util
import json
import os
import re
import sys

ROOT = "/Users/topamini/code/양자연구"
R6 = os.path.join(ROOT, "research/r6_m4_redesign")
W15 = os.path.join(R6, "w15_campaign_v4_3")
PKG = os.path.join(W15, "USER_PACKAGE")
AUDIT = os.path.join(R6, "verification/v_eval6_parts/AUDIT")


def sha256_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def load_mod(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def check_theory_repro():
    """Verify in memory that applying theory_edits_unified.json + H01-H03 from apply_v43_theory_edits.py
    reproduces THEOREM_v4_3.md byte-for-byte from THEOREM_v4_2.md."""
    import ast
    th42_path = os.path.join(R6, "w14_campaign_v4_2/theory/THEOREM_v4_2.md")
    th43_path = os.path.join(W15, "theory/THEOREM_v4_3.md")
    edits_path = os.path.join(W15, "integrate/out/theory_edits_unified.json")
    prov_path = os.path.join(W15, "theory/provenance.json")
    apply_path = os.path.join(W15, "theory/apply_v43_theory_edits.py")

    th42 = open(th42_path, "r", encoding="utf-8").read()
    th43_disk = open(th43_path, "rb").read()
    edits_doc = json.load(open(edits_path, "r", encoding="utf-8"))
    prov = json.load(open(prov_path, "r", encoding="utf-8"))

    # Extract header_edits literal cleanly from AST of apply_v43_theory_edits.py
    tree = ast.parse(open(apply_path, "r", encoding="utf-8").read())
    header_edits = None
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == "header_edits":
                    header_edits = ast.literal_eval(node.value)
                    break

    text = th42
    applied_unified = 0
    for e in edits_doc["edits"]:
        old, new = e["old_text"], e["new_text"]
        if e["id"] == "U23_secE_row47_hashes":
            new = new.replace(
                "`w15_campaign_v4_3/campaign_v4_3_DRAFT.json`의 `pins`이다.",
                "`w15_campaign_v4_3/campaign_v4_3.json`(동결 등록; 초안 `campaign_v4_3_DRAFT.json`에서 36개 `USER_PACKAGE/` 핀 동일)의 `pins`이다.",
            )
        cnt = text.count(old)
        if cnt != 1:
            return {"ok": False, "error": f"unified edit {e['id']} count={cnt}"}
        text = text.replace(old, new, 1)
        applied_unified += 1

    applied_header = 0
    for eid, old, new in header_edits:
        cnt = text.count(old)
        if cnt != 1:
            return {"ok": False, "error": f"header edit {eid} count={cnt}"}
        text = text.replace(old, new, 1)
        applied_header += 1

    repro_sha = sha256_bytes(text.encode("utf-8"))
    disk_sha = sha256_bytes(th43_disk)
    return {
        "ok": (
            repro_sha == disk_sha == prov["output_sha256"]
            and sha256_file(th42_path) == prov["source_sha256"]
            and sha256_file(edits_path) == prov["edits_file_sha256"]
        ),
        "applied_unified": applied_unified,
        "applied_header": applied_header,
        "repro_sha256": repro_sha,
        "disk_sha256": disk_sha,
        "prov_output_sha256": prov["output_sha256"],
        "source_v42_sha256": sha256_file(th42_path),
        "prov_source_sha256": prov["source_sha256"],
        "edits_file_sha256_matches_prov": sha256_file(edits_path) == prov["edits_file_sha256"],
        "source_matches_prov": sha256_file(th42_path) == prov["source_sha256"],
        "u23_post_patch_note": "apply_v43_theory_edits.py L40-44 patches U23_secE_row47_hashes from DRAFT to frozen campaign_v4_3.json",
    }


def check_unseal_fallback_and_binding():
    """Directly exercise referee_v42.unseal() on:
    (1) normal call,
    (2) injected Exception inside target_statuses_v42 when compute_p=True -> fallback compute_p=False succeeds,
    (3) injected Exception even when compute_p=False -> fails closed (raises),
    (4) binding != true_map -> outcome='no-conclusion', p='NOT COMPUTED', reason='AUDIT_BINDING_NOT_SIGMA',
    (5) non-(ValueError, ArithmeticError) exc inside fallback -> message redacted in error field.
    """
    rv42 = load_mod(os.path.join(PKG, "protocol42/referee_v42.py"), "rv42_test")
    rx = load_mod(os.path.join(PKG, "rule/rule_v42_extras.py"), "rx_test")

    tids = [f"T{i}" for i in range(10)]
    true_map = {t: i + 1 for i, t in enumerate(tids)}
    # Create a J ∩ DUP case: 8 correct (1..8), T8=1 (duplicate with T0=1 -> blocks T0 & T8 -> wait: let's make
    # T0..T7 correct (1..8), T8=9, T9=9 (so T8 & T9 duplicate -> 8 certified left, all 8 correct! M_obs=8, r=8!)
    cert_map = {f"T{i}": i + 1 for i in range(8)}
    cert_map["T8"] = 9
    cert_map["T9"] = 9

    class DummyRF:
        def first_job(self, c):
            return "A"
        def next_job(self, c, job, act):
            return "B" if job == "A" and act == "RUN_B" else None

    class DummyRV41:
        def gate_decision_v41(self, ctx41, decA, psi, shotA, kfgA, pubA):
            return {"action": "RUN_B", "reasons": []}
        def job_b_validity_v41(self, ctx41, decB, psi, shotB, kfgB, subB, order, pubB):
            return {"validity": "VALID", "reasons": []}, {}
        def campaign_referee_v41(self, ctx41, dec_ok, kfgs, merged, shots, subB, order, pub):
            targets = {t: {"d": true_map[t], "cert_key": cert_map[t]} for t in tids}
            return {
                "outcome": "partial",
                "n_targets": 10,
                "n_false_raw": 1,
                "targets": targets,
                "trail": [
                    {"job": "A", "kind": "gate", "action": "RUN_B"},
                    {"job": "B", "kind": "targets", "validity": "VALID"},
                ],
            }

    class DummyCtx:
        def __init__(self, rx_mod):
            self.c = {
                "jobs": [
                    {"name": "A", "kind": "gate", "pubs": [{"id": "K0", "role": "kat"}]},
                    {"name": "B", "kind": "targets", "pubs": [{"id": t, "role": "target"} for t in tids]},
                ]
            }
            self.sha = "a" * 64
            self.ctx41 = type("C41", (), {"RF": DummyRF()})()
            self.RV41 = DummyRV41()
            self.RX = rx_mod
            self.dup_enabled = True
            self.rand_enabled = True
            self.export_required = True

    decB = {
        "job": "B",
        "tables": {t: {"role": "target", "status": "CERTIFIED", "certified": True, "cert_key": cert_map[t]} for t in tids},
    }
    pre = {
        "c1": {"A": {"ok": True, "reasons": []}, "B": {"ok": True, "reasons": []}},
        "export": {"A": {"ok": True, "reasons": []}, "B": {"ok": True, "reasons": []}},
        "ok_jobs": ["A", "B"],
        "dup": None,
    }
    psi = {"circuits": {"K0": {"role": "kat", "key": 2}}}
    sigma = {"circuits": {t: {"role": "target", "key": true_map[t]} for t in tids}}
    decodes = {"A": {"job": "A", "tables": {}}, "B": decB}
    kfgs = {"A": None, "B": None}
    shots = {"A": "/dev/null", "B": "/dev/null"}
    published = {"A": {}, "B": {}}

    # 1. Normal call
    ctx1 = DummyCtx(rx)
    r1 = rv42.unseal(ctx1, pre, decodes, kfgs, shots, psi, lambda: sigma, {}, {}, published, binding=dict(true_map))
    pub1 = rv42.public_summary(ctx1, r1)

    # 2. Fallback: raise RuntimeError("SECRET_LEAK_TOKEN") when compute_p=True, succeed when compute_p=False
    class FaultyRX:
        PARTIAL_DUP = rx.PARTIAL_DUP
        certified_keys_from_decode = staticmethod(rx.certified_keys_from_decode)
        not_computed_record = staticmethod(rx.not_computed_record)
        def target_statuses_v42(self, cert, tm, compute_p=True):
            if compute_p:
                raise RuntimeError("SECRET_INTERNAL_PATH_12345")
            return rx.target_statuses_v42(cert, tm, compute_p=False)

    ctx2 = DummyCtx(FaultyRX())
    r2 = rv42.unseal(ctx2, pre, decodes, kfgs, shots, psi, lambda: sigma, {}, {}, published, binding=dict(true_map))
    pub2 = rv42.public_summary(ctx2, r2)

    # 3. Fail-closed when statuses themselves fail (even with compute_p=False)
    class BrokenStatusRX(FaultyRX):
        def target_statuses_v42(self, cert, tm, compute_p=True):
            raise RuntimeError("statuses broken")

    ctx3 = DummyCtx(BrokenStatusRX())
    raised_on_broken_status = False
    try:
        rv42.unseal(ctx3, pre, decodes, kfgs, shots, psi, lambda: sigma, {}, {}, published, binding=dict(true_map))
    except RuntimeError:
        raised_on_broken_status = True

    # 4. Binding mismatch -> AUDIT_BINDING_NOT_SIGMA
    bad_binding = dict(true_map)
    bad_binding["T0"], bad_binding["T1"] = bad_binding["T1"], bad_binding["T0"]
    r4 = rv42.unseal(ctx1, pre, decodes, kfgs, shots, psi, lambda: sigma, {}, {}, published, binding=bad_binding)
    pub4 = rv42.public_summary(ctx1, r4)

    return {
        "normal": {
            "outcome": r1["outcome"],
            "n_correct": r1["n_certified_correct"],
            "n_false": r1["n_false_reported"],
            "p": r1["randomisation"]["p"],
            "computed": r1["randomisation"]["computed"],
            "public_has_no_target_id": all("T0" not in json.dumps(pub1) for _ in [0]),
        },
        "fallback_on_p_exception": {
            "outcome": r2["outcome"],
            "outcome_matches_normal": r2["outcome"] == r1["outcome"],
            "n_correct_matches_normal": r2["n_certified_correct"] == r1["n_certified_correct"],
            "n_false_matches_normal": r2["n_false_reported"] == r1["n_false_reported"],
            "per_target_status_matches_normal": (
                {t: r2["targets"][t]["outcome"] for t in tids}
                == {t: r1["targets"][t]["outcome"] for t in tids}
            ),
            "randomisation": r2["randomisation"],
            "secret_redacted_in_public": "SECRET_INTERNAL_PATH_12345" not in json.dumps(pub2),
        },
        "broken_status_fails_closed": raised_on_broken_status,
        "audit_binding_mismatch": {
            "outcome": r4["outcome"],
            "reason_contains_code": "AUDIT_BINDING_NOT_SIGMA" in r4["reason"],
            "randomisation": r4["randomisation"],
            "public_outcome": pub4["outcome"],
            "public_randomisation": pub4["randomisation"],
        },
    }


def check_budget_and_guide_numbers():
    """Verify every budget / rehearsal / threshold number mentioned in OPERATOR_GUIDE_KO.md & CHECKLIST_KO.md
    against campaign_v4_3.json, budget_v42.py, and rehearsal_v42.py."""
    reg = json.load(open(os.path.join(W15, "campaign_v4_3.json"), "r", encoding="utf-8"))
    bv = load_mod(os.path.join(PKG, "protocol42/budget_v42.py"), "bv42_test")
    R = bv.rules(reg)

    # Check required_remaining_s table for all 4 optional probe plans
    plans = {
        "P1": (),
        "P1+P1b": ("P1b",),
        "P1+P2": ("P2",),
        "P1+P1b+P2": ("P1b", "P2"),
    }
    min_rem = {k: bv.min_remaining_table(R, bv.plan(R, opt)) for k, opt in plans.items()}
    reg_min_rem = reg["budget"]["minimum_remaining_allowance_s"]["by_declared_probe_set"]

    # Check worst-case cap sum and reserve sum
    all_jobs = ["P1", "P1b", "P2", "PRE", "A", "B"]
    cap_sum = sum(R["jobs"][j]["cap_s"] for j in all_jobs)
    res_sum = sum(R["jobs"][j]["reserve_s"] for j in all_jobs)
    # After failed PRE (P1+P1b+P2+PRE worst-case reserved or cap?): check what 480 - (P1+P1b+P2+PRE) gives
    # And check PRE retry impossibility
    rem_after_p1_pre_all_probes = R["limit"] - (R["jobs"]["P1"]["reserve_s"] + R["jobs"]["P1b"]["reserve_s"]
                                                 + R["jobs"]["P2"]["reserve_s"] + R["jobs"]["PRE"]["reserve_s"])
    rem_after_p1_pre_p1only = R["limit"] - (R["jobs"]["P1"]["reserve_s"] + R["jobs"]["PRE"]["reserve_s"])
    # Needed for a second attempt (PRE + A + B): 35 + 111 + 274 = 420; plus P1 (21) = 441.
    # Actually remaining from 480 after failed PRE (cap 35 + 5 tol = 40, plus P1 21+5=26, P1b 10+5=15, P2 14 -> 95?):
    # Wait: what does budget_v42.before say for PRE retry?
    # Let's check exact remaining headroom after failed PRE (usage=35+5=40, P1=21+5=26, P1b=10+5=15, P2=14 -> 95;
    # or usage = cap = 21+10+14+35 = 80; 480 - 80 - 5 = 395 vs PRE+A+B_min = 35+111+274 = 420, or
    # 480 - (P1=21 + PRE=35 + PRE2=35 + A=111 + 5) = 273 < 274! Wait: 480 - (21+35+35+111+5) = 273!
    # Wait: what about 600 vs 480? Look at guide L580: "약 85 s가 남아 B 최소 cap을 지킬 수 없음"
    # Let's check what number gives ~85 s!
    # Suppose attempt 1 ran P1(21)+P1b(10)+P2(14)+PRE(35) = 80s (or with tol +5 = 85s) -> wait: 85s USED, or 85s LEFT?
    # Let's check campaign_v4_3.json budget_accounting text!
    guide_txt = open(os.path.join(PKG, "guide/OPERATOR_GUIDE_KO.md"), "r", encoding="utf-8").read()
    chk_txt = open(os.path.join(PKG, "guide/CHECKLIST_KO.md"), "r", encoding="utf-8").read()
    reh_txt = open(os.path.join(PKG, "guide/ref/rehearsal_v42.py"), "r", encoding="utf-8").read()

    # Count distinct branch definitions in rehearsal_v42.py
    # Look for branches list or `branch(` calls
    b_ids = sorted(set(re.findall(r'\bB\d+[a-z]?\b', reh_txt)))
    # Check exact branch registration pattern in rehearsal_v42.py
    branch_calls = re.findall(r'def (b\d+_[a-zA-Z0-9_]+)\(', reh_txt)
    add_calls = re.findall(r'add\("([^"]+)"', reh_txt)
    run_branch_calls = re.findall(r'branch\("([^"]+)"', reh_txt)

    # Check exact lines in OPERATOR_GUIDE_KO.md mentioning 499, 465, 458, 469, 480, 274, 85, 39
    hits = {}
    for pat in ["499", "465", "458", "469", "480", "274", "85", "39", "475", "489"]:
        hits[pat] = [
            (i + 1, ln.strip())
            for i, ln in enumerate(guide_txt.splitlines())
            if pat in ln
        ]

    # Check campaign_v4_3.json for 85 or retry wording
    ba_str = json.dumps(reg["budget"], ensure_ascii=False)
    ba_85 = [m.group(0) for m in re.finditer(r'.{0,60}85.{0,60}', ba_str)]

    return {
        "min_remaining_computed": min_rem,
        "min_remaining_registered": reg_min_rem,
        "min_remaining_match": min_rem == reg_min_rem,
        "cap_sum_all_6": cap_sum,
        "reserve_sum_all_6": res_sum,
        "cap_B_min": R["capB_min"],
        "limit": R["limit"],
        "tol": R["tol"],
        "pre_retry_capB_if_p1_pre_used_full_caps": R["limit"] - (21 + 35 + 35 + 111) - R["tol"],
        "pre_retry_deficit_vs_274": (R["limit"] - (21 + 35 + 35 + 111) - R["tol"]) - R["capB_min"],
        "rehearsal_b_ids_regex": b_ids,
        "rehearsal_n_b_ids": len(b_ids),
        "rehearsal_add_calls": len(add_calls),
        "rehearsal_branch_calls": len(run_branch_calls),
        "guide_number_hits": hits,
        "budget_accounting_85_context": ba_85,
        "checklist_mentions_499_465": ("499" in chk_txt and "465" in chk_txt),
        "checklist_mentions_v42": [
            (i + 1, ln.strip()) for i, ln in enumerate(chk_txt.splitlines()) if "4.2" in ln or "v42" in ln
        ],
    }


def check_cleanliness_and_target_hashes():
    targets = {
        "campaign_v4_3.json": (
            os.path.join(W15, "campaign_v4_3.json"),
            "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48",
        ),
        "THEOREM_v4_3.md": (
            os.path.join(W15, "theory/THEOREM_v4_3.md"),
            "3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0",
        ),
        "THEOREM_v4_2.md": (
            os.path.join(R6, "w14_campaign_v4_2/theory/THEOREM_v4_2.md"),
            "68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb",
        ),
    }
    hash_res = {}
    for k, (p, exp) in targets.items():
        got = sha256_file(p)
        hash_res[k] = {"sha256": got, "expected": exp, "ok": got == exp}

    pyc = []
    for base in (W15, AUDIT):
        for dp, dn, fs in os.walk(base):
            if "__pycache__" in dn:
                pyc.append(os.path.join(dp, "__pycache__"))
            for f in fs:
                if f.endswith((".pyc", ".pyo")):
                    pyc.append(os.path.join(dp, f))
    return {"targets": hash_res, "bytecode_artifacts": pyc}


def main():
    res = {
        "theory_repro": check_theory_repro(),
        "unseal_fallback_and_binding": check_unseal_fallback_and_binding(),
        "budget_and_guide_numbers": check_budget_and_guide_numbers(),
        "cleanliness_and_target_hashes": check_cleanliness_and_target_hashes(),
    }
    out_p = os.path.join(AUDIT, "deepchecks.json")
    with open(out_p, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2, ensure_ascii=False)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
