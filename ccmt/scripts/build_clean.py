#!/usr/bin/env python3
"""
Build ccmt_fact_cutoffs from the official CCMT OR-CR files (raw/).

One row per year x round x institute x programme x group x category x pwd that
had at least one allotment, with the max and min GATE score allotted.

Inputs (see sources.py):
- 2021-2026 OR-CR API JSON. Envelope is {"d": "<json string>"}: decode twice.
  The fields are misnamed: OpeningRank holds the MAX GATE score and
  ClosingRank the MIN GATE score (ColumnDetails captions say so, and the
  build asserts those captions). Scores are GATE scores on the 0-1000 scale.
- 2021 special rounds (the 2021 API stops at Round 3): three wide text PDFs,
  one MAX/MIN column pair per category, '0 0' = no allotment. Special Round 2
  clips long names in the cell ("Defence Institute of Advanced Technology
  (Deemed to be"), so names are resolved through the printed institute code
  and programme id to the longest spelling of that code across the three PDFs;
  every clipped spelling must be a prefix of it.
- 2026 seat matrix: 'Name-(201999)' cells give the CCMT institute code.

Quirks handled here:
- group: 'G1' and 'Group 1' both occur (by year and round) -> group_no 1;
  group_raw keeps the label.
- category: 2021 says 'OBC' / 'OBC-PwD', 2022+ 'OBC-NCL' / 'OBC-NCL-PwD';
  PwD is a suffix ('OPEN-PwD'; PDF headers 'Open(Pwd)', 'OBC-NCL (PwD)').
  -> category in OPEN / EWS / OBC-NCL / SC / ST + pwd boolean; category_raw
  keeps the printed code.
- institute names carry embedded \\r\\n and stray spaces (NITTTR Bhopal,
  'IIIT , Kalyani'): whitespace collapsed, ' ,' -> ','. institute_name is then
  the spelling of the latest year for that institute code, so a renamed
  institute (NIFFT -> NIAMT Ranchi, IIIT Srirangam -> IIIT Tiruchirappalli)
  reads the same in every year; institute_name_raw keeps the printed text.
- programme names: whitespace collapsed only (trailing / doubled spaces).
- 2025 Special Round 2 is published twice: 891 byte-identical rows dropped
  (count printed). Anything still sharing the grain after that fails the build.

Checks: every input matches its sha256; JSON captions as expected; PDF row
count == the number of code-led text lines; scores integer, 0 < min <= max
<= 1000; every round / group / category known; name-derived institute_type
agrees with the code series (2xx NIT, 232999 IIEST, 3xx IIIT, 4xx other);
unique grain.

Usage:
  python3 scripts/build_clean.py            # parse + write parquet
  python3 scripts/build_clean.py --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import CLEAN, GCS_BUCKET, RAW_FILES, TABLES, RawFile

ROUND_ORDER = {
    "Round 1": 1, "Round 2": 2, "Round 3": 3,
    "Special Round 1": 4, "Special Round 2": 5,
    "National Spot Round": 6,
    "Special Round 3 cum National Spot Round": 6,   # 2021's last round
}
CATEGORIES = {"OPEN", "EWS", "OBC-NCL", "SC", "ST"}
CAPTIONS = {"RoundName": "Round", "InstituteName": "Institute", "ProgramName": "PG Program",
            "groupName": "Group", "Category": "Category",
            "OpeningRank": "Max GATE Score", "ClosingRank": "Min GATE Score"}
# Same institute, older spelling with no code of its own in any input.
ALIASES = {"Shri Mata Vaishno Devi University, Katra": "Shri Mata Vaishno Devi University, Katra, J&K"}


def ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def clean_name(s: str) -> str:
    return ws(s).replace(" ,", ",")


# ─── inputs ──────────────────────────────────────────────────────────────────

def fetch_raw() -> None:
    """Pull any missing input from GCS (canonical), then verify every hash."""
    missing = [f for f in RAW_FILES if not f.local_path.exists()]
    if missing:
        from google.cloud import storage
        bucket = storage.Client().bucket(GCS_BUCKET)
        for f in missing:
            f.local_path.parent.mkdir(parents=True, exist_ok=True)
            bucket.blob(f.gcs_path).download_to_filename(str(f.local_path))
            print(f"  fetched {f.path} from GCS")
    for f in RAW_FILES:
        got = hashlib.sha256(f.local_path.read_bytes()).hexdigest()
        if got != f.sha256:
            raise SystemExit(f"{f.path}: sha256 {got} != pinned {f.sha256}")


def parse_json(f: RawFile) -> pd.DataFrame:
    inner = json.loads(json.loads(f.local_path.read_text(encoding="utf-8"))["d"])
    caps = {c["baseColumns"]: c["captionColumns"] for c in inner["ColumnDetails"]}
    if caps != CAPTIONS:
        raise SystemExit(f"{f.path}: column captions changed: {caps}")
    board = inner["CounsellingDetail"][0]["boardName"]
    if board != f"CCMT Counselling {f.year}":
        raise SystemExit(f"{f.path}: board {board!r}")
    df = pd.DataFrame(inner["CounsellingData"])
    df = df.rename(columns={"RoundName": "round", "InstituteName": "institute_name_raw",
                            "ProgramName": "program_name_raw", "groupName": "group_raw",
                            "Category": "category_raw", "OpeningRank": "max_raw",
                            "ClosingRank": "min_raw"})[
        ["round", "institute_name_raw", "program_name_raw", "group_raw", "category_raw", "max_raw", "min_raw"]]
    df.insert(0, "year", f.year)
    df["institute_code"] = None
    df["source_url"] = f.url
    return df


def parse_pdf(f: RawFile) -> list[tuple]:
    """Wide special-round PDF -> its data rows, as printed."""
    import pdfplumber

    rows, header, code_lines = [], None, 0
    with pdfplumber.open(f.local_path) as pdf:
        for page in pdf.pages:
            code_lines += sum(bool(re.match(r"^\s*\d{6}\s", ln)) for ln in (page.extract_text() or "").splitlines())
            for table in page.extract_tables():
                for r in table:
                    if len(r) != 25:
                        raise SystemExit(f"{f.path}: row with {len(r)} cells: {r}")
                    first = (r[0] or "").strip()
                    if first.lower() in ("instiute code", "instituteid"):
                        header = [ws(c) for c in r[5::2]]
                    elif re.fullmatch(r"\d{6}", first):
                        if header is None:
                            raise SystemExit(f"{f.path}: data row before any header")
                        rows.append((f, first, ws(r[1] or ""), (r[2] or "").strip(), ws(r[3] or ""),
                                     (r[4] or "").strip(), header, r[5:]))
                    elif any((c or "").strip() not in ("", "max", "min", "MAX", "MIN") for c in r):
                        raise SystemExit(f"{f.path}: unrecognised row {r}")
    if len(rows) != code_lines:
        raise SystemExit(f"{f.path}: {len(rows)} table rows but {code_lines} code-led text lines")
    return rows


def pdf_frame(files: list[RawFile], json_names: pd.DataFrame) -> pd.DataFrame:
    """All special-round PDFs -> one row per (row, category) with an allotment.

    Names are resolved through the codes ACROSS the three PDFs (Special Round 2
    clips some programmes that only it prints in full elsewhere), then checked
    against the JSON names so a still-clipped name fails the build.
    """
    rows = [r for f in files for r in parse_pdf(f)]
    inst, prog = {}, {}
    for _, code, iname, pid, pname, *_ in rows:
        for d, k, v in ((inst, code, iname), (prog, (code, pid), pname)):
            if len(v) > len(d.get(k, "")):
                d[k] = v
    out = []
    for f, code, iname, pid, pname, gid, header, vals in rows:
        if not inst[code].startswith(iname) or not prog[(code, pid)].startswith(pname):
            raise SystemExit(f"{f.path}: {code}/{pid}: printed name is not a prefix of the full name")
        nums = [int(v) for v in vals]   # raises on anything non-numeric
        for cat, mx, mn in zip(header, nums[0::2], nums[1::2]):
            if mx == 0 and mn == 0:
                continue                       # '0 0' = no allotment
            if mx == 0 or mn == 0:
                raise SystemExit(f"{f.path}: {code}/{pid}/{cat}: one-sided zero {mx}/{mn}")
            out.append({"year": f.year, "round": f.round, "institute_name_raw": iname,
                        "institute_full": inst[code], "program_name_raw": prog[(code, pid)],
                        "group_raw": gid, "category_raw": cat, "max_raw": str(mx),
                        "min_raw": str(mn), "institute_code": code, "source_url": f.url})
    for f in files:
        n_rows = sum(r[0] is f for r in rows)
        print(f"    {f.path}: {n_rows} rows -> {sum(o['source_url'] == f.url for o in out)} allotted cells")

    # a resolved name that is still a strict prefix of a JSON name at the same
    # institute was clipped in every PDF that printed it: fail, don't guess
    known = json_names.assign(i=json_names.i.map(clean_name), p=json_names.p.map(ws)).drop_duplicates()
    for (i, p) in {(clean_name(inst[c]), prog[(c, pid)]) for _, c, _, pid, *_ in rows}:
        longer = known[(known.i == i) & known.p.str.startswith(p) & (known.p != p)].p.unique()
        if len(longer) and p not in set(known[known.i == i].p):
            raise SystemExit(f"PDF programme {p!r} at {i!r} looks clipped; JSON has {list(longer)}")
    return pd.DataFrame(out)


def seat_matrix_codes(f: RawFile) -> dict[str, str]:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(f.local_path.read_text(encoding="utf-8"), "html.parser")
    codes: dict[str, set] = {}
    for td in soup.find_all("td"):
        m = re.fullmatch(r"(.*)-\((\d{6})\)", ws(td.get_text(" ")))
        if m:
            codes.setdefault(clean_name(m.group(1)), set()).add(m.group(2))
    if any(len(v) > 1 for v in codes.values()):
        raise SystemExit(f"{f.path}: a name with two codes: {codes}")
    return {k: next(iter(v)) for k, v in codes.items()}


# ─── labels ──────────────────────────────────────────────────────────────────

def split_category(raw: str) -> tuple[str, bool]:
    m = re.fullmatch(r"(OPEN|EWS|OBC-NCL|OBC|SC|ST)\s*(?:-\s*PWD|\(\s*PWD\s*\))?", ws(raw).upper())
    if not m:
        raise SystemExit(f"unknown category {raw!r}")
    cat = "OBC-NCL" if m.group(1) == "OBC" else m.group(1)
    return cat, "PWD" in raw.upper()


def group_no(raw: str) -> int:
    m = re.fullmatch(r"(?:G|Group\s*)(\d)", raw.strip())
    if not m:
        raise SystemExit(f"unknown group {raw!r}")
    return int(m.group(1))


def type_from_name(name: str) -> str:
    if name.startswith("Indian Institute of Engineering Science and Technology"):
        return "IIEST"
    if re.search(r"\bNational Institute of Technology\b", name):
        return "NIT"
    if re.search(r"\bIndian Institute of Information Technology\b", name):
        return "IIIT"
    return "other"   # GFTIs, central universities, NIELIT, DIAT, IIST, NITTTR, the two state IIITs …


def type_from_code(code: str) -> str:
    if code == "232999":
        return "IIEST"
    return {"2": "NIT", "3": "IIIT"}.get(code[0], "other")


# ─── build ───────────────────────────────────────────────────────────────────

def build() -> pd.DataFrame:
    js = pd.concat([parse_json(f) for f in RAW_FILES if f.role == "orcr_json"], ignore_index=True)
    pdfs = pdf_frame([f for f in RAW_FILES if f.role == "orcr_pdf"],
                     js[["institute_name_raw", "program_name_raw"]].set_axis(["i", "p"], axis=1))
    df = pd.concat([js, pdfs], ignore_index=True)

    # 1. byte-identical rows (2025 Special Round 2 is published twice)
    raw_cols = ["year", "round", "institute_name_raw", "program_name_raw", "group_raw",
                "category_raw", "max_raw", "min_raw"]
    dup = df.duplicated(raw_cols)
    if dup.any():
        for (y, r), n in df[dup].groupby(["year", "round"]).size().items():
            print(f"    dropped {n:,} byte-identical rows: {y} {r}")
    df = df[~dup].copy()

    # 2. institute codes: 2026 seat matrix + 2021 PDFs, keyed by cleaned name
    sm = next(f for f in RAW_FILES if f.role == "seat_matrix")
    code_by_name = seat_matrix_codes(sm)
    pdf_codes = df[df.institute_code.notna()].groupby("institute_full").institute_code.unique()
    for name, codes in pdf_codes.items():
        name = clean_name(name)
        if len(codes) != 1 or code_by_name.setdefault(name, codes[0]) != codes[0]:
            raise SystemExit(f"code conflict for {name!r}: {codes} vs {code_by_name.get(name)}")
    # PDF rows carry the code-resolved full name; JSON rows the printed one
    full = df.institute_full.fillna(df.institute_name_raw).map(clean_name).replace(ALIASES)
    df["institute_code"] = full.map(code_by_name)
    uncoded = sorted(set(full[df.institute_code.isna()]))
    print(f"    institutes without a CCMT code in any input ({len(uncoded)}): {uncoded}")

    # canonical name = the latest year's spelling for that code
    names = pd.DataFrame({"code": df.institute_code, "name": full, "year": df.year}).dropna()
    names = names[names.year == names.groupby("code").year.transform("max")].drop_duplicates(["code", "name"])
    if names.code.duplicated().any():
        raise SystemExit(f"codes with two spellings in their latest year:\n{names[names.code.duplicated(keep=False)]}")
    df["institute_name"] = df.institute_code.map(names.set_index("code").name).fillna(full)

    # 3. institute type from the name, checked against the official code series
    df["institute_type"] = df.institute_name.map(type_from_name)
    coded = df.dropna(subset=["institute_code"]).drop_duplicates("institute_code")
    bad = coded[coded.institute_type != coded.institute_code.map(type_from_code)]
    if len(bad):
        raise SystemExit(f"name-derived type disagrees with code series:\n"
                         f"{bad[['institute_code', 'institute_name', 'institute_type']].to_string()}")

    # 4. labels
    cat = df.category_raw.map(split_category)
    unknown_rounds = set(df["round"]) - set(ROUND_ORDER)
    if unknown_rounds:
        raise SystemExit(f"unknown rounds {unknown_rounds}")
    out = pd.DataFrame({
        "year": df.year.astype("int64"),
        "round": df["round"],
        "round_order": df["round"].map(ROUND_ORDER).astype("int64"),
        "institute_code": df.institute_code,
        "institute_name": df.institute_name,
        "institute_name_raw": df.institute_name_raw,
        "institute_type": df.institute_type,
        "program_name": df.program_name_raw.map(ws),
        "group_no": df.group_raw.map(group_no).astype("int64"),
        "group_raw": df.group_raw,
        "category": cat.map(lambda x: x[0]),
        "category_raw": df.category_raw,
        "pwd": cat.map(lambda x: x[1]).astype(bool),
        "max_gate_score": pd.to_numeric(df.max_raw.str.strip(), errors="raise").astype("int64"),
        "min_gate_score": pd.to_numeric(df.min_raw.str.strip(), errors="raise").astype("int64"),
        "source_url": df.source_url,
    })
    return out.sort_values(["year", "round_order", "institute_name", "program_name",
                            "group_no", "category", "pwd"]).reset_index(drop=True)


def check(out: pd.DataFrame) -> None:
    grain = list(TABLES[0].grain)
    conflicts = out[out.duplicated(grain, keep=False)]
    if len(conflicts):
        raise SystemExit(f"{len(conflicts)} rows share a grain key:\n{conflicts.sort_values(grain).to_string()}")
    assert set(out.category) <= CATEGORIES, set(out.category)
    assert ((out.min_gate_score > 0) & (out.min_gate_score <= out.max_gate_score)
            & (out.max_gate_score <= 1000)).all(), "score out of range or min > max"
    assert out.notna().drop(columns="institute_code").all().all(), "unexpected NULL"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    fetch_raw()
    out = build()
    check(out)
    t = TABLES[0]
    print(f"{t.bq_name}: {len(out):,} rows, {out.institute_name.nunique()} institutes, "
          f"scores {out.min_gate_score.min()}-{out.max_gate_score.max()}")
    print(out.pivot_table(index="year", columns="round_order", values="round", aggfunc="size",
                          fill_value=0).assign(total=lambda d: d.sum(axis=1)).to_string())
    if args.dry_run:
        return
    CLEAN.mkdir(parents=True, exist_ok=True)
    out.to_parquet(t.local_path, index=False)
    print(f"  wrote {t.local_path.relative_to(CLEAN.parent)}")


if __name__ == "__main__":
    main()
