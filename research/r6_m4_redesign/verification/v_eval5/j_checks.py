"""V-eval5 judge spot checks (own code; reads only, writes only to verification/v_eval5/out/).

j1  registration sha256 and re-hash of every pin
j2  H7 carry-over condition: v4.2 delivery blocks and job PUB lists equal v4.1 (caps excluded)
j3  probe rule F8 mechanism: simplified classical readout model of PRB_PAT / PRB_PATC
j4  H4 cap sums with the pre-job counted inside 480 s
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B j_checks.py
"""
import hashlib
import json
import os
import re
import sys
import time

import numpy as np

R6 = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
REG42 = os.path.join(R6, "w14_campaign_v4_2", "campaign_v4_2.json")
REG41 = os.path.join(R6, "w13_campaign_v4_1", "campaign_v4_1.json")
EXPECTED = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def j1():
    s = sha(REG42)
    reg = json.load(open(REG42))
    bad, n = [], 0
    for rel, want in reg["pins"].items():
        n += 1
        p = os.path.join(R6, rel)
        got = sha(p) if os.path.isfile(p) else None
        if got != want:
            bad.append(rel)
    return dict(sha256=s, equals_expected=s == EXPECTED, n_pins=n, bad_pins=bad)


def j2():
    a, b = json.load(open(REG41)), json.load(open(REG42))
    blocks = ["design", "registers", "N_T", "rule", "kat_key_set", "calibration", "kf_g", "order_guard",
              "job_b_validity"]
    same = {k: (a.get(k) == b.get(k)) for k in blocks}

    def pubs(r):
        return {j["name"]: [(p["id"], p["role"], p["shots"]) for p in j["pubs"]] for j in r["jobs"]}

    pa, pb = pubs(a), pubs(b)
    caps = {j["name"]: (ja["max_execution_time_s"], j["max_execution_time_s"])
            for j in b["jobs"] for ja in a["jobs"] if ja["name"] == j["name"]}
    w8 = "w8_hdirect/qasm/manifest.json"
    pin_a, pin_b = a["pins"].get(w8), b["pins"].get(w8)
    man = json.load(open(os.path.join(R6, w8)))
    # hash every circuit file the w8 manifest lists (no ID -> key information is read or written)
    files = man.get("files") or man.get("circuits") or []
    n_ok = n_all = 0
    for e in files if isinstance(files, list) else []:
        f = e.get("file") or e.get("path")
        h = e.get("sha256")
        if f and h:
            n_all += 1
            p = os.path.join(R6, "w8_hdirect", "qasm", os.path.basename(f))
            n_ok += int(os.path.isfile(p) and sha(p) == h)
    pre_a = a["calibration_prejob"].get("pubs") if isinstance(a.get("calibration_prejob"), dict) else None
    pre_b = b["calibration_prejob"].get("pubs") if isinstance(b.get("calibration_prejob"), dict) else None
    return dict(blocks_equal=same, job_pub_lists_equal=pa == pb, n_pubs={k: len(v) for k, v in pb.items()},
                caps_v41_v42=caps, w8_manifest_pin_equal=pin_a == pin_b, w8_manifest_pin_matches_file=
                sha(os.path.join(R6, w8)) == pin_b, w8_manifest_circuits_hash_ok=f"{n_ok}/{n_all}",
                prejob_pubs_equal=(pre_a == pre_b) if pre_a is not None else "no pubs field")


def parse_probe(path):
    ops = []
    for line in open(path):
        line = line.strip()
        m = re.match(r"(ca|cb)\[(\d)\] = measure q\[0\];", line)
        if m:
            ops.append(("m", (0 if m.group(1) == "ca" else 4) + int(m.group(2))))
            continue
        m = re.match(r"if \((ca|cb)\[(\d)\]\) \{", line)
        if m:
            ops.append(("if", (0 if m.group(1) == "ca" else 4) + int(m.group(2))))
            continue
        if line == "x q[0];":
            if ops and ops[-1][0] == "if" and len(ops[-1]) == 2:
                ops[-1] = ("ifx", ops[-1][1])
            else:
                ops.append(("x",))
    return ops


