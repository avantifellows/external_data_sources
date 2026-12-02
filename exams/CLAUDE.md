# CLAUDE.md — exams

Entrance-exam participation by gender, read from each exam's official result
release. Read `../CLAUDE.md` first, then `README.md`.

- **The numbers are transcribed, not parsed.** Releases change layout every
  year and several are scans, so each printed number is one row in
  `sources/figures/<exam>.csv` (format: `sources/figures/FORMAT.md`).
  `build_clean.py` is the check: it re-reads every archived file and stops if
  a number is not on the page it is attributed to (text PDFs; OCR misses on
  scanned pages are listed, not fatal — those were read by eye) or if parts
  do not sum to the printed totals.
- **Transcribe totals too.** The sum checks need the printed All rows.
- **Never compute a figure into the CSV.** A dash in the release is 0 with
  `note: printed '-'`. A table that does not add up is kept as printed with
  `sum_exempt=1` and the arithmetic in `note`.
- **A release that prints an earlier year** (NEET's two-year tables, CUET's
  2025 column) gets `exam_year` on the row; `is_preferred` picks the
  own-year release, else the latest. Two different values for one fact in
  one release need `superseded=1` on the weaker one.
- **Adding an exam or a year:** a row in `sources/releases.csv` (origin =
  where you got the file; URL if official), `archive_releases.py --only <id>`,
  the figures CSV, `build_clean.py`, `upload_to_gcs.py`, `load_bq.py`. A new
  exam code also goes in `EXAMS` in `scripts/sources.py`.
- **No student data.** Releases carry topper names and roll numbers; never
  transcribe those.
