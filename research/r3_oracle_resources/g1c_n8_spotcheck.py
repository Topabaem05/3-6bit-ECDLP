#!/usr/bin/env python3
"""Goal 1c - spot check of the proxy calibration at n = 8 (package curve p=251, r=241): one stage ([2^0]G),
spare=1, full transpile (all-to-all, opt 3) + exhaustive verification.  usage: python -I g1c_n8_spotcheck.py
-> out/g1c_n8_spotcheck.json"""
from __future__ import annotations

import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from r3lib import (mmd_synthesize, verify_gates, proxy_cost, controlled_oracle_circuit, controlled_table, lower,  # noqa: E402
                   verify_lowered)
from g1_lookup_oracles import make_curve  # noqa: E402


def main():
    t0 = time.time()
    E, _ = make_curve(251)
    C = E.G
    best = None
    rng = random.Random(11)
    for ci in range(4):
        f = E.translation_table(C, "identity" if ci == 0 else "random", random.Random(rng.random()))
        for bid in (True, False):
            for red in (False, True):
                g = mmd_synthesize(f, E.n, bid, red)
                assert verify_gates(g, f, E.n)
                pc = proxy_cost(g, E.n, spare=1)
                if best is None or pc < best[0]:
                    best = (pc, g, f)
    pc, g, f = best
    qc = controlled_oracle_circuit(g, E.n, spare=1)
    L = lower(qc, seeds=(1,))
    w = E.n + 2
    ver = verify_lowered(L["circuit"], controlled_table(f, E.n, spare=1), w, max_full=w)
    out = {"p": 251, "n": E.n, "stage": "[2^0]G", "C": C, "wires": w, "mct_gates": len(g), "proxy_cz": pc,
           "transpiled_cz": L["cz"], "depth2q": L["depth2q"], "ratio_transpiled_to_proxy": L["cz"] / pc,
           "verify": ver, "elapsed_s": round(time.time() - t0, 1)}
    print(json.dumps(out, indent=1, default=str))
    with open(os.path.join(HERE, "out", "g1c_n8_spotcheck.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)


if __name__ == "__main__":
    main()
