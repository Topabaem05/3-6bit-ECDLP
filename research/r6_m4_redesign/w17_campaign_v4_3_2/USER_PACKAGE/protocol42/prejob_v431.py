"""prejob_v431.py -- verdict of the calibration PRE-JOB of campaign v4.3.1 (H-D6 item 3; H-D8a fixes).  Standard library
+ numpy.  Derived from w13_campaign_v4_1/protocol/prejob_v41.py (sha256 d015a0e3...365d1, preserved untouched) with two
targeted fixes:
  1. report() L82 key bug fixed ("CALZ_err_rate" / "CALZXT_err_rate") so report_only emits CALZXT_minus_CALZ_err.
  2. evaluate() validates usage_s and remaining_after_s with math.isfinite so NaN / inf fails closed (DO_NOT_START,
     P5_REMAINING_INVALID / P5_USAGE_MALFORMED) even on direct calls.
All evaluate() thresholds (92/193/192) and logic for finite inputs are 100% identical to prejob_v41.py.

OPERATOR + REFEREE CODE (pinned by sha256 in the v4.3.1 registration).  Key-free: the pre-job circuits (KF0, CALZ,
CALT, CALZXT) contain no key and no target; the pre-job is NOT a campaign job (it is not in campaign["jobs"], the
analyst never sees it) and it is run BEFORE Job A.  Its only possible consequences are START or DO_NOT_START:
it can never raise a cap, never unblock anything, never change Job A / Job B.  Since no target data exist when it runs,
it cannot affect validity (THEOREM_v4: the pre-job records are part of F_0, a do-not-start event is in F_0, and a
blocking event cannot raise the false-certification probability).

Input: the pre-job export written by the PINNED exporter (w10_tools/operator/export_shots.export_shots with
campaign_path=None, job="PRE", require_metadata_id=True), the registration (block "calibration_prejob"), and the
usage numbers (U_PRE reported by the platform, remaining allowance after the pre-job, in seconds).
Rules (all registered in the block; any failure -> DO_NOT_START):
  P0 integrity   exactly the registered PUB IDs in the registered order, registered shots, metadata IDs verified,
                 per-PUB cells sha256 correct, written by the pinned exporter
  P1 sanity      the modal cell of every pre-job PUB equals its expected cell (bit order / compile sanity)
  P2 leakage     S_leak (KF0 count of u in {8,12,14,15}, v = 15)                      > count threshold -> DNS
  P3 non-QND q0  S_q0 (CALZ isolated errors at cycles 1..6)                           > count threshold -> DNS
  P4 non-QND q1  S_q1 (CALT isolated errors at cycles 1, 3, 5)                        > count threshold -> DNS
  P5 budget      U_PRE > cap_PRE + margin (cap not honoured), or remaining allowance < campaign caps + safety
                 (or NaN / inf / non-numeric -> P5_REMAINING_INVALID / P5_USAGE_MALFORMED)
Report-only (never used for the verdict): CALZ / CALT error rate and carry, CALT isolated errors at 1-positions,
CALT sticky triples, CALZXT - CALZ error rate (crosstalk), KF0 c_ab.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math

import numpy as np

FORMAT = "r6-campaign-v4.1-prejob-verdict/1"


def _bits():
    return np.array([[((x >> 4) >> i) & 1 for i in range(4)] + [((x & 15) >> i) & 1 for i in range(4)]
                     for x in range(256)], dtype=np.int64)


BITS = _bits()


def pattern_cell(bits):
    b = [int(c) for c in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def h_leak_vec():
    u, v = np.arange(256) >> 4, np.arange(256) & 15
    return (np.isin(u, (8, 12, 14, 15)) & (v == 15)).astype(np.int64)


def h_iso_vec(pattern, positions):
    pt = np.array([int(c) for c in pattern])
    e = BITS ^ pt
    return sum((e[:, i] == 1) & (e[:, i - 1] == 0) & (e[:, i + 1] == 0) for i in positions).astype(np.int64)


STATS = {"S_leak": lambda: h_leak_vec(),
         "S_q0": lambda: h_iso_vec("00000000", range(1, 7)),
         "S_q1": lambda: h_iso_vec("10101010", (1, 3, 5))}


def _cells(rec):
    raw = base64.b64decode(rec["cells_b64"])
    if hashlib.sha256(raw).hexdigest() != rec["cells_sha256"]:
        raise ValueError("cells sha256 mismatch")
    return np.frombuffer(raw, np.uint8).astype(np.int64)


def report(counts):
    out = {}
    for cid, pat in (("CALZ", "00000000"), ("CALT", "10101010"), ("CALZXT", "00000000")):
        if cid not in counts:
            continue
        c = counts[cid]
        n = c.sum()
        e = BITS ^ np.array([int(ch) for ch in pat])
        ne = float(c @ e[:, :7].sum(1))
        out[f"{cid}_err_rate"] = float(c @ e.mean(1)) / n
        out[f"{cid}_carry"] = float(c @ (e[:, :7] * e[:, 1:]).sum(1)) / ne if ne else None
    if "CALZ_err_rate" in out and "CALZXT_err_rate" in out:
        out["CALZXT_minus_CALZ_err"] = out["CALZXT_err_rate"] - out["CALZ_err_rate"]
    if "CALT" in counts:
        c = counts["CALT"]
        out["CALT_iso_at_1_positions"] = float(c @ h_iso_vec("10101010", (2, 4, 6))) / (3 * c.sum())
        st = sum(((BITS[:, i] == 1) & (BITS[:, i + 1] == 1) & (BITS[:, i + 2] == 1)).astype(float) for i in (0, 2, 4))
        out["CALT_sticky3"] = float(c @ st) / (3 * c.sum())
    if "KF0" in counts:
        c = counts["KF0"]
        ca3, cb0 = BITS[:, 3] == 1, BITS[:, 4] == 1
        out["KF0_c_ab"] = float(c[ca3 & cb0].sum() / c[ca3].sum()) if c[ca3].sum() else None
    return out


def evaluate(export, campaign, usage_s=None, remaining_after_s=None):
    """Pre-job verdict.  export: dict (pinned exporter output); campaign: dict (v4.1 registration)."""
    blk = campaign["calibration_prejob"]
    reg = [(p["id"], int(p["shots"])) for p in blk["pubs"]]
    reasons, stats = [], {}
    recs = export.get("pubs", [])
    if export.get("job") != blk["job_name"]:
        reasons.append("P0_WRONG_JOB_NAME")
    if export.get("exporter_sha256") != campaign["pins"].get("w10_tools/operator/export_shots.py"):
        reasons.append("P0_EXPORTER_NOT_PINNED")
    if [str(r["id"]) for r in recs] != [i for i, _ in reg]:
        reasons.append("P0_PUB_LIST_OR_ORDER_MISMATCH")
    counts = {}
    for r in recs:
        cid = str(r["id"])
        want = dict(reg).get(cid)
        try:
            x = _cells(r)
        except (ValueError, KeyError):
            reasons.append("P0_CELLS_CORRUPT")
            continue
        if want is None or len(x) != want or int(r.get("n", -1)) != len(x):
            reasons.append("P0_SHOTS_MISMATCH")
        if not r.get("metadata_id_checked", False):
            reasons.append("P0_METADATA_ID_NOT_VERIFIED")
        if x.size and (x.min() < 0 or x.max() > 255):
            reasons.append("P0_CELL_RANGE")
            continue
        counts[cid] = np.bincount(x, minlength=256).astype(np.int64)
    for p in blk["pubs"]:
        cid = p["id"]
        if cid not in counts:
            reasons.append("P0_PUB_MISSING")
            continue
        exp = int(p["expected_cell"])
        modal = int(np.argmax(counts[cid]))
        stats[f"modal_{cid}"] = dict(modal=modal, expected=exp, frac_expected=float(counts[cid][exp] / counts[cid].sum()))
        if modal != exp:
            reasons.append("P1_MODAL_CELL_MISMATCH")
    for r, rule in blk["rules"].items():
        cid = rule["circuit"]
        if cid not in counts:
            continue
        h = STATS[r]()
        cnt = int(counts[cid] @ h)
        stats[r] = dict(count=cnt, count_threshold=int(rule["count_threshold"]), rate=cnt / float(rule["denominator"]),
                        exceed=bool(cnt > int(rule["count_threshold"])))
        if cnt > int(rule["count_threshold"]):
            reasons.append(rule["reason"])
    bud = blk["budget"]
    if usage_s is None:
        reasons.append("P5_USAGE_NOT_REPORTED")
    elif not (isinstance(usage_s, (int, float)) and not isinstance(usage_s, bool) and math.isfinite(usage_s)
              and usage_s >= 0):
        reasons.append("P5_USAGE_MALFORMED")
    elif usage_s > float(bud["cap_s"]) + float(bud["overrun_margin_s"]):
        reasons.append("P5_CAP_NOT_HONOURED")
    if remaining_after_s is None:
        reasons.append("P5_REMAINING_NOT_GIVEN")
    elif not (isinstance(remaining_after_s, (int, float)) and not isinstance(remaining_after_s, bool)
              and math.isfinite(remaining_after_s)):
        reasons.append("P5_REMAINING_INVALID")
    elif remaining_after_s < float(bud["remaining_needed_after_prejob_s"]):
        reasons.append("P5_USAGE_WINDOW")
    rep = report(counts)
    verdict = "START" if not reasons else "DO_NOT_START"
    return dict(format=FORMAT, verdict=verdict, reasons=sorted(set(reasons)), statistics=stats, report_only=rep,
                usage_s=usage_s, remaining_after_s=remaining_after_s,
                note="DO_NOT_START ends the attempt with no campaign (no conclusion); START only permits Job A under "
                     "the registered procedure; nothing here raises a cap or changes a job")
