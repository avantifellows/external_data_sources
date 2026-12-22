#!/usr/bin/env python3
"""
State tracks rebuilt from each board's own round files (Dec 2026), 2025 and 2026.

  Bihar        BCECEB UGMAC opening/closing-rank PDFs       NEET AIR
  Madhya Pr.   DME MP allotment opening/closing PDFs        NEET AIR
  Jharkhand    JCECEB reference cut-off (2025) and          JCECEB state merit rank (CML)
               allotment lists (2026)
  Delhi        GGSIPU cut-off reports (IPU quota)           NEET AIR
  Rajasthan    2026 allotment lists (cumulative; R3)         NEET AIR
  Haryana      2026 allotment lists (R1-R3, max)             NEET AIR
  (Uttarakhand 2026: saved and parsed, not loaded — see EXTRACTS)

Each parser in neet/scrape/scripts/1x_*.py writes extracted/<state>_<year>_closing.csv
(one row per college x programme x category x seat pool, closing = max over the
REGULAR rounds; stray/special-stray left out). This module only maps those rows onto
the fact-table columns:

  category / sub_pool  through the same map_category() as the NEETUG.json rows, with
                       the new boards' codes added to its SUBGROUPS (Bihar, MP NRI) or,
                       for GGSIPU's composite codes, decoded here.
  college_type         'R0-source-stated' where the board prints the COLLEGE's type
                       on every row (DME MP: INST_TYPE GOVT / Private); otherwise the
                       roster rungs R1-R3 in build_fact_parquet.college_type(); else NULL.

RANK SPACE IS PER ROW. Jharkhand's closing_rank is JCECEB's state merit (CML) rank,
NOT a NEET All-India rank, and is never converted. Always filter rank_space before
comparing ranks across tracks.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXTR = HERE.parent / "extracted"

# (extract file stem, track). A missing file is an error unless marked optional:
# Haryana / Uttarakhand 2026 load only if their parser produced a clean extract.
EXTRACTS = [
    ("bihar_2025", "Bihar", False), ("bihar_2026", "Bihar", False),
    ("mp_2025", "Madhya Pradesh", False), ("mp_2026", "Madhya Pradesh", False),
    ("jharkhand_2025", "Jharkhand", False), ("jharkhand_2026", "Jharkhand", False),
    ("delhi_ipu_2025", "Delhi", False), ("delhi_ipu_2026", "Delhi", False),
    ("rajasthan_2026", "Rajasthan", False),
    ("haryana_2026", "Haryana", False),
    # Uttarakhand 2026 parses (matrix/parsers/parse_uttarakhand_2026.py) but is NOT loaded:
    # HNBUMU posted no 2026 seat matrix, so completeness cannot be checked; the broadsheet
    # has no course column (BDS inferred from the college name); and R2/R3 print the same
    # All-India-Open pool under two labels ('UR' and 'UR(OPEN)'). Raw files are saved.
]

# NEETUG.json sources these extracts REPLACE (same track, same year, better source).
SUPERSEDED = {
    "bihar_2025_r3_cutoffs",   # R3 file only, govt MBBS only, Female folded into General
    "mp_2025_cutoffs",         # Round-1 allotment list only
}

# GGSIPU codes = caste(2) + sub-category(2) + region(2), e.g. OPNOHS = Open, no
# sub-category, Home State (Delhi). Legend printed on every cut-off report and in the
# admission brochure's reservation chapter.
IPU_CASTE = {"OP": "Gen", "EW": "Gen-EWS", "BC": "OBC", "SC": "SC", "ST": "ST"}
IPU_SUB = {"NO": "", "DF": "defence", "PH": "pwd"}
IPU_REGION = {"HS": "", "OS": "outside-delhi", "AI": ""}
IPU_SPECIAL = {"NOIAAI": (None, "army"), "NOCHAI": (None, "christian-minority")}


def map_ipu(code: str) -> tuple[str | None, str]:
    if code in IPU_SPECIAL:
        return IPU_SPECIAL[code]
    caste, sub, region = code[:2], code[2:4], code[4:6]
    if caste not in IPU_CASTE or sub not in IPU_SUB or region not in IPU_REGION:
        raise SystemExit(f"unknown GGSIPU category code {code!r}")
    pools = [p for p in (IPU_REGION[region], IPU_SUB[sub]) if p]
    return IPU_CASTE[caste], ", ".join(pools)


# 2026 allotment-list codes: BASE plus an optional horizontal flag in brackets,
# e.g. Rajasthan 'OBG (EXS)', Haryana 'BCA (PWBD)'. Labels from each board's codes
# (Rajasthan: vertical + B general seat / G girls' seat, carried in seat_gender).
RJ_VERT = {"UR": ("Gen", ""), "EB": ("Gen-EWS", ""), "OB": ("OBC", ""), "MB": ("OBC", "mbc"),
           "SC": ("SC", ""), "ST": ("ST", ""), "SA": ("ST", "scheduled-area")}
HR_BASE = {"OPEN_CAT": ("Gen", ""), "EWS": ("Gen-EWS", ""), "BCA": ("OBC", ""), "BCB": ("OBC", ""),
           "OSC": ("SC", ""), "SC_DEPRIVED": ("SC", ""),
           "MGT": (None, "management"), "MINORITY": (None, "minority"), "NRI": (None, "nri")}
FLAG = {"PWBD": "pwd", "EXS": "ex-serviceman", "WPP": "wpp", "ESM_FF": "esm-ff"}
BRACKET = re.compile(r"^(\S+?)(?: \((\w+)\))?$")


def map_flagged(stem: str, code: str, seat_type: str) -> tuple[str | None, str]:
    m = BRACKET.match(code)
    if not m or (m.group(2) and m.group(2) not in FLAG):
        raise SystemExit(f"{stem}: unparsed category code {code!r}")
    base, flag = m.group(1), m.group(2)
    if stem.startswith("rajasthan"):
        if len(base) != 3 or base[:2] not in RJ_VERT or base[2] not in "BG":
            raise SystemExit(f"{stem}: unknown Rajasthan code {code!r}")
        canon, sub = RJ_VERT[base[:2]]
    else:
        if base not in HR_BASE:
            raise SystemExit(f"{stem}: unknown Haryana code {code!r}")
        canon, sub = HR_BASE[base]
    pools = [p for p in (sub, FLAG.get(flag or ""), "nri" if seat_type.upper().startswith("NRI") and sub != "nri" else "") if p]
    return canon, ", ".join(pools)


def _type_from_source(v: str) -> str | None:
    v = (v or "").strip().lower()
    if not v:
        return None
    if v.startswith("govt") or v.startswith("government"):
        return "Govt"
    if v.startswith("private"):
        return "Private"
    raise SystemExit(f"unexpected college_type_source {v!r}")


def state_round_rows(map_category, college_type) -> list[dict]:
    out = []
    for stem, track, optional in EXTRACTS:
        path = EXTR / f"{stem}_closing.csv"
        if not path.exists():
            if optional:
                print(f"  (no {path.name} — {track} {stem[-4:]} not loaded)")
                continue
            raise SystemExit(f"missing {path} — run neet/scrape/scripts/1x parsers first")
        n = 0
        for r in csv.DictReader(open(path)):
            if r["track"] != track:
                raise SystemExit(f"{path.name}: track {r['track']!r} != {track!r}")
            code = r["category_raw"]
            if stem.startswith("delhi_ipu"):
                canon, sub = map_ipu(code)
            elif stem in ("rajasthan_2026", "haryana_2026"):
                canon, sub = map_flagged(stem, code, r["seat_type"])
            else:
                canon, sub = map_category(track, r["source"], code)
                if (canon is None and not sub) and code not in ("",):
                    raise SystemExit(f"{path.name}: category {code!r} maps to nothing — "
                                     f"add it to SUBGROUPS in build_fact_parquet.py")
            st = _type_from_source(r.get("college_type_source", ""))
            if st:
                ct, rung = st, "R0-source-stated"
            else:
                ct, rung = college_type(r["institute"], r["program"], r["college_state"])
            out.append({
                "track": track,
                "college_state": r["college_state"],
                "institute": r["institute"],
                "address": "",
                "program": r["program"],
                "category": canon,
                "category_raw": code,
                # the parser's expansion of Rajasthan's WPP flag was a guess; keep the code
                "category_label": (r.get("category_label") or "").replace(
                    "war widow / personnel", "WPP quota"),
                "sub_pool": sub,
                "seat_type": r["seat_type"],
                "college_type": ct,
                "college_type_method": rung,
                "seat_gender": r["seat_gender"],
                "closing_rank": int(r["closing_rank"]),
                "rank_space": r["rank_space"],
                "round": r["round"],
                "exam_year": int(r["exam_year"]),
                "source": r["source"],
            })
            n += 1
        print(f"  +{n:4} rows  {stem}")
    return out
