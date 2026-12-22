#!/usr/bin/env python3
"""
Delhi — GGSIPU (Guru Gobind Singh Indraprastha University) NEET-UG counselling cut-off reports.

WHAT GGSIPU RUNS
  GGSIPU counsels Delhi's state-quota seats in its affiliated NEET programmes:
    MBBS (code 103)        Army College of Medical Sciences (ACMS), Dr. BSA Medical College,
                           NDMC Medical College
    BSc (H) Nursing (115)  ~10 nursing colleges, unmarried female candidates only
    BAMS (153)             Ch. Brahm Prakash Ayurved Charak Sansthan
    BHMS (154)             Dr. B.R. Sur Homeopathic Medical College
  This is a separate pool from the Delhi University quota (MAMC/LHMC/UCMS/VMMC), which MCC
  counsels and which reaches the fact table through the AIQ file (seat_type 'Delhi
  University Quota'). Both are Delhi's own domicile doors, so both sit in track 'Delhi'.

WHAT THE REPORT GIVES
  One PDF per programme per round: min and max rank per college x category code. The rank
  is the NEET-UG All India Rank — verified: the 2026 MBBS R1 allotment list's
  "NEET UG 2026 Rank" column contains the report's min/max values (186, 4096, 5086, 29882).

CATEGORY CODES — six letters, three 2-letter parts, read from the legend printed on each
report and the reservation chapter of the 2026-27 UG brochure (ch06):
    caste   OP=General  BC=OBC  EW=EWS  SC  ST  NO=no caste category
    sub     NO=none  DF=Defence  PH=PwD  IA=Indian Army wards  CH=Christian minority
    region  HS=Delhi Region (85%)  OS=Outside Delhi Region (15%)  AI=All India
  Defence seats are filled by PRIORITY (I..IX) before rank, so the report prints the priority
  next to the rank ("430281(iii)") and a defence pool's "max" can be smaller than its "min".
  The priority is dropped here; treat defence closing ranks as indicative, not as a bar.

ROUNDS AND CLOSING RANK
  A report is NOT the season-to-date picture. It covers the candidates allotted at that
  round (a candidate who re-enters and is re-allotted reappears; one who left does not) —
  e.g. 2025 BSA Delhi-General is 54-1,675 in R1 but 2,557-5,795 in R3, and the scanned 2025
  Extended R2 report lists only that round's fresh allotments. So no single report is the
  season's closing.
  closing_rank = max over the REGULAR rounds (R1, R2, Extended R2, R3) of the printed max.
  Stray, extended-stray and special-stray rounds are excluded (leftover seats).

  2025 MBBS Extended Round 02 was published as a scanned image only. Its 22 rows are
  transcribed below (EXT_R2_2025) and every value (44/44) was verified to occur, in the same
  college x quota x category bucket, in the official text allotment list for that round
  (ipu.ac.in/Pubinfo2025/nt011025700 (7).pdf). Names/app numbers from that list are not kept.

Outputs (gitignored, staged to GCS extracted/):
  extracted/delhi_ipu_<year>_by_round.csv  one row per round x college x category
  extracted/delhi_ipu_<year>_closing.csv   one row per college x category (max over rounds)

Run with -I:  python -I neet/scrape/scripts/11_parse_delhi_ipu.py
"""
from __future__ import annotations

import csv
import re
from collections import defaultdict
from pathlib import Path

import pdfplumber

NEET = Path(__file__).resolve().parents[2]
RAW = NEET / "raw" / "delhi_ipu"
OUT = NEET / "extracted"

