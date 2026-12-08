# mhtcet/

Maharashtra CAP admission cutoffs — the closing rank, and the percentile /
score the CET Cell prints with it, for every (college, course, quota pool,
category) seat bucket across four streams: the state-quota seats Maharashtra
candidates compete for, and the All India seats open to candidates from
outside the state. 62,410 rows, 948 colleges, 2025-26 cycle.

New here? Read [`schemas/README.md`](schemas/README.md) — "MHT-CET in 60
seconds" — before querying. The reservation codes are not self-explanatory and
one of them is easy to get backwards.

## Pipeline shape

```
CET Cell portals (fe2025 / ph2025 / bdesigncap2025 .mahacet.org, arch2025.mahacet.org.in)
       │  scripts/fetch.py            download the CAP PDFs
       ▼
mhtcet/raw/pdfs/<stream>/*.pdf                              (gitignored, 257 official PDFs)
       │  scripts/parse_cap_pdfs.py   engineering / pharmacy / B.Design state-quota cutoff lists
       │  scripts/parse_ai_pdfs.py    the same streams' All India cutoff lists (after parse_cap_pdfs)
       │  scripts/parse_arch_pdfs.py  architecture allotment lists
       ▼
mhtcet/raw/MH_{engg,pharm,arch,bdesign}_state_quota_closing_ranks_2025.csv   (gitignored)
mhtcet/raw/MH_{engg,pharm,bdesign}_state_quota_all_stages_2025.csv           (gitignored, one row per printed cell)
mhtcet/raw/MH_{engg,pharm,bdesign}_all_india_closing_ranks_2025.csv          (gitignored)
mhtcet/raw/MH_{engg,pharm,bdesign}_all_india_all_rounds_2025.csv             (gitignored, one row per printed line)
       │  scripts/audit_raw.py        report suspicious rows (optional)
       │  scripts/build_clean.py      union streams, type, validate anchors
       ▼
mhtcet/clean/mhtcet_fact_cutoffs.parquet                    (gitignored)
       │  scripts/upload_to_gcs.py    stage PDFs + raw + clean to GCS
       ▼
gs://avantifellows-external-data/mhtcet/{raw,raw/pdfs,clean}/
       │  scripts/load_bq.py          load_table_from_uri, PARQUET, WRITE_TRUNCATE
       ▼
avantifellows.external_data_sources.mhtcet_fact_cutoffs     (asia-south1)
```

**Single source of truth for paths: [`scripts/sources.py`](scripts/sources.py).**

## Upstream / provenance

The State CET Cell runs ~10 parallel CAPs, each on its own portal subdomain.
Four publish per-college cutoffs as parseable PDFs and are covered here:

| stream | portal | rows | source shape | bracketed figure |
|---|---|---:|---|---|
| engineering | `fe2025.mahacet.org` | 47,054 + 2,036 All India | 4 CAP round cutoff PDFs, + 4 All India | MHT-CET merit percentile; All India: JEE Main / MHT-CET / NEET percentile |
| pharmacy | `ph2025.mahacet.org` | 11,704 + 539 All India | same layout as engineering | "merit score" (the MHT-CET percentile scale); All India: NEET / MHT-CET percentile |
| architecture | `arch2025.mahacet.org.in` | 1,055 | 234 per-institute × per-round allotment PDFs (SPA portal) | B.Arch merit score, NATA/2 + XII %, out of 200 |
| bdesign | `bdesigncap2025.mahacet.org` | 20 + 2 All India | 3 cutoff PDFs (no CAP I on the portal), + 1 All India | MAH-B.Design CET / UCEED score |

Every cutoff cell prints the last merit number admitted with that figure in
brackets underneath. It ships as `opening_score` / `closing_score`, with
`score_basis` naming which of the four it is.

