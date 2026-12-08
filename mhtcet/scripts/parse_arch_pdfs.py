"""Parse the B.Architecture CAP allotment PDFs → raw CSV.

    python scripts/parse_arch_pdfs.py

Reads   raw/pdfs/architecture/MH_arch_CAP<round>_<institute>.pdf   (fetch.py, or GCS)
Writes  raw/MH_arch_state_quota_closing_ranks_2025.csv    one row per seat bucket

The architecture portal (arch2025.mahacet.org.in) publishes no cutoff list.
It publishes the provisional allotment list itself, one PDF per institute per
CAP round (59 institutes × 4 rounds; 234 exist — 6245 had no R1/R2
allotments), one row per allotted candidate:

    SrNo  MeritNo  MeritScore  ApplicationID  Name  Gender  Category  [marker] SeatType
       1       25      156.60  AR25101615     ...   F       OPEN      ^        LOPENH

SeatType is the same CET Cell reservation code the cutoff lists use, so it is
the bucket. Closing rank = MAX(MeritNo) per (college, branch, quota, seat
type, college_type) across the four rounds; opening rank = MIN. The merit
score (NATA/2 + Class XII %, out of 200) is printed with every allotment, so
closing_score / opening_score are the scores at those two merit numbers.

Admission here is on NATA or JEE Main Paper 2, not MHT-CET: a different rank
space from engineering and pharmacy.

Candidate names, application ids and genders are read past and never written:
only the seat, the merit number and the merit score leave this script.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mh_cap import (QUOTA_SECTIONS, STATE, YEAR, classify_college_type, fix_truncated_universities,
                    normalise_category, one_value_per_key, pdftotext)
from sources import RAW, RAW_PDF_DIR

# B.Arch does not admit on MHT-CET or MAH-AAC-CET (that one is Fine Art).
CET_NAME = "NATA / JEE Main Paper 2"
RANK_BASIS = "MH B.Arch CAP Merit No (NATA/2 + XII%, max 200)"
SCORE_BASIS = "B.Arch CAP merit score (NATA/2 + Class XII %, out of 200)"
ROUNDS = ["R1", "R2", "R3", "R4"]

# The allotment lists use a few headings the cutoff lists don't.
ARCH_QUOTA_SECTIONS = {
    **QUOTA_SECTIONS,
    "Home University Seats": "Home → (group)",   # umbrella heading
    "All India Seats Allotted to All India Candidates": "All India",
    "Minority Seats Allotted to Minority Candidates": "Minority",
    "Institute Seats": "Institute",
}

SKIP_PREFIXES = (
    "Government of Maharashtra", "State Common Entrance", "Provisional Allotment List",
    "Full Time Degree Course", "Sanction Intake:", "Legends for SeatType", "PWDR:",
    "Merit No", "* Green", "@ Blue", "~ Red", "^ Gray", "& Black", "Page ",
)

#   1   25   156.60   AR25101615  VATSALYA SARVESH PATHAK   F   OPEN   ^ LOPENH
ALLOT_PATTERN = re.compile(
    r"^\s*(\d{1,5})\s+"                   # SrNo
    r"(\d{1,7})\s+"                       # MeritNo
    r"([\d.]+)\s+"                        # MeritScore
    r"(?:AR\d+|[A-Z]{1,4}\d+)\s+"         # Application ID   (not kept)
    r".+?\s+"                             # Name             (not kept)
    r"[MF]\s+"                            # Gender           (not kept)
    r"([A-Z][A-Z/$#0-9-]*)\s+"            # candidate's declared category
    r"[*@~^&]?\s*"                        # colour marker — optional: Round 1 has none
    r"([A-Z0-9]{2,12})\s*$"               # SeatType — {2,} admits AI / SC / ST / EWS
)


def parse_arch_pdf(pdf_path: Path, round_label: str) -> list[dict]:
    return parse_arch_text(pdftotext(pdf_path), round_label)


def parse_arch_text(text: str, round_label: str) -> list[dict]:
    rows: list[dict] = []
    college_code = college_name = branch_code = branch_name = None
    status = home_university = quota_section = None

    for raw in text.splitlines():
        ln = raw.rstrip()
        stripped = ln.strip()
        if not stripped or stripped.startswith(SKIP_PREFIXES):
            continue

        # "3019 Sir J. J. College of Architecture, Mumbai"
        m = re.match(r"^(\d{4,5})\s+([A-Z][^\d].+)$", stripped)
        if m and college_code != m.group(1):
            college_code, college_name = m.group(1), m.group(2).strip()
            continue

        m = re.match(r"^(\d{10}[A-Z]{0,2})\s*-\s*(.+)$", stripped)
        if m:
            branch_code, branch_name = m.group(1), m.group(2).strip()
            continue

        m = re.match(r"^Status:\s*([^\n]+?)(?:\s*Home University:\s*(.+))?$", stripped)
        if m:
            status = m.group(1).strip()
            home_university = m.group(2).strip() if m.group(2) else None
            continue

        if all(k in stripped for k in ("SrNo", "MeritNo", "Merit Score", "SeatType")):
            continue

        if stripped in ARCH_QUOTA_SECTIONS:
            quota_section = ARCH_QUOTA_SECTIONS[stripped]
            continue

        am = ALLOT_PATTERN.match(ln)
        if am and college_code and branch_code and quota_section:
            _sr, merit_no, merit_score, declared, seat_type = am.groups()
            rows.append({
                "round": round_label,
                "merit_no": int(merit_no),
                "merit_score": float(merit_score),
                "category_raw_input": declared,
                "category_raw": seat_type,
                "college_code": college_code,
                "college_name": college_name,
                "branch_code": branch_code,
                "branch_name": branch_name,
                "status": status,
                "home_university": home_university,
                "quota_section": quota_section,
            })
    return rows


def repair_wrapped_status(df: pd.DataFrame) -> pd.DataFrame:
    """Restore a Status line that wrapped into the "Home University:" label.

    In some rounds' PDFs a long status prints as
        Status: Un-Aided-Autonomous-Linguistic Home
                                       Minority -
                                            University:
                                               Hindi Mumbai University
    so the line reads "...Linguistic Home" and the minority part is lost,
    which made the same institute look Private-Unaided in one round and
    Private-Minority in the others (3472, Thakur School of Architecture). When
    the same institute prints the full status in another round, use that.
    """
    fixes = {}
    for _, statuses in df.groupby("college_code")["status"]:
        full = set(statuses.dropna())
        for st in full:
            if st.endswith(" Home"):
                longer = [f for f in full if f != st and f.startswith(st[:-len(" Home")])]
                if len(longer) == 1:
                    fixes[st] = longer[0]
    if fixes:
        df["status"] = df["status"].replace(fixes)
    return df


GROUP_KEYS = ["college_code", "branch_code", "quota_section", "category_raw", "college_type"]

OUT_COLS = [
    "state", "cet_name", "stream", "year", "round",
    "college_code", "college_name", "college_type", "status", "home_university",
    "branch_code", "branch_name",
    "quota", "category_raw", "category", "gender", "sub_pool",
    "opening_rank", "closing_rank", "opening_score", "closing_score", "score_basis",
    "num_rank_observations", "last_round_with_max",
    "rank_basis",
]


def main() -> None:
    pdf_dir = RAW_PDF_DIR / "architecture"
    rows = []
    n_pdfs = 0
    for p in sorted(pdf_dir.glob("MH_arch_CAP*_*.pdf")):
        m = re.fullmatch(r"MH_arch_CAP(\d)_(\d+)\.pdf", p.name)
        if not m:
            continue
        rows.extend(parse_arch_pdf(p, f"R{m.group(1)}"))
        n_pdfs += 1
    if not rows:
        raise SystemExit(f"No allotments parsed from {pdf_dir} — run scripts/fetch.py architecture")
    print(f"architecture: {n_pdfs} PDFs, {len(rows):,} allotments")

    # Merit number and score come off the same printed row, so there is no
    # column pairing to verify (unlike parse_cap_pdfs.py). The All India and
    # minority lists number their candidates separately, so the scores do not
    # follow one merit-number order across the file either.
    df = pd.DataFrame(rows).rename(columns={"merit_no": "rank", "merit_score": "score"})
    df = fix_truncated_universities(repair_wrapped_status(df))
    df["college_type"] = df["status"].apply(classify_college_type)

    agg = (df.groupby(GROUP_KEYS, dropna=False)
             .agg(closing_rank=("rank", "max"), opening_rank=("rank", "min"),
                  num_rank_observations=("rank", "count"))
             .reset_index())
    hi = (df.sort_values(["rank", "round"], ascending=False, kind="stable").drop_duplicates(GROUP_KEYS)
            [GROUP_KEYS + ["score", "round"]]
            .rename(columns={"score": "closing_score", "round": "last_round_with_max"}))
    lo = (df.sort_values("rank", kind="stable").drop_duplicates(GROUP_KEYS)
            [GROUP_KEYS + ["score"]].rename(columns={"score": "opening_score"}))
    agg = agg.merge(hi, on=GROUP_KEYS).merge(lo, on=GROUP_KEYS)
    agg = agg.merge(one_value_per_key(df, ["college_code"], "college_name"),
                    on="college_code", how="left")
    agg = agg.merge(one_value_per_key(df, ["college_code", "branch_code"], "branch_name"),
                    on=["college_code", "branch_code"], how="left")
    agg = agg.merge(one_value_per_key(df, ["college_code", "branch_code", "college_type"], "status"),
                    on=["college_code", "branch_code", "college_type"], how="left")
    agg = agg.merge(one_value_per_key(df, ["college_code"], "home_university",
                                      prefer_nonblank=True),
                    on="college_code", how="left")

    decoded = agg["category_raw"].apply(lambda c: pd.Series(normalise_category(c)))
    decoded.columns = ["category", "gender", "sub_pool"]
    agg = pd.concat([agg, decoded], axis=1)
    agg["state"] = STATE
    agg["cet_name"] = CET_NAME
    agg["stream"] = "architecture"
    agg["year"] = YEAR
    agg["round"] = "+".join(ROUNDS) + " (cumulative)"
    agg["quota"] = agg["quota_section"]
    agg["rank_basis"] = RANK_BASIS
    agg["score_basis"] = SCORE_BASIS

    out = agg[OUT_COLS].sort_values(["college_code", "branch_code", "quota", "category_raw"])
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / f"MH_arch_state_quota_closing_ranks_{YEAR}.csv"
    out.to_csv(path, index=False)
    print(f"  → {path.name}: {len(out):,} seat buckets, {out['college_code'].nunique()} institutes")


if __name__ == "__main__":
    main()
