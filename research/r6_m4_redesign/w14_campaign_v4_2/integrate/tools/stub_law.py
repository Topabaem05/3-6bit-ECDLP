"""stub_law.py -- w14 PART integrate: the chain's FAKE qiskit_ibm_runtime (integrate/chain/guide/ref/stub_runtime_src.py,
used unchanged) with ONE replaced function, _core.run_aer, that adds

  (1) LAW MODE (control.json "law_mode" = {setting, jobs, seed, roles, candidates, law_files}): for the listed jobs
      (Job A / Job B) every PUB's records are replaced by i.i.d. rows drawn from the EXACT dmsim law of that circuit
      under the SPEC noise setting (w8_hdirect/out/laws_dmsim.npz, w11_campaign_v4/out/cal_laws_x4.npz; sha256 checked).
      Which law belongs to a submitted circuit is decided the way a QPU "decides" it: from the circuit itself.  The
      noiseless qiskit-aer sample of the submitted ISA circuit is classified by maximum log-likelihood among the PUBLIC
      candidates of its PUBLIC role (target: the 10 delivered v4.1 target circuits, kat: the 2 KAT circuits, kf: KF,
      cal: by its registered CAL id) under the K-good laws; the margin to the runner-up must exceed 50 nats.
      No sealed map is read; the classification lives in memory only; nothing written pairs an ID with a key or with a
      v4.1 ID (the diagnostics file holds counts and the minimum margin only).
  (2) TAMPER OPS (control.json "tamper" = {job: [op, ...]}) applied after (1): swap_regs, perm_rows (one register),
      sort_rows, bitrev (one register), copy (by public role selectors), all on the returned records only.
Probes and the pre-job (and any job not listed in law_mode) stay noiseless qiskit-aer, as in the chain's stub.
It CANNOT show that the real service or device behaves this way.
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
INTEGRATE = os.path.dirname(HERE)
SRC = os.path.join(INTEGRATE, "chain", "guide", "ref", "stub_runtime_src.py")

_spec = importlib.util.spec_from_file_location("chain_stub_runtime_src", SRC)
_BASE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_BASE)

RUN_AER_NEW = r'''
_LAWLIB = {}

def _laws(lm):
    import hashlib
    import numpy as np
    if "z" not in _LAWLIB:
        for key, (path, sha) in lm["law_files"].items():
            with open(path, "rb") as fh:
                if hashlib.sha256(fh.read()).hexdigest() != sha:
                    raise RuntimeError("stub_law: law file sha256 mismatch")
        _LAWLIB["z"] = np.load(lm["law_files"]["x1"][0])
        _LAWLIB["zc"] = np.load(lm["law_files"]["cal_x4"][0])
    return _LAWLIB["z"], _LAWLIB["zc"]

def _law(lm, name, setting):
    import numpy as np
    z, zc = _laws(lm)
    src = zc if name in ("CALC", "CALD") else z
    P = np.clip(np.asarray(src[f"{name}|{setting}"], float).ravel(), 0, None)
    return P / P.sum()

def _role_of(lm, cid):
    if cid in ("CALA", "CALB", "CALC", "CALD"):
        return "cal"
    return lm["roles"][cid]

def _select(lm, ids, sel):
    """Indices of PUBs selected by a public selector: 'all', 'id:<ID>', 'role:<role>' or 'role:<role>#<k>'."""
    if sel == "all":
        return list(range(len(ids)))
    if sel.startswith("id:"):
        return [ids.index(sel[3:])]
    if sel.startswith("role:"):
        r = sel[5:]
        k = None
        if "#" in r:
            r, k = r.split("#")
            k = int(k)
        hit = sorted((i for i, c in enumerate(ids) if _role_of(lm, c) == r), key=lambda i: ids[i])
        return hit if k is None else [hit[k]]
    raise ValueError(sel)

def _law_replace(pubs, ids, arrs, job, lm):
    import zlib
    import numpy as np
    diag = dict(job=job, setting=lm["setting"], n_replaced=0, min_margin_nats=None, n_by_role={})
    for i, (p, cid) in enumerate(zip(pubs, ids)):
        n = arrs[i][0].shape[0]
        cells0 = (arrs[i][0][:, 0].astype(np.int64) << 4) | arrs[i][1][:, 0].astype(np.int64)
        cnt = np.bincount(cells0, minlength=256).astype(float)
        role = _role_of(lm, cid)
        cands = [cid] if role == "cal" else list(lm["candidates"][role])
        lls = []
        for x in cands:
            Q = _law(lm, x, "K-good")
            lls.append(float((cnt * np.log(np.maximum(Q, 1e-15))).sum()))
        order = np.argsort(lls)[::-1]
        best = cands[int(order[0])]
        margin = None if len(cands) == 1 else lls[int(order[0])] - lls[int(order[1])]
        if margin is not None and margin < 50.0:
            raise RuntimeError("stub_law: circuit classification margin below 50 nats")
        if margin is not None:
            diag["min_margin_nats"] = margin if diag["min_margin_nats"] is None else min(diag["min_margin_nats"], margin)
        P = _law(lm, best, lm["setting"])
        ss = np.random.SeedSequence([int(lm["seed"]), zlib.crc32(job.encode()), zlib.crc32(cid.encode())])
        rng = np.random.default_rng(ss)
        cdf = np.cumsum(P)
        cdf = cdf / cdf[-1]
        cells = np.minimum(np.searchsorted(cdf, rng.random(n), side="right"), 255).astype(np.int64)
        arrs[i] = [(cells >> 4).astype(np.uint8).reshape(n, 1), (cells & 15).astype(np.uint8).reshape(n, 1)]
        diag["n_replaced"] += 1
        diag["n_by_role"][role] = diag["n_by_role"].get(role, 0) + 1
    with open(os.path.join(ROOT, "_law_diag.jsonl"), "a") as fh:
        fh.write(json.dumps(diag) + "\n")
    return arrs

def _rev4(a):
    import numpy as np
    a = a.astype(np.int64)
    return (((a & 1) << 3) | ((a & 2) << 1) | ((a & 4) >> 1) | ((a & 8) >> 3)).astype(np.uint8)

def _tamper(arrs, ids, ops, lm, job):
    import zlib
    import numpy as np
    for op in ops:
        kind = op["op"]
        idx = _select(lm, ids, op.get("pubs", "all"))
        rng = np.random.default_rng([zlib.crc32(job.encode()), 7])
        if kind == "swap_regs":
            for i in idx:
                arrs[i] = [arrs[i][1].copy(), arrs[i][0].copy()]
        elif kind == "perm_rows":
            r = 0 if op["reg"] == "ca" else 1
            for i in idx:
                arrs[i][r] = arrs[i][r][rng.permutation(arrs[i][r].shape[0])]
        elif kind == "sort_rows":
            for i in idx:
                cells = (arrs[i][0][:, 0].astype(np.int64) << 4) | arrs[i][1][:, 0].astype(np.int64)
                o = np.argsort(cells, kind="stable")
                arrs[i] = [arrs[i][0][o], arrs[i][1][o]]
        elif kind == "bitrev":
            r = 0 if op["reg"] == "ca" else 1
            for i in idx:
                arrs[i][r] = _rev4(arrs[i][r])
        elif kind == "copy":
            src = _select(lm, ids, op["from"])[0]
            for i in _select(lm, ids, op["to"]):
                arrs[i] = [arrs[src][0].copy(), arrs[src][1].copy()]
        else:
            raise ValueError(kind)
    return arrs

def run_aer(pubs, job=None):
    import numpy as np
    from qiskit_aer.primitives import SamplerV2 as Aer
    from qiskit.primitives.containers import BitArray, DataBin, PrimitiveResult, SamplerPubResult
    res = Aer(options=dict(run_options=dict(seed_simulator=11))).run(pubs).result()
    c = control()
    lm = c.get("law_mode") or {}
    use_law = bool(lm) and job in lm.get("jobs", [])
    tam = (c.get("tamper") or {}).get(job or "", [])
    inj = (c.get("inject") or {}).get(job or "", [])
    cp = (c.get("copy_pub") or {}).get(job or "")
    drop = job in c.get("drop_metadata", [])
    if not (use_law or tam or inj or cp or drop):
        return res
    ids = [((p[0].metadata or {}).get("id")) for p in pubs]
    arrs = [[np.asarray(pr.data.ca.array).copy(), np.asarray(pr.data.cb.array).copy()] for pr in res]
    if use_law:
        arrs = _law_replace(pubs, ids, arrs, job, lm)
    if tam:
        arrs = _tamper(arrs, ids, tam, lm, job)
    for rule in inj:
        i = ids.index(rule["pub"])
        n = arrs[i][0].shape[0]
        k = int(round(rule["frac"] * n))
        rows = np.arange(n)[np.arange(n) % max(1, n // max(1, k)) == 0][:k]
        arrs[i][0][rows, 0] = rule["cell"] >> 4
        arrs[i][1][rows, 0] = rule["cell"] & 15
    if cp:
        i, j = ids.index(cp["to"]), ids.index(cp["from"])
        arrs[i] = [arrs[j][0].copy(), arrs[j][1].copy()]
    out = []
    for pr, (A, B) in zip(res, arrs):
        md = dict(pr.metadata)
        if drop:
            md.pop("circuit_metadata", None)
        out.append(SamplerPubResult(DataBin(ca=BitArray(A, 4), cb=BitArray(B, 4), shape=()), metadata=md))
    return PrimitiveResult(out, metadata={})
'''


def _patched_core():
    src = _BASE.FILES["_core.py"]
    a = src.index("def run_aer(pubs, job=None):")
    b = src.index("def store(job, tags, cap, res, init_qubits):")
    return src[:a] + RUN_AER_NEW.lstrip("\n") + "\n" + src[b:]


FILES = dict(_BASE.FILES)
FILES["_core.py"] = _patched_core()
FILES["__init__.py"] = _BASE.FILES["__init__.py"].replace('"""FAKE qiskit_ibm_runtime (chain R rehearsal stub).',
                                                          '"""FAKE qiskit_ibm_runtime (chain R rehearsal stub + w14 '
                                                          'integrate law mode).')


def write(stub_root, control):
    import json
    pkg = os.path.join(stub_root, "qiskit_ibm_runtime")
    os.makedirs(pkg, exist_ok=True)
    for name, src in FILES.items():
        with open(os.path.join(pkg, name), "w") as fh:
            fh.write(src.lstrip("\n"))
    with open(os.path.join(stub_root, "control.json"), "w") as fh:
        json.dump(control, fh, indent=1)
    return pkg
