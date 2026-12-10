# ipm — IIM Integrated Programme in Management cut-offs

Cut-offs for the IIMs' 5-year Integrated Programme in Management (IPM), from
the institutes' own documents, as one long table:
`external_data_sources.ipm_fact_cutoffs` (see `schemas/ipm_fact_cutoffs.yaml`;
query docs and gotchas live in data-assistant
`docs/schemas/external/ipm_fact_cutoffs.yaml`).

```
python3 scripts/build_clean.py      # parse + check (fetches raw from GCS if missing)
python3 scripts/upload_to_gcs.py    # whole raw intake folder + clean -> gs://avantifellows-external-data/ipm/
python3 scripts/load_bq.py          # WRITE_TRUNCATE into BigQuery
```

Python 3.12 with `requirements.txt`. Add a year = one `Doc(...)` in
`scripts/sources.py` (+ a Bodh Gaya parser if its layout changed again).

## Sources and coverage

| Exam | Institute | Document | Years (rows) |
|---|---|---|---|
| IPMAT Indore | IIM Indore | RTI summary per batch: category x section minimum raw marks for the PI eligible pool + min / max ATS in that pool | 2023 (24, wayback), 2025 (24, wayback), 2026 (24) |
| IPMAT Rohtak | IIM Rohtak | "Summary of IPM Aptitude Test": overall raw-mark minimum per category for the PI shortlist (of 480) | 2023 (9), 2024 (9), 2025 (10), 2026 (10) |
| JIPMAT | IIM Bodh Gaya | JIPMAT result summary: sectional cut-offs (QA / DI / VA) + total-score cut-offs for Type I offer, Type II waitlist, (2026) Type III pool; gender-neutral vs supernumerary-girls seats from 2025 | 2023 (30), 2024 (53), 2025 (70), 2026 (54) |

**Indore 2023 and 2025**: the official RTI files were removed from
iimidr.ac.in; the bytes are archive.org raw captures of the official URLs
(`source_kind = 'wayback'`, both URLs kept; approved by the owner).

What the build checks (it fails, not warns):
- every Indore and Rohtak number (128 values, plus the counts beside them —
  440 in all) equals an independent hand transcription
  (`transcribed/indore_rohtak_cutoffs_transcribed.csv`, checked against
  pdftotext when it was made);
- Rohtak category counts sum to the printed Total and to the PI-shortlist
  table; Indore ATS counts equal the sectional-pool counts and sum to the
  printed total; Bodh Gaya 2023 and 2024 counts sum to their printed totals;
- each Bodh Gaya layout is parsed explicitly with its token lists asserted
  (rows were also checked by eye against the rendered pages);
- `min_marks <= out_of`; unique grain
  `(exam, year, stage, category_raw, pool, section)`.
`scripts/build_clean.py` rebuilt from GCS on an empty folder gives an
identical parquet.

## What to know before querying

- **The three exams publish different things** (see the table above);
  `min_marks` is not comparable across exams or `score_type`.
- **Units**: `score_type` is `raw_marks`, `scaled_score` (Indore ATS: 0-100,
  min-max normalised within each year's pool, so not comparable across years)
  or `percentile` (Bodh Gaya 2025 only — its sectional and overall cut-offs are
  JIPMAT percentiles; 2023, 2024 and 2026 sectional cut-offs are raw section
  scores). Bodh Gaya total-score cut-offs print no unit; they exceed 100, so
  they are read as raw JIPMAT totals of 400.
- **out_of**: Rohtak 480 (120 MCQ x 4; from the 2026 admission page, earlier
  years assumed). JIPMAT 132 / 132 / 136, total 400 (2026 NTA bulletin; the
  2023-24 score distributions top out at exactly 132 and 136). Indore never
  states section maxima, so NULL.
- **PwD**: `category = 'PwD'` on every PwD / DAP row (so `category = 'SC'` is
  SC without disability); `pwd_base_category` holds the vertical category
  where the source splits PwD. Bodh Gaya 2024-25 print one merged cell for all
  PwD sub-categories; the value is repeated per sub-category (noted per row).
- **No cut-off printed**: Bodh Gaya prints `**` (2024) or `0` (2025 Type I
  PwD-NCOBC, PwD-ST); `min_marks` is NULL and `value_raw` keeps the print.
- Bodh Gaya 2026's Type II girls column is headed "SGN*" — a typo for SNG.

## Gaps (not loaded)

- **IPMAT Indore 2022 and 2024**: RTI sheets removed from the site and never
  archived by Wayback.
- **IPMAT Rohtak 2022**: not found (site rebuilt in 2023).
- **IIM Jammu (JIPMAT)**: publishes no closing cut-offs, only ex-ante
  percentile floors; results are per-candidate logins. NTA publishes no
  JIPMAT cut-offs.
- **Other IIMs using IPMAT scores** (Ranchi 2024 PI shortlist only; Shillong
  publishes none; Amritsar, Sirmaur's BMS) — documents are in raw/ but not
  transcribed. See `raw/GAPS.md`.
- Bodh Gaya 2024 "Summary of Counts" (Type I/II/III offers by gender) — the
  text layer loses blank cells; not loaded.
