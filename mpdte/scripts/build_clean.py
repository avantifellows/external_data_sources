#!/usr/bin/env python3
"""
Parse the DTE MP B.Tech opening/closing-rank PDFs (raw/BE_<code>_<year>.pdf)
into mpdte_fact_cutoffs.

Each PDF is one table, repeated header on every page: S.No, institute,
institute type, FW (fee-waiver seat Y/N), branch code, [national player /
exam], opening rank, closing rank, [eligible category], allotted category,
domicile, total allotted, [remarks]. Columns differ by year and round, so
they are found by header words, not position (the header text is printed
rotated, and pdfplumber reads it reversed: "EMAN ETUTITSNI").

What this decides (see the README for the why):
- rank_basis per row. RF / FU / SR are on the JEE Main common merit (CRL)
  rank. TR, the qualifying round, fills leftover seats on DTE's merit list
  of qualifying-exam (Class 12) marks: 'DTE qualifying-exam merit rank'.
  SL, the internal branch change, mixes both: its EXAM column says
  ENTRANCE (JEE rank) or QUALIFYING (a position on the sliding list itself,
  1-523, not the TR scale). 2026's SL prints JEE ranks in their own
  columns next to the list position; the JEE rank is kept.
- category_raw is verbatim ('UR/X/OP' = category / class / seat); parent
  category, sub-category (class) and seat gender are split from it.
  FW/OP = tuition-fee-waiver seat; JKM / JKR / NTPC are special seats.
- quota from the domicile column: Y = MP domicile seat, AI = All India seat
  (5% at government / aided / university institutes), N = J&K or NTPC
  special seat, blank = private institute's general pool (unreserved seats
  open to every state, rule book §7.1(kh)).
- branch codes resolve through codemaps/branch_codes.csv (DTE's own branch
  list); a code it doesn't know fails the build.

Checks: every file's title names its year and round; header columns all
recognised and the same on every page; S.No 1..N with no gap; every rank
numeric and opening <= closing; scores opening >= closing; FW seat <=> FW/OP
category; blank domicile <=> private institute; every category and branch
code known; rank ranges plausible per basis; unique grain.

Usage:
  python3 scripts/build_clean.py            # parse + write parquet
  python3 scripts/build_clean.py --dry-run  # parse + report only
"""
from __future__ import annotations

import argparse
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd
import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import CLEAN, CODEMAPS, GCS_BUCKET, RAW, RAW_FILES, ROUNDS, TABLES

JEE = "JEE Main CRL rank"
QUAL = "DTE qualifying-exam merit rank"
SLIDE = "DTE internal-sliding list position"

INSTITUTE_TYPE = {"GOVT": "Government", "AIDED": "Government aided",
                  "S.F.I.": "University / self-financing", "PRIVATE": "Private"}
QUOTA = {"Y": "MP domicile", "AI": "All India", "N": "Special (J&K / NTPC)",
         "": "General pool (private)"}
PARENT = {"UR": "GEN", "OBC": "OBC", "SC": "SC", "ST": "ST", "EWS": "EWS"}
SUB = {None: None, "X": None, "S": "Sainik (defence)", "FF": "Freedom fighter dependant",
       "D": "Divyangjan", "H": "Divyangjan", "NCC": "NCC", "TS": "Technical stream"}
SPECIAL = {"FW": "TFW", "JKM": "JKM", "JKR": "JKR", "NTPC": "NTPC"}
CAT = re.compile(r"^(UR|OBC|SC|ST|EWS)(?:/(X|S|FF|D|H|NCC|TS))?(?:/(OP|F|M))?(?:-(JKM|JKR))?$")
CONVERTED = " (After Conversion)"


def fetch_raw() -> None:
    """GCS is canonical; download any raw PDF missing locally."""
    missing = [rf for rf in RAW_FILES if not rf.local_path.exists()]
    if not missing:
        return
    from google.cloud import storage
    RAW.mkdir(parents=True, exist_ok=True)
    bucket = storage.Client().bucket(GCS_BUCKET)
    for rf in missing:
        bucket.blob(rf.gcs_path).download_to_filename(str(rf.local_path))
        print(f"  fetched {rf.name} from GCS")


