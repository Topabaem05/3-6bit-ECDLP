"""c9_results.py -- assemble results.json (aggregates only, keys in key order; no file IDs) from out/*.json.
Usage: python -I -B c9_results.py results.json"""
import glob
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import clib as C  # noqa: E402


def load(p):
    with open(os.path.join(HERE, p)) as fh:
        return json.load(fh)


def merge_c1():
    groups = {}
    for f in sorted(glob.glob(os.path.join(HERE, "out", "c1", "*.json"))):
        r = load(f)
        m = r["meta"]
        key = f"{m['setting']}|{m['noise']}|{m['eps']}" + ("|targets_only" if m["targets_only"] else "")
        g = groups.setdefault(key, dict(T=0, chunks=0, configs={}, factorised_v4=[], factorised_v4_no_canary=[],
                                        defence_fire={}, wrong_cert_key_hist={}))
        g["T"] += m["T"]
        g["chunks"] += 1
        for c in ("v4", "v4_no_canary", "v4_noKAT", "v4+KFG", "frames_only_alarm", "frames_only_noalarm",
                  "recommended", "recommended_no_canary"):
            a = g["configs"].setdefault(c, dict(gate_pass=0, reported=0, fc=0, raw_fc=0, success=0))
            for k in a:
                a[k] += r[c][k]
        g["factorised_v4"].append(r["factorised_v4"]["fc"])
        g["factorised_v4_no_canary"].append(r["factorised_v4"]["fc_no_canary"])
        for k, v in r["defence_fire"].items():
            g["defence_fire"][k] = g["defence_fire"].get(k, 0) + v
        for k, v in r["wrong_cert_key_hist"].items():
            g["wrong_cert_key_hist"][k] = g["wrong_cert_key_hist"].get(k, 0) + v
    for g in groups.values():
        for c, a in g["configs"].items():
            a["fc_rate"] = a["fc"] / g["T"]
            a["fc_wilson95"] = C.wilson(a["fc"], g["T"])
            a["success_rate"] = a["success"] / g["T"]
            a["success_wilson95"] = C.wilson(a["success"], g["T"])
        g["factorised_v4_mean"] = sum(g["factorised_v4"]) / len(g["factorised_v4"])
        g["factorised_v4_no_canary_mean"] = sum(g["factorised_v4_no_canary"]) / len(g["factorised_v4_no_canary"])
    return groups


def merge_c3():
    out = {}
    for f in sorted(glob.glob(os.path.join(HERE, "out", "c3", "*.json"))):
        r = load(f)
        m = r["meta"]
        key = f"{m['case']}|{m['setting']}|{m['eps']}" + ("|loose" if m["loose"] else "")
        g = out.setdefault(key, dict(T=0, configs={}, per_target_runs=[], defence_fire={}, alpha=m["alpha"], N=m["N"]))
        g["T"] += m["T"]
        for c in ("v4", "v4+KFG", "frames_only_alarm", "frames_only_noalarm", "recommended"):
            a = g["configs"].setdefault(c, dict(reported=0, fc=0, raw_fc=0))
            for k in a:
                a[k] += r[c][k]
        g["per_target_runs"].append(r["per_target"])
        for k, v in r["defence_fire"].items():
            g["defence_fire"][k] = g["defence_fire"].get(k, 0) + v
    for g in out.values():
        for a in g["configs"].values():
            a["fc_rate"] = a["fc"] / g["T"]
            a["fc_wilson95"] = C.wilson(a["fc"], g["T"])
    return out


def main(outp):
    res = dict(
        title="kf_gap / check -- independent skeptical check of stress, mitigation and THEOREM_FRAME (simulation only)",
        date="2026-12-07",
        campaign_v4_sha256=C.CAMPAIGN_SHA,
        note="aggregates only; laws indexed by key; no file-ID -> key mapping anywhere",
        c0_selftest=load("out/c0_selftest.json"),
        c1_protocol=merge_c1(),
        c2_exact_scan={s: dict(families=v["families"], families_eps_le_0_5=v["families_eps_le_0.5"],
                               named=v["named"], bit_permutations=v["bit_permutations_8fact"])
                       for s, v in load("out/c2_exact_scan.json")["settings"].items()},
        c3_counter=merge_c3(),
        c4_budget_guard=load("out/c4_budget_guard.json"),
        c5_margins=load("out/c5_margins.json"),
        c6_kfg_honest=load("out/c6_kfg_honest.json"),
        c7_misc=load("out/c7_misc.json"),
    )
    pc = res["c0_selftest"]["rule_s_equivalence"]
    pc.pop("per_case", None)
    with open(outp, "w") as fh:
        json.dump(res, fh, indent=1)
    print("written", outp)


if __name__ == "__main__":
    main(sys.argv[1])
