"""Build and validate the clean MHT-CET 2025 cutoff fact.

The raw per-stream CSVs are parsed from the official CET Cell CAP PDFs by
``parse_cap_pdfs.py`` (engineering, pharmacy, B.Design state quota),
``parse_ai_pdfs.py`` (the same streams' All India seats) and
``parse_arch_pdfs.py`` (architecture). This step unions the streams, types
columns, adds provenance, validates source anchors and the declared grain, and
writes deterministic Parquet bytes for GCS/BigQuery.

Raw files in ``mhtcet/raw/`` (one per stream, "all colleges" view):
  MH_engg_state_quota_closing_ranks_2025.csv
  MH_pharm_state_quota_closing_ranks_2025.csv
  MH_arch_state_quota_closing_ranks_2025.csv
  MH_bdesign_state_quota_closing_ranks_2025.csv   (4 private institutes)
  MH_{engg,pharm,bdesign}_all_india_closing_ranks_2025.csv   (All India seats)

Scope note: every college type ships, with ``college_type`` as a column.
Government scope is a query (``college_type IN ('Govt','Govt-Aided',
'State-Univ-Dept')``), not a pipeline decision — the same choice kcet/ makes.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mh_cap import ALL_INDIA_RANK_BASIS, OFF_SCALE_BASIS, SEAT_CODE_PATTERN
from sources import CLEAN, RAW, RAW_FILES

# Architecture is admitted on a DIFFERENT exam and therefore a different rank
# space (NATA or JEE Main Paper 2 (merit = NATA/2 + Class XII %, max 200), not the MHT-CET PCM state merit rank). It
# ships in the same table because the counselling process and reservation
# taxonomy are shared, but rank_basis must be filtered on before any
# cross-stream rank comparison.
STREAM_OF_FILE = {
    "MH_engg_state_quota_closing_ranks_2025.csv": "engineering",
    "MH_pharm_state_quota_closing_ranks_2025.csv": "pharmacy",
    "MH_arch_state_quota_closing_ranks_2025.csv": "architecture",
    "MH_bdesign_state_quota_closing_ranks_2025.csv": "bdesign",
    "MH_engg_all_india_closing_ranks_2025.csv": "engineering",
    "MH_pharm_all_india_closing_ranks_2025.csv": "pharmacy",
    "MH_bdesign_all_india_closing_ranks_2025.csv": "bdesign",
}
PORTAL_OF_STREAM = {
    "engineering": "https://fe2025.mahacet.org/",
    "pharmacy": "https://ph2025.mahacet.org/",
    "architecture": "https://arch2025.mahacet.org.in/",
    "bdesign": "https://bdesigncap2025.mahacet.org/",
}

RAW_REQUIRED = [
    "state", "cet_name", "stream", "year", "round",
    "college_code", "college_name", "college_type", "status",
    "home_university",
    "branch_code", "branch_name",
    "quota", "category_raw", "category", "gender", "sub_pool",
    "opening_rank", "closing_rank", "opening_score", "closing_score", "score_basis",
    "num_rank_observations", "last_round_with_max", "rank_basis",
]
OUTPUT_COLS = [
    "state", "cet_name", "stream", "year", "round",
    "college_code", "college_name", "college_type", "status",
    "home_university",
    "branch_code", "branch_name",
    "quota", "category_raw", "category", "gender", "sub_pool",
    "opening_rank", "closing_rank", "num_rank_observations",
    # The figure the CET Cell prints with each merit number, at the opening
    # and closing rank. What it is differs by stream and is named in
    # score_basis: the MHT-CET percentile (engineering; pharmacy's "merit
    # score" is the same scale), the MAH-B.Design CET / UCEED score, or the
    # B.Arch merit score (NATA/2 + Class XII %, out of 200). Never compare
    # scores across streams.
    "opening_score", "closing_score", "score_basis",
    "last_round_with_max", "rank_basis", "source_file", "source_url",
]
SCORE_COLS = ["opening_score", "closing_score"]
SCORE_BASIS = {
    "engineering": "MHT-CET merit percentile",
    "pharmacy": "MHT-CET merit score (percentile)",
    "bdesign": "MAH-B.Design CET / UCEED score",
    "architecture": "B.Arch CAP merit score (NATA/2 + Class XII %, out of 200)",
}
# All India seats are ranked on the CET Cell's All India merit list, and each
# candidate's bracketed figure comes from the exam they were ranked on — so
# score_basis is set per row there, from this list. Engineering ranks every
# JEE candidate ahead of every MHT-CET one, pharmacy NEET ahead of MHT-CET.
ALL_INDIA_QUOTAS = {"All India", "Minority → All India", "Maharashtra State → All India"}
SCORE_BASIS_ALL_INDIA = {
    "engineering": {"JEE Main percentile (NTA score)", "MHT-CET merit percentile",
                    "NEET-UG percentile", OFF_SCALE_BASIS},
    "pharmacy": {"NEET-UG percentile", "MHT-CET merit percentile"},
    "bdesign": {"MAH-B.Design CET / UCEED score"},
}
# A handful of TFWS cells print "(0.0000000)" — no figure applies — and the
# parser keeps those as null. Every other bucket must carry its scores.
SCORE_MAY_BE_NULL = {"TFWS"}
# category_raw (not category) is part of the grain: the canonical `category`
# collapses many raw CET codes into 5 buckets + OTHER, so it is deliberately
# non-unique. `college_type` is in the grain because one college_code can run
# two funding pools (03016 Bombay College of Pharmacy: Government-Aided
# 0301682310 and Un-Aided 0301682370U); with lettered choice codes kept, each
# course has one type, so it no longer splits a course — it stays as a guard.
GRAIN = [
    "stream", "college_code", "branch_code", "quota", "category_raw",
    "college_type", "year",
]

CANONICAL_CATEGORIES = {"GEN", "EWS", "OBC-NCL", "SC", "ST", "OTHER"}
CANONICAL_GENDERS = {"All", "Girls"}
COLLEGE_TYPES = {
    "Govt", "Govt-Aided", "State-Univ-Dept",
    "Private-Unaided", "Private-Minority", "Deemed",
}


def _read(name: str) -> pd.DataFrame:
    path = RAW / name
    if not path.exists():
        raise SystemExit(
            f"Missing raw source: {path} — run scripts/parse_cap_pdfs.py and "
            "scripts/parse_arch_pdfs.py first"
        )
    print(f"Reading: {name}")
    df = pd.read_csv(path, dtype={"college_code": "string", "branch_code": "string"})
    missing = sorted(set(RAW_REQUIRED) - set(df.columns))
    if missing:
        raise ValueError(f"{name} is missing columns: {missing}")
    df["source_file"] = name
    return df


def build() -> pd.DataFrame:
    df = pd.concat([_read(n) for n in RAW_FILES], ignore_index=True)

    # ── types ────────────────────────────────────────────────────────────────
    for col in ("opening_rank", "closing_rank", "num_rank_observations", "year"):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
    if df["closing_rank"].isna().any():
        raise ValueError("closing_rank contains null or non-numeric values")
    if df["opening_rank"].isna().any():
        raise ValueError("opening_rank contains null or non-numeric values")

    # college_name arrives with embedded newlines from pdftotext wrapping.
    for col in ("college_name", "branch_name", "status"):
        df[col] = (df[col].astype("string")
                   .str.replace(r"\s*\n\s*", " ", regex=True)
                   .str.replace(r"\s{2,}", " ", regex=True)
                   .str.strip())

    for col in SCORE_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Float64")

    df["sub_pool"] = df["sub_pool"].fillna("").astype("string")
    # home_university is the second clause of the PDF's Status line. Genuinely
    # absent for whole streams (bdesign) and for some rounds within a stream
    # (pharmacy ~49%) — those PDFs print a bare "Status: Un-Aided" with no
    # clause at all. Keep as NULL rather than "" so the distinction between
    # "not published" and "empty string" survives into BQ.
    df["home_university"] = (df["home_university"].astype("string")
                             .str.replace(r"\s{2,}", " ", regex=True)
                             .str.strip()
                             .replace("", pd.NA))
    df["source_url"] = df["stream"].map(PORTAL_OF_STREAM)
    df = df[OUTPUT_COLS]

    # ── invariants ───────────────────────────────────────────────────────────
    never_null = [c for c in OUTPUT_COLS
                  if c not in {"sub_pool", "home_university", *SCORE_COLS}]
    nulls = df[never_null].isna().any()
    if nulls.any():
        raise ValueError(f"Required columns contain nulls: {nulls[nulls].index.tolist()}")

    if set(df["state"]) != {"MAHARASHTRA"}:
        raise ValueError(f"Unexpected states: {sorted(set(df['state']))}")
    if set(df["year"]) != {2025}:
        raise ValueError(f"Expected only 2025; got {sorted(set(df['year']))}")

    bad_cat = set(df["category"]) - CANONICAL_CATEGORIES
    if bad_cat:
        raise ValueError(f"Non-canonical category values: {sorted(bad_cat)}")
    bad_gender = set(df["gender"]) - CANONICAL_GENDERS
    if bad_gender:
        raise ValueError(
            f"Non-canonical gender values: {sorted(bad_gender)}. "
            "MHT-CET codes are G=General (gender-neutral) and L=Ladies, so the "
            "only valid values are 'All' and 'Girls' — 'Boys' means the "
            "upstream parser has regressed to reading G as male-only."
        )
    all_india = df["rank_basis"] == ALL_INDIA_RANK_BASIS
    if not set(df.loc[all_india, "quota"]) <= ALL_INDIA_QUOTAS:
        raise ValueError("All India merit ranks outside an All India quota")
    if (all_india & (df["stream"] == "architecture")).any():
        raise ValueError("architecture All India allotments carry their own merit score")
    ok_basis = [b in SCORE_BASIS_ALL_INDIA[st] if ai else b == SCORE_BASIS[st]
                for b, st, ai in zip(df["score_basis"], df["stream"], all_india)]
    bad_basis = ~pd.Series(ok_basis, index=df.index)
    if bad_basis.any():
        raise ValueError(f"Unexpected score_basis values: {sorted(set(df.loc[bad_basis, 'score_basis']))}")
    for col in SCORE_COLS:
        unexplained = (df[col].isna() & ~df["category_raw"].isin(SCORE_MAY_BE_NULL)
                       & (df["score_basis"] != OFF_SCALE_BASIS))
        # An All India bucket can open on one exam's candidate and close on
        # another's; parse_ai_pdfs.py then leaves opening_score null rather
        # than ship it under the closing score's basis.
        if col == "opening_score":
            unexplained &= ~all_india
        if unexplained.any():
            raise ValueError(f"{int(unexplained.sum())} rows have no {col}")
    pct = df["stream"].isin(["engineering", "pharmacy"])
    out_of_range = pct & ((df["closing_score"] < 0) | (df["closing_score"] > 100))
    if out_of_range.any():
        raise ValueError(f"{int(out_of_range.sum())} percentiles outside 0-100")

    bad_code = ~df["branch_code"].str.fullmatch(r"\d{10}[A-Z]{0,2}")
    if bad_code.any():
        raise ValueError(f"Malformed branch_code values: {sorted(set(df.loc[bad_code, 'branch_code']))[:10]}")

    # Only real reservation codes. A parse slip that puts other text here —
    # once a wrapped allotment row's surname — must stop the build: it is
    # both wrong and, in the architecture lists, personal data.
    bad_seat = ~df["category_raw"].str.fullmatch(SEAT_CODE_PATTERN)
    if bad_seat.any():
        raise ValueError(f"{int(bad_seat.sum())} category_raw values are not CET Cell "
                         "reservation codes (values withheld: may be candidate text)")
    if (df["sub_pool"] == "UNKNOWN").any():
        raise ValueError(f"Undecoded reservation codes: "
                         f"{sorted(set(df.loc[df['sub_pool'] == 'UNKNOWN', 'category_raw']))}")

    bad_type = set(df["college_type"]) - COLLEGE_TYPES
    if bad_type:
        raise ValueError(f"Unexpected college_type values: {sorted(bad_type)}")

    inverted = df["opening_rank"] > df["closing_rank"]
    if inverted.any():
        raise ValueError(f"{int(inverted.sum())} rows have opening_rank > closing_rank")

    # Horizontal flags (PWD / DEF / TFWS / ORPHAN / minority) must never be
    # folded into a base category — they carry sub_pool instead.
    flagged_in_base = df[(df["sub_pool"] != "") & (df["category"] == "EWS")]
    if len(flagged_in_base):
        raise ValueError("EWS rows must not carry a horizontal sub_pool flag")

    duplicates = df.duplicated(GRAIN, keep=False)
    if duplicates.any():
        sample = df.loc[duplicates, GRAIN + ["closing_rank"]].head(10)
        raise ValueError(f"Duplicate declared grain:\n{sample.to_string(index=False)}")

    # ── source anchors ───────────────────────────────────────────────────────
    # These pin the upstream parser. They are expected to change ONLY when the
    # CET Cell republishes or a parser bug is fixed — in which case update them
    # in the same commit as the parser change, never silently.
    # 2026-12: the in-repo parsers keep lettered choice codes (F / U / K / L
    # courses) as their own rows, read overflow columns and single-digit merit
    # numbers, and drop page-header numbers — up from 59,380 under futures-v2.
    # Architecture then went 1,032 → 1,055: every allotment line now parses
    # (10,626, up from 8,836 — MI-MH seats, $ / # markers, wrapped rows) and
    # State Level / All India sections are their own quotas.
    # Then +2,577 All India seat buckets (parse_ai_pdfs.py): engineering 2,036,
    # pharmacy 539, B.Design 2 — out-of-state candidates had no rows before.
    expected = {
        "rows": 62_410,
        "engineering_rows": 49_090,
        "pharmacy_rows": 12_243,
        "architecture_rows": 1_055,
        "bdesign_rows": 22,
        "all_india_merit_rows": 2_577,
        "engineering_colleges": 372,
    }
    actual = {
        "rows": len(df),
        "engineering_rows": int((df["stream"] == "engineering").sum()),
        "pharmacy_rows": int((df["stream"] == "pharmacy").sum()),
        "architecture_rows": int((df["stream"] == "architecture").sum()),
        "bdesign_rows": int((df["stream"] == "bdesign").sum()),
        "all_india_merit_rows": int(all_india.sum()),
        "engineering_colleges": int(
            df.loc[df["stream"] == "engineering", "college_code"].nunique()
        ),
    }
    if actual != expected:
        raise ValueError(f"MHT-CET source anchors changed: expected {expected}, got {actual}")

    # VJTI Computer Engineering, State Level, GOPENS — independently verified
    # against published 2025 cutoffs: CAP1 closed at 103, CAP2 at 119; the
    # CAP II PDF prints 119 (99.9456266).
    vjti = df[
        (df["college_code"] == "03012")
        & (df["branch_code"] == "0301224510")
        & (df["quota"] == "State Level")
        & (df["category_raw"] == "GOPENS")
    ]
    if len(vjti) != 1:
        raise ValueError(f"Expected exactly 1 VJTI CSE GOPENS State Level row, got {len(vjti)}")
    row = vjti.iloc[0]
    if (row["opening_rank"], row["closing_rank"]) != (103, 119):
        raise ValueError(
            "Expected VJTI Computer Engineering GOPENS State Level "
            f"opening 103 / closing 119; got {row['opening_rank']} / {row['closing_rank']}"
        )
    if round(float(row["closing_score"]), 7) != 99.9456266:
        raise ValueError(f"Expected VJTI CSE GOPENS closing percentile 99.9456266; "
                         f"got {row['closing_score']}")

    # COEP Computer Engineering, All India seats: the CAP I-IV All India PDFs
    # print 216 (99.4517366), 385, 505, 858 (98.7199340), all JEE candidates.
    coep = df[(df["branch_code"] == "1600624210") & (df["quota"] == "All India")]
    if len(coep) != 1:
        raise ValueError(f"Expected exactly 1 COEP CSE All India row, got {len(coep)}")
    row = coep.iloc[0]
    if ((row["opening_rank"], row["closing_rank"]) != (216, 858)
            or round(float(row["closing_score"]), 7) != 98.719934
            or row["score_basis"] != "JEE Main percentile (NTA score)"):
        raise ValueError(f"COEP CSE All India anchor changed: {row.to_dict()}")

    # Bombay College of Pharmacy runs two funding pools under one college
    # code, as two choice codes. If this collapses to one type, either the
    # group key or the lettered-choice-code parsing has regressed.
    bcp_types = set(df.loc[df["college_code"] == "03016", "college_type"])
    if bcp_types != {"Govt-Aided", "Private-Unaided"}:
        raise ValueError(
            f"College 03016 must retain both funding pools; got {sorted(bcp_types)}"
        )

    return df


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Validate without writing")
    args = parser.parse_args()

    df = build()
    print(f"\nValidated {len(df):,} rows")
    print(f"  colleges (all streams): {df['college_code'].nunique()}")
    print("\n  rows per stream:")
    print(df["stream"].value_counts().to_string())
    print("\n  rows per college_type:")
    print(df["college_type"].value_counts().to_string())
    print("\n  rows per canonical category:")
    print(df["category"].value_counts().to_string())
    print("\n  gender split:")
    print(df["gender"].value_counts().to_string())
    hu = df["home_university"]
    print(f"\n  home_university: {hu.notna().sum():,}/{len(df):,} rows populated, "
          f"{hu.nunique()} distinct")
    print("    per stream:")
    for stream, grp in df.groupby("stream"):
        print(f"      {stream:14s} {grp['home_university'].notna().sum():>6,}/{len(grp):<6,}")

    print("\n  closing_score (the figure printed with the closing rank):")
    for stream, grp in df.groupby("stream"):
        print(f"      {stream:14s} {grp['closing_score'].notna().sum():>6,}/{len(grp):<6,} "
              f"{SCORE_BASIS[stream]} (state quota)")

    if args.dry_run:
        print("\n[dry-run] No file written.")
        return

    CLEAN.mkdir(parents=True, exist_ok=True)
    output = CLEAN / "mhtcet_fact_cutoffs.parquet"
    df.to_parquet(output, index=False)
    print(f"\nWritten: {output}")


if __name__ == "__main__":
    main()
