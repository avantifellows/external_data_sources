"""Parse the CET Cell's state-quota CAP cutoff PDFs → raw per-stream CSVs.

Covers the three streams whose portals publish one consolidated cutoff PDF per
CAP round, all in the same layout: engineering, pharmacy and B.Design.
Architecture publishes per-candidate allotment lists instead — see
parse_arch_pdfs.py.

    python scripts/parse_cap_pdfs.py            # all three streams
    python scripts/parse_cap_pdfs.py pharmacy   # one stream

Reads   raw/pdfs/<stream>/*.pdf                       (fetch.py, or GCS)
Writes  raw/MH_<prefix>_state_quota_all_stages_2025.csv     one row per printed cell
        raw/MH_<prefix>_state_quota_closing_ranks_2025.csv  one row per seat bucket

What a cell looks like. Under each college → branch → quota section the PDF
prints a "Stage" table: a category code per column, one row per stage, and in
each cell the last merit number admitted with a second figure in brackets
directly below it:

    Stage      GOPENS          GSCS            GSTS
       I      37591          58518          94334
              (88.9550679)   (82.3322294)   (69.4936445)

The bracketed figure is what the page legend says it is, per stream:
  engineering  "Merit Percentile"                 (MHT-CET percentile)
  pharmacy     "Merit Score"                      (the MHT-CET percentile scale)
  bdesign      "MAH-B.Design-CET / UCEED Score"
It is kept as `score` and carried to opening_score / closing_score, with
score_basis naming which of the three it is. (The futures-v2 parser this was
ported from blanked these figures out, so until 2026-12 the table had no score
for the MHT-CET streams although every cell prints one.)

Closing rank = MAX(merit number) per (college, branch, quota, category,
college_type) across every stage of every CAP round; opening rank = MIN.
closing_score is the score printed with the closing rank, opening_score the
one printed with the opening rank.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mh_cap import (QUOTA_SECTIONS, STATE, YEAR, check_scores_follow_ranks,
                    classify_college_type, fix_truncated_universities,
                    normalise_category, one_value_per_key, pdftotext)
from sources import RAW, RAW_PDF_DIR

STREAMS = {
    "engineering": dict(
        prefix="engg",
        cet_name="MHT-CET",
        score_basis="MHT-CET merit percentile",
        files=[("MH_CAP1_state_quota_2025.pdf", "R1"),
               ("MH_CAP2_state_quota_2025.pdf", "R2"),
               ("MH_CAP3_state_quota_2025.pdf", "R3"),
               ("MH_CAP4_state_quota_2025.pdf", "R4")],
    ),
    "pharmacy": dict(
        prefix="pharm",
        cet_name="MHT-CET",                    # B.Pharm / Pharm.D admit on MHT-CET PCM or PCB
        score_basis="MHT-CET merit score (percentile)",
        files=[("MH_pharm_CAP1_mh_2025.pdf", "R1"),
               ("MH_pharm_CAP2_mh_2025.pdf", "R2"),
               ("MH_pharm_CAP3_mh_2025.pdf", "R3"),
               ("MH_pharm_CAP4_mh_2025.pdf", "R4")],
    ),
    "bdesign": dict(
        prefix="bdesign",
        cet_name="MAH-B.Design CET",           # its own CET; MAH-AAC-CET is Fine Art
        score_basis="MAH-B.Design CET / UCEED score",
        # The bracket holds a MAH-B.Design CET score OR a UCEED score, two
        # scales on one merit list, across ~20 cells: no trend to check against.
        check_scores=False,
        # The portal's menu carried no CAP-I cutoff link for 2025.
        files=[("MH_bdesign_CAP2_mh_2025.pdf", "R2"),
               ("MH_bdesign_CAP3_mh_2025.pdf", "R3"),
               ("MH_bdesign_CAP4_mh_2025.pdf", "R4")],
    ),
}

SKIP_PREFIXES = (
    "Government of Maharashtra", "State Common Entrance", "Cut Off List ",
    "Cut Off Merit ", "and Technology", "Degree Courses", "Master of Engineering",
    "B .Pharmacy", "B.Pharmacy", "Pharm.D", "Year 2025-26", "Legends:", "Page ",
    "PWDR :", "DEFR :", "Starting character",
)
SKIP_SUBSTR = ("Maharashtra State Seats", "Figures in bracket")

CATEGORY_TOKEN_RE = re.compile(
    r"^(?:"
    r"[GL](?:OPEN|OBC|SC|ST|VJ|NT[1-3]|SEBC|SBC|MI|MIN)[HOS]"
    r"|EWS|TFWS|ORPHAN|MI|MINO"
    r"|DEF(?:R)?(?:OPEN|OBC|SC|ST|VJ|NT[1-3]|SEBC|SBC)[HOS]?"
    r"|PWD(?:R)?(?:OPEN|OBC|SC|ST|VJ|NT[1-3]|SEBC|SBC)[HOS]?"
    r"|EMOBC[HOS]?|EMSEBC[HOS]?"
    r"|MIO?|MIH?"
    r")$"
)
SCORE_RE = re.compile(r"\((\d+(?:\.\d+)?)\)")
STAGE_RE = re.compile(
    r"^\s*(I{1,3}|IV|V|VI{0,3}|IX|X|I-Non|II-Non|III-Non|PWD|Defence|MH|\d+(?:-Non)?)\s"
)


def _scan_categories(line: str, start: int = 0) -> list[tuple[str, int, int]]:
    """Category-heading tokens in `line` from column `start`: (code, start, end)."""
    out = []
    for m in re.finditer(r"\S+", line[start:]):
        if CATEGORY_TOKEN_RE.match(m.group(0)):
            out.append((m.group(0), start + m.start(), start + m.end()))
    return out


def _match_column(s: int, e: int, cat_cols, tolerance: int = 6) -> str | None:
    """The category heading whose column the token at [s, e) sits under."""
    center = (s + e) / 2
    best, best_dist = None, 1e9
    for cat, cs, ce in cat_cols:
        if cs - tolerance <= center <= ce + tolerance:
            dist = abs(center - (cs + ce) / 2)
            if dist < best_dist:
                best, best_dist = cat, dist
    return best


def parse_state_quota_pdf(pdf_path: Path, round_label: str) -> list[dict]:
    """Parse one CAP round's state-quota cutoff PDF into one dict per cell."""
    return parse_state_quota_text(pdftotext(pdf_path), round_label)


