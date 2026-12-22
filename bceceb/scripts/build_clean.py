#!/usr/bin/env python3
"""
Parse every loaded BCECEB OR-CR PDF (sources.PDFS) into
clean/bceceb_fact_cutoffs.parquet.

Each PDF row prints its ranks in ONE of two column pairs:
  UR OPENING / UR CLOSING   — the common merit list (UR and E-UR rows);
  CAT OPENING / CAT CLOSING — the row's category list (SC, BC, DQ, ...).
They are different scales: a category rank counts only that category's
candidates. `rank_list` says which pair a row came from ('common' /
'category'); `rank_basis` says whose merit list it is (UGEAC, BCECE PCM,
BCECE PCB ...). Ranks are never converted.

Categories (UGEAC-2026 prospectus §4, seat matrix Schedule-I; BCECE-2026
prospectus §5): UR, SC, ST, EBC, BC, RCG (reserved-category girls), EWS —
vertical, Bihar permanent residents only for all but UR; DQ (disabled, 5%)
and SMQ (service men's quota); an 'E-' prefix (E-UR, E-SC, ...) is the 5%
supernumerary tuition-fee-waiver seat for economically backward students
(family income below Rs 8 lakh), split by category -> tfw = TRUE.
Seat type 'Female' is the one-third horizontal reservation for women
resident in Bihar; files without a seat-type column give NULL.

Checks (the build stops on any):
  * parse_pdf: one table per page, header as expected, every text run in
    a cell, page numbers 1..n, nothing else on the page but the title;
  * the title names the counselling, the year and the round;
  * seat type in {General, Female}; category in the known set;
  * exactly one rank pair filled, both numbers, opening <= closing; the
    common pair exactly on UR / E-UR rows (bar COMMON_ON_CATEGORY_ROWS);
  * institute and course non-empty;
  * unique cell key (source_file, institute_raw, course_raw, seat_type,
    category_raw), bar the KNOWN_DUPLICATES printed twice in the source;
  * every institute in codemaps/institutes.csv, every BCECE-JOINT course in
    JOINT_LIST.

Usage:
  python3 scripts/build_clean.py            # build + write parquet
  python3 scripts/build_clean.py --dry-run  # build + report only
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_pdf import parse
from sources import CODEMAPS, PDFS, RANK_BASIS, TABLES

CATEGORIES = {"UR", "SC", "ST", "EBC", "BC", "RCG", "EWS", "DQ", "SMQ"}
COMMON = {"UR"}  # categories whose ranks sit in the UR (common-list) columns

# Printed the other way, as found (file, category) -> number of rows. UGEAC
# 2025 round 1 prints every RCG row and one EWS row (Supaul ECE) in the UR
# columns — common-list ranks (e.g. BCE Bhagalpur CSE RCG 298-362, where
# the round-2 file prints RCG category ranks 37-68). Kept as printed, with
# rank_list = 'common'. A change in these counts stops the build.
# UGEAC-2026 round 1 prints four cells twice with different ranks (GEC Jamui
# CSE (Data Science) Female BC and EWS, GEC Madhubani CSE (IoT) Female EWS,
# SIT Sitamarhi Civil Female BC) — 8 rows. Both kept, printed_twice = TRUE.
KNOWN_DUPLICATES = {"UGEAC26_OCR_R1.pdf": 8}
COMMON_ON_CATEGORY_ROWS = {("UGEAC2025_FCOFF.pdf", "RCG"): 66, ("UGEAC2025_FCOFF.pdf", "EWS"): 1}

# BCECE-JOINT: which merit list fills each course (BCECE-2026 prospectus
# §4.3.2 and the seat matrix BC_JT26_SM: "50% joint merit seats (PCMB)" for
# agriculture / horticulture / forestry, "PCMB Group" for B.Pharm, "PCB
# Group" for nursing, physiotherapy, paramedical degrees, biotech, poultry).
JOINT = "BCECE joint PCM/PCB merit rank"
PCB = "BCECE PCB group rank"
JOINT_LIST = {
    "Agri Sc.": JOINT,
    "B.SC (Horticulture)": JOINT,
    "Forestry & Environmental Sciences": JOINT,
    "B.Pharma": JOINT,
    "Bio-Tech": PCB,
    "B.SC IN POULTRY PRODUCTION": PCB,
    "B.Sc. Nursing": PCB,
    "B.Ph.T.": PCB,
    "B.Th.O.": PCB,
    "B.M. LAB TECH": PCB,
    "B. O.T. TECH.": PCB,
    "B.R.I.TECH.": PCB,
    "B. OPTOMETRY": PCB,
}

# Course names the PDF cuts short -> the full name other files print.
COURSE_FIXES = {
    "COMPUTER SCIENCE & ENGG (INTERNET OF THINGS & CYBER SECURITY INCLUDING BLOCK CHAIN ARTIFICAL":
        "COMPUTER SCIENCE & ENGG (INTERNET OF THINGS & CYBER SECURITY INCLUDING BLOCK CHAIN ARTIFICAL INTELLIGENCE TECHNOLOGY)",
}

TITLE_WORDS = {
    "UGEAC": "UGEAC", "BCECE-PCM": "ENGINEERING", "BCECE-JOINT": "JOINT",
    "BCECE-AGRI": "AGRICULTURE",
}
ROUND_WORDS = {1: "FIRST", 2: "SECOND", 3: "MOP-UP"}


def _num(s: str):
    if s == "":
        return None
    if not re.fullmatch(r"\d+", s):
        raise ValueError(f"rank {s!r} is not a whole number")
    return int(s)


def check_cumulative(df: pd.DataFrame) -> None:
    """Every 'Rounds 1+2 (combined)' file must contain each round-1 cell with
    opening <= and closing >= round 1's (same rank_list). Stops otherwise."""
    from sources import R2
    k = ["institute_raw", "course", "seat_type", "category_raw", "rank_list"]
    d = df[~df.printed_twice].assign(seat_type=df.seat_type.fillna("-"))
    for (c, y), g in d.groupby(["counselling", "year"]):
        r1, r2 = g[g.round_no == 1], g[(g.round_no == 2) & (g["round"] == R2)]
        if r1.empty or r2.empty:
            continue
        j = r1.merge(r2, on=k, how="left", suffixes=("", "_2"))
        # a category cell printed on the common list in round 1 has no partner
        j = j[~((j.rank_list == "common") & ~j.category_raw.str.endswith("UR"))]
        bad = j[j.opening_rank_2.isna() | (j.opening_rank_2 > j.opening_rank) | (j.closing_rank_2 < j.closing_rank)]
        if len(bad):
            print(bad[k + ["opening_rank", "closing_rank", "opening_rank_2", "closing_rank_2"]].head(10).to_string())
            raise SystemExit(f"{c} {y}: {len(bad)} round-1 cells not covered by the combined file")
        print(f"  {c} {y}: combined file covers all {len(j)} round-1 cells")


