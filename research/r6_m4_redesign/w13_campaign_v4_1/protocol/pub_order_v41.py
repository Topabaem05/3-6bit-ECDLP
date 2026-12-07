"""pub_order_v41.py -- Job B PUB-order randomisation of campaign v4.1 (H-D6 item 2).  Standard library only.

OPERATOR + REFEREE CODE (pinned by sha256 in the v4.1 registration).  Holds no key and reads no key.

Procedure
  1. At freeze, the referee draws a secret 256-bit seed (new_seed), stores it ONLY in the sealed map (block "pub_order"),
     and the registration publishes commitment(seed, registered Job B ID list).
  2. Before Job B is submitted, the referee hands the seed (or the derived order) to the operator.  The operator submits
     the Job B PUBs in derive_order(seed, registered IDs) and records the submitted ID order and the order of the
     circuit-metadata IDs returned by the primitive (submission record).  Results are re-ordered to the registered
     order BY METADATA ID before the pinned export (operator_v41.reorder_to_registered), so the pinned analyst sees
     the registered order and is unchanged.
  3. After the analyst commitments are public, the referee opens the sealed map and checks verify(); any mismatch
     invalidates Job B (blocking only).
Why a seed and not a public order: the order stays unknown to everybody but the referee until Job B is submitted, and
the public commitment proves afterwards that the order was fixed before any data and not chosen after seeing Job A.
The order is a uniformly random permutation that does not depend on keys, so it leaks nothing about keys.

Derivation: Fisher-Yates with unbiased integers from HMAC-SHA256(seed, DOMAIN | "draw" | i | counter) (rejection
sampling on 64-bit words), so the order is a deterministic, platform-independent function of (seed, ID list).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets

FORMAT = "r6-pub-order/1"
DOMAIN = b"r6-campaign-v4.1|job-B-pub-order|v1"


def ids_digest(ids):
    ids = [str(i) for i in ids]
    if len(set(ids)) != len(ids) or not ids:
        raise ValueError("registered ID list must be non-empty and without duplicates")
    return hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()


def _seed_bytes(seed_hex):
    if not isinstance(seed_hex, str) or len(seed_hex) != 64:
        raise ValueError("seed must be 64 hex characters (256 bits)")
    return bytes.fromhex(seed_hex)


def new_seed():
    return secrets.token_hex(32)


def commitment(seed_hex, registered_ids):
    s = _seed_bytes(seed_hex)
    return hashlib.sha256(DOMAIN + b"|commit|" + ids_digest(registered_ids).encode() + b"|" + s).hexdigest()


def _randbelow(key, n, i):
    """Unbiased integer in [0, n) from HMAC-SHA256 words (rejection sampling)."""
    limit = (1 << 64) - ((1 << 64) % n)
    ctr = 0
    while True:
        w = hmac.new(key, DOMAIN + b"|draw|" + str(i).encode() + b"|" + str(ctr).encode(), hashlib.sha256).digest()
        for k in range(4):
            x = int.from_bytes(w[8 * k:8 * k + 8], "big")
            if x < limit:
                return x % n
        ctr += 1


def derive_order(seed_hex, registered_ids):
    """Submission order (list of IDs) for the registered ID list."""
    key = _seed_bytes(seed_hex)
    ids_digest(registered_ids)
    out = [str(i) for i in registered_ids]
    for i in range(len(out) - 1, 0, -1):
        j = _randbelow(key, i + 1, i)
        out[i], out[j] = out[j], out[i]
    return out


def verify(seed_hex, commitment_hex, registered_ids, submitted_ids, returned_metadata_ids=None):
    """Referee check after the sealed map is opened.  Returns dict(ok, reasons)."""
    reasons = []
    try:
        c = commitment(seed_hex, registered_ids)
    except ValueError:
        return dict(ok=False, reasons=["PUB_ORDER_SEED_MALFORMED"])
    if not isinstance(commitment_hex, str) or c != commitment_hex.lower():
        reasons.append("PUB_ORDER_COMMITMENT_MISMATCH")
    reg = [str(i) for i in registered_ids]
    sub = [str(i) for i in (submitted_ids or [])]
    if sorted(sub) != sorted(reg):
        reasons.append("PUB_ORDER_ID_SET_MISMATCH")
    elif sub != derive_order(seed_hex, reg):
        reasons.append("PUB_ORDER_MISMATCH")
    if returned_metadata_ids is not None and [str(i) for i in returned_metadata_ids] != sub:
        reasons.append("PUB_ORDER_RETURNED_METADATA_MISMATCH")
    return dict(ok=not reasons, reasons=sorted(set(reasons)))
