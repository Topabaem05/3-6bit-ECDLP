"""prejob_v44.py -- verdict of the calibration PRE-JOB of campaign v4.4 (decision H-D6 item 3; H-D8a fixes; v4.4 defect B5:
R4 + parametric R5-R7).  Standard library + numpy.  Derived from prejob_v431.py (carried through the v4.3.2 package, itself derived from
w13_campaign_v4_1/protocol/prejob_v41.py, sha256 d015a0e3...365d1).  The v4.3.1 fixes are kept: report() emits
CALZXT_minus_CALZ_err; evaluate() validates usage_s and remaining_after_s with math.isfinite (NaN / inf fail closed).
The thresholds 92 / 193 / 192 and the logic of P0-P5 for finite inputs are unchanged.

NEW IN v4.4 (all read from the registration block "calibration_prejob", never from this file):
  P0 shots     every PRE PUB has the SAME registered shot count (qiskit-ibm-runtime >= 0.52: one shot count per job)
  R4 (P6)      KF0 P(cell 0) gate: rule kind "min_expected_count" -> count(KF0 == expected cell) < count_min ->
               P6_KF0_LOW_P0 (daily heterogeneity / bad-coupler detector, AUC ~ 0.93 in r9 hetero)
  R5 (P7)      PRE_Q23   ($23 and the coupler $16-$23 via a CNOT transfer chain onto the control)
  R6 (P8)      PRE_CPOR  (CZ conditional phase CP and sx over-rotation OR, Ramsey / echo amplification)
  R7 (P9)      PRE_ZZ    (neighbour-dependent ZZ + spectator $4 measurement-induced dephasing p_md witness onto $3)
               R5-R7: rule kinds "predicate_count_max" (the SPEC+-calibrated probes: number of shots whose record cell satisfies
               a registered mask / XOR predicate > count_threshold) and "mismatch_count_max" (deterministic point-mass probes).
               The circuits live in protocol44/circuits/ and every threshold in the registration (calibrated at 2,048 shots with
               the exact-law SPEC+ model; integrate/out/probe_calibration_2048.json).
Every rule is blocking only (START / DO_NOT_START); the pre-job can never raise a cap or unblock anything.

OPERATOR + REFEREE CODE (pinned by sha256 in the v4.4 registration).  Key-free: the pre-job circuits contain no key and no
target; the pre-job is NOT a campaign job (not in campaign["jobs"], the analyst never sees it) and runs BEFORE Job A.  Its
only possible consequences are START or DO_NOT_START (THEOREM_v4_4 Lemma A3.1: the pre-job records are part of F_0 and a
blocking event cannot raise the false-certification probability).

Input: the pre-job export written by the PINNED exporter (w10_tools/operator/export_shots.export_shots with
campaign_path=None, job="PRE", require_metadata_id=True), the registration (block "calibration_prejob"), and the usage
numbers (U_PRE reported by the platform, remaining allowance after the pre-job, in seconds).
Rules (all registered in the block; any failure -> DO_NOT_START):
  P0 integrity   exactly the registered PUB IDs in the registered order, ONE registered shot count, metadata IDs verified,
                 per-PUB cells sha256 correct, written by the pinned exporter
  P1 sanity      the modal cell of every pre-job PUB equals its expected cell (bit order / compile sanity)
  P2 leakage     S_leak (KF0 count of u in {8,12,14,15}, v = 15)                      > count threshold -> DNS
  P3 non-QND q0  S_q0 (CALZ isolated errors at cycles 1..6)                           > count threshold -> DNS
  P4 non-QND q1  S_q1 (CALT isolated errors at cycles 1, 3, 5)                        > count threshold -> DNS
  P5 budget      U_PRE > cap_PRE + margin (cap not honoured), or remaining allowance < campaign caps + safety
                 (or NaN / inf / non-numeric -> P5_REMAINING_INVALID / P5_USAGE_MALFORMED)
  P6 R4, P7 R5, P8 R6, P9 R7  (rules of kind min_expected_count / mismatch_count_max above)
Report-only (never used for the verdict): CALZ / CALT error rate and carry, CALT isolated errors at 1-positions,
CALT sticky triples, CALZXT - CALZ error rate (crosstalk), KF0 c_ab.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math

import numpy as np

FORMAT = "r6-campaign-v4.4-prejob-verdict/1"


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


def _int_field(rule, key):
    v = rule[key]
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise ValueError(f"rule field {key} is not a non-negative integer: {v!r}")
    return v


def predicate_vector(pred):
    """0/1 vector over the 256 cells of a registered predicate: {"type": "mask_any", "mask": m} -> (cell & m) != 0;
    {"type": "xor_bits", "bits": [a, b]} -> record bit a XOR record bit b (cell bit i = bit i of x = 16 u + v)."""
    x = np.arange(256)
    t = pred["type"]
    if t == "mask_any":
        m = pred["mask"]
        if isinstance(m, bool) or not isinstance(m, int) or not 1 <= m <= 255:
            raise ValueError("mask outside 1..255")
        return ((x & m) != 0).astype(np.int64)
    if t == "xor_bits":
        a, b = pred["bits"]
        for v in (a, b):
            if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 7:
                raise ValueError("bit outside 0..7")
        if a == b:
            raise ValueError("identical bits")
        return (((x >> a) ^ (x >> b)) & 1).astype(np.int64)
    raise ValueError(f"unknown predicate {t!r}")


def rule_outcome(name, rule, counts_c):
    """(count, threshold, exceed) of one registered rule on the 256-cell count vector of its circuit.
    kind 'h_sum' (default; S_leak / S_q0 / S_q1): sum of the registered per-shot statistic > count_threshold.
    kind 'min_expected_count' (R4): count of the expected cell < count_min.
    kind 'mismatch_count_max': shots - count of the expected cell > count_threshold.
    kind 'predicate_count_max' (R5-R7 of the SPEC+ calibration): number of shots whose record cell satisfies the registered
    predicate (mask_any / xor_bits) > count_threshold."""
    kind = rule.get("kind", "h_sum")
    if kind == "h_sum":
        thr = _int_field(rule, "count_threshold")
        cnt = int(counts_c @ STATS[name]())
        return cnt, thr, cnt > thr
    if kind == "predicate_count_max":
        thr = _int_field(rule, "count_threshold")
        vec = predicate_vector(rule["predicate"])
        cnt = int(counts_c @ vec)
        return cnt, thr, cnt > thr
    cell = _int_field(rule, "expected_cell")
    if cell > 255:
        raise ValueError("expected_cell outside 0..255")
    if kind == "min_expected_count":
        thr = _int_field(rule, "count_min")
        cnt = int(counts_c[cell])
        return cnt, thr, cnt < thr
    if kind == "mismatch_count_max":
        thr = _int_field(rule, "count_threshold")
        cnt = int(counts_c.sum() - counts_c[cell])
        return cnt, thr, cnt > thr
    raise ValueError(f"unknown rule kind {kind!r}")


def report(counts):
    out = {}
    for cid, pat in (("CALZ", "00000000"), ("CALT", "10101010"), ("CALZXT", "00000000")):
        if cid not in counts:
            reasons.append("P0_PUB_MISSING")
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
    """Pre-job verdict.  export: dict (pinned exporter output); campaign: dict (v4.4 registration)."""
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
        _tot = int(counts[cid].sum())
        stats[f"modal_{cid}"] = dict(modal=modal, expected=exp, frac_expected=(float(counts[cid][exp] / _tot) if _tot > 0 else 0.0))
        if modal != exp:
            reasons.append("P1_MODAL_CELL_MISMATCH")
    shots_set = {int(p["shots"]) for p in blk["pubs"]}
    if len(shots_set) != 1:
        reasons.append("P0_SHOTS_NOT_UNIFORM")
    for r, rule in blk["rules"].items():
        cid = rule["circuit"]
        if cid not in counts:
            reasons.append("P0_PUB_MISSING")
            continue
        try:
            cnt, thr, exceed = rule_outcome(r, rule, counts[cid])
        except (KeyError, TypeError, ValueError):
            reasons.append("P0_RULE_MALFORMED")
            continue
        stats[r] = dict(count=cnt, threshold=thr, kind=rule.get("kind", "h_sum"),
                        rate=cnt / float(rule["denominator"]), exceed=bool(exceed))
        if exceed:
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
