"""
Read one JAC Delhi OR-CR PDF into long cells: (region, row label, column
label, sub-column, text). Labelling (what a code means) is build_clean.py's job.

Every PDF draws its table with filled rectangles, so pdfplumber finds the cell
boxes. Text is read by word position, not by pdfplumber's table grid: a
number too wide for its cell wraps onto a second line ("12825" over "4" is
128254 in IIIT-Delhi 2026), and some grids have merged cells pdfplumber
splits unevenly (IIIT-Delhi 2024). So:

  1. every word goes to the smallest cell box that holds its centre;
  2. a cell's text is its words in reading order; a digit line followed by a
     digit line is one wrapped number and is joined without a space;
  3. column headers (category codes, or programme codes) give x-bands, row
     labels (left of the first header) give y-bands, and each value cell lands
     on the (row, column) whose bands hold its centre.

The PDFs are untrusted input; run this with `python -I`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

Box = tuple[float, float, float, float]  # x0, top, x1, bottom


@dataclass
class Cell:
    region: str        # region heading as printed ('DELHI REGION', 'Outside Delhi', ...)
    section: str       # IIIT-Delhi 'Without Bonus' / 'With Bonus'; '' otherwise
    row: str           # row label as printed (branch, or category code)
    col: str           # column label as printed (category code, or programme)
    sub: str           # IIIT-Delhi sub-column: 'JEE' / 'IIIT'; '' otherwise
    text: str          # cell text, wrapped digits joined
    page: int
    row_top: float = 0.0  # top of the row-label cell: two rows can share a label


def _contains(b: Box, x: float, y: float, pad: float = 0.5) -> bool:
    return b[0] - pad <= x <= b[2] + pad and b[1] - pad <= y <= b[3] + pad


def _area(b: Box) -> float:
    return (b[2] - b[0]) * (b[3] - b[1])


def _join(words: list[dict]) -> str:
    """Words of one cell in reading order; digit line + digit line = wrapped number."""
    if not words:
        return ""
    words = sorted(words, key=lambda w: (w["top"], w["x0"]))
    lines: list[list[dict]] = []
    for w in words:
        if lines and abs(w["top"] - lines[-1][0]["top"]) < 2.5:
            lines[-1].append(w)
        else:
            lines.append([w])
    text = ""
    for ln in lines:
        s = " ".join(w["text"] for w in sorted(ln, key=lambda w: w["x0"]))
        if text and text[-1].isdigit() and s[0].isdigit():
            text += s
        elif text:
            text += " " + s
        else:
            text = s
    return text


def page_cells(page) -> list[tuple[Box, str, int]]:
    """(box, text, table index) for every table cell on the page that holds words."""
    boxes: list[Box] = []
    tix: list[int] = []
    for ti, t in enumerate(page.find_tables()):
        for c in t.cells:
            if c is not None:
                boxes.append(c)
                tix.append(ti)
    words = page.extract_words(x_tolerance=1.5, y_tolerance=2)
    by_box: dict[int, list[dict]] = {}
    for w in words:
        cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
        hits = [i for i, b in enumerate(boxes) if _contains(b, cx, cy)]
        if not hits:
            continue
        i = min(hits, key=lambda i: _area(boxes[i]))
        by_box.setdefault(i, []).append(w)
    return [(boxes[i], _join(ws), tix[i]) for i, ws in by_box.items()]


def page_text_lines(page) -> list[tuple[float, str]]:
    """(top, text) per printed line, for headings and free-text notes."""
    out = []
    for ln in page.extract_text_lines(x_tolerance=1.5):
        out.append((ln["top"], ln["text"]))
    return out


def grid(cells: list[tuple[Box, str, int]], is_header, *, is_sub=None,
         region_of=lambda y: "", section_of=lambda y: "", page: int = 0,
         dropped: list[str] | None = None) -> list[Cell]:
    """Lay value cells onto header columns and left-hand row labels.

    is_header(text) -> bool picks column-header cells. is_sub(text) -> label
    or None picks IIIT-Delhi's JEE/IIIT sub-header cells. Headers repeat per
    region/section block; a value cell uses the nearest header row above it.
    A cell below a header that holds a number but lands on no (row, column)
    is appended to `dropped`, so the caller can fail loudly.
    """
    def drop(text: str) -> None:
        if dropped is not None and re.search(r"\d{2,}", text):
            dropped.append(text)

    heads = [(b, t, ti) for b, t, ti in cells if is_header(t)]
    if not heads:
        return []
    subs = [(b, is_sub(t)) for b, t, _ in cells if is_sub and is_sub(t)]
    head_ids = {id(b) for b, _, _ in heads} | {id(b) for b, _ in subs}
    # header rows: group header cells by (table, top); each row starts a block
    # that runs down its own table until the next header row
    # (cells of one header row overlap vertically; some are drawn taller)
    head_rows: dict[tuple[int, float], list[tuple[Box, str]]] = {}
    for b, t, ti in sorted(heads, key=lambda h: h[0][1]):
        key = next((k for k, v in head_rows.items() if k[0] == ti and any(
            min(b[3], hb[3]) - max(b[1], hb[1]) > 1 for hb, _ in v)), (ti, b[1]))
        head_rows.setdefault(key, []).append((b, t))
    first_x = {k: min(b[0] for b, _ in v) for k, v in head_rows.items()}

    def block(ti: int, cy: float) -> tuple[int, float] | None:
        above = [k for k in head_rows if k[0] == ti and k[1] < cy]
        return max(above, key=lambda k: k[1]) if above else None

    # a block's header band ends below its header row and any sub-header
    # (JEE / IIIT Rank) cells hanging under it; row labels start below that
    head_bottom = {}
    for k, v in head_rows.items():
        bottom = max(b[3] for b, _ in v)
        for sb, _ in subs:
            if k[1] <= sb[1] < bottom + 30:
                bottom = max(bottom, sb[3])
        head_bottom[k] = bottom

    labels: dict[tuple[int, float], list[tuple[Box, str]]] = {}
    for b, t, ti in cells:
        k = block(ti, (b[1] + b[3]) / 2)
        if (k is not None and id(b) not in head_ids and t.strip()
                and (b[0] + b[2]) / 2 < first_x[k] and b[1] >= head_bottom[k] - 1):
            labels.setdefault(k, []).append((b, t))

    # DTU numbers its rows (S.No.) and a long branch name can overflow into
    # an un-numbered cell above its row ('Mechanical Engineering with
    # specialization in Automotive' over '11 | Engineering'). In such a block,
    # an un-numbered name cell is the first half of the name below it.
    for k, labs in labels.items():
        snos = [lb for lb, lt in labs if lt.strip().isdigit()]
        if not snos:
            continue
        names = sorted([(lb, lt) for lb, lt in labs if not lt.strip().isdigit()], key=lambda r: r[0][1])
        numbered = lambda lb: any(min(lb[3], s[3]) - max(lb[1], s[1]) > 1 for s in snos)
        merged, carry = [], ""
        for lb, lt in names:
            if not numbered(lb):
                carry = f"{carry} {lt}".strip()
                continue
            merged.append((lb, f"{carry} {lt}".strip() if carry else lt))
            carry = ""
        labels[k] = [(lb, lt) for lb, lt in labs if lt.strip().isdigit()] + merged

    out: list[Cell] = []
    for b, text, ti in cells:
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        k = block(ti, cy)
        if k is None or id(b) in head_ids or cx < first_x[k] or not text.strip():
            continue
        hdr = head_rows[k]
        span = (b[0], b[2])
        sub = ""
        if subs:
            # IIIT-Delhi: the value sits under a JEE / IIIT sub-header cell; the
            # programme header above it can be drawn a few points off, so the
            # sub-header (not the value) picks the programme by overlap
            cand = [(sb, lab) for sb, lab in subs if sb[0] - 0.5 <= cx <= sb[2] + 0.5 and sb[1] < cy]
            if not cand:
                drop(text)
                continue
            sb, sub = max(cand, key=lambda s: s[0][1])
            span = (sb[0], sb[2])
        overlap = [(min(span[1], hb[2]) - max(span[0], hb[0]), t) for hb, t in hdr]
        best = max(overlap, default=(0, None))
        if best[0] <= 0:
            drop(text)
            continue
        col = best[1]
        # every label cell the value cell overlaps vertically: a label can be
        # split over stacked cells ('B.Arch.**' over '(Paper-2)'), and a S.No.
        # cell sits beside the branch name (dropped when a name is there)
        rows = [(lb, lt) for lb, lt in labels.get(k, [])
                if min(b[3], lb[3]) - max(b[1], lb[1]) > 1]
        if not rows and text.strip().isdigit():
            # a number too wide for its cell can spill into a cell of its own
            # just above its row (DTU 2025 R1: '10120' over '0' = 101200);
            # hand the fragment to the row directly below
            rows = [(lb, lt) for lb, lt in labels.get(k, []) if 0 <= lb[1] - b[3] < 2]
        named = [r for r in rows if not r[1].strip().isdigit()]
        rows = sorted(named or rows, key=lambda r: r[0][1])
        if not rows:
            drop(text)
            continue
        label = " ".join(r[1] for r in rows)
        out.append(Cell(region_of(cy), section_of(cy), label, col, sub, text, page,
                        round(rows[0][0][1], 1)))
    return out


def open_pdf(path: Path):
    return pdfplumber.open(path)
