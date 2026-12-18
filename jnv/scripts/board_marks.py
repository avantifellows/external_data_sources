"""Board subject marks for jnv_student_outcome_mapping: which CBSE subject code
fills which marks column, the SQL that pivots them, and the check that the
pivot is right.

Subjects are picked by CBSE SUBJECT CODE, never by name. Matching on the name
went wrong three ways (found 18 Dec 2026):
  - '%SCIENCE%' also matched SOCIAL SCIENCE (087), so with MAX() the science
    column held the higher of Science and Social Science.
  - '%PHYSIC%' also matched HEALTH & PHYSICAL EDUCATION (502), PHYSICAL
    EDUCATION (048) and PHYSICAL ACTIVITY TRAINER (845).
  - '%MATH%' in Class 12 also matched APPLIED MATHEMATICS (241), another paper.
Codes are zero-padded in some years ('086') and not in others ('86'), so every
comparison is on LTRIM(subject_code, '0').

A (exam_year, roll_number) holds at most one row per subject code, except for a
handful of roll numbers that carry two students (7 in the 2024 10th table); for
those MAX() keeps one mark, as before.
"""

import sys

import pandas as pd

BOARD_10_TABLE = "avantifellows.external_data_sources.jnv_fact_board_results_10th"
BOARD_12_TABLE = "avantifellows.external_data_sources.jnv_fact_board_results_12th"

# output column -> CBSE subject codes (leading zeros stripped)
SUBJECT_CODES_10 = {
    "marks_10_math": ("41", "241"),     # 041 Mathematics Standard, 241 Mathematics Basic
    "marks_10_science": ("86",),        # 086 Science (NOT 087 Social Science)
    "marks_10_english": ("184",),       # 184 English Language & Literature
}
SUBJECT_CODES_12 = {
    "marks_12_physics": ("42",),        # 042 Physics (NOT 048 / 502 / 845)
    "marks_12_chemistry": ("43",),      # 043 Chemistry
    "marks_12_maths": ("41",),          # 041 Mathematics (NOT 241 Applied Mathematics)
    "marks_12_biology": ("44",),        # 044 Biology
}
# Class 10 maths has two papers; marks_10_math holds whichever the student sat
# (no student sits both), and marks_10_math_type says which.
MATH_TYPE_10 = {"41": "Standard", "241": "Basic"}

KEYS_10 = ["board_10th_exam_year", "board_10th_roll_number"]
KEYS_12 = ["board_12th_exam_year", "board_12th_roll_number"]
MARKS_COLS = [*SUBJECT_CODES_10, *SUBJECT_CODES_12]

_CODE = "LTRIM(CAST(subject_code AS STRING), '0')"
_MARK = "SAFE_CAST(final_marks AS FLOAT64)"


def _in(codes) -> str:
    return ", ".join(f"'{c}'" for c in codes)


def _pivot_sql(codes: dict) -> str:
    return ",\n                ".join(
        f"MAX(IF({_CODE} IN ({_in(c)}), {_MARK}, NULL)) AS {col}" for col, c in codes.items())


def b10_sql() -> str:
    math_type = " ".join(f"WHEN {_CODE} = '{c}' THEN '{t}'" for c, t in MATH_TYPE_10.items())
    return f"""
            SELECT exam_year AS board_10th_exam_year, roll_number AS board_10th_roll_number,
                ANY_VALUE(school_code)                       AS board_10th_school_code,
                ANY_VALUE(school_name)                       AS board_10th_school_name,
                ANY_VALUE(SAFE_CAST(total_marks AS FLOAT64)) AS marks_10_obtained,
                ANY_VALUE(result)                            AS result_10,
                {_pivot_sql(SUBJECT_CODES_10)},
                MAX(CASE {math_type} END) AS marks_10_math_type
            FROM `{BOARD_10_TABLE}`
            WHERE roll_number IS NOT NULL AND exam_year IS NOT NULL GROUP BY 1, 2"""


def b12_sql() -> str:
    return f"""
            SELECT exam_year AS board_12th_exam_year, roll_number AS board_12th_roll_number,
                ANY_VALUE(school_code)                       AS board_12th_school_code,
                ANY_VALUE(school_name)                       AS board_12th_school_name,
                ANY_VALUE(SAFE_CAST(total_marks AS FLOAT64)) AS marks_12_obtained,
                ANY_VALUE(result)                            AS result_12,
                {_pivot_sql(SUBJECT_CODES_12)}
            FROM `{BOARD_12_TABLE}`
            WHERE roll_number IS NOT NULL AND exam_year IS NOT NULL GROUP BY 1, 2"""


