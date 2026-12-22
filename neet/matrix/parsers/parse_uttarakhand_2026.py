#!/usr/bin/env python3
"""
Uttarakhand NEET-UG 2026 state counselling (HNBUMU, meta-secure.com/HNBUMU_NEETUG)
-> PII-free per-allotment rows per round (stage 1 of the 2026 closing build).

SOURCE (official 'PROVISIONAL COMPLETE BROAD SHEET' per round; staged to
gs://avantifellows-external-data/neet/raw/uttarakhand/2026/):
    UG2025SeatAllocationround1.pdf       Round-1 (file name says 2025; header reads NEET-UG-2026)
    UG2026SeatAllocationround2final.pdf  Round-2
    UG2026SeatAllocationround3final.pdf  Round-3
    UG2026SeatAllocationround4FINAL.pdf  Stray round          -> by-round record only
    UG2026SeatAllocationround5FINAL1.pdf Special stray round  -> by-round record only

Each broadsheet row is one candidate who PARTICIPATED in that round, followed by continuation
rows that list the rest of their preferences. Only the candidate's main row (first cell = state
rank) carries 'Alloted Quota' / 'Alloted Category' / 'Alloted College'. Columns are located by
the FIRST header row's names (R1 has 23 columns, R2/R3 26 because 'Previous Round Allotment'
is inserted; the previous-round sub-headers sit on the second header row and are ignored).

PERSONAL DATA: Name and Rollno are never read. Usage: python -I parse_uttarakhand_2026.py <raw> <scratch>
"""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pdfplumber

FILES = {"UG2025SeatAllocationround1.pdf": "R1", "UG2026SeatAllocationround2final.pdf": "R2",
         "UG2026SeatAllocationround3final.pdf": "R3", "UG2026SeatAllocationround4FINAL.pdf": "Stray",
         "UG2026SeatAllocationround5FINAL1.pdf": "Special Stray"}


def _clean(x):
    return " ".join(str(x or "").split())


def parse_file(path):
    out, seen, hdr = [], set(), None
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for t in page.extract_tables() or []:
                for raw in t:
                    c = [_clean(x) for x in raw]
                    if c and c[0].lower().startswith("uk state rank"):
                        hdr = c
                        continue
                    if not hdr or not c or not c[0].isdigit() or len(c) != len(hdr):
                        continue
                    ix = {h: i for i, h in reversed(list(enumerate(hdr))) if h}
                    rank = int(c[0])
                    if rank in seen:
                        continue
                    seen.add(rank)
                    air = c[ix["Neet AIR"]].replace(",", "")
                    out.append(dict(
                        state_rank=rank, sex=c[ix["Sex"]], marks=c[ix["NEET Marks"]],
                        air=int(air) if air.isdigit() else "",
                        domicile=c[ix["Domicile (UK) Claimed"]], neet_cat=c[ix["NEET Category"]],
                        uk_cat=c[ix["UK Category Claimed"]], uk_sub=c[ix["UK Subcategory Claimed"]],
                        wkm=c[ix["WKM Claimed"]], pwd=c[ix["PwD"]],
                        quota=c[ix["Alloted Quota"]], category=c[ix["Alloted Category"]],
                        college=c[ix["Alloted College"]], remark=c[ix["Remark"]]))
    return out


def _job(a):
    return a[0], parse_file(a[1])


def main():
    raw, scratch = map(Path, sys.argv[1:3])
    scratch.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(3) as ex:
        res = dict(ex.map(_job, [(k, raw / k) for k in FILES]))
    for k, rows in res.items():
        lab = FILES[k].replace(" ", "_")
        with open(scratch / f"uk26_{lab}_nopii.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        print(f"{FILES[k]:14} {len(rows):6} candidates, {sum(1 for r in rows if r['college']):5} with an allotted college")


if __name__ == "__main__":
    main()
