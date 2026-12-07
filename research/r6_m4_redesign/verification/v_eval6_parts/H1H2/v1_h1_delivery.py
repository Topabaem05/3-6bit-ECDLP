#!/usr/bin/env python3
"""v1_h1_delivery.py -- Independent V-eval6 verifier for H1 (Delivery & Circuit Pin Continuity).

Strict rules:
- NEVER reads referee_sealed/.
- NEVER writes or prints any file-ID -> key mapping.
- Independently re-compiles d=1..10 from coordinates using pinned w8_hdirect/compile_hdirect.py,
  re-parses OpenQASM 3 via qiskit.qasm3.loads, and runs an independent exact branch statevector
  simulator to verify noiseless TVD <= 1e-12.
- Verifies all 4 probe circuits, 4 pre-job circuits, 4 canary circuits, and delivered H-direct/KF
  circuits parse cleanly via QASM3 and match disk SHA-256 and v4.2 continuity.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import re
import sys
import numpy as np
import qiskit.qasm3 as Q3

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
V43_PATH = os.path.join(R6, "w15_campaign_v4_3", "campaign_v4_3.json")
V42_PATH = os.path.join(R6, "w14_campaign_v4_2", "campaign_v4_2.json")
OUT_JSON = os.path.join(R6, "verification", "v_eval6_parts", "H1H2", "out", "v1_h1_delivery.json")

EXPECTED_V43_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
EXPECTED_V42_SHA = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: str) -> str:
    with open(p, "rb") as fh:
        return sha256_bytes(fh.read())


# =========================================================================
# Independent exact 1..5 qubit dynamic circuit branch-statevector simulator
# =========================================================================
GATE_X = np.array([[0, 1], [1, 0]], dtype=np.complex128)
GATE_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=np.complex128)
GATE_H = (1.0 / math.sqrt(2.0)) * np.array([[1, 1], [1, -1]], dtype=np.complex128)


def gate_rz(theta: float) -> np.ndarray:
    return np.array(
        [[np.exp(-0.5j * theta), 0.0], [0.0, np.exp(0.5j * theta)]],
        dtype=np.complex128,
    )


def apply_1q(sv: np.ndarray, q: int, mat: np.ndarray, nq: int) -> np.ndarray:
    """Apply 2x2 unitary `mat` to qubit index `q` (Qiskit little-endian: qubit q is bit q)."""
    shape = (2,) * nq
    t = sv.reshape(shape)
    axis = nq - 1 - q
    t = np.tensordot(mat, t, axes=([1], [axis]))
    t = np.moveaxis(t, 0, axis)
    return t.reshape(-1)


def apply_cz(sv: np.ndarray, q0: int, q1: int, nq: int) -> np.ndarray:
    out = sv.copy()
    idx = np.arange(1 << nq)
    mask = ((idx >> q0) & 1) & ((idx >> q1) & 1)
    out[mask == 1] *= -1.0
    return out


def project_measure(sv: np.ndarray, q: int, outcome: int, nq: int) -> tuple[float, np.ndarray]:
    idx = np.arange(1 << nq)
    keep = ((idx >> q) & 1) == outcome
    sub = np.zeros_like(sv)
    sub[keep] = sv[keep]
    prob = float(np.vdot(sub, sub).real)
    if prob > 0.0:
        sub /= math.sqrt(prob)
    return prob, sub


def bit_index_map(qc) -> dict[tuple[str, int], int]:
    """Map (creg_name, bit_idx_in_creg) -> global record bit position 0..7 (ca[0..3]=0..3, cb[0..3]=4..7)."""
    mapping = {}
    for creg in qc.cregs:
        base = 0 if creg.name == "ca" else (4 if creg.name == "cb" else None)
        if base is None:
            raise ValueError(f"Unexpected creg: {creg.name}")
        for i in range(creg.size):
            mapping[(creg.name, i)] = base + i
    return mapping


def simulate_qasm3_exact(qasm_text: str) -> tuple[np.ndarray, dict]:
    """Parse OpenQASM 3 with qiskit.qasm3.loads and simulate exact branch statevectors.
    Returns (probs_256[u*16 + v], circuit_info).
    """
    qc = Q3.loads(qasm_text)
    used_q = sorted({qc.find_bit(q).index for ci in qc.data for q in ci.qubits}
                    | {qc.find_bit(ci.qubits[bq]).index
                       for ci in qc.data
                       for blk in (getattr(ci.operation, "blocks", ()) or ())
                       for bci in blk.data
                       for bq in [blk.find_bit(q).index for q in bci.qubits]})
    q_to_local = {phys: i for i, phys in enumerate(used_q)}
    nq = len(used_q)
    if nq > 8:
        raise ValueError(f"Too many active qubits for dense branch simulator: {nq}")

    # Map each Clbit object to its record bit index (ca[i] -> i, cb[i] -> 4+i)
    clbit_pos = {}
    for creg in qc.cregs:
        base = 0 if creg.name == "ca" else (4 if creg.name == "cb" else None)
        if base is None:
            raise ValueError(f"Unexpected creg {creg.name}")
        for i, cb in enumerate(creg):
            clbit_pos[cb] = base + i

    cz_total = 0

    def count_cz(circ) -> int:
        c = 0
        for ci in circ.data:
            if ci.operation.name == "cz":
                c += 1
            for blk in (getattr(ci.operation, "blocks", ()) or ()):
                c += count_cz(blk)
        return c

    cz_total = count_cz(qc)

    # Branch list: dict of (creg_int) -> (prob, statevector)
    sv0 = np.zeros(1 << nq, dtype=np.complex128)
    sv0[0] = 1.0
    branches: dict[int, tuple[float, np.ndarray]] = {0: (1.0, sv0)}

    def exec_inst_list(circ, insts, qmap, cmap, brs):
        for ci in insts:
            op = ci.operation
            name = op.name
            if name in ("barrier", "id", "delay"):
                continue
            elif name == "rz":
                q = qmap[circ.find_bit(ci.qubits[0]).index]
                m = gate_rz(float(op.params[0]))
                brs = {b: (p, apply_1q(sv, q, m, nq)) for b, (p, sv) in brs.items()}
            elif name == "sx":
                q = qmap[circ.find_bit(ci.qubits[0]).index]
                brs = {b: (p, apply_1q(sv, q, GATE_SX, nq)) for b, (p, sv) in brs.items()}
            elif name == "x":
                q = qmap[circ.find_bit(ci.qubits[0]).index]
                brs = {b: (p, apply_1q(sv, q, GATE_X, nq)) for b, (p, sv) in brs.items()}
            elif name == "h":
                q = qmap[circ.find_bit(ci.qubits[0]).index]
                brs = {b: (p, apply_1q(sv, q, GATE_H, nq)) for b, (p, sv) in brs.items()}
            elif name == "cz":
                q0 = qmap[circ.find_bit(ci.qubits[0]).index]
                q1 = qmap[circ.find_bit(ci.qubits[1]).index]
                brs = {b: (p, apply_cz(sv, q0, q1, nq)) for b, (p, sv) in brs.items()}
            elif name == "reset":
                q = qmap[circ.find_bit(ci.qubits[0]).index]
                # For pure noiseless reset: project onto 0 and 1, flip 1->0; here check determinism or mix
                # Note: none of our circuits should require non-unitary mixed reset unless probe uses it.
                # If needed, represent branches with density/ensemble; check if state is already eigenstate or split!
                new_brs = {}
                for b, (p, sv) in brs.items():
                    p0, sv0_ = project_measure(sv, q, 0, nq)
                    p1, sv1_ = project_measure(sv, q, 1, nq)
                    if p0 > 0 and p1 > 0:
                        # Shouldn't happen with deterministic reset; fail loudly if pure-branch assumption violated
                        raise ValueError("Non-deterministic reset encountered in pure branch simulator")
                    if p0 > 0:
                        new_brs[b] = (p, sv0_)
                    else:
                        new_brs[b] = (p, apply_1q(sv1_, q, GATE_X, nq))
                brs = new_brs
            elif name == "measure":
                q = qmap[circ.find_bit(ci.qubits[0]).index]
                cpos = cmap[ci.clbits[0]]
                new_brs = {}
                for b, (p, sv) in brs.items():
                    for out_bit in (0, 1):
                        pm, svm = project_measure(sv, q, out_bit, nq)
                        if pm > 1e-30:
                            nb = (b & ~(1 << cpos)) | (out_bit << cpos)
                            if nb in new_brs:
                                # Re-writing a classical bit would mix branches; none of our circuits overwrite ca/cb
                                raise ValueError(f"Clbit {cpos} overwritten with colliding branch")
                            new_brs[nb] = (p * pm, svm)
                brs = new_brs
            elif name == "if_else":
                cond_target, cond_val = op.condition
                # cond_target is a Clbit
                cpos = cmap[cond_target]
                want_bit = int(bool(cond_val))
                true_blk = op.blocks[0]
                false_blk = op.blocks[1] if len(op.blocks) > 1 else None
                # Local qubit/clbit map inside block
                blk_qmap = {i: qmap[circ.find_bit(ci.qubits[i]).index] for i in range(len(ci.qubits))}
                blk_cmap = {true_blk.clbits[i]: cmap[ci.clbits[i]] for i in range(len(ci.clbits))}
                tr_brs = {b: v for b, v in brs.items() if ((b >> cpos) & 1) == want_bit}
                fa_brs = {b: v for b, v in brs.items() if ((b >> cpos) & 1) != want_bit}
                if tr_brs:
                    tr_brs = exec_inst_list(true_blk, true_blk.data, blk_qmap, blk_cmap, tr_brs)
                if fa_brs and false_blk is not None:
                    f_cmap = {false_blk.clbits[i]: cmap[ci.clbits[i]] for i in range(len(ci.clbits))}
                    fa_brs = exec_inst_list(false_blk, false_blk.data, blk_qmap, f_cmap, fa_brs)
                brs = {}
                brs.update(tr_brs)
                brs.update(fa_brs)
            else:
                raise ValueError(f"Unsupported op in QASM3: {name}")
        return brs

    branches = exec_inst_list(qc, qc.data, q_to_local, clbit_pos, branches)

    # Convert bit-indexed outcomes (b = u + 16*v since ca[0..3]=bits 0..3, cb[0..3]=bits 4..7)
    # to cell x = 16*u + v (registration registers.record: u = sum ca[i] 2^i, v = sum cb[i] 2^i, x = 16u + v)
    probs = np.zeros(256, dtype=np.float64)
    for b, (p, _sv) in branches.items():
        u = b & 0xF
        v = (b >> 4) & 0xF
        probs[16 * u + v] += p

    info = {
        "num_qubits_total": qc.num_qubits,
        "active_qubits": used_q,
        "n_active_qubits": nq,
        "cregs": {r.name: r.size for r in qc.cregs},
        "cz_count": cz_total,
        "prob_sum": float(probs.sum()),
        "modal_cell": int(np.argmax(probs)),
        "modal_prob": float(np.max(probs)),
    }
    return probs, info


# =========================================================================
# Independent ideal Shor-ECDLP distribution on E(F_7), r=11, (ma, mb)=(4, 4)
# =========================================================================
def fejer_exact(M: int, x: np.ndarray) -> np.ndarray:
    f = x - np.round(x)
    out = np.ones_like(f, dtype=np.float64)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


def ideal_shor_distribution(d: int, ma: int = 4, mb: int = 4, r: int = 11) -> np.ndarray:
    """P(u, v | d) flattened as cell x = 16*u + v."""
    Ma, Mb = 1 << ma, 1 << mb
    k = np.arange(r, dtype=np.float64)
    u = np.arange(Ma, dtype=np.float64)
    v = np.arange(Mb, dtype=np.float64)
    fu = fejer_exact(Ma, k[:, None] / r - u[None, :] / Ma)
    fv = fejer_exact(Mb, ((k * d) % r)[:, None] / r - v[None, :] / Mb)
    P = (fu.T @ fv) / r  # shape (Ma, Mb), P[u, v]
    return P.reshape(Ma * Mb)


def ec_add(p: int, a: int, P, R):
    if P is None:
        return R
    if R is None:
        return P
    x1, y1 = P
    x2, y2 = R
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if x1 == x2 and y1 == y2:
        lam = (3 * x1 * x1 + a) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def ec_mul(p: int, a: int, d: int, G):
    acc = None
    cur = G
    n = d
    while n > 0:
        if n & 1:
            acc = ec_add(p, a, acc, cur)
        cur = ec_add(p, a, cur, cur)
        n >>= 1
    return acc


def pattern_str_to_cell(pat: str) -> int:
    """pat is 8 bits ordered ca[0..3], cb[0..3] -> cell x = 16*u + v."""
    assert len(pat) == 8
    u = sum((1 << i) for i in range(4) if pat[i] == "1")
    v = sum((1 << i) for i in range(4) if pat[4 + i] == "1")
    return 16 * u + v


def strip_comments(qasm_text: str) -> str:
    return "\n".join(ln for ln in qasm_text.splitlines() if not ln.lstrip().startswith("//")) + "\n"


def main():
    v43_sha = sha256_file(V43_PATH)
    v42_sha = sha256_file(V42_PATH)
    assert v43_sha == EXPECTED_V43_SHA, f"v4.3 sha mismatch: {v43_sha}"
    assert v42_sha == EXPECTED_V42_SHA, f"v4.2 sha mismatch: {v42_sha}"

    with open(V43_PATH) as fh:
        c43 = json.load(fh)
    with open(V42_PATH) as fh:
        c42 = json.load(fh)

    res = {
        "registration_v43_sha256": v43_sha,
        "registration_v42_sha256": v42_sha,
        "continuity_v42_to_v43": {},
        "delivered_manifest_circuits": {},
        "fresh_compile_tvd_d1_to_10": [],
        "label_invariant_bijection": {},
        "kf_circuit_check": {},
        "canary_circuits": {},
        "prejob_circuits": {},
        "probe_circuits": {},
    }

    # 1. Continuity check between v4.2 and v4.3
    same_blocks = [
        "design", "registers", "calibration", "kat_key_set", "N_T",
        "jobs", "paths", "rule", "kf_g", "gate", "job_b_validity", "order_guard",
    ]
    cont = {}
    for k in same_blocks:
        cont[k] = (c43.get(k) == c42.get(k))
    cont["calibration_prejob_pubs"] = (c43["calibration_prejob"]["pubs"] == c42["calibration_prejob"]["pubs"])
    cont["calibration_prejob_rules"] = (c43["calibration_prejob"]["rules"] == c42["calibration_prejob"]["rules"])
    cont["calibration_prejob_module_sha256"] = (
        c43["calibration_prejob"]["module_sha256"] == c42["calibration_prejob"]["module_sha256"]
    )

    delivery_pins = [
        "w8_hdirect/compile_hdirect.py",
        "w8_hdirect/kf_build.py",
        "w8_hdirect/lib/lib_hdirect_T5_by_table.json",
        "w8_hdirect/qasm/manifest.json",
        "w7_campaign/circuits/CALA.qasm",
        "w7_campaign/circuits/CALB.qasm",
        "w11_campaign_v4/circuits/CALC.qasm",
        "w11_campaign_v4/circuits/CALD.qasm",
        "w13_campaign_v4_1/protocol/circuits/KF0.qasm",
        "w13_campaign_v4_1/protocol/circuits/CALZ.qasm",
        "w13_campaign_v4_1/protocol/circuits/CALT.qasm",
        "w13_campaign_v4_1/protocol/circuits/CALZXT.qasm",
    ]
    pin_checks = {}
    for rel in delivery_pins:
        disk = sha256_file(os.path.join(R6, rel))
        p43 = c43["pins"].get(rel)
        p42 = c42["pins"].get(rel)
        pin_checks[rel] = {
            "disk_matches_v43": (disk == p43),
            "v43_matches_v42": (p43 == p42),
            "sha256": disk,
        }
    cont["delivery_pins_all_match_disk_and_v42"] = all(
        v["disk_matches_v43"] and v["v43_matches_v42"] for v in pin_checks.values()
    )

    # Probe circuits continuity (path moved from w14_campaign_v4_2/integrate/chain/... to w15_campaign_v4_3/USER_PACKAGE/...)
    probe_names = ["PRB_ALIGN.qasm", "PRB_MEMORY.qasm", "PRB_PAT.qasm", "PRB_PATC.qasm", "probe_manifest.json"]
    probe_cont = {}
    for fn in probe_names:
        r43 = f"w15_campaign_v4_3/USER_PACKAGE/guide/probe_circuits/{fn}"
        r42 = f"w14_campaign_v4_2/integrate/chain/guide/probe_circuits/{fn}"
        d43 = sha256_file(os.path.join(R6, r43))
        p43 = c43["pins"].get(r43)
        p42 = c42["pins"].get(r42)
        probe_cont[fn] = {
            "disk_matches_v43": (d43 == p43),
            "v43_matches_v42": (p43 == p42),
            "sha256": d43,
        }
    cont["probe_pins_all_match_disk_and_v42"] = all(
        v["disk_matches_v43"] and v["v43_matches_v42"] for v in probe_cont.values()
    )
    res["continuity_v42_to_v43"] = {
        "blocks": cont,
        "delivery_pins": pin_checks,
        "probe_pins": probe_cont,
        "all_ok": all(cont.values()),
    }

    # 2. Load w8_hdirect/qasm/manifest.json (NEVER read referee_sealed!)
    man_path = os.path.join(R6, "w8_hdirect", "qasm", "manifest.json")
    with open(man_path) as fh:
        man = json.load(fh)
    reg_roles = {}
    for j in c43["jobs"]:
        for pub in j["pubs"]:
            if pub["role"] in ("target", "kat", "kf"):
                reg_roles[pub["id"]] = pub["role"]

    delivered_norm_by_role = {"target": [], "kat": [], "kf": []}
    kf_qasm_text = None
    n_manifest_ok = 0
    n_idline_ok = 0
    n_parse_ok = 0
    role_counts = {"target": 0, "kat": 0, "kf": 0}
    for row in man["circuits"]:
        cid = row["id"]
        if cid not in reg_roles:
            continue
        role = reg_roles[cid]
        role_counts[role] += 1
        qpath = os.path.join(R6, "w8_hdirect", row["file"])
        raw = open(qpath, "rb").read()
        sha_ok = (sha256_bytes(raw) == row["sha256"])
        txt = raw.decode("utf-8")
        id_ok = (txt.count(f"// file id: {cid}") == 1)
        qc = Q3.loads(txt)
        parse_ok = (qc is not None)
        n_manifest_ok += int(sha_ok)
        n_idline_ok += int(id_ok)
        n_parse_ok += int(parse_ok)
        delivered_norm_by_role[role].append(strip_comments(txt))
        if role == "kf":
            kf_qasm_text = txt

    res["delivered_manifest_circuits"] = {
        "n_registered_keyed_and_kf": len(reg_roles),
        "role_counts": role_counts,
        "n_manifest_sha256_match": n_manifest_ok,
        "n_id_line_exact_once": n_idline_ok,
        "n_qasm3_parse_ok": n_parse_ok,
        "all_ok": (
            len(reg_roles) == 13
            and role_counts == {"target": 10, "kat": 2, "kf": 1}
            and n_manifest_ok == 13
            and n_idline_ok == 13
            and n_parse_ok == 13
        ),
    }

    # 3. Fresh compilation of d=1..10 using pinned w8_hdirect/compile_hdirect.py + independent QASM3 TVD <= 1e-12
    comp_path = os.path.join(R6, "w8_hdirect", "compile_hdirect.py")
    assert sha256_file(comp_path) == c43["pins"]["w8_hdirect/compile_hdirect.py"]
    spec = importlib.util.spec_from_file_location("pinned_compile_hdirect", comp_path)
    CH = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(CH)

    G = (1, 3)
    compiled_norm_by_d = {}
    max_tvd = 0.0
    for d in range(1, 11):
        Q = ec_mul(7, 2, d, G)
        cres = CH.compile_public(7, 2, 6, G, Q)
        qasm_str = CH.emit_qasm3(cres["ops"], CH.HEADER)
        compiled_norm_by_d[d] = strip_comments(qasm_str)
        probs_sim, cinfo = simulate_qasm3_exact(qasm_str)
        probs_ideal = ideal_shor_distribution(d, 4, 4, 11)
        tvd = float(0.5 * np.sum(np.abs(probs_sim - probs_ideal)))
        max_tvd = max(max_tvd, tvd)
        res["fresh_compile_tvd_d1_to_10"].append({
            "key_d": d,
            "Q": list(Q),
            "cz_count": cinfo["cz_count"],
            "n_active_qubits": cinfo["n_active_qubits"],
            "cregs": cinfo["cregs"],
            "prob_sum": cinfo["prob_sum"],
            "tvd_qasm3_reparse": tvd,
            "tvd_le_1e_12": (tvd <= 1e-12),
        })

    # Label-invariant bijection check (WITHOUT recording any ID->key mapping!)
    fresh_target_set = set(compiled_norm_by_d.values())
    deliv_target_set = set(delivered_norm_by_role["target"])
    fresh_kat_set = {compiled_norm_by_d[k] for k in c43["kat_key_set"]}
    deliv_kat_set = set(delivered_norm_by_role["kat"])

    res["label_invariant_bijection"] = {
        "n_unique_fresh_d1_to_10": len(fresh_target_set),
        "n_unique_delivered_targets": len(deliv_target_set),
        "targets_exact_bijection_with_fresh_d1_to_10": (
            len(fresh_target_set) == 10 and fresh_target_set == deliv_target_set
        ),
        "n_unique_fresh_kat": len(fresh_kat_set),
        "n_unique_delivered_kat": len(deliv_kat_set),
        "kat_exact_bijection_with_fresh_kat_keys": (
            len(fresh_kat_set) == len(c43["kat_key_set"]) and fresh_kat_set == deliv_kat_set
        ),
        "max_tvd_d1_to_10": max_tvd,
        "all_tvd_le_1e_12": all(x["tvd_le_1e_12"] for x in res["fresh_compile_tvd_d1_to_10"]),
    }

    # 4. KF delivered circuit noiseless check (must be exact product distribution P(u,v) = P(u)P(v))
    assert kf_qasm_text is not None
    kf_probs, kf_info = simulate_qasm3_exact(kf_qasm_text)
    P_kf = kf_probs.reshape(16, 16)
    pu = P_kf.sum(axis=1, keepdims=True)
    pv = P_kf.sum(axis=0, keepdims=True)
    prod_kf = (pu @ pv).ravel()
    kf_tvd_prod = float(0.5 * np.sum(np.abs(kf_probs - prod_kf)))
    res["kf_circuit_check"] = {
        "qasm3_parse_ok": True,
        "cz_count": kf_info["cz_count"],
        "active_qubits": kf_info["active_qubits"],
        "cregs": kf_info["cregs"],
        "prob_sum": kf_info["prob_sum"],
        "modal_cell": kf_info["modal_cell"],
        "modal_prob": kf_info["modal_prob"],
        "tvd_from_product_law": kf_tvd_prod,
        "is_exact_product_law": (kf_tvd_prod <= 1e-12),
    }

    # 5. Canary circuits (CALA..CALD)
    for cid, rel in sorted(c43["calibration"]["circuits"].items()):
        txt = open(os.path.join(R6, rel), encoding="utf-8").read()
        probs, cinfo = simulate_qasm3_exact(txt)
        pat = c43["calibration"]["patterns"][cid]
        exp_cell = pattern_str_to_cell(pat)
        res["canary_circuits"][cid] = {
            "path": rel,
            "sha256_matches_pin": (sha256_file(os.path.join(R6, rel)) == c43["pins"][rel]),
            "qasm3_parse_ok": True,
            "cz_count": cinfo["cz_count"],
            "cregs": cinfo["cregs"],
            "expected_pattern": pat,
            "expected_cell": exp_cell,
            "modal_cell": cinfo["modal_cell"],
            "modal_prob": cinfo["modal_prob"],
            "exact_point_mass_ok": (cinfo["modal_cell"] == exp_cell and abs(cinfo["modal_prob"] - 1.0) <= 1e-12),
        }

    # 6. Pre-job circuits (KF0, CALZ, CALT, CALZXT)
    for pub in c43["calibration_prejob"]["pubs"]:
        cid = pub["id"]
        rel = pub["circuit"]
        txt = open(os.path.join(R6, rel), encoding="utf-8").read()
        probs, cinfo = simulate_qasm3_exact(txt)
        exp_cell = pub["expected_cell"]
        res["prejob_circuits"][cid] = {
            "path": rel,
            "sha256_matches_pub_and_pin": (
                sha256_file(os.path.join(R6, rel)) == pub["sha256"] == c43["pins"][rel]
            ),
            "qasm3_parse_ok": True,
            "cz_count": cinfo["cz_count"],
            "active_qubits": cinfo["active_qubits"],
            "cregs": cinfo["cregs"],
            "expected_cell": exp_cell,
            "modal_cell": cinfo["modal_cell"],
            "modal_prob": cinfo["modal_prob"],
            "exact_point_mass_ok": (cinfo["modal_cell"] == exp_cell and abs(cinfo["modal_prob"] - 1.0) <= 1e-12),
            "kf0_cz_330_ok": (cinfo["cz_count"] == 330) if cid == "KF0" else True,
        }

    # 7. Probe circuits (PRB_ALIGN, PRB_PAT, PRB_PATC, PRB_MEMORY)
    pdir = os.path.join(R6, c43["operator_chain"]["settings"]["probe_circuits"]["dir"])
    pman_path = os.path.join(pdir, c43["operator_chain"]["settings"]["probe_circuits"]["manifest"])
    pman = json.load(open(pman_path))
    exp_pats = c43["operator_chain"]["probe_rules"]["expected_patterns"]
    for row in pman["circuits"]:
        cid = row["id"]
        fp = os.path.join(pdir, row["file"])
        rel = os.path.relpath(fp, R6)
        txt = open(fp, encoding="utf-8").read()
        probs, cinfo = simulate_qasm3_exact(txt)
        P2 = probs.reshape(16, 16)
        extra = {}
        if cid in exp_pats:
            exp_cell = pattern_str_to_cell(exp_pats[cid])
            extra["expected_pattern"] = exp_pats[cid]
            extra["expected_cell"] = exp_cell
            extra["exact_point_mass_ok"] = (
                cinfo["modal_cell"] == exp_cell and abs(cinfo["modal_prob"] - 1.0) <= 1e-12
            )
        elif cid == "PRB_ALIGN":
            diag_sum = float(np.trace(P2))
            extra["noiseless_frac_u_equals_v"] = diag_sum
            extra["align_ok"] = (abs(diag_sum - 1.0) <= 1e-12)
        elif cid == "PRB_MEMORY":
            # PRB_MEMORY prepares a known state and measures ca[0..3], cb[0..3]
            extra["noiseless_prob_sum"] = cinfo["prob_sum"]
            extra["memory_parse_and_sim_ok"] = (abs(cinfo["prob_sum"] - 1.0) <= 1e-12)
        res["probe_circuits"][cid] = {
            "path": rel,
            "sha256_matches_manifest_and_pin": (
                sha256_file(fp) == row["sha256"] == c43["pins"][rel]
            ),
            "qasm3_parse_ok": True,
            "num_qubits": cinfo["num_qubits_total"],
            "cz_count": cinfo["cz_count"],
            "cregs": cinfo["cregs"],
            "modal_cell": cinfo["modal_cell"],
            "modal_prob": cinfo["modal_prob"],
            **extra,
        }

    # Overall H1 verdict
    h1_checks = {
        "continuity_v42_to_v43": res["continuity_v42_to_v43"]["all_ok"],
        "delivered_manifest_13_circuits": res["delivered_manifest_circuits"]["all_ok"],
        "fresh_compile_tvd_d1_to_10_le_1e_12": res["label_invariant_bijection"]["all_tvd_le_1e_12"],
        "targets_exact_bijection": res["label_invariant_bijection"]["targets_exact_bijection_with_fresh_d1_to_10"],
        "kat_exact_bijection": res["label_invariant_bijection"]["kat_exact_bijection_with_fresh_kat_keys"],
        "kf_exact_product_law": res["kf_circuit_check"]["is_exact_product_law"],
        "canary_4_exact": all(v["sha256_matches_pin"] and v["exact_point_mass_ok"] for v in res["canary_circuits"].values()),
        "prejob_4_exact": all(
            v["sha256_matches_pub_and_pin"] and v["exact_point_mass_ok"] and v["kf0_cz_330_ok"]
            for v in res["prejob_circuits"].values()
        ),
        "probe_4_clean_parse": (
            len(res["probe_circuits"]) == 4
            and all(v["sha256_matches_manifest_and_pin"] and v["qasm3_parse_ok"] for v in res["probe_circuits"].values())
            and res["probe_circuits"]["PRB_PAT"]["exact_point_mass_ok"]
            and res["probe_circuits"]["PRB_PATC"]["exact_point_mass_ok"]
            and res["probe_circuits"]["PRB_ALIGN"]["align_ok"]
            and res["probe_circuits"]["PRB_MEMORY"]["memory_parse_and_sim_ok"]
        ),
    }
    res["summary"] = {
        "checks": h1_checks,
        "max_tvd_d1_to_10": max_tvd,
        "verdict": "MET" if all(h1_checks.values()) else "NOT MET",
    }

    with open(OUT_JSON, "w") as fh:
        json.dump(res, fh, indent=2, sort_keys=True)
    print(json.dumps(res["summary"], indent=2))


if __name__ == "__main__":
    main()
