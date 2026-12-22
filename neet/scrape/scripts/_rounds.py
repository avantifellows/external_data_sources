"""Shared output contract for the per-round state parsers (10_ onwards).

Every parser writes two CSVs into neet/extracted/:
  <name>_by_round.csv  one row per (bucket, round), as published or as derived
  <name>_closing.csv   one row per bucket: the closing rank over the REGULAR rounds

A bucket is (institute, program, category_raw, seat_type, seat_gender). Most boards
publish each round's FRESH allotments only (Bihar, MP, Jharkhand: checked per board in
the parser docstrings), so the last regular round alone would drop every college that
filled in round 1. The closing rank is therefore the MAX rank admitted over the
regular rounds. Stray / special-stray vacancy rounds are left out: they fill leftover
seats far down the list and are not what a student plans around.

No personal columns ever reach these files; allotment lists are reduced to
(bucket, rank) before anything is written.
"""
from __future__ import annotations

import csv
from pathlib import Path

NEET = Path(__file__).resolve().parents[2]
RAW = NEET / "raw"
EXTRACTED = NEET / "extracted"

COLUMNS = ["track", "college_state", "institute", "program", "category_raw",
           "category_label", "seat_type", "seat_gender", "closing_rank", "opening_rank",
           "rank_space", "round", "exam_year", "source", "college_type_source"]

BUCKET = ("institute", "program", "category_raw", "seat_type", "seat_gender")


def write(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLUMNS})
    print(f"  wrote {path.relative_to(NEET)}  ({len(rows)} rows)")


def close_over_rounds(by_round: list[dict], regular: list[str], label: str,
                      source: str) -> list[dict]:
    """Collapse per-round rows to one row per bucket: max closing, min opening,
    over the rounds named in `regular` only."""
    best: dict[tuple, dict] = {}
    for r in by_round:
        if r["round"] not in regular:
            continue
        k = tuple(r[c] for c in BUCKET)
        cur = best.get(k)
        if cur is None:
            best[k] = dict(r, round=label, source=source)
            continue
        cur["closing_rank"] = max(int(cur["closing_rank"]), int(r["closing_rank"]))
        if r.get("opening_rank") not in ("", None):
            o = int(r["opening_rank"])
            cur["opening_rank"] = o if cur.get("opening_rank") in ("", None) else min(int(cur["opening_rank"]), o)
    return list(best.values())


def assert_unique(rows: list[dict]) -> None:
    seen = set()
    for r in rows:
        k = tuple(r[c] for c in BUCKET)
        if k in seen:
            raise SystemExit(f"duplicate bucket {k}")
        seen.add(k)
