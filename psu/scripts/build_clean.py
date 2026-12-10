#!/usr/bin/env python3
"""
Build psu_fact_gate_cutoffs from the hand transcription (transcribed/psu_gate_cutoffs.csv).

The CSV is produced by scripts/transcribe_notices.py, where every value was typed
from the notice and checked against the rendered page. This step is the second
pass: it re-reads every source PDF with `pdftotext -layout` and FAILS unless

  1. each raw file's sha256 matches sources.DOCS (the bytes we transcribed),
  2. every cut-off value appears on its stated page, with multiplicity
     (a value used twice must be printed twice),
  3. for notices that print the category label beside the value (POWERGRID,
     ONGC), the value's line (or the line above, for wrapped labels) carries the label,
  4. the grain is unique and every category_raw maps to a canonical category.

Labels:
- category: GEN (UR), EWS, OBC-NCL (OBC / OBC (NCL): central-PSU OBC is always
  non-creamy layer), SC, ST, PwBD (any PwD / PwBD row; pwd_type keeps the
  printed sub-type: LD, HI, I/c, ID, SLD, Category A-E, OH, HH, VH …).
- cutoff_type: gate_marks (GATE marks out of 100; normalised marks for
  multi-session papers), gate_score (GATE score out of 1000, ONGC),
  composite_marks (final-selection marks mixing GATE with GD/interview).

Usage:
  python3 scripts/build_clean.py
  python3 scripts/build_clean.py --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import DOC_BY_FILE, DOCS, GCS_BUCKET, GCS_PREFIX, RAW, TABLES, TRANSCRIBED

COMPANY_NAME = {
    "POWERGRID": "Power Grid Corporation of India Limited",
    "NHPC": "NHPC Limited",
    "ONGC": "Oil and Natural Gas Corporation Limited",
    "BHEL": "Bharat Heavy Electricals Limited",
}
CUTOFF_TYPES = {"gate_marks", "gate_score", "composite_marks"}
STAGES = {"shortlist_interview", "final_selection"}
LINE_CHECK = {"POWERGRID", "ONGC"}
# printed PwD sub-type -> tidy label (the printed text stays in category_raw)
PWD_TYPE = {"Cat b": "Category B", "Cat c": "Category C", "(OH)": "OH", "(HH)": "HH", "(VH)": "VH",
            "(HH) - Other identified category": "HH - Other identified category",
            "[Other Iden. Cat. (OH)]": "Other identified category (OH)"}


def fetch_raw() -> None:
    missing = [d for d in DOCS if not (RAW / d.file).exists()]
    if not missing:
        return
    from google.cloud import storage
    RAW.mkdir(parents=True, exist_ok=True)
    bucket = storage.Client().bucket(GCS_BUCKET)
    for d in missing:
        print(f"  fetching gs://{GCS_BUCKET}/{GCS_PREFIX}/raw/{d.file}")
        bucket.blob(f"{GCS_PREFIX}/raw/{d.file}").download_to_filename(str(RAW / d.file))


def page_text(file: str, page: int) -> str:
    return subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(RAW / file), "-"],
                          check=True, capture_output=True, text=True).stdout


NUM = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])")


def canon(raw: str) -> tuple[str, bool, str | None]:
    s = raw.strip()
    if re.match(r"(?i)^pw(b)?d", s):
        sub = re.sub(r"(?i)^pw(b)?d\s*[-–]?\s*", "", s).replace("#", "").strip()
        sub = PWD_TYPE.get(sub, sub)
        return "PwBD", True, sub or None
    m = {"UR": "GEN", "EWS": "EWS", "OBC": "OBC-NCL", "OBC (NCL)": "OBC-NCL", "SC": "SC", "ST": "ST"}
    if s in m:
        return m[s], False, None
    raise SystemExit(f"unknown category_raw {raw!r}")


def verify(df: pd.DataFrame) -> dict:
    stats = {"values": 0, "pages": 0, "line_checked": 0}
    for d in DOCS:
        h = hashlib.sha256((RAW / d.file).read_bytes()).hexdigest()
        if h != d.sha256:
            raise SystemExit(f"sha256 mismatch for {d.file}: {h}")
    for (file, page), g in df.groupby(["source_file", "source_page"]):
        if file not in DOC_BY_FILE or not DOC_BY_FILE[file].has_values:
            raise SystemExit(f"{file} not registered as a value-bearing doc in sources.py")
        text = page_text(file, int(page))
        have = Counter(float(x) for x in NUM.findall(text))
        need = Counter(float(v) for v in g["cutoff_value"])
        short = {v: n for v, n in need.items() if have[v] < n}
        if short:
            raise SystemExit(f"{file} p{page}: values not on page (or too few times): {short}")
        stats["values"] += len(g)
        stats["pages"] += 1
        if g["company"].iloc[0] in LINE_CHECK:
            lines = [re.sub(r"\s+", " ", ln) for ln in text.splitlines()]
            for _, r in g.iterrows():
                lab = r["category_raw"].split()[0].split("(")[0].split("-")[0].split("[")[0]
                val = r["cutoff_value"]
                hit = [i for i, ln in enumerate(lines) if re.search(rf"(?<![\w.]){re.escape(val)}(?![\w.])", ln)]
                # label on the value's line, or on the line above (labels that wrap over two lines)
                ok = any(lab.lower() in (lines[i] + " " + (lines[i - 1] if i else "")).lower() for i in hit)
                if not ok:
                    raise SystemExit(f"{file} p{page}: no line carries both {r['category_raw']!r} and {val}")
                stats["line_checked"] += 1
    return stats


def build() -> tuple[pd.DataFrame, dict]:
    t = pd.read_csv(TRANSCRIBED, dtype=str, keep_default_na=False)
    stats = verify(t)
    out = pd.DataFrame()
    out["company"] = t["company"]
    out["company_name"] = t["company"].map(COMPANY_NAME)
    out["advt_no"] = t["advt_no"].replace("", None)
    out["notice_ref"] = t["notice_ref"].replace("", None)
    out["notice_date"] = pd.to_datetime(t["notice_date"].replace("", None)).dt.date
    out["recruitment_year"] = t["recruitment_year"].astype(int)
    out["gate_year"] = pd.to_numeric(t["gate_year"].replace("", None)).astype("Int64")
    out["post"] = t["post"]
    out["discipline"] = t["discipline"].replace("", None)
    out["gate_paper"] = t["gate_paper"].replace("", None)
    out["round"] = t["round"].replace("", None)
    out["stage"] = t["stage"]
    cats = t["category_raw"].map(canon)
    out["category"] = cats.map(lambda c: c[0])
    out["category_raw"] = t["category_raw"]
    out["pwd"] = cats.map(lambda c: c[1])
    out["pwd_type"] = cats.map(lambda c: c[2])
    out["cutoff_value"] = t["cutoff_value"].astype(float)
    out["cutoff_type"] = t["cutoff_type"]
    out["cutoff_basis_raw"] = t["cutoff_basis_raw"]
    out["note"] = t["note"].replace("", None)
    out["source_file"] = t["source_file"]
    out["source_page"] = t["source_page"].astype(int)
    for c in ["advt_no", "notice_ref", "discipline", "gate_paper", "round", "pwd_type", "note"]:
        out[c] = out[c].astype("string")
    out["source_url"] = t["source_file"].map(lambda f: DOC_BY_FILE[f].official_url)
    out["archive_url"] = t["source_file"].map(lambda f: DOC_BY_FILE[f].archive_url or None).astype("string")
    out["source_kind"] = t["source_file"].map(lambda f: DOC_BY_FILE[f].source_kind)

    assert out["company_name"].notna().all()
    assert set(out["stage"]) <= STAGES, set(out["stage"])
    assert set(out["cutoff_type"]) <= CUTOFF_TYPES, set(out["cutoff_type"])
    gm = out[out["cutoff_type"] == "gate_marks"]["cutoff_value"]
    assert gm.between(0, 100).all(), "gate_marks outside 0-100"
    gs = out[out["cutoff_type"] == "gate_score"]["cutoff_value"]
    assert gs.between(-200, 1000).all(), "gate_score outside range"
    grain = list(TABLES[0].grain)
    dup = out[out.duplicated(grain, keep=False)]
    if len(dup):
        raise SystemExit(f"grain {grain} not unique:\n{dup[grain]}")
    if out.duplicated().any():
        raise SystemExit("exact duplicate rows")
    return out, stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    fetch_raw()
    df, stats = build()
    print(f"verified {stats['values']} values on {stats['pages']} pages "
          f"({stats['line_checked']} also label-on-same-line checked); all sha256 match")
    print(df.groupby(["company", "recruitment_year", "gate_year"], dropna=False).size().to_string())
    if not args.dry_run:
        t = TABLES[0]
        t.local_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(t.local_path, index=False)
        print(f"wrote {len(df)} rows -> {t.local_path}")


if __name__ == "__main__":
    main()
