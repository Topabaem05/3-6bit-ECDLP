"""export_shots.py -- OPERATOR tool of R6 campaign v4 (track X3): per-shot export of SamplerV2 results.

Run in YOUR session after job.result().  Works with any qiskit SamplerV2 result object whose PUB results carry
`data.<register>` as qiskit.primitives.containers.BitArray: the IBM Runtime SamplerV2 (NOT tested here: offline)
and the qiskit-aer SamplerV2 (tested in tests/t3_operator_aer.py).

What it does, for every PUB result in submission order:
  1. reads the two registers BY NAME (default ca, cb) -- never by position, never through get_counts();
  2. converts every BitArray ROW to its integer (BitArray stores bytes big-endian, so the integer equals
     int(get_bitstrings()[t], 2) = sum_i reg[i] 2^i, LSB = reg[0]); cross-checks this against get_bitstrings();
  3. joins the two registers ROW BY ROW into cells x = 16 u + v (u from ca, v from cb) and keeps the row order exactly
     as the primitive returned it (no sorting, no regrouping);
  4. checks the PUB/ID pairing: if the circuit carried metadata {"id": ...} and the primitive returned it in
     pub_result.metadata["circuit_metadata"], it must equal the expected ID (mis-paired results are refused);
  5. checks the shot count against the registered job (if the campaign file is given);
  6. writes base64 bytes + sha256 per PUB, and the file's own sha256 to stdout.
Rows rebuilt from counts (BitArray.from_counts) are grouped by outcome; the analyst's order guard flags them.

IBM Runtime row order = acquisition order is NOT verified here (offline).  Rule S needs only an outcome-independent row
order; grouped/sorted orders are caught by the pre-registered order guard (a flag blocks certification).

Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os

import numpy as np

SHOT_FORMAT = "r6-campaign-v4-shots/1"


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def bitarray_row_ints(ba, num_bits=None):
    """BitArray (0-d PUB, array shape (shots, nbytes)) -> per-row integers in ROW order."""
    arr = np.asarray(ba.array)
    if arr.ndim != 2:
        raise ValueError(f"expected a 0-d PUB (BitArray array shape (shots, bytes)); got {arr.shape}")
    if num_bits is not None and int(ba.num_bits) != int(num_bits):
        raise ValueError(f"register has {ba.num_bits} bits, expected {num_bits}")
    vals = np.zeros(arr.shape[0], dtype=np.int64)
    for j in range(arr.shape[1]):
        vals = (vals << 8) | arr[:, j].astype(np.int64)
    return vals


def _check_against_bitstrings(ba, vals):
    bs = ba.get_bitstrings()
    if len(bs) != len(vals) or any(int(s, 2) != int(v) for s, v in zip(bs, vals)):
        raise ValueError("BitArray row integers disagree with get_bitstrings(): unknown packing")


def _pub_list(result):
    if hasattr(result, "data") and hasattr(result, "metadata") and not hasattr(result, "__len__"):
        return [result]                                   # a single SamplerPubResult
    try:
        return list(result)
    except TypeError:
        raise TypeError("result must be iterable over PUB results (PrimitiveResult or a list)")


def prepare_pubs(campaign_path, job, circuits_by_id):
    """Registered PUB list of `job` as SamplerV2 tuples (circuit, None, shots) in the registered order.  Each circuit
    is copied and gets metadata {"id": ID}, so that export_shots can verify the PUB/ID pairing from
    pub_result.metadata["circuit_metadata"] (returned by qiskit-aer; IBM Runtime behaviour not verified here).
    Returns (pubs, ids)."""
    with open(campaign_path) as fh:
        c = json.load(fh)
    pubs, ids = [], []
    for cid, shots, _role in registered_pubs(c, job):
        qc = circuits_by_id[cid].copy()
        md = dict(qc.metadata or {})
        md["id"] = cid
        qc.metadata = md
        pubs.append((qc, None, int(shots)))
        ids.append(cid)
    return pubs, ids


def registered_pubs(campaign, job):
    for j in campaign["jobs"]:
        if j["name"] == job:
            return [(p["id"], int(p["shots"]), p["role"]) for p in j["pubs"]]
    raise ValueError(f"job {job!r} not in the campaign file")


def export_shots(result, ids, path, job, campaign_path=None, reg_a="ca", reg_b="cb", ma=4, mb=4,
                 require_metadata_id=False, verify_bitstrings=True):
    """Export one job.  `result`: PrimitiveResult (or list of SamplerPubResult) in submission order; `ids`: the
    circuit IDs in the same order (use pub_ids(campaign, job) -- the registered order).  Returns the export dict."""
    pubs = _pub_list(result)
    ids = [str(i) for i in ids]
    if len(pubs) != len(ids):
        raise ValueError(f"{len(pubs)} PUB results but {len(ids)} IDs")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate IDs")
    campaign_sha = None
    reg = None
    if campaign_path is not None:
        with open(campaign_path, "rb") as fh:
            raw = fh.read()
        campaign_sha = sha256_bytes(raw)
        reg = registered_pubs(json.loads(raw.decode("utf-8")), job)
        if [r[0] for r in reg] != ids:
            raise ValueError("IDs are not the registered PUB order of this job")
    out = dict(format=SHOT_FORMAT, job=job, campaign_sha256=campaign_sha, ma=ma, mb=mb,
               registers=dict(a=reg_a, b=reg_b),
               record_convention=f"{reg_a}[i] -> bit i, {reg_b}[i] -> bit 4+i; u = sum {reg_a}[i] 2^i, "
                                 f"v = sum {reg_b}[i] 2^i; cell x = 16 u + v",
               row_order="BitArray row order exactly as returned by the primitive (not sorted, not regrouped)",
               exporter_sha256=sha256_file(os.path.abspath(__file__)), pubs=[])
    for idx, (cid, pr) in enumerate(zip(ids, pubs)):
        data = pr.data
        if not (hasattr(data, reg_a) and hasattr(data, reg_b)):
            raise ValueError(f"PUB {idx}: registers {reg_a!r}/{reg_b!r} not found by name")
        A, B = getattr(data, reg_a), getattr(data, reg_b)
        if tuple(A.shape) != () or tuple(B.shape) != ():
            raise ValueError(f"PUB {idx}: expected 0-d PUB results")
        a = bitarray_row_ints(A, ma)
        b = bitarray_row_ints(B, mb)
        if verify_bitstrings:
            _check_against_bitstrings(A, a)
            _check_against_bitstrings(B, b)
        if a.shape != b.shape or int(A.num_shots) != int(B.num_shots):
            raise ValueError(f"PUB {idx}: registers have different shot counts (rows cannot be joined)")
        if (a >> ma).any() or (b >> mb).any():
            raise ValueError(f"PUB {idx}: record value outside (m_a, m_b)")
        md = getattr(pr, "metadata", None) or {}
        cm = md.get("circuit_metadata") if isinstance(md, dict) else None
        mid = cm.get("id") if isinstance(cm, dict) else None
        if mid is not None and str(mid) != cid:
            raise ValueError(f"PUB {idx}: circuit metadata id {mid!r} != expected ID (results mis-paired)")
        if mid is None and require_metadata_id:
            raise ValueError(f"PUB {idx}: no circuit metadata id to verify the pairing")
        # a shot count different from the registration is kept as is: the analyst marks the job INCOMPLETE
        cells = (a << mb) | b
        raw = cells.astype(np.uint8).tobytes()
        out["pubs"].append(dict(index=idx, id=cid, n=int(len(cells)), cells_b64=base64.b64encode(raw).decode("ascii"),
                                cells_sha256=sha256_bytes(raw), metadata_id_checked=mid is not None,
                                shots_registered=(reg[idx][1] if reg is not None else None)))
    with open(path, "w") as fh:
        json.dump(out, fh, indent=1)
    out["file_sha256"] = sha256_file(path)
    return out


def pub_ids(campaign_path, job):
    """Registered PUB order (IDs) of a job."""
    with open(campaign_path) as fh:
        c = json.load(fh)
    return [r[0] for r in registered_pubs(c, job)]