# Where each raw PDF came from (all on https://ipu.ac.in; listed on adm2026/adm2026seat.php,
# adm2026/adm2026notices.php and admission2025seat_status.php). GCS copy:
# gs://avantifellows-external-data/neet/raw/delhi_ipu/<year>/<file>.
SOURCE_URLS = {
    (2025, "mbbs_r1"): ("https://ipu.ac.in/Pubinfo2025/nt140825518 (7).pdf", "Cutoff Report of MBBS 2025 [CODE-103] Round- 1"),
    (2025, "mbbs_r2"): ("https://ipu.ac.in/Pubinfo2025/nt2509256p.pdf", "MBBS Cut Off Report, CODE-103, 24.09.2025"),
    (2025, "mbbs_ext_r2"): ("https://ipu.ac.in/Pubinfo2025/nt300925600 (6).pdf", "MBBS (Code-103), Cut Off in allotment in Extended Round 02"),
    (2025, "mbbs_r3"): ("https://ipu.ac.in/Pubinfo2025/nt291025645 (9).pdf", "MBBS (Code-103), Cut Off in allotment in Round 03"),
    (2025, "bams_r1a"): ("https://ipu.ac.in/Pubinfo2025/nt180925800 (2).pdf", "Cut Off Report BAMS 2025 [CODE-153] Round- 1 (18.09)"),
    (2025, "bams_r1b"): ("https://ipu.ac.in/Pubinfo2025/nt190925500 (7).pdf", "Cut Off Report BAMS 2025 [CODE-153] Round- 1 (19.09)"),
    (2025, "bams_r2"): ("https://ipu.ac.in/Pubinfo2025/nt1410251150 (3).pdf", "BAMS (Code-153), Cut Off in allotment in Round 02"),
    (2025, "bams_r3"): ("https://ipu.ac.in/Pubinfo2025/nt291025645 (7).pdf", "BAMS (Code-153), Cut Off in allotment in Round 03"),
    (2025, "bhms_r1a"): ("https://ipu.ac.in/Pubinfo2025/nt180925800 (3).pdf", "Cut Off Report BHMS 2025 [CODE-154] Round- 1 (18.09)"),
    (2025, "bhms_r1b"): ("https://ipu.ac.in/Pubinfo2025/nt190925500 (8).pdf", "Cut Off Report BHMS 2025 [CODE-154] Round- 1 (19.09)"),
    (2025, "bhms_r2"): ("https://ipu.ac.in/Pubinfo2025/nt1410251150 (4).pdf", "BHMS (Code-154), Cut Off in allotment in Round 02"),
    (2025, "bhms_r3"): ("https://ipu.ac.in/Pubinfo2025/nt291025645 (8).pdf", "BHMS (Code-154), Cut Off in allotment in Round 03"),
    (2025, "bscn_r1"): ("https://ipu.ac.in/Pubinfo2025/ntbsc1808251222.pdf", "B.Sc (Hons) Nursing NEET UG 2025 Round 01 Cut Off dated 14.08.2025"),
    (2025, "bscn_r2"): ("https://ipu.ac.in/Pubinfo2025/ntBSCncut26092511a.pdf", "ROUND 2 Cutoff Report B.Sc Hons Nursing 2025 (CODE-115) dated 23.09.2025"),
    (2025, "bscn_r3"): ("https://ipu.ac.in/Pubinfo2025/nt301025421 (2).pdf", "Cutoff Report B.Sc Hons Nursing 2025 [CODE-115] Round- 3 dated 28.10.2025"),
    (2026, "mbbs_r1"): ("https://ipu.ac.in/Pubinfo2026/nt270820260455.pdf", "MBBS (CODE-103) CUTOFF ROUND 01"),
    (2026, "mbbs_r2"): ("https://ipu.ac.in/Pubinfo2026/nt150920260532.pdf", "MBBS (CODE-103) CUTOFF ROUND 02 dated 15.09.2026"),
    (2026, "mbbs_r3"): ("https://ipu.ac.in/Pubinfo2026/nt081026215 (4).pdf", "Cutoff Report of MBBS 2026 [CODE-103] Round- 3"),
    (2026, "bscn_r2"): ("https://ipu.ac.in/Pubinfo2026/nt150920260533.pdf", "B.Sc (H) Nursing (CODE-115) CUTOFF ROUND 02 dated 15.09.2026"),
    (2026, "bscn_r3"): ("https://ipu.ac.in/Pubinfo2026/nt081026215 (3).pdf", "Cutoff Report B.Sc Hons Nursing 2026 [CODE-115] Round- 3"),
    (2026, "bhms_r1"): ("https://ipu.ac.in/Pubinfo2026/nt250920260311.pdf", "BHMS (CODE-154) CUTOFF ROUND 01"),
    (2026, "bhms_r3"): ("https://ipu.ac.in/Pubinfo2027/nt0211261635.pdf", "Cutoff Report BHMS 2026 (CODE-154) ROUND-03"),
    (2026, "bams_r2"): ("https://ipu.ac.in/Pubinfo2027/nt0211261631.pdf", "Cutoff Report BAMS 2026 (CODE-153) ROUND-02"),
}

