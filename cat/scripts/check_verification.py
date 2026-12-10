#!/usr/bin/env python3
"""
Second-pass verification of the hand transcription.

data/verification_second_pass.csv is an INDEPENDENT re-extraction: a second
reader was given only the row keys (file, page, table, programme, printed row
label, which fields to fill) and re-read every number from `pdftotext -layout`
or the saved HTML, without seeing the transcription. This script:

  1. compares every second-pass number with data/cutoffs_transcribed.csv;
  2. runs an automatic text check: for each printed row, looks in the page text
     (pdftotext -layout) or HTML table rows for a line carrying the row label and
     all of its numbers (rows built from footnotes / PwD columns / multi-line
     labels can't be matched this way and are reported as 'n/a');
  3. writes verified=true/false and verification_note back into the transcription.

A mismatch the transcriber has reviewed against the document is listed in
REVIEWED with the reason; those rows stay verified=true with the note. Any other
mismatch -> verified=false and the build refuses to run.

Usage:
  python3 scripts/check_verification.py            # compare + write back
  python3 scripts/check_verification.py --dry-run  # report only
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import RAW, SECOND_PASS, TRANSCRIBED

KEY = ["source_file", "source_page", "source_table", "programme_raw", "programme", "category_raw"]
NUM = ["varc_min_pct", "dilr_min_pct", "qa_min_pct", "overall_min_pct",
       "class10_min_pct", "class12_min_pct", "graduation_min_pct"]

# (source_file, field) -> why the transcription differs from a plain by-header reading.
_RAIPUR = ("Raipur's header orders QA, DILR, VRC, but its ST/DAP values only equal the CAP table it says it "
           "follows when read as VARC, DILR, QA; header taken as mislabelled")
REVIEWED: dict[tuple[str, str], str] = {
    ("iim-raipur/2024-26_pgp-admission-policy_wayback-20240503.html", "varc_min_pct"): _RAIPUR,
    ("iim-raipur/2024-26_pgp-admission-policy_wayback-20240503.html", "qa_min_pct"): _RAIPUR,
    ("iim-raipur/2023-25_pgp-admission-policy.html", "varc_min_pct"): _RAIPUR,
    ("iim-raipur/2023-25_pgp-admission-policy.html", "qa_min_pct"): _RAIPUR,
}


@lru_cache(maxsize=None)
def page_lines(source_file: str, page: str | None) -> tuple[str, ...]:
    path = RAW / source_file
    if path.suffix == ".pdf":
        a, _, b = (page or "1").partition("-")
        txt = subprocess.run(["pdftotext", "-layout", "-f", a, "-l", b or a, str(path), "-"],
                             capture_output=True, text=True, check=True).stdout
        return tuple(txt.splitlines())
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    return tuple(" | ".join(c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"]))
                 for tr in soup.find_all("tr"))


def nums_in(line: str) -> set[float]:
    return {float(x) for x in re.findall(r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])", line)}


def text_check(row: pd.Series) -> str:
    vals = {float(row[c]) for c in NUM if pd.notna(row[c])}
    label = re.split(r"[\s/,(*#-]+", row.category_raw.strip())[0].lower()
    for line in page_lines(row.source_file, row.source_page):
        if label and label in line.lower() and vals <= nums_in(line):
            return "ok"
    return "n/a"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    tr = pd.read_csv(TRANSCRIBED, dtype=str, keep_default_na=False)
    sp = pd.read_csv(SECOND_PASS, dtype=str, keep_default_na=False)
    sp["source_page"] = sp.source_page.str.replace(r"\.0$", "", regex=True)
    for d in (tr, sp):
        for c in NUM:
            d[c] = pd.to_numeric(d[c].replace({"": None}))
    printed = tr.drop_duplicates(KEY)
    m = printed.merge(sp, on=KEY, how="left", suffixes=("", "_2"), indicator=True)
    missing = m[m._merge == "left_only"]
    if len(missing):
        raise SystemExit(f"{len(missing)} printed rows have no second-pass entry:\n{missing[KEY].head(20)}")

    status: dict[tuple, tuple[bool, str]] = {}
    n_checked = n_mismatch = n_reviewed = 0
    text = {"ok": 0, "n/a": 0}
    for _, r in m.iterrows():
        notes, ok = [], True
        for c in NUM:
            if pd.isna(r[c]) and pd.isna(r[c + "_2"]):
                continue
            n_checked += 1
            if pd.notna(r[c]) and pd.notna(r[c + "_2"]) and float(r[c]) == float(r[c + "_2"]):
                continue
            why = REVIEWED.get((r.source_file, c))
            if why:
                n_reviewed += 1
                notes.append(f"{c}: second pass read {r[c + '_2']} by header, kept {r[c]} ({why})")
            else:
                n_mismatch += 1
                ok = False
                notes.append(f"MISMATCH {c}: transcribed {r[c]} vs second pass {r[c + '_2']}")
        if r.get("comment"):
            notes.append(f"second-pass comment: {r.comment}")
        t = text_check(r)
        text[t] += 1
        notes.append(f"auto text check: {t}")
        status[tuple(r[k] for k in KEY)] = (ok, "; ".join(notes))

    keys = tr[KEY].apply(tuple, axis=1)
    tr["verified"] = keys.map(lambda k: "true" if status[k][0] else "false")
    tr["verification_note"] = keys.map(lambda k: status[k][1])
    print(f"printed rows: {len(m)}  numbers compared: {n_checked}  unexplained mismatches: {n_mismatch}  "
          f"reviewed differences: {n_reviewed}")
    print(f"automatic text check: {text['ok']} rows matched a source line, {text['n/a']} not matchable")
    print(f"transcription rows verified: {(tr.verified == 'true').sum()} / {len(tr)}")
    for k, (ok, note) in status.items():
        if not ok or "second pass read" in note:
            print("  ", k[0], "|", k[5], "|", k[4], "->", note)
    if not args.dry_run:
        for c in NUM:
            tr[c] = tr[c].map(lambda v: "" if pd.isna(v) else f"{v:g}")
        tr.to_csv(TRANSCRIBED, index=False)
        print(f"  wrote verified flags to {TRANSCRIBED.name}")


if __name__ == "__main__":
    main()
