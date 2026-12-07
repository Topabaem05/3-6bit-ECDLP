"""G1 - reconstruct every run with data: curve, group order, key, registers,
oracle constants, and how shots map to key candidates.

Usage:
  python -I g1_reconstruct.py <external_repo_dir> <out_json>

Reads upstream files as TEXT/DATA only (challenges.py.txt is parsed with a regex,
result JSON files are loaded as data). Nothing upstream is executed.
"""
from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_lib as L  # noqa: E402


def parse_challenges(path):
    txt = open(path).read()
    rows = {}
    for m in re.finditer(r"^\s*\(\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\),", txt, re.M):
        bits, p, n, gx, gy, qx, qy, d = map(int, m.groups())
        rows[bits] = dict(bits=bits, p=p, n=n, G=(gx, gy), Q=(qx, qy), d=d)
    return rows


def is_prime(x):
    if x < 2:
        return False
    i = 2
    while i * i <= x:
        if x % i == 0:
            return False
        i += 1
    return True


RUNS = [
    # (label, file, bits, t, oracle, platform_kind, extractor_used_in_file)
    ("P0-IBM-fez-4bit-t3", "results/_ibm_4bit_counts.json", 4, 3, "dense", "hardware ibm_fez", "extract() direct+pairwise, verify"),
    ("IBM-P1", "results/shor_4bit_t6_1024shots_hnp_ibm_phase1.json", 4, 6, "dense", "hardware ibm_kingston", "hnp top-10 + verify"),
    ("IBM-R1", "results/shor_4bit_t6_1024shots_hnp_ibm_rep1.json", 4, 6, "dense", "hardware ibm_kingston", "hnp top-10 + verify"),
    ("IBM-R2", "results/shor_4bit_t6_1024shots_hnp_ibm_rep2.json", 4, 6, "dense", "hardware ibm_kingston", "hnp top-10 + verify"),
    ("IBM-R3", "results/shor_4bit_t6_1024shots_hnp_ibm_rep3.json", 4, 6, "dense", "hardware ibm_kingston", "hnp top-10 + verify"),
    ("H2E-16-phase1", "results/shor_4bit_t6_16shots_hnp_h2-1e_phase1.json", 4, 6, "dense", "emulator quantinuum.sim.h2-1e", "hnp top-10 + verify"),
    ("H2E-16-rep2", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep2.json", 4, 6, "dense", "emulator quantinuum.sim.h2-1e", "hnp top-10 + verify"),
    ("H2E-16-rep3", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep3.json", 4, 6, "dense", "emulator quantinuum.sim.h2-1e", "hnp top-10 + verify"),
    ("H2E-16-rep4", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep4.json", 4, 6, "dense", "emulator quantinuum.sim.h2-1e", "hnp top-10 + verify"),
    ("H2E-230", "results/shor_azure_4bit_t6_230shots_quantinuum.sim.h2-1e_e5b6a654.json", 4, 6, "dense", "emulator quantinuum.sim.h2-1e", "hnp top-10 + verify"),
    ("H2SC-16", "results/shor_azure_4bit_t6_16shots_quantinuum.sim.h2-1sc_66f235c2fbaf.json", 4, 6, "dense", "syntax checker quantinuum.sim.h2-1sc (no physics)", "hnp top-10 + verify"),
    ("IonQ-aria1-1024", "results/shor_ionq_4bit_t6_1024shots_aria-1_67f5dc9e.json", 4, 6, "dense", "noise-model simulator ionq.simulator (aria-1)", "none recorded"),
    ("IonQ-forte1-1024", "results/shor_ionq_4bit_t6_1024shots_forte-1_06887538.json", 4, 6, "dense", "noise-model simulator ionq.simulator (forte-1)", "none recorded"),
    ("IonQ-aria1-256", "results/shor_ionq_4bit_t6_256shots_aria-1_835f7614.json", 4, 6, "dense", "noise-model simulator ionq.simulator (aria-1)", "none recorded"),
    ("IBM-m5-P2", "results/shor_6bit_t8_1024shots_hnp_ibm_phase2.json", 6, 8, "dense", "hardware ibm_kingston", "hnp top-10 + verify"),
    ("P0-IBM-19bit-t12", "results/_ibm_19bit_t12_counts.json", 19, 12, "ripple", "hardware ibm_fez", "extract() CF-lift + verify (== BSGS d)"),
    ("P0-IBM-19bit-t14", "results/_ibm_19bit_t14_counts.json", 19, 14, "ripple", "hardware ibm_fez", "extract() CF-lift + verify (== BSGS d)"),
    ("P0-IBM-22bit-t12", "results/_ibm_22bit_t12_counts.json", 22, 12, "ripple", "hardware ibm_fez", "extract() CF-lift v2 + verify (== BSGS d)"),
]


def main(repo, out):
    ch = parse_challenges(os.path.join(repo, "code_text/src/challenges.py.txt"))
    res = {"repo_dir": repo, "runs": []}
    for label, rel, bits, t, oracle, kind, extr in RUNS:
        c = ch[bits]
        p, n, G, Q, d = c["p"], c["n"], c["G"], c["Q"], c["d"]
        a, b = 0, 7
        on_curve = all((P[1] ** 2 - (P[0] ** 3 + a * P[0] + b)) % p == 0 for P in (G, Q))
        dG_eq_Q = L.ec_mul(d, G, a, p) == Q
        nG_inf = L.ec_mul(n, G, a, p) is None
        n_prime = is_prime(n)
        m = max(1, (n - 1).bit_length())
        # oracle constants as built by ShorECDLPSolver.build_circuit (text reading):
        # j_i controls add index_of(2^i G) = 2^i mod n ; k_i controls add index_of(2^i Q) = 2^i d mod n
        j_consts = [pow(2, i, n) for i in range(t)]
        k_consts = [(pow(2, i, n) * d) % n for i in range(t)]
        if oracle == "dense":
            pt_w = m
            qubits = 2 * t + m
        else:
            pt_w = m + 1
            qubits = 2 * t + 2 * (m + 1) + 3
        blob, counts = L.load_counts(os.path.join(repo, rel))
        u, v, r = L.expand_shots(counts, t, pt_w)
        lens = sorted({len(k.replace(' ', '')) for k in counts})
        rec = dict(
            label=label, file=rel, sha256=L.sha256_file(os.path.join(repo, rel)), platform=kind,
            backend=blob.get("backend") or blob.get("target"), job_id=blob.get("job_id"),
            curve=f"y^2 = x^3 + 7 over F_{p}", p=p, n=n, n_prime=n_prime, G=G, Q=Q, d=d,
            G_Q_on_curve=on_curve, dG_equals_Q=dG_eq_Q, nG_is_infinity=nG_inf,
            Q_equals_minus_G=(Q[0] == G[0] and (Q[1] + G[1]) % p == 0),
            m=m, t=t, oracle=oracle, point_register_width=pt_w, qubits_from_code=qubits,
            qubits_in_file=blob.get("qubits"), transpiled_2Q_in_file=blob.get("transpiled_2Q"),
            bitstring_lengths=lens, shots_total=int(sum(counts.values())), shots_parsed=int(len(u)),
            unique_outcomes=len(counts),
            j_register_add_constants=j_consts if t <= 16 else j_consts[:6] + ["..."],
            k_register_add_constants=k_consts if t <= 16 else k_consts[:6] + ["..."],
            k0_constant_equals_d=(k_consts[0] == d),
            success_flag_in_file=blob.get("success"), recovered_d_in_file=blob.get("recovered_d"),
            extractor_in_file=blob.get("extractor") or extr,
            hnp_top_k_in_file=blob.get("hnp_top_k_scores") or blob.get("hnp_top_k"),
        )
        if oracle == "dense" and t <= 8:
            rec["r_values_observed"] = sorted(set(int(x) for x in r))
            rec["r_out_of_range_fraction"] = float((r >= n).mean()) if len(r) else None
        res["runs"].append(rec)
    res["code_evidence"] = {
        "oracle_constants": "src/shor_ecdlp.py ShorECDLPSolver.build_circuit: for i in range(t): idx = self.indexer.index_of(Q_pow); qc.append(self.oracle.controlled_add(idx), ...k_reg[i]); Q_pow doubled. index_of(Q) is the position of Q in the enumeration [O, G, 2G, ...] (SubgroupIndexer._enumerate) or a BSGS discrete log when lazy (index_of -> bsgs_dlog). Hence the k-register constants are 2^i * d mod n and the first one equals d.",
        "dense_oracle": "DenseUnitaryOracle.controlled_add(c): permutation |i> -> |(i + c) mod n> on the point-index register (UnitaryGate).",
        "ripple_oracle": "RippleCarryOracle.controlled_add(c): CDKM modular adder acc += c mod n with c = index constant (same indexer).",
        "extract_verify": "ShorECDLPSolver.extract Pass 3 (t < m): d_known = bsgs_dlog(G, Q, curve, n); fast_verify(d_cand) := (d_cand == d_known); votes only for verified candidates; returns argmax of votes.",
        "hnp_recover": "lattice_postprocess.hnp_recover_with_verification: rank all d in [0, n) by hnp_score (j, k reduced mod n), verify the first top_k (=10) ranks and their (n - d) partners with d*G == Q.",
        "S1_statistic": "scripts/hnp_score_matrix.py significance_test: dc = {run['d_true'], run['anti_d']} (d_true = blob['expected_d']); statistic = min z-score over dc; shuffle k vs j, 3000 perms, seed 20260529.",
        "S2_statistic": "scripts/hnp_m5_discriminate.py perm_test: dclass_frac(votes, n, d_true) with d_true = blob['expected_d']; 3000 perms, seed 20260601; rev chosen by max d-class fraction on the 230-shot run.",
        "paper_claims_text": "docs/preprint_genuineness_framework.md section 3.2: 'The statistic never reads d_true'; section 6.2: 'Both rows run the same honest circuit, compiled blind to d'.",
    }
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(res, open(out, "w"), indent=1, default=str)
    for rr in res["runs"]:
        print(f"{rr['label']:20s} n={rr['n']:>8} d={rr['d']:>8} t={rr['t']:>2} q={rr['qubits_from_code']}/{rr['qubits_in_file']} "
              f"shots={rr['shots_parsed']}/{rr['shots_total']} dG=Q:{rr['dG_equals_Q']} nG=O:{rr['nG_is_infinity']} "
              f"k0==d:{rr['k0_constant_equals_d']} k_consts={rr['k_register_add_constants']} success={rr['success_flag_in_file']}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