# (year, file, program, round label, round order, regular?)
FILES = [
    (2025, "mbbs_r1__nt140825518_-7-.pdf", "MBBS", "Round 1", 1, True),
    (2025, "mbbs_r2__nt2509256p.pdf", "MBBS", "Round 2", 2, True),
    (2025, "mbbs_ext_r2__nt300925600_-6-.pdf", "MBBS", "Extended Round 2", 3, True),  # scan -> EXT_R2_2025
    (2025, "mbbs_r3__nt291025645_-9-.pdf", "MBBS", "Round 3", 4, True),
    # bams/bhms r1b are byte-identical re-uploads of r1a; parsed once
    (2025, "bams_r1a__nt180925800_-2-.pdf", "BAMS", "Round 1", 1, True),
    (2025, "bams_r2__nt1410251150_-3-.pdf", "BAMS", "Round 2", 2, True),
    (2025, "bams_r3__nt291025645_-7-.pdf", "BAMS", "Round 3", 4, True),
    (2025, "bhms_r1a__nt180925800_-3-.pdf", "BHMS", "Round 1", 1, True),
    (2025, "bhms_r2__nt1410251150_-4-.pdf", "BHMS", "Round 2", 2, True),
    (2025, "bhms_r3__nt291025645_-8-.pdf", "BHMS", "Round 3", 4, True),
    (2025, "bscn_r1__ntbsc1808251222.pdf", "BSc Nursing", "Round 1", 1, True),
    (2025, "bscn_r2__ntBSCncut26092511a.pdf", "BSc Nursing", "Round 2", 2, True),
    (2025, "bscn_r3__nt301025421_-2-.pdf", "BSc Nursing", "Round 3", 4, True),
    (2026, "mbbs_r1__nt270820260455.pdf", "MBBS", "Round 1", 1, True),
    (2026, "mbbs_r2__nt150920260532.pdf", "MBBS", "Round 2", 2, True),
    (2026, "mbbs_r3__nt081026215_-4-.pdf", "MBBS", "Round 3", 4, True),
    # 2026 reports NOT published on ipu.ac.in (checked every page of adm2026notices/seat):
    #   BSc Nursing R1, BHMS R2, BAMS R1 and R3. The closing for those programmes is over
    #   the rounds that exist, and `round` says which.
    (2026, "bscn_r2__nt150920260533.pdf", "BSc Nursing", "Round 2", 2, True),
    (2026, "bscn_r3__nt081026215_-3-.pdf", "BSc Nursing", "Round 3", 4, True),
    (2026, "bhms_r1__nt250920260311.pdf", "BHMS", "Round 1", 1, True),
    (2026, "bhms_r3__nt0211261635.pdf", "BHMS", "Round 3", 4, True),
    (2026, "bams_r2__nt0211261631.pdf", "BAMS", "Round 2", 2, True),
]

ROUNDS_PUBLISHED = {
    (2025, "MBBS"): "R1+R2+ExtR2+R3 (max)", (2025, "BAMS"): "R1+R2+R3 (max)",
    (2025, "BHMS"): "R1+R2+R3 (max)", (2025, "BSc Nursing"): "R1+R2+R3 (max)",
    (2026, "MBBS"): "R1+R2+R3 (max)", (2026, "BSc Nursing"): "R2+R3 (max; R1 report not published)",
    (2026, "BHMS"): "R1+R3 (max; R2 report not published)",
    (2026, "BAMS"): "R2 only (R1, R3 reports not published)",
}

