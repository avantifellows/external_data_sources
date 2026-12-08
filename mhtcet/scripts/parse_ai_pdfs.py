"""Parse the CET Cell's All India seat cutoff PDFs → raw per-stream CSVs.

Maharashtra reserves a share of seats in every course for All India
candidature: students from outside the state, who are NOT eligible for the
State Level / Home / Other University seats in the state-quota lists that
parse_cap_pdfs.py reads. Their seats are filled off a separate All India merit
list and published as a separate cutoff PDF per CAP round. Without these, a
student from outside Maharashtra has no cutoffs that apply to them.

    python scripts/parse_ai_pdfs.py            # engineering, pharmacy, B.Design
    python scripts/parse_ai_pdfs.py pharmacy   # one stream

Reads   raw/pdfs/<stream>/*all_india*.pdf / *_ai_*.pdf        (fetch.py, or GCS)
        raw/MH_<prefix>_state_quota_all_stages_2025.csv       (parse_cap_pdfs.py —
                                                               names, status, type)
Writes  raw/MH_<prefix>_all_india_all_rounds_2025.csv     one row per printed line
        raw/MH_<prefix>_all_india_closing_ranks_2025.csv  one row per seat bucket

What a line looks like. One row per course per round, no Stage table:

    Sr  All India Merit         Choice Code  Institute       Course    Merit Exam  Type      Seat Type
    1   15312 (86.6844102)      0110124210   01101 - Shri …  Computer… JEE         AI to AI  AI

The merit number is the candidate's rank on the CET Cell's ALL INDIA merit
list, not the state merit rank: never compare it with state-quota ranks. The
bracketed figure is what that candidate's merit exam scored them, and the exam
differs by candidate — the page legend: "Figures in bracket Indicates
JEE(Main) Score/NEET 2025 Score/MHT-CET Percentile". So every line carries its
own `merit_exam`, and a closing score is only comparable with a score from the
same exam. The Merit Exam cell sits on the row's own line or the one below it
(engineering wraps it); exactly one must be found per row or the parse fails.

Type says whose seat it was:
  AI to AI  All India seat → All India candidate          quota 'All India'
  MI to AI  minority seat left over → All India candidate quota 'Minority → All India'
  MH to AI  Maharashtra seat left over (seat type = the   quota 'Maharashtra State → All India'
            state pool it came from) → All India candidate
The last two appear from CAP II on, when unfilled seats are converted.

Every line is counted: the bracketed figures printed in a PDF must equal the
rows parsed from it, or the run fails.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mh_cap import (ALL_INDIA_RANK_BASIS, OFF_SCALE_BASIS, SEAT_CODE_PATTERN, STATE,
                    YEAR, normalise_category, one_value_per_key, pdftotext)
from sources import RAW, RAW_PDF_DIR

STREAMS = {
    "engineering": dict(
        prefix="engg",
        cet_name="MHT-CET",
        tiers=[{"JEE", "NEET"}, {"MHT-CET"}],
        files=[("MH_CAP1_all_india_2025.pdf", "R1"),
               ("MH_CAP2_all_india_2025.pdf", "R2"),
               ("MH_CAP3_all_india_2025.pdf", "R3"),
               ("MH_CAP4_all_india_2025.pdf", "R4")],
    ),
    "pharmacy": dict(
        prefix="pharm",
        cet_name="MHT-CET",
        tiers=[{"NEET"}, {"MHT-CET"}],
        files=[("MH_pharm_CAP1_ai_2025.pdf", "R1"),
               ("MH_pharm_CAP2_ai_2025.pdf", "R2"),
               ("MH_pharm_CAP3_ai_2025.pdf", "R3"),
               ("MH_pharm_CAP4_ai_2025.pdf", "R4")],
    ),
    "bdesign": dict(
        prefix="bdesign",
        cet_name="MAH-B.Design CET",
        tiers=[{"MAH-B.Design-CET", "UCEED"}],
        # Only CAP II printed an All India list for 2025.
        files=[("MH_bdesign_CAP2_ai_2025.pdf", "R2")],
    ),
}

# The Merit Exam cell → merit_exam, and what the bracketed figure then is.
# The cell is spelt several ways ("JEE", "JEE(Main)-2025", "MHT-CET-PCB 2025",
# "NEET-2025" — Agricultural Engineering admits on NEET too); each is one exam.
EXAM_TOKEN_RE = re.compile(
    r"(?<!\S)(JEE(?:\(Main\)-2025)?|MHT-CET(?:-PC[BM] 2025)?|NEET(?:-2025)?"
    r"|MAH-B\.Design-CET|UCEED)(?!\S)"
)
EXAM_OF_TOKEN = {
    "JEE": "JEE", "JEE(Main)-2025": "JEE",
    "MHT-CET": "MHT-CET", "MHT-CET-PCB 2025": "MHT-CET", "MHT-CET-PCM 2025": "MHT-CET",
    "NEET": "NEET", "NEET-2025": "NEET",
    "MAH-B.Design-CET": "MAH-B.Design-CET", "UCEED": "UCEED",
}
# The page legend names every exam; it must not count as a row's cell.
LEGEND_MARKERS = ("Figures in bracket", "Cut Off Indicates")
SCORE_BASIS_OF_EXAM = {
    "JEE": "JEE Main percentile (NTA score)",
    "MHT-CET": "MHT-CET merit percentile",
    # Printed as "NEET 2025 Score"; the figures run 0.67–92.7 with seven
    # decimals, i.e. the NEET-UG percentile, not marks out of 720.
    "NEET": "NEET-UG percentile",
    "MAH-B.Design-CET": "MAH-B.Design CET / UCEED score",
    "UCEED": "MAH-B.Design CET / UCEED score",
}
TYPE_TO_QUOTA = {
    "AI": "All India",
    "MI": "Minority → All India",
    "MH": "Maharashtra State → All India",
}

ROW_RE = re.compile(
    r"^\s*(?P<sr>\d[\d,]*)\s+(?:(?P<rank>\d+)\s*\(\s*(?P<score>\d+(?:\.\d+)?)\s*\)\s+)?"
    r"(?P<choice>\d{10}[A-Z]{0,2})\b(?P<rest>.*)$"
)
TYPE_RE = re.compile(rf"\b(?P<from>AI|MI|MH) to AI\s+(?P<seat>{SEAT_CODE_PATTERN})\s*$")
BRACKET_RE = re.compile(r"\d+\s*\(\s*\d+(?:\.\d+)?\s*\)")


def parse_ai_text(text: str, round_label: str) -> list[dict]:
    lines = text.splitlines()
    row_idx = [i for i, ln in enumerate(lines) if ROW_RE.match(ln)]
    with_merit = sum(1 for i in row_idx if ROW_RE.match(lines[i]).group("rank"))
    printed = len(BRACKET_RE.findall(text))
    if printed != with_merit:
        raise ValueError(f"{round_label}: {printed} bracketed merit numbers printed "
                         f"but {with_merit} rows matched")
    rows, srs = [], []
    for n, i in enumerate(row_idx):
        m = ROW_RE.match(lines[i])
        t = TYPE_RE.search(m.group("rest"))
        if t is None:
            raise ValueError(f"{round_label} Sr {m.group('sr')}: no 'XX to AI <seat type>' "
                             "at the end of the row")
        # The row's block: its own line and the lines below it, up to the next
        # row. Engineering prints the Merit Exam cell on the line below.
        end = row_idx[n + 1] if n + 1 < len(row_idx) else len(lines)
        block = [lines[i][:t.start() + m.start("rest")]] + lines[i + 1:end]
        exams = [EXAM_OF_TOKEN[e] for ln in block
                 if not any(k in ln for k in LEGEND_MARKERS)
                 for e in EXAM_TOKEN_RE.findall(ln)]
        if len(exams) != 1:
            raise ValueError(f"{round_label} Sr {m.group('sr')}: expected one Merit Exam "
                             f"cell, found {exams}")
        srs.append(int(m.group("sr").replace(",", "")))
        # A line with no merit number: the seat was offered and nobody took it.
        if m.group("rank") is None:
            continue
        choice = m.group("choice")
        rows.append({
            "round": round_label,
            "college_code": choice[:5],
            "branch_code": choice,
            "quota": TYPE_TO_QUOTA[t.group("from")],
            "category_raw": t.group("seat"),
            "merit_exam": exams[0],
            "rank": int(m.group("rank")),
            "score": float(m.group("score")),
        })
    if srs != list(range(1, len(srs) + 1)):
        raise ValueError(f"{round_label}: serial numbers are not 1..{len(srs)} in order")
    if len(srs) != len(rows):
        print(f"    {round_label}: {len(srs) - len(rows)} lines print no merit number "
              "(seat not taken) — skipped")
    return rows


def check_merit_tiers(df: pd.DataFrame, stream: str, tiers: list[set],
                      *, max_excess: float = 8.0, max_share_over_1: float = 0.02) -> pd.Series:
    """Check the All India merit list's shape; return a mask of off-scale lines.

    The list is tiered by exam. Engineering ranks JEE and NEET candidates
    first, on one list ordered by percentile (Bio Technology, Food Technology
    and the like admit both and print one line per exam), then every MHT-CET
    candidate; pharmacy ranks NEET, then MHT-CET. So, per round:
      * each tier's merit numbers all come after the previous tier's;
      * within a tier, a better merit number never carries a much lower
        score. `excess` is how far a line's score rises above the lowest score
        printed at any better merit number in its tier. On the 2025 PDFs it is
        0 for pharmacy and MHT-CET and at most ~5 points on <1% of JEE/NEET
        lines; a misread column would put tens of points there.
    A rise of more than 10 points in the LAST tier starts the off-scale tail
    (see mh_cap.OFF_SCALE_BASIS): those lines must print two-decimal figures,
    fall in order among themselves, and are returned so the caller can drop
    their scores.
    """
    off_scale = pd.Series(False, index=df.index)
    for rnd, g in df.groupby("round"):
        prev_max = 0
        for n, tier in enumerate(tiers):
            h = g[g["merit_exam"].isin(tier)].sort_values(["rank", "score"],
                                                         ascending=[True, False])
            if h.empty:
                continue
            excess = (h["score"] - h["score"].cummin().shift()).clip(lower=0)
            jump = excess > 10
            if jump.any():
                if n != len(tiers) - 1:
                    raise ValueError(f"{stream} {rnd}: a score jumps {excess.max():.1f} points "
                                     f"inside the {sorted(tier)} tier")
                tail = h["rank"] >= h.loc[jump, "rank"].min()
                t = h[tail]
                if not ((t["score"] * 100).round(6) % 1 == 0).all() \
                        or (t["score"].diff().dropna() > 0).any():
                    raise ValueError(f"{stream} {rnd}: an off-scale tail that is not "
                                     "two-decimal figures in falling order")
                off_scale |= df.index.isin(t.index)
                h, excess = h[~tail], excess[~tail]
            if h["rank"].min() <= prev_max:
                raise ValueError(f"{stream} {rnd}: {sorted(tier)} merit numbers start at "
                                 f"{h['rank'].min()}, inside the previous tier (to {prev_max})")
            if excess.max() > max_excess or (excess > 1).mean() > max_share_over_1:
                raise ValueError(f"{stream} {rnd} {sorted(tier)}: scores do not fall with "
                                 f"merit (worst rise {excess.max():.1f} points, "
                                 f"{(excess > 1).mean():.2%} over 1)")
            prev_max = g.loc[g["merit_exam"].isin(tier), "rank"].max()
    return off_scale


GROUP_KEYS = ["college_code", "branch_code", "quota", "category_raw"]

OUT_COLS = [
    "state", "cet_name", "stream", "year", "round",
    "college_code", "college_name", "college_type", "status", "home_university",
    "branch_code", "branch_name",
    "quota", "category_raw", "category", "gender", "sub_pool",
    "opening_rank", "closing_rank", "opening_score", "closing_score", "score_basis",
    "num_rank_observations", "last_round_with_max", "last_stage_with_max",
    "rank_basis",
]


def _state_quota_lookup(prefix: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Names, status and college type per choice code, from the state-quota parse.

    The All India PDFs print the institute and course names (often wrapped)
    but no Status line; every All India course also runs state-quota seats,
    so its choice code is in the state-quota list with the full details.
    """
    path = RAW / f"MH_{prefix}_state_quota_all_stages_{YEAR}.csv"
    if not path.exists():
        raise SystemExit(f"Missing {path} — run scripts/parse_cap_pdfs.py first")
    sq = pd.read_csv(path, dtype={"college_code": "string", "branch_code": "string"})
    out = one_value_per_key(sq, ["branch_code"], "branch_name")
    for col in ("college_type", "status"):
        out = out.merge(one_value_per_key(sq, ["branch_code"], col), on="branch_code")
    college = one_value_per_key(sq, ["college_code"], "college_name").merge(
        one_value_per_key(sq, ["college_code"], "home_university", prefer_nonblank=True),
        on="college_code")
    return out, college