The parsers were ported from the archived
[`avantifellows/futures-v2`](https://github.com/avantifellows/futures-v2)
(`state_cet/scrape/scripts/state_MH.py`, `state_MH_arch.py`, `download_MH*.py`,
`validate_MH.py`, `test_state_MH.py`) in December 2026, and fixed on the way —
see "What the port changed" below. Streams not covered: agriculture (MCAER
publishes no per-college closing ranks), 5-yr LL.B and B.HMCT (no
batch-downloadable source).

All 257 official PDFs are mirrored to
`gs://avantifellows-external-data/mhtcet/raw/pdfs/<stream>/`, so any number in
the fact table can be traced back to the page it came from without re-scraping
the CET Cell. They are gitignored — large binaries belong in GCS, never in git.

> **Scope: every college type ships.** `college_type` is a column, so
> government scope is a query
> (`college_type IN ('Govt','Govt-Aided','State-Univ-Dept')` → 3,768 rows,
> 38 colleges). Private/minority/deemed institutes are the remaining ~56k rows.

## Commands

```bash
brew install poppler   # the parsers shell out to `pdftotext -layout`

python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 1. Source PDFs: from GCS (quickest, and the only way once the portals go offline) ...
gsutil -m cp -r gs://avantifellows-external-data/mhtcet/raw/pdfs raw/
#    ... or from the CET Cell portals
.venv/bin/python scripts/fetch.py

# 2. Parse → raw CSVs (each fails loudly rather than guess; see the docstrings)
.venv/bin/python scripts/test_parsers.py
.venv/bin/python scripts/parse_cap_pdfs.py
.venv/bin/python scripts/parse_ai_pdfs.py     # reads parse_cap_pdfs.py's output for names / status
.venv/bin/python scripts/parse_arch_pdfs.py
.venv/bin/python scripts/audit_raw.py

# 3. Build clean parquet (validates anchors + declared grain)
.venv/bin/python scripts/build_clean.py --dry-run
.venv/bin/python scripts/build_clean.py

# 4. Stage to GCS (raw + per-cell CSVs + clean parquet; --with-pdfs to include the PDFs)
.venv/bin/python scripts/upload_to_gcs.py --dry-run
.venv/bin/python scripts/upload_to_gcs.py

# 5. Load GCS → BQ
.venv/bin/python scripts/load_bq.py --dry-run
.venv/bin/python scripts/load_bq.py
```

## Tables

| Table | Grain | Rows | Clustering |
|---|---|---:|---|
| `mhtcet_fact_cutoffs` | (stream, college_code, branch_code, quota, category_raw, college_type, year) | 62,410 | year, stream, category, college_code |

Column docs: [`schemas/mhtcet_fact_cutoffs.yaml`](schemas/mhtcet_fact_cutoffs.yaml).

## What the port changed (December 2026)

Against the futures-v2 output (59,380 rows) every difference traces to one of
these:

1. **Percentile / score kept.** futures-v2 blanked out the bracketed figures,
   so engineering, pharmacy and B.Design had no score although every cell
   prints one. Each figure is now paired with the merit number printed above it
   (same left edge, one-for-one, or the parse fails), and the scores are checked
   to follow the merit numbers.
2. **Lettered choice codes are their own courses.** F (female-only), U
   (un-aided), K (Konkan) and L (regional language) courses carry a letter on
   the choice code (`0301682370U`). futures-v2 matched ten digits only, so their
   cutoffs were merged into whichever course was printed before them — ~45 lists
   per round in engineering, 7 in pharmacy — and two female-only architecture
   institutes were dropped. In engineering that is 640 rows for those courses
   and 251 merged-in buckets gone from the courses they had been folded into,
   whose closing ranks are corrected.
3. **Overflow columns.** A table too wide for the page prints its last columns
   at the top of the next page with no "Stage" line; futures-v2 read them
   against the previous page's columns (06273 / 0627337210: DEFRNT2S 11583 was
   stored as GOPENS).
4. **Single-digit merit numbers** are kept (ICT Mumbai pharmacy LOPENS closed
   at 5), and page-header numbers ("2025", "26", "(4 Years)") no longer parse as
   ranks.
5. **Architecture status** that wrapped into the "Home University:" label made
   3472 look Private-Unaided in one round; it now takes the full status printed
   in the other rounds.
6. `last_round_with_max` is the latest round in which the closing rank was
   reached (futures-v2 picked an arbitrary one on ties).
7. **Architecture: every allotment row, under its own section.** futures-v2
   read 8,836 of the 10,626 allotment rows: minority seats coded `MI-MH` /
   `MI-AI` (767), rows carrying the `$` / `#` / `/DEF` flags, and rows whose
   gender, category and seat type wrapped under a long name were all skipped.
   It also knew none of the "State Level Seats", "All India Seats", EWS,
   orphan or minority-to-other headings, so those rows were filed under the
   previous section — 171 State Level / All India buckets read as Home/Other
   ones — or, before any known heading, dropped (institute 2113 lost all of
   Round 1). The parser now counts: every candidate row must parse and every
   heading must be known, or the run fails. Architecture: 983 → 1,055 buckets,
   55 → 59 institutes; 58 buckets present in both changed closing rank.
   `quota` gains 'All India', 'Minority → Non-Minority', 'Minority → All India'
   and 'Maharashtra State → All India' for architecture.
8. **All India seats (new).** futures-v2 never parsed the All India cutoff
   lists, so a student from outside Maharashtra had no cutoffs that applied to
   them. `parse_ai_pdfs.py` reads all 9 (engineering CAP I-IV, pharmacy CAP
   I-IV, B.Design CAP II): 2,577 buckets under 'All India', 'Minority → All
   India' and 'Maharashtra State → All India', ranked on the All India merit
   list (`rank_basis` 'CET Cell All India Merit No.'). Every printed line is
   counted; serial numbers must run 1..n; each line must carry exactly one
   Merit Exam cell. The list is tiered — engineering puts JEE Main candidates
   (and, for Bio Technology / Food Technology-type courses, NEET candidates on
   one percentile order) ahead of every MHT-CET candidate, pharmacy NEET ahead
   of MHT-CET — and the parser fails if tiers overlap or a score rises more
   than 8 points against merit. So `score_basis` is per row for these.
   Pharmacy's CAP I All India PDF had never reached the GCS mirror; it was
   fetched and added (257 PDFs). 7 engineering CAP IV lines past the end of
   the percentile list print two-decimal figures the legend doesn't explain:
   their merit numbers ship, their scores don't.

## Refresh checklist

`build_clean.py` hard-asserts row counts per stream and named anchors (VJTI
CSE 103/119 at 99.9456266; college 03016 retaining both funding pools). Those
assertions are **meant** to fail on a refresh — when they do, confirm the
change is real (CET Cell republished, or a parser fix) and update the expected
values in the same commit, never silently. For a new cycle, `fetch.py` needs the
new portal host names and MenuIds, and the parsers' file lists the new year.
