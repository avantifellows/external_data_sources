#!/usr/bin/env python3
"""
Haryana NEET-UG 2026 state counselling (DMER Haryana, uhsrugcounselling.com/Notice)
-> PII-free per-allotment rows for each round (stage 1 of the 2026 closing build).

SOURCE (official; all saved to gs://avantifellows-external-data/neet/raw/haryana/2026/):
    160.PDF  Revised Tentative Seat Matrix 2026-27 (31.08.2026)
    162.PDF  (Round-1) Provisional Allotment of seats                     <- R1
    175.PDF  (Round-2) Provisional Allotment of seats                     <- R2
    186.PDF  (Round-3) Provisional Allotment of seats                     <- R3
    205.PDF  (Round-Stray) / 212.PDF (Special Stray) / 218.PDF (Round-6 BDS) -> parsed for the
             by-round record only, NOT used for the closing (stray / special rounds)

Columns are located by HEADER NAME: R1 has 9 columns; R2+ have 13 (previous-round columns
first, then the current round's 'Allotted Institute (Round-N)', 'Allotted Course',
'Allotted Category', 'Remark').

PERSONAL DATA: Reg. No. and Candidate Name columns are never read into the output.
Usage: python -I parse_haryana_2026.py <raw dir> <scratch dir>
"""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pdfplumber

FILES = {"162": "R1", "175": "R2", "186": "R3", "205": "Stray", "212": "Special Stray",
         "218": "R6 (BDS)"}


def _clean(x):
    return " ".join(str(x or "").split())


def _pick(hdr, must, avoid=("previous",)):
    for i, h in enumerate(hdr):
        hl = h.lower()
        if all(m in hl for m in must) and not any(a in hl for a in avoid):
            return i
    return None


def parse_file(path):
    out, seen, hdr = [], set(), None
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for t in page.extract_tables() or []:
                for raw in t:
                    c = [_clean(x) for x in raw]
                    if c and c[0].lower().startswith("sr"):
                        hdr = c
                        continue
                    if not hdr or not c or not c[0].isdigit() or len(c) != len(hdr):
                        continue
                    i_air = _pick(hdr, ["air"]); i_sc = _pick(hdr, ["score"])
                    i_inst = _pick(hdr, ["allotted institute"]); i_course = _pick(hdr, ["allotted course"])
                    i_cat = _pick(hdr, ["allotted category"])
                    i_rem = max(i for i, h in enumerate(hdr) if h.lower().startswith("remark") and "previous" not in h.lower())
                    i_prev = _pick(hdr, ["remark previous"], avoid=())
                    sno = int(c[0])
                    if sno in seen:
                        continue
                    air = c[i_air].replace(",", "")
                    if not air.isdigit():
                        continue
                    seen.add(sno)
                    out.append(dict(sno=sno, air=int(air), score=c[i_sc], institute=c[i_inst],
                                    course=c[i_course].replace(" ", ""), category=c[i_cat].replace(" ", "_"),
                                    category_printed=c[i_cat], remark=c[i_rem],
                                    prev_remark=c[i_prev] if i_prev is not None else ""))
    return out


def _job(a):
    return a[0], parse_file(a[1])


def main():
    raw, scratch = map(Path, sys.argv[1:3])
    scratch.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(3) as ex:
        res = dict(ex.map(_job, [(k, raw / f"{k}.PDF") for k in FILES]))
    for k, rows in res.items():
        with open(scratch / f"hr26_{k}_allotments_nopii.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        print(f"{k} {FILES[k]:14} {len(rows):6} rows")


if __name__ == "__main__":
    main()
