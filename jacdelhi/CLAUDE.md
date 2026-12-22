# CLAUDE.md — jacdelhi

Source-level orientation for the JAC Delhi cutoffs pipeline. Read the
top-level `../CLAUDE.md` for cross-cutting repo conventions first.

## What this source is

JAC Delhi's round-wise closing ranks, 2024-2026, for DTU, NSUT, IGDTUW,
IIIT-Delhi and DSEU: one PDF per institute per round from the OR-CR page
(https://jacdelhi.admissions.nic.in/or-cr/). Real PDF parsing (the `nmc/` /
`moe/` shape), GCS-first raw like `jacchd/` (`fetch_raw()` in
`build_clean.py`). The PDFs are untrusted input: run scripts with `python -I`.

## Layout

```
jacdelhi/
├── scripts/
│   ├── sources.py        # PDF manifest (PDFS, PARSED_PDFS) + TABLES; single source of truth
│   ├── fetch_pdfs.py     # official site -> raw/pdf/<year>_r<round>_<inst>[_revised].pdf
│   ├── parse_pdf.py      # one PDF page -> long cells, by word position inside drawn cell boxes
│   ├── build_clean.py    # label + checks -> clean/jacdelhi_fact_cutoffs.parquet
│   ├── upload_to_gcs.py  # raw PDFs + clean parquet -> gs://…/jacdelhi/{raw/pdf,clean}/
│   └── load_bq.py        # GCS clean/ -> avantifellows.external_data_sources.jacdelhi_fact_cutoffs (WRITE_TRUNCATE)
├── schemas/jacdelhi_fact_cutoffs.yaml
├── raw/     (gitignored; local cache — GCS is canonical)
└── clean/   (gitignored)
```

## The table

`jacdelhi_fact_cutoffs`, grain `(year, round, institute_short,
programme_raw, quota, category_raw, iiitd_list)`.

## Gotchas (all handled in build_clean.py / parse_pdf.py)

- Closing ranks only; opening_rank is always NULL.
- Five layouts, each changing by year: DTU/NSUT/DSEU are branch x category
  code, IGDTUW/IIIT-Delhi are category code x programme. IIIT-Delhi has JEE /
  IIIT sub-columns whose order flips by round, and 2026 wraps long ranks onto
  a second line inside the cell. Read by position, never by text order.
- IIIT-Delhi admits on iiitd_rank; its closing_rank is "for reference".
- Pooled cut-offs (one per sub-category, programme = branch of last admit):
  DTU KM always, DTU 2024 PD/CW, DTU 2025 R1-3 CW. NSUT 2024's pooled block
  repeats per-branch numbers and is dropped.
- A new category code, programme or unparsable cell fails the build.
