"""True redaction of candidate personal data from PSU recruitment notices.

Usage: python -I scripts/redact_notices.py raw raw_redacted   (needs pymupdf)
Originals and outputs are personal data until verified: keep both out of git (raw*/ is ignored).
"""
import re
import sys
from pathlib import Path

import pymupdf

ORIG, OUT = Path(sys.argv[1]), Path(sys.argv[2])

PG = ["powergrid_Notice-4_EC_GATE2025", "powergrid_Notice-5_EE_GATE2025",
      "powergrid_Notice-7_CE_GATE2025", "powergrid_Notice3_CS_GATE2025"]
NH_NAMED = ["nhpc_645cb760b597b", "nhpc_6470abac3471c", "nhpc_64aecfc05ed6c", "nhpc_6538b7a33e185"]
NH_REGONLY = ["nhpc_666b09453061e", "nhpc_678f7fc0604f3", "nhpc_678f7fd7675a3", "nhpc_details_1786682250_2130"]

PG_ID = re.compile(r"^38\d{4}$")          # POWERGRID application IDs
NH_REG = re.compile(r"^\d{8}$")           # NHPC registration numbers
DATE = re.compile(r"^\d{2}[/.-]\d{2}[/.-]\d{4}$")
SERIAL = re.compile(r"^\d{1,3}$")


def lines(page):
    out = {}
    for w in page.get_text("words"):
        out.setdefault((w[5], w[6]), []).append(w)
    return list(out.values())


def rect(ws):
    r = pymupdf.Rect(ws[0][:4])
    for w in ws[1:]:
        r |= pymupdf.Rect(w[:4])
    return r


def dob_rects(page):
    """date token on 'DOB of last selected candidate ... is dd/mm/yyyy' lines"""
    rs = []
    for ws in lines(page):
        txt = " ".join(w[4] for w in ws)
        if "DOB" in txt:
            hit = [w for w in ws if DATE.match(w[4])]
            assert hit, txt
            rs += [pymupdf.Rect(w[:4]) for w in hit]
    return rs


def named_table_rects(page):
    """NHPC selected lists with names: every word in the table body except the
    serial-number column. Body = header row (or below the logos on continuation
    pages) down to the CUT OFF heading or the footer (both footer lines carry 121003)."""
    ws_all = page.get_text("words")
    header = [w for w in ws_all if w[4].upper() == "NAME"]
    top = max(w[3] for w in header) + 1 if header else 85
    stops = [w[1] for w in ws_all if w[4].upper().startswith("CUT") and w[1] > top]
    foot = [w[1] for w in ws_all if "121003" in w[4]]
    bottom = min(stops + foot + [page.rect.height])
    rs = []
    for ws in lines(page):
        y0 = min(w[1] for w in ws)
        if not (top <= y0 < bottom):
            continue
        body = [w for w in ws if not SERIAL.match(w[4])]
        if body:
            rs.append(rect(body))
    return rs


def scrub(doc):
    for page in doc:
        for a in list(page.annots() or []):
            page.delete_annot(a)
        for l in page.get_links():
            page.delete_link(l)
        for key in ("Thumb", "PieceInfo", "Metadata", "AF", "StructParents"):
            if doc.xref_get_key(page.xref, key)[0] != "null":
                doc.xref_set_key(page.xref, key, "null")
    while doc.embfile_count():
        doc.embfile_del(0)
    doc.set_metadata({})
    doc.del_xml_metadata()
    cat = doc.pdf_catalog()
    for key in ("StructTreeRoot", "MarkInfo", "Outlines", "Names", "OpenAction", "AcroForm", "PieceInfo", "Lang", "AF"):
        if doc.xref_get_key(cat, key)[0] != "null":
            doc.xref_set_key(cat, key, "null")
    doc.set_toc([])


def run(name, picker):
    doc = pymupdf.open(ORIG / f"{name}.pdf")
    n = 0
    for page in doc:
        for r in picker(page):
            page.add_redact_annot(r, fill=(0, 0, 0))
            n += 1
        page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_PIXELS)
    scrub(doc)
    doc.save(OUT / f"{name}.pdf", garbage=4, deflate=True, clean=True)
    print(f"{name}: {n} redaction boxes")


for f in PG:
    run(f, lambda p: [pymupdf.Rect(w[:4]) for w in p.get_text("words") if PG_ID.match(w[4])])
for f in NH_NAMED:
    run(f, lambda p: named_table_rects(p) + dob_rects(p))
for f in NH_REGONLY:
    run(f, lambda p: [pymupdf.Rect(w[:4]) for w in p.get_text("words") if NH_REG.match(w[4])] + dob_rects(p))
