#!/usr/bin/env python3
"""Independent V-eval6 H8 Test 6: Pipeline Fault Simulations & p = NOT COMPUTED Resilience on Frozen v4.3."""
from __future__ import annotations

import base64
import copy
import hashlib
import importlib.util
import itertools
import json
import math
import os
import shutil
import subprocess
import sys

import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REG_V43 = os.path.join(R6, "w15_campaign_v4_3/campaign_v4_3.json")
REG_V43_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
PKG = os.path.join(R6, "w15_campaign_v4_3/USER_PACKAGE")
G = os.path.join(PKG, "guide/ref")
LAUNCHER = os.path.join(G, "verified_run.py")
PY = sys.executable
TMP_DIR = "/tmp/v43_eval6_h8_faults"
OUT_JSON = os.path.join(R6, "verification/v_eval6_parts/H8/out/t6_pipeline_faults.json")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: str) -> str:
    with open(p, "rb") as fh:
        return sha256_bytes(fh.read())


def load_json(p: str):
    with open(p) as fh:
        return json.load(fh)


def load_verified(rel_path: str, pins: dict, name: str):
    p = os.path.join(R6, rel_path)
    with open(p, "rb") as fh:
        raw = fh.read()
    assert sha256_bytes(raw) == pins[rel_path], f"pin mismatch for {rel_path}"
    spec = importlib.util.spec_from_file_location(name, p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, p, "exec"), mod.__dict__)
    return mod


def ideal_key_law(d: int, ma: int = 4, mb: int = 4, r: int = 11) -> np.ndarray:
    Ma, Mb = 1 << ma, 1 << mb
    u = np.arange(Ma)[:, None]
    v = np.arange(Mb)[None, :]
    P = np.zeros((Ma, Mb), dtype=float)
    def fejer(M, x):
        s = np.sin(np.pi * x)
        out = np.ones_like(x, dtype=float)
        nz = np.abs(s) > 1e-13
        out[nz] = (np.sin(np.pi * M * x[nz]) / (M * s[nz])) ** 2
        return out
    for k in range(r):
        P += fejer(Ma, k / r - u / Ma) * fejer(Mb, ((k * d) % r) / r - v / Mb)
    return (P / r).ravel()


def pattern_cell(bits_str: str) -> int:
    b = [int(c) for c in bits_str]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


# ======================================================================================
# 1. Exact 8-bit permutation canary coverage (all 8! - 1 = 40,319 non-identity perms)
# ======================================================================================
def test_canary_bit_permutations(campaign: dict) -> dict:
    pats = campaign["calibration"]["patterns"]
    all4 = {k: [int(c) for c in v] for k, v in pats.items()}
    ab_only = {k: all4[k] for k in ("CALA", "CALB")}
    acd = {k: all4[k] for k in ("CALA", "CALC", "CALD")}

    def missed_perms(pdict):
        missed = 0
        for perm in itertools.permutations(range(8)):
            if perm == (0, 1, 2, 3, 4, 5, 6, 7):
                continue
            if all([bits[perm[i]] for i in range(8)] == bits for bits in pdict.values()):
                missed += 1
        return missed

    m_all4 = missed_perms(all4)
    m_acd = missed_perms(acd)
    m_ab = missed_perms(ab_only)
    return {
        "ok": (m_all4 == 0 and m_acd == 0 and m_ab > 0),
        "total_non_identity_8bit_perms": math.factorial(8) - 1,
        "missed_by_CALA_CALB_CALC_CALD": m_all4,
        "missed_by_CALA_CALC_CALD": m_acd,
        "missed_by_CALA_CALB_only_baseline": m_ab,
    }


# ======================================================================================
# Law transforms (for fault modeling)
# ======================================================================================
def permute_law_bits(law: np.ndarray, perm: tuple[int, ...]) -> np.ndarray:
    """Apply 8-bit record permutation perm (new bit i = old bit perm[i]) to 256-cell law."""
    out = np.zeros(256, dtype=float)
    for x in range(256):
        u, v = x >> 4, x & 15
        old_b = [(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)]
        new_b = [old_b[perm[i]] for i in range(8)]
        nu = sum(new_b[i] << i for i in range(4))
        nv = sum(new_b[4 + i] << i for i in range(4))
        out[(nu << 4) | nv] += law[x]
    return out


def mix_copy_map(law: np.ndarray, eps: float, fn) -> np.ndarray:
    """With probability (1 - eps) draw from law; with probability eps draw u from marginal pa(u)
    and set v = fn(u) mod 16 (common-mode key-independent u->v copy/map family)."""
    M = law.reshape(16, 16)
    pa = M.sum(axis=1)
    Q = np.zeros((16, 16), dtype=float)
    for u in range(16):
        Q[u, fn(u) & 15] += pa[u]
    out = (1.0 - eps) * law + eps * Q.ravel()
    return out / out.sum()


def mix_vneg_map(law: np.ndarray, eps: float) -> np.ndarray:
    """Mirror/negation fault on v: with prob eps, replace (u, v) with (u, (-v) mod 16) -> maps key d to -d mod 11."""
    M = law.reshape(16, 16)
    Q = np.zeros((16, 16), dtype=float)
    for u in range(16):
        for v in range(16):
            Q[u, (-v) & 15] += M[u, v]
    out = (1.0 - eps) * law + eps * Q.ravel()
    return out / out.sum()


def build_law_bank() -> dict:
    """Load exact dmsim laws indexed by role & key (identified via ideal TVD in memory; no sealed map read!)."""
    z_dm = np.load(os.path.join(R6, "w8_hdirect/out/laws_dmsim.npz"))
    z_cal = np.load(os.path.join(R6, "w11_campaign_v4/out/cal_laws_x4.npz"))
    z_sw = np.load(os.path.join(R6, "w11_campaign_v4/out/e1_swap_laws.npz"))
    c43 = load_json(REG_V43)
    ideals = {d: ideal_key_law(d) for d in range(1, 11)}

    # Identify each w8_id's role from campaign_v4_3.json (public) and key from K-median law TVD (in memory only!)
    roles = {p["id"]: p["role"] for j in c43["jobs"] for p in j["pubs"]}
    bank = {}
    for setting in ("K-median", "K-layered", "K-good", "K-median-x1.5"):
        targets = {}
        kats = {}
        kf = None
        cals = {}
        for cid, role in roles.items():
            if role == "cal":
                key_npz = f"{cid}|{setting}"
                cals[cid] = np.asarray(z_dm[key_npz] if key_npz in z_dm else z_cal[key_npz], dtype=float).ravel()
                cals[cid] /= cals[cid].sum()
            elif role == "kf":
                kf = np.asarray(z_dm[f"{cid}|{setting}"], dtype=float).ravel()
                kf /= kf.sum()
            else:
                law = np.asarray(z_dm[f"{cid}|{setting}"], dtype=float).ravel()
                law /= law.sum()
                # Match against ideal key law using K-median (highest SNR)
                law_ref = np.asarray(z_dm[f"{cid}|K-median"], dtype=float).ravel()
                law_ref /= law_ref.sum()
                best_d = min(ideals, key=lambda d: 0.5 * float(np.abs(law_ref - ideals[d]).sum()))
                if role == "target":
                    targets[best_d] = law
                elif role == "kat":
                    kats[best_d] = law
        assert sorted(targets) == list(range(1, 11))
        assert sorted(kats) == [2, 3]
        assert kf is not None
        swaps = {}
        if f"d1|{setting}" in z_sw:
            for d in range(1, 11):
                sw = np.asarray(z_sw[f"d{d}|{setting}"], dtype=float).ravel()
                sw /= sw.sum()
                swaps[d] = sw
        bank[setting] = {"target": targets, "kat": kats, "kf": kf, "cal": cals, "swap": swaps}
    return bank