def join_lines(cell: str | None) -> str:
    """Cells wrap onto several lines; a line ending in '-' wrapped mid-word."""
    if not cell:
        return ""
    out = ""
    for ln in cell.split("\n"):
        ln = ln.strip()
        out += ln if (not out or out.endswith("-")) else " " + ln
    return re.sub(r"\s+", " ", out).strip()


def header_role(cell: str | None) -> str | None:
    words = set()
    for t in re.split(r"[\s_|]+", (cell or "").upper()):
        words |= {t, t[::-1]}
    has = words.__contains__
    if has("NAME"):
        return "institute"
    if has("TYPE"):
        return "institute_type"
    if has("FW"):
        return "fw"
    if has("BRANCH"):
        return "branch"
    if has("NATIONALPLAYER") or has("NATIONAL"):
        return "note"
    if has("EXAM"):
        return "exam"
    if has("ELIGIBLE"):
        return "eligible_category"
    if has("ALLOTTED") and has("CATEGORY"):
        return "category"
    if has("DOMICILE"):
        return "domicile"
    if has("TOTAL"):
        return "total_allotted"
    if has("REMARKS"):
        return "remarks"
    for side in ("OPENING", "CLOSING"):
        if has(side):
            kind = "score" if has("MERIT") else "jee" if has("JEE") else "rank"
            return f"{side.lower()}_{kind}"
    if has("S.") or has(".S") or has("S.NO") or has(".ON.S"):
        return "sr_no"
    return None


def parse_pdf(path: Path, year: int, code: str) -> pd.DataFrame:
    with pdfplumber.open(path) as pdf:
        title = pdf.pages[0].extract_text() or ""
        label, _, phrase = ROUNDS[code]
        if phrase not in title or str(year) not in title:
            raise SystemExit(f"{path.name}: title lacks {phrase!r} / {year}")
        if code == "RF" and "UPGRADE" in title:
            raise SystemExit(f"{path.name}: RF file is an upgrade list")
        if code in ("RF", "FU", "SR") and "JEE" not in title:
            raise SystemExit(f"{path.name}: title doesn't say JEE merit rank")
        cols, body = None, []
        for pg in pdf.pages:
            for t in pg.extract_tables():
                for r in t:
                    if r and r[0] and re.fullmatch(r"\d+", r[0].strip()):
                        body.append(r)
                    elif r and any(header_role(c) == "institute" for c in r):
                        roles = [header_role(c) for c in r]
                        roles[0] = "sr_no"
                        if None in roles:
                            raise SystemExit(f"{path.name}: unknown header cell {r[roles.index(None)]!r}")
                        if cols and roles != cols:
                            raise SystemExit(f"{path.name}: header changes between pages")
                        cols = roles
    if cols is None:
        raise SystemExit(f"{path.name}: no header found")
    bad = [r for r in body if len(r) != len(cols)]
    if bad:
        raise SystemExit(f"{path.name}: {len(bad)} rows without {len(cols)} cells")
    df = pd.DataFrame([[join_lines(c) for c in r] for r in body], columns=cols)
    sr = df.sr_no.astype(int)
    if list(sr) != list(range(1, len(df) + 1)):
        raise SystemExit(f"{path.name}: S.No is not 1..{len(df)} without gaps")
    df.insert(0, "round_code", code)
    df.insert(0, "year", year)
    return df


def split_category(raw: str) -> tuple[str, str | None, str]:
    """allotted category -> (parent, sub-category, seat gender)."""
    s = raw.removesuffix(CONVERTED)
    if s == "FW/OP":
        return "TFW", None, "Open"
    if s in SPECIAL:
        return SPECIAL[s], None, "Open"
    m = CAT.match(s)
    if not m or m.group(4) or m.group(3) == "M":
        raise SystemExit(f"unknown allotted category {raw!r}")
    return PARENT[m.group(1)], SUB[m.group(2)], "Female" if m.group(3) == "F" else "Open"