# 2025 MBBS Extended Round 02 — transcribed from the scanned report, every value verified
# against the round's text allotment list. (institute key, region, 4-letter cat, open, close)
EXT_R2_2025 = [
    ("ACMS", "AI", "NOIA", 27422, 28674), ("ACMS", "HS", "SCNO", 103216, 114875),
    ("ACMS", "HS", "STNO", 183877, 183877), ("ACMS", "OS", "SCNO", 140899, 140899),
    ("BSA", "HS", "BCDF", 56571, 56571), ("BSA", "HS", "BCNO", 12297, 14509),
    ("BSA", "HS", "BCPH", 954114, 954114), ("BSA", "HS", "EWNO", 9039, 9039),
    ("BSA", "HS", "OPDF", 206206, 206206), ("BSA", "HS", "OPNO", 3570, 5138),
    ("BSA", "HS", "SCDF", 339375, 339375), ("BSA", "HS", "SCNO", 67199, 76771),
    ("BSA", "HS", "SCPH", 1209581, 1209581), ("BSA", "HS", "STNO", 163074, 181381),
    ("NDMC", "HS", "BCNO", 14242, 15616), ("NDMC", "HS", "BCPH", 1075002, 1075002),
    ("NDMC", "HS", "EWNO", 10521, 10865), ("NDMC", "HS", "OPDF", 233195, 233195),
    ("NDMC", "HS", "OPNO", 4232, 5955), ("NDMC", "HS", "OPPH", 87760, 87760),
    ("NDMC", "HS", "SCNO", 63231, 78841), ("NDMC", "HS", "STNO", 171733, 182438),
]

CODE_RE = re.compile(r"^(OP|BC|EW|SC|ST|NO)(NO|DF|PH|IA|CH)(HS|OS|AI)$")
CASTE = {"OP": "General", "BC": "OBC", "EW": "EWS", "SC": "SC", "ST": "ST", "NO": ""}
SUB = {"NO": "", "DF": "Defence", "PH": "PwD", "IA": "Army", "CH": "Christian Minority"}
REGION = {"HS": ("Delhi", "GGSIPU Delhi Region"), "OS": ("Outside Delhi", "GGSIPU Outside Delhi Region"),
          "AI": ("All India", "GGSIPU All India")}
VAL_RE = re.compile(r"Min\s*Rank\s*-\s*(\d+)(.*?)Max\s*Rank\s*-\s*(\d+)(.*)$", re.S)


def label(code: str) -> str:
    c, s, r = CODE_RE.match(code).groups()
    parts = [REGION[r][0], CASTE[c], SUB[s]]
    return " ".join(p for p in parts if p)


def clean_inst(s: str) -> str:
    s = " ".join(str(s).replace("â€“", "–").split())
    return s


def canon_inst(s: str) -> str:
    """One stable name per college across rounds/years (reports wrap and truncate differently)."""
    u = s.upper()
    if "ARMY COLLEGE OF MEDICAL" in u:
        return "Army College of Medical Science, Delhi Cantt, New Delhi"
    if "BSA HOSPITAL" in u:
        return "Dr. BSA Hospital, Medical College, Sector 6, Rohini, Delhi"
    if "NDMC MEDICAL COLLEGE" in u:
        return "NDMC Medical College at Hindu Rao Hospital, Malka Ganj, Delhi"
    # 2025 R1 calls it "Panna Dai School of Nursing", R2/R3 "...College of Nursing" — same
    # college, same address (Deen Dayal Upadhyay Hospital, Hari Nagar)
    if "PANNA DAI" in u:
        return "Panna Dai College of Nursing"
    # nursing/AYUSH: name up to the first comma is distinctive
    return s.split(",")[0].strip()


