#!/usr/bin/env python3
"""
Second-pass verification of the COAP transcriptions against the raw documents.

For every (source_file, source_page) the multiset of printed numbers is re-extracted
independently of how the CSV was made:
  PDF  -> `pdftotext -layout -f N -l N`
  HTML -> tag-stripped text (scripts/styles removed), page 1
  XLSM -> every cell value of the sheet named in source_page (openpyxl, no macros run)
and every min_score / max_score value in the CSV must be found there, as many
times as the CSV uses it. Any shortfall fails the build.

It also counts the score-like printed numbers the CSV did NOT use (100-1000 for
GATE-score pages; decimals for normalised marks), which is how skipped content
(CEED/CAT rows, department total rows, serial numbers, typos) is accounted for.
Per-document counts are written to coap/verification_counts.csv.

Usage: python3 scripts/verify.py   (also called from build_clean.py)
"""
from __future__ import annotations

import html
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
NUM = re.compile(r"(?<![\d.])\d+(?:\.\d+)?(?![\d])")


def _nums(text: str) -> Counter:
    return Counter(float(x.rstrip(".")) for x in NUM.findall(text))


def page_numbers(raw: Path, page: str) -> Counter:
    suf = raw.suffix.lower()
    if suf == ".pdf":
        p = int(page)
        txt = subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), str(raw), "-"],
                             check=True, capture_output=True, text=True).stdout
        return _nums(txt)
    if suf in {".html", ".htm"}:
        t = raw.read_text(encoding="utf-8", errors="replace")
        t = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", t)
        return _nums(html.unescape(re.sub(r"<[^>]+>", " ", t)))
    if suf in {".xlsm", ".xlsx"}:
        import openpyxl
        ws = openpyxl.load_workbook(raw, data_only=True, read_only=True)[page]
        c = Counter()
        for row in ws.iter_rows(values_only=True):
            for v in row:
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    c[float(v)] += 1
                elif isinstance(v, str):
                    c += _nums(v)
        return c
    raise SystemExit(f"no extractor for {raw.name}")


def verify_all(t: pd.DataFrame, raw_dir: Path) -> dict:
    stats = {"values": 0, "pages": 0, "files": 0, "unused": 0}
    per_file = []
    for f, gf in t.groupby("source_file"):
        fv = fu = 0
        for page, g in gf.groupby("source_page"):
            have = page_numbers(raw_dir / f, page)
            vals = [float(x) for c in ("min_score", "max_score") for x in g[c] if x != ""]
            need = Counter(vals)
            short = {v: (n, have[v]) for v, n in need.items() if have[v] < n}
            if short:
                raise SystemExit(f"VERIFY FAIL {f} page {page}: value -> (used, printed) {short}")
            left = have - need
            marks = (g["score_type"] != "gate_score").all()
            unused = sum(n for v, n in left.items() if (0 < v < 100 and v != int(v)) if marks) if marks else \
                sum(n for v, n in left.items() if 100 <= v <= 1000 and v == int(v))
            fv += len(vals)
            fu += unused
            stats["pages"] += 1
        per_file.append({"source_file": f, "rows": len(gf), "values_checked": fv,
                         "pages": gf["source_page"].nunique(), "unused_score_like_printed": fu})
        stats["values"] += fv
        stats["unused"] += fu
        stats["files"] += 1
    pd.DataFrame(per_file).to_csv(ROOT / "verification_counts.csv", index=False)
    return stats


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_clean import load_transcribed
    from sources import RAW
    s = verify_all(load_transcribed(), RAW)
    print(s)
