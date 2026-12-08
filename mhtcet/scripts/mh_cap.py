"""Shared pieces of the two MHT-CET PDF parsers.

parse_cap_pdfs.py (engineering / pharmacy / B.Design cutoff lists) and
parse_arch_pdfs.py (B.Architecture allotment lists) read different PDF layouts
but decode the same CET Cell reservation codes and the same "Status:" line.
Keeping ONE copy here is the point: the upstream futures-v2 parsers each had
their own copy of the category decoder and a fix once had to be applied twice.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pandas as pd

STATE = "MAHARASHTRA"
YEAR = 2025

# The PDF's quota-section headings → the `quota` value (a domicile pair).
QUOTA_SECTIONS = {
    "State Level": "State Level",
    "Home University Seats Allotted to Home University Candidates": "Home → Home",
    "Home University Seats Allotted to Other Than Home University Candidates": "Home → Other",
    "Other Than Home University Seats Allotted to Other Than Home University Candidates": "Other → Other",
    "Other Than Home University Seats Allotted to Home University Candidates": "Other → Home",
}


def pdftotext(pdf: Path) -> str:
    """Layout-preserving text of a PDF (poppler's pdftotext must be on PATH).

    -layout keeps every value in its printed column, which is what lets the
    parsers tie a number to the category heading above it.
    """
    res = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"],
        capture_output=True, text=True, check=True,
    )
    return res.stdout


# ── Reservation codes ───────────────────────────────────────────────────────
# Legend printed on every cutoff page: "Starting character G-General,
# L-Ladies, End character H-Home University, O-Other than Home University,
# S-State Level, AI-All India Seat."
_BODY = {
    "OPEN": "GEN", "OBC": "OBC-NCL", "SC": "SC", "ST": "ST", "EWS": "EWS",
    "VJ": "OTHER", "NT1": "OTHER", "NT2": "OTHER", "NT3": "OTHER",
    "NTD": "OTHER", "SEBC": "OTHER", "SBC": "OTHER", "MI": "OTHER",
    "MIN": "OTHER",
}


def _decode_body(body: str) -> str:
    """'OBCH' → 'OBC-NCL' (drops the H/O/S domicile suffix)."""
    if body and body[-1] in ("H", "O", "S"):
        body = body[:-1]
    return _BODY.get(body, "OTHER")


def normalise_category(code: str) -> tuple[str, str, str]:
    """CET Cell code → (category, gender, sub_pool).

    category  the 5-bucket rollup GEN / EWS / OBC-NCL / SC / ST, else OTHER
    gender    'All' or 'Girls' — never 'Boys' (see below)
    sub_pool  horizontal flag carried by the seat: PWD / PWDR / DEF / DEFR /
              TFWS / ORPHAN / MIN / AI / EMOBC / EMSEBC, '' for a plain seat
    """
    c = code.upper()
    if c == "TFWS":
        return ("OTHER", "All", "TFWS")
    if c == "ORPHAN":
        return ("OTHER", "All", "ORPHAN")
    # PWD (disability) and DEF (defence) are HORIZONTAL reservations: a
    # PWDROBC seat is an OBC seat carrying a disability flag, not a category
    # of its own. Decode the base category and keep the flag in sub_pool.
    if c.startswith(("DEF", "PWD")):
        flag, body = c[:3], c[3:]
        if body.startswith("R"):
            body, flag = body[1:], flag + "R"
        return (_decode_body(body), "All", flag)
    # PHC ("physically handicapped candidate") is printed only on Maharashtra
    # seats converted to All India in the All India cutoff lists (PHCH,
    # PHCOBCH): the older name for a PWD seat.
    if c.startswith("PHC"):
        return (_decode_body(c[3:]), "All", "PWD")
    if c == "EWS":
        return ("EWS", "All", "")
    if c in ("MI", "MINO", "MIH", "MIO", "MIS", "MI-MH", "MI-AI"):
        return ("OTHER", "All", "MIN")
    # All India seats (architecture allotment lists): a quota open to any
    # category, filled off the All India merit list.
    if c == "AI":
        return ("OTHER", "All", "AI")
    if c.startswith("EMOBC"):
        return ("OBC-NCL", "All", "EMOBC")
    if c.startswith("EMSEBC"):
        return ("OTHER", "All", "EMSEBC")
    if c[0] in ("G", "L"):
        # G is the GENDER-NEUTRAL pool, open to every candidate, women
        # included — not a boys-only pool. Maharashtra's female reservation is
        # horizontal: L* seats are reserved for women IN ADDITION to their
        # access to the G* pool. Calling G "Boys" hides most of the seat pool
        # from female candidates in anything built on this column.
        return (_decode_body(c[1:]), "All" if c[0] == "G" else "Girls", "")
    return ("OTHER", "All", "UNKNOWN")


# Every reservation code the CET Cell prints, as one pattern. The parsers
# accept a seat type only if it matches, and build_clean.py asserts every
# category_raw does: a wrapped allotment row once put a candidate's surname in
# the seat-type slot, and nothing else would have caught it.
SEAT_CODE_PATTERN = (
    r"(?:[GL]|DEFR?|PWDR?)(?:OPEN|OBC|SEBC|SBC|SC|ST|VJ|NT[1-3A-D]|EWS)[HOS]?"
    r"|PHC(?:OPEN|OBC|SEBC|SBC|SC|ST|VJ|NT[1-3A-D])?[HOS]?"
    r"|AI|EWS|ORPHAN|TFWS|MI(?:-MH|-AI)?|MINO|MIH|MIO|MIS|EMOBC[HOS]?|EMSEBC[HOS]?"
)


# ── All India seats (parse_ai_pdfs.py) ──────────────────────────────────────
# Ranked on the CET Cell's All India merit list, not the state merit list.
ALL_INDIA_RANK_BASIS = "CET Cell All India Merit No."
# A handful of lines at the very end of engineering CAP IV's list print a
# two-decimal figure (74.00, 73.66 …) below merit ~214,500, after the MHT-CET
# percentiles have run down to 0.01. It is not on the percentile scale and the
# legend does not say what it is, so the merit number ships without a score.
OFF_SCALE_BASIS = "none (printed figure is off the percentile scale)"


# ── College type, from the "Status:" line printed for every institute ───────
def classify_college_type(status: str | None) -> str:
    if not status:
        return "Unknown"
    s = status.strip()
    if s.startswith("Un-Aided"):
        return "Private-Minority" if "Minority" in s else "Private-Unaided"
    if s.startswith("University Managed (Un-Aided)"):
        return "Private-Unaided"
    if s.startswith("Government-Aided"):
        return "Govt-Aided"
    if s.startswith("Government"):
        return "Govt"
    if s.startswith("University"):
        return "State-Univ-Dept"
    if s.startswith("Deemed"):
        return "Deemed"
    return "Other"


# ── Home university ─────────────────────────────────────────────────────────
def canonical_university_names(values) -> dict:
    """Map each truncated Home University string onto its full form.

    pdftotext cuts the "Home University : X" clause at the PDF's column width,
    so one university surfaces under several prefixes ("Kavayitri Bahinabai
    Chaudhari North Maharashtra" / "... Un" / "... University, Jalgaon"). The
    longest form is the correct one, so every shorter string that is a prefix
    of a longer one collapses onto it.
    """
    full = sorted({v for v in values if isinstance(v, str) and v}, key=len, reverse=True)
    mapping = {}
    for v in full:
        longer = next((f for f in full if f != v and f.startswith(v)), None)
        mapping[v] = longer or v
    return mapping


def fix_truncated_universities(df: pd.DataFrame) -> pd.DataFrame:
    uni = canonical_university_names(df["home_university"].dropna().unique())
    df["home_university"] = df["home_university"].map(lambda v: uni.get(v, v))
    return df


def one_value_per_key(frame: pd.DataFrame, keys: list[str], value_col: str,
                      prefer_nonblank: bool = False) -> pd.DataFrame:
    """Reduce `frame` to one `value_col` per `keys`: the shortest text.

    pdftotext merges stray page-header text onto some heading lines, so the
    same institute can carry several name / status strings; the shortest is
    the least contaminated. With prefer_nonblank, a real value beats a blank
    one (home_university is printed in some rounds' PDFs and not others).
    """
    vals = frame[value_col].fillna("")
    order = ["_len"] if not prefer_nonblank else ["_blank", "_len"]
    return (frame.assign(_blank=(vals == ""), _len=vals.str.len())
                 .sort_values(order, kind="stable")
                 .drop_duplicates(keys)[keys + [value_col]])


# Seats the CET Cell fills off a separate list: the bracketed figure printed
# with them does not follow the general merit number (MI rank 120067 can show
# 7.42 while plain seats at that rank show ~58), so they are left out of the
# score check below. They still ship with the score as printed.
SEPARATE_LIST_CODES = {"TFWS", "MI", "MINO", "MIH", "MIO", "MIS"}


def check_scores_follow_ranks(obs: pd.DataFrame, label: str, *, max_gap: float = 10.0,
                              max_share_over_2: float = 0.015) -> None:
    """Fail if the scores do not track the merit numbers they were paired with.

    The parser pairs each bracketed score with the merit number printed above
    it. If it ever misreads a column, scores end up next to the wrong merit
    numbers, far from what neighbouring merit numbers carry. So, per round,
    compare every plain seat's score with the median score of the 51 nearest
    distinct merit numbers.

    It is a tolerance, not an identity, because the CET Cell's own figures are
    not perfectly one-to-one: the same merit number is occasionally printed
    with two percentiles a fraction apart (8136 → 97.66 and 97.82 in CAP I),
    and the gaps grow at the thin tail where percentiles fall fastest. On the
    2025 PDFs no plain seat strays more than ~6 points and under 0.7% stray
    more than 2; a misread column would put tens of points between them.
    """
    plain = obs[~obs["category_raw"].isin(SEPARATE_LIST_CODES) & obs["score"].notna()]
    for rnd, g in plain.groupby("round"):
        by_rank = g.groupby("rank")["score"].median().sort_index()
        trend = by_rank.rolling(51, center=True, min_periods=5).median()
        gap = g["rank"].map((by_rank - trend).abs())
        worst = gap.max()
        share = (gap > 2).mean()
        if worst > max_gap or share > max_share_over_2:
            sample = g.assign(gap=gap).sort_values("gap", ascending=False).head(8)
            raise ValueError(
                f"{label} {rnd}: scores do not follow merit numbers "
                f"(worst gap {worst:.1f} points, {share:.2%} over 2 points):\n"
                f"{sample[['college_code', 'branch_code', 'category_raw', 'rank', 'score', 'gap']].to_string(index=False)}"
            )