def build(raw: pd.DataFrame, branches: pd.DataFrame) -> pd.DataFrame:
    d = raw.copy()
    for c in ("note", "exam", "eligible_category", "remarks", "opening_jee", "closing_jee",
              "opening_rank", "closing_rank", "opening_score", "closing_score"):
        if c not in d:
            d[c] = ""
    d = d.fillna("")
    # exam: printed only in SL; TR is the qualifying round, the rest JEE
    d["exam"] = d.exam.where(d.exam != "", d.round_code.map(lambda c: "QUALIFYING" if c == "TR" else "ENTRANCE"))
    assert set(d.exam) <= {"ENTRANCE", "QUALIFYING"}, set(d.exam)

    jee_cols = d.opening_jee != ""
    rank_cols = d.opening_rank != ""
    # 2025/26 RF/FU/SR print only the JEE columns; SL 2026 prints both
    both = jee_cols & rank_cols
    assert ((d[both].exam == "QUALIFYING") == (d[both].opening_jee == "0")).all(), \
        "SL 2026: JEE rank 0 should mean a qualifying-exam row"
    use_jee = jee_cols & ~((d.exam == "QUALIFYING") & both)
    d["opening"] = d.opening_jee.where(use_jee, d.opening_rank)
    d["closing"] = d.closing_jee.where(use_jee, d.closing_rank)
    d["rank_basis"] = [
        JEE if ex == "ENTRANCE" else QUAL if rc == "TR" else SLIDE
        for ex, rc in zip(d.exam, d.round_code)]
    d["score_basis"] = [
        None if s == "" else "JEE Main percentile" if ex == "ENTRANCE" else "Qualifying-exam percentage"
        for s, ex in zip(d.opening_score, d.exam)]

    code_key = {re.sub(r"\s", "", c): c for c in branches.code}
    d["branch_code"] = d.branch.map(lambda b: code_key.get(re.sub(r"\s", "", b)))
    unknown = sorted(set(d.branch[d.branch_code.isna()]))
    if unknown:
        raise SystemExit(f"unknown branch codes {unknown} — add them to codemaps/branch_codes.csv")
    bname = dict(zip(branches.code, branches.branch.replace("", None)))

    cat = d.category.map(split_category)
    for e in set(d.eligible_category) - {""}:
        m = CAT.match(e)
        if not m:
            raise SystemExit(f"unknown eligible category {e!r}")

    itype = d.institute_type.str.upper()
    if set(itype) - set(INSTITUTE_TYPE):
        raise SystemExit(f"unknown institute types {set(itype) - set(INSTITUTE_TYPE)}")
    if set(d.domicile) - set(QUOTA):
        raise SystemExit(f"unknown domicile codes {set(d.domicile) - set(QUOTA)}")
    year_m = d.institute.str.extract(r"\((\d{4})\)")[0]

    out = pd.DataFrame({
        "year": d.year.astype(int),
        "round_code": d.round_code,
        "round": d.round_code.map(lambda c: ROUNDS[c][0]),
        "round_order": d.round_code.map(lambda c: ROUNDS[c][1]),
        "institute_raw": d.institute,
        "institute": d.institute.str.replace(r"\s*\(\d{4}\)", "", regex=True).str.replace("*", "")
                                .str.strip(" ,"),
        "established_year": pd.to_numeric(year_m).astype("Int64"),
        "institute_type_raw": d.institute_type,
        "institute_type": itype.map(INSTITUTE_TYPE),
        "branch_code": d.branch_code,
        "branch": d.branch_code.map(bname),
        "tfw": d.fw == "Y",
        "exam": d.exam,
        "eligible_category_raw": d.eligible_category.replace("", None),
        "category_raw": d.category,
        "parent_category": cat.map(lambda x: x[0]),
        "sub_category": cat.map(lambda x: x[1]),
        "seat_gender": cat.map(lambda x: x[2]),
        "after_conversion": d.category.str.endswith(CONVERTED),
        "domicile_raw": d.domicile,
        "quota": d.domicile.map(QUOTA),
        "rank_basis": d.rank_basis,
        "opening_rank": pd.to_numeric(d.opening, errors="raise").astype(float),
        "closing_rank": pd.to_numeric(d.closing, errors="raise").astype(float),
        "score_basis": d.score_basis,
        "opening_score": pd.to_numeric(d.opening_score.replace("", None)).astype(float),
        "closing_score": pd.to_numeric(d.closing_score.replace("", None)).astype(float),
        "total_allotted": pd.to_numeric(d.total_allotted, errors="raise").astype(int),
        "note": d.note.map(note_of),
        "remarks": d.remarks.replace("", None),
    })
    return out