def run_stream(stream: str) -> pd.DataFrame:
    cfg = STREAMS[stream]
    print(f"\n=== {stream} (All India) ===")
    obs = []
    for fname, rlabel in cfg["files"]:
        path = RAW_PDF_DIR / stream / fname
        if not path.exists():
            raise SystemExit(f"Missing {path} — run scripts/fetch.py {stream} first")
        rows = parse_ai_text(pdftotext(path), rlabel)
        print(f"  {fname:34s} {rlabel}: {len(rows):>6,} rows")
        obs.extend(rows)
    df = pd.DataFrame(obs)
    df["score_basis"] = df["merit_exam"].map(SCORE_BASIS_OF_EXAM)
    off_scale = check_merit_tiers(df, stream, cfg["tiers"])
    df.loc[off_scale, "score"] = None
    df.loc[off_scale, "score_basis"] = OFF_SCALE_BASIS
    if off_scale.any():
        print(f"  {int(off_scale.sum())} lines past the end of the percentile list print "
              "an off-scale figure — merit number kept, score left null")

    by_choice, by_college = _state_quota_lookup(cfg["prefix"])
    df = df.merge(by_choice, on="branch_code", how="left").merge(
        by_college, on="college_code", how="left")
    unknown = df["college_type"].isna() | df["college_name"].isna()
    if unknown.any():
        raise ValueError(f"{stream}: choice codes missing from the state-quota list: "
                         f"{sorted(df.loc[unknown, 'branch_code'].unique())[:10]}")
    df.to_csv(RAW / f"MH_{cfg['prefix']}_all_india_all_rounds_{YEAR}.csv", index=False)

    # Closing = highest merit number admitted across rounds, opening = lowest,
    # with the score and exam printed on those same lines. The two can come
    # from different exams; score_basis names the closing one, and an opening
    # score from another exam is dropped rather than shipped under a wrong
    # basis.
    hi = (df.sort_values(["rank", "round"], ascending=False, kind="stable")
            .drop_duplicates(GROUP_KEYS))
    lo = df.sort_values(["rank", "round"], kind="stable").drop_duplicates(GROUP_KEYS)
    agg = (df.groupby(GROUP_KEYS).size().rename("num_rank_observations").reset_index()
             .merge(hi[GROUP_KEYS + ["rank", "score", "score_basis", "round",
                                     "college_name", "college_type", "status",
                                     "home_university", "branch_name"]]
                    .rename(columns={"rank": "closing_rank", "score": "closing_score",
                                     "round": "last_round_with_max"}),
                    on=GROUP_KEYS)
             .merge(lo[GROUP_KEYS + ["rank", "score", "score_basis"]]
                    .rename(columns={"rank": "opening_rank", "score": "opening_score",
                                     "score_basis": "opening_basis"}),
                    on=GROUP_KEYS))
    mixed = agg["opening_basis"] != agg["score_basis"]
    agg.loc[mixed, "opening_score"] = None
    print(f"  {int(mixed.sum())} buckets open and close on different merit exams "
          "— opening_score left null")

    decoded = agg["category_raw"].apply(lambda c: pd.Series(normalise_category(c)))
    decoded.columns = ["category", "gender", "sub_pool"]
    agg = pd.concat([agg, decoded], axis=1)
    if (agg["sub_pool"] == "UNKNOWN").any():
        raise ValueError(f"Undecoded seat types: "
                         f"{sorted(agg.loc[agg['sub_pool'] == 'UNKNOWN', 'category_raw'].unique())}")
    agg["state"] = STATE
    agg["cet_name"] = cfg["cet_name"]
    agg["stream"] = stream
    agg["year"] = YEAR
    agg["round"] = "+".join(r for _, r in cfg["files"]) + " (cumulative)"
    agg["last_stage_with_max"] = None
    agg["rank_basis"] = ALL_INDIA_RANK_BASIS

    out = agg[OUT_COLS].sort_values(["college_code", "branch_code", "quota", "category_raw"],
                                     kind="stable")
    path = RAW / f"MH_{cfg['prefix']}_all_india_closing_ranks_{YEAR}.csv"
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