def parse_pdf(path: Path) -> list[dict]:
    out = []
    with pdfplumber.open(path) as pdf:
        assert len(pdf.pages) == 1, path
        table = pdf.pages[0].extract_tables()[0]
    hdr_i = next(i for i, r in enumerate(table) if any(CODE_RE.match(str(c or "").strip()) for c in r))
    hdr = [str(c or "").strip() for c in table[hdr_i]]
    for r in table[hdr_i + 1:]:
        if not str(r[0] or "").strip().isdigit():
            continue
        inst = clean_inst(r[1])
        for code, cell in zip(hdr, r):
            if not CODE_RE.match(code):
                continue
            txt = " ".join(str(cell or "").split())
            if not txt:
                continue
            m = VAL_RE.search(txt)
            if not m:
                raise ValueError(f"{path.name}: unparsed cell {code}={txt!r}")
            out.append(dict(institute=inst, code=code, opening=int(m.group(1)),
                            closing=int(m.group(3)),
                            priority=(m.group(2) + "|" + m.group(4)).strip("| ")))
    return out


COLS = ["track", "college_state", "institute", "program", "category_raw", "category_label",
        "seat_type", "seat_gender", "closing_rank", "rank_space", "round", "exam_year", "source",
        "college_type_source", "opening_rank"]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    by_year: dict[int, list[dict]] = defaultdict(list)
    ext_names = {"ACMS": "Army College of Medical Science, Delhi Cantt, New Delhi",
                 "BSA": "Dr. BSA Hospital, Medical College, Sector 6, Rohini, Delhi",
                 "NDMC": "NDMC Medical College at Hindu Rao Hospital, Malka Ganj, Delhi"}
    for year, fname, prog, rnd, order, regular in FILES:
        if fname.startswith("mbbs_ext_r2"):
            recs = [dict(institute=ext_names[k], code=c + reg, opening=o, closing=cl, priority="")
                    for k, reg, c, o, cl in EXT_R2_2025]
        else:
            recs = parse_pdf(RAW / str(year) / fname)
        for x in recs:
            code = x["code"]
            region = CODE_RE.match(code).group(3)
            inst = canon_inst(x["institute"])
            by_year[year].append({
                "track": "Delhi", "college_state": "Delhi", "institute": inst, "program": prog,
                "category_raw": code, "category_label": label(code),
                "seat_type": REGION[region][1],
                "seat_gender": "Female-only" if prog == "BSc Nursing" else "Gender-Neutral",
                "closing_rank": x["closing"], "rank_space": "NEET AIR", "round": rnd,
                "exam_year": year, "source": f"delhi_ipu_{year}_cutoff_report",
                "college_type_source": "Private (minority)" if "(Minority Institute)" in x["institute"] else "",
                "opening_rank": x["opening"], "_order": order, "_regular": regular,
                "_raw_inst": x["institute"],
            })

    for year, rows in sorted(by_year.items()):
        # by-round long file
        p = OUT / f"delhi_ipu_{year}_by_round.csv"
        with open(p, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLS, extrasaction="ignore")
            w.writeheader()
            for r in sorted(rows, key=lambda r: (r["program"], r["institute"], r["category_raw"], r["_order"])):
                w.writerow(r)
        # one row per bucket: max over regular rounds
        best: dict[tuple, dict] = {}
        opening: dict[tuple, int] = {}
        for r in rows:
            if not r["_regular"]:
                continue
            k = (r["institute"], r["program"], r["category_raw"], r["seat_type"])
            opening[k] = min(opening.get(k, 10**9), r["opening_rank"])
            if k not in best or r["closing_rank"] > best[k]["closing_rank"]:
                best[k] = r
        p2 = OUT / f"delhi_ipu_{year}_closing.csv"
        with open(p2, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLS, extrasaction="ignore")
            w.writeheader()
            for k in sorted(best):
                r = dict(best[k])
                r["opening_rank"] = opening[k]
                # one label per programme-year, like every other track (the round that
                # set the max is visible in the by-round file)
                r["round"] = ROUNDS_PUBLISHED[(year, r["program"])]
                w.writerow(r)
        print(f"{year}: {len(rows)} by-round rows -> {p.name}; {len(best)} closing rows -> {p2.name}")


if __name__ == "__main__":
    main()
