#!/usr/bin/env python3
"""
Parse the JAC Delhi OR-CR PDFs into jacdelhi_fact_cutoffs.

One row per (year, round, institute, programme, quota, category) seat bucket,
plus IIIT-Delhi's 'With Bonus' list as its own rows. What the PDFs print, and
how it is labelled:

- Only a CLOSING rank is printed (the JEE Main CRL of the last candidate
  admitted). opening_rank is always NULL; it is kept so the table lines up
  with jacchd / josaa.
- Category codes are CCSSR (brochure 3.4): category GN/EW/OB/SC/ST,
  sub-category GN (none) / GL (female-only supernumerary) / PD (PwD) /
  CW (Defence) / KM (Kashmiri Migrant) / SG (Single Girl Child), region
  D (Delhi) / O (Outside Delhi). IIIT-Delhi 2026 uses its own scheme
  (OP/BC + NO/DF/PH + HS/OS). DTU 2024 heads its columns General/EWS/...
  under a region heading. All are kept verbatim in category_raw.
- Defence cut-offs carry the priority group of the last admitted candidate,
  '(VI)' or '(V(vii))' -> defence_priority.
- Some PDFs print one cut-off for a whole sub-category across programmes,
  naming the branch the last candidate took: DTU's Kashmiri Migrant line,
  DTU 2024's PwD and Defence block, DTU 2025 Rounds 1-3's Defence block.
  Those rows have pooled = TRUE and programme = that branch. NSUT 2024 also
  prints such a block, but its per-branch Defence columns already hold the
  same numbers, so the block is dropped.
- IIIT-Delhi admits on its own merit list (JEE Main percentile + up to 2 bonus
  points) and prints that rank (iiitd_rank) next to the JEE CRL
  (closing_rank), in two lists: 'Without Bonus' and 'With Bonus'
  (iiitd_list). 2025 Rounds 3-4 print the IIIT-Delhi rank only.
- B.Arch ranks are JEE Main Paper 2 ranks (rank_basis); never compare them
  with B.Tech's Paper 1 ranks.

Usage:
  python3 -I scripts/build_clean.py            # build + write parquet
  python3 -I scripts/build_clean.py --dry-run  # build + report only
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_pdf import grid, open_pdf, page_cells, page_text_lines
from sources import CLEAN, GCS_BUCKET, PARSED_PDFS, PDFS, RAW_PDF, TABLES, Pdf

INSTITUTES = {  # manifest code -> (name, short)
    "DTU": ("Delhi Technological University", "DTU"),
    "NSUT": ("Netaji Subhas University of Technology", "NSUT"),
    "IGDTUW": ("Indira Gandhi Delhi Technical University for Women", "IGDTUW"),
    "IIITD": ("Indraprastha Institute of Information Technology Delhi", "IIIT-Delhi"),
    "DSEU": ("Delhi Skill and Entrepreneurship University", "DSEU"),
}

# --- programmes -------------------------------------------------------------
# DTU prints branch names (2024 with a code suffix). Codes also appear in the
# pooled cut-offs ('139832 (PIE)').
DTU_CODES = {
    "CSE": "Computer Science and Engineering",
    "COE": "Computer Science and Engineering",  # 2024 Outside Delhi table's old name
    "CSDA": "Computer Science and Engineering (Data Science & Analytics)",
    "IT": "Information Technology",
    "ITCY": "Information Technology (Cyber Security)",
    "SE": "Software Engineering",
    "MCE": "Mathematics and Computing",
    "ECE": "Electronics and Communication Engineering",
    "VLSI": "Electronics Engineering (VLSI Design and Technology)",
    "EE": "Electrical Engineering",
    "ME": "Mechanical Engineering",
    "MAE": "Mechanical and Automation Engineering",
    "MAM": "Mechanical Engineering with specialization in Automotive Engineering",
    "EP": "Engineering Physics",
    "CHE": "Chemical Engineering",
    "CE": "Civil Engineering",
    "PIE": "Production & Industrial Engineering",
    "ENE": "Environmental Engineering",
    "BT": "Bio-Technology",
}
DTU_NAMES = set(DTU_CODES.values())
DTU_RENAMES = {"Computer Engineering": "Computer Science and Engineering",
               "Computer Science & Engineering": "Computer Science and Engineering"}

NSUT = {  # code as printed -> (programme, campus); '*' East, '**' West (legend on every PDF)
    "CSAI": "Computer Science and Engineering (Artificial Intelligence)",
    "CSE": "Computer Science and Engineering",
    "CSDS": "Computer Science and Engineering (Data Science)",
    "IT": "Information Technology",
    "ITNS": "Information Technology (Network and Information Security)",
    "MAC": "Mathematics and Computing",
    "EVDT": "Electronics Engineering (VLSI Design and Technology)",
    "ECE": "Electronics and Communication Engineering",
    "EE": "Electrical Engineering",
    "ICE": "Instrumentation and Control Engineering",
    "ME": "Mechanical Engineering",
    "BT": "Bio-Technology",
    "CSDA": "Computer Science and Engineering (Big Data Analytics)",
    "CIOT": "Computer Science and Engineering (Internet of Things)",
    "ECAM": "Electronics and Communication Engineering (Artificial Intelligence and Machine Learning)",
    "MEEV": "Mechanical Engineering (Electric Vehicles)",
    "CE": "Civil Engineering",
    "GI": "Geoinformatics",
    "B.Arch.": "Bachelor of Architecture",
}

IGDTUW = {  # brochure 2026, 1.3
    "CSE-AI": "Computer Science and Engineering - Artificial Intelligence",
    "CSE": "Computer Science and Engineering",
    "CSE-CySec": "Computer Science and Engineering - Cyber Security",
    "ECE-AI": "Electronics and Communication Engineering - Artificial Intelligence",
    "ECE": "Electronics and Communication Engineering",
    "IT": "Information Technology",
    "AIML": "Artificial Intelligence and Machine Learning",
    "MAC": "Mathematics and Computing",
    "RAIE": "Robotics and Artificial Intelligence Engineering",
    "MAE": "Mechanical and Automation Engineering",
    "DMAM": "Dual Degree B.Tech. (Mechanical and Automation Engineering) + MBA",
    "B.Arch (Paper 2)": "Bachelor of Architecture",
}

IIITD = {  # brochure 2026, 1.4
    "CSE": "Computer Science and Engineering",
    "ECE": "Electronics and Communication Engineering",
    "CSAM": "Computer Science and Applied Mathematics",
    "CSD": "Computer Science and Design",
    "CSSS": "Computer Science and Social Sciences",
    "CSB": "Computer Science and Biosciences",
    "CSAI": "Computer Science and Artificial Intelligence",
    "EVE": "Electronics and VLSI Engineering",
    "CSEcon": "Computer Science and Economics",
}

# DSEU: <programme>-<campus>; the legend on each PDF names both. 2024 writes
# the campus with a letter O ('CE-NO1'); read as zero.
DSEU_PROGRAMMES = {
    "EE": "Electrical Engineering", "PT": "Printing Technology",
    "EC": "Electronics and Communication Engineering", "AI": "Artificial Intelligence",
    "DA": "Data Analytics", "DS": "Data Science", "CE": "Civil Engineering",
    "ME": "Mechanical Engineering", "CS": "Computer Science Engineering",
    "TE": "Tool Engineering", "MeE": "Mechatronics Engineering",
    "NS": "Network Engineering and Security",
    "PAM": "Production Engineering with Specialization in Advanced Manufacturing",
    "RAI": "Robotics and Artificial Intelligence",
}
DSEU_CAMPUSES = {  # (year, campus code) -> campus as printed in that year's legend
    (2024, "C02"): "DSEU Pusa Campus-I", (2024, "E01"): "Ambedkar DSEU Shakarpur Campus-I",
    (2024, "S02"): "G.B.Pant DSEU Okhla I Campus", (2024, "E02"): "Bhai Parmanand DSEU Shakarpur Campus-II",
    (2024, "S03"): "DSEU Okhla II Campus", (2024, "N01"): "Aryabhatt DSEU Ashok Vihar Campus",
    (2024, "N03"): "Guru Nanak Dev DSEU Rohini Campus", (2024, "N05"): "DSEU Wazirpur I Campus",
    (2024, "W02"): "DSEU Dwarka Campus",
    (2026, "C02"): "DSEU Pusa 1 Campus", (2026, "E01"): "Ambedkar DSEU Campus",
    (2026, "S02"): "G.B.Pant DSEU Campus", (2026, "E02"): "Bhai Parmanand DSEU Campus",
    (2026, "S03"): "DSEU Okhla Campus", (2026, "N01"): "Aryabhatt DSEU Campus",
    (2026, "N03"): "Guru Nanak Dev DSEU Campus", (2026, "W02"): "DSEU Dwarka Campus",
    (2026, "W03"): "DSEU Ranhola Campus",
}

# --- categories -------------------------------------------------------------
BASE = {"GN": "GEN", "OP": "GEN", "EW": "EWS", "OB": "OBC", "BC": "OBC", "SC": "SC", "ST": "ST",
        "General": "GEN", "EWS": "EWS", "OBC": "OBC"}
SUB = {"GN": None, "NO": None, "GL": "FEMALE", "PD": "PWD", "PH": "PWD",
       "CW": "DEFENCE", "DF": "DEFENCE", "KM": "KM", "SG": "SINGLE-GIRL"}
REGION = {"D": "Delhi", "HS": "Delhi", "O": "Outside Delhi", "OD": "Outside Delhi",
          "OS": "Outside Delhi", "AI": "All India"}
CODE_RE = re.compile(r"^(GN|OP|EW|OB|BC|SC|ST)(GN|NO|GL|PD|PH|CW|DF|KM|SG)?(D|O|OD|HS|OS|AI)?$")
POOLED_ROW_RE = re.compile(r"^(Delhi|Outside Delhi)[\s-]*(CW|PD)$")

ROMAN = r"[IVXivx]+"
# 'Priority-V(vii)' / '(Priority VIII)' (pooled blocks) or '(VI)', '(V(x))',
# '{VI)', '(V(x)' (per-branch cells). The bracket form must close, so a
# branch hint like '(IT)' is never read as priority I.
PRIORITY_RES = [
    re.compile(rf"Priority[-\s]*({ROMAN})(?:\s*\(\s*({ROMAN})\s*\))?"),
    re.compile(rf"[\(\{{]\s*({ROMAN})(?:\s*\(\s*({ROMAN})\s*\)?)?\s*\)"),
]
HINT_RE = re.compile(r"\(\s*([A-Za-z][A-Za-z &]*[A-Za-z])\s*\)")
EMPTY = {"", "-", "--", "_", "—", "–"}

REGION_HEAD = re.compile(r"(?i)^\s*((out\s?side\s+)?delhi(\s+region)?)\s*$")
SECTION_HEAD = re.compile(r"(?i)with(out)?\s+bonus")
KM_LINE = re.compile(r"Kashmiri Migrants?\s*\(KM\)\s*[–-]\s*(\d+)\s*\(([^)]+)\)")


def fetch_raw() -> None:
    """GCS is canonical; download any PDF missing locally."""
    missing = [p for p in PDFS if not p.local_path.exists()]
    if not missing:
        return
    from google.cloud import storage
    RAW_PDF.mkdir(parents=True, exist_ok=True)
    bucket = storage.Client().bucket(GCS_BUCKET)
    for p in missing:
        bucket.blob(p.gcs_path).download_to_filename(str(p.local_path))
        print(f"  fetched {p.name} from {p.gcs_uri}")


# --- reading ----------------------------------------------------------------
def _is_header(inst: str):
    if inst in ("DTU", "NSUT", "DSEU"):
        return lambda t: bool(CODE_RE.match(re.sub(r"\s", "", t))) or t.strip() in {
            "KM", "General", "EWS", "OBC", "SC", "ST"}
    if inst == "IGDTUW":
        return lambda t: t.strip() in IGDTUW or t.strip().startswith("B.Arch")
    return lambda t: t.strip() in IIITD


def _is_sub(inst: str):
    if inst != "IIITD":
        return None

    def sub(t: str):
        t = t.strip()
        if t.startswith("JEE"):
            return "JEE"
        if re.match(r"^IIITD?(\s+Rank)?$", t):
            return "IIIT"
        return None
    return sub


def read_pdf(pdf: Pdf) -> list[dict]:
    """Raw cells of one PDF, fragments of one cell merged."""
    merged: dict[tuple, dict] = {}
    with open_pdf(pdf.local_path) as doc:
        for pi, page in enumerate(doc.pages):
            lines = page_text_lines(page)
            regions = [(y, t.strip()) for y, t in lines if REGION_HEAD.match(t)]
            sections = [(y, SECTION_HEAD.search(t).group(0).title()) for y, t in lines if SECTION_HEAD.search(t)]

            def last_above(marks, y):
                return max([m for m in marks if m[0] < y], default=(0, ""))[1]

            dropped: list[str] = []
            cells = grid(page_cells(page), _is_header(pdf.institute), is_sub=_is_sub(pdf.institute),
                         region_of=lambda y: last_above(regions, y),
                         section_of=lambda y: last_above(sections, y), page=pi, dropped=dropped)
            if dropped:
                raise SystemExit(f"{pdf.name} p{pi}: cells with numbers not placed on the grid: {dropped}")
            for c in cells:
                key = (pi, c.region, c.section, c.row, c.row_top, c.col, c.sub)
                if key in merged:  # fragments of one cell, top to bottom
                    prev = merged[key]["text"]
                    glue = "" if prev[-1:].isdigit() and c.text[:1].isdigit() else " "
                    merged[key]["text"] = prev + glue + c.text
                else:
                    merged[key] = dict(page=pi, region=c.region, section=c.section,
                                       row=c.row, col=c.col, sub=c.sub, text=c.text)
            for _, t in lines:
                m = KM_LINE.search(t)
                if m:
                    merged[(pi, "KM")] = dict(page=pi, region="", section="", row="KM line",
                                              col="KM", sub="", text=f"{m.group(1)} ({m.group(2)})",
                                              km_line=t.strip())
    return list(merged.values())


def parse_value(text: str) -> tuple[int | None, str | None, str | None, str | None]:
    """'617908{VI)' -> (617908, None, 'VI', note). Returns (rank, branch hint, priority, note)."""
    t = text.strip()
    if t in EMPTY or set(t) <= {"-", "_", " "}:
        return None, None, None, None
    m = re.match(r"^(-)?\s*(\d+)(.*)$", t)
    if not m:
        if re.search(r"\d{2,}", t):
            raise SystemExit(f"unparsable cell: {text!r}")
        return None, None, None, None  # legend text inside a table (DSEU 2026)
    rank, rest = int(m.group(2)), m.group(3)
    note = f"printed {t!r}" if m.group(1) else None
    priority = None
    pm = next((m for m in (r.search(rest) for r in PRIORITY_RES) if m), None)
    if pm:
        main, sub = pm.group(1).upper(), pm.group(2)
        priority = f"{main}({sub.lower()})" if sub else main
        rest = rest[:pm.start()] + rest[pm.end():]
    hint = None
    hm = HINT_RE.search(rest)
    if hm:
        hint = hm.group(1).strip()
        rest = rest[:hm.start()] + rest[hm.end():]
    if re.sub(r"[\s()\-–]", "", rest):
        raise SystemExit(f"unparsed remainder {rest!r} in cell {text!r}")
    return rank, hint, priority, note


def parse_category(raw: str, region_head: str) -> tuple[str | None, str | None, str]:
    """-> (base_category, sub_category, quota)."""
    code = re.sub(r"\s", "", raw)
    head_quota = ("Outside Delhi" if re.search(r"(?i)out\s?side", region_head)
                  else "Delhi" if region_head else None)
    if code == "KM":
        return None, "KM", "All India"
    if code == "SG":
        return None, "SINGLE-GIRL", "Delhi"
    if code == "NOKMAI":
        return None, "KM", "All India"
    if code in BASE and code not in {"GN", "OP", "EW", "OB", "BC"}:  # DTU 2024 'General' etc.
        assert head_quota, raw
        return BASE[code], None, head_quota
    m = CODE_RE.match(code)
    if not m:
        raise SystemExit(f"unmapped category: {raw!r} — extend CODE_RE / BASE / SUB")
    base, sub, reg = BASE[m.group(1)], SUB[m.group(2) or "GN"], m.group(3)
    if sub == "KM":
        return base, sub, "All India"
    if reg is None:
        raise SystemExit(f"category {raw!r} has no region")
    return base, sub, REGION[reg]


def category_code(base: str | None, sub: str | None) -> str:
    if sub in ("KM", "SINGLE-GIRL"):
        return sub  # supernumerary seats open to any category
    return f"{base}-{sub}" if sub else base


def programme_of(pdf: Pdf, raw: str) -> tuple[str, str | None, str]:
    """-> (programme, campus, degree)."""
    inst = pdf.institute
    if inst == "DTU":
        name = re.sub(r"\s+", " ", raw).strip()
        m = re.match(r"^(.*?)\s*\(([A-Z]{2,5})\)$", name)
        if m and m.group(2) in DTU_CODES:
            name = DTU_CODES[m.group(2)]
        name = DTU_RENAMES.get(name, name)
        if name in DTU_CODES:
            name = DTU_CODES[name]
        if name not in DTU_NAMES:
            raise SystemExit(f"unknown DTU branch {raw!r}")
        return name, None, "B.Tech"
    if inst == "NSUT":
        code = re.sub(r"\s*\(Paper-2\)", "", raw).strip()
        stars = len(code) - len(code.rstrip("*"))
        code = code.rstrip("*")
        if code not in NSUT:
            raise SystemExit(f"unknown NSUT programme {raw!r}")
        campus = {0: "Main Campus", 1: "East Campus", 2: "West Campus"}[stars]
        if code == "B.Arch.":
            campus = "West Campus"
        return NSUT[code], campus, "B.Arch" if code == "B.Arch." else "B.Tech"
    if inst == "IGDTUW":
        if raw not in IGDTUW:
            raise SystemExit(f"unknown IGDTUW programme {raw!r}")
        degree = "B.Arch" if raw.startswith("B.Arch") else "B.Tech + MBA" if raw == "DMAM" else "B.Tech"
        return IGDTUW[raw], None, degree
    if inst == "IIITD":
        return IIITD[raw], None, "B.Tech"
    if inst == "DSEU":
        prog, _, campus = raw.partition("-")
        campus = campus[0] + campus[1:].replace("O", "0")
        key = (pdf.year, campus) if (pdf.year, campus) in DSEU_CAMPUSES else (2026, campus)
        if prog not in DSEU_PROGRAMMES or key not in DSEU_CAMPUSES:
            raise SystemExit(f"unknown DSEU programme {raw!r}")
        return DSEU_PROGRAMMES[prog], DSEU_CAMPUSES[key], "B.Tech"
    raise AssertionError(inst)


def rows_of(pdf: Pdf) -> list[dict]:
    """Label one PDF's cells."""
    name, short = INSTITUTES[pdf.institute]
    out: dict[tuple, dict] = {}
    for c in read_pdf(pdf):
        rank, hint, priority, note = parse_value(c["text"])
        if rank is None:
            continue
        if rank == 0:
            print(f"    skip {pdf.name}: rank 0 at {c['row']!r} x {c['col']!r}")
            continue
        pooled = False
        if pdf.institute == "IIITD":  # rows are categories, columns programmes
            cat_raw, prog_raw = re.sub(r"\s", "", c["row"]), c["col"]
        elif pdf.institute == "IGDTUW":
            cat_raw, prog_raw = c["row"].strip(), c["col"]
        elif c.get("km_line"):
            cat_raw, prog_raw, pooled = "KM", hint, True
        elif POOLED_ROW_RE.match(c["row"].strip()):
            pm = POOLED_ROW_RE.match(c["row"].strip())
            cat_raw, prog_raw, pooled = f"{c['row'].strip()} | {c['col']}", hint, True
        else:
            cat_raw, prog_raw = re.sub(r"\s", "", c["col"]) if CODE_RE.match(re.sub(r"\s", "", c["col"])) else c["col"], c["row"]
        if pooled and cat_raw != "KM":
            region = "Outside Delhi" if pm.group(1) == "Outside Delhi" else "Delhi"
            base, sub = BASE[c["col"]], {"CW": "DEFENCE", "PD": "PWD"}[pm.group(2)]
            quota = region
        else:
            base, sub, quota = parse_category(cat_raw, c["region"])
        if prog_raw is None:
            raise SystemExit(f"{pdf.name}: pooled cut-off without a branch: {c}")
        programme, campus, degree = programme_of(pdf, prog_raw)
        if sub != "DEFENCE" and priority:
            raise SystemExit(f"{pdf.name}: priority on a non-Defence cell: {c}")
        list_ = (c["section"] or "Without Bonus") if pdf.institute == "IIITD" else None
        key = (prog_raw, quota, cat_raw, list_)
        r = out.setdefault(key, dict(
            year=pdf.year, round=f"Round {pdf.round}", round_order=pdf.round,
            institute=name, institute_short=short, campus=campus, city="Delhi", state="Delhi",
            programme_raw=prog_raw, programme=programme, degree=degree,
            quota_raw=c["region"] or None, quota=quota,
            category_raw=cat_raw, category=category_code(base, sub),
            base_category=base, sub_category=sub, pooled=pooled, iiitd_list=list_,
            opening_rank=None, closing_rank=None, iiitd_rank=None, defence_priority=None,
            rank_basis="JEE Main Paper 2" if degree == "B.Arch" else "JEE Main Paper 1",
            source_pdf=pdf.name, source_url=pdf.url, parse_note=None))
        field = "iiitd_rank" if c["sub"] == "IIIT" else "closing_rank"
        if r[field] is not None:
            raise SystemExit(f"{pdf.name}: two values for {key} {field}")
        r[field] = rank
        r["defence_priority"] = r["defence_priority"] or priority
        if note:
            r["parse_note"] = note
    return list(out.values())


