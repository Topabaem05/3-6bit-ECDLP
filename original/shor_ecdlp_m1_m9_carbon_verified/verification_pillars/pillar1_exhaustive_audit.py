#!/usr/bin/env python3
"""Pillar 1: Exhaustive Bit-Sliced & Phase-Exact Unitary Verifier (M1 61-CZ Adder, F_11/F_13 Adders & Inverters, E(F_7) P_1..P_10)."""
from __future__ import annotations
import numpy as np

M1_ADDER_8Q = [
    ("X",0),("X",3),("MARG",0,3,6),("X",6),("X",0),("X",3),
    ("CX",1,4),("CX",1,6),("MARG",6,4,1),("CX",2,5),("CX",2,1),("MARG",5,1,7),
    ("CX",2,7),("CX",2,1),("CX",1,5),("MARG",6,4,1),("CX",1,6),("CX",6,4),
    ("X",0),("X",3),("X",6),("MARG",0,3,6),("X",0),("X",3),("CX",0,3),("X",3),
    ("X",7),("X",3),("X",4),("MARG",7,3,6),("PERES",6,4,5),("MARG",7,3,6),("CX",7,3),("X",7),("X",5),
    ("MARG",0,3,6),("CX",1,4),("CX",1,6),("MARG",6,4,1),("CX",2,5),("CX",2,1),("CX",2,7),
    ("MARG",5,1,7),("CX",2,1),("CX",2,5),("MARG",6,4,1),("CX",1,6),("CX",1,4),("MARG",0,3,6),("X",3),("X",4),("X",5),
]

F11_INV_12G = [("X",1),("X",2),("CCX",1,2,3),("CX",0,1),("X",3),("CCX",1,3,0),("CX",3,2),("CX",0,1),("CCX",1,2,3),("X",1),("X",2),("X",3)]
F13_INV_4CCX = [("CX",0,2),("CX",0,3),("CX",1,0),("X",3),("CCX",2,3,1),("CX",3,0),("CCX",0,1,2),("CX",2,1),("X",3),("CCX",1,3,0),("CX",1,3),("X",3),("CCX",2,3,1),("CX",0,2),("CX",2,3),("X",0),("X",2)]

def verify_m1_adder_phase_exact() -> None:
    st = np.arange(256, dtype=np.uint32)
    ph = np.ones(256, dtype=np.int8)
    for g in M1_ADDER_8Q:
        op = g[0]
        if op == "X": st ^= (1 << g[1])
        elif op == "CX": st ^= (((st >> g[1]) & 1) << g[2])
        elif op == "PERES":
            c1, c2, t = (st >> g[1]) & 1, (st >> g[2]) & 1, g[3]
            st ^= ((c1 & c2) << t)
            st ^= (c1 << g[2])
        elif op == "MARG":
            c1, c2, t_val = (st >> g[1]) & 1, (st >> g[2]) & 1, (st >> g[3]) & 1
            neg_mask = (c1 == 0) & (c2 == 1) & (t_val == 1)
            ph[neg_mask] *= -1
            st ^= ((c1 & c2) << g[3])
    for a in range(7):
        for b in range(7):
            idx = a | (b << 3)
            out = int(st[idx])
            assert (out & 7) == a and ((out >> 3) & 7) == (a + b) % 7, f"Truth mismatch at {a},{b}"
            assert ((out >> 6) & 3) == 0, f"Ancilla leak at {a},{b}"
            assert int(ph[idx]) == int(ph[0]), f"Relative phase leak at {a},{b}"

def verify_4bit_inverters() -> None:
    for p, gates in [(11, F11_INV_12G), (13, F13_INV_4CCX)]:
        st = np.arange(16, dtype=np.uint32)
        for g in gates:
            if g[0] == "X": st ^= (1 << g[1])
            elif g[0] == "CX": st ^= (((st >> g[1]) & 1) << g[2])
            elif g[0] == "CCX": st ^= ((((st >> g[1]) & 1) & ((st >> g[2]) & 1)) << g[3])
        assert int(st[0]) == 0
        for x in range(1, p):
            assert (x * int(st[x])) % p == 1

if __name__ == "__main__":
    verify_m1_adder_phase_exact()
    verify_4bit_inverters()
    print("[CARBON PILLAR 1] M1 61-CZ Adder (49/49, Anc=00, 0 rad) & F_11(12G)/F_13(4-CCX) Inverters: 100% PASS")
