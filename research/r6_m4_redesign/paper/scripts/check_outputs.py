"""check_outputs.py -- post-build checks for the paper figure/number outputs.

1. Every figure listed in figures/manifest.json has its PNG and PDF outputs, and
   the recorded sha256 of each evidence file still matches the file on disk.
2. Leak scan: no generated text file (numbers.tex, numbers_manifest.json,
   figures/manifest.json, figures/README.md, scripts) contains a delivered file ID
   token (e.g. L01..L10, LK1, LK2) -- the paper outputs must not carry any
   file-ID -> key linkage.  PDF figures are scanned for the same tokens in their
   uncompressed text operators where possible.
3. PDFs embed TrueType (Type 42) fonts, not Type 3.
Exit status 1 on any failure.
"""
from __future__ import annotations

import json
import re
import sys
import zlib
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402

ID_TOKEN = re.compile(r"\b(L0[1-9]|L10|LK[12])\b")


def pdf_text_streams(path: Path) -> str:
    data = path.read_bytes()
    out = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        chunk = m.group(1)
        try:
            out.append(zlib.decompress(chunk).decode("latin-1", "ignore"))
        except zlib.error:
            out.append(chunk.decode("latin-1", "ignore"))
    return "\n".join(out)


def main() -> int:
    fails: list[str] = []
    man = json.loads(ev.MANIFEST.read_text(encoding="utf-8"))
    figs = man.get("figures", {})
    expected = sorted(p.stem for p in (PAPER / "figures" / "scripts").glob("fig*.py"))
    missing = [e for e in expected if e not in figs]
    if missing:
        fails.append(f"manifest lacks entries for: {missing}")
    for name, ent in figs.items():
        for o in ent["outputs"]:
            p = ev.RESEARCH / o["path"]
            if not p.is_file():
                fails.append(f"{name}: missing output {o['path']}")
        exts = {Path(o["path"]).suffix for o in ent["outputs"]}
        if not {".png", ".pdf"} <= exts:
            fails.append(f"{name}: outputs must include png and pdf, got {exts}")
        for e in ent["evidence"]:
            p = ev.RESEARCH / e["path"]
            if not p.is_file():
                fails.append(f"{name}: evidence file vanished {e['path']}")
            elif ev.sha256_file(p) != e["sha256"]:
                fails.append(f"{name}: evidence changed since build {e['path']}")
        if not ent.get("caption_draft"):
            fails.append(f"{name}: empty caption draft")
    texts = [PAPER / "numbers.tex", PAPER / "numbers_manifest.json", ev.MANIFEST,
             PAPER / "figures" / "README.md"]
    texts += list((PAPER / "figures" / "scripts").glob("*.py")) + list((PAPER / "scripts").glob("*"))
    texts += [PAPER / "figlib.py", PAPER / "evlib.py"]
    for t in texts:
        if t.is_file() and t.name != "check_outputs.py":
            hits = ID_TOKEN.findall(t.read_text(encoding="utf-8", errors="ignore"))
            if hits:
                fails.append(f"leak scan: {t.relative_to(PAPER)} contains file-ID tokens {sorted(set(hits))}")
    for pdf in sorted((PAPER / "figures").glob("*.pdf")):
        txt = pdf_text_streams(pdf)
        raw = pdf.read_bytes()
        if ID_TOKEN.search(txt):
            fails.append(f"leak scan: {pdf.name} text contains file-ID tokens")
        if b"/Subtype /Type3" in raw:
            fails.append(f"{pdf.name}: Type 3 fonts present")
    if fails:
        print("CHECK FAILED:")
        for f in fails:
            print("  -", f)
        return 1
    print(f"check ok: {len(figs)} figures, evidence hashes match, no file-ID tokens, no Type 3 fonts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
