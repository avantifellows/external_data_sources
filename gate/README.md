# gate — GATE qualifying marks

GATE is run each year by a different IIT / IISc. After results the organiser
publishes each paper's qualifying ("pass") marks for three category groups
(GEN; OBC-NCL/EWS; SC/ST/PwD), set from the paper's mean and standard
deviation, and, from 2023 on, a Statistical and Performance Report. This
pipeline turns those documents into
`external_data_sources.gate_fact_qualifying_marks` (see
`schemas/gate_fact_qualifying_marks.yaml`; query docs and gotchas live in
data-assistant `docs/schemas/external/gate_fact_qualifying_marks.yaml`).

```
python3 scripts/build_clean.py      # parse + check (fetches raw from GCS if missing)
python3 scripts/upload_to_gcs.py    # raw + clean -> gs://avantifellows-external-data/gate/
python3 scripts/load_bq.py          # WRITE_TRUNCATE into BigQuery
```

Python 3.12 with `requirements.txt` (pdfplumber, bs4, pandas, pyarrow,
google-cloud-*). Add a year = one `Year(...)` in `scripts/sources.py`
(organiser, report PDF, cut-off page, column order, multi-session papers).

## Sources and coverage

| Year | Organiser | Document | source_kind | Rows |
|---|---|---|---|---|
| 2021 | IIT Bombay | "Result Summary of GATE 2021" PDF — a Google Drive file linked as "GATE 2021 Qualifying Marks details" from the official gate.iitb.ac.in homepage (the archived homepage is kept as provenance) | `official_off_domain` | 99 (33 papers) |
| 2022 | IIT Kharagpur | **Gap** — no official per-paper qualifying-marks document found (cut-offs appeared only in the logged-in GOAPS view; see `raw/GAPS.md`) | — | 0 |
| 2023 | IIT Kanpur | Statistical Report — gate.iitk.ac.in no longer resolves, so the archive.org raw copy of the official URL | `wayback` | 105 (35) |
| 2024 | IISc | Statistical and Performance Report + HTML cut-off page | `official` | 108 (36) |
| 2025 | IIT Roorkee | same | `official` | 108 (36) |
| 2026 | IIT Guwahati | same | `official` | 108 (36) |

What the build checks (it fails, not warns):
- each year parses exactly its expected papers, once each;
- 2024-2026: the HTML cut-off page equals the PDF on registered, appeared and
  all three cut-offs, paper by paper; the page's TOTAL row equals the sum;
- 2023-2026: each paper's category-wise registered / appeared / qualified
  (GEN, GEN-EWS, OBC-NCL, SC, ST table) sums to the paper totals;
- unique grain `(year, paper_code, category)`.
`scripts/build_clean.py` rebuilt from GCS on an empty folder gives an
identical parquet.

## What to know before querying

- **Paper stats repeat on the three category rows** — filter
  `category = 'GEN'` to count papers or sum candidates (sums are paper
  attempts; a two-paper candidate counts twice).
- **The General formula changed in 2025**: `max(25, mean + SD)` up to 2024,
  `max(25, min(40, mean + SD))` from 2025 (brochures in `raw/gate-brochure/`).
  OBC-NCL/EWS = 0.9 x GEN, SC/ST/PwD = 2/3 x GEN. `rule_expected_marks` and
  `rule_violation` check every row; one row is off by more than 0.1 —
  2021 PE GEN printed 52.4 vs mean + SD = 51.4 — and is kept as printed.
- **One source correction**: the 2023 report's paper-wise table prints EC and
  EE "Registered" swapped (70,361 / 58,342); its own category table sums to
  EC 58,342 / EE 70,361, which are loaded (`data_note`; asserted in
  `sources.SOURCE_CORRECTIONS`).
- **Paper codes**: canonical `paper_code` uses GATE 2026 spelling ('GG-1',
  'GG-2', 'XH-C1'..'XH-C6'); printed forms ('GG (Geology)', 'GG-G1', 'GG1',
  'GGB1', 'XHC1') are normalised; `paper_code_raw` keeps the print.
- **Normalised marks**: multi-session papers (CE/CS/ME 2021, CE 2023, CE/CS
  2024-26) have `marks_type = 'normalised'`.
- 2021 has no registered / qualified counts and no GATE scores;
  `pct_qualified` is printed in 2021 and computed for 2023+.
- `qualifying_score` (GATE score of 1000) can be negative for SC/ST/PwD — as
  published.

## Not loaded (could be added)

- Category-wise registered / appeared / qualified (GEN, GEN-EWS, OBC-NCL, SC,
  ST) from the 2023-2026 reports — parsed only as a reconciliation check.
- Mark / score distributions, gender and state tables in the reports.
- M.Tech admission cut-offs (CCMT is the `ccmt/` pipeline; COAP / IISc
  per-institute files sit in the intake folder, not here).
