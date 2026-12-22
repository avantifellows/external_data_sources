#!/usr/bin/env python3
"""
Bihar (BCECEB UGMAC) state-quota closing ranks, 2025 and 2026, from the board's own
"Opening and Closing Rank" PDFs. Every course UGMAC admits: MBBS, BDS, BVSc & AH,
BFSc. Government AND private colleges.

Each row of a board PDF: INSTITUTE | COURSE | SEAT TYPE (General / Female) |
CATEGORY | NEET-AIR opening | NEET-AIR closing | UR opening | UR closing | CAT
opening | CAT closing. closing_rank here is the NEET All-India Rank column; the
UR/CAT columns are BCECEB's state ranks and are not loaded.

Files (bceceboard.bihar.gov.in/pdf_Web/):
  2025  UGMAC25_SOCRANK.pdf   "COMBINED (FIRST AND SECOND ROUND)"
        UGMAC25_TOCRANK.pdf   "THIRD ROUND"
  2026  UGMAC26_OCR_R1.pdf, _R2.pdf, _R3.pdf   rounds 1-3
        UGMAC26_OCR_R4.pdf    "STRAY VACANCY ROUND"  -> NOT loaded

EACH FILE LISTS THAT ROUND'S ALLOTMENTS ONLY. Checked: 2025 R1+R2 allotted
A.N.M.M.C. Gaya General-UR MBBS (closing 13,996) but the R3 file has no such row —
the seats were already full. Taking the R3 file alone (what neet_fact_cutoffs held
until now) therefore dropped every bucket that closed before round 3, and made the
rest look tighter than they were. Closing rank = MAX over the regular rounds.

Categories are kept AS PUBLISHED (the previous build merged Female into General and
BC into EBC, and dropped DQ / RCG):
  UR, BC (Backward Class), EBC (Extremely Backward Class), EWS, SC, ST,
  RCG  Reserved Category Girls (3% of state seats; prospectus PROS_UGMAC26 §3)
  DQ   Disabled Quota (NEET PH candidates; prospectus §3.6)
  WQ   Ward Quota (wards of Bihar Animal Science University staff; BVSc/BFSc)
  MM / SM  Muslim / Sikh minority quota in minority private colleges
  NRI
2026 R1 spells three codes out (WARD-QUOTA, MUSLIM-MINORITY, SIKH-MINORITY); they
are folded to the short codes R2/R3 and 2025 use, so a seat reads the same in every
round. SEAT TYPE 'Female' (Bihar's horizontal women's reservation) is kept as
seat_gender = 'Female-only'.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rounds import EXTRACTED, RAW, assert_unique, close_over_rounds, write  # noqa: E402

SRC = RAW / "bihar"
FILES = {
    2025: {"R1+R2": SRC / "2025/UGMAC25_SOCRANK.pdf", "R3": SRC / "2025/UGMAC25_TOCRANK.pdf"},
    2026: {"R1": SRC / "2026/UGMAC26_OCR_R1.pdf", "R2": SRC / "2026/UGMAC26_OCR_R2.pdf",
           "R3": SRC / "2026/UGMAC26_OCR_R3.pdf", "Stray": SRC / "2026/UGMAC26_OCR_R4.pdf"},
}
REGULAR = {2025: ["R1+R2", "R3"], 2026: ["R1", "R2", "R3"]}
SOURCE = {2025: "bihar_2025_r1r2r3_ocr", 2026: "bihar_2026_r1r2r3_ocr"}

PROGRAM = {"M.B.B.S.": "MBBS", "B.D.S.": "BDS", "B.V.Sc. & A.H.": "BVSc & AH",
           "B.F.Sc.": "BFSc", "B.F.Sc.(Self Finance)": "BFSc"}
LONG_CODE = {"WARD-QUOTA": "WQ", "MUSLIM-MINORITY": "MM", "SIKH-MINORITY": "SM"}
LABEL = {"UR": "Unreserved", "BC": "Backward Class", "EBC": "Extremely Backward Class",
         "EWS": "Economically Weaker Section", "SC": "Scheduled Caste", "ST": "Scheduled Tribe",
         "RCG": "Reserved Category Girls", "DQ": "Disabled Quota (PwD)",
         "WQ": "Ward Quota (Bihar Animal Science University staff wards)",
         "MM": "Muslim Minority quota", "SM": "Sikh Minority quota", "NRI": "NRI quota"}


# The COLLEGE's management, as BCECEB itself states it: prospectus PROS_UGMAC26, the
# "Govt. Medical / Dental Colleges" seat statement and the "Private Medical / Dental
# Colleges" one. Matched on the round files' abbreviated names. Colleges the prospectus
# does not list (new 2026 colleges, BVSc/BFSc) are left to the roster rules -> often NULL.
PROSPECTUS_TYPE = [
    (r"^P\.M\.C\.? ?PATNA", "Govt"), (r"^D\.M\.C\.? ?LAHERIASARAI", "Govt"),
    (r"^J\.L\.N\.M\.C", "Govt"), (r"^N\.M\.C\. PATNA", "Govt"), (r"^S\.K\.M\.C", "Govt"),
    (r"^A\.N\.M\.M\.C", "Govt"), (r"^I\.G\.I\.M\.S", "Govt"), (r"^G\.M\.C\.,? BETTIAH", "Govt"),
    (r"^B\.M\.I\.M\.S", "Govt"), (r"^J\.K\.T\.M\.C", "Govt"), (r"^ESIC MC", "Govt"),
    (r"^G\.M\.C\.,? PURNEA", "Govt"), (r"^P\.D\.C", "Govt"),
    (r"^K\.M\.C\.? KATIHAR", "Private"), (r"^MGMMC", "Private"), (r"^N\.M\.C ?&\.?H, SASARAM", "Private"),
    (r"^LORD BUDHA KOSHI", "Private"), (r"^MADHUBANI MEDICAL", "Private"),
    (r"^NETAJI SUBHAS MEDICAL", "Private"), (r"^SHRI NARAYAN MEDICAL", "Private"),
    (r"^RDJM MEDICAL", "Private"), (r"^HIMALAYA MEDICAL", "Private"), (r"^MAHABODHI MEDICAL", "Private"),
    (r"^SHYAMLAL CHANDRASHEKHAR", "Private"), (r"^VIRAAT RAMAYAN", "Private"),
    (r"^BUDDHA HOSPITAL", "Private"), (r"^SHRINIVAS \(G\)", "Private"),
    (r"^BUDDHA INST\. OF DENTAL", "Private"), (r"^MITHILA MINORITY DENTAL", "Private"),
    (r"^SARJUG DENTAL", "Private"),
]


def prospectus_type(name: str) -> str:
    hits = {t for pat, t in PROSPECTUS_TYPE if re.search(pat, name, re.I)}
    if len(hits) > 1:
        raise SystemExit(f"{name!r} matches both govt and private prospectus entries")
    return hits.pop() if hits else ""


def _clean(s) -> str:
    return " ".join(str(s or "").split())


def parse(path: Path, rnd: str, year: int) -> list[dict]:
    out = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for r in table:
                    c = [_clean(x) for x in r]
                    if c[0] == "INSTITUTE":
                        continue
                    if len(c) != 10 or not (c[4].isdigit() and c[5].isdigit()):
                        raise SystemExit(f"{path.name}: unexpected row {c}")
                    course = c[1]
                    if course not in PROGRAM:
                        raise SystemExit(f"{path.name}: unknown course {course!r}")
                    cat = LONG_CODE.get(c[3], c[3])
                    if cat not in LABEL:
                        raise SystemExit(f"{path.name}: unknown category {cat!r}")
                    if c[2] not in ("General", "Female"):
                        raise SystemExit(f"{path.name}: unknown seat type {c[2]!r}")
                    out.append(dict(
                        # names that wrap in the PDF come back with stray spaces around
                        # hyphens ("GAYA- DOBHI", "SARAN - 841311"); same college otherwise
                        track="Bihar", college_state="Bihar",
                        institute=re.sub(r"\s*-\s*", "-", c[0]),
                        program=PROGRAM[course], category_raw=cat, category_label=LABEL[cat],
                        # Self-financed seats are a separate fee pool at the same college; the
                        # board marks them in the course (B.F.Sc.) or the institute (B.V.C.)
                        seat_type=("Self Finance" if "self finance" in (course + c[0]).lower()
                                   else "State Quota"),
                        seat_gender="Female-only" if c[2] == "Female" else "Gender-Neutral",
                        closing_rank=int(c[5]), opening_rank=int(c[4]),
                        rank_space="NEET AIR", round=rnd, exam_year=year,
                        source=SOURCE[year],
                        college_type_source=prospectus_type(c[0])))
    return out


def main() -> None:
    for year, files in FILES.items():
        by_round = []
        for rnd, path in files.items():
            rows = parse(path, rnd, year)
            print(f"  {year} {rnd:6} {path.name}: {len(rows)} rows")
            by_round.extend(rows)
        write(by_round, EXTRACTED / f"bihar_{year}_by_round.csv")
        closing = close_over_rounds(by_round, REGULAR[year], "R1+R2+R3 (max)", SOURCE[year])
        assert_unique(closing)
        write(closing, EXTRACTED / f"bihar_{year}_closing.csv")


if __name__ == "__main__":
    main()