def build() -> pd.DataFrame:
    rows = []
    for pdf in PARSED_PDFS:
        rows.extend(rows_of(pdf))
    df = pd.DataFrame(rows)

    # NSUT 2024 prints a pooled Defence block that only repeats its per-branch
    # Defence columns; keep a pooled cut-off only where nothing per-branch exists
    per_branch = set(df[~df.pooled][["year", "round", "institute_short", "quota", "base_category",
                                     "sub_category"]].astype(str).itertuples(index=False, name=None))
    pooled_dup = df.pooled & (df.sub_category != "KM") & df[
        ["year", "round", "institute_short", "quota", "base_category", "sub_category"]
    ].astype(str).apply(tuple, axis=1).isin(per_branch)
    df = df[~pooled_dup].copy()

    # IIIT-Delhi 2025 Round 5 repeats the JEE rank in the IIIT-Delhi rank
    # column for a few cells (e.g. 157663 / 157663). An IIIT-Delhi rank counts
    # only JAC applicants to IIIT-Delhi, so it is always far below the JEE CRL;
    # an equal pair is a copy error, not an IIIT-Delhi rank
    bad = df.iiitd_rank.notna() & (df.iiitd_rank == df.closing_rank) & (df.closing_rank > 100)
    df.loc[bad, "parse_note"] = "IIIT-Delhi rank printed equal to the JEE rank (" + \
        df.loc[bad, "iiitd_rank"].astype("Int64").astype(str) + "); dropped"
    df.loc[bad, "iiitd_rank"] = None

    for col in ("opening_rank", "closing_rank", "iiitd_rank"):
        df[col] = df[col].astype("Int64")
    return df.sort_values(["year", "round_order", "institute_short", "pooled", "programme_raw",
                           "quota", "category_raw", "iiitd_list"]).reset_index(drop=True)


