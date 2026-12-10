#!/usr/bin/env python3
"""
Parse the GATE qualifying-marks documents into gate_fact_qualifying_marks.

One row per year x paper x category group (GEN; OBC-NCL/EWS; SC/ST/PwD).
The paper-level statistics (registered, appeared, qualified, mean, SD, Mt)
repeat on the paper's three rows — filter category = 'GEN' to count papers.

Parse quirks (handled below):
- 2021 is IIT Bombay's 2-page "Result Summary": paper, mean, SD, three
  cut-offs, % qualified, appeared. No registered / qualified counts, no
  GATE scores. XH rows wrap over three lines ("XH-C1" / "27 <numbers>" /
  "(Economics)"); GG prints as "GG (Geology)" / "GG (Geophysics)". The SD
  column header is misprinted "Std. dev. (µ)". "*" marks the normalised
  multi-session papers (CE, CS, ME).
- 2023 (IIT Kanpur) prints SD BEFORE the mean; 2024-2026 print Mt, mean, SD.
- Paper codes differ by year: GG-G1 / GG1 / GG-1 / GGB1 / "GG (Geology)"
  are all Geology & Geophysics, Geology section; XHC1 / XH-C1 likewise.
  `paper_code` is canonical (GATE 2026 spelling), `paper_code_raw` as printed.

Checks (the build fails on any):
- each year parses exactly its expected set of papers, once each;
- 2024-2026: the HTML cut-off page agrees with the PDF on registered,
  appeared and all three cut-offs, paper by paper, and its TOTAL row (if
  any) equals the column sum;
- 2023-2026: per paper, the category-wise registered / appeared / qualified
  counts (GEN, GEN-EWS, OBC-NCL, SC, ST table) sum to the paper totals;
- unique grain (year, paper_code, category).

Rule check (flagged in `rule_violation`, never "fixed"):
  GEN = max(25, mu + sigma) up to 2024; max(25, min(40, mu + sigma)) from
  2025 (the brochures' formula); OBC-NCL/EWS = 0.9 x GEN; SC/ST/PwD = 2/3 x
  GEN. A row is flagged when the printed value is more than 0.1 (one unit in
  the printed decimal) away from the rule.

Usage:
  python3 scripts/build_clean.py            # parse + write parquet (+ csv)
  python3 scripts/build_clean.py --dry-run
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd
import pdfplumber
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import (CATEGORIES, CLEAN, FIRST_YEAR, GCS_BUCKET, GCS_PREFIX, PAPERS, RAW,
                     SOURCE_CORRECTION_NOTE, SOURCE_CORRECTIONS, TABLES, YEARS, Year)

NUM = r"-?\d+(?:\.\d+)?"
TOL = 0.1 + 1e-6


def fetch_raw() -> None:
    need = [y.report for y in YEARS] + [y.cutoff_page for y in YEARS if y.cutoff_page]
    missing = [p for p in need if not (RAW / p).exists()]
    if not missing:
        return
    from google.cloud import storage
    bucket = storage.Client().bucket(GCS_BUCKET)
    for p in missing:
        (RAW / p).parent.mkdir(parents=True, exist_ok=True)
        bucket.blob(f"{GCS_PREFIX}/raw/{p}").download_to_filename(str(RAW / p))
        print(f"  fetched {p} from GCS")


def canonical(raw: str) -> str:
    s = raw.replace("*", "").strip()
    if m := re.match(r"^GG\s*\((Geology|Geophysics)\)$", s):
        return "GG-1" if m.group(1) == "Geology" else "GG-2"
    if m := re.match(r"^GG-?[GB]?-?([12])$", s):
        return f"GG-{m.group(1)}"
    if m := re.match(r"^XH-?C([1-6])\b", s):
        return f"XH-C{m.group(1)}"
    if s in PAPERS:
        return s
    raise SystemExit(f"unknown paper code {raw!r}")


def pdf_lines(path: Path) -> list[str]:
    with pdfplumber.open(path) as pdf:
        return [ln.strip() for p in pdf.pages for ln in (p.extract_text() or "").splitlines()]


def parse_2021(y: Year) -> list[dict]:
    lines = pdf_lines(RAW / y.report)
    row = re.compile(rf"^(\d{{1,2}})\s*(.*?)\s*((?:{NUM}\s+){{6}}{NUM})$")
    out, prev = [], None
    for i, ln in enumerate(lines):
        m = row.match(ln)
        if not m:
            continue
        sl, label, nums = int(m.group(1)), m.group(2), m.group(3).split()
        if not label:  # wrapped XH row: code on the line above, subject below
            label = f"{lines[i - 1]} {lines[i + 1]}"
        if prev is not None and sl != prev + 1:
            raise SystemExit(f"2021: serial {sl} after {prev}")
        prev = sl
        rec = dict(zip(y.columns, map(float, nums)))
        rec["paper_code_raw"] = label
        out.append(rec)
    return out


def section(lines: list[str], start: str, end: str) -> list[str]:
    i = next(k for k, ln in enumerate(lines) if re.search(start, ln, re.I))
    j = next(k for k, ln in enumerate(lines[i + 1:], i + 1) if re.search(end, ln, re.I))
    return lines[i:j]


CODE = r"(?:GG\s*\(Geo\w+\)|[A-Z]{2}(?:-?[A-Z]?\d)?)"


def parse_report(y: Year) -> tuple[list[dict], dict[str, list[int]]]:
    lines = pdf_lines(RAW / y.report)
    qm = section(lines, r"qualifying marks and qualifying", r"registered,? appeared and qualified")
    row = re.compile(rf"^({CODE})\s+((?:{NUM}\s+){{11}}{NUM})$")
    recs = []
    for ln in qm:
        if m := row.match(ln):
            rec = dict(zip(y.columns, map(float, m.group(2).split())))
            rec["paper_code_raw"] = m.group(1)
            recs.append(rec)
    # Category-wise counts: 5 categories x (registered, appeared, qualified).
    cats = section(lines, r"registered,? appeared and qualified", r"minimum and maximum")
    crow = re.compile(rf"^({CODE})\s+((?:\d+\s+){{14}}\d+)$")
    counts = {}
    for ln in cats:
        if m := crow.match(ln):
            counts[canonical(m.group(1))] = list(map(int, m.group(2).split()))
    return recs, counts


def parse_html(y: Year) -> dict[str, list[float]]:
    s = BeautifulSoup((RAW / y.cutoff_page).read_text(encoding="utf-8"), "html.parser")
    (t,) = s.find_all("table")
    rows = [[c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])] for tr in t.find_all("tr")]
    assert rows[0][0] == "Paper Code" and len(rows[0]) == 7, rows[0]
    out, total = {}, None
    for r in rows[1:]:
        if r[1].upper() == "TOTAL":
            total = (int(r[2]), int(r[3]))
            continue
        out[canonical(r[0])] = [float(v) for v in r[2:7]]
    if total:
        sums = (sum(v[0] for v in out.values()), sum(v[1] for v in out.values()))
        assert sums == total, f"{y.year} html TOTAL {total} != sum {sums}"
    return out


def build_year(y: Year) -> pd.DataFrame:
    if y.year == 2021:
        recs, counts = parse_2021(y), {}
    else:
        recs, counts = parse_report(y)
    df = pd.DataFrame(recs)
    df["paper_code"] = df.paper_code_raw.map(canonical)
    expected = {p for p in PAPERS if FIRST_YEAR.get(p, 0) <= y.year}
    got = list(df.paper_code)
    if len(got) != len(set(got)) or set(got) != expected or len(got) != y.n_papers:
        raise SystemExit(f"{y.year}: papers parsed {sorted(got)} != expected {sorted(expected)}")

    df["data_note"] = None
    for (yr, code), fixes in SOURCE_CORRECTIONS.items():
        if yr != y.year:
            continue
        i = df.index[df.paper_code == code][0]
        for col, (printed, used) in fixes.items():
            if df.at[i, col] != printed:
                raise SystemExit(f"{yr} {code}: expected printed {col}={printed}, got {df.at[i, col]}")
            df.at[i, col] = used
        df.at[i, "data_note"] = SOURCE_CORRECTION_NOTE.format(p_ec=70361, p_ee=58342)

    if counts:  # category-wise counts reconcile with paper totals
        assert set(counts) == expected, f"{y.year}: category table papers {sorted(counts)}"
        for r in df.itertuples():
            c = counts[r.paper_code]
            sums = (sum(c[0::3]), sum(c[1::3]), sum(c[2::3]))
            if sums != (r.registered, r.appeared, r.qualified):
                raise SystemExit(f"{y.year} {r.paper_code}: category counts {sums} != "
                                 f"{(r.registered, r.appeared, r.qualified)}")
    if y.cutoff_page:  # HTML cut-off page agrees with the PDF
        html = parse_html(y)
        assert set(html) == expected, f"{y.year}: html papers {sorted(html)}"
        for r in df.itertuples():
            pdf_vals = [r.registered, r.appeared, r.gen, r.obc, r.sc]
            if any(abs(a - b) > 1e-9 for a, b in zip(pdf_vals, html[r.paper_code])):
                raise SystemExit(f"{y.year} {r.paper_code}: html {html[r.paper_code]} != pdf {pdf_vals}")

    if "pct_qualified" not in df:
        df["pct_qualified"] = (df.qualified / df.appeared * 100).round(2)
    for c in ("registered", "qualified", "mean_marks_top", "score_gen", "score_obc", "score_sc"):
        if c not in df:
            df[c] = float("nan")

    rows = []
    for r in df.itertuples():
        gen_rule = max(25.0, r.mean_marks + r.sd_marks)
        if y.year >= 2025:
            gen_rule = max(25.0, min(40.0, r.mean_marks + r.sd_marks))
        for cat, cat_raw, marks, score, expect in (
            ("GEN", y.category_raw[0], r.gen, r.score_gen, gen_rule),
            ("OBC-NCL/EWS", y.category_raw[1], r.obc, r.score_obc, 0.9 * r.gen),
            ("SC/ST/PwD", y.category_raw[2], r.sc, r.score_sc, 2 / 3 * r.gen),
        ):
            flag = None
            if abs(marks - expect) > TOL:
                rule = {"GEN": ("max(25, min(40, mean + SD))" if y.year >= 2025 else "max(25, mean + SD)"),
                        "OBC-NCL/EWS": "0.9 x GEN", "SC/ST/PwD": "2/3 x GEN"}[cat]
                flag = f"printed {marks:g}, rule {rule} gives {expect:.2f}"
            rows.append({
                "year": y.year, "organising_institute": y.organising_institute,
                "paper_code": r.paper_code,
                "parent_paper_code": r.paper_code.split("-")[0],
                "paper_code_raw": r.paper_code_raw, "paper_name": PAPERS[r.paper_code],
                "category": cat, "category_raw": cat_raw,
                "qualifying_marks": marks,
                "qualifying_score": score,
                "marks_type": "normalised" if r.paper_code in y.normalised_papers else "actual",
                "registered": r.registered, "appeared": r.appeared, "qualified": r.qualified,
                "pct_qualified": r.pct_qualified,
                "mean_marks": r.mean_marks, "sd_marks": r.sd_marks, "mean_marks_top": r.mean_marks_top,
                "rule_expected_marks": round(expect, 2), "rule_violation": flag,
                "data_note": r.data_note,
                "source_url": y.source_url, "cutoff_page_url": y.cutoff_page_url,
                "archive_url": y.archive_url, "source_kind": y.source_kind,
            })
    return pd.DataFrame(rows)


def build() -> pd.DataFrame:
    out = pd.concat([build_year(y) for y in YEARS], ignore_index=True)
    for c in ("registered", "appeared", "qualified", "qualifying_score"):
        out[c] = pd.to_numeric(out[c]).round().astype("Int64")
    for c in ("qualifying_marks", "pct_qualified", "mean_marks", "sd_marks", "mean_marks_top",
              "rule_expected_marks"):
        out[c] = pd.to_numeric(out[c]).astype("float64")
    return out


def check(out: pd.DataFrame) -> None:
    grain = list(TABLES[0].grain)
    dup = out[out.duplicated(grain, keep=False)]
    if len(dup):
        raise SystemExit(f"duplicate grain rows:\n{dup[grain]}")
    assert set(out.category) == set(CATEGORIES)
    assert out.groupby(["year", "paper_code"]).size().eq(3).all()
    assert out.qualifying_marks.between(0, 100).all()
    assert out.appeared.notna().all() and (out.registered.isna() | (out.registered >= out.appeared)).all()
    assert (out.qualified.isna() | (out.qualified <= out.appeared)).all()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    fetch_raw()
    out = build()
    check(out)
    print(f"gate_fact_qualifying_marks: {len(out):,} rows")
    print(out.groupby("year").agg(rows=("paper_code", "size"), papers=("paper_code", "nunique")).to_string())
    flags = out[out.rule_violation.notna()]
    print(f"rule violations: {len(flags)}")
    for r in flags.itertuples():
        print(f"  {r.year} {r.paper_code:6} {r.category:12} {r.rule_violation}")
    if args.dry_run:
        return
    t = TABLES[0]
    CLEAN.mkdir(parents=True, exist_ok=True)
    out.to_parquet(t.local_path, index=False)
    out.to_csv(t.local_path.with_suffix(".csv"), index=False)
    print(f"  wrote {t.local_path.relative_to(CLEAN.parent)} (+ .csv)")


if __name__ == "__main__":
    main()
