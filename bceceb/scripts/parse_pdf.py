"""
Read one BCECEB opening/closing-rank PDF into rows of cell text.

Every BCECEB OR-CR PDF is the same report: one table per page, a thin
rectangle per row, columns INSTITUTE | COURSE/BRANCH | [SEAT TYPE] |
CATEGORY | UR OPENING RANK | UR CLOSING RANK | CAT OPENING RANK | CAT CLOSING
RANK. Two print faults make plain text extraction unsafe:

  * a long institute or course name WRAPS inside its cell over 2-3 lines,
    while the other cells of the row sit on the middle line;
  * a long course name can also OVERFLOW its cell on one line and be drawn
    across the seat-type / category / rank cells (UGEAC-2026 round 2,
    UGEAC-2024 round 1). Text extraction then interleaves the letters
    ("FAeCmHaINleE LEAR").

So cells are filled from text RUNS, not from words: a run is a sequence of
characters in content-stream order on one baseline with no gap. The
overflowing course name is one run, drawn before the seat type, so its
letters stay together; a run belongs to the cell its first character sits
in (pdfplumber's table finder gives the cell boxes).

Checks here (each raises ParseError):
  * every page has one table whose header is the expected one;
  * every run inside the table lands in exactly one cell — nothing dropped;
  * outside the table only the report title and "Page No:- i / n" appear,
    and the page numbers run 1..n with n = the PDF's page count.
"""
from __future__ import annotations

import bisect
import re
from dataclasses import dataclass

import pdfplumber

HEADERS = {
    "INSTITUTE": "institute", "INSTITUTE NAME": "institute",
    "INSTITUE": "institute",  # sic, BCECE-Agriculture 2026 mop-up
    "BRANCH": "course", "COURSE": "course", "COURSE NAME": "course",
    "SEAT TYPE": "seat_type", "CATEGORY": "category",
    "UR OPENING RANK": "ur_open", "UR CLOSING RANK": "ur_close",
    "CAT OPENING RANK": "cat_open", "CAT CLOSING RANK": "cat_close",
}
WITH_SEAT = ["institute", "course", "seat_type", "category", "ur_open", "ur_close", "cat_open", "cat_close"]
NO_SEAT = ["institute", "course", "category", "ur_open", "ur_close", "cat_open", "cat_close"]
PAGE_NO = re.compile(r"Page\s*No\s*:?-?\s*(\d+)\s*/\s*(\d+)", re.I)


class ParseError(Exception):
    pass


@dataclass
class Parsed:
    title: str          # report title as printed on page 1
    columns: list[str]  # WITH_SEAT or NO_SEAT
    rows: list[dict]    # one dict per table row: columns + 'page'
    pages: int


def _runs(page) -> list[dict]:
    runs, cur = [], None
    for c in page.chars:
        if cur and abs(c["top"] - cur["top"]) < 1 and -0.5 < c["x0"] - cur["x1"] < 1.5:
            cur["text"] += c["text"]
            cur["x1"] = c["x1"]
        else:
            if cur:
                runs.append(cur)
            cur = dict(text=c["text"], x0=c["x0"], x1=c["x1"], top=c["top"], bottom=c["bottom"])
    if cur:
        runs.append(cur)
    return [r for r in runs if r["text"].strip()]


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def parse(path) -> Parsed:
    rows, title, columns, page_nos = [], None, None, []
    with pdfplumber.open(path) as pdf:
        n_pages = len(pdf.pages)
        for pno, page in enumerate(pdf.pages, 1):
            tables = page.find_tables()
            if len(tables) != 1:
                raise ParseError(f"{path.name} p{pno}: {len(tables)} tables")
            t = tables[0]
            grid = [[c for c in row.cells] for row in t.rows]
            # row bands (top, bottom) and per-row cell boxes
            bands = []
            for cells in grid:
                boxes = [c for c in cells if c]
                bands.append((min(b[1] for b in boxes), max(b[3] for b in boxes)))
            tops = [b[0] for b in bands]
            text = [[[] for _ in cells] for cells in grid]
            outside = []
            tx0, ttop, tx1, tbottom = t.bbox
            for r in _runs(page):
                y = (r["top"] + r["bottom"]) / 2
                if not (ttop <= y < tbottom):
                    outside.append(r)
                    continue
                i = bisect.bisect_right(tops, y) - 1
                hit = None
                if i >= 0 and bands[i][0] <= y < bands[i][1]:
                    for j, b in enumerate(grid[i]):
                        if b and b[0] - 0.5 <= r["x0"] < b[2]:
                            hit = j
                            break
                if hit is None:
                    raise ParseError(f"{path.name} p{pno}: run outside every cell: {r['text']!r}")
                text[i][hit].append(r)
            cells_txt = [[_clean(" ".join(x["text"] for x in sorted(c, key=lambda x: (round(x["top"]), x["x0"]))))
                          for c in row] for row in text]
            # header
            hdr = [HEADERS.get(_clean(h).upper()) for h in cells_txt[0] if _clean(h)]
            if hdr not in (WITH_SEAT, NO_SEAT):
                raise ParseError(f"{path.name} p{pno}: unexpected header {cells_txt[0]}")
            if columns is None:
                columns = hdr
            elif hdr != columns:
                raise ParseError(f"{path.name} p{pno}: header changed {hdr}")
            idx = [j for j, h in enumerate(cells_txt[0]) if _clean(h)]
            for row in cells_txt[1:]:
                vals = [row[j] if j < len(row) else "" for j in idx]
                extra = [v for j, v in enumerate(row) if j not in idx and v]
                if extra:
                    raise ParseError(f"{path.name} p{pno}: text in an unnamed column {extra}")
                rows.append(dict(zip(columns, vals), page=pno))
            # outside the table: title + page number only
            out = _clean(" ".join(r["text"] for r in sorted(outside, key=lambda x: (round(x["top"]), x["x0"]))))
            m = PAGE_NO.search(out)
            if not m:
                raise ParseError(f"{path.name} p{pno}: no page number in {out!r}")
            page_nos.append((int(m.group(1)), int(m.group(2))))
            rest = _clean(PAGE_NO.sub(" ", out))
            if pno == 1:
                title = rest
            elif rest and rest != title:
                raise ParseError(f"{path.name} p{pno}: unexpected text outside the table {rest!r}")
    if page_nos != [(i, n_pages) for i in range(1, n_pages + 1)]:
        raise ParseError(f"{path.name}: page numbers {page_nos[:3]}… do not run 1..{n_pages}")
    return Parsed(title=title, columns=columns, rows=rows, pages=n_pages)
