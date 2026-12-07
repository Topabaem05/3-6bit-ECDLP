"""make_bib.py -- verify paper/references.bib against the literature track (default), or
regenerate it from research/r7_literature/refs.json (--regenerate-from-refs).

Since draft v0.2 references.bib is curated: venue strings are split into journal/volume/
number/pages fields (audit v0.1, item m14), and eleven sources checked in
r7_literature/PRIOR_ART_CHECK.md (section 6, "verified only") are cited that are not in
refs.json.  Regenerating from refs.json would drop those entries and undo the field split,
so the default mode only CHECKS the file and never writes it:

  1. every key cited in main.tex / sections/*.tex has an entry in references.bib, and every
     entry is cited (no stale entries);
  2. a key that is in refs.json must have doi_verified == true there, and the DOI and year in
     references.bib must equal the refs.json values;
  3. a key that is not in refs.json must be a row key of the citation table in section 6 of
     PRIOR_ART_CHECK.md, must carry a url or doi, and that DOI (or the URL without its scheme)
     must occur in PRIOR_ART_CHECK.md, so the entry points at the source that was checked;
  4. references.bib is ASCII-only.
The script fails (exit 1) otherwise, so an unverified reference cannot enter the paper.

--regenerate-from-refs keeps the v0.1 behaviour (write references.bib from cited refs.json
entries, venue strings in one field) and refuses if any cited key is not in refs.json.

Usage: .venv/bin/python -I paper/scripts/make_bib.py [--regenerate-from-refs]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
RESEARCH = PAPER.parents[1]
REFS = RESEARCH / "r7_literature" / "refs.json"
PRIOR = RESEARCH / "r7_literature" / "PRIOR_ART_CHECK.md"
OUT = PAPER / "references.bib"

ACCENTS = {"\u0301": "'", "\u0300": "`", "\u0308": '"', "\u0302": "^", "\u0303": "~",
           "\u030c": "v", "\u030a": "r", "\u0327": "c", "\u0304": "="}
SPECIAL = {"\u00df": r"{\ss}", "\u00f8": r"{\o}", "\u00d8": r"{\O}", "\u0142": r"{\l}",
           "\u2013": "--", "\u2014": "---", "\u2018": "`", "\u2019": "'", "\u201c": "``",
           "\u201d": "''", "\u00e6": r"{\ae}", "\u0131": r"{\i}", "|": r"{\textbar}",
           "\u27e9": r"$\rangle$", "\u27e8": r"$\langle$", "\u00d7": r"$\times$"}


def to_ascii(s: str) -> str:
    out = []
    for ch in s:
        if ord(ch) < 128:
            out.append({"&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_"}.get(ch, ch))
            continue
        if ch in SPECIAL:
            out.append(SPECIAL[ch])
            continue
        dec = unicodedata.normalize("NFD", ch)
        base, marks = dec[0], dec[1:]
        if len(marks) == 1 and marks in ACCENTS and ord(base) < 128:
            b = r"\i" if (base == "i" and ACCENTS[marks] in "'`\"^~=") else base
            out.append("{\\" + ACCENTS[marks] + ("{" + b + "}" if len(b) > 1 or ACCENTS[marks].isalpha() else b) + "}")
            continue
        raise ValueError(f"no ASCII mapping for {ch!r} (U+{ord(ch):04X}) in {s!r}")
    return "".join(out)


def cited_keys() -> list[str]:
    keys: list[str] = []
    files = [PAPER / "main.tex"] + sorted((PAPER / "sections").glob("*.tex"))
    for f in files:
        txt = re.sub(r"(?<!\\)%.*", "", f.read_text(encoding="utf-8"))
        for m in re.finditer(r"\\cite[pt]?\*?(?:\[[^\]]*\])*\{([^}]*)\}", txt):
            for k in m.group(1).split(","):
                k = k.strip()
                if k and k not in keys:
                    keys.append(k)
    return keys


def parse_bib(text: str) -> dict[str, dict[str, str]]:
    """Minimal BibTeX reader: entry type, key and top-level 'field = {value}' pairs."""
    entries: dict[str, dict[str, str]] = {}
    for m in re.finditer(r"^@(\w+)\{([^,\s]+),", text, flags=re.M):
        kind, key = m.group(1).lower(), m.group(2)
        i, depth = m.end(), 1          # the '{' after '@kind' is open
        while i < len(text) and depth:
            depth += (text[i] == "{") - (text[i] == "}")
            i += 1
        body = text[m.end():i - 1]
        fields = {"_type": kind}
        for fm in re.finditer(r"(\w+)\s*=\s*\{", body):
            j, d = fm.end(), 1
            while j < len(body) and d:
                d += (body[j] == "{") - (body[j] == "}")
                j += 1
            fields.setdefault(fm.group(1).lower(), body[fm.end():j - 1])
        if key in entries:
            raise SystemExit(f"make_bib: duplicate bib key {key}")
        entries[key] = fields
    return entries


def prior_art_keys(text: str) -> set[str]:
    """Row keys of the citation table in section 6 of PRIOR_ART_CHECK.md."""
    m = re.search(r"^## 6\..*?(?=^## |\Z)", text, flags=re.M | re.S)
    if not m:
        raise SystemExit("make_bib: section 6 (citation table) not found in PRIOR_ART_CHECK.md")
    return set(re.findall(r"^\| ([A-Za-z][A-Za-z0-9]+)(?: \([^|]*\))? \|", m.group(0), flags=re.M))


def check() -> int:
    refs = {r["key"]: r for r in json.loads(REFS.read_text(encoding="utf-8"))}
    raw = OUT.read_bytes()
    fails: list[str] = []
    try:
        raw.decode("ascii")
    except UnicodeDecodeError as e:
        fails.append(f"references.bib: non-ASCII byte at {e.start}")
    bib = parse_bib(raw.decode("utf-8", errors="replace"))
    prior_txt = PRIOR.read_text(encoding="utf-8")
    prior_keys = prior_art_keys(prior_txt)
    keys = cited_keys()
    for k in keys:
        if k not in bib:
            fails.append(f"cited key {k} has no entry in references.bib")
    for k in sorted(set(bib) - set(keys)):
        fails.append(f"references.bib entry {k} is not cited (stale)")
    n_refs = n_prior = 0
    for k in keys:
        if k not in bib:
            continue
        e = bib[k]
        doi = e.get("doi", "").strip()
        if k in refs:
            r = refs[k]
            n_refs += 1
            if not r.get("doi_verified"):
                fails.append(f"{k}: doi_verified is not true in refs.json")
            if (r.get("doi") or "").lower() != doi.lower():
                fails.append(f"{k}: DOI {doi!r} differs from refs.json {r.get('doi')!r}")
            if str(r.get("year")) != e.get("year", "").strip():
                fails.append(f"{k}: year {e.get('year')!r} differs from refs.json {r.get('year')!r}")
        else:
            n_prior += 1
            if k not in prior_keys:
                fails.append(f"{k}: neither in refs.json nor in the PRIOR_ART_CHECK.md citation table")
                continue
            url = re.sub(r"^https?://", "", e.get("url", "").strip())
            if not doi and not url:
                fails.append(f"{k}: needs a doi or url")
            if doi and doi.lower() not in prior_txt.lower():
                fails.append(f"{k}: DOI {doi} does not occur in PRIOR_ART_CHECK.md")
            if not doi and url and url not in prior_txt:
                fails.append(f"{k}: URL {url} does not occur in PRIOR_ART_CHECK.md")
    if fails:
        print("make_bib (check): FAILED")
        for f in fails:
            print("  -", f)
        return 1
    print(f"make_bib (check): references.bib ok ({len(keys)} cited entries: {n_refs} DOI-verified in "
          f"refs.json, {n_prior} from the PRIOR_ART_CHECK.md citation table; no stale entries)")
    return 0


def entry(r: dict) -> str:
    venue = r["venue"]
    authors = " and ".join(to_ascii(a) for a in r["authors"])
    title = "{" + to_ascii(r["title"]) + "}"
    fields = [("author", authors), ("title", title), ("year", str(r["year"]))]
    if re.search(r"arXiv", venue) and not re.search(r"Phys\.|Nat\.|Science|J\.", venue):
        kind = "misc"
        fields.append(("howpublished", to_ascii(venue)))
    elif re.search(r"LNCS|ASIACRYPT|PQCrypto|EUROCRYPT|QCQC|DAC", venue):
        kind = "inproceedings"
        fields.append(("booktitle", to_ascii(venue)))
    else:
        kind = "article"
        fields.append(("journal", to_ascii(venue)))
    if r.get("doi"):
        fields.append(("doi", r["doi"]))
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields)
    return f"@{kind}{{{r['key']},\n{body}\n}}\n"


def regenerate() -> int:
    refs = {r["key"]: r for r in json.loads(REFS.read_text(encoding="utf-8"))}
    keys = cited_keys()
    bad = [k for k in keys if k not in refs]
    unver = [k for k in keys if k in refs and not refs[k].get("doi_verified")]
    if bad or unver:
        print("make_bib --regenerate-from-refs: REFUSED; cited keys not in refs.json (would be dropped):",
              bad, "; unverified keys:", unver)
        return 1
    lines = ["% references.bib -- GENERATED by paper/scripts/make_bib.py --regenerate-from-refs from",
             "% r7_literature/refs.json.  Only cited entries with doi_verified == true are included.", ""]
    for k in keys:
        lines.append(entry(refs[k]))
    OUT.write_text("\n".join(lines), encoding="ascii")
    print(f"wrote {OUT} ({len(keys)} cited entries, all DOI-verified in refs.json)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--regenerate-from-refs", action="store_true",
                    help="overwrite references.bib from refs.json (v0.1 behaviour; undoes the field split)")
    a = ap.parse_args()
    return regenerate() if a.regenerate_from_refs else check()


if __name__ == "__main__":
    sys.exit(main())
