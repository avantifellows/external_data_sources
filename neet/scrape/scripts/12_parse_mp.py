#!/usr/bin/env python3
"""
Madhya Pradesh (DME MP) state counselling closing ranks, 2025 and 2026, MBBS + BDS,
government and private colleges, from DME's "Allotment Opening Closing" PDFs
(dme.mponline.gov.in/ql_dme/DMECounselling_Public/DMEUG/<year>/).

Row: INST_CODE | INST_TYPE (GOVT/Private) | INST_NAME | COURSE | opening AIR |
closing AIR | opening score | closing score | ALLOTTED CATEGORY/CLASS | TOTAL ALLOTTED
| MP DOMICILE (| NEED_TO_REPORT, 2026 only). closing_rank = the closing NEET AIR.

EACH FILE LISTS THAT ROUND'S ALLOTMENTS ONLY. Checked: 2025 Round 1 allotted 5,163
seats, Round 2 3,109, mop-up 2,207 — far more than MP has seats if the files were
cumulative, and colleges that filled in Round 1 have no Round-2 row in many
categories. So closing = MAX over the regular rounds. (The old build used the
Round-1 allotment list only.)

Rounds
  2025  R1 = "Revised First Round Allotment Opening Closing" (V002_33; _34 is a byte-
        identical re-post; the original V001_30 was superseded after 100 BDS seats
        at Guru Gobind Singh Dental College were withdrawn), R2, Mop-up (V2_93), and
        the court-ordered special round for Guru Gobind Singh Dental College (_109) —
        that college's 100 seats were allotted ONLY in that round, so it is kept.
        Stray vacancy rounds publish no opening/closing file and are not used.
  2026  R1: DME published no opening/closing file for round 1 (only the allotment
        list, _31), so the R1 closing is DERIVED from that list: max AIR per
        (college, course, allotted category). The method is checked every run by
        applying it to the 2025 revised R1 allotment list (_32) and comparing with
        DME's own 2025 R1 opening/closing file (_33). R2 = "Revised Second Round
        Allotment Opening Closing" (_42), Mop-up (_55). Stray / special stray: not used.

Category codes are DME's CASTE/HORIZONTAL/GENDER triple, kept verbatim, plus NRI.
  caste       UR, EWS, OBC, SC, ST
  horizontal  X = none, GS = government-school student, PH = PwD, SN = Sainik
              (defence), FF = freedom-fighter dependant   (seat-chart glossary,
              1st round seat chart UG 2025, KrutiDev Hindi decoded)
  third part  OP = open to both genders
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rounds import EXTRACTED, RAW, assert_unique, close_over_rounds, write  # noqa: E402

SRC = RAW / "mp"
OC = {
    2025: {"R1 (revised)": SRC / "2025/mp25_r1rev_oc_33.pdf",
           "R2": SRC / "2025/mp25_r2_oc_65.pdf",
           "Mop-up": SRC / "2025/mp25_mopup_oc_93.pdf",
           "Special (GGS Dental)": SRC / "2025/mp25_special_gurugobind_oc_109.pdf"},
    2026: {"R2 (revised)": SRC / "2026/mp26_r2rev_oc_42.pdf",
           "Mop-up": SRC / "2026/mp26_mopup_oc_55.pdf"},
}
R1_LIST_2026 = SRC / "2026/mp26_r1_allotment_31.pdf"
R1_LIST_2025 = SRC / "2025/mp25_r1rev_allotment_32.pdf"   # method check only
REGULAR = {2025: list(OC[2025]), 2026: ["R1 (from allotment list)", *OC[2026]]}
LABEL = {2025: "R1+R2+Mop-up (max)", 2026: "R1+R2+Mop-up (max)"}
SOURCE = {2025: "mp_2025_r1r2mopup_oc", 2026: "mp_2026_r1r2mopup_oc"}

CASTE = {"UR": "Unreserved", "EWS": "EWS", "OBC": "OBC", "SC": "Scheduled Caste",
         "ST": "Scheduled Tribe"}
HORIZ = {"X": "", "GS": "government-school student", "PH": "PwD", "SN": "Sainik (defence)",
         "FF": "freedom-fighter dependant"}
CODE = re.compile(r"^(UR|EWS|OBC|SC|ST)/(X|GS|PH|SN|FF)/OP$")
PROGRAM = {"MBBS": "MBBS", "BDS": "BDS"}


def _clean(s) -> str:
    return " ".join(str(s or "").split())


def label(code: str) -> str:
    if code == "NRI":
        return "NRI quota"
    m = CODE.match(code)
    if not m:
        raise SystemExit(f"unknown MP category {code!r}")
    h = HORIZ[m.group(2)]
    return CASTE[m.group(1)] + (f" - {h}" if h else "")


def _row(year, rnd, name, prog, code, closing, opening, inst_type):
    return dict(track="Madhya Pradesh", college_state="Madhya Pradesh", institute=name,
                program=prog, category_raw=code, category_label=label(code),
                seat_type="NRI" if code == "NRI" else "State Quota",
                seat_gender="Gender-Neutral", closing_rank=closing, opening_rank=opening,
                rank_space="NEET AIR", round=rnd, exam_year=year, source=SOURCE[year],
                # DME prints the COLLEGE's type on every row (GOVT / Private) — a property
                # of the institution in this file, not of the seat
                college_type_source={"GOVT": "Govt", "PRIVATE": "Private"}.get(inst_type.upper(), ""))


def parse_oc(path: Path, rnd: str, year: int) -> list[dict]:
    """One row per (bucket) for this round; DME sometimes prints a category twice
    for one college in one round (two allotment batches) — max/min across them."""
    agg: dict[tuple, list] = {}
    names: dict[str, str] = {}
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for r in table:
                    c = [_clean(x) for x in r]
                    if not c[0].isdigit():
                        continue
                    if len(c) < 11 or not (c[4].isdigit() and c[5].isdigit()):
                        raise SystemExit(f"{path.name}: unexpected row {c}")
                    code, name, prog = c[8], c[2], PROGRAM[c[3]]
                    names[c[0]] = name
                    k = (c[0], prog, code, c[1])
                    o, cl = int(c[4]), int(c[5])
                    if k in agg:
                        agg[k] = [min(agg[k][0], o), max(agg[k][1], cl)]
                    else:
                        agg[k] = [o, cl]
    rows = [_row(year, rnd, names[code_], prog, cat, cl, o, typ)
            for (code_, prog, cat, typ), (o, cl) in agg.items()]
    print(f"  {year} {rnd:22} {path.name}: {len(rows)} buckets")
    return rows


def reduce_allotment_list(path: Path) -> dict[tuple, tuple[int, str]]:
    """Per-candidate list -> {(college name, course, allotted category): (max AIR, type)}.
    Columns: S.NO | ROLL | NAME | AIR | SCORE | COMMON RANK | MP RANK | DOMICILE |
    ELIGIBLE CAT | INST TYPE | COURSE | COLLEGE | ALLOTTED CAT. Name/roll never kept."""
    best: dict[tuple, tuple[int, str]] = {}
    n = 0
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for r in table:
                    c = [_clean(x) for x in r]
                    if len(c) != 13 or not c[0].isdigit():
                        continue
                    if c[12] in ("NOT ALLOTTED", ""):
                        continue
                    if not c[3].isdigit() or c[10] not in PROGRAM:
                        raise SystemExit(f"{path.name}: unexpected row sl={c[0]}")
                    label(c[12])                  # validates the code
                    k = (c[11], PROGRAM[c[10]], c[12])
                    air = int(c[3])
                    if k not in best or air > best[k][0]:
                        best[k] = (air, c[9])
                    n += 1
    print(f"  {path.name}: {n} allotments -> {len(best)} buckets")
    return best


def check_method_2025(oc_r1: list[dict]) -> None:
    if not R1_LIST_2025.exists():
        print("  (skip method check: 2025 R1 allotment list not staged)")
        return
    derived = reduce_allotment_list(R1_LIST_2025)
    ref = {(r["institute"], r["program"], r["category_raw"]): r["closing_rank"] for r in oc_r1}
    same = sum(1 for k, v in ref.items() if derived.get(k, (None,))[0] == v)
    print(f"  METHOD CHECK 2025 R1: {same}/{len(ref)} DME closing ranks reproduced exactly; "
          f"{len(set(derived) - set(ref))} derived buckets absent from DME's file")
    for k, v in list(ref.items()):
        if derived.get(k, (None,))[0] != v:
            print("    differs:", k, v, derived.get(k))
    if same < 0.95 * len(ref):
        raise SystemExit("allotment-list derivation does not reproduce DME's 2025 R1 file")


def main() -> None:
    for year in (2025, 2026):
        by_round = []
        for rnd, path in OC[year].items():
            by_round.extend(parse_oc(path, rnd, year))
        if year == 2025:
            check_method_2025([r for r in by_round if r["round"] == "R1 (revised)"])
        if year == 2026:
            for (name, prog, cat), (air, typ) in reduce_allotment_list(R1_LIST_2026).items():
                by_round.append(_row(2026, "R1 (from allotment list)", name, prog, cat, air, "", typ))
        write(by_round, EXTRACTED / f"mp_{year}_by_round.csv")
        closing = close_over_rounds(by_round, REGULAR[year], LABEL[year], SOURCE[year])
        assert_unique(closing)
        write(closing, EXTRACTED / f"mp_{year}_closing.csv")


if __name__ == "__main__":
    main()
