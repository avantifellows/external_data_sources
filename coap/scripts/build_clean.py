#!/usr/bin/env python3
"""
Build coap_fact_cutoffs from the per-document transcriptions in transcribed/*.csv.

COAP (Common Offer Acceptance Portal) is only where M.Tech offers are accepted;
there is no central cut-off dataset. Each IIT / IISc publishes its own document
in its own layout. Each document was transcribed into one long CSV (see
transcribed/README.md for the contract); this step

  1. checks every raw file's sha256 against sources.DOCS (fetching raw/ from GCS
     if missing), and that every transcribed CSV belongs to a registered document,
  2. runs verify.py: every number in min_score / max_score must be printed on its
     stated page (pdftotext -layout; tag-stripped text for HTML; cell values for
     XLSM), with multiplicity — fails otherwise,
  3. labels: institute name/code, canonical category + pwd flag (category_raw kept
     verbatim), provenance (source_url, archive_url, source_kind),
  4. drops values the build cannot stand behind (DROP below, each with a reason),
  5. asserts value ranges and a unique grain, and fails on any conflict.

Categories (category_raw is always the printed header):
  GEN (GN, Gen, UR, OPEN), EWS (GEN-EWS, IITB 'GN (EWS)'), OBC-NCL (OBC, OB, OBC(NCL), OBC-NC …),
  SC, ST; GEN/OBC (IIT Kanpur ChE's combined column); combined application
  thresholds 'GEN/EWS' and 'SC/ST/PwD' (IIT Dharwad 2023, pwd NULL = mixed);
  KM and WQ (IISc columns, not defined in the source documents); ANY = a PwD
  column that does not name a parent category. pwd = TRUE for PwD / PH / DAP /
  -PWD columns.

Usage:
  python3 scripts/build_clean.py [--dry-run]
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import DOC_BY_FILE, DOCS, GCS_BUCKET, GCS_PREFIX, INSTITUTES, NOT_LOADED, RAW, TABLES, TRANSCRIBED
from verify import verify_all

COLS = ["source_file", "source_page", "year", "department", "program_name", "program_code", "specialisation",
        "applicant_pool", "gate_paper", "stage", "round", "category_raw", "min_score", "max_score",
        "score_type", "value_label", "note"]
STAGES = {"application", "shortlist", "offer", "final_admit"}
SCORE_TYPES = {"gate_score": (0, 1000), "normalised_gate_marks": (0, 100), "gate_marks": (0, 100)}

# (source_file, predicate description, row filter) — printed values that are impossible on the
# stated scale. Dropped from the table, listed in the README.
DROP = [
    ("iisc_2023_04_Revised-Cutoff-report-M-tech-m-des.pdf", "WQ shortlist cut-off printed as 10 (GATE score scale 0-1000; rest of row 300-640)",
     lambda d: (d["category_raw"] == "WQ") & (d["min_score"] == 10)),
]

GEN = {"GEN", "GN", "GEN.", "UR", "OPEN"}
OBC = {"OBC", "OB", "OBC(NCL)", "OBC (NCL)", "OBC - NCL", "OBC -NCL", "OBC-NC", "OBC-NCL"}


def _base(s: str) -> str | None:
    u = re.sub(r"\s+", " ", s.strip()).upper()
    if u in GEN:
        return "GEN"
    if u in {"EWS", "GEN-EWS", "GN (EWS)"}:
        return "EWS"
    if u in OBC:
        return "OBC-NCL"
    if u in {"SC", "ST", "KM", "WQ"}:
        return u
    if u == "GN/OBC":
        return "GEN/OBC"
    return None


def canon(raw: str) -> tuple[str, bool | None]:
    s = re.sub(r"\s+", " ", raw.strip())
    if s == "GEN/ EWS":
        return "GEN/EWS", False
    if s == "SC/ST/PwD":
        return "SC/ST/PwD", None
    if s.upper() in {"PH", "PWD"}:
        return "ANY", True
    m = (re.fullmatch(r"(?i)(.+?) \((Non-PwD|PwD)\)", s)            # IITM 'GEN (PwD)', Mandi 'UR (PwD)'
         or re.fullmatch(r"(?i)(.+?)-PwD", s))                       # IITH 'GN-PWD', Bhilai 'OBC (NCL)-PWD'
    if m:
        pwd = len(m.groups()) == 1 or m.group(2).lower() == "pwd"
        b = _base(m.group(1))
        if b:
            return b, pwd
    m = (re.fullmatch(r"(?i)(?:DAP|Pwd Cutoff) (.+)", s)              # IITK 'DAP SC', BHU 'Pwd Cutoff GEN'
         or re.fullmatch(r"(?i)PwD \((.+)\)", s))                     # IITGN / IITB 'PwD (GEN)'
    if m:
        b = _base(m.group(1))
        if b:
            return b, True
    b = _base(s)
    if b:
        return b, False
    raise SystemExit(f"unmapped category_raw {raw!r}")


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


def load_transcribed() -> pd.DataFrame:
    frames = []
    for p in sorted(TRANSCRIBED.glob("*.csv")):
        t = pd.read_csv(p, dtype=str, keep_default_na=False)
        if list(t.columns) != COLS:
            raise SystemExit(f"{p.name}: columns {list(t.columns)} != contract")
        files = set(t["source_file"])
        if len(files) != 1 or Path(next(iter(files))).stem != p.stem:
            raise SystemExit(f"{p.name}: source_file must be the one raw file with the same stem, got {files}")
        frames.append(t)
    return pd.concat(frames, ignore_index=True)


def build() -> tuple[pd.DataFrame, pd.DataFrame, list]:
    for d in DOCS:
        h = hashlib.sha256((RAW / d.file).read_bytes()).hexdigest()
        if h != d.sha256:
            raise SystemExit(f"sha256 mismatch for {d.file}: {h}")
    unexplained = [d.file for d in DOCS if not d.has_values and d.file not in NOT_LOADED]
    if unexplained:
        raise SystemExit(f"registered documents with neither a transcription nor a NOT_LOADED reason: {unexplained}")
    t = load_transcribed()
    for f in set(t["source_file"]):
        if f not in DOC_BY_FILE or not DOC_BY_FILE[f].has_values:
            raise SystemExit(f"{f}: not registered in sources.DOCS as a value-bearing document")
    vstats = verify_all(t, RAW)          # fails on any value not printed on its page

    for c in ("min_score", "max_score"):
        t[c] = pd.to_numeric(t[c].replace("", None))
    dropped = []
    for f, why, pred in DROP:
        m = (t["source_file"] == f) & pred(t)
        if m.sum() == 0:
            raise SystemExit(f"DROP rule matched nothing: {f} / {why}")
        dropped.append((f, why, int(m.sum())))
        t = t[~m]
    t = t.reset_index(drop=True)

    blank = lambda s: s.replace("", None)
    out = pd.DataFrame()
    doc = t["source_file"].map(DOC_BY_FILE)
    out["institute_code"] = doc.map(lambda d: d.institute_code)
    out["institute_name"] = out["institute_code"].map(INSTITUTES)
    out["year"] = t["year"].astype(int)
    out["department"] = blank(t["department"])
    out["program_name"] = t["program_name"]
    out["program_code"] = blank(t["program_code"])
    out["specialisation"] = blank(t["specialisation"])
    out["applicant_pool"] = blank(t["applicant_pool"])
    out["gate_paper"] = blank(t["gate_paper"])
    out["stage"] = t["stage"]
    out["round"] = blank(t["round"])
    cats = t["category_raw"].map(canon)
    out["category"] = cats.map(lambda c: c[0])
    out["category_raw"] = t["category_raw"]
    out["pwd"] = cats.map(lambda c: c[1]).astype("boolean")
    out["min_gate_score"] = t["min_score"].astype(float)
    out["max_gate_score"] = t["max_score"].astype(float)
    out["score_type"] = t["score_type"]
    out["value_label"] = t["value_label"]
    out["note"] = blank(t["note"])
    out["source_file"] = t["source_file"]
    out["source_page"] = t["source_page"]
    out["source_url"] = doc.map(lambda d: d.official_url)
    out["archive_url"] = doc.map(lambda d: d.archive_url or None)
    out["source_kind"] = doc.map(lambda d: d.source_kind)

    assert out["institute_name"].notna().all()
    assert set(out["stage"]) <= STAGES, set(out["stage"]) - STAGES
    assert set(out["score_type"]) <= set(SCORE_TYPES), set(out["score_type"])
    assert out["min_gate_score"].notna().all(), "every row needs min_gate_score"
    for st, (lo, hi) in SCORE_TYPES.items():
        m = out["score_type"] == st
        bad = out[m & ~(out["min_gate_score"].between(lo, hi) & (out["max_gate_score"].isna() | out["max_gate_score"].between(lo, hi)))]
        if len(bad):
            raise SystemExit(f"{st} values outside {lo}-{hi}:\n{bad.head()}")
    grain = list(TABLES[0].grain)
    key = out[grain].astype(str)
    dup = out[key.duplicated(keep=False)]
    if len(dup):
        raise SystemExit(f"grain not unique ({len(dup)} rows):\n{dup[grain + ['min_gate_score']].head(20).to_string()}")
    return out, vstats, dropped


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    fetch_raw()
    df, v, dropped = build()
    print(f"verify: {v['values']} values on {v['pages']} pages of {v['files']} documents, all printed on their page; "
          f"{v['unused']} score-like printed numbers not used (serials, years, skipped non-GATE rows — see README)")
    for f, why, n in dropped:
        print(f"  dropped {n} row(s) from {f}: {why}")
    inv = df[df["max_gate_score"].notna() & (df["min_gate_score"] > df["max_gate_score"])]
    print(f"rows where printed min > max (kept, noted): {len(inv)}")
    print(df.groupby(["institute_code", "year"]).size().to_string())
    print(f"total {len(df)} rows")
    if not args.dry_run:
        t = TABLES[0]
        t.local_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(t.local_path, index=False)
        print(f"wrote -> {t.local_path}")


if __name__ == "__main__":
    main()