def parse_state_quota_text(text: str, round_label: str) -> list[dict]:
    """Two heading layouts occur:
      A. engineering: "Stage  CAT1  CAT2 ..." on one line
      B. pharmacy / B.Design: the category codes on the line BEFORE a bare
         "Stage" line
    The bracketed scores always sit on their own line under the merit
    numbers; each is paired with the merit number it is printed under
    (same left edge), and a score line that does not line up one-for-one
    with the merit numbers above it is an error, not a guess.
    """
    rows: list[dict] = []
    college_code = college_name = branch_code = branch_name = None
    status = home_university = quota_section = None
    cat_columns: list[tuple[str, int, int]] = []
    prev_cat_line: list[tuple[str, int, int]] = []
    # merit numbers of the most recent value line, waiting for their scores:
    # [(row index, left edge)]
    awaiting: list[tuple[int, int]] = []
    # stage labels of the current table's value lines, in order, and how many
    # value lines an overflow block (see below) has used so far
    table_stages: list[str] = []
    overflow_line = 0

    def reset_table():
        nonlocal cat_columns, prev_cat_line, awaiting, table_stages, overflow_line
        cat_columns, prev_cat_line, awaiting = [], [], []
        table_stages, overflow_line = [], 0

    for lineno, raw in enumerate(text.splitlines(), 1):
        ln = raw.rstrip()
        stripped = ln.strip()
        if not stripped:
            continue
        # Page-header lines can carry one letter of a vertical margin stamp in
        # front ("r   Cut Off List for ... (4 Years) &"), so test without it.
        unstamped = re.sub(r"^[A-Za-z]\s{2,}", "", stripped)
        if (unstamped.startswith(SKIP_PREFIXES)
                or any(s in stripped for s in SKIP_SUBSTR)):
            continue
        # Page number: a lone number printed mid-page. (A lone number at the
        # left margin is a value — the last cell of an overflow block.)
        if re.fullmatch(r"\d+", stripped) and len(ln) - len(stripped) > 40:
            continue

        m = re.match(r"^(\d{5})\s*-\s*(.+)$", stripped)
        if m:
            college_code, college_name = m.group(1), m.group(2).strip()
            reset_table()
            continue

        # Choice code: 10 digits, sometimes with letters naming a separate seat
        # pool of the course (F female-only, U un-aided, K Konkan, L regional
        # language). The letters are part of the code: "0301682370U" is its own
        # list, not more seats of "0301682310". (The futures-v2 parser matched
        # digits only, so these lists were silently merged into whichever
        # course was printed before them.)
        m = re.match(r"^(\d{10}[A-Z]{0,2})\s*-\s*(.+)$", stripped)
        if m:
            branch_code, branch_name = m.group(1), m.group(2).strip()
            reset_table()
            continue

        # "Status: Government-Aided Autonomous  Home University : Mumbai University"
        m = re.match(r"^Status:\s*(.+?)(?:\s*Home University\s*:\s*(.+))?$", stripped)
        if m:
            status = m.group(1).strip()
            home_university = m.group(2).strip() if m.group(2) else None
            reset_table()
            continue

        if stripped in QUOTA_SECTIONS:
            quota_section = QUOTA_SECTIONS[stripped]
            reset_table()
            continue

        m = re.search(r"\bStage\b", ln)
        if m:
            cat_columns = _scan_categories(ln, m.end()) or prev_cat_line
            prev_cat_line, awaiting = [], []
            table_stages, overflow_line = [], 0
            continue

        scores = [(float(sm.group(1)), sm.start()) for sm in SCORE_RE.finditer(ln)]
        if scores:
            # The only other text allowed is the wrapped second half of a
            # stage label at the left margin ("I-Non" / "PWD").
            left = ln[:scores[0][1]].strip()
            if (re.sub(SCORE_RE, "", ln[scores[0][1]:]).strip()
                    or (left and not re.fullmatch(r"[A-Za-z][A-Za-z -]*", left))):
                raise ValueError(f"line {lineno}: scores mixed with other text: {ln!r}")
            if len(scores) != len(awaiting):
                raise ValueError(
                    f"line {lineno}: {len(scores)} bracketed scores under "
                    f"{len(awaiting)} merit numbers ({college_code} {branch_code})"
                )
            for (score, s_start), (idx, r_start) in zip(scores, awaiting):
                if abs(s_start - r_start) > 3:
                    raise ValueError(
                        f"line {lineno}: score at column {s_start} is not under the "
                        f"merit number at column {r_start} ({college_code} {branch_code})"
                    )
                rows[idx]["score"] = score
            awaiting = []
            continue

        # A line of only category codes is a heading: either waiting for its
        # "Stage" line (layout B), or the rest of a table too wide for the
        # page, printed at the top of the next page with no "Stage" at all.
        line_cats = _scan_categories(ln)
        if line_cats and not re.search(r"\d{2,}", ln):
            prev_cat_line = line_cats
            continue
        # The tail of a heading wrapped onto its own line ("DEFRSEBC" / "S").
        if re.fullmatch(r"[HOS](?:\s+[HOS])*", stripped):
            continue

        if not (college_code and branch_code and quota_section):
            prev_cat_line = []
            continue
        if awaiting:
            raise ValueError(
                f"line {lineno}: new merit numbers before the previous line's scores "
                f"({college_code} {branch_code})"
            )

        if prev_cat_line:
            # Overflow block: these values belong to the headings just above,
            # not to the columns of the table that started on the last page.
            # It prints no stage label, so its value lines are labelled with
            # the table's stages in order — a best guess that only feeds the
            # informational last_stage_with_max.
            cat_columns, prev_cat_line, overflow_line = prev_cat_line, [], 0
            in_overflow = True
        else:
            in_overflow = overflow_line > 0
        if not cat_columns:
            continue

        if in_overflow:
            stage_label = (table_stages[overflow_line]
                           if overflow_line < len(table_stages) else "?")
            overflow_line += 1
        else:
            stage = STAGE_RE.match(ln)
            stage_label = stage.group(1) if stage else "?"
            table_stages.append(stage_label)
        first_cat_col = min(cs for _, cs, _ in cat_columns)
        for tm in re.finditer(r"\b(\d{1,7})\b", ln):
            s, e = tm.start(), tm.end()
            if s + 2 < first_cat_col - 5:          # the stage label column
                continue
            cat = _match_column(s, e, cat_columns)
            if cat is None:
                continue
            rows.append({
                "round": round_label,
                "stage": stage_label,
                "college_code": college_code,
                "college_name": college_name,
                "branch_code": branch_code,
                "branch_name": branch_name,
                "status": status,
                "home_university": home_university,
                "quota_section": quota_section,
                "category_raw": cat,
                "rank": int(tm.group(1)),
                "score": None,
            })
            awaiting.append((len(rows) - 1, s))

    if awaiting:
        raise ValueError("PDF ended with merit numbers still waiting for their scores")
    return rows