def write_shot_file(path: str, job: str, campaign_sha: str, exporter_sha: str,
                    pubs_cells: list[tuple[str, np.ndarray, int]]) -> str:
    pubs = []
    for idx, (cid, cells, shots_reg) in enumerate(pubs_cells):
        raw = np.asarray(cells, dtype=np.uint8).tobytes()
        pubs.append({
            "index": idx,
            "id": cid,
            "n": int(len(cells)),
            "cells_b64": base64.b64encode(raw).decode("ascii"),
            "cells_sha256": sha256_bytes(raw),
            "metadata_id_checked": True,
            "shots_registered": int(shots_reg),
        })
    doc = {
        "format": "r6-campaign-v4-shots/1",
        "job": job,
        "campaign_sha256": campaign_sha,
        "ma": 4,
        "mb": 4,
        "registers": {"a": "ca", "b": "cb"},
        "record_convention": "ca[i] -> bit i, cb[i] -> bit 4+i; u = sum ca[i] 2^i, v = sum cb[i] 2^i; cell x = 16 u + v",
        "row_order": "BitArray row order exactly as returned by the primitive (not sorted, not regrouped)",
        "exporter_sha256": exporter_sha,
        "pubs": pubs,
    }
    with open(path, "w") as fh:
        json.dump(doc, fh, indent=1)
    return sha256_file(path)


def sample_cells(rng: np.random.Generator, law: np.ndarray, n: int) -> np.ndarray:
    cdf = np.cumsum(law)
    cdf[-1] = 1.0
    u = rng.random(n)
    return np.searchsorted(cdf, u).astype(np.uint8)