def sim_probe(ops, e, trials, shots, rng):
    s = np.zeros((trials, shots), dtype=np.int8)
    rec = np.zeros((trials, shots, 8), dtype=np.int8)
    for op in ops:
        if op[0] == "x":
            s ^= 1
        elif op[0] == "m":
            flip = (rng.random((trials, shots)) < e).astype(np.int8)
            rec[:, :, op[1]] = s ^ flip
        elif op[0] == "ifx":
            s ^= rec[:, :, op[1]]
    return rec


def stats(rec, bits):
    p = np.array(bits, dtype=np.int8)
    err = rec != p[None, None, :]
    first = err[:, :, 0].mean(axis=1)
    out = [first]
    for b in (0, 1):
        cols = [i for i in range(1, 8) if p[i] == b]
        out.append(err[:, :, cols].mean(axis=(1, 2)))
    return np.max(np.stack(out), axis=0), [float(x.mean()) for x in out]


def j3():
    reg = json.load(open(REG42))
    L = reg["operator_chain"]["settings"]["layout"]
    thr, ctl = L["sim_region"]["readout_error_max"], L["readout_error_max_control"]
    pats = reg["operator_chain"]["probe_rules"]["expected_patterns"]
    d = os.path.join(R6, "w14_campaign_v4_2", "integrate", "chain", "guide", "probe_circuits")
    shots = {"PRB_PAT": 512, "PRB_PATC": 1024}
    ops = {c: parse_probe(os.path.join(d, c + ".qasm")) for c in shots}
    # noiseless self-check: the circuit must record exactly the expected pattern
    for c in shots:
        r0 = sim_probe(ops[c], 0.0, 1, 4, np.random.default_rng(0))
        assert "".join(map(str, r0[0, 0])) == pats[c], (c, r0[0, 0], pats[c])
    rng = np.random.default_rng(20261208)
    rows = []
    trials = 20000
    for e in (0.010, 0.015, 0.0175, 0.020, 0.0225, 0.025, 0.030, 0.050):
        worst = None
        means = {}
        for c in shots:
            w = np.zeros(trials)
            for k in range(0, trials, 5000):
                rec = sim_probe(ops[c], e, 5000, shots[c], rng)
                wk, mk = stats(rec, [int(x) for x in pats[c]])
                w[k:k + 5000] = wk
                means.setdefault(c, []).append(mk)
            worst = w if worst is None else np.maximum(worst, w)
            means[c] = np.mean(np.array(means[c]), axis=0).round(5).tolist()
        rows.append(dict(e_ro=e, mean_first_pooled0_pooled1=means, p_do_not_start=float(np.mean(worst > thr)),
                         p_other_placement=float(np.mean(worst > ctl))))
    return dict(model="symmetric classical readout flip only (no T1, no gate error); own parser of the pinned "
                      "probe QASM; F8 statistic = max(first cycle, pooled cycles 1-7 prepared_0, prepared_1) over "
                      "PRB_PAT (512 shots) and PRB_PATC (1024 shots), as in pinned s3_probe.py / analyst.cal_check",
                threshold=thr, control=ctl, trials_per_point=trials, rows=rows)


def j4():
    reg = json.load(open(REG42))
    caps = reg["budget"]["caps"]
    worst = sum(caps[k] for k in ("P1", "P1b", "P2", "PRE", "A", "B"))
    jobs = reg["budget"].get("jobs", {})
    pre_counted = jobs.get("PRE", {}).get("counted_in_480") if isinstance(jobs, dict) else None
    return dict(caps=caps, worst_path_cap_sum=worst, worst_le_480=worst <= 480,
                pre_counted_in_480=pre_counted,
                prejob_outside_campaign=reg["calibration_prejob"].get("outside_campaign"),
                v41_style_sum_with_prejob=30 + 469)


def main():
    t0 = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    res = dict(time_start=t0, j1=j1(), j2=j2(), j4=j4())
    res["j3"] = j3()
    res["j1_end"] = j1()
    res["time_end"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "j_checks.json"), "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    json.dump(res, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
