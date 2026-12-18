"""Verify redacted PDFs: no personal value from the original survives (text layer,
raw objects/streams, metadata), and every non-personal token survives.

Usage: python -I scripts/verify_redacted.py raw raw_redacted   (needs pymupdf + pdftotext)
Exits non-zero if anything fails.
"""
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pymupdf

ORIG, RED = Path(sys.argv[1]), Path(sys.argv[2])
ROW = re.compile(r"^\s*\d{1,3}\s+(\d{8})\s+([A-Z][A-Z .\-]*[A-Z])\s*$")
NAMECONT = re.compile(r"^\s*([A-Z][A-Z .\-]*[A-Z])\s*$")
DATE = re.compile(r"\b\d{2}[/.-]\d{2}[/.-]\d{4}\b")
STAFF = ("Madhulica", "nikhil", "shailendra", "skguleria", "Corporate Communication")
ok = True


def text(p, layout=True):
    args = ["pdftotext"] + (["-layout"] if layout else []) + [str(p), "-"]
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout


def raw_blob(d):
    blob = b""
    for x in range(1, d.xref_length()):
        try:
            blob += d.xref_object(x, compressed=False).encode("latin-1", "ignore")
        except Exception:
            pass
        if d.xref_is_stream(x):
            try:
                blob += d.xref_stream(x) or b""
            except Exception:
                pass
    return blob.decode("latin-1")


for red in sorted(RED.glob("*.pdf")):
    o, r = text(ORIG / red.name), text(red)
    d = pymupdf.open(red)
    r_all = r + "\n" + text(red, layout=False) + "\n" + "\n".join(pg.get_text() for pg in d)
    raw = raw_blob(d)
    ids, names, dobs = set(), set(), set()
    if red.name.startswith("powergrid"):
        ids |= set(re.findall(r"\b38\d{4}\b", o))
    else:
        ids |= set(re.findall(r"\b\d{8}\b", o))
    prev_row = False
    for line in o.splitlines():
        m = ROW.match(line)
        if m:
            names.add(m.group(2).strip()); prev_row = True; continue
        m = NAMECONT.match(line)
        if prev_row and m and not line.strip().startswith(("CUT", "Category")):
            names.add(m.group(1).strip())
        prev_row = False if line.strip() else prev_row
        if "DOB" in line:
            dobs |= set(DATE.findall(line))
    name_tokens = {t for n in names for t in re.split(r"[ .\-]+", n) if len(t) >= 3}
    leaks = [v for v in ids | dobs if v in r_all or v in raw or v.encode("utf-16-be").decode("latin-1") in raw]
    leaks += [n for n in names if n in r_all or n in raw]
    leaks += [t for t in name_tokens if re.search(rf"\b{re.escape(t)}\b", r_all, re.I)]
    leaks += [s for s in STAFF if s.lower() in raw.lower()]
    pii = ids | dobs | name_tokens
    otok = Counter(t for t in o.split() if t not in pii and not any(t in n.split() for n in names))
    lost = otok - Counter(r.split())
    meta = {k: v for k, v in d.metadata.items() if v and k not in ("format", "encryption")}
    xmp = d.get_xml_metadata()
    annots = sum(len(list(p.annots() or [])) + len(p.get_links()) for p in d)
    cat = d.pdf_catalog()
    struct = [k for k in ("StructTreeRoot", "Names", "Outlines", "Metadata") if d.xref_get_key(cat, k)[0] != "null"]
    alt = len(re.findall(r"/ActualText|/Alt\b", raw))
    good = not (leaks or lost or meta or xmp or annots or struct or alt or d.embfile_count())
    ok &= good
    print(f"{'OK  ' if good else 'FAIL'} {red.name}: {len(ids)} ids, {len(names)} names "
          f"({len(name_tokens)} tokens), {len(dobs)} DOBs checked; leaks={leaks[:5]} lost={dict(lost)} "
          f"meta={meta} xmp={bool(xmp)} annots={annots} catalog={struct} alt={alt} emb={d.embfile_count()}")
    print(f"     dates left: {sorted(set(DATE.findall(r_all)))}  6+digit runs left: {sorted(set(re.findall(r'[0-9]{6,}', r_all)))}")
print("ALL OK" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