def main() -> int:
    if os.path.exists(TMP_DIR):
        shutil.rmtree(TMP_DIR)
    os.makedirs(TMP_DIR, mode=0o700)

    try:
        with open(REG_V43, "rb") as fh:
            raw_c = fh.read()
        c43 = json.loads(raw_c.decode("utf-8"))
        pins = c43["pins"]

        # 1. Analytical 8-bit permutation canary coverage
        canary_perm = test_canary_bit_permutations(c43)

        # 2. Load frozen modules via pin verification
        AN_v41 = load_verified("w13_campaign_v4_1/protocol/analyst_v41.py", pins, "an41_t6")
        KG = load_verified("w13_campaign_v4_1/protocol/kfg_v41.py", pins, "kfg_t6")
        PO = load_verified("w13_campaign_v4_1/protocol/pub_order_v41.py", pins, "po_t6")
        OP = load_verified("w13_campaign_v4_1/protocol/operator_v41.py", pins, "op_t6")
        RV42 = load_verified("w15_campaign_v4_3/USER_PACKAGE/protocol42/referee_v42.py", pins, "rv42_t6")
        RX = load_verified("w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py", pins, "rx_t6")
        RS_mod = load_verified("w9_rules3/rule_s_v3.py", pins, "rs_t6")
        rs = RS_mod.RuleS(
            os.path.join(R6, "w9_rules3/prereg_rule_s_v3.json"),
            design=c43["design"]["rule_design"],
            expected_sha256=c43["rule"]["prereg_sha256"],
        )

        # Create a fresh throwaway re-blinded instance of frozen v4.3 so we run the FULL real decision path
        inst = os.path.join(TMP_DIR, "inst")
        r = subprocess.run(
            [PY, "-I", "-B", LAUNCHER, os.path.join(PKG, "secrets/reblind_v4x.py"),
             "prepare", "--registration", REG_V43, "--registration-sha256", REG_V43_SHA, "--out", inst],
            capture_output=True, text=True, cwd=TMP_DIR,
            env={"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "2", "HOME": os.environ.get("HOME", "/tmp"),
                 "PYTHONDONTWRITEBYTECODE": "1"},
        )
        assert r.returncode == 0, f"reblind failed: {r.stdout}\n{r.stderr}"
        inst_meta = load_json(os.path.join(inst, "INSTANCE.json"))
        d_sha = inst_meta["derived_sha256"]
        d_reg_path = os.path.join(inst, "public/campaign_reblinded.json")
        d_view_path = os.path.join(inst, "public/analyst_view.json")
        d_camp = load_json(d_reg_path)
        psi_map = load_json(os.path.join(inst, "referee_psi/psi_map.json"))
        sigma_map = load_json(os.path.join(inst, "referee_sigma/sigma_map.json"))
        seed_blk = load_json(os.path.join(inst, "referee_psi/pub_order_seed.json"))
        seed_blk = seed_blk.get("pub_order", seed_blk)

        # Copy analyst files into a clean isolated dir under TMP_DIR so analyst_v41 finds analyst.py + kfg_v41.py next to it
        an_bin = os.path.join(TMP_DIR, "an_bin")
        os.makedirs(an_bin)
        for rel, dst_name in [
            ("w10_tools/analyst/analyst.py", "analyst.py"),
            ("w10_tools/analyst/rule_s_v3.py", "rule_s_v3.py"),
            ("w10_tools/analyst/prereg_rule_s_v3.json", "prereg_rule_s_v3.json"),
            ("w13_campaign_v4_1/protocol/kfg_v41.py", "kfg_v41.py"),
            ("w13_campaign_v4_1/protocol/analyst_v41.py", "analyst_v41.py"),
        ]:
            shutil.copyfile(os.path.join(R6, rel), os.path.join(an_bin, dst_name))
        AN41_local = load_verified("w13_campaign_v4_1/protocol/analyst_v41.py", pins, "an41_local_tmp")
        # Override __file__ so analyze_v41 looks inside an_bin for analyst.py/kfg_v41.py
        spec_loc = importlib.util.spec_from_file_location("an41_bin", os.path.join(an_bin, "analyst_v41.py"))
        AN41_bin = importlib.util.module_from_spec(spec_loc)
        spec_loc.loader.exec_module(AN41_bin)

        ctx42 = RV42.Ctx42(d_reg_path, d_sha, R6, d_view_path)
        exporter_sha = pins["w10_tools/operator/export_shots.py"]
        prereg_path = os.path.join(an_bin, "prereg_rule_s_v3.json")

        bank = build_law_bank()

        # Helper to run ONE complete campaign through real analyst_v41 + referee_v42 (with F13 & C1!)
        rng_e2e = np.random.default_rng(2026120801)
        reg_ids_B = [p["id"] for p in d_camp["jobs"][1]["pubs"]]
        derived_order_B = PO.derive_order(seed_blk["seed"], reg_ids_B)

        def run_decision_path(case_name: str, setting: str = "K-median",
                              law_mod_A=None, law_mod_B=None,
                              cells_mod_A=None, cells_mod_B=None,
                              sub_mod_B=None, seed_mod=None,
                              override_decode_B=None):
            cdir = os.path.join(TMP_DIR, "cases", case_name)
            os.makedirs(cdir, exist_ok=True)
            L = bank[setting]

            def build_job(jidx: int, law_mod, cells_mod):
                job_obj = d_camp["jobs"][jidx]
                jname = job_obj["name"]
                pubs_cells = []
                for p in job_obj["pubs"]:
                    cid, role, shots = p["id"], p["role"], int(p["shots"])
                    if role == "target":
                        key = sigma_map["circuits"][cid]["key"]
                        law = L["target"][key]
                    elif role == "kat":
                        key = psi_map["circuits"][cid]["key"]
                        law = L["kat"][key]
                    elif role == "kf":
                        key = None
                        law = L["kf"]
                    else:
                        key = None
                        law = L["cal"][cid]
                    if law_mod is not None:
                        law = law_mod(cid, role, key, law, L)
                    cells = sample_cells(rng_e2e, law, shots)
                    if cells_mod is not None:
                        cells = cells_mod(cid, role, key, cells, shots)
                    pubs_cells.append((cid, cells, shots))
                sp = os.path.join(cdir, f"shots_{jname}.json")
                ssha = write_shot_file(sp, jname, d_sha, exporter_sha, pubs_cells)
                return sp, ssha

            spA, shaA = build_job(0, law_mod_A, cells_mod_A)
            spB, shaB = build_job(1, law_mod_B, cells_mod_B)
            out_an = os.path.join(cdir, "an_out")
            os.makedirs(out_an, exist_ok=True)
            an_res = AN41_bin.analyze_v41([spA, spB], d_view_path, d_reg_path, prereg_path, out_an, d_sha)
            decA, kfgA = an_res["A"]["decode"], an_res["A"]["kfg"]
            decB, kfgB = an_res["B"]["decode"], an_res["B"]["kfg"]
            if override_decode_B is not None:
                decB = override_decode_B(decB)
            pub = {
                "A": {"decode": decA["commitment_sha256"], "kfg": kfgA["commitment_sha256"]},
                "B": {"decode": decB["commitment_sha256"], "kfg": kfgB["commitment_sha256"]},
            }
            pub_shots = {"A": shaA, "B": shaB}
            refetch = {
                "A": {"job": "A", "state": "DONE", "ibm_job_id": "sim-A", "recorded_ibm_job_id": "sim-A", "reexport_sha256": shaA},
                "B": {"job": "B", "state": "DONE", "ibm_job_id": "sim-B", "recorded_ibm_job_id": "sim-B", "reexport_sha256": shaB},
            }
            sub_rec = OP.submission_record("B", d_sha, reg_ids_B, derived_order_B, derived_order_B, ibm_job_id="sim-B")
            if sub_mod_B is not None:
                sub_rec = sub_mod_B(sub_rec)
            s_ord = seed_mod(copy.deepcopy(seed_blk)) if seed_mod is not None else seed_blk

            gA = RV42.gate(ctx42, decA, kfgA, spA, psi_map, pub["A"], shaA, refetch_A=refetch["A"])
            pre = RV42.preseal(ctx42, {"A": decA, "B": decB}, {"A": spA, "B": spB}, pub, pub_shots, refetch=refetch)
            res = RV42.unseal(
                ctx42, pre, {"A": decA, "B": decB}, {"A": kfgA, "B": kfgB},
                {"A": spA, "B": spB}, psi_map, lambda: sigma_map, s_ord, sub_rec, pub,
            )
            return gA, res

        # 2. Targeted E2E decision-path fault tests
        e2e_faults = {}

        # Baseline honest
        gA, res = run_decision_path("honest_K_median", "K-median")
        e2e_faults["honest_K_median"] = {
            "ok": gA["action"] == "RUN_B" and res["outcome"] == "success" and res["n_certified_correct"] == 10 and res["n_false_reported"] == 0,
            "gate": gA["action"], "outcome": res["outcome"], "n_correct": res["n_certified_correct"],
            "n_false_reported": res["n_false_reported"], "p": res["randomisation"]["p"],
        }

        # KAT fault 1: global G<->Q swap (exact e1_swap_laws)
        def mod_gq_swap(cid, role, key, law, L):
            return L["swap"][key] if role in ("target", "kat") else law
        gA, res = run_decision_path("kat_gq_swap", "K-median", law_mod_A=mod_gq_swap, law_mod_B=mod_gq_swap)
        e2e_faults["kat_gq_swap"] = {
            "ok": gA["action"] == "STOP" and "SWAP_ALARM" in gA["reasons"] and res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0,
            "gate": gA["action"], "gate_reasons": gA["reasons"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
        }

        # KAT fault 2: ca <-> cb register swap
        perm_cacb = (4, 5, 6, 7, 0, 1, 2, 3)
        mod_cacb = lambda cid, role, key, law, L: permute_law_bits(law, perm_cacb)
        gA, res = run_decision_path("kat_ca_cb_swap", "K-median", law_mod_A=mod_cacb, law_mod_B=mod_cacb)
        e2e_faults["kat_ca_cb_swap"] = {
            "ok": gA["action"] == "STOP" and "CANARY_FAILURE" in gA["reasons"] and res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0,
            "gate": gA["action"], "gate_reasons": gA["reasons"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
        }

        # KAT fault 3: bit reversal inside ca and cb
        perm_rev = (3, 2, 1, 0, 7, 6, 5, 4)
        mod_rev = lambda cid, role, key, law, L: permute_law_bits(law, perm_rev)
        gA, res = run_decision_path("kat_bit_reverse", "K-median", law_mod_A=mod_rev, law_mod_B=mod_rev)
        e2e_faults["kat_bit_reverse"] = {
            "ok": gA["action"] == "STOP" and "CANARY_FAILURE" in gA["reasons"] and res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0,
            "gate": gA["action"], "gate_reasons": gA["reasons"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
        }

        # KAT fault 4: single adjacent bit swap (0 <-> 1)
        perm_01 = (1, 0, 2, 3, 4, 5, 6, 7)
        mod_01 = lambda cid, role, key, law, L: permute_law_bits(law, perm_01)
        gA, res = run_decision_path("kat_bit_swap_01", "K-median", law_mod_A=mod_01, law_mod_B=mod_01)
        e2e_faults["kat_bit_swap_01"] = {
            "ok": gA["action"] == "STOP" and "CANARY_FAILURE" in gA["reasons"] and res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0,
            "gate": gA["action"], "gate_reasons": gA["reasons"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
        }

        # KAT fault 5: constant key shift (d -> (d % 10) + 1)
        def mod_shift(cid, role, key, law, L):
            if role in ("target", "kat"):
                return L["target"][(key % 10) + 1]
            return law
        gA, res = run_decision_path("kat_key_shift", "K-median", law_mod_A=mod_shift, law_mod_B=mod_shift)
        e2e_faults["kat_key_shift"] = {
            "ok": gA["action"] == "STOP" and "PIPELINE_ERROR" in gA["reasons"] and res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0,
            "gate": gA["action"], "gate_reasons": gA["reasons"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
        }

        # KAT fault 6: pure noise KAT
        unif = np.full(256, 1.0 / 256.0)
        mod_kat_noise = lambda cid, role, key, law, L: unif if role == "kat" else law
        gA, res = run_decision_path("kat_pure_noise", "K-median", law_mod_A=mod_kat_noise)
        e2e_faults["kat_pure_noise"] = {
            "ok": gA["action"] == "STOP" and "KAT_NOT_CERTIFIED" in gA["reasons"] and res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0,
            "gate": gA["action"], "gate_reasons": gA["reasons"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
        }

        # KAT fault 7: sorted rows -> ORDER_GUARD
        mod_sort = lambda cid, role, key, cells, shots: np.sort(cells) if role == "kat" else cells
        gA, res = run_decision_path("kat_sorted_rows_order_guard", "K-median", cells_mod_A=mod_sort)
        e2e_faults["kat_sorted_rows_order_guard"] = {
            "ok": gA["action"] == "STOP" and "ORDER_GUARD" in gA["reasons"] and res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0,
            "gate": gA["action"], "gate_reasons": gA["reasons"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
        }

        # KAT fault 8: truncated Job A -> INCOMPLETE_OR_MALFORMED_JOB
        mod_trunc = lambda cid, role, key, cells, shots: cells[:-10] if role == "kat" else cells
        gA, res = run_decision_path("kat_truncated_job_A", "K-median", cells_mod_A=mod_trunc)
        e2e_faults["kat_truncated_job_A"] = {
            "ok": gA["action"] == "STOP" and "INCOMPLETE_OR_MALFORMED_JOB" in gA["reasons"] and res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0,
            "gate": gA["action"], "gate_reasons": gA["reasons"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
        }

        # Canary failures in Job A (each of CALA, CALB, CALC, CALD) and Job B (CALC)
        for cal_id in ("CALA", "CALB", "CALC", "CALD"):
            bad_cell = (pattern_cell(c43["calibration"]["patterns"][cal_id]) ^ 0x01)
            bad_law = np.zeros(256)
            bad_law[bad_cell] = 1.0
            def _m_cal(cid, role, key, law, L, target_cal=cal_id, bl=bad_law):
                return bl if cid == target_cal else law
            gA, res = run_decision_path(f"canary_fail_A_{cal_id}", "K-median", law_mod_A=_m_cal)
            e2e_faults[f"canary_fail_A_{cal_id}"] = {
                "ok": gA["action"] == "STOP" and "CANARY_FAILURE" in gA["reasons"] and res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0,
                "gate": gA["action"], "gate_reasons": gA["reasons"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
            }

        bad_calc_law = np.zeros(256)
        bad_calc_law[pattern_cell(c43["calibration"]["patterns"]["CALC"]) ^ 0x04] = 1.0
        def mod_calB_plus_wrong_tgt(cid, role, key, law, L):
            if cid == "CALC":
                return bad_calc_law
            if role == "target":
                return L["target"][(key % 10) + 1]  # all targets wrong!
            return law
        gA, res = run_decision_path("canary_fail_B_only", "K-median", law_mod_B=mod_calB_plus_wrong_tgt)
        e2e_faults["canary_fail_B_only"] = {
            "ok": (
                gA["action"] == "RUN_B"
                and res["outcome"] == "no-conclusion"
                and res["n_false_reported"] == 0
                and res["trail"][-1]["validity"] == "INVALID"
                and "CANARY_FAILURE" in res["trail"][-1]["reasons"]
            ),
            "gate": gA["action"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
            "B_reasons": res["trail"][-1]["reasons"],
        }

        # Replica KAT mismatch 1: Job B-only G<->Q swap (targets + replica KATs)
        gA, res = run_decision_path("replica_kat_gq_swap_B_only", "K-layered", law_mod_B=mod_gq_swap)
        e2e_faults["replica_kat_gq_swap_B_only"] = {
            "ok": (
                gA["action"] == "RUN_B"
                and res["outcome"] == "no-conclusion"
                and res["n_false_reported"] == 0
                and res["trail"][-1]["validity"] == "INVALID"
                and "REPLICA_KAT_WRONG_KEY" in res["trail"][-1]["reasons"]
            ),
            "gate": gA["action"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
            "B_reasons": res["trail"][-1]["reasons"],
        }

        # Replica KAT mismatch 2: Job B-only uncertified replica KAT (noise) + swapped targets (strict rev-1 rule!)
        def mod_B_strict_replica(cid, role, key, law, L):
            if role == "kat":
                return unif
            if role == "target":
                return L["swap"][key]
            return law
        gA, res = run_decision_path("replica_kat_uncertified_strict_B_only", "K-layered", law_mod_B=mod_B_strict_replica)
        e2e_faults["replica_kat_uncertified_strict_B_only"] = {
            "ok": (
                gA["action"] == "RUN_B"
                and res["outcome"] == "no-conclusion"
                and res["n_false_reported"] == 0
                and res["trail"][-1]["validity"] == "INVALID"
                and "REPLICA_KAT_NOT_CERTIFIED_STRICT" in res["trail"][-1]["reasons"]
            ),
            "gate": gA["action"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
            "B_reasons": res["trail"][-1]["reasons"],
        }

        # Job B PUB-order swaps (submitted swap, returned swap, missing record, wrong seed)
        def sub_swap_submitted(rec):
            r2 = copy.deepcopy(rec)
            r2["submitted_ids"][0], r2["submitted_ids"][1] = r2["submitted_ids"][1], r2["submitted_ids"][0]
            return r2
        gA, res = run_decision_path("pub_order_submitted_swap", "K-median", sub_mod_B=sub_swap_submitted)
        e2e_faults["pub_order_submitted_swap"] = {
            "ok": (
                res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0
                and res["trail"][-1]["validity"] == "INVALID"
                and "PUB_ORDER_MISMATCH" in res["trail"][-1]["reasons"]
            ),
            "outcome": res["outcome"], "n_false_reported": res["n_false_reported"], "B_reasons": res["trail"][-1]["reasons"],
        }

        def sub_swap_returned(rec):
            r2 = copy.deepcopy(rec)
            r2["returned_metadata_ids"][0], r2["returned_metadata_ids"][1] = r2["returned_metadata_ids"][1], r2["returned_metadata_ids"][0]
            return r2
        gA, res = run_decision_path("pub_order_returned_swap", "K-median", sub_mod_B=sub_swap_returned)
        e2e_faults["pub_order_returned_swap"] = {
            "ok": (
                res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0
                and res["trail"][-1]["validity"] == "INVALID"
                and "PUB_ORDER_RETURNED_METADATA_MISMATCH" in res["trail"][-1]["reasons"]
            ),
            "outcome": res["outcome"], "n_false_reported": res["n_false_reported"], "B_reasons": res["trail"][-1]["reasons"],
        }

        gA, res = run_decision_path("pub_order_missing_record", "K-median", sub_mod_B=lambda _r: None)
        e2e_faults["pub_order_missing_record"] = {
            "ok": (
                res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0
                and res["trail"][-1]["validity"] == "INVALID"
                and "PUB_ORDER_RECORD_MISSING" in res["trail"][-1]["reasons"]
            ),
            "outcome": res["outcome"], "n_false_reported": res["n_false_reported"], "B_reasons": res["trail"][-1]["reasons"],
        }

        def bad_seed(sb):
            sb["seed"] = ("0" if sb["seed"][0] != "0" else "1") + sb["seed"][1:]
            return sb
        gA, res = run_decision_path("pub_order_wrong_seed", "K-median", seed_mod=bad_seed)
        e2e_faults["pub_order_wrong_seed"] = {
            "ok": (
                res["outcome"] == "no-conclusion" and res["n_false_reported"] == 0
                and res["trail"][-1]["validity"] == "INVALID"
                and "PUB_ORDER_COMMITMENT_MISMATCH" in res["trail"][-1]["reasons"]
            ),
            "outcome": res["outcome"], "n_false_reported": res["n_false_reported"], "B_reasons": res["trail"][-1]["reasons"],
        }

        # Duplicate-key common-mode copy fault (global -> KF-G + KAT STOP)
        mod_copy_all = lambda cid, role, key, law, L: mix_copy_map(law, 0.20, lambda u: u) if role != "cal" else law
        gA, res = run_decision_path("common_mode_copy_id_global", "K-median", law_mod_A=mod_copy_all, law_mod_B=mod_copy_all)
        e2e_faults["common_mode_copy_id_global"] = {
            "ok": (
                gA["action"] == "STOP"
                and "KF_G_ALARM" in gA["reasons"]
                and res["outcome"] == "no-conclusion"
                and res["n_false_reported"] == 0
            ),
            "gate": gA["action"], "gate_reasons": gA["reasons"], "outcome": res["outcome"], "n_false_reported": res["n_false_reported"],
        }

        # Duplicate-key target-only copy_id fault -> Job B VALID, dup_key_block blocks ALL duplicates -> 0 false certs!
        mod_copy_tgt = lambda cid, role, key, law, L: mix_copy_map(law, 0.30, lambda u: u) if role == "target" else law
        gA, res = run_decision_path("dup_key_block_target_copy_id", "K-median", law_mod_B=mod_copy_tgt)
        e2e_faults["dup_key_block_target_copy_id"] = {
            "ok": (
                gA["action"] == "RUN_B"
                and res["n_false_reported"] == 0
                and res["duplicate"]["flag"] is True
                and res["duplicate"]["n_blocked"] >= 2
                and res["duplicate"]["n_false_removed"] >= 1
                and res["outcome"] in ("no-conclusion", "partial (DUPLICATE_KEY)")
            ),
            "outcome": res["outcome"],
            "v41_outcome": res["v41_outcome"],
            "n_false_raw": res["n_false_raw"],
            "n_false_reported": res["n_false_reported"],
            "duplicate": res["duplicate"],
        }

        # ==============================================================================
        # 3. Large-Scale Monte Carlo Fault Simulations through exact v4.3 rules
        # ==============================================================================
        rng_mc = np.random.default_rng(2026120899)
        alpha_kf = float(c43["kf_g"]["alpha_KF"])
        split_num, split_den = (int(x) for x in c43["kf_g"]["split"])
        thr_kfg = math.log(1.0 / alpha_kf)
        N_T = int(c43["N_T"])
        N_CAL_A_LONG = 8192
        N_CAL_SHORT = 2048
        kfg_lambdas = np.array(c43["kf_g"]["lambdas"], dtype=float)

        # Fast exact vectorized KF-G & Rule S evaluator matching pinned kfg_v41 + rule_s_v3
        def fast_rule_s_and_kfg(laws_list: list[np.ndarray], n_trials: int, N: int, is_kf: bool = False):
            """Vectorized exact multinomial draw of (D0, D1) with exact split (t mod 8 < 2 -> n0 = N/4, n1 = 3N/4).
            Under i.i.d. sampling from a law, the counts on D0 and D1 are exact independent Multinomial(n0, p) and
            Multinomial(n1, p), and order_guard never flags i.i.d. rows (checked in E2E above)."""
            n0 = N // 4
            n1 = N - n0
            # Verify split sizes match t mod 8 < 2
            assert n0 == int(np.sum((np.arange(N) % 8) < 2))
            M = len(laws_list)
            d0 = np.empty((M * n_trials, 256), dtype=np.int64)
            d1 = np.empty((M * n_trials, 256), dtype=np.int64)
            for i, p in enumerate(laws_list):
                p = np.asarray(p, dtype=float)
                p = p / p.sum()
                d0[i * n_trials:(i + 1) * n_trials] = rng_mc.multinomial(n0, p, size=n_trials)
                d1[i * n_trials:(i + 1) * n_trials] = rng_mc.multinomial(n1, p, size=n_trials)
            full = d0 + d1
            dec = rs.decide_batch(full, d0, d1, return_pairs=False)
            cert = dec["certified"].reshape(M, n_trials)
            dhat = dec["d_hat"].reshape(M, n_trials)
            indep_rej = dec["indep_reject"].reshape(M, n_trials)
            kfg_alarm = None
            if is_kf:
                # Exact vectorized kfg_v41.kfg_table formula!
                c0 = d0.astype(float)
                c1 = d1.astype(float)
                emp = (c0 + 0.5) / (n0 + 128.0)
                c0_2d = c0.reshape(-1, 16, 16)
                pa0 = (c0_2d.sum(axis=2) + 0.5) / (n0 + 8.0)
                pb0 = (c0_2d.sum(axis=1) + 0.5) / (n0 + 8.0)
                prod0 = (pa0[:, :, None] * pb0[:, None, :]).reshape(-1, 256)
                c1_2d = c1.reshape(-1, 16, 16)
                cu1 = c1_2d.sum(axis=2)
                cv1 = c1_2d.sum(axis=1)
                with np.errstate(divide="ignore", invalid="ignore"):
                    ll_null = (
                        np.where(cu1 > 0, cu1 * np.log(cu1 / n1), 0.0).sum(axis=1)
                        + np.where(cv1 > 0, cv1 * np.log(cv1 / n1), 0.0).sum(axis=1)
                    )
                log_es = np.empty((len(kfg_lambdas), M * n_trials), dtype=float)
                for li, lam in enumerate(kfg_lambdas):
                    q = lam * emp + (1.0 - lam) * prod0
                    log_es[li] = (c1 * np.log(q)).sum(axis=1) - ll_null
                mmax = log_es.max(axis=0)
                log_E = mmax + np.log(np.exp(log_es - mmax[None, :]).mean(axis=0))
                kfg_alarm = (log_E >= thr_kfg).reshape(M, n_trials)
            return cert, dhat, indep_rej, kfg_alarm

        # Cross-check vectorized KF-G against pinned kfg_v41.kfg_table on 50 random tables (<= 1e-12)
        kfg_max_diff = 0.0
        for _ in range(50):
            cells_chk = sample_cells(rng_mc, mix_copy_map(bank["K-median"]["kf"], 0.15, lambda u: u), N_T)
            r_pin = KG.kfg_table(cells_chk, alpha_kf, split_num, split_den)
            m0 = (np.arange(N_T) % 8) < 2
            c0 = np.bincount(cells_chk[m0], minlength=256).astype(float)
            c1 = np.bincount(cells_chk[~m0], minlength=256).astype(float)
            n0, n1 = int(m0.sum()), int((~m0).sum())
            emp = (c0 + 0.5) / (n0 + 128.0)
            c0_2d = c0.reshape(16, 16)
            prod0 = np.outer((c0_2d.sum(1) + 0.5) / (n0 + 8.0), (c0_2d.sum(0) + 0.5) / (n0 + 8.0)).ravel()
            c1_2d = c1.reshape(16, 16)
            cu1, cv1 = c1_2d.sum(1), c1_2d.sum(0)
            with np.errstate(divide="ignore", invalid="ignore"):
                ll_null = (
                    np.where(cu1 > 0, cu1 * np.log(cu1 / n1), 0.0).sum()
                    + np.where(cv1 > 0, cv1 * np.log(cv1 / n1), 0.0).sum()
                )
            les = [float((c1 * np.log(lam * emp + (1.0 - lam) * prod0)).sum() - ll_null) for lam in kfg_lambdas]
            mm = max(les)
            le_vec = mm + math.log(sum(math.exp(x - mm) for x in les) / len(les))
            kfg_max_diff = max(kfg_max_diff, abs(le_vec - r_pin["log_E"]))
        assert kfg_max_diff < 1e-9, f"KF-G vectorization mismatch: {kfg_max_diff}"

        def check_canary_mc(cal_laws: dict[str, np.ndarray], shots_map: dict[str, int], n_trials: int) -> np.ndarray:
            ok = np.ones(n_trials, dtype=bool)
            for cid, law in cal_laws.items():
                exp_c = pattern_cell(c43["calibration"]["patterns"][cid])
                p = law / law.sum()
                draws = rng_mc.multinomial(shots_map[cid], p, size=n_trials)
                ok &= (draws.argmax(axis=1) == exp_c)
            return ok

        def sim_mc_scenario(name: str, setting: str, n_trials: int,
                            law_fn_A, law_fn_B, slot_fault_B=None):
            """Simulate `n_trials` full campaigns under frozen v4.3 rules (plus counterfactual rev 1 & v4.1)."""
            L = bank[setting]
            # Job A: KAT(2), KAT(3), KF, CALA..CALD
            laws_A_kat = [law_fn_A("kat", k, L["kat"][k], L) for k in (2, 3)]
            law_A_kf = [law_fn_A("kf", None, L["kf"], L)]
            cals_A = {cid: law_fn_A("cal", cid, L["cal"][cid], L) for cid in ("CALA", "CALB", "CALC", "CALD")}

            katA_cert, katA_dhat, _, _ = fast_rule_s_and_kfg(laws_A_kat, n_trials, N_T, is_kf=False)
            kfA_cert, _, kfA_ind, kfA_kfg = fast_rule_s_and_kfg(law_A_kf, n_trials, N_T, is_kf=True)
            calA_ok = check_canary_mc(cals_A, {"CALA": N_CAL_A_LONG, "CALB": N_CAL_A_LONG, "CALC": N_CAL_SHORT, "CALD": N_CAL_SHORT}, n_trials)

            katA_pass = (katA_cert[0] & (katA_dhat[0] == 2) & katA_cert[1] & (katA_dhat[1] == 3))
            kfA_v4_ok = (~kfA_cert[0]) & (~kfA_ind[0])
            gate_rev1_runB = calA_ok & katA_pass & kfA_v4_ok
            gate_v43_runB = gate_rev1_runB & (~kfA_kfg[0])

            # Job B: 10 targets (keys 1..10), 2 replica KATs (2, 3), 1 KF replica, 4 canaries
            # If slot_fault_B is given: (n_slots_affected, fault_transform), each trial gets a uniform random
            # permutation of the 17 Job B PUBs (representing Job B PUB-order randomisation)!
            if slot_fault_B is None:
                laws_B_tgt = [law_fn_B("target", d, L["target"][d], L) for d in range(1, 11)]
                laws_B_kat = [law_fn_B("kat", k, L["kat"][k], L) for k in (2, 3)]
                law_B_kf = [law_fn_B("kf", None, L["kf"], L)]
                cals_B = {cid: law_fn_B("cal", cid, L["cal"][cid], L) for cid in ("CALA", "CALB", "CALC", "CALD")}

                tgt_cert, tgt_dhat, _, _ = fast_rule_s_and_kfg(laws_B_tgt, n_trials, N_T, is_kf=False)
                katB_cert, katB_dhat, _, _ = fast_rule_s_and_kfg(laws_B_kat, n_trials, N_T, is_kf=False)
                kfB_cert, _, kfB_ind, kfB_kfg = fast_rule_s_and_kfg(law_B_kf, n_trials, N_T, is_kf=True)
                calB_ok = check_canary_mc(cals_B, {"CALA": N_CAL_SHORT, "CALB": N_CAL_SHORT, "CALC": N_CAL_SHORT, "CALD": N_CAL_SHORT}, n_trials)
            else:
                n_slots, fault_tf = slot_fault_B
                # Draw both clean and faulty outcomes for each PUB, then select per trial via uniform random slot permutation!
                laws_clean_tgt = [L["target"][d] for d in range(1, 11)]
                laws_fault_tgt = [fault_tf(L["target"][d]) for d in range(1, 11)]
                laws_clean_kat = [L["kat"][k] for k in (2, 3)]
                laws_fault_kat = [fault_tf(L["kat"][k]) for k in (2, 3)]
                laws_clean_kf = [L["kf"]]
                laws_fault_kf = [fault_tf(L["kf"])]
                cals_clean = {cid: L["cal"][cid] for cid in ("CALA", "CALB", "CALC", "CALD")}
                cals_fault = {cid: fault_tf(L["cal"][cid]) for cid in ("CALA", "CALB", "CALC", "CALD")}

                tc0, td0, _, _ = fast_rule_s_and_kfg(laws_clean_tgt, n_trials, N_T, False)
                tc1, td1, _, _ = fast_rule_s_and_kfg(laws_fault_tgt, n_trials, N_T, False)
                kc0, kd0, _, _ = fast_rule_s_and_kfg(laws_clean_kat, n_trials, N_T, False)
                kc1, kd1, _, _ = fast_rule_s_and_kfg(laws_fault_kat, n_trials, N_T, False)
                fc0, _, fi0, fg0 = fast_rule_s_and_kfg(laws_clean_kf, n_trials, N_T, True)
                fc1, _, fi1, fg1 = fast_rule_s_and_kfg(laws_fault_kf, n_trials, N_T, True)
                # For each trial, pick a random permutation of the 17 PUB indices: 0..9 targets, 10..11 KATs, 12 KF, 13..16 CALs
                # Under rev 1 (NO PUB-order randomisation), slots 0..n_slots-1 are FIXED to indices 0..n_slots-1 (targets!).
                # Under v4.1/v4.3 (randomised PUB order), slots 0..n_slots-1 hit a uniformly random subset of size n_slots of 0..16!
                hit = np.zeros((17, n_trials), dtype=bool)
                for ti in range(n_trials):
                    perm = rng_mc.permutation(17)
                    hit[perm[:n_slots], ti] = True
                tgt_cert = np.where(hit[:10], tc1, tc0)
                tgt_dhat = np.where(hit[:10], td1, td0)
                katB_cert = np.where(hit[10:12], kc1, kc0)
                katB_dhat = np.where(hit[10:12], kd1, kd0)
                kfB_cert = np.where(hit[12:13], fc1, fc0)
                kfB_ind = np.where(hit[12:13], fi1, fi0)
                kfB_kfg = np.where(hit[12:13], fg1, fg0)
                calB_ok = np.ones(n_trials, dtype=bool)
                for idx_c, cid in enumerate(("CALA", "CALB", "CALC", "CALD")):
                    ok0 = check_canary_mc({cid: cals_clean[cid]}, {cid: N_CAL_SHORT}, n_trials)
                    ok1 = check_canary_mc({cid: cals_fault[cid]}, {cid: N_CAL_SHORT}, n_trials)
                    calB_ok &= np.where(hit[13 + idx_c], ok1, ok0)

            katB_strict_ok = (katB_cert[0] & (katB_dhat[0] == 2) & katB_cert[1] & (katB_dhat[1] == 3))
            kfB_v4_ok = (~kfB_cert[0]) & (~kfB_ind[0])

            valid_rev1 = gate_rev1_runB & calB_ok & katB_strict_ok & kfB_v4_ok
            valid_v41 = gate_v43_runB & calB_ok & katB_strict_ok & kfB_v4_ok & (~kfB_kfg[0])
            valid_v43 = valid_v41  # same validity; v4.3 adds duplicate_key_block!

            true_keys = np.arange(1, 11)[:, None]
            raw_cert_key = np.where(tgt_cert, tgt_dhat, 0)  # (10, n_trials)
            raw_false = (raw_cert_key != 0) & (raw_cert_key != true_keys)
            raw_correct = (raw_cert_key == true_keys)

            # Apply exact duplicate_key_block vectorized over all trials
            # Count multiplicities of each key k=1..10 per trial
            blocked = np.zeros_like(tgt_cert)
            for k in range(1, 11):
                m = (raw_cert_key == k)
                is_dup = m.sum(axis=0) >= 2
                blocked |= (m & is_dup[None, :])
            v43_cert_key = np.where(blocked, 0, raw_cert_key)
            v43_false = (v43_cert_key != 0) & (v43_cert_key != true_keys)
            v43_correct = (v43_cert_key == true_keys)

            fc_rev1 = int((valid_rev1 & raw_false.any(axis=0)).sum())
            fc_v41 = int((valid_v41 & raw_false.any(axis=0)).sum())
            fc_v43 = int((valid_v43 & v43_false.any(axis=0)).sum())
            succ_v43 = int((valid_v43 & (v43_correct.sum(axis=0) == 10) & (~v43_false.any(axis=0))).sum())
            dup_triggered = int((valid_v43 & blocked.any(axis=0)).sum())

            # Check joint claim J (p <= 1e-6 <=> n_false_after_block == 0 and n_correct_after_block >= 8)
            # Also verify exact perm_pvalue on any trial with false certs after block (should be 0 for in-scope faults!)
            j_with_false_v43 = 0
            if fc_v43 > 0:
                true_map_mc = {f"T{i}": i for i in range(1, 11)}
                for ti in np.where(valid_v43 & v43_false.any(axis=0))[0]:
                    cmap = {f"T{i}": int(v43_cert_key[i - 1, ti]) for i in range(1, 11)}
                    pv = RX.perm_pvalue(cmap, true_map_mc)
                    if pv["p_float"] <= 1e-6:
                        j_with_false_v43 += 1

            return {
                "scenario": name,
                "setting": setting,
                "n_trials": n_trials,
                "gate_A_stop_v43": int((~gate_v43_runB).sum()),
                "job_B_valid_v43": int(valid_v43.sum()),
                "success_v43": succ_v43,
                "dup_block_triggered_v43": dup_triggered,
                "false_cert_campaigns_v43": fc_v43,
                "false_cert_campaigns_v41_counterfactual": fc_v41,
                "false_cert_campaigns_rev1_counterfactual": fc_rev1,
                "j_claim_with_false_v43": j_with_false_v43,
            }

        id_fn = lambda role, key, law, L: law
        mc_results = []
        N_MC = 2000

        # Honest baseline
        mc_results.append(sim_mc_scenario("honest_baseline", "K-median", N_MC, id_fn, id_fn))
        # KAT global faults
        mc_results.append(sim_mc_scenario("kat_global_gq_swap", "K-median", N_MC,
                                          lambda r, k, l, L: L["swap"][k] if r in ("target", "kat") else l,
                                          lambda r, k, l, L: L["swap"][k] if r in ("target", "kat") else l))
        mc_results.append(sim_mc_scenario("kat_global_gq_swap_Klayered", "K-layered", N_MC,
                                          lambda r, k, l, L: L["swap"][k] if r in ("target", "kat") else l,
                                          lambda r, k, l, L: L["swap"][k] if r in ("target", "kat") else l))
        mc_results.append(sim_mc_scenario("kat_global_ca_cb_swap", "K-median", N_MC,
                                          lambda r, k, l, L: permute_law_bits(l, perm_cacb),
                                          lambda r, k, l, L: permute_law_bits(l, perm_cacb)))
        mc_results.append(sim_mc_scenario("kat_global_bit_reverse", "K-median", N_MC,
                                          lambda r, k, l, L: permute_law_bits(l, perm_rev),
                                          lambda r, k, l, L: permute_law_bits(l, perm_rev)))
        # Replica KAT Job B-only faults
        mc_results.append(sim_mc_scenario("replica_kat_B_only_gq_swap", "K-layered", N_MC, id_fn,
                                          lambda r, k, l, L: L["swap"][k] if r in ("target", "kat") else l))
        mc_results.append(sim_mc_scenario("replica_kat_B_only_uncertified_strict", "K-layered", N_MC, id_fn,
                                          lambda r, k, l, L: unif if r == "kat" else (L["swap"][k] if r == "target" else l)))
        # Common-mode copy / kf_gap families
        mc_results.append(sim_mc_scenario("common_copy_id_eps020", "K-median", N_MC,
                                          lambda r, k, l, L: mix_copy_map(l, 0.20, lambda u: u) if r != "cal" else l,
                                          lambda r, k, l, L: mix_copy_map(l, 0.20, lambda u: u) if r != "cal" else l))
        mc_results.append(sim_mc_scenario("common_copy_neg_eps020", "K-median", N_MC,
                                          lambda r, k, l, L: mix_copy_map(l, 0.20, lambda u: (-u) & 15) if r != "cal" else l,
                                          lambda r, k, l, L: mix_copy_map(l, 0.20, lambda u: (-u) & 15) if r != "cal" else l))
        mc_results.append(sim_mc_scenario("common_copy_mul10_eps04725_Kgood", "K-good", N_MC,
                                          lambda r, k, l, L: mix_copy_map(l, 0.4725, lambda u: (10 * u) & 15) if r != "cal" else l,
                                          lambda r, k, l, L: mix_copy_map(l, 0.4725, lambda u: (10 * u) & 15) if r != "cal" else l))
        mc_results.append(sim_mc_scenario("common_map28_eps045_Kmedian", "K-median", N_MC,
                                          lambda r, k, l, L: mix_copy_map(l, 0.45, lambda u: (2 * u) & 15 if u < 8 else (8 * u) & 15) if r != "cal" else l,
                                          lambda r, k, l, L: mix_copy_map(l, 0.45, lambda u: (2 * u) & 15 if u < 8 else (8 * u) & 15) if r != "cal" else l))
        # Job B slot-bound copy_id faults (protected by Job B PUB-order randomisation + replica KAT + KF-G + dup_key_block)
        mc_results.append(sim_mc_scenario("slot_bound_B_slots0_4_copy_id_eps020", "K-median", N_MC, id_fn, id_fn,
                                          slot_fault_B=(5, lambda l: mix_copy_map(l, 0.20, lambda u: u))))
        mc_results.append(sim_mc_scenario("slot_bound_B_slots0_9_copy_id_eps020", "K-median", N_MC, id_fn, id_fn,
                                          slot_fault_B=(10, lambda l: mix_copy_map(l, 0.20, lambda u: u))))
        # Target-only common-mode copy_id (protected by dup_key_block -> 0 false!)
        mc_results.append(sim_mc_scenario("target_only_copy_id_eps025_dup_block", "K-median", N_MC, id_fn,
                                          lambda r, k, l, L: mix_copy_map(l, 0.25, lambda u: u) if r == "target" else l))

        # Separately reported known limitation (outside C_tau): target-only mirror map (vneg)
        target_only_mirror_note = sim_mc_scenario(
            "documented_limitation_target_only_vneg_eps062", "K-median", 500, id_fn,
            lambda r, k, l, L: mix_vneg_map(l, 0.62) if r == "target" else l
        )

        mc_in_scope_total = sum(r["n_trials"] for r in mc_results)
        mc_in_scope_false = sum(r["false_cert_campaigns_v43"] for r in mc_results)

        # ==============================================================================
        # 4. p = NOT COMPUTED Exception Resilience (H-D8 item 5, rule_v42_extras v3 & referee_v42.unseal)
        # ==============================================================================
        p_fallback_tests = {}
        exc_classes = [
            ValueError, ArithmeticError, ZeroDivisionError, RuntimeError,
            TypeError, MemoryError, RecursionError, KeyError,
        ]
        tids_10 = [f"T{i:02d}" for i in range(1, 11)]
        true_10 = {tids_10[i]: i + 1 for i in range(10)}
        cert_cases = {
            "success_10": {tids_10[i]: i + 1 for i in range(10)},
            "partial_7": {tids_10[i]: (i + 1 if i < 7 else 0) for i in range(10)},
            "partial_dup": {**{tids_10[i]: i + 1 for i in range(8)}, tids_10[8]: 1, tids_10[9]: 0},
            "false_1": {**{tids_10[i]: i + 1 for i in range(9)}, tids_10[9]: 1 if False else 9},
            "false_distinct": {tids_10[0]: 2, **{tids_10[i]: 0 for i in range(1, 10)}},
            "no_cert": {tids_10[i]: 0 for i in range(10)},
        }
        del cert_cases["false_1"]

        # 4a. Inject every Exception class into RX.null_counts -> verify target_statuses_v42 NEVER raises & matches baseline
        orig_null_counts = RX.null_counts
        n_rx_pass = 0
        n_rx_total = 0
        rx_details = []
        for exc_cls in exc_classes:
            for cname, cmap in cert_cases.items():
                base = RX.target_statuses_v42(cmap, true_10)
                def _boom(*_a, _ec=exc_cls, **_kw):
                    raise _ec("injected synthetic failure")
                RX.null_counts = _boom
                try:
                    got = RX.target_statuses_v42(cmap, true_10)
                finally:
                    RX.null_counts = orig_null_counts
                n_rx_total += 1
                ok = (
                    got["outcome"] == base["outcome"]
                    and got["outcome_base"] == base["outcome_base"]
                    and got["status"] == base["status"]
                    and got["n_correct"] == base["n_correct"]
                    and got["n_false"] == base["n_false"]
                    and got["n_blocked"] == base["n_blocked"]
                    and got["flags"] == base["flags"]
                    and got["randomisation"]["computed"] is False
                    and got["randomisation"]["p"] == "NOT COMPUTED"
                    and got["randomisation"]["error_type"] == exc_cls.__name__
                )
                if ok:
                    n_rx_pass += 1
                else:
                    rx_details.append({"exc": exc_cls.__name__, "case": cname, "ok": False})
        p_fallback_tests["rule_v42_extras_null_counts_exceptions"] = {
            "ok": n_rx_pass == n_rx_total,
            "passed": n_rx_pass,
            "total": n_rx_total,
            "exceptions_tested": [e.__name__ for e in exc_classes],
            "cases_tested": sorted(cert_cases.keys()),
            "failures": rx_details,
        }

        # 4b. Inject every Exception class into ctx42.RX.target_statuses_v42 when compute_p=True
        #     to test referee_v42.unseal's try/except compute_p=False fallback!
        gA_base, res_base = run_decision_path("p_fallback_base", "K-median")
        cdir_base = os.path.join(TMP_DIR, "cases/p_fallback_base")
        decA_b = load_json(os.path.join(cdir_base, "an_out/decode_A.json"))
        decB_b = load_json(os.path.join(cdir_base, "an_out/decode_B.json"))
        kfgA_b = load_json(os.path.join(cdir_base, "an_out/kfg_A.json"))
        kfgB_b = load_json(os.path.join(cdir_base, "an_out/kfg_B.json"))
        spA_b = os.path.join(cdir_base, "shots_A.json")
        spB_b = os.path.join(cdir_base, "shots_B.json")
        shaA_b, shaB_b = sha256_file(spA_b), sha256_file(spB_b)
        pub_b = {
            "A": {"decode": decA_b["commitment_sha256"], "kfg": kfgA_b["commitment_sha256"]},
            "B": {"decode": decB_b["commitment_sha256"], "kfg": kfgB_b["commitment_sha256"]},
        }
        refetch_b = {
            "A": {"job": "A", "state": "DONE", "ibm_job_id": "sim-A", "recorded_ibm_job_id": "sim-A", "reexport_sha256": shaA_b},
            "B": {"job": "B", "state": "DONE", "ibm_job_id": "sim-B", "recorded_ibm_job_id": "sim-B", "reexport_sha256": shaB_b},
        }
        sub_b = OP.submission_record("B", d_sha, reg_ids_B, derived_order_B, derived_order_B, ibm_job_id="sim-B")
        pre_b = RV42.preseal(ctx42, {"A": decA_b, "B": decB_b}, {"A": spA_b, "B": spB_b}, pub_b, {"A": shaA_b, "B": shaB_b}, refetch=refetch_b)

        orig_ts = ctx42.RX.target_statuses_v42
        n_unseal_pass = 0
        for exc_cls in exc_classes:
            def _ts_boom(cert_v41, true_map, key_set=ctx42.RX.KEY_SET_R11, compute_p=True, _ec=exc_cls, _orig=orig_ts):
                if compute_p:
                    raise _ec("injected failure in target_statuses_v42")
                return _orig(cert_v41, true_map, key_set=key_set, compute_p=False)
            ctx42.RX.target_statuses_v42 = _ts_boom
            try:
                res_fb = RV42.unseal(
                    ctx42, pre_b, {"A": decA_b, "B": decB_b}, {"A": kfgA_b, "B": kfgB_b},
                    {"A": spA_b, "B": spB_b}, psi_map, lambda: sigma_map, seed_blk, sub_b, pub_b,
                )
            finally:
                ctx42.RX.target_statuses_v42 = orig_ts
            ok_u = (
                res_fb["outcome"] == res_base["outcome"] == "success"
                and res_fb["n_certified_correct"] == res_base["n_certified_correct"] == 10
                and res_fb["n_false_reported"] == 0
                and res_fb["randomisation"]["computed"] is False
                and res_fb["randomisation"]["p"] == "NOT COMPUTED"
                and res_fb["randomisation"]["error_type"] == exc_cls.__name__
            )
            if ok_u:
                n_unseal_pass += 1
        p_fallback_tests["referee_v42_unseal_compute_p_false_fallback"] = {
            "ok": n_unseal_pass == len(exc_classes),
            "passed": n_unseal_pass,
            "total": len(exc_classes),
            "exceptions_tested": [e.__name__ for e in exc_classes],
        }

        all_ok = (
            canary_perm["ok"]
            and all(v["ok"] for v in e2e_faults.values())
            and mc_in_scope_false == 0
            and mc_results[0]["success_v43"] >= int(0.99 * N_MC)
            and target_only_mirror_note["j_claim_with_false_v43"] == 0
            and all(v["ok"] for v in p_fallback_tests.values())
        )
        out = {
            "test": "t6_pipeline_faults",
            "ok": all_ok,
            "canary_8bit_permutation_proof": canary_perm,
            "kfg_vectorized_vs_pinned_max_abs_diff": kfg_max_diff,
            "e2e_decision_path_faults": e2e_faults,
            "mc_in_scope_summary": {
                "n_scenarios": len(mc_results),
                "total_campaigns": mc_in_scope_total,
                "total_false_cert_campaigns_v43": mc_in_scope_false,
                "total_false_cert_v41_counterfactual": sum(r["false_cert_campaigns_v41_counterfactual"] for r in mc_results),
                "total_false_cert_rev1_counterfactual": sum(r["false_cert_campaigns_rev1_counterfactual"] for r in mc_results),
                "honest_K_median_success": f"{mc_results[0]['success_v43']}/{mc_results[0]['n_trials']}",
            },
            "mc_scenarios": mc_results,
            "documented_limitation_target_only_mirror": target_only_mirror_note,
            "p_not_computed_fallback": p_fallback_tests,
        }
        with open(OUT_JSON, "w") as fh:
            json.dump(out, fh, indent=1)
        print(json.dumps({
            "ok": all_ok,
            "canary_8bit_missed": canary_perm["missed_by_CALA_CALB_CALC_CALD"],
            "e2e_faults": f"{sum(v['ok'] for v in e2e_faults.values())}/{len(e2e_faults)}",
            "mc_campaigns": mc_in_scope_total,
            "mc_false_v43": mc_in_scope_false,
            "mc_false_v41_cf": out["mc_in_scope_summary"]["total_false_cert_v41_counterfactual"],
            "mc_false_rev1_cf": out["mc_in_scope_summary"]["total_false_cert_rev1_counterfactual"],
            "target_only_mirror_j_with_false": target_only_mirror_note["j_claim_with_false_v43"],
            "p_fallback_rx": f"{n_rx_pass}/{n_rx_total}",
            "p_fallback_unseal": f"{n_unseal_pass}/{len(exc_classes)}",
        }, indent=2))
        return 0 if all_ok else 1
    finally:
        if os.path.exists(TMP_DIR):
            shutil.rmtree(TMP_DIR)


if __name__ == "__main__":
    sys.exit(main())
