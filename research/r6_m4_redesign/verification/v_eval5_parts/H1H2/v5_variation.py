"""v5_variation.py -- BYTE-LEVEL variation test of the public part of a derived instance (insertion order included).

The object under test is the REGISTERED re-blind tool (reblind_v4x.py, executed from the bytes whose sha256 equals
reblind_derivation.tool_sha256).  Its pure function derive(inputs, draws) is called with ONE fixed draw (IDs, Job B order
seed, salts, timestamp) and many assignments (sigma: the target keys over the sorted target IDs; the KAT assignment).
For every public file (public/campaign_reblinded.json, analyst_view.json, analyst_allowlist.json, COMMITMENTS.txt) the
RAW BYTES are compared after replacing only the registered salted commitment values (sigma / psi / operator-manifest)
and the derived-registration sha256 (a hash of a file that contains those commitments) by fixed tokens.
Pass = the masked bytes are identical for every assignment (no key order, list order, text or digest depends on sigma
or on the KAT assignment), AND the unmasked difference is confined to those values.
Also: with the assignment fixed and fresh salts, the commitments change (they are keyed by the salts).
Prints counts only.
"""
from __future__ import annotations

import hashlib
import importlib.util
import itertools
import json
import os
import random
import secrets
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402


def load_tool(c):
    rd = c["reblind_derivation"]
    p = os.path.join(V.R6, rd["tool_file"])
    raw = V.read_bytes(p)
    assert V.sha_b(raw) == rd["tool_sha256"], "tool differs from its registration pin"
    spec = importlib.util.spec_from_file_location("rb_under_test", p)
    m = importlib.util.module_from_spec(spec)
    sys.modules["rb_under_test"] = m
    exec(compile(raw, p, "exec"), m.__dict__)
    return m


def main(draw_no=0, n_random=3000, label="v5_variation"):
    t0 = time.time()
    reg0 = V.sha_f(V.REG)
    c = V.load_json(V.REG)
    RB = load_tool(c)
    rule_p = os.path.join(V.R6, c["reblind_derivation"]["rule_file"])
    assert V.sha_f(rule_p) == c["reblind_derivation"]["rule_sha256"]
    inp = RB.load_inputs(V.REG, reg0, rule_p)
    dr = RB.draw(inp)
    base = RB.derive(inp, dr)

    def masked(out):
        rep = {out["coms"]["sigma"]: "<COM_SIGMA>", out["coms"]["psi"]: "<COM_PSI>", out["coms"]["om"]: "<COM_OM>",
               V.sha_b(out["D_b"]): "<D_SHA>"}
        res = {}
        for p, b in out["public"].items():
            t = b.decode("utf-8")
            for k, v in rep.items():
                t = t.replace(k, v)
            res[p] = t
        return res

    mb = masked(base)
    nt = len(dr["keys_t"])
    rs = random.Random(secrets.randbits(64))
    variants = []
    for i, j in itertools.combinations(range(nt), 2):              # every transposition of two target keys
        kt = list(dr["keys_t"])
        kt[i], kt[j] = kt[j], kt[i]
        variants.append(("transposition", dict(dr, keys_t=kt)))
    seen = {tuple(dr["keys_t"])}
    while len(variants) < 45 + n_random:
        kt = list(dr["keys_t"])
        rs.shuffle(kt)
        if tuple(kt) in seen:
            continue
        seen.add(tuple(kt))
        variants.append(("random", dict(dr, keys_t=kt)))
    kk = list(reversed(dr["keys_k"]))
    variants.append(("kat_swap", dict(dr, keys_k=kk)))
    variants.append(("kat_swap+random", dict(dr, keys_k=kk, keys_t=variants[50][1]["keys_t"])))
    n_same, n_diff, diff_files = 0, 0, {}
    unmasked_diff_only_coms = True
    for kind, v in variants:
        out = RB.derive(inp, v)
        m = masked(out)
        if m == mb:
            n_same += 1
        else:
            n_diff += 1
            for p in m:
                if m[p] != mb[p]:
                    diff_files[p] = diff_files.get(p, 0) + 1
        # the unmasked bytes differ (if at all) only in the commitment values
        for p, b in out["public"].items():
            if b != base["public"][p] and len(b) != len(base["public"][p]):
                unmasked_diff_only_coms = False
    # salts change the commitments (assignment fixed)
    fresh = RB.derive(inp, dict(dr, salts={k: secrets.token_bytes(32) for k in dr["salts"]}))
    coms_change_with_salts = all(fresh["coms"][k] != base["coms"][k] for k in ("sigma", "psi", "om"))
    masked_same_with_fresh_salts = masked(fresh) == mb
    # assignment-only change moves the commitments (they bind the assignment)
    alt = RB.derive(inp, variants[0][1])
    coms_bind_assignment = alt["coms"]["sigma"] != base["coms"]["sigma"] and alt["coms"]["om"] != base["coms"]["om"]
    res = dict(registration_sha256_start=reg0, tool_sha256=c["reblind_derivation"]["tool_sha256"],
               draw_no=draw_no, n_variants=len(variants), n_transpositions=45, n_random_sigma=n_random, n_kat_swap=2,
               public_files=sorted(base["public"]), n_masked_identical=n_same, n_masked_different=n_diff,
               files_with_masked_difference=diff_files, unmasked_differences_only_same_length_values=unmasked_diff_only_coms,
               commitments_change_with_fresh_salts=coms_change_with_salts,
               masked_identical_with_fresh_salts=masked_same_with_fresh_salts,
               commitments_bind_the_assignment=coms_bind_assignment,
               ok=(n_diff == 0 and unmasked_diff_only_coms and coms_change_with_salts and masked_same_with_fresh_salts
                   and coms_bind_assignment),
               seconds=round(time.time() - t0, 1), registration_sha256_end=V.sha_f(V.REG))
    p, s = V.dump(res, f"{label}.json")
    print(json.dumps(res, indent=1))
    print("->", p, s)
    return res


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--extra-draws":
        n = int(sys.argv[2])
        rows = [main(draw_no=i + 1, n_random=600, label=f"v5_variation_extra_draw{i + 1}") for i in range(n)]
        V.dump(dict(n_draws=n, n_variants_total=sum(r["n_variants"] for r in rows),
                    n_masked_different_total=sum(r["n_masked_different"] for r in rows),
                    all_ok=all(r["ok"] for r in rows)), "v5_variation_extra_draws_summary.json")
    else:
        main()