def note_of(raw: str) -> str | None:
    """The national-player column: blank, or a wrapped 'MERIT AFTER 10% WEIGHTAGE'."""
    if not raw:
        return None
    if re.sub(r"\s", "", raw) == "MERITAFTER10%WEIGHTAGE":
        return "MERIT AFTER 10% WEIGHTAGE"
    raise SystemExit(f"unknown national-player note {raw!r}")


# SL 2024-25 splits a cell by remarks (CHANGE / NO CHANGE); RF/FU print a
# national player's weightage-adjusted rank as its own row (note).
GRAIN = ["year", "round_code", "institute_raw", "branch_code", "tfw", "exam",
         "eligible_category_raw", "category_raw", "domicile_raw", "remarks", "note"]


def check(o: pd.DataFrame) -> None:
    dup = o.duplicated(GRAIN).sum()
    assert dup == 0, f"{dup} duplicate grain rows"
    assert (o.tfw == (o.category_raw == "FW/OP")).all(), "FW seat <-> FW/OP category mismatch"
    assert ((o.domicile_raw == "") == (o.institute_type == "Private")).all(), \
        "blank domicile must mean a private institute"
    assert (o.opening_rank <= o.closing_rank).all(), "opening rank after closing rank"
    assert (o.opening_rank >= 1).all(), "rank below 1"
    s = o.opening_score.notna()
    assert (o[s].opening_score >= o[s].closing_score).all(), "opening score below closing score"
    assert o[o.rank_basis == JEE].closing_rank.max() < 2_000_000, "JEE rank out of range"
    assert o[o.rank_basis == QUAL].closing_rank.max() < 50_000, "qualifying merit rank out of range"
    assert o[o.rank_basis == SLIDE].closing_rank.max() < 5_000, "sliding-list position out of range"
    assert (o.total_allotted >= 1).all(), "row with no one allotted"
    # an institute keeps one type within a year
    t = o.groupby(["year", "institute_raw"]).institute_type.nunique()
    assert (t == 1).all(), f"institute type changes within a year: {list(t[t > 1].index)[:3]}"
    # dropping the '(year)' suffix must not merge two printed names in a file
    n = o.groupby(["year", "round_code", "institute"]).institute_raw.nunique()
    assert (n == 1).all(), f"institute names collide without the year: {list(n[n > 1].index)[:3]}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    fetch_raw()
    branches = pd.read_csv(CODEMAPS / "branch_codes.csv", dtype=str, keep_default_na=False)
    # pdfplumber is slow (~800 pages); one process per PDF
    with ProcessPoolExecutor() as ex:
        frames = list(ex.map(parse_pdf, [rf.local_path for rf in RAW_FILES],
                             [rf.year for rf in RAW_FILES], [rf.code for rf in RAW_FILES]))
    for rf, df in zip(RAW_FILES, frames):
        print(f"  {rf.name}: {len(df):,} rows")
    out = build(pd.concat(frames, ignore_index=True), branches)
    check(out)
    print(f"mpdte_fact_cutoffs: {len(out):,} rows, {out.institute.nunique()} institutes, "
          f"{out.branch_code.nunique()} branch codes, years {sorted(int(y) for y in out.year.unique())}")
    print("  rank_basis:", out.rank_basis.value_counts().to_dict())
    print("  quota:", out.quota.value_counts().to_dict())
    print("  parent_category:", out.parent_category.value_counts().to_dict())
    print("  branch unknown (code not in DTE's list):", int(out.branch.isna().sum()), "rows")
    if args.dry_run:
        return
    t = TABLES[0]
    CLEAN.mkdir(parents=True, exist_ok=True)
    out.to_parquet(t.local_path, index=False)
    print(f"  wrote {t.local_path.relative_to(CLEAN.parent)}")


if __name__ == "__main__":
    main()
