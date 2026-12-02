#!/usr/bin/env python3
"""Build exams_fact_participation from the archived releases + transcriptions.

  python3 scripts/build_clean.py [--offline]

1. Downloads every archived release named in sources/manifest.csv into raw/
   (skipped when the cached copy's sha256 already matches) and refuses a file
   whose sha256 differs from the manifest.
2. Reads sources/figures/<exam>.csv: one row per number printed in a release.
3. Checks, and stops on any failure:
   - every number is present on the page it is attributed to (pdftotext for a
     text PDF; tesseract OCR for a scanned one, where a miss is reported, not
     fatal, because OCR misreads digits — those pages were read by eye);
   - gender parts (Female + Male + Third gender) sum to the printed All;
   - category parts sum to the printed category All, with PwD either a
     subset ("of which") column or a part of the partition — whichever the
     release's own arithmetic shows; anything else fails;
   - mode parts (Offline + Online) sum to the printed mode All;
   - one preferred row per fact when two releases (or two tables in one
     release) print the same figure; disagreements are listed.
4. Writes clean/exams_fact_participation.parquet.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import (CLEAN, COVERAGE_CSV, EXAMS, FIGURES, IMAGE_PAGES, GENDER_PARTS, GENDERS, PCT_BASES, RAW, STAGES, TABLES,
                     manifest, releases)

KEY = ["exam", "exam_year", "session", "paper", "stage", "merit_list", "gender", "category", "mode", "pct_basis"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(rel, man, offline: bool) -> Path:
    m = man.get(rel.release_id)
    if not m:
        raise SystemExit(f"{rel.release_id}: not in sources/manifest.csv — run archive_releases.py")
    p = rel.local_path
    if not (p.exists() and sha256(p) == m["sha256"]):
        if offline:
            raise SystemExit(f"{rel.release_id}: no verified local copy at {p} (--offline)")
        p.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["gcloud", "storage", "cp", m["archive_uri"], str(p)], check=True, capture_output=True)
    if sha256(p) != m["sha256"]:
        raise SystemExit(f"{rel.release_id}: {p} sha256 does not match the manifest")
    return p


_text_cache: dict[tuple[str, int], str] = {}
OCR_PAGES: set[tuple[str, int]] = set()


def pdf_text(path: Path, page: int) -> str:
    return subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(path), "-"],
                          capture_output=True, text=True, check=True).stdout


def page_text(rel, path: Path, page: int) -> str:
    key = (rel.release_id, page)
    if key in _text_cache:
        return _text_cache[key]
    if path.suffix == ".html":
        txt = re.sub(r"<[^>]+>", " ", path.read_text(errors="ignore"))
    elif rel.scanned or key in IMAGE_PAGES or not pdf_text(path, page).strip():   # scan, or an image table in a text PDF
        OCR_PAGES.add(key)
        cache = path.with_name(f"{path.stem}.p{page}.ocr.txt")
        if not cache.exists():
            png = path.with_name(f"{path.stem}.p{page}")
            subprocess.run(["pdftoppm", "-r", "300", "-f", str(page), "-l", str(page), "-png", "-singlefile", str(path), str(png)],
                           check=True)
            out = subprocess.run(["tesseract", f"{png}.png", "-", "--psm", "6"], capture_output=True, text=True, check=True).stdout
            cache.write_text(out)
            Path(f"{png}.png").unlink()
        txt = cache.read_text()
    else:
        txt = pdf_text(path, page)
    _text_cache[key] = txt
    return txt


def on_page(value: str, text: str) -> bool:
    flat = re.sub(r"(?<=\d),(?=\d{2,3}\b)", "", text)   # 1,23,456 / 1,234,567 -> plain digits
    v = value.rstrip("0").rstrip(".") if "." in value else value
    return re.search(rf"(?<![\d.])0*{re.escape(v)}(?![\d])", flat) is not None


def load_figures(rels) -> pd.DataFrame:
    frames = []
    for f in sorted(FIGURES.glob("*.csv")):
        df = pd.read_csv(f, dtype=str, keep_default_na=False)
        df["source_csv"] = f.name
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    for col in ["exam_year", "pct", "pct_basis", "superseded", "sum_exempt", "merit_list"]:   # optional columns
        df[col] = df[col].fillna("") if col in df else ""
    bad = sorted(set(df.release_id) - set(rels))
    if bad:
        raise SystemExit(f"figures name unknown release_id(s): {bad}")
    df["exam"] = df.release_id.map(lambda r: rels[r].exam)
    df["exam_year"] = [int(y) if y else rels[r].exam_year for y, r in zip(df.exam_year, df.release_id)]
    for col, allowed in [("stage", STAGES), ("gender", GENDERS), ("pct_basis", PCT_BASES)]:
        bad = sorted(set(df[col]) - set(allowed))
        if bad:
            raise SystemExit(f"{col}: values outside {allowed}: {bad}")
    if ((df.n == "") & (df.pct == "")).any() or ((df.n != "") & (df.pct != "")).any():
        raise SystemExit("each row needs exactly one of n / pct")
    if ((df.pct != "") & (df.pct_basis == "")).any():
        raise SystemExit("a pct row needs pct_basis")
    df["n"] = pd.to_numeric(df.n.replace("", None)).astype("Int64")
    df["pct"] = pd.to_numeric(df.pct.replace("", None)).astype("Float64")
    df["page"] = df.page.astype(int)
    df["superseded"] = df.superseded == "1"
    df["sum_exempt"] = df.sum_exempt == "1"
    return df


def check_pages(df, rels, paths) -> list[str]:
    fails, ocr_miss = [], []
    for i, r in df.iterrows():
        rel = rels[r.release_id]
        val = str(r.n) if pd.notna(r.n) else f"{r.pct:g}"
        dash = re.search(r"printed '(.)'", r.note)
        if dash and r.n == 0:   # a dash / underscore cell transcribed as 0
            val = dash.group(1)
            if val in page_text(rel, paths[r.release_id], r.page):
                continue
        if not on_page(val, page_text(rel, paths[r.release_id], r.page)):
            (ocr_miss if (r.release_id, r.page) in OCR_PAGES else fails).append(f"{r.release_id} p{r.page} {r.stage}/{r.gender}/{r.category}: {val}")
    if ocr_miss:
        print(f"  note: {len(ocr_miss)} numbers on scanned pages not matched by OCR (read by eye; sums still checked):")
        for m in ocr_miss:
            print(f"        {m}")
    return [f"not on page: {m}" for m in fails]


def check_sums(df) -> tuple[list[str], dict]:
    fails, pwd_role, exempt = [], {}, []
    cnt = df[df.n.notna()]
    base = ["release_id", "table_label", "exam_year", "session", "paper", "stage", "merit_list"]
    # gender parts -> All
    for k, g in cnt.groupby(base + ["category", "mode"]):
        tot = g[g.gender == "All"].n
        parts = g[g.gender.isin(GENDER_PARTS)].n
        if len(tot) > 1:
            fails.append(f"two gender totals {k}")
        elif len(tot) == 1 and len(parts) >= 2 and parts.sum() != tot.iloc[0]:
            (exempt if g.sum_exempt.any() else fails).append(f"gender parts {parts.sum()} != All {tot.iloc[0]} at {k}")
    # category parts -> All
    for k, g in cnt.groupby(base + ["gender", "mode"]):
        tot = g[g.category == "All"].n
        parts = g[~g.category.isin(["All", "PwD"])].n
        pwd = g[g.category == "PwD"].n
        if len(tot) != 1 or len(parts) < 2:
            continue
        t, s = tot.iloc[0], parts.sum()
        if len(pwd) and pwd.iloc[0] == 0:
            role = None              # a zero PwD cell cannot tell subset from partition
            if s != t:
                fails.append(f"category parts {s} != All {t} at {k}")
                continue
        elif s == t:
            role = "subset" if len(pwd) else None
        elif len(pwd) and s + pwd.iloc[0] == t:
            role = "partition"
        else:
            (exempt if g.sum_exempt.any() else fails).append(f"category parts {s} (+PwD {pwd.sum() if len(pwd) else 0}) != All {t} at {k}")
            continue
        if role:
            pwd_role[(k[0], k[1])] = pwd_role.get((k[0], k[1]), set()) | {role}
    # mode parts -> All
    for k, g in cnt.groupby(base + ["gender", "category"]):
        tot = g[g["mode"] == "All"].n
        parts = g[g["mode"] != "All"].n
        if len(tot) == 1 and len(parts) >= 2 and parts.sum() != tot.iloc[0]:
            fails.append(f"mode parts {parts.sum()} != All {tot.iloc[0]} at {k}")
    for k, roles in pwd_role.items():
        if len(roles) > 1:
            fails.append(f"PwD both subset and partition within {k}")
    if exempt:
        print(f"  {len(exempt)} sum check(s) fail on a row flagged sum_exempt (a printed table that does not add up; see its note):")
        for e in exempt:
            print(f"        {e}")
    return fails, {k: next(iter(v)) for k, v in pwd_role.items()}


def choose_preferred(df, rels) -> tuple[pd.Series, list[str]]:
    """One preferred row per fact. Own-year release beats a later release's
    comparison column; then the latest release; a row marked superseded loses."""
    pref = pd.Series(False, index=df.index)
    notes = []
    for k, g in df.groupby(KEY, dropna=False):
        cand = g[~g.superseded] if (~g.superseded).any() else g
        own = cand[cand.release_id.map(lambda r: rels[r].exam_year) == cand.exam_year]
        pool = own if len(own) else cand
        pool = pool.assign(_d=pool.release_id.map(lambda r: rels[r].release_date)).sort_values("_d")
        last = pool[pool.release_id == pool.release_id.iloc[-1]]
        if len(last) > 1:   # the same total printed in two tables of one release
            if last.n.nunique(dropna=False) > 1 or last.pct.nunique(dropna=False) > 1:
                raise SystemExit(f"one release prints two values for {k} and neither row is superseded:\n"
                                 f"{last[['release_id', 'table_label', 'n', 'pct']]}")
            last = last.sort_values(["page", "table_label"])
        pref[last.index[0]] = True
        vals = g.n.dropna().unique() if g.n.notna().any() else g.pct.dropna().unique()
        if len(vals) > 1:
            notes.append(f"{dict(zip(KEY, k))}: " + "; ".join(f"{r.release_id} [{r.table_label}] = {r.n if pd.notna(r.n) else r.pct}" for _, r in g.iterrows()))
    return pref, notes


COVERAGE_STATUSES = {"by_gender", "pct_only", "total_only", "not_published", "not_applicable"}


def check_coverage(df) -> list[str]:
    """sources/coverage.csv says, for every release x exam year x stage, whether
    the release prints it by gender. It must agree with the transcriptions."""
    cov = pd.read_csv(COVERAGE_CSV, dtype=str, keep_default_na=False)
    cov["exam_year"] = cov.exam_year.astype(int)
    fails = [f"coverage status {s!r}" for s in set(cov.status) - COVERAGE_STATUSES]
    fails += [f"coverage stage {s!r}" for s in set(cov.stage) - set(STAGES)]
    k = ["release_id", "exam_year", "stage"]
    if cov.duplicated(k).any():
        fails.append(f"coverage duplicates: {cov[cov.duplicated(k)][k].values.tolist()}")
    st = dict(zip(map(tuple, cov[k].values), cov.status))
    female = df[df.gender == "Female"]
    for key, g in df.groupby(k):
        if key not in st:
            fails.append(f"coverage has no row for {key}")
    for key, s in st.items():
        g = female[(female.release_id == key[0]) & (female.exam_year == key[1]) & (female.stage == key[2])]
        if s == "by_gender" and not g.n.notna().any():
            fails.append(f"coverage says by_gender but no Female count: {key}")
        if s == "pct_only" and not (g.pct.notna().any() and g.n.isna().all()):
            fails.append(f"coverage says pct_only but rows disagree: {key}")
        if s not in ("by_gender", "pct_only") and len(g):
            fails.append(f"coverage says {s} but Female rows exist: {key}")
    return fails


def cut_of(r) -> str:
    dims = [d for d, v in [("gender", r.gender), ("category", r.category), ("mode", r["mode"])] if v != "All"]
    if r.merit_list:
        dims.append("merit_list")
    return "_x_".join(dims) if dims else "total"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="use cached raw/ files only")
    a = ap.parse_args()
    rels, man = releases(), manifest()
    df = load_figures(rels)
    used = sorted(df.release_id.unique())
    paths = {rid: fetch(rels[rid], man, a.offline) for rid in used}
    print(f"exams: {len(df)} transcribed figures from {len(used)} releases")

    fails = check_pages(df, rels, paths)
    sum_fails, pwd_role = check_sums(df)
    fails += sum_fails
    fails += check_coverage(df)
    if fails:
        print("\n".join(f"  FAIL {f}" for f in fails))
        raise SystemExit(f"{len(fails)} check(s) failed")
    pref, disagreements = choose_preferred(df, rels)
    if disagreements:
        print(f"  {len(disagreements)} fact(s) printed with different values in different places (preferred row kept, all rows loaded):")
        for d in disagreements:
            print(f"    {d}")

    out = pd.DataFrame({
        "exam": df.exam,
        "exam_name": df.exam.map(EXAMS),
        "exam_year": df.exam_year.astype("int64"),
        "session": df.session,
        "paper": df.paper,
        "stage": df.stage,
        "merit_list": df.merit_list.replace("", None),
        "gender": df.gender,
        "category": df.category,
        "mode": df["mode"],
        "cut": df.apply(cut_of, axis=1),
        "n": df.n,
        "pct": df.pct,
        "pct_basis": df.pct_basis.replace("", None),
        "is_preferred": pref,
        "pwd_is_subset": [
            (pwd_role.get((r.release_id, r.table_label)) == "subset") if r.category == "PwD" else None
            for r in df.itertuples()],
        "release_id": df.release_id,
        "issuing_body": df.release_id.map(lambda r: rels[r].issuing_body),
        "release_title": df.release_id.map(lambda r: rels[r].title),
        "release_date": pd.to_datetime(df.release_id.map(lambda r: rels[r].release_date)).dt.date,
        "source_url": df.release_id.map(lambda r: rels[r].source_url or None),
        "archive_uri": df.release_id.map(lambda r: man[r]["archive_uri"]),
        "archive_sha256": df.release_id.map(lambda r: man[r]["sha256"]),
        "source_page": df.page.astype("int64"),
        "source_table": df.table_label,
        "note": df.note.replace("", None),
    })
    out["pwd_is_subset"] = out.pwd_is_subset.astype("boolean")
    dupe = out.duplicated(["release_id", "source_table"] + KEY[1:], keep=False)
    if dupe.any():
        raise SystemExit(f"duplicate grain rows:\n{out[dupe]}")
    CLEAN.mkdir(exist_ok=True)
    t = TABLES[0]
    out.sort_values(["exam", "exam_year", "release_id", "source_page", "stage", "category", "gender"]).to_parquet(t.local_path, index=False)
    print(f"✓ all page and sum checks pass → {t.local_path.relative_to(CLEAN.parent)} ({len(out):,} rows, {int(out.is_preferred.sum()):,} preferred)")
    print(out[out.is_preferred].groupby(["exam", "exam_year"]).size().to_string())


if __name__ == "__main__":
    main()
