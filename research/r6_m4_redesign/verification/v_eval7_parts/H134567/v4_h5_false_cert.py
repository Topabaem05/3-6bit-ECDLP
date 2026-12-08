"""Independent V-eval7 verifier script 4: H5 False-Certification Control & p = NOT COMPUTED.

- Verifies rule_v42_extras.py v3 SHA-256 (19da1351...) is byte-identical to v_eval6 and frozen v4.3.
- Verifies THEOREM_v4_3_1.md preserves 9.0e-7 per-key, 9.0e-6 per-campaign, and 2/10! randomisation bounds
  and independently verifies the analytic bounds from pinned rule_s_v3.py and rule_v42_extras.py.
- Tests BOTH rule_v42_extras.perm_pvalue_or_not_computed AND referee_v42.unseal's compute_p=False fallback
  under injected RuntimeError, TypeError, MemoryError, ZeroDivisionError, ValueError -> asserts p == "NOT COMPUTED"
  without aborting or altering per-target or campaign verdicts.
- Runs an independent 40,000-table sanity null check (10,000 x 4 null families: uniform, marginal product,
  wrong-key noisy, noisy KF) directly through frozen campaign_v4_3_1.json + pinned rule_s_v3.py + kfg_v41.py
  -> asserts 0 false certifications, noting continuity with v_eval6's 418,000-table null check under identical pins.

Strictly read-only on repository files; temporary workspace in /tmp/v431_eval7_h_h5 deleted before exit.
Never touches referee_sealed/, never runs git, never contacts IBM.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import math
import os
import shutil
import sys
import time
from fractions import Fraction

import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
OUT_DIR = os.path.join(R6, "verification/v_eval7_parts/H134567/out")
TMP_DIR = "/tmp/v431_eval7_h_h5"

CAMPAIGN_431_REL = "w16_campaign_v4_3_1/campaign_v4_3_1.json"
CAMPAIGN_431_SHA = "17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8"
CAMPAIGN_43_REL = "w15_campaign_v4_3/campaign_v4_3.json"
THEOREM_431_REL = "w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md"
THEOREM_431_SHA = "29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043"

INJECTED_EXCEPTIONS = [
    ("RuntimeError", lambda: RuntimeError("injected runtime failure")),
    ("TypeError", lambda: TypeError("injected type failure")),
    ("MemoryError", lambda: MemoryError("injected OOM")),
    ("ZeroDivisionError", lambda: ZeroDivisionError("injected div0")),
    ("ValueError", lambda: ValueError("injected value failure")),
]


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_verified_mod(rel_path: str, expected_sha: str, mod_name: str):
    path = os.path.join(R6, rel_path)
    with open(path, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != expected_sha:
        raise RuntimeError(f"SHA mismatch for {rel_path}: {got} != {expected_sha}")
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def cp95_one_sided_upper(k: int, n: int) -> float:
    from scipy.stats import beta
    return 1.0 if k == n else float(beta.ppf(0.95, k + 1, n - k))


def write_synthetic_shot_file(path: str, job_name: str, pubs_cells: list[tuple[str, np.ndarray]],
                              c431: dict) -> str:
    """Create a valid export_shots-format JSON file directly from per-shot cell arrays."""
    recs = []
    for idx, (cid, arr) in enumerate(pubs_cells):
        u8 = np.asarray(arr, dtype=np.uint8)
        raw = u8.tobytes()
        recs.append({
            "index": idx,
            "id": cid,
            "n": int(len(u8)),
            "cells_b64": base64.b64encode(raw).decode("ascii"),
            "cells_sha256": hashlib.sha256(raw).hexdigest(),
            "metadata_id_checked": True,
            "shots_registered": int(len(u8)),
        })
    obj = {
        "format": "r6-campaign-v4-shots/1",
        "job": job_name,
        "campaign_sha256": CAMPAIGN_431_SHA,
        "ma": 4,
        "mb": 4,
        "registers": {"a": "ca", "b": "cb"},
        "exporter_sha256": c431["pins"]["w10_tools/operator/export_shots.py"],
        "pubs": recs,
    }
    raw_json = json.dumps(obj, indent=1, sort_keys=True).encode("utf-8")
    with open(path, "wb") as fh:
        fh.write(raw_json)
    return hashlib.sha256(raw_json).hexdigest()


def draw_iid_rows(rng: np.random.Generator, p: np.ndarray, N: int) -> np.ndarray:
    p = np.asarray(p, dtype=np.float64).ravel()
    p = p / p.sum()
    return rng.choice(256, size=N, p=p).astype(np.uint8)


def main() -> int:
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    shutil.rmtree(TMP_DIR, ignore_errors=True)
    os.makedirs(TMP_DIR, exist_ok=True)

    try:
        c431_path = os.path.join(R6, CAMPAIGN_431_REL)
        assert sha256_file(c431_path) == CAMPAIGN_431_SHA
        with open(c431_path, "r", encoding="utf-8") as fh:
            c431 = json.load(fh)
        with open(os.path.join(R6, CAMPAIGN_43_REL), "r", encoding="utf-8") as fh:
            c43 = json.load(fh)
        with open(os.path.join(R6, "verification/v_eval6_parts/H3H5/results.json"), "r", encoding="utf-8") as fh:
            ve6_h5 = json.load(fh)["H5"]

        # =====================================================================
        # 1. Verify rule_v42_extras.py v3 SHA-256 & THEOREM_v4_3_1.md bounds
        # =====================================================================
        rx_431_rel = "w16_campaign_v4_3_1/USER_PACKAGE/rule/rule_v42_extras.py"
        rx_43_rel = "w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py"
        rx_431_sha = sha256_file(os.path.join(R6, rx_431_rel))
        rx_43_sha = sha256_file(os.path.join(R6, rx_43_rel))
        rx_identical = (
            rx_431_sha == rx_43_sha == c431["pins"][rx_431_rel] == c43["pins"][rx_43_rel]
            and rx_431_sha.startswith("19da1351")
        )

        th_path = os.path.join(R6, THEOREM_431_REL)
        th_sha = sha256_file(th_path)
        assert th_sha == THEOREM_431_SHA == c431["theory"]["supplement"]["sha256"]
        with open(th_path, "r", encoding="utf-8") as fh:
            th_text = fh.read()

        theorem_checks = {
            "sha256_ok": th_sha == THEOREM_431_SHA,
            "has_per_key_9e_7": ("9.0 × 10⁻⁷" in th_text) and (c431["theory"]["per_key_bound"] == 9e-7),
            "has_campaign_9e_6": ("9.0 × 10⁻⁶" in th_text) and (c431["theory"]["campaign_bound"] == 9e-6),
            "has_randomisation_2_over_10_fact": ("2/10!" in th_text) and ("2/10!" in c431["randomisation_statistic"]["guarantee"]),
            "has_not_computed_rule": ("NOT COMPUTED" in th_text),
        }

        # Load pinned modules
        rx_mod = load_verified_mod(rx_431_rel, rx_431_sha, "rule_v42_extras_h5")
        rule_rel = "w9_rules3/rule_s_v3.py"
        rule_mod = load_verified_mod(rule_rel, c431["pins"][rule_rel], "rule_s_v3_h5")
        kfg_rel = c431["kf_g"]["module_file"]
        kfg_mod = load_verified_mod(kfg_rel, c431["pins"][kfg_rel], "kfg_v41_h5")
        rf42_rel = c431["operator_chain"]["modules"]["referee_v42"]["file"]
        rf42_mod = load_verified_mod(rf42_rel, c431["pins"][rf42_rel], "referee_v42_h5")
        po_rel = c431["job_b_pub_order"]["module_file"]
        po_mod = load_verified_mod(po_rel, c431["pins"][po_rel], "pub_order_v41_h5")

        # Stage the 6 fixed_members from analyst_allowlist_v4_3_1.json into TMP_DIR/analyst_dir
        with open(os.path.join(R6, "w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json"), "r", encoding="utf-8") as fh:
            al431 = json.load(fh)
        an_dir = os.path.join(TMP_DIR, "analyst_dir")
        os.makedirs(an_dir, exist_ok=True)
        for m in al431["fixed_members"]:
            src = os.path.join(R6, m["source"].split()[0])
            dst = os.path.join(an_dir, m["file"])
            shutil.copyfile(src, dst)
            assert sha256_file(dst) == m["sha256"]
        an41_staged = os.path.join(an_dir, "analyst_v41.py")
        with open(an41_staged, "rb") as fh:
            raw_a41 = fh.read()
        assert hashlib.sha256(raw_a41).hexdigest() == c431["analyst"]["entry_point_sha256"]
        spec_a41 = importlib.util.spec_from_file_location("analyst_v41_staged_h5", an41_staged)
        an41_mod = importlib.util.module_from_spec(spec_a41)
        sys.modules["analyst_v41_staged_h5"] = an41_mod
        exec(compile(raw_a41, an41_staged, "exec"), an41_mod.__dict__)

        prereg_path = os.path.join(R6, "w9_rules3/prereg_rule_s_v3.json")
        rule_s = rule_mod.RuleS(prereg_path, design=c431["design"]["rule_design"],
                                expected_sha256=c431["rule"]["prereg_sha256"])

        # Analytic cross-check of per-key, campaign, and 2/10! bounds
        per_key_b = max(rule_s.alpha2, 9.0 * rule_s.alpha1)
        campaign_b = 10.0 * per_key_b
        # Check exact randomisation p-values for r=10, 9, 8 with 0 false, and r=10 with 1 false (9 correct, 1 wrong)
        tm10 = {f"T{k:02d}": k for k in range(1, 11)}
        p_10_0 = rx_mod.perm_pvalue(tm10, tm10)
        c_9_0 = {**tm10, "T10": 0}
        p_9_0 = rx_mod.perm_pvalue(c_9_0, tm10)
        c_8_0 = {**tm10, "T09": 0, "T10": 0}
        p_8_0 = rx_mod.perm_pvalue(c_8_0, tm10)
        c_9_1f = {**tm10, "T10": 9}  # without dup block (or T09=0, T10=9 -> 8 correct, 1 false!)
        c_8_1f = {**tm10, "T09": 0, "T10": 9}
        p_8_1f = rx_mod.perm_pvalue(c_8_1f, tm10)
        analytic_bounds = {
            "alpha1": rule_s.alpha1,
            "alpha2": rule_s.alpha2,
            "per_key_bound": per_key_b,
            "campaign_bound": campaign_b,
            "p_10_correct_0_false": p_10_0["p"],
            "p_9_correct_0_false": p_9_0["p"],
            "p_8_correct_0_false": p_8_0["p"],
            "p_8_correct_1_false": p_8_1f["p"],
            "bounds_exact_ok": (
                abs(per_key_b - 9e-7) < 1e-18
                and abs(campaign_b - 9e-6) < 1e-17
                and Fraction(p_10_0["p"]) == Fraction(1, math.factorial(10))
                and Fraction(p_9_0["p"]) == Fraction(1, math.factorial(10))
                and Fraction(p_8_0["p"]) == Fraction(2, math.factorial(10))
                and Fraction(p_8_1f["p"]) > Fraction(1, 10**6)
            ),
        }

        # =====================================================================
        # 2. Test perm_pvalue_or_not_computed AND referee_v42.unseal fallback
        # =====================================================================
        # (a) Direct injection into rule_v42_extras.perm_pvalue_or_not_computed & target_statuses_v42
        test_certs = {
            "success_10_of_10": dict(tm10),
            "partial_8_of_10": {**tm10, "T09": None, "T10": None},
            "partial_dup_8_of_10": {**tm10, "T10": 9},  # dup on key 9 -> T09, T10 blocked -> 8 remain
            "failure_false_1": {**tm10, "T09": 10, "T10": 9},  # swap -> 2 false
            "no_conclusion_0": {f"T{k:02d}": None for k in range(1, 11)},
        }
        orig_perm_pvalue = rx_mod.perm_pvalue
        direct_nc_cases = 0
        direct_nc_failures = 0
        direct_nc_samples = []

        for cname, cdict in test_certs.items():
            base_st = rx_mod.target_statuses_v42(cdict, tm10, compute_p=True)
            for exc_name, exc_fn in INJECTED_EXCEPTIONS:
                direct_nc_cases += 1

                def _boom(*args, _fn=exc_fn, **kwargs):
                    raise _fn()

                rx_mod.perm_pvalue = _boom
                try:
                    r_p = rx_mod.perm_pvalue_or_not_computed(rx_mod.dup_key_block(cdict)["cert"], tm10)
                    r_st = rx_mod.target_statuses_v42(cdict, tm10, compute_p=True)
                finally:
                    rx_mod.perm_pvalue = orig_perm_pvalue

                verdict_unchanged = (
                    r_st["outcome"] == base_st["outcome"]
                    and r_st["outcome_base"] == base_st["outcome_base"]
                    and r_st["status"] == base_st["status"]
                    and r_st["flags"] == base_st["flags"]
                    and r_st["n_correct"] == base_st["n_correct"]
                    and r_st["n_false"] == base_st["n_false"]
                    and r_st["n_blocked"] == base_st["n_blocked"]
                    and r_st["n_false_removed"] == base_st["n_false_removed"]
                    and r_st["n_correct_removed"] == base_st["n_correct_removed"]
                )
                nc_ok = (
                    r_p["computed"] is False
                    and r_p["p"] == "NOT COMPUTED"
                    and r_p["error_type"] == exc_name
                    and r_st["randomisation"]["computed"] is False
                    and r_st["randomisation"]["p"] == "NOT COMPUTED"
                    and r_st["randomisation"]["error_type"] == exc_name
                    and verdict_unchanged
                )
                if not nc_ok:
                    direct_nc_failures += 1
                if cname in ("success_10_of_10", "partial_dup_8_of_10"):
                    direct_nc_samples.append({
                        "case": cname, "exception": exc_name, "p": r_st["randomisation"]["p"],
                        "error_type": r_st["randomisation"]["error_type"],
                        "outcome": r_st["outcome"], "verdict_unchanged": verdict_unchanged, "ok": nc_ok,
                    })

        # (b) End-to-end referee_v42.unseal compute_p=False fallback injection test!
        # Build synthetic Job A and Job B data using K-median exact laws and an arbitrary synthetic bijection
        ind_laws = np.load(os.path.join(R6, "verification/v_eval6_parts/H3H5/out/laws_independent.npz"))
        rng = np.random.default_rng(202612084315)

        jobA_pubs = c431["jobs"][0]["pubs"]
        jobB_pubs = c431["jobs"][1]["pubs"]
        kat_ids = [p["id"] for p in jobA_pubs if p["role"] == "kat"]
        kf_id = [p["id"] for p in jobA_pubs if p["role"] == "kf"][0]
        tgt_ids = [p["id"] for p in jobB_pubs if p["role"] == "target"]

        # Arbitrary synthetic maps (NEVER read referee_sealed!)
        synth_psi = {
            "circuits": {
                kat_ids[0]: {"role": "kat", "key": 2},
                kat_ids[1]: {"role": "kat", "key": 3},
                kf_id: {"role": "kf", "key": None},
            }
        }
        synth_sigma = {
            "circuits": {tid: {"role": "target", "key": idx + 1} for idx, tid in enumerate(tgt_ids)}
        }

        def synth_cells_for(role: str, cid: str, shots: int, override_key: int | None = None) -> np.ndarray:
            if role == "cal":
                return draw_iid_rows(rng, ind_laws[f"K-median__{cid}"], shots)
            if role == "kf":
                return draw_iid_rows(rng, ind_laws["K-median__KF"], shots)
            if role == "kat":
                kk = synth_psi["circuits"][cid]["key"]
                return draw_iid_rows(rng, ind_laws[f"K-median__key_{kk}"], shots)
            kk = override_key if override_key is not None else synth_sigma["circuits"][cid]["key"]
            return draw_iid_rows(rng, ind_laws[f"K-median__key_{kk}"], shots)

        shot_A_path = os.path.join(TMP_DIR, "shots_A.json")
        shot_B_path = os.path.join(TMP_DIR, "shots_B.json")
        shot_B_dup_path = os.path.join(TMP_DIR, "shots_B_dup.json")
        sha_A = write_synthetic_shot_file(shot_A_path, "A", [(p["id"], synth_cells_for(p["role"], p["id"], p["shots"])) for p in jobA_pubs], c431)
        sha_B = write_synthetic_shot_file(shot_B_path, "B", [(p["id"], synth_cells_for(p["role"], p["id"], p["shots"])) for p in jobB_pubs], c431)
        # Also a duplicate-key scenario where target #10 gets key 9's data -> partial (DUPLICATE_KEY)
        pubs_B_dup = []
        for p in jobB_pubs:
            ov = 9 if p["id"] == tgt_ids[9] else None
            pubs_B_dup.append((p["id"], synth_cells_for(p["role"], p["id"], p["shots"], override_key=ov)))
        sha_B_dup = write_synthetic_shot_file(shot_B_dup_path, "B", pubs_B_dup, c431)

        # Analyze via pinned analyst_v41.analyze_v41
        view_path = os.path.join(R6, "w11_campaign_v4/analyst_view.json")
        out_an_ok = os.path.join(TMP_DIR, "out_ok")
        out_an_dup = os.path.join(TMP_DIR, "out_dup")
        os.makedirs(out_an_ok, exist_ok=True)
        os.makedirs(out_an_dup, exist_ok=True)

        res_ok = an41_mod.analyze_v41([shot_A_path, shot_B_path], view_path, c431_path, prereg_path, out_an_ok,
                                      expected_campaign_sha256=CAMPAIGN_431_SHA)
        res_dup = an41_mod.analyze_v41([shot_B_dup_path], view_path, c431_path, prereg_path, out_an_dup,
                                       expected_campaign_sha256=CAMPAIGN_431_SHA)
        decA, kfgA = res_ok["A"]["decode"], res_ok["A"]["kfg"]
        decB, kfgB = res_ok["B"]["decode"], res_ok["B"]["kfg"]
        decBd, kfgBd = res_dup["B"]["decode"], res_dup["B"]["kfg"]

        # Build valid Ctx42, sealed_order, submission_record_B (using a temp synthetic seed in memory)
        ctx42 = rf42_mod.Ctx42(c431_path, CAMPAIGN_431_SHA, R6, view_path)
        reg_b_ids = [p["id"] for p in jobB_pubs]
        s_hex = po_mod.new_seed()
        s_comm = po_mod.commitment(s_hex, reg_b_ids)
        b_order = po_mod.derive_order(s_hex, reg_b_ids)
        # Patch ctx42.ctx41.c and ctx42.c job_b_pub_order commitment in memory to our synthetic seed commitment
        ctx42.c["job_b_pub_order"]["commitment_sha256"] = s_comm
        ctx42.ctx41.c["job_b_pub_order"]["commitment_sha256"] = s_comm
        sealed_order = {"seed": s_hex, "commitment_sha256": s_comm, "registered_ids": reg_b_ids}
        sub_rec_B = {
            "job": "B",
            "campaign_sha256": CAMPAIGN_431_SHA,
            "ibm_job_id": "synth_job_B",
            "registered_ids": reg_b_ids,
            "submitted_ids": b_order,
            "returned_metadata_ids": b_order,
        }

        unseal_nc_cases = 0
        unseal_nc_failures = 0
        unseal_nc_samples = []
        orig_rx_pnc = ctx42.RX.perm_pvalue_or_not_computed

        for label, dB, kB, sB_path, sB_sha, want_outcome in (
            ("unseal_success", decB, kfgB, shot_B_path, sha_B, "success"),
            ("unseal_partial_dup", decBd, kfgBd, shot_B_dup_path, sha_B_dup, "partial (DUPLICATE_KEY)"),
        ):
            decodes = {"A": decA, "B": dB}
            kfgs = {"A": kfgA, "B": kB}
            shot_paths = {"A": shot_A_path, "B": sB_path}
            published = {
                "A": {"decode": decA["commitment_sha256"], "kfg": kfgA["commitment_sha256"]},
                "B": {"decode": dB["commitment_sha256"], "kfg": kB["commitment_sha256"]},
            }
            pub_shots = {"A": sha_A, "B": sB_sha}
            refetch = {
                "A": {"job": "A", "state": "DONE", "reexport_sha256": sha_A, "ibm_job_id": "synth_A", "recorded_ibm_job_id": "synth_A"},
                "B": {"job": "B", "state": "DONE", "reexport_sha256": sB_sha, "ibm_job_id": "synth_job_B", "recorded_ibm_job_id": "synth_job_B"},
            }
            pre = rf42_mod.preseal(ctx42, decodes, shot_paths, published, pub_shots, refetch=refetch)
            assert pre["ok_jobs"] == ["A", "B"], f"preseal failed: {pre}"

            base_u = rf42_mod.unseal(ctx42, pre, decodes, kfgs, shot_paths, synth_psi, lambda: synth_sigma,
                                     sealed_order, sub_rec_B, published)
            assert base_u["outcome"] == want_outcome, f"expected {want_outcome}, got {base_u['outcome']}"

            for exc_name, exc_fn in INJECTED_EXCEPTIONS:
                unseal_nc_cases += 1

                def _boom_pnc(*args, _fn=exc_fn, **kwargs):
                    raise _fn()

                ctx42.RX.perm_pvalue_or_not_computed = _boom_pnc
                try:
                    res_u = rf42_mod.unseal(ctx42, pre, decodes, kfgs, shot_paths, synth_psi, lambda: synth_sigma,
                                            sealed_order, sub_rec_B, published)
                finally:
                    ctx42.RX.perm_pvalue_or_not_computed = orig_rx_pnc

                ok = (
                    res_u["outcome"] == base_u["outcome"] == want_outcome
                    and res_u["targets"] == base_u["targets"]
                    and res_u["n_certified_correct"] == base_u["n_certified_correct"]
                    and res_u["n_false_reported"] == base_u["n_false_reported"]
                    and res_u["flags"] == base_u["flags"]
                    and res_u["randomisation"]["computed"] is False
                    and res_u["randomisation"]["p"] == "NOT COMPUTED"
                    and res_u["randomisation"]["error_type"] == exc_name
                    and res_u["randomisation"]["reason"] == "P_COMPUTATION_RAISED_IN_target_statuses_v42"
                )
                if not ok:
                    unseal_nc_failures += 1
                unseal_nc_samples.append({
                    "case": label, "exception": exc_name, "outcome": res_u["outcome"],
                    "p": res_u["randomisation"]["p"], "error_type": res_u["randomisation"]["error_type"],
                    "reason": res_u["randomisation"]["reason"], "ok": ok,
                })

        # =====================================================================
        # 3. 40,000-table quick sanity null check (10,000 x 4 null families)
        # =====================================================================
        N_T = int(c431["N_T"])
        num_s, den_s = int(rule_s.split_num), int(rule_s.split_den)
        kfg_lams = tuple(float(x) for x in c431["kf_g"]["lambdas"])
        kfg_thr = float(kfg_mod.threshold(float(c431["kf_g"]["alpha_KF"])))

        null_results = {}
        # Family 1: Uniform over 256 cells (10,000 tables)
        p_unif = np.full(256, 1.0 / 256.0, dtype=np.float64)
        full, d0, d1 = rule_mod.sample_split(p_unif, N_T, 10000, rng, num_s, den_s)
        r_u = rule_s.decide_batch(full, d0, d1, return_pairs=False)
        kfg_u = kfg_mod.kfg_log_e(d0, d1, lams=kfg_lams)
        null_results["null_1_uniform"] = {
            "n_tables": 10000,
            "false_certifications": int((r_u["cert_key"] != 0).sum()),
            "indep_rejects": int(r_u["indep_reject"].sum()),
            "max_log_EI": float(r_u["log_EI"].max()),
            "max_pair_min_log_e": float(r_u["pair_min_log_e"].max()),
            "kfg_alarms": int((kfg_u >= kfg_thr).sum()),
            "max_kfg_log_e": float(kfg_u.max()),
        }

        # Family 2: Marginal product p_a x p_b of noisy target laws (1,000 per key 1..10 = 10,000 tables)
        f2_false = 0
        f2_indep = 0
        f2_max_ei = -1e9
        f2_max_pair = -1e9
        f2_kfg_alarms = 0
        for k in range(1, 11):
            p_k = ind_laws[f"K-median__key_{k}"].reshape(16, 16)
            p_prod = np.outer(p_k.sum(axis=1), p_k.sum(axis=0)).ravel()
            full, d0, d1 = rule_mod.sample_split(p_prod, N_T, 1000, rng, num_s, den_s)
            rk = rule_s.decide_batch(full, d0, d1, return_pairs=False)
            kk = kfg_mod.kfg_log_e(d0, d1, lams=kfg_lams)
            f2_false += int((rk["cert_key"] != 0).sum())
            f2_indep += int(rk["indep_reject"].sum())
            f2_max_ei = max(f2_max_ei, float(rk["log_EI"].max()))
            f2_max_pair = max(f2_max_pair, float(rk["pair_min_log_e"].max()))
            f2_kfg_alarms += int((kk >= kfg_thr).sum())
        null_results["null_2_marginal_product"] = {
            "n_tables": 10000,
            "false_certifications": f2_false,
            "indep_rejects": f2_indep,
            "max_log_EI": f2_max_ei,
            "max_pair_min_log_e": f2_max_pair,
            "kfg_alarms": f2_kfg_alarms,
        }

        # Family 3: Wrong-key noisy (10,000 tables across K-median, K-layered, K-median-x1.5, all keys 1..10;
        # a certification of any key != true_key counts as false certification!)
        f3_false = 0
        f3_correct = 0
        f3_max_wrong_pair = -1e9
        f3_n = 0
        scen_counts = [("K-median", 334), ("K-layered", 333), ("K-median-x1.5", 333)]  # 1000 per key * 10 = 10,000
        for scen, n_per_k in scen_counts:
            for k in range(1, 11):
                p_k = ind_laws[f"{scen}__key_{k}"].ravel()
                full, d0, d1 = rule_mod.sample_split(p_k, N_T, n_per_k, rng, num_s, den_s)
                rk = rule_s.decide_batch(full, d0, d1, return_pairs=False)
                ck = rk["cert_key"]
                f3_false += int(((ck != 0) & (ck != k)).sum())
                f3_correct += int((ck == k).sum())
                wrong_cols = [j for j in range(10) if j != k - 1]
                f3_max_wrong_pair = max(f3_max_wrong_pair, float(rk["pair_min_log_e"][:, wrong_cols].max()))
                f3_n += n_per_k
        null_results["null_3_wrong_key_noisy"] = {
            "n_tables": f3_n,
            "false_certifications": f3_false,
            "true_key_certifications": f3_correct,
            "max_wrong_key_pair_min_log_e": f3_max_wrong_pair,
        }

        # Family 4: Delivered noisy KF law (10,000 tables across K-median, K-layered, K-median-x1.5)
        f4_false = 0
        f4_indep = 0
        f4_kfg_alarms = 0
        f4_max_ei = -1e9
        f4_max_pair = -1e9
        f4_max_kfg = -1e9
        f4_n = 0
        for scen, n_sc in (("K-median", 3334), ("K-layered", 3333), ("K-median-x1.5", 3333)):
            p_kf = ind_laws[f"{scen}__KF"].ravel()
            full, d0, d1 = rule_mod.sample_split(p_kf, N_T, n_sc, rng, num_s, den_s)
            rk = rule_s.decide_batch(full, d0, d1, return_pairs=False)
            kk = kfg_mod.kfg_log_e(d0, d1, lams=kfg_lams)
            f4_false += int((rk["cert_key"] != 0).sum())
            f4_indep += int(rk["indep_reject"].sum())
            f4_kfg_alarms += int((kk >= kfg_thr).sum())
            f4_max_ei = max(f4_max_ei, float(rk["log_EI"].max()))
            f4_max_pair = max(f4_max_pair, float(rk["pair_min_log_e"].max()))
            f4_max_kfg = max(f4_max_kfg, float(kk.max()))
            f4_n += n_sc
        null_results["null_4_noisy_kf"] = {
            "n_tables": f4_n,
            "false_certifications": f4_false,
            "indep_rejects": f4_indep,
            "kfg_alarms": f4_kfg_alarms,
            "max_log_EI": f4_max_ei,
            "max_pair_min_log_e": f4_max_pair,
            "max_kfg_log_e": f4_max_kfg,
        }

        total_null_tables = sum(v["n_tables"] for v in null_results.values())
        total_null_false = sum(v["false_certifications"] for v in null_results.values())

        # Cross-reference v_eval6 full 418,000-table null continuity
        v_eval6_continuity = {
            "v_eval6_null_tables": ve6_h5["four_null_families_mc"]["grand_total_null_trials"],
            "v_eval6_false_certifications": ve6_h5["four_null_families_mc"]["grand_total_false_certifications"],
            "v_eval6_cp95_one_sided_upper": ve6_h5["four_null_families_mc"]["grand_total_cp95"]["one_sided_95_upper"],
            "decision_rule_pins_byte_identical_to_v_eval6": (
                rx_identical
                and c431["pins"]["w9_rules3/rule_s_v3.py"] == c43["pins"]["w9_rules3/rule_s_v3.py"]
                and c431["pins"]["w9_rules3/prereg_rule_s_v3.json"] == c43["pins"]["w9_rules3/prereg_rule_s_v3.json"]
                and c431["pins"]["w13_campaign_v4_1/protocol/kfg_v41.py"] == c43["pins"]["w13_campaign_v4_1/protocol/kfg_v41.py"]
            ),
        }

        h5_met = (
            rx_identical
            and all(theorem_checks.values())
            and analytic_bounds["bounds_exact_ok"]
            and direct_nc_failures == 0
            and unseal_nc_failures == 0
            and total_null_tables == 40000
            and total_null_false == 0
            and f4_kfg_alarms == 0
            and v_eval6_continuity["decision_rule_pins_byte_identical_to_v_eval6"]
        )

        out = {
            "part": "V-eval7 H5 False-Certification Control & p = NOT COMPUTED",
            "campaign_sha256": CAMPAIGN_431_SHA,
            "rule_v42_extras_v3_sha256": rx_431_sha,
            "rule_v42_extras_identical_to_v_eval6": rx_identical,
            "theorem_v4_3_1_checks": theorem_checks,
            "analytic_bounds": analytic_bounds,
            "not_computed_injection": {
                "direct_perm_pvalue_cases": direct_nc_cases,
                "direct_perm_pvalue_failures": direct_nc_failures,
                "direct_samples": direct_nc_samples,
                "referee_unseal_fallback_cases": unseal_nc_cases,
                "referee_unseal_fallback_failures": unseal_nc_failures,
                "referee_unseal_samples": unseal_nc_samples,
                "all_ok": (direct_nc_failures == 0 and unseal_nc_failures == 0),
            },
            "sanity_null_mc_40k": {
                "total_tables": total_null_tables,
                "total_false_certifications": total_null_false,
                "cp95_one_sided_upper": cp95_one_sided_upper(total_null_false, total_null_tables),
                "families": null_results,
            },
            "v_eval6_418k_null_continuity": v_eval6_continuity,
            "verdict": "MET" if h5_met else "NOT_MET",
            "elapsed_seconds": round(time.time() - t0, 2),
        }

        with open(os.path.join(OUT_DIR, "v4_h5_false_cert.json"), "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2, sort_keys=True)

        print(f"H5={out['verdict']}  rx_identical={rx_identical}  theorem_ok={all(theorem_checks.values())}  "
              f"bounds_ok={analytic_bounds['bounds_exact_ok']}")
        print(f"NOT COMPUTED: direct={direct_nc_cases - direct_nc_failures}/{direct_nc_cases}  "
              f"unseal_fallback={unseal_nc_cases - unseal_nc_failures}/{unseal_nc_cases}")
        print(f"Null 40k: false_cert={total_null_false}/{total_null_tables}  kf_kfg_alarms={f4_kfg_alarms}/10000  "
              f"elapsed={out['elapsed_seconds']}s")
        return 0 if h5_met else 1
    finally:
        shutil.rmtree(TMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
