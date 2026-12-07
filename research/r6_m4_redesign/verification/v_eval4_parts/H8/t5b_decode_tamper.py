"""t5b_decode_tamper.py -- does the pinned v4.1 referee (referee_v41) itself detect a decode whose content was changed
after its commitment was published (stale commitment field)?  And does the commitment recompute that the operator
chain R performs (guide/ref/s4g_referee.committed(): sha256 of the canonical decode core) detect it?
Own recompute of the commitment core from the analyst.py documentation (rev-1 decode format); one honest campaign."""
import copy
import hashlib
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0], "t5b"]
import numpy as np  # noqa: E402

import h8lib as L  # noqa: E402
import h8pipe as H  # noqa: E402
import t8_chain as TC  # noqa: E402

TC.SCR = os.path.join(L.SCRATCH, "chain_t5b")


def recompute(dec):
    core = {c: {k: t.get(k) for k in ("role", "status", "N", "certified", "cert_key", "d_hat", "log_EI",
                                      "pair_margin", "indep_margin")} for c, t in dec["tables"].items()}
    obj = dict(job=dec["job"], campaign_sha256=dec["inputs"]["campaign_sha256"], tables=core,
               canary={c: v["canary_ok"] for c, v in dec.get("calibration", {}).items()}, flags=dec["job_flags"])
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main():
    ctx = H.Ctx()
    ch = TC.Chain(ctx.c)
    rng = np.random.default_rng(L.seed_of("t5b"))
    tk = rng.permutation(np.arange(1, 11))
    cells, _ = H.gen_cells(ctx, H.World(ctx, "K-median"), 1, rng, None, ("A", "B"), "registered", None, ("A", "B"), tk)
    res0, info = ch.run(cells, tk, keep=True)
    keys = {cid: v["key"] for cid, v in info["sealed"]["circuits"].items() if v["key"] is not None}
    out = dict(honest_outcome=res0["outcome"], honest_recompute_equals_commitment=all(
        recompute(info["decodes"][j]) == info["decodes"][j]["commitment_sha256"] for j in ("A", "B")))
    cases = {}
    for name in ("target_cert_key_changed", "kat_B_cert_key_changed", "flags_canary_false_to_true"):
        dB = copy.deepcopy(info["decodes"]["B"])
        dA = info["decodes"]["A"]
        if name == "target_cert_key_changed":
            cid = next(p["id"] for p in ctx.c["jobs"][1]["pubs"] if p["role"] == "target")
            dB["tables"][cid]["cert_key"] = int([k for k in L.KEYS if k != keys[cid]][0])
            dB["tables"][cid]["certified"] = True
        elif name == "kat_B_cert_key_changed":
            cid = next(p["id"] for p in ctx.c["jobs"][1]["pubs"] if p["role"] == "kat")
            dB["tables"][cid]["cert_key"] = 0
            dB["tables"][cid]["certified"] = False
        else:
            dB["job_flags"]["canary_ok"] = True
        r = ch.RV.campaign_referee_v41(ch.ctxR, {"A": dA, "B": dB}, info["kfgs"], info["sealed_path"], info["paths"],
                                       info["rec"], info["sealed_order"], info["published"])
        cases[name] = dict(referee_v41_outcome=r["outcome"], n_false_reported=r.get("n_false_reported", 0),
                           chainR_style_recompute_detects=recompute(dB) != dB["commitment_sha256"])
    out["cases"] = cases
    shutil.rmtree(info["wd"])
    os.remove(info["sealed_path"])
    shutil.rmtree(TC.SCR)
    out["scratch_removed"] = not os.path.exists(TC.SCR)
    L.dumpj(out, os.path.join(L.OUT, "t5b_decode_tamper.json"))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
