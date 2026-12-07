"""s0_audit.py -- V-eval4 / H5: registration audit, static 'only blocks' audit of the v4.1 code, bound arithmetic.

1. registration sha256 (start value recorded in logs/s0_registration_sha256_start.txt), every pinned sha256
   recomputed (pins block, kf_g / job_b_pub_order / calibration_prejob modules, analyst entry point, hardware-package
   fix files, hardened-audit files), the rev-1 base registration sha256;
2. decision-path structure read from the registration: job graph, paths, target PUBs and shots, second attempt,
   probes, KF-G / PUB-order / pre-job blocks, frames, theory block (THEOREM_v4_1.md presence, item 5 status);
3. static audit (Python AST) of the v4.1 decision modules: every place that writes action / validity / certified /
   cert_key / outcome / n_false_reported / verdict, with the constant written;
4. arithmetic of the per-key bound b = max(alpha2, 9 alpha1) and the campaign bound from the sha256-checked prereg.
Writes out/s0_audit.json.
"""
import ast
import glob
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h5lib as H  # noqa: E402

SENSITIVE = {"action", "validity", "certified", "cert_key", "outcome", "n_false_reported", "verdict", "alarm", "ok"}


def ast_writes(path):
    """All writes of SENSITIVE keys: dict literals, d[k] = v, d.update(k=v), dict(..., k=v)."""
    src = open(path).read()
    tree = ast.parse(src)
    out = []

    def val(n):
        if isinstance(n, ast.Constant):
            return repr(n.value)
        return ast.unparse(n)[:80]

    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values):
                if isinstance(k, ast.Constant) and k.value in SENSITIVE:
                    out.append(dict(line=node.lineno, key=k.value, value=val(v), form="dict literal"))
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Constant) and t.slice.value in SENSITIVE:
                    out.append(dict(line=node.lineno, key=t.slice.value, value=val(node.value), form="subscript"))
        elif isinstance(node, ast.Call):
            fn = node.func
            name = fn.attr if isinstance(fn, ast.Attribute) else fn.id if isinstance(fn, ast.Name) else None
            if name in ("update", "dict"):
                for kw in node.keywords:
                    if kw.arg in SENSITIVE:
                        out.append(dict(line=node.lineno, key=kw.arg, value=val(kw.value), form=f"{name}()"))
    return sorted(out, key=lambda r: r["line"])


