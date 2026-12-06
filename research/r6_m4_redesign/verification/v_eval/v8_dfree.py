"""v8_dfree.py -- item (6): no use of d in compilation or decoding (criterion A, dynamic + static checks).

Dynamic (compile): for each referee-sealed Q, the W5 front end w5lib.compile_public(Q, design) is called with
  * the EC functions of w4lib and r1lib wrapped by call counters (ec_add, ec_mul, and every r1lib function whose name
    contains 'log' or 'mul'), libraries pre-loaded beforehand, and
  * Q passed as a TracedPoint (tuple subclass) that records every equality comparison it takes part in.
  Expected for a d-free compiler: ec_mul never called; ec_add called only for the two doubling chains
  ((m_a - 1) + (m_b - 1) = 6 calls); Q itself compared only in the point-keyed library lookup.
  The compiled ops are compared with the delivered QASM3 file of that Q (V-eval loader).
Dynamic (decode): the analyst entry point campaign_tools.analyze() is run on synthetic tables with the sealed-manifest
  path pointed to a non-existent file and builtins.open wrapped to log every file it opens.
Static: grep of the compile / decode code for d, log_G, Q comparisons, sealed-manifest reads.
Output: out/v8_dfree.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v8_dfree.py
"""
import builtins
import json
import os
import re
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(R6, "w5_campaign"))
sys.path.insert(0, os.path.join(R6, "w5_campaign", "user_tools"))
import vlib as V  # noqa: E402
import w5lib as W5  # noqa: E402

W4 = W5.W
L = W4.L
sealed = json.load(open(os.path.join(R6, "w5_campaign/referee_sealed/sealed_manifest.json")))
design = dict(policy="H-direct", layout="T5", ma=4, mb=4)

# pre-load libraries (their construction enumerates the group for ALL constants; that is not per-Q work)
W4.lib_w1a()
W4.lib_w1b()
W4.lib_w1c()

calls = {}


def wrap(mod, name):
    f = getattr(mod, name)

    def g(*a, **k):
        calls[f"{mod.__name__}.{name}"] = calls.get(f"{mod.__name__}.{name}", 0) + 1
        return f(*a, **k)
    setattr(mod, name, g)


for nm in ("ec_add", "ec_mul"):
    wrap(W4, nm)
for nm in dir(L):
    if callable(getattr(L, nm)) and ("log" in nm.lower() or "mul" in nm.lower() or nm == "ec_add"):
        wrap(L, nm)

eq_log = []


class TracedPoint(tuple):
    def __eq__(self, other):
        eq_log.append(repr(other)[:40])
        return tuple.__eq__(self, other)

    def __hash__(self):
        return tuple.__hash__(self)


rows = []
for tid in [f"T{i:02d}" for i in range(1, 11)] + ["K01", "K02"]:
    f = sealed["files"][f"primary_m44/{tid}"]
    Q = TracedPoint(f["Q"])
    calls.clear()
    eq_log.clear()
    ops, info, assign = W5.compile_public(Q, design)
    c = dict(calls)
    n_eq = len(eq_log)
    # compare with the delivered file
    txt = W4.to_qasm3(ops, "T5")
    mine, _, _ = V.load_qasm(txt)
    deliv, _, _ = V.load_qasm(os.path.join(R6, "w5_campaign/qasm/primary_m44", tid + ".qasm"))
    same = len(mine) == len(deliv) and all(
        (a[0] == b[0] and (abs(a[2] - b[2]) < 1e-12 if a[0] == "rz" else a == b)) for a, b in zip(mine, deliv))
    rows.append(dict(id=tid, calls=c, n_eq_on_Q=n_eq, eq_partners_sample=sorted(set(eq_log))[:6],
                     compiled_equals_delivered=same))
    print(tid, c, n_eq, same, flush=True)

# decoding entry point with the sealed manifest hidden
import campaign_tools as CT  # noqa: E402

opened = []
_open = builtins.open


def logged_open(p, *a, **k):
    opened.append(str(p))
    return _open(p, *a, **k)


tmp = tempfile.mkdtemp(dir=os.environ.get("TMPDIR", None))
rng = np.random.default_rng(3)
EX = np.load(os.path.join(HERE, "out", "v2_exact.npz"))
tabs = {tid: rng.multinomial(4096, EX[f"H-direct|T5|4,4|{sealed['files']['primary_m44/' + tid]['key']}|K-median"].ravel()
                             / EX[f"H-direct|T5|4,4|{sealed['files']['primary_m44/' + tid]['key']}|K-median"].sum()).reshape(16, 16).tolist()
        for tid in ["T01", "T02", "K01", "K02"]}
tp = os.path.join(tmp, "tables.json")
json.dump(dict(ma=4, mb=4, tables=tabs), _open(tp, "w"))
CT.SEALED_PATH = os.path.join(tmp, "does_not_exist.json")
builtins.open = logged_open
try:
    out = CT.analyze(tp, os.path.join(tmp, "decode.json"), n_perm=50)
    ok = True
    err = None
except Exception as e:  # noqa: BLE001
    ok, err, out = False, repr(e), None
finally:
    builtins.open = _open
dec_summary = dict(ran_without_sealed_manifest=ok, error=err, files_opened=sorted(set(opened)),
                   decoded={k: dict(d_hat=v["d_hat"], certified=v["certified"]) for k, v in (out or {}).get("decode", {}).items()})

# static grep
targets = {
    "w4lib.py": os.path.join(R6, "w4_eval/w4lib.py"),
    "w5lib.py": os.path.join(R6, "w5_campaign/w5lib.py"),
    "campaign_tools.py": os.path.join(R6, "w5_campaign/user_tools/campaign_tools.py"),
    "decoder.py": os.path.join(R6, "w2_decoder/decoder.py"),
}
pat = re.compile(r"(dlog|discrete|log_G|== *Q\b|Q *==|key_d|sealed|ec_mul\(\s*d\b|ec_mul\(\s*k\b)")
static = {}
for nm, p in targets.items():
    hits = []
    for i, line in enumerate(_open(p).read().splitlines(), 1):
        if pat.search(line):
            hits.append(f"{i}: {line.strip()[:110]}")
    static[nm] = hits
summ = dict(all_compiled_equal_delivered=all(r["compiled_equals_delivered"] for r in rows),
            ec_mul_calls_during_compile=sum(v for r in rows for k, v in r["calls"].items() if "mul" in k),
            ec_add_calls_per_compile=sorted({sum(v for k, v in r["calls"].items() if k.endswith("ec_add") and k.startswith("w4lib"))
                                             for r in rows}),
            decode_without_sealed=dec_summary["ran_without_sealed_manifest"],
            decode_opened_sealed=any("sealed" in f for f in dec_summary["files_opened"]))
json.dump(dict(summary=summ, compile_rows=rows, decode=dec_summary, static_hits=static),
          _open(os.path.join(HERE, "out", "v8_dfree.json"), "w"), indent=1)
print(json.dumps(summ, indent=1))
print(json.dumps(dec_summary, indent=1)[:1500])
