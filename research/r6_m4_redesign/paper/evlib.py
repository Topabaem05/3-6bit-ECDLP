"""evlib -- evidence access with provenance recording for paper figures and numbers.

Every number shown in a figure or written to numbers.tex must be read from an
evidence file by a script.  This module

  * opens evidence files relative to the research/ root (read-only),
  * records each file's sha256 and every key path that was actually read
    (through a recording proxy, `Node`), and
  * merges a per-figure entry into figures/manifest.json.

Privacy rule enforced by convention and by `forbid`: scripts must never read
file-ID -> key fields (e.g. v_eval2 rows' 'fid'/'key') and never write per-key
data in file-ID order.  `Node` raises if a forbidden field name is accessed.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Iterator

PAPER = Path(__file__).resolve().parent              # .../r6_m4_redesign/paper
R6 = PAPER.parent                                     # .../r6_m4_redesign
RESEARCH = R6.parent                                  # .../research
FIGDIR = PAPER / "figures"
MANIFEST = FIGDIR / "manifest.json"

# Field names that carry file-ID <-> key linkage (or per-key data in file-ID order) in verifier
# and producer outputs.  The list is not exhaustive: it covers the fields found by the v0.1 audit
# (item m18: e6_D min_file/min_key, e2_B noiseless_keys/cz_per_file, e1_A delivered_match_per_key,
# W7 p_by_key) plus the original names.  e3_C's 'kat_keys' dict cannot be listed because
# w6_ldirect/results.json uses the same name for a plain list of the two KAT keys; no script reads
# e3_C's field (checked by review, not by this list).
FORBIDDEN_FIELDS = frozenset({"fid", "file_id", "kat_keys_by_file", "map", "mapping",
                              "sealed_map", "id_to_key", "min_file", "min_key", "noiseless_keys",
                              "cz_per_file", "delivered_match_per_key", "p_by_key"})


def delivered_file_ids() -> set[str]:
    """Blind file IDs of every delivery, for the leak scanners (audit v0.1 item m18).

    Returns the stems of the delivered circuit files in directories named 'qasm' under
    r6_m4_redesign/ (M4R deliveries and the running M4H deliveries), so that a new ID format is
    covered without writing any ID into a scanner.  Only directory listings are read: never a
    file's content, a manifest or a map, so the result carries no file-ID -> key linkage.
    Stems without a digit (public names) are skipped.
    """
    ids: set[str] = set()
    for p in R6.glob("**/qasm/**/*.qasm"):
        if PAPER in p.parents:
            continue
        s = p.stem
        if 3 <= len(s) <= 8 and re.fullmatch(r"[A-Za-z0-9]+", s) and re.search(r"\d", s):
            ids.add(s)
    return ids


def id_token_regex(static: str) -> "re.Pattern[str]":
    """Leak-scan regex: the static token families `static` plus every delivered file ID."""
    alts = [static] + [re.escape(s) for s in sorted(delivered_file_ids())]
    return re.compile(r"\b(" + "|".join(alts) + r")\b")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(RESEARCH))
    except ValueError:
        return str(path.resolve())


class Recorder:
    """Collects (file, sha256, key paths) for one figure or one numbers build."""

    def __init__(self):
        self.files: dict[str, dict[str, Any]] = {}

    # -- opening -----------------------------------------------------------
    def _touch(self, rel: str) -> Path:
        p = (RESEARCH / rel).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"evidence file missing: {rel}")
        r = _rel(p)
        if r not in self.files:
            self.files[r] = {"sha256": sha256_file(p), "keys": set()}
        return p

    def json(self, rel: str) -> "Node":
        p = self._touch(rel)
        with open(p, "r", encoding="utf-8") as f:
            obj = json.load(f, parse_constant=_parse_constant)
        return Node(obj, "", self.files[_rel(p)]["keys"])

    def text(self, rel: str) -> str:
        p = self._touch(rel)
        self.files[_rel(p)]["keys"].add("<full text>")
        return p.read_text(encoding="utf-8")

    def regex(self, rel: str, pattern: str, group: int = 1, cast=float, flags=0):
        """Return cast(match.group(group)) of the first match of `pattern` in a text file."""
        p = self._touch(rel)
        txt = p.read_text(encoding="utf-8")
        m = re.search(pattern, txt, flags)
        if not m:
            raise ValueError(f"pattern not found in {rel}: {pattern!r}")
        self.files[_rel(p)]["keys"].add(f"regex:{pattern}#g{group}")
        val = m.group(group)
        return cast(val.replace(",", "")) if cast in (int, float) else cast(val)

    def exists(self, rel: str) -> bool:
        return (RESEARCH / rel).is_file()

    # -- export ------------------------------------------------------------
    def evidence_list(self) -> list[dict[str, Any]]:
        return [{"path": k, "sha256": v["sha256"], "keys": sorted(v["keys"])}
                for k, v in sorted(self.files.items())]


def _parse_constant(name: str):
    return {"Infinity": math.inf, "-Infinity": -math.inf, "NaN": math.nan}[name]


class Node:
    """Read-only recording proxy around parsed JSON.

    Leaf reads (numbers, strings, None) record the key path; list indices are
    generalised to '[]'.  `raw()` returns the underlying object and records
    the path with a '/*' suffix.
    """

    __slots__ = ("_o", "_p", "_rec")

    def __init__(self, obj, path: str, rec: set):
        self._o = obj
        self._p = path
        self._rec = rec

    def _child(self, key):
        if isinstance(key, str) and key in FORBIDDEN_FIELDS:
            raise PermissionError(f"forbidden linkage field accessed: {key}")
        v = self._o[key]
        seg = "[]" if isinstance(self._o, list) else str(key)
        p = f"{self._p}/{seg}" if self._p else seg
        if isinstance(v, (dict, list)):
            return Node(v, p, self._rec)
        self._rec.add(p)
        return v

    def __getitem__(self, key):
        return self._child(key)

    def get(self, key, default=None):
        if isinstance(self._o, dict) and key in self._o:
            return self._child(key)
        return default

    def __contains__(self, key):
        return key in self._o

    def __len__(self):
        return len(self._o)

    def keys(self):
        return list(self._o.keys())

    def items(self) -> Iterator:
        for k in list(self._o.keys()):
            yield k, self._child(k)

    def values(self) -> Iterator:
        for k in list(self._o.keys()):
            yield self._child(k)

    def __iter__(self):
        if isinstance(self._o, list):
            for i in range(len(self._o)):
                yield self._child(i)
        else:
            yield from list(self._o.keys())

    def path(self, *keys):
        node = self
        for k in keys:
            node = node[k]
        return node

    def raw(self):
        self._rec.add((self._p or "<root>") + "/*")
        return self._o

    @property
    def is_list(self) -> bool:
        return isinstance(self._o, list)


def resolve(node: Node, keypath: str):
    """Resolve 'a/b/c' (ints allowed for list positions) on a Node."""
    cur = node
    for seg in keypath.split("/"):
        if isinstance(cur, Node) and cur.is_list:
            cur = cur[int(seg)]
        else:
            cur = cur[seg]
    return cur


# ---------------------------------------------------------------------------
# Milestone criteria constants, extracted from the criteria documents by regex
# ---------------------------------------------------------------------------

_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


def _pow10_sup(s: str) -> float:
    """'⁴' -> 1e4 (superscript exponent of a power of ten written as 10⁴)."""
    return float(10 ** int(s.translate(_SUP)))


def milestone_constants(rec: Recorder) -> dict[str, float]:
    """Numerical thresholds of criteria D, E, F, G as written in MILESTONE.md."""
    m = "r6_m4_redesign/MILESTONE.md"
    return {
        "D_p_cert": rec.regex(m, r"P\(certified\) ≥ ([0-9.]+)"),
        "E_total_s": rec.regex(m, r"QPU 시간이 ([0-9]+) s의 ([0-9]+)%", 1),
        "E_fraction_pct": rec.regex(m, r"QPU 시간이 ([0-9]+) s의 ([0-9]+)%", 2),
        "F_bound": rec.regex(m, r"분석적 상한이 ([0-9.e\-]+) 이하"),
        "F_min_trials": rec.regex(m, r"시행 10([⁰¹²³⁴⁵⁶⁷⁸⁹]+)회 이상", 1, cast=_pow10_sup),
        "G_dP_tol": rec.regex(m, r"\|ΔP_cert\| ≤ ([0-9.]+)"),
    }


def m4h_constants(rec: Recorder) -> dict[str, float]:
    """Registered M4H decision H-D1 (fixed N_T of the H-direct campaign)."""
    m = "r6_m4_redesign/MILESTONE_H.md"
    return {"HD1_fixed_NT": rec.regex(m, r"고정 N_T = ([0-9,]+)", 1, cast=int)}


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------

def update_manifest(name: str, script: Path, outputs: list[Path], rec: Recorder,
                    caption: str, notes: list[str] | None = None,
                    not_made: list[str] | None = None) -> dict:
    """Merge one figure entry into figures/manifest.json (sequential builds only)."""
    FIGDIR.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {}
    if MANIFEST.exists():
        try:
            data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    figs = data.setdefault("figures", {})
    figs[name] = {
        "script": _rel(Path(script)),
        "script_sha256": sha256_file(Path(script)),
        "figlib_sha256": sha256_file(PAPER / "figlib.py"),
        "outputs": [{"path": _rel(p), "sha256": sha256_file(p)} for p in outputs],
        "evidence": rec.evidence_list(),
        "caption_draft": caption,
        "notes": notes or [],
        "not_made": not_made or [],
    }
    data["about"] = {
        "description": "figure -> script -> evidence files (sha256, key paths read) -> caption draft",
        "paths_relative_to": "research/",
        "caveat": "Figures 2-12 are simulation-only results under an assumed noise model; Figure 13 shows the live ibm_kingston runs of v4.4.1 Attempt #1 and the Amendment 2 run v4.4.2 (sanitized public return files).",
        "style": "style conventions after figures4papers (Chen Liu), CC BY-NC 4.0",
        "privacy": "no file-ID -> key mapping and no per-key data in file-ID order is stored here",
    }
    data["figures"] = dict(sorted(figs.items()))
    MANIFEST.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return figs[name]