# ─────────────────────────────────────────────────────────────────────────────
# The check. It does NOT reuse the SQL above: it reads the board tables in long
# form, one row per student x subject code, pivots them here in pandas, and
# compares every marks cell of the built table with that. A pivot that picks
# the wrong subject, drops a padded code or fans out a merge fails it.
# ─────────────────────────────────────────────────────────────────────────────
def _expected(client, table: str, codes: dict, keys: list) -> pd.DataFrame:
    wanted = sorted({c for cs in codes.values() for c in cs})
    long = client.query(f"""
        SELECT exam_year, roll_number, {_CODE} AS code, {_MARK} AS mark
        FROM `{table}`
        WHERE roll_number IS NOT NULL AND exam_year IS NOT NULL
          AND {_CODE} IN ({_in(wanted)})""").to_dataframe()
    long["exam_year"] = pd.to_numeric(long.exam_year, errors="coerce").astype("Int64")
    long["roll_number"] = long.roll_number.astype("string").str.strip().astype(str)
    out = long[["exam_year", "roll_number"]].drop_duplicates().set_index(["exam_year", "roll_number"])
    for col, cs in codes.items():
        out[col] = long[long.code.isin(cs)].groupby(["exam_year", "roll_number"]).mark.max()
    if codes is SUBJECT_CODES_10:
        typ = long[long.code.isin(MATH_TYPE_10)].assign(t=lambda d: d.code.map(MATH_TYPE_10))
        out["marks_10_math_type"] = typ.groupby(["exam_year", "roll_number"]).t.max()
    return out.reset_index().rename(columns={"exam_year": keys[0], "roll_number": keys[1]})


def _compare(built: pd.DataFrame, exp: pd.DataFrame, keys: list, cols: list) -> dict:
    have = built.loc[built[keys[0]].notna(), keys + cols].copy()
    have[keys[0]] = pd.to_numeric(have[keys[0]], errors="coerce").astype("Int64")
    have[keys[1]] = have[keys[1]].astype("string").str.strip().astype(str)
    m = have.merge(exp, on=keys, how="left", suffixes=("", "_exp"))
    if len(m) != len(have):
        raise AssertionError(f"expected marks fanned out on {keys}: {len(have)} -> {len(m)} rows")
    bad = {}
    for c in cols:
        a, b = m[c], m[f"{c}_exp"]
        if c.endswith("_type"):
            same = (a.astype("string").fillna("<NA>") == b.astype("string").fillna("<NA>"))
        else:
            a, b = pd.to_numeric(a, errors="coerce"), pd.to_numeric(b, errors="coerce")
            same = (a.isna() & b.isna()) | ((a - b).abs() < 1e-9)
        bad[c] = int((~same).sum())
    return bad


def check_marks(client, built: pd.DataFrame) -> None:
    """Exit non-zero if any marks column of `built` disagrees with the board
    tables' own subject-coded marks. Rows without a board key are skipped."""
    exp10 = _expected(client, BOARD_10_TABLE, SUBJECT_CODES_10, KEYS_10)
    exp12 = _expected(client, BOARD_12_TABLE, SUBJECT_CODES_12, KEYS_12)
    bad = {**_compare(built, exp10, KEYS_10, [*SUBJECT_CODES_10, "marks_10_math_type"]),
           **_compare(built, exp12, KEYS_12, list(SUBJECT_CODES_12))}
    n10 = int(built[KEYS_10[0]].notna().sum())
    n12 = int(built[KEYS_12[0]].notna().sum())
    print(f"  marks check — {n10:,} rows with a 10th record, {n12:,} with a 12th record; "
          f"cells that disagree with the board tables: {bad}")
    if any(bad.values()):
        print("ERROR: marks columns disagree with the board tables' subject-coded marks.")
        sys.exit(1)


def main() -> None:
    """Check a table that is already loaded: python3 scripts/board_marks.py [--table T]"""
    import argparse
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from google.cloud import bigquery
    from sources import BQ_PROJECT, BQ_DATASET, BQ_LOCATION

    p = argparse.ArgumentParser(description=main.__doc__)
    p.add_argument("--table", default=f"{BQ_PROJECT}.{BQ_DATASET}.jnv_student_outcome_mapping")
    table = p.parse_args().table
    client = bigquery.Client(project=BQ_PROJECT, location=BQ_LOCATION)
    cols = [*KEYS_10, *KEYS_12, *MARKS_COLS]
    have = {f.name for f in client.get_table(table).schema}
    if "marks_10_math_type" in have:
        cols.append("marks_10_math_type")
    built = client.query(f"SELECT {', '.join(cols)} FROM `{table}`").to_dataframe()
    if "marks_10_math_type" not in built:
        built["marks_10_math_type"] = pd.NA
    print(f"Checking {table}: {len(built):,} rows")
    check_marks(client, built)
    print("OK — every marks column matches the board tables.")


if __name__ == "__main__":
    main()
