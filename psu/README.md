# psu — PSU recruitment-through-GATE cut-offs

Public-sector companies (PSUs) hire engineers on GATE marks: they call the top candidates
per post and category for group discussion / interview, and some publish the cut-off.
These are **recruitment thresholds set by each company, not GATE qualifying marks**.
This pipeline transcribes the official notices into
`avantifellows.external_data_sources.psu_fact_gate_cutoffs` (379 rows; see
`schemas/psu_fact_gate_cutoffs.yaml`).

```
python3 scripts/transcribe_notices.py transcribed/psu_gate_cutoffs.csv   # the hand transcription
python3 scripts/build_clean.py     # verify against the PDFs + label -> clean/*.parquet (raw from GCS if missing)
python3 scripts/upload_to_gcs.py   # raw notices + CSV + parquet -> gs://avantifellows-external-data/psu/
python3 scripts/load_bq.py         # WRITE_TRUNCATE, then row-count and grain re-check in BigQuery
```
Needs `pdftotext` (poppler). Python deps in `requirements.txt`.

## Coverage

| company | drive (recruitment_year) | GATE year | posts | stage | rows |
|---|---|---|---|---|---|
| POWERGRID | ET-2025, Advt CC/07/2024 | 2025 | EE, CE, EC, CS | call for DV/GD/interview | 22 |
| POWERGRID | ET-2024, Advt CC/08/2023 (+ 2nd round CE, EC) | 2024 | EE, CE, EC, CS | call for interview | 34 |
| POWERGRID | ET-2023, two drives (Advt CC/11/2023; and a notice without advt no.) | 2023 | EE, CE, EC, CS | call for GD/interview | 42 |
| NHPC | TE, Advt NH/Rectt/02/2022 (Civil; Mech 2nd phase; Elect 3rd + 5th phase) | 2022 | Civil, Mech, Elect | last provisionally selected | 24 |
| NHPC | TE (Mech) Special Recruitment Drive, Advt NH/Rectt/03/2023 | 2022 | Mech | last provisionally selected | 4 |
| NHPC | TE/TO, Advt NH/Rectt/04/2023-24, additional lists | 2023 | E&C, IT | call for GD/PI | 8 |
| NHPC | TE (Civil) SRD, Advt NH/Rectt/02/2026 | 2024/2025 | Civil | last selected, **composite** marks | 4 |
| ONGC | Graduate Trainees | 2019 | 21 posts | call for interview (GATE score /1000) | 115 |
| ONGC | Graduate Trainees, Advt 3/2021(R&P) | 2021 | 20 posts | call for interview (GATE score /1000) | 94 |
| BHEL | ET recruitment 2016 | 2016 | Mech, Elect, Electronics, Metallurgy | interview (GATE marks) + final selection (composite) | 32 |

Cells printed `-`, `No Post`, `None Qualified`, `No candidate available/applied` produce no row.

## Verification (build_clean.py, every run)
- 379 / 379 values found on their stated PDF page (`pdftotext -layout`), with multiplicity;
  307 of them (POWERGRID, ONGC) also checked to sit on the same line as their category label.
- Every printed number on those pages not in the table was accounted for (serial numbers,
  post IDs, phone numbers, "Sector-33", "out of 100").
- sha256 of all 26 raw files pinned in `scripts/sources.py`; grain unique (checked again in BigQuery).

## Gotchas
- **Three scales** — `cutoff_type`: `gate_marks` (out of 100), `gate_score` (out of 1000, ONGC),
  `composite_marks` (GATE + GD/interview, out of 100). Never compare across them.
- **Two stages** — `shortlist_interview` (called for interview) vs `final_selection` (last
  selected). NHPC publishes mostly the latter; it is the harder bar.
- ONGC 2021 Geophysicist (Surface) ST prints **-51**: GATE scores below the qualifying mark can be
  negative; kept as printed.
- NHPC's selected-list notices also say ties were broken by age; the value is still the last
  selected candidate's GATE mark.
- POWERGRID ran **two** GATE-2023 drives. `Cutoff_Marks_All_Discipline.pdf` prints no advt number
  (`advt_no` NULL; most likely CC/06/2022, not confirmed).
- `OBC` on NHPC / ONGC / BHEL notices is mapped to `OBC-NCL` (central PSU reservation is for the
  non-creamy layer); `category_raw` keeps what was printed.

## Not included (and why)
- **NTPC**: the recruitment portal lists shortlists but no cut-off values were found on it.
- **GAIL, NLC India**: advertisements describe the GATE-mark rules; no values published.
- **NHPC** `67c303ce84dbc.pdf` (Advt 04/2023-24 main GD/PI list) prints registration numbers only;
  the 24.12.2024 main shortlist notices (4817/4819) that the additional lists refer to were not
  found; the 2025-26 advertisements (`details_1795*`) are rules, not values.
- IOCL, BPCL, HPCL, NPCIL, Coal India, AAI, SAIL, THDC, SJVN: no official cut-off notice found.
- Aggregator "PSU cut-off" tables were not used.

## PII
POWERGRID notices list application IDs; NHPC notices list names, registration numbers and a
date of birth (tie-break). None of that is transcribed. Those PDFs are private (GCS) and
**must not be republished as-is**.

What is public (`open_data/publish.py`, group "PSU recruitment via GATE"):
- the seven notices that print nothing but cut-offs, as published (BHEL 2016, ONGC 2019 + 2021,
  POWERGRID's four 2023-24 cut-off sheets);
- **12 redacted copies** from `gs://avantifellows-external-data/psu/raw_redacted/`, titled
  "... (personal details removed)": POWERGRID's four GATE-2025 shortlist notices and NHPC's
  eight notices that print cut-offs (645cb, 6470a, 64aec, 6538b, 666b0, 678f7fc, 678f7fd,
  details_1786682250). Removed: every POWERGRID application ID; every NHPC registration number,
  candidate name, and the tie-break date of birth of the last selected candidate. Kept: notice
  text, dates, post, category, every cut-off table, NHPC/POWERGRID logos and office contacts.
  Redaction is true removal (PyMuPDF `apply_redactions`, text and glyphs deleted, black boxes
  left), then metadata/XMP (staff author names), links, structure tree and outlines are stripped;
- the clean table, whose `source_url` links every row to the company's own copy.

Not public: `nhpc_67c303ce84dbc.pdf` (registration numbers only, no values, so nothing left worth
publishing), the two NHPC 2026 advertisements and the 2022 SRD FAQ (rules, no values).

To rebuild the redacted copies: put the originals in `raw/`, then
`python -I scripts/redact_notices.py raw raw_redacted && python -I scripts/verify_redacted.py raw raw_redacted`.
The verifier builds every application ID, registration number, name (and each name token) and
DOB from the ORIGINAL's text and fails if any survives in the redacted text layer, raw PDF
objects/streams or metadata, or if any non-personal word went missing. Look at a rendered page
of each file before uploading.
