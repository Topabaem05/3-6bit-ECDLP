#!/usr/bin/env python3
"""Negative controls: the verifiers used in g1 / g4 must ACCEPT correct circuits and REJECT wrong ones.

  1. MMD gate-list verifier rejects a gate list with one gate removed.
  2. verify_lowered (r3lib) accepts the correct lowered p=7 oracle and rejects:
       (a) a wrong permutation table (pi_C for a different C),
       (b) a lowered circuit with one extra rz(0.1) (pure relative-phase error, invisible to basis-state tests),
       (c) a circuit lowered with qubits_initially_zero=True (the pitfall found during this work).
  3. g4 verify_stage accepts the correct Beauregard stage and rejects a stage built for a different constant.
usage: python -I selftest_negative_controls.py   -> out/selftest.json
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from r3lib import (mmd_synthesize, verify_gates, controlled_oracle_circuit, controlled_table, lower,  # noqa: E402
                   verify_lowered, BASIS)
from g1_lookup_oracles import make_curve  # noqa: E402
import g4_dl_label_adders as g4  # noqa: E402


def main():
    out = {}
    E, _ = make_curve(7)
    C = E.mul(4, E.G)
    f = E.translation_table(C)
    g = mmd_synthesize(f, E.n)
    out["mmd_correct_accepted"] = verify_gates(g, f, E.n)
    out["mmd_gate_removed_rejected"] = not verify_gates(g[:-1], f, E.n)

    qc = controlled_oracle_circuit(g, E.n)
    tab = controlled_table(f, E.n)
    tq = lower(qc)["circuit"]
    out["lowered_correct_accepted"] = verify_lowered(tq, tab, E.n + 1)["ok"]
    f_wrong = E.translation_table(E.mul(2, E.G))
    out["wrong_table_rejected"] = not verify_lowered(tq, controlled_table(f_wrong, E.n), E.n + 1)["ok"]
    tq2 = tq.copy()
    tq2.rz(0.1, 4)  # phase error on the control qubit
    v = verify_lowered(tq2, tab, E.n + 1)
    out["relative_phase_error_rejected"] = not v["ok"]
    out["relative_phase_error_detail"] = {k: v[k] for k in ("max_basis_err", "superposition_fidelity")}
    from qiskit import transpile
    bad = None
    for comp_seed in range(40):  # find a synthesis where the qubits_initially_zero=True pitfall bites
        import random
        f3 = E.translation_table(C, "random", random.Random(comp_seed))
        g3 = mmd_synthesize(f3, E.n, bidirectional=False, reduce_controls=True)
        q3 = controlled_oracle_circuit(g3, E.n)
        t3 = transpile(q3, basis_gates=BASIS, optimization_level=3, seed_transpiler=1, qubits_initially_zero=True)
        if not verify_lowered(t3, controlled_table(f3, E.n), E.n + 1)["ok"]:
            bad = comp_seed
            break
    out["qubits_initially_zero_True_pitfall_detected"] = bad is not None
    out["pitfall_example_completion_seed"] = bad

    r, n, a = 11, 4, 3
    out["beauregard_correct_accepted"] = g4.verify_stage(n, r, a)["ok"]
    # wrong: stage built for a=5 checked against a=3 -> emulate by verifying stage(a=5) with expected a=3
    orig = g4.beauregard_stage
    g4.beauregard_stage = lambda n_, r_, a_, approx_k=None: orig(n_, r_, 5, approx_k)
    out["beauregard_wrong_constant_rejected"] = not g4.verify_stage(n, r, a)["ok"]
    g4.beauregard_stage = orig
    out["all_pass"] = all(v for k, v in out.items() if isinstance(v, bool))
    print(json.dumps(out, indent=1, default=str))
    with open(os.path.join(HERE, "out", "selftest.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)


if __name__ == "__main__":
    main()
