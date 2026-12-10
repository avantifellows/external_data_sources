# CLAUDE.md — gate

Orientation for the GATE qualifying-marks pipeline. Read `../CLAUDE.md`
first, then `README.md`.

- `scripts/sources.py` is the provenance registry: one `Year` per GATE year
  (organiser, report PDF + official URL, archive URL, `source_kind`, HTML
  cut-off page, column order of the qualifying-marks table, multi-session
  papers, printed category headers) plus the canonical paper list and the
  one documented source correction (`SOURCE_CORRECTIONS`).
- `scripts/build_clean.py` reads the PDFs with pdfplumber. Column order
  differs (2023 prints SD before mean; 2024+ print Mt, mean, SD); 2021 wraps
  XH rows over three lines. Paper codes are normalised by `canonical()`.
- The build fails on any reconciliation miss (HTML vs PDF, category counts vs
  paper totals, expected paper set). Rule violations are flagged in
  `rule_violation`, never corrected.
- raw/ mirrors the intake folder `~/futures-data/gate/raw` (gate-qualifying,
  gate-brochure, MANIFEST.csv, GAPS.md); gitignored, canonical copy on GCS
  (`fetch_raw()` pulls what's missing). The ccmt/ and coap/ intake folders
  belong to other pipelines.
