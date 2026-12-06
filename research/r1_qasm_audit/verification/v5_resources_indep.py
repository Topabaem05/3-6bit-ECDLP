"""V5 (independent check of R1-G5): CZ count, 2Q depth, coupler use, critical path.

Path: plain TEXT of the original file (regex per line), own level counter, own ASAP
scheduler. Durations are ASSUMPTIONS (same ranges as the R1 brief):
  fast    CZ 68 ns, sx/x 32 ns, measure 0.5 us, feed-forward 0.5 us
  nominal CZ 76 ns, sx/x 34 ns, measure 1.0 us, feed-forward 1.0 us
  slow    CZ 84 ns, sx/x 36 ns, measure 1.6 us, feed-forward 2.0 us
  slow+   as slow, and EVERY conditional (also the rz corrections on old bits) waits 2.0 us
rz is virtual (0 ns). A conditional x reset waits for (measure end + feed-forward).
Second, deliberately different convention ('barrier' model): a measurement + reset stalls ALL
qubits (as a hardware scheduler might do for a mid-circuit measurement); reported as a range.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402

lines = open(V.ORIG_QASM, encoding="utf-8").read().splitlines()
ops = []        # (kind, qubits, extra)
cur_if = None
for ln in lines:
    s = ln.strip()
    m = re.match(r"^if \((c[ab])\[(\d)\] == 1\) \{$", s)
    if m:
        cur_if = f"{m.group(1)}[{m.group(2)}]"
        continue
    if s == "}":
        cur_if = None
        continue
    m = re.match(r"^cz \$(\d+), \$(\d+);$", s)
    if m:
        ops.append(("cz", (int(m.group(1)), int(m.group(2))), cur_if))
        continue
    m = re.match(r"^(sx|x) \$(\d+);$", s)
    if m:
        ops.append((m.group(1), (int(m.group(2)),), cur_if))
        continue
    m = re.match(r"^rz\(.*\) \$(\d+);$", s)
    if m:
        ops.append(("rz", (int(m.group(1)),), cur_if))
        continue
    m = re.match(r"^measure \$(\d+) -> (c[ab]\[\d\]);$", s)
    if m:
        ops.append(("measure", (int(m.group(1)),), m.group(2)))
        continue
res = {}
cz = [o for o in ops if o[0] == "cz"]
res["cz_total"] = len(cz)
cpl = {}
for o in cz:
    k = "-".join(map(str, sorted(o[1])))
    cpl[k] = cpl.get(k, 0) + 1
res["cz_per_coupler"] = cpl
# per-stage CZ (split at measurements)
per, c = [], 0
for o in ops:
    if o[0] == "cz":
        c += 1
    if o[0] == "measure":
        per.append(c)
        c = 0
res["cz_per_stage"] = per

# 2Q depth: longest chain of CZs sharing qubits (own counter, dict based)
lvl = {}
for o in cz:
    a, b = o[1]
    L_ = max(lvl.get(a, 0), lvl.get(b, 0)) + 1
    lvl[a] = lvl[b] = L_
res["depth_2q"] = max(lvl.values())


def schedule(t2q, t1q, tm, tff, every_if_waits=False, barrier_mcm=False):
    t = {q: 0.0 for q in (2, 3, 4, 16, 23)}
    bit_done = {}
    for kind, qs, extra in ops:
        if kind == "rz" and extra is None:
            continue
        if kind == "cz":
            st = max(t[qs[0]], t[qs[1]])
            t[qs[0]] = t[qs[1]] = st + t2q
        elif kind in ("sx", "x", "rz"):
            q = qs[0]
            dur = 0.0 if kind == "rz" else t1q
            if extra is not None:  # conditional
                fresh = bit_done.get(extra, -1) >= t[q] - 1e-15
                wait = (bit_done[extra] + tff) if fresh else (t[q] + (tff if every_if_waits else 0.0))
                st = max(t[q], wait)
            else:
                st = t[q]
            t[q] = st + dur
        elif kind == "measure":
            q = qs[0]
            if barrier_mcm:
                st = max(t.values())
                for k in t:
                    t[k] = st
            t[q] += tm
            bit_done[extra] = t[q]
    return max(t.values())


scen = {"fast": (68e-9, 32e-9, 0.5e-6, 0.5e-6), "nominal": (76e-9, 34e-9, 1.0e-6, 1.0e-6),
        "slow": (84e-9, 36e-9, 1.6e-6, 2.0e-6)}
dur = {}
for k, v in scen.items():
    dur[k] = schedule(*v) * 1e6
    dur[k + "_barrier_mcm"] = schedule(*v, barrier_mcm=True) * 1e6
dur["slow_every_if_waits"] = schedule(*scen["slow"], every_if_waits=True) * 1e6
dur["slow_every_if_waits_barrier_mcm"] = schedule(*scen["slow"], every_if_waits=True, barrier_mcm=True) * 1e6
res["critical_path_us"] = dur
res["pure_cz_serial_time_lower_bound_us"] = {k: res["depth_2q"] * v[0] * 1e6 for k, v in scen.items()}
res["ratios"] = dict(cz_over_145=len(cz) / 145, depth_over_88=res["depth_2q"] / 88,
                     cz_over_673=len(cz) / 673, depth_over_615=res["depth_2q"] / 615,
                     claimed_88_times_28p2=88 * 28.2, claimed_145_times_28p2=145 * 28.2)
print(json.dumps(res, indent=1))
json.dump(res, open(os.path.join(V.HERE, "out_v5_resources.json"), "w"), indent=1)
