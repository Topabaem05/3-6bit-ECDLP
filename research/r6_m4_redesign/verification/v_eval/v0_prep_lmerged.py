"""v0_prep_lmerged.py -- export the L-merged T5 (4,4) circuits for all keys (W1b blocks, assembled by W4's assembler)
as OpenQASM 3 so that the V-eval simulators (own exact DM, qiskit-aer) can load them through qiskit.qasm3.loads.
L-merged is STRUCTURE-EXPOSING (d readable from the transition block); used only as the lower-bound comparison.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v0_prep_lmerged.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval")
import w4lib as W  # noqa: E402

for d in range(1, 11):
    b = W.build("L-merged", "T5", d, 4, 4)
    txt = W.to_qasm3(b["ops"], "T5", header_lines=[f"V-eval export of W4 L-merged T5 (4,4) d={d} (structure-exposing)"])
    open(os.path.join(HERE, "circuits", f"L-merged_T5_m44_d{d}.qasm"), "w").write(txt)
    print(d, b["cz"])