GROUP_KEYS = ["college_code", "branch_code", "quota_section", "category_raw", "college_type"]

OUT_COLS = [
    "state", "cet_name", "stream", "year", "round",
    "college_code", "college_name", "college_type", "status", "home_university",
    "branch_code", "branch_name",
    "quota", "category_raw", "category", "gender", "sub_pool",
    "opening_rank", "closing_rank", "opening_score", "closing_score", "score_basis",
    "num_rank_observations", "last_round_with_max", "last_stage_with_max",
    "rank_basis",
]


def run_stream(stream: str) -> pd.DataFrame:
    cfg = STREAMS[stream]
    print(f"\n=== {stream} ===")
    cells = []
    for fname, rlabel in cfg["files"]:
        path = RAW_PDF_DIR / stream / fname
        if not path.exists():
            raise SystemExit(f"Missing {path} — run scripts/fetch.py {stream} first")
        rows = parse_state_quota_pdf(path, rlabel)
        print(f"  {fname:34s} {rlabel}: {len(rows):>7,} cells")
        cells.extend(rows)

    df = pd.DataFrame(cells)
    missing_score = int(df["score"].isna().sum())
    if missing_score:
        raise ValueError(f"{stream}: {missing_score} cells have no bracketed score")
    # A few TFWS cells print "(0.0000000)": no figure applies, not a zero score.
    zero = df["score"] == 0
    df.loc[zero, "score"] = None
    if zero.any():
        print(f"  {int(zero.sum())} cells print a zero score "
              f"({sorted(df.loc[zero, 'category_raw'].unique())}) — kept as null")
    if cfg.get("check_scores", True):
        check_scores_follow_ranks(df, stream)
    df = fix_truncated_universities(df)
    # Classify from the raw per-cell status BEFORE grouping, and group on the
    # type rather than the free-text status: pdftotext contaminates some
    # heading lines, so one institute can carry several status strings.
    # college_type stays in the key because a few institutes genuinely run
    # Aided and Un-Aided seats under one code (03016 Bombay College of Pharmacy).
    df["college_type"] = df["status"].apply(classify_college_type)
    df.to_csv(RAW / f"MH_{cfg['prefix']}_state_quota_all_stages_{YEAR}.csv", index=False)

    agg = (df.groupby(GROUP_KEYS, dropna=False)
             .agg(closing_rank=("rank", "max"), opening_rank=("rank", "min"),
                  num_rank_observations=("rank", "count"))
             .reset_index())
    hi = (df.sort_values(["rank", "round"], ascending=False, kind="stable")
            .drop_duplicates(GROUP_KEYS)
            [GROUP_KEYS + ["score", "round", "stage"]]
            .rename(columns={"score": "closing_score", "round": "last_round_with_max",
                             "stage": "last_stage_with_max"}))
    lo = (df.sort_values("rank", kind="stable").drop_duplicates(GROUP_KEYS)
            [GROUP_KEYS + ["score"]].rename(columns={"score": "opening_score"}))
    agg = agg.merge(hi, on=GROUP_KEYS).merge(lo, on=GROUP_KEYS)
    agg = agg.merge(one_value_per_key(df, ["college_code"], "college_name"),
                    on="college_code", how="left")
    agg = agg.merge(one_value_per_key(df, ["college_code", "branch_code"], "branch_name"),
                    on=["college_code", "branch_code"], how="left")
    agg = agg.merge(one_value_per_key(df, ["college_code", "branch_code", "college_type"], "status"),
                    on=["college_code", "branch_code", "college_type"], how="left")
    # home_university is not in the grain (a round's PDF may omit the clause);
    # one value per college, a printed one beating a blank.
    agg = agg.merge(one_value_per_key(df, ["college_code"], "home_university",
                                      prefer_nonblank=True),
                    on="college_code", how="left")

    decoded = agg["category_raw"].apply(lambda c: pd.Series(normalise_category(c)))
    decoded.columns = ["category", "gender", "sub_pool"]
    agg = pd.concat([agg, decoded], axis=1)
    agg["state"] = STATE
    agg["cet_name"] = cfg["cet_name"]
    agg["stream"] = stream
    agg["year"] = YEAR
    agg["round"] = "+".join(r for _, r in cfg["files"]) + " (cumulative)"
    agg["quota"] = agg["quota_section"]
    agg["rank_basis"] = f"{cfg['cet_name']} State Merit Rank"
    agg["score_basis"] = cfg["score_basis"]

    out = agg[OUT_COLS].sort_values(["college_code", "branch_code", "quota", "category_raw"])
    path = RAW / f"MH_{cfg['prefix']}_state_quota_closing_ranks_{YEAR}.csv"
    out.to_csv(path, index=False)
    print(f"  → {path.name}: {len(out):,} seat buckets, "
          f"{out['college_code'].nunique()} colleges")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stream", nargs="?", choices=sorted(STREAMS), help="default: all three")
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    for stream in [args.stream] if args.stream else STREAMS:
        run_stream(stream)


if __name__ == "__main__":
    main()
