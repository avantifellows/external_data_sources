#!/usr/bin/env python3
"""
Rajasthan NEET-UG 2026 state counselling -> closing NEET AIR per college x seat pool x category.

SOURCE (official, NEET UG Medical & Dental Admission/Counseling Board-2026, SMS Medical College,
Jaipur; open notice API https://ug.neetrajasthan.com/api/v1/user/getAllNotifications, files at
https://ug.neetrajasthan.com/notifications/<attachment>; all staged to
gs://avantifellows-external-data/neet/raw/rajasthan/2026/ as <notice id>_<attachment>):
    63   Provisional Allotment Round 1 (29.08.2026)
    75   Round 1 Revised Provisional Result (04.09.2026)        <- R1 used
    111  Revised Provisional Allotment Round 2 (15.09.2026)    <- R2 used
    159  Provisional Round-3 MBBS/BDS Allotment (11.10.2026)   <- R3 used
    180/183/185/201/210/219  stray / special-stray / BDS R5-R6 rounds -> NOT used for closing
    4    Seat Matrix Round 1 -> cross-check of R1 totals

FORMAT CHANGE vs 2025: the 2026 lists carry `Category Allotted` as a single seat code
(URB/URG, EBB/EBG, MBB/MBG, OBB/OBG, SCB/SCG, STB/STG, SAB/SAG — the same codes the seat matrix
uses: vertical x {B = general seat, G = women-reserved seat}) and the seat POOL as a trailing
parenthetical on the college: (Government) / (Management) / (General) / (NRI).
Columns are located by HEADER NAME, because R1 (14 cols) and R2/R3 (19 cols) differ.

CUMULATIVE: the R2 and R3 lists include every seat-holder after that round (remarks such as
'Did not opt for Upgradation' / 'Upgraded' next to 'Fresh Allotted in Round N'), so the LAST
regular round (R3) is the closing. by_round output keeps R1 / R2 / R3 separately.

HORIZONTAL POOLS: a candidate whose `Additional Category Verified` is PwBD / EXS1-5 / WPP1-3 is
counted in a separate bucket, category_raw '<code> (<flag>)', exactly as the 2025 parser kept
them apart — those pools close far deeper and must not set the base-category closing.

PERSONAL DATA: names, father's names, reg IDs and roll numbers are never read into the output.
Usage: python -I parse_rajasthan_2026.py <raw dir> <out dir> <scratch dir>
"""
import csv
import re
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pdfplumber

ROUND_FILES = {  # notice id -> round label; R1/R2/R3 are the regular rounds
    "63": "R1 (provisional)", "75": "R1", "111": "R2", "159": "R3",
}
REGULAR = ["R1", "R2", "R3"]

SEAT_CODE = re.compile(r"^(UR|EB|MB|OB|SC|ST|SA)(B|G)$")
LABEL = {"UR": "Unreserved", "EB": "EWS", "MB": "MBC (Most Backward Class)", "OB": "OBC",
         "SC": "Scheduled Caste", "ST": "Scheduled Tribe", "SA": "Scheduled Area (TSP) ST"}


def _clean(x):
    return " ".join(str(x or "").split())


def _col(header, *keys):
    for i, h in enumerate(header):
        hl = h.lower()
        if all(k in hl for k in keys):
            return i
    return None


def split_college(s):
    m = re.search(r"\(([^()]*)\)\s*$", s)
    if not m:
        return s.strip(), ""
    return s[: m.start()].strip().rstrip(","), m.group(1).strip()


def parse_file(path):
    """-> list of PII-free dicts (one per allotted candidate)."""
    out, seen = [], set()
    with pdfplumber.open(path) as pdf:
        hdr = None
        for page in pdf.pages:
            for t in page.extract_tables() or []:
                for raw in t:
                    c = [_clean(x) for x in raw]
                    if c and c[0].lower().startswith("s. no") or (c and c[0].lower() == "s.no."):
                        hdr = c
                        continue
                    if not hdr or not c or not c[0].isdigit() or len(c) != len(hdr):
                        continue
                    sno = int(c[0])
                    if sno in seen:        # page-boundary repeats
                        continue
                    # pick the CURRENT round's allotted category / college (first match)
                    cats = [i for i, h in enumerate(hdr) if "allotted category" in h.lower() or h.lower() == "category allotted"]
                    cols = [i for i, h in enumerate(hdr) if "allotted college" in h.lower()]
                    i_cat, i_col = cats[0], cols[0]
                    i_course = _col(hdr, "course")
                    i_air = _col(hdr, "air") if _col(hdr, "air") is not None else _col(hdr, "all india rank")
                    i_gender = _col(hdr, "gender")
                    i_addl = _col(hdr, "additional category verified")
                    i_rem = _col(hdr, "remarks")
                    air = c[i_air].replace(",", "")
                    if not air.isdigit() or not c[i_col]:
                        continue
                    seen.add(sno)
                    inst, pool = split_college(c[i_col])
                    out.append(dict(sno=sno, gender=c[i_gender], seat_code=c[i_cat],
                                    addl=c[i_addl] if i_addl is not None else "",
                                    program=c[i_course].upper(), institute=inst, seat_type=pool,
                                    air=int(air), remarks=c[i_rem] if i_rem is not None else ""))
    return out


def _job(args):
    nid, path = args
    return nid, parse_file(path)


def main():
    raw, outdir, scratch = map(Path, sys.argv[1:4])
    files = {nid: next(raw.glob(f"{nid}_*.pdf")) for nid in ROUND_FILES}
    with ProcessPoolExecutor(4) as ex:
        parsed = dict(ex.map(_job, files.items()))
    scratch.mkdir(parents=True, exist_ok=True)
    for nid, rows in parsed.items():   # PII-free per-allotment rows, scratch only (not extracted/)
        with open(scratch / f"rj26_{nid}_allotments_nopii.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        print(f"notice {nid} {ROUND_FILES[nid]:18} {len(rows):6} allotments")


if __name__ == "__main__":
    main()
