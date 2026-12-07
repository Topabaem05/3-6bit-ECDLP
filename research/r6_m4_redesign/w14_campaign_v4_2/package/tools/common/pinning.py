"""pinning.py -- MANDATORY campaign sha256 pinning for the w12 hardened tools (operator, referee, budget, preflight).

Closes verifier issue (1) (VERIFICATION_PARALLEL.md section 3 item 4 / section 4 item 4): every hardened entry point
refuses to run unless the expected campaign sha256 is given EXPLICITLY (a 64-hex string) or read from a PINNED FILE
(e.g. w11_campaign_v4/campaign_v4.sha256, `shasum -a 256` format), and refuses on any mismatch.

Design rules
  * The campaign file is read ONCE; its bytes are hashed and parsed from those same bytes (no second read, no TOCTOU).
  * The loaded campaign is a PinnedCampaign (a dict subclass that remembers sha256, path and raw bytes).  Hardened
    functions accept ONLY a PinnedCampaign and re-check that the in-memory dict still equals json.loads(raw) (an
    in-memory edit after loading is refused).
  * Pinned code (the frozen tools) is executed with load_module_pinned(): the bytes are hashed, compared with the
    registration pin, then exactly those bytes are compiled and executed.
Standard library only.  Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import types

HEX64 = re.compile(r"[0-9a-f]{64}")


class PinError(RuntimeError):
    """Raised when a mandatory pin is missing, malformed or does not match."""


# ============================================================================================ hashing
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def sha256_file(path):
    return sha256_bytes(read_bytes(path))


# ============================================================================================ expected sha256
def parse_sha256(value, what="campaign sha256"):
    """Normalise and validate a sha256 hex string.  None, empty or malformed -> PinError."""
    if value is None:
        raise PinError(f"MANDATORY {what} missing: pass it explicitly (--campaign-sha256 HEX) or from a pinned file "
                       f"(--campaign-sha256-file PATH)")
    s = str(value).strip().lower()
    if not HEX64.fullmatch(s):
        raise PinError(f"{what} is not a 64-hex sha256: {value!r}")
    return s


def read_sha256_file(path, what="campaign sha256"):
    """Pinned-file form: the first non-empty line is '<hex>' or '<hex>  <filename>' (shasum format)."""
    try:
        txt = read_bytes(path).decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise PinError(f"cannot read the pinned {what} file {path!r}: {e}") from None
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
    if not lines:
        raise PinError(f"pinned {what} file {path!r} is empty")
    return parse_sha256(lines[0].split()[0], what)


def resolve_expected_sha256(sha256=None, sha256_file=None, what="campaign sha256"):
    """Exactly the mandatory rule: at least one source; if both are given they must agree."""
    vals = []
    if sha256 is not None:
        vals.append(parse_sha256(sha256, what))
    if sha256_file is not None:
        vals.append(read_sha256_file(sha256_file, what))
    if not vals:
        parse_sha256(None, what)                       # raises the MANDATORY message
    if len(set(vals)) != 1:
        raise PinError(f"explicit {what} and the pinned file disagree")
    return vals[0]


def add_cli_args(ap):
    ap.add_argument("--campaign-sha256", default=None, help="expected campaign sha256 (MANDATORY unless the file form)")
    ap.add_argument("--campaign-sha256-file", default=None,
                    help="pinned file with the expected campaign sha256 (e.g. campaign_v4.sha256)")


def cli_expected(args):
    return resolve_expected_sha256(args.campaign_sha256, args.campaign_sha256_file)


# ============================================================================================ pinned campaign
class PinnedCampaign(dict):
    """Campaign dict whose file bytes matched an explicitly given sha256.  Attributes: sha256, path, raw."""

    def __init__(self, data, sha256, path, raw):
        super().__init__(data)
        self.sha256 = sha256
        self.path = path
        self.raw = raw


def load_campaign(path, expected_sha256):
    """Read the campaign ONCE, hash the bytes, refuse on mismatch, parse the same bytes."""
    exp = parse_sha256(expected_sha256)
    try:
        raw = read_bytes(path)
    except OSError as e:
        raise PinError(f"cannot read the campaign file: {e}") from None
    sha = sha256_bytes(raw)
    if sha != exp:
        raise PinError(f"campaign sha256 {sha} != expected {exp} (refused)")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise PinError(f"campaign file is not JSON: {e}") from None
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise PinError("campaign file has no job list")
    return PinnedCampaign(data, sha, os.path.abspath(path), raw)


def require_pinned(campaign):
    """Accept only a PinnedCampaign whose content still equals its verified bytes."""
    if not isinstance(campaign, PinnedCampaign):
        raise PinError("campaign must be loaded with load_campaign(path, expected_sha256) (mandatory sha256 check)")
    if json.loads(campaign.raw.decode("utf-8")) != dict(campaign):
        raise PinError("pinned campaign was modified in memory after its sha256 check (refused)")
    if sha256_bytes(campaign.raw) != campaign.sha256:
        raise PinError("pinned campaign bytes changed (refused)")
    return campaign


def plain(campaign):
    """A deep plain-dict copy (for code that must not touch the pinned object)."""
    return json.loads(campaign.raw.decode("utf-8"))


def campaign_pin(campaign, rel_path):
    """sha256 the registration pins for `rel_path` (path relative to research/r6_m4_redesign).  Missing -> PinError."""
    pins = campaign.get("pins") or {}
    if rel_path not in pins:
        raise PinError(f"the registration does not pin {rel_path!r}")
    return parse_sha256(pins[rel_path], f"pin of {rel_path}")


# ============================================================================================ pinned code
def load_module_pinned(path, expected_sha256, name):
    """Hash the file, compare with the pin, then compile and execute EXACTLY the hashed bytes."""
    exp = parse_sha256(expected_sha256, f"pin of {os.path.basename(path)}")
    raw = read_bytes(path)
    sha = sha256_bytes(raw)
    if sha != exp:
        raise PinError(f"{path}: sha256 {sha} != pinned {exp} (refused before execution)")
    mod = types.ModuleType(name)
    mod.__file__ = os.path.abspath(path)
    exec(compile(raw, mod.__file__, "exec"), mod.__dict__)
    mod.__pinned_sha256__ = sha
    return mod


def frozen_dir_default():
    """tools/frozen/ next to this package (byte-identical copies of the rev-1 pinned tools)."""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frozen")


def load_frozen(campaign, rel_path, name, frozen_dir=None):
    """Load a frozen tool `rel_path` (pin key, e.g. 'w10_tools/budget/budget.py') from frozen_dir after checking it
    against the PINNED campaign's own pin."""
    require_pinned(campaign)
    base = frozen_dir or frozen_dir_default()
    return load_module_pinned(os.path.join(base, rel_path), campaign_pin(campaign, rel_path), name)


def write_json_atomic(path, obj, indent=1):
    tmp = f"{path}.tmp-{os.getpid()}"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=indent, sort_keys=True)
    os.replace(tmp, path)
    return sha256_file(path)
