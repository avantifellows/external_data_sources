#!/usr/bin/env python3
"""
Parse GGSIPU's B.Tech (CET code 131) cut-off report PDFs (raw/*.pdf) into
ipucet_fact_cutoffs.

One row per institute x programme x category code x round that had an
allotment, with the minimum ("opening") and maximum ("closing") JEE Main CRL
rank allotted in that round.

Two layouts:
- 'long' (2024): Round | Institute | Program | Quota | Category | Opening | Closing,
  quota HS / OS / AI and a 4-letter category (OPNO, SCDF …).
- 'wide' (2025, 2026): Sl.No | Institute | Course | one column per 6-letter code
  (OPNOHS, SCNOOS, NOKMAI …), each cell "Min Rank - X Max Rank - Y". Column
  order differs between reports; columns are read by header.

Category code = parent (OP, BC, SC, ST, EW, NO) + sub-category (NO none, DF
defence, PH PwD, JN Jain minority, SM Sikh minority, KM Kashmiri migrant,
MM Muslim minority) + region (HS Delhi, OS outside Delhi, AI all India), per
the abbreviation table printed at the end of every report.

Defence (DF) cells print a priority after the rank ("266683(P-VI)",
"258845(vi)"): kept verbatim in opening_note / closing_note. Within a DF
bucket seats go by priority before rank, so its opening rank can exceed its
closing rank.

Institute names are printed with addresses and wrap or overlap across cells
(2026 Round 1 prints two rows' names on top of each other); each is resolved
to one of the INSTITUTES below by a pattern, and an unknown name fails the
build. Programme names that spill onto the next page (2024 Round 2) are
re-joined first.

Checks: every parsed report has contiguous serial numbers (wide) / known
round number (long); every cell matches the Min/Max pattern; every category
code and institute known; ranks are integers below 1,600,000 (GGSIPU ranks
CUET-channel candidates from 1,600,001, so such a number would not be a JEE
rank); opening <= closing outside defence buckets; unique grain.

Usage:
  python3 -I scripts/build_clean.py            # parse + write parquet
  python3 -I scripts/build_clean.py --dry-run
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd
import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import CLEAN, GCS_BUCKET, GCS_PREFIX, RAW, REPORTS, TABLES

# (pattern on the printed name, institute, short name, institute_type, city, state)
SCHOOL = "GGSIPU university school"
AFFIL = "Affiliated college"
INSTITUTES = [
    (r"^University School of Information (&|and) Communication", "University School of Information, Communication & Technology (USICT), GGSIPU", "USICT", SCHOOL, "Dwarka, New Delhi", "Delhi"),
    (r"^University School of Automation", "University School of Automation & Robotics (USAR), GGSIPU East Delhi Campus", "USAR", SCHOOL, "Surajmal Vihar, Delhi", "Delhi"),
    (r"^University School of Chemical Technology", "University School of Chemical Technology (USCT), GGSIPU", "USCT", SCHOOL, "Dwarka, New Delhi", "Delhi"),
    (r"^University School of Basic and Applied Sciences", "University School of Basic & Applied Sciences (USBAS), GGSIPU", "USBAS", SCHOOL, "Dwarka, New Delhi", "Delhi"),
    (r"^Bhagwan Parshuram Institute", "Bhagwan Parshuram Institute of Technology", "BPIT", AFFIL, "Rohini, Delhi", "Delhi"),
    (r"^Bharati Vidyapeeth", "Bharati Vidyapeeth's College of Engineering", "BVCOE", AFFIL, "Paschim Vihar, New Delhi", "Delhi"),
    (r"^(Delhi Institute of Sciences|Technology \(formerly Delhi Institute of Rural)", "Delhi Institute of Sciences & Technology (formerly Delhi Institute of Rural Development)", "DIST", AFFIL, "Nangli Poona, Delhi", "Delhi"),
    (r"^Delhi Technical Campus", "Delhi Technical Campus", "DTC", AFFIL, "Greater Noida", "Uttar Pradesh"),
    (r"^Dr\. Akhilesh Das Gupta", "Dr. Akhilesh Das Gupta Institute of Professional Studies (formerly ADGITM)", "ADGIPS", AFFIL, "Shastri Park, New Delhi", "Delhi"),
    (r"^Echelon Institute", "Echelon Institute of Technology", "EIT", AFFIL, "Faridabad", "Haryana"),
    (r"^Fairfield Institute", "Fairfield Institute of Management & Technology", "FIMT", AFFIL, "Kapashera, New Delhi", "Delhi"),
    (r"^Greater Noida Institute of Technology", "Greater Noida Institute of Technology", "GNIOT", AFFIL, "Greater Noida", "Uttar Pradesh"),
    (r"^Guru Teg Bahadur Institute", "Guru Tegh Bahadur Institute of Technology (Sikh minority)", "GTBIT", AFFIL, "Rajouri Garden, New Delhi", "Delhi"),
    (r"^Guru Tegh Bahadur 4th Centenary", "Guru Tegh Bahadur 4th Centenary Engineering College", "GTB4CEC", AFFIL, "Rajouri Garden, New Delhi", "Delhi"),
    (r"^HMR Institute", "HMR Institute of Technology & Management", "HMRITM", AFFIL, "Hamidpur, Delhi", "Delhi"),
    (r"^JIMS Engineering", "JIMS Engineering Management Technical Campus", "JEMTEC", AFFIL, "Greater Noida", "Uttar Pradesh"),
    (r"^MBS College", "MBS College of Engineering", "MBS", AFFIL, "Dwarka, New Delhi", "Delhi"),
    (r"^Maharaja Agrasen Institute", "Maharaja Agrasen Institute of Technology", "MAIT", AFFIL, "Rohini, Delhi", "Delhi"),
    (r"^Maharaja Surajmal Institute", "Maharaja Surajmal Institute of Technology", "MSIT", AFFIL, "Janakpuri, New Delhi", "Delhi"),
    (r"^Shri Balwant Institute", "Shri Balwant Institute of Technology (Jain minority)", "SBIT", AFFIL, "Sonipat", "Haryana"),
    (r"^Trinity Institute of Innovations", "Trinity Institute of Innovations in Professional Studies", "TIIPS", AFFIL, "Greater Noida", "Uttar Pradesh"),
    (r"^Vivekananda Institute of Professional Studies ?- ?Technical Campus", "Vivekananda Institute of Professional Studies - Technical Campus", "VIPS-TC", AFFIL, "Pitampura, New Delhi", "Delhi"),
    (r"^Vivekananda Institute of Professional Studies(, AU Block| ?$)", "Vivekananda Institute of Professional Studies", "VIPS", AFFIL, "Pitampura, New Delhi", "Delhi"),
    (r"^BM Institute of Engineering", "BM Institute of Engineering & Technology (Jain minority)", "BMIET", AFFIL, "Sonipat", "Haryana"),
    (r"^Tribhuvan College", "Tribhuvan College", "Tribhuvan", AFFIL, "Neemrana", "Rajasthan"),
]

PARENT = {"OP": "GEN", "BC": "OBC", "SC": "SC", "ST": "ST", "EW": "EWS", "NO": None}
SUB = {"NO": None, "DF": "Defence", "PH": "PwD", "JN": "Jain minority", "SM": "Sikh minority",
       "KM": "Kashmiri migrant", "MM": "Muslim minority"}
REGION = {"HS": "Delhi", "OS": "Outside Delhi", "AI": "All India"}
CODE = re.compile(r"^(OP|BC|SC|ST|EW|NO)(NO|DF|PH|JN|SM|KM|MM)(HS|OS|AI)$")
CELL = re.compile(r"^Min Rank -\s*(\d+)\s*(.*?)\s*Max Rank -\s*(\d+)\s*(.*?)$")
SHIFT = re.compile(r"\s*(\((Shift I{1,2}|II Shift)\)|II- Shift)\s*$")
CUET_FLOOR = 1_600_000
# 2024 Round 1: the abbreviation table under the last row is read as more
# table rows ("All India KASHMIRI MIGRANTS", "DELHI OBC DEFENCE" …).
LEGEND = re.compile(r"\b(All India|DELHI|MIGRANTS|MINORITY|Abbreviation|Full Form)\b")


def norm(s) -> str:
    return " ".join(str(s or "").split())


def fetch_raw() -> None:
    missing = [r for r in REPORTS if r.parse and not (RAW / r.raw_name).exists()]
    if not missing:
        return
    from google.cloud import storage
    RAW.mkdir(parents=True, exist_ok=True)
    bucket = storage.Client().bucket(GCS_BUCKET)
    for r in missing:
        bucket.blob(f"{GCS_PREFIX}/raw/{r.raw_name}").download_to_filename(str(RAW / r.raw_name))
        print(f"  fetched {r.raw_name} from GCS")


def institute(raw: str) -> tuple:
    hits = [i for i in INSTITUTES if re.search(i[0], raw)]
    if len(hits) != 1:
        raise SystemExit(f"institute {raw!r} matched {len(hits)} patterns")
    return hits[0][1:]


def note(s: str) -> str | None:
    s = norm(s)
    return s or None


def readable(p: str) -> str:
    """Shift suffix removed, 'CSE- AI' / 'AI- DS' spacing unified, a clipped ')' restored; the printed text stays in programme_raw."""
    p = SHIFT.sub("", p).strip()
    p = re.sub(r"(\w)\s*-\s+(\w)", r"\1-\2", p)
    # USCT's "(Dual Degree in Chemical Engineering" is clipped by its cell in every report
    return p + ")" * (p.count("(") - p.count(")"))


def split_code(c: str) -> re.Match:
    m = CODE.match(c)
    if not m:
        raise SystemExit(f"unknown category code {c!r}")
    return m


def shift_of(p: str) -> str | None:
    m = SHIFT.search(p)
    if not m:
        return None
    return "Shift II" if "II" in m.group(0) else "Shift I"


def parse_long(rep) -> list[dict]:
    """2024: one table row per category.

    A row with no round, quota, category or ranks is either the previous
    page's last row spilling over (only as the first row of a page: its
    programme text is re-joined) or, after the last row of the report, the
    abbreviation table (skipped; anything else fails the build).
    """
    rows, last = [], None
    with pdfplumber.open(RAW / rep.raw_name) as pdf:
        for pg in pdf.pages:
            seen_data = False
            for t in pg.extract_tables():
                for r in t:
                    if len(r) != 7:
                        continue
                    r = [norm(c) for c in r]
                    if r[0] in ("RoundNo", "Round No") or r[0].startswith(("B TECH", "Cut Off")) or r[1] == "":
                        continue
                    if r[0] == "" and not any(r[3:]):
                        if LEGEND.search(r[1] + " " + r[2]):
                            continue
                        if seen_data or last is None:
                            raise SystemExit(f"{rep.raw_name}: unexpected row without ranks: {r}")
                        if r[2] and not last["programme_raw"].endswith(r[2]):
                            last["programme_raw"] = norm(last["programme_raw"] + " " + r[2])
                        continue
                    if r[0] != str(rep.round_no):
                        raise SystemExit(f"{rep.raw_name}: round {r[0]!r} in a Round {rep.round_no} report: {r}")
                    if not (re.fullmatch(r"\d+", r[5]) and re.fullmatch(r"\d+", r[6])):
                        raise SystemExit(f"{rep.raw_name}: non-numeric ranks {r}")
                    seen_data = True
                    last = dict(institute_raw=r[1], programme_raw=r[2], category_code=r[4] + r[3],
                                opening_rank=int(r[5]), closing_rank=int(r[6]),
                                opening_note=None, closing_note=None)
                    rows.append(last)
    return rows


def parse_wide(rep) -> list[dict]:
    rows, header, serials = [], None, []
    with pdfplumber.open(RAW / rep.raw_name) as pdf:
        for pg in pdf.pages:
            for t in pg.extract_tables():
                for r in t:
                    r = [norm(c) for c in r]
                    if r and r[0] == "Sl.No.":
                        h = r[3:]
                        if header is not None and h != header:
                            raise SystemExit(f"{rep.raw_name}: header changes mid-report")
                        header = h
                        continue
                    if not r or not r[0].isdigit():
                        continue
                    if header is None or len(r) != len(header) + 3:
                        raise SystemExit(f"{rep.raw_name}: row width {len(r)} vs header: {r[:3]}")
                    serials.append(int(r[0]))
                    for code, cell in zip(header, r[3:]):
                        if not cell:
                            continue
                        m = CELL.match(cell)
                        if not m:
                            raise SystemExit(f"{rep.raw_name}: Sl {r[0]} {code}: cell {cell!r}")
                        rows.append(dict(institute_raw=r[1], programme_raw=r[2], category_code=code,
                                         opening_rank=int(m.group(1)), closing_rank=int(m.group(3)),
                                         opening_note=note(m.group(2)), closing_note=note(m.group(4))))
    if serials != list(range(1, len(serials) + 1)):
        raise SystemExit(f"{rep.raw_name}: serial numbers not 1..N")
    print(f"  {rep.raw_name}: {len(serials)} institute x programme rows, {len(rows)} cells")
    return rows


def build() -> pd.DataFrame:
    frames = []
    for rep in REPORTS:
        if not rep.parse:
            print(f"  {rep.raw_name}: scan, not parsed")
            continue
        recs = parse_long(rep) if rep.layout == "long" else parse_wide(rep)
        if rep.layout == "long":
            print(f"  {rep.raw_name}: {len(recs)} rows")
        df = pd.DataFrame(recs)
        df.insert(0, "round", rep.round_no)
        df.insert(0, "year", rep.year)
        df["source_file"] = rep.raw_name
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)

    inst = df.institute_raw.map(institute)
    codes = df.category_code.map(split_code)
    out = pd.DataFrame({
        "year": df.year,
        "round": df["round"],
        "programme_code": "131",
        "programme_level": "B.Tech",
        "institute": inst.map(lambda x: x[0]),
        "institute_short": inst.map(lambda x: x[1]),
        "institute_type": inst.map(lambda x: x[2]),
        "is_ggsipu_school": inst.map(lambda x: x[2] == SCHOOL),
        "institute_city": inst.map(lambda x: x[3]),
        "institute_state": inst.map(lambda x: x[4]),
        "institute_raw": df.institute_raw,
        "programme_raw": df.programme_raw,
        "programme": df.programme_raw.map(readable),
        "shift": df.programme_raw.map(shift_of),
        "dual_degree": df.programme_raw.str.contains(r"M\. ?Tech|Dual Degree", regex=True),
        "category_code": df.category_code,
        "quota": codes.map(lambda m: REGION[m.group(3)]),
        "parent_category": codes.map(lambda m: PARENT[m.group(1)]),
        "sub_category": codes.map(lambda m: SUB[m.group(2)]),
        "opening_rank": df.opening_rank.astype("int64"),
        "closing_rank": df.closing_rank.astype("int64"),
        "opening_note": df.opening_note,
        "closing_note": df.closing_note,
        "rank_basis": "JEE Main CRL rank",
        "source_file": df.source_file,
    })
    return out


def check(out: pd.DataFrame) -> None:
    grain = ["year", "round", "institute", "programme_raw", "category_code"]
    dup = out[out.duplicated(grain, keep=False)]
    assert dup.empty, f"duplicate grain rows:\n{dup[grain]}"
    assert (out[["opening_rank", "closing_rank"]] > 0).all().all()
    assert (out[["opening_rank", "closing_rank"]] < CUET_FLOOR).all().all(), "a rank in GGSIPU's CUET range"
    nondef = out.sub_category.ne("Defence")
    bad = out[nondef & (out.opening_rank > out.closing_rank)]
    assert bad.empty, f"opening after closing:\n{bad}"
    # notes only on defence cells
    assert out.loc[nondef, ["opening_note", "closing_note"]].isna().all().all(), "rank note outside defence"
    # NO-parent codes are the all-India minority / migrant buckets only
    no = out.category_code.str.startswith("NO")
    assert (out.loc[no, "quota"] == "All India").all() and (out.loc[~no, "quota"] != "All India").all()
    assert not out.programme_raw.str.contains("DELHI|KASHMIRI").any(), "legend text in a programme"
    # each (year, institute, programme) is one institute's programme every round
    n = out.groupby(["year", "programme_raw", "institute_raw"]).institute.nunique()
    assert (n == 1).all()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    fetch_raw()
    out = build()
    check(out)
    print(f"ipucet_fact_cutoffs: {len(out):,} rows, {out.institute.nunique()} institutes, "
          f"{out.groupby(['year', 'round']).size().to_dict()}")
    if args.dry_run:
        return
    t = TABLES[0]
    CLEAN.mkdir(parents=True, exist_ok=True)
    out.to_parquet(t.local_path, index=False)
    print(f"  wrote {t.local_path.relative_to(CLEAN.parent)}")


if __name__ == "__main__":
    main()