GRAIN = ["year", "round", "institute_short", "programme_raw", "quota", "category_raw", "iiitd_list"]


def check(df: pd.DataFrame) -> None:
    dup = df.duplicated(GRAIN).sum()
    assert dup == 0, f"{dup} duplicate {GRAIN} rows"
    assert set(df["round"]) <= {f"Round {i}" for i in range(1, 6)}, set(df["round"])
    assert set(df.institute_short) <= {v[1] for v in INSTITUTES.values()}, set(df.institute_short)
    assert set(df.quota) <= {"Delhi", "Outside Delhi", "All India"}, set(df.quota)
    assert df.category.notna().all(), "unmapped category"
    assert df.programme.notna().all(), "unmapped programme"
    assert df.opening_rank.isna().all(), "JAC Delhi prints no opening rank"
    has_rank = df.closing_rank.notna() | df.iiitd_rank.notna()
    assert has_rank.all(), "row with no rank"
    # opening <= closing holds vacuously (no opening rank); check the scales instead
    assert (df.closing_rank.dropna() >= 1).all() and (df.closing_rank.dropna() <= 1_600_000).all(), \
        "JEE rank outside 1..1.6M (wrapped digits mis-joined?)"
    barch = df.rank_basis == "JEE Main Paper 2"
    assert (df[barch].closing_rank.dropna() < 100_000).all(), "B.Arch Paper 2 rank looks like a Paper 1 rank"
    assert (df.iiitd_rank.dropna() <= 30_000).all(), "IIIT-Delhi rank above its merit-list length"
    both = df.closing_rank.notna() & df.iiitd_rank.notna()
    assert (df[both].iiitd_rank <= df[both].closing_rank).all(), "IIIT-Delhi rank worse than JEE rank"
    assert (df.iiitd_list.notna() == (df.institute_short == "IIIT-Delhi")).all()
    assert (df.iiitd_rank.isna() | (df.institute_short == "IIIT-Delhi")).all()
    assert (df.defence_priority.isna() | (df.sub_category == "DEFENCE")).all()
    assert (~df.pooled | df.sub_category.isin(["KM", "DEFENCE", "PWD"])).all()
    # every manifest PDF contributed rows
    seen = set(df.source_pdf)
    missing = [p.name for p in PARSED_PDFS if p.name not in seen]
    assert not missing, f"PDFs with no rows: {missing}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="Build + report; write nothing")
    args = ap.parse_args()

    fetch_raw()
    df = build()
    check(df)
    t = TABLES[0]
    print(f"{t.bq_name}: {len(df):,} rows from {df.source_pdf.nunique()} PDFs, "
          f"{df.institute_short.nunique()} institutes, {df.programme.nunique()} programmes")
    print("  rows by year x institute:")
    print(df.pivot_table(index="institute_short", columns="year", values="round",
                         aggfunc="size", fill_value=0).to_string())
    print("  category:", dict(Counter(df.category).most_common()))
    print("  pooled:", int(df.pooled.sum()), " notes:", int(df.parse_note.notna().sum()))
    if args.dry_run:
        return
    CLEAN.mkdir(parents=True, exist_ok=True)
    df.to_parquet(t.local_path, index=False)
    print(f"  wrote {t.local_path.relative_to(CLEAN.parent)}")


if __name__ == "__main__":
    main()
