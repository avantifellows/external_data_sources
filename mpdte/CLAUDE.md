# CLAUDE.md — mpdte

Orientation for the MP DTE B.Tech OR-CR pipeline. Read `../CLAUDE.md` first.

## What this source is

DTE Madhya Pradesh's published opening / closing ranks for B.E./B.Tech,
2024-2026: five text PDFs a year (RF, FU, SR, TR, SL — see
`scripts/sources.py`), parsed with pdfplumber. Raw PDFs gitignored; GCS
canonical (`fetch_raw()` in `build_clean.py`). B.Arch is a separate DTE
course with its own files and is not loaded here.

## Layout

```
mpdte/
├── scripts/
│   ├── sources.py        # years, round codes, URL template, GCS/BQ config
│   ├── fetch_pdfs.py     # dte.mponline.gov.in -> raw/BE_<code>_<year>.pdf
│   ├── build_clean.py    # parse + label -> clean/mpdte_fact_cutoffs.parquet
│   ├── upload_to_gcs.py  # PDFs + parquet -> gs://…/mpdte/{raw,clean}/
│   └── load_bq.py        # GCS clean/ -> BigQuery (WRITE_TRUNCATE)
├── codemaps/branch_codes.csv   # DTE branch code -> name (DTE's own list)
├── schemas/mpdte_fact_cutoffs.yaml
├── raw/     (gitignored)
└── clean/   (gitignored)
```

## Gotchas (all handled in build_clean.py)

- Columns differ by year and round; they are found by header words. The
  header is printed rotated, so pdfplumber reads it reversed ("EMAN").
- `rank_basis`: JEE Main CRL (RF/FU/SR, SL entrance rows), DTE
  qualifying-exam merit rank (TR), DTE internal-sliding list position (SL
  qualifying rows). Never compare across.
- 2025's SR / TR / SL add the candidate's own category
  (`eligible_category_raw`) next to the seat's; it is part of the grain.
- Cells wrap; a line ending in '-' wrapped mid-word ("SISTec-|E").
- A new branch code fails the build until `codemaps/branch_codes.csv` has
  it. Four 2024-25 codes (BEIL, CMPS, EAPE, LG) are not on DTE's branch
  list and keep `branch` NULL.
