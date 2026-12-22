# CLAUDE.md — ipucet

Orientation for the GGSIPU B.Tech cut-off pipeline. Read `../CLAUDE.md`
first.

- `scripts/sources.py` lists every report PDF (year, round, CDN URL, layout).
  `parse=False` marks the page scans (2024 R3, 2025 R2-R3): fetched and
  archived, never parsed.
- `scripts/build_clean.py` reads two layouts with pdfplumber tables: 'long'
  (2024, one row per category; page-top spill-over rows re-joined, the
  abbreviation table skipped) and 'wide' (2025+, one column per category
  code, read by header since the order changes between reports).
- Institutes resolve through `INSTITUTES` (pattern -> canonical name, short
  name, school/affiliated, city, state). A new college fails the build until
  it gets a line there.
- Raw PDFs gitignored; GCS canonical (`fetch_raw()`).
