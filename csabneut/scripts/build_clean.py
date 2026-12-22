#!/usr/bin/env python3
"""
Parse the CSAB-NEUT OR-CR reports (raw/*.html) into csabneut_fact_cutoffs.

One row per report row: year x round x institute x programme x home state
(the report's "Quota") x category x seat gender, with the opening / closing
JEE Main CRL rank.

- home_state: the state / UT whose residents the seat is reserved for — the
  report's Quota, spelled as printed except '&' for 'And'. 'North East' is
  NERIST Itanagar's pool for permanent-residence-certificate holders of any
  of the 8 NE states (brochure §12.14), home_state_type says which kind.
- category_raw is kept as printed. Categories are each state's own scheme
  (Arunachal 'Category-1' = open 20% / 'Category-2' = APST 80%, Mizoram
  'ST - Permanent Resident of Mizoram', Meghalaya 'ST (Khasi & Jaintia)' …,
  brochure §12); they are not comparable across states, so no parent
  category is invented.
- rank_basis: 'JEE Main Paper 1 CRL rank' (B.E./B.Tech) or 'JEE Main Paper 2
  (B.Arch) CRL rank' (programmes named 'Architecture …').
- 2024 exception: for Andaman & Nicobar, Dadra & Nagar Haveli and Daman &
  Diu the 2024 report prints each UT's own merit-list position (1-119), not
  the JEE CRL (2025 prints the CRL for them too). Those rows get rank_basis
  'UT merit list position (2024; not JEE CRL)'; the build checks that they,
  and only they, sit on that small scale.
- NIC prints ranks of 1,000,000 and above in 6-significant-digit scientific
  notation in the 2025 report ('1.35094e+006'). Those are stored rounded to
  the integer and flagged opening_rank_approx / closing_rank_approx (true
  rank within ±5).

Checks: header as expected; Sr.No 1..N contiguous; ranks parse; opening <=
closing; known rounds / home states / seat genders; unique grain.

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
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import CLEAN, GCS_BUCKET, GCS_PREFIX, RAW, REPORTS, TABLES

HEADER = ["Sr.No", "Round", "Institute", "Academic Program Name", "Quota", "Category",
          "Gender", "Opening Rank", "Closing Rank"]
NE_STATES = {"Arunachal Pradesh", "Assam", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Sikkim", "Tripura"}
UTS = {"Andaman & Nicobar Islands", "Dadra & Nagar Haveli", "Daman & Diu", "Lakshadweep", "Ladakh"}
GENDER = {"Both Male and Female Seats": "Gender-neutral", "Female Seats": "Female-only"}
# (year, home_state) whose report column is the UT's own merit position
UT_MERIT = {(2024, "Andaman & Nicobar Islands"), (2024, "Dadra & Nagar Haveli"), (2024, "Daman & Diu")}
UT_MERIT_BASIS = "UT merit list position (2024; not JEE CRL)"
INT = re.compile(r"^\d+$")
SCI = re.compile(r"^\d\.\d+e\+00\d$")


def fetch_raw() -> None:
    missing = [r for r in REPORTS if not (RAW / r.raw_name).exists()]
    if not missing:
        return
    from google.cloud import storage
    RAW.mkdir(parents=True, exist_ok=True)
    bucket = storage.Client().bucket(GCS_BUCKET)
    for r in missing:
        bucket.blob(f"{GCS_PREFIX}/raw/{r.raw_name}").download_to_filename(str(RAW / r.raw_name))
        print(f"  fetched {r.raw_name} from GCS")


def rank(s: str) -> tuple[int, bool]:
    if INT.match(s):
        return int(s), False
    if SCI.match(s):
        return int(round(float(s))), True
    raise SystemExit(f"unparseable rank {s!r}")


def home_state(q: str) -> tuple[str, str]:
    s = q.replace(" And ", " & ")
    if s == "North East":
        return "North East (any NE state, NERIST pool)", "North-Eastern states (NERIST PRC pool)"
    if s in NE_STATES:
        return s, "North-Eastern state"
    if s in UTS:
        return s, "Union Territory"
    raise SystemExit(f"unknown quota / home state {q!r}")


def parse() -> pd.DataFrame:
    frames = []
    for rep in REPORTS:
        s = BeautifulSoup((RAW / rep.raw_name).read_text(encoding="utf-8"), "html.parser")
        t = max(s.find_all("table"), key=lambda t: len(t.find_all("tr")))
        rows = [[" ".join(c.get_text(" ", strip=True).split()) for c in tr.find_all(["td", "th"])]
                for tr in t.find_all("tr")]
        if rows[0] != HEADER:
            raise SystemExit(f"{rep.raw_name}: unexpected header {rows[0]}")
        body = rows[1:]
        if any(len(r) != len(HEADER) for r in body):
            raise SystemExit(f"{rep.raw_name}: a row without {len(HEADER)} cells")
        if [int(r[0]) for r in body] != list(range(1, len(body) + 1)):
            raise SystemExit(f"{rep.raw_name}: Sr.No not 1..N")
        df = pd.DataFrame(body, columns=["sr_no", "round", "institute", "programme", "quota",
                                         "category_raw", "gender", "opening", "closing"])
        df.insert(0, "year", rep.year)
        print(f"  {rep.raw_name}: {len(df)} rows")
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def build(df: pd.DataFrame) -> pd.DataFrame:
    op, cl = df.opening.map(rank), df.closing.map(rank)
    hs = df.quota.map(home_state)
    rn = df["round"].str.extract(r"^Round (\d)$", expand=False)
    if rn.isna().any():
        raise SystemExit(f"unknown round {set(df['round'][rn.isna()])}")
    unknown_g = set(df.gender) - set(GENDER)
    if unknown_g:
        raise SystemExit(f"unknown seat gender {unknown_g}")
    arch = df.programme.str.match(r"^Architecture\b")
    out = pd.DataFrame({
        "year": df.year,
        "round": df["round"],
        "round_no": rn.astype(int),
        "institute": df.institute,
        "programme": df.programme,
        "programme_level": arch.map({True: "B.Arch", False: "B.E./B.Tech"}),
        "home_state": hs.map(lambda x: x[0]),
        "home_state_type": hs.map(lambda x: x[1]),
        "quota_raw": df.quota,
        "category_raw": df.category_raw,
        "seat_gender": df.gender.map(GENDER),
        "opening_rank": op.map(lambda x: x[0]).astype("int64"),
        "closing_rank": cl.map(lambda x: x[0]).astype("int64"),
        "opening_rank_approx": op.map(lambda x: x[1]),
        "closing_rank_approx": cl.map(lambda x: x[1]),
        "rank_basis": arch.map({True: "JEE Main Paper 2 (B.Arch) CRL rank", False: "JEE Main Paper 1 CRL rank"}),
    })
    ut = pd.Series([(y, h) in UT_MERIT for y, h in zip(out.year, out.home_state)], index=out.index)
    out.loc[ut, "rank_basis"] = UT_MERIT_BASIS
    return out


def check(out: pd.DataFrame) -> None:
    grain = ["year", "round", "institute", "programme", "home_state", "category_raw", "seat_gender"]
    dup = out[out.duplicated(grain, keep=False)]
    assert dup.empty, f"duplicate grain rows:\n{dup}"
    # approx values can only be off by rounding: allow 5 either way when one side is approximate
    slack = (out.opening_rank_approx | out.closing_rank_approx) * 5
    bad = out[out.opening_rank > out.closing_rank + slack]
    assert bad.empty, f"opening after closing:\n{bad}"
    assert (out.opening_rank > 0).all()
    # the UT merit positions are small, and no JEE Paper 1 row is (Paper 2 ranks can be)
    ut = out.rank_basis == UT_MERIT_BASIS
    assert (out.loc[ut, "closing_rank"] < 1000).all(), "a 2024 UT merit position above 1000"
    p1 = out.rank_basis == "JEE Main Paper 1 CRL rank"
    assert (out.loc[p1, "opening_rank"] >= 1000).all(), "a JEE Paper 1 row on a merit-position scale"
    # scientific notation only at or above a million
    assert (out.loc[out.opening_rank_approx, "opening_rank"] >= 999_995).all()
    assert (out.loc[out.closing_rank_approx, "closing_rank"] >= 999_995).all()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    fetch_raw()
    out = build(parse())
    check(out)
    print(f"csabneut_fact_cutoffs: {len(out):,} rows, years {sorted(out.year.unique())}, "
          f"{out.institute.nunique()} institutes, {out.home_state.nunique()} home states, "
          f"{int((out.opening_rank_approx | out.closing_rank_approx).sum())} rows with an approximate rank")
    if args.dry_run:
        return
    t = TABLES[0]
    CLEAN.mkdir(parents=True, exist_ok=True)
    out.to_parquet(t.local_path, index=False)
    print(f"  wrote {t.local_path.relative_to(CLEAN.parent)}")


if __name__ == "__main__":
    main()