def build() -> pd.DataFrame:
    inst = pd.read_csv(CODEMAPS / "institutes.csv", dtype=str, keep_default_na=False)
    inst_map = {r.institute_raw: r for r in inst.itertuples()}
    out, problems, seen_flip = [], [], {}
    for f in [p for p in PDFS if p.loaded]:
        parsed = parse(f.path)
        t = parsed.title.upper()
        if not (TITLE_WORDS[f.counselling] in t and str(f.year) in t and ROUND_WORDS[f.round_no] in t):
            problems.append(f"{f.name}: title {parsed.title!r} doesn't say {f.counselling} {f.year} {f.round}")
        for r in parsed.rows:
            where = f"{f.name} p{r['page']} {r['institute']!r} {r['course']!r} {r.get('seat_type')} {r['category']}"
            try:
                cat_raw = r["category"]
                tfw = cat_raw.startswith("E-")
                cat = cat_raw[2:] if tfw else cat_raw
                if cat not in CATEGORIES:
                    raise ValueError(f"unknown category {cat_raw!r}")
                seat = r.get("seat_type")
                if seat is not None and seat not in ("General", "Female"):
                    raise ValueError(f"unknown seat type {seat!r}")
                ur = (_num(r["ur_open"]), _num(r["ur_close"]))
                ct = (_num(r["cat_open"]), _num(r["cat_close"]))
                filled = [p for p in (ur, ct) if p != (None, None)]
                if len(filled) != 1 or None in filled[0]:
                    raise ValueError(f"rank cells UR {ur} CAT {ct}")
                if not r["institute"] or not r["course"]:
                    raise ValueError("empty institute or course")
                common = ur != (None, None)
                if common != (cat in COMMON):
                    if (f.name, cat_raw) in COMMON_ON_CATEGORY_ROWS:
                        seen_flip[(f.name, cat_raw)] = seen_flip.get((f.name, cat_raw), 0) + 1
                    else:
                        raise ValueError(f"{cat_raw} ranks in the {'UR' if common else 'CAT'} columns")
                lo, hi = filled[0]
                if lo > hi:
                    raise ValueError(f"opening {lo} > closing {hi}")
                if f.counselling == "BCECE-JOINT":
                    if r["course"] not in JOINT_LIST:
                        raise ValueError(f"course {r['course']!r} not in JOINT_LIST")
                    basis = JOINT_LIST[r["course"]]
                else:
                    basis = RANK_BASIS[f.counselling]
                m = inst_map.get(r["institute"])
                if m is None:
                    raise ValueError(f"institute {r['institute']!r} not in codemaps/institutes.csv")
            except ValueError as e:
                problems.append(f"{where}: {e}")
                continue
            out.append(dict(
                year=f.year, counselling=f.counselling, round_no=f.round_no, round=f.round,
                round_title=parsed.title, source_file=f.name, page=r["page"],
                institute_raw=r["institute"], institute=m.institute, district=m.district or None,
                aishe_code=m.aishe_code or None,
                course_raw=r["course"], course=COURSE_FIXES.get(r["course"], r["course"]), seat_type=seat, category_raw=cat_raw, category=cat, tfw=tfw,
                rank_list="common" if common else "category", rank_basis=basis,
                opening_rank=lo, closing_rank=hi,
            ))
        print(f"  {f.name:28s} {parsed.pages:3d} pages {len(parsed.rows):5d} rows  {parsed.title}")
    if seen_flip != COMMON_ON_CATEGORY_ROWS:
        problems.append(f"common-list ranks on category rows: {seen_flip}, expected {COMMON_ON_CATEGORY_ROWS}")
    if problems:
        print(f"\n{len(problems)} problems:")
        for p in problems[:60]:
            print("  ", p)
        raise SystemExit(1)
    df = pd.DataFrame(out)
    df.insert(df.columns.get_loc("page") + 1, "row_no", df.groupby("source_file").cumcount() + 1)
    key = ["source_file", "institute_raw", "course_raw", "seat_type", "category_raw"]
    dup = df.duplicated(key, keep=False)
    got = df[dup].groupby("source_file").size().to_dict()
    if got != KNOWN_DUPLICATES:
        print(df[dup][key + ["page", "opening_rank", "closing_rank"]].to_string())
        raise SystemExit(f"rows sharing a cell key: {got}, expected {KNOWN_DUPLICATES}")
    df["printed_twice"] = dup
    assert not df.duplicated(["source_file", "row_no"]).any()
    check_cumulative(df)
    for c in ("opening_rank", "closing_rank"):
        df[c] = df[c].astype("int64")
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    df = build()
    print(f"\n{len(df):,} rows")
    print(df.groupby(["counselling", "year", "round"]).size().to_string())
    if args.dry_run:
        return
    t = TABLES[0]
    t.local_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(t.local_path, index=False)
    print(f"✓ wrote {t.local_path}")


if __name__ == "__main__":
    main()