def main():
    t0 = time.time()
    reg, rsha = H.load_registration()
    pre, psha = H.load_prereg(reg)
    res = dict(task="V-eval4 H5 s0_audit", registration_file=os.path.relpath(H.REG_PATH, H.R6), registration_sha256=rsha)
    # ------------------------------------------------------------------ 1 pins
    pins = {}
    for rel, sha in reg["pins"].items():
        pins[rel] = H.sha256_file(os.path.join(H.R6, rel)) == sha
    for blk in ("kf_g", "job_b_pub_order", "calibration_prejob"):
        b = reg[blk]
        pins[f"{blk}.module_file"] = H.sha256_file(os.path.join(H.R6, b["module_file"])) == b["module_sha256"]
    pins["kf_g.wrapper_file"] = H.sha256_file(os.path.join(H.R6, reg["kf_g"]["wrapper_file"])) == reg["kf_g"]["wrapper_sha256"]
    po = reg["job_b_pub_order"]
    pins["job_b_pub_order.operator_module_file"] = H.sha256_file(os.path.join(H.R6, po["operator_module_file"])) == po["operator_module_sha256"]
    for p in reg["calibration_prejob"]["pubs"]:
        pins[f"prejob.{p['id']}"] = H.sha256_file(os.path.join(H.R6, p["circuit"])) == p["sha256"]
    for fx, files in reg["hardware_package"]["fix_files_sha256"].items():
        for rel, sha in files.items():
            pins[f"hw_fix{fx}:{rel}"] = H.sha256_file(os.path.join(H.R6, rel)) == sha
    pins["amendment.fragment"] = H.sha256_file(os.path.join(H.R6, reg["amendment"]["fragment"]["file"])) == reg["amendment"]["fragment"]["sha256"]
    pins["base_registration(rev 1)"] = H.sha256_file(os.path.join(H.R6, reg["base_registration"]["file"])) == reg["base_registration"]["sha256"]
    th = reg["theory"]
    pins["theory.document"] = H.sha256_file(os.path.join(H.R6, th["document"])) == th["document_sha256"]
    pins["theory.base_document"] = H.sha256_file(os.path.join(H.R6, th["base_document"])) == th["base_document_sha256"]
    pins["theory.v_proof2"] = H.sha256_file(os.path.join(H.R6, th["v_proof2"]["file"])) == th["v_proof2"]["sha256"]
    for k, v in reg["design_screens"].items():
        pins[f"screen:{k}"] = H.sha256_file(os.path.join(H.R6, k)) == v
    sha_file = open(os.path.join(H.R6, "w13_campaign_v4_1", "campaign_v4_1.sha256")).read().split()[0]
    res["pins"] = dict(n=len(pins), n_ok=sum(pins.values()), failed=[k for k, v in pins.items() if not v],
                       published_sha256_file_matches=sha_file == rsha)
    # ------------------------------------------------------------------ 2 structure
    jobs = {j["name"]: j for j in reg["jobs"]}
    tg = [(j["name"], p["shots"]) for j in reg["jobs"] for p in j["pubs"] if p["role"] == "target"]
    rev1 = json.load(open(os.path.join(H.R6, reg["base_registration"]["file"])))
    thm41 = sorted(glob.glob(os.path.join(H.R6, "**", "THEOREM_v4_1*"), recursive=True))
    res["structure"] = dict(
        jobs=list(jobs), paths=reg["paths"], target_jobs=sorted({j for j, _ in tg}), n_targets=len(tg),
        target_shots=sorted({s for _, s in tg}), N_T=reg["N_T"], second_attempt_registered=reg["second_attempt"]["registered"],
        probes_registered=reg["probes"]["registered"], job_B_after=jobs["B"]["after"],
        kf_g=dict(enabled=reg["kf_g"]["enabled"], blocking_only=reg["kf_g"]["blocking_only"], alpha_KF=reg["kf_g"]["alpha_KF"],
                  threshold_ok=abs(reg["kf_g"]["threshold_log_E"] - math.log(1 / reg["kf_g"]["alpha_KF"])) < 1e-12,
                  split=reg["kf_g"]["split"], applies_to=list(reg["kf_g"]["applies_to"])),
        pub_order=dict(enabled=po["enabled"], job=po["job"], job_A=po["job_A"],
                       registered_ids_digest_ok=H.po_ids_digest([p["id"] for p in jobs["B"]["pubs"]]) == po["registered_ids_sha256"]),
        prejob=dict(outside_campaign=reg["calibration_prejob"]["outside_campaign"],
                    in_job_graph="PRE" in jobs, consequence=reg["calibration_prejob"]["consequence"]),
        frames_enabled=reg["amendment"]["frames"]["enabled"],
        amendment_items=reg["amendment"]["items"],
        theory=dict(document=th["document"], per_key_bound=th["per_key_bound"], campaign_bound=th["campaign_bound"],
                    item_5_status=th["item_5"]["status"], supplement=th["supplement"],
                    THEOREM_v4_1_files_found=[os.path.relpath(p, H.R6) for p in thm41]),
        rev1_blocks_equal={k: rev1.get(k) == reg.get(k) for k in ("jobs", "calibration", "order_guard", "rule", "analyst",
                                                                   "N_T", "kat_key_set", "registers", "design", "paths",
                                                                   "second_attempt")},
        rev1_gate_rules_prefix=reg["gate"]["rules"][:len(rev1["gate"]["rules"])] == rev1["gate"]["rules"],
        rev1_validity_rules_prefix=reg["job_b_validity"]["rules"][:len(rev1["job_b_validity"]["rules"])] == rev1["job_b_validity"]["rules"],
        added_gate_rules=reg["gate"]["rules"][len(rev1["gate"]["rules"]):],
        added_validity_rules=reg["job_b_validity"]["rules"][len(rev1["job_b_validity"]["rules"]):],
    )
    # ------------------------------------------------------------------ 3 static audit
    mods = {"referee_v41.py": reg["gate"]["code"].split(":")[0],
            "analyst_v41.py": reg["kf_g"]["wrapper_file"], "kfg_v41.py": reg["kf_g"]["module_file"],
            "pub_order_v41.py": po["module_file"], "operator_v41.py": po["operator_module_file"],
            "prejob_v41.py": reg["calibration_prejob"]["module_file"]}
    st = {}
    for name, rel in mods.items():
        path = os.path.join(H.R6, rel)
        w = ast_writes(path)
        src = open(path).read()
        st[name] = dict(file=rel, sha256=H.sha256_file(path), writes=w,
                        imports_rule_s=("rule_s" in src and "import" in src and name != "analyst_v41.py"))
    rw = st["referee_v41.py"]["writes"]
    checks = dict(
        referee_action_values=sorted({r["value"] for r in rw if r["key"] == "action"}),
        referee_validity_values=sorted({r["value"] for r in rw if r["key"] == "validity"}),
        referee_writes_certified_or_cert_key=[r for r in rw if r["key"] in ("certified", "cert_key")],
        referee_outcome_values=sorted({r["value"] for r in rw if r["key"] == "outcome"}),
        referee_n_false_values=sorted({r["value"] for r in rw if r["key"] == "n_false_reported"}),
        analyst_v41_writes=st["analyst_v41.py"]["writes"],
        kfg_writes=st["kfg_v41.py"]["writes"],
        prejob_verdict_values=sorted({r["value"] for r in st["prejob_v41.py"]["writes"] if r["key"] == "verdict"}),
        pub_order_writes=st["pub_order_v41.py"]["writes"], operator_writes=st["operator_v41.py"]["writes"])
    ok = dict(
        action_only_STOP_or_copy=set(checks["referee_action_values"]) <= {"'STOP'", "g['action']"},
        validity_only_INVALID_or_copy=set(checks["referee_validity_values"]) <= {"'INVALID'", "v['validity']"},
        no_certification_write=not checks["referee_writes_certified_or_cert_key"],
        outcome_only_no_conclusion_or_rev1=set(checks["referee_outcome_values"]) <= {"'no-conclusion'", "t['outcome']"},
        n_false_only_zero_or_rev1=set(checks["referee_n_false_values"]) <= {"0", "t['n_false_reported']"},
        analyst_v41_no_decode_write=not [r for r in checks["analyst_v41_writes"] if r["key"] in ("certified", "cert_key", "action", "validity")],
        prejob_only_START_DNS=set(checks["prejob_verdict_values"]) <= {"verdict"},
        rev1_analyst_module_and_view_unchanged=(reg["analyst"]["module_sha256"] == rev1["analyst"]["module_sha256"] and
                                                reg["analyst"]["analyst_view_sha256"] == rev1["analyst"]["analyst_view_sha256"]),
    )
    ok["copy_note"] = ("g['action'] / v['validity'] are the trail copies of the already-wrapped v4.1 decision "
                       "(campaign_referee_v41 trail); the only new constants written are 'STOP' and 'INVALID'")
    res["static_audit"] = dict(modules=st, checks=checks, ok=ok)
    # ------------------------------------------------------------------ 4 bound arithmetic
    a1, a2 = float(pre["rule"]["alpha1"]), float(pre["rule"]["alpha2"])
    b = max(a2, 9 * a1)
    res["bound"] = dict(alpha1=a1, alpha2=a2, b_per_key=b, campaign_10_targets=10 * b, thr_pair=math.log(1 / a1),
                        thr_indep=math.log(1 / a2), registration_per_key=th["per_key_bound"],
                        registration_campaign=th["campaign_bound"], per_key_le_1e6=b <= 1e-6,
                        matches_registration=abs(b - th["per_key_bound"]) < 1e-15 and abs(10 * b - th["campaign_bound"]) < 1e-15,
                        n_target_analyses_per_key=sum(1 for j in reg["jobs"] for p in j["pubs"] if p["role"] == "target") // 10)
    res["seconds"] = round(time.time() - t0, 2)
    with open(os.path.join(H.OUT, "s0_audit.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res["pins"]), json.dumps({k: v for k, v in res["structure"].items() if k not in ("amendment_items",)}, indent=0)[:3000])
    print(json.dumps(checks, indent=0)[:4000])
    print(json.dumps(ok), json.dumps(res["bound"]))


if __name__ == "__main__":
    main()
