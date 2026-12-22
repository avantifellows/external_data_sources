# jacdelhi — JAC Delhi cutoffs

The Joint Admission Counselling, Delhi admits to B.Tech (and B.Arch at NSUT
and IGDTUW) at five Delhi institutes on JEE Main rank: DTU, NSUT, IGDTUW,
IIIT-Delhi and DSEU. DTU, NSUT, IGDTUW and DSEU keep about 15% of seats for
students who passed Class XII outside Delhi, so it is a real option for
students from other states. After each round JAC Delhi posts one cut-off PDF
per institute on its OR-CR page (https://jacdelhi.admissions.nic.in/or-cr/).
This pipeline turns the 2024-2026 PDFs into
`external_data_sources.jacdelhi_fact_cutoffs` (see
`schemas/jacdelhi_fact_cutoffs.yaml`).

```
python3 -I scripts/fetch_pdfs.py      # the PDFs listed in sources.py -> raw/pdf/
python3 -I scripts/build_clean.py     # parse + label (fetches raw from GCS if missing)
python3 -I scripts/upload_to_gcs.py   # raw PDFs + clean parquet -> gs://avantifellows-external-data/jacdelhi/
python3 -I scripts/load_bq.py         # WRITE_TRUNCATE into BigQuery
```

The PDFs are untrusted input: run everything with `python -I`. New round or
year: add its OR-CR PDFs to `PDFS` in `scripts/sources.py`, run all four.

## Coverage

| Year | Rounds | Institutes | Rows |
|---|---|---|---|
| 2024 | 1-5 | DTU, NSUT, IGDTUW, IIIT-Delhi, DSEU | 4,844 |
| 2025 | 1-5 | DTU, NSUT, IGDTUW, IIIT-Delhi | 5,151 |
| 2026 | 1-4 | DTU, NSUT, IGDTUW, IIIT-Delhi, DSEU | 5,400 |

Taken from the official site only, as it stood on 2026-12-23. Not covered:

- **DSEU 2025**: no DSEU cut-off is posted for 2025 (not on OR-CR, the notices
  or the archive pages).
- **2026 Round 5 / spot rounds**: 2026 ran four rounds; the spot and special
  spot rounds that followed posted vacancies, not ranks.
- The site also serves older cut-offs (2023 Rounds 1-5 in the archive, 2023
  Round 5, 2022 Round 4 and 2021-22 final on OR-CR). Not loaded; add them to
  `PDFS` if needed.
- NSUT 2025 Round 1 has an original and a '(Revised)' PDF; only the revised
  one is parsed (`sources.PARSED_PDFS`), both are kept in raw.

## What to know before querying

- **Closing ranks only.** Every PDF prints one number per seat bucket, the
  JEE Main CRL of the last candidate admitted. `opening_rank` is always NULL.
- **Delhi vs Outside Delhi** (`quota`). Outside-Delhi seats are few, so their
  closing ranks are much lower: DTU CSE 2025 Round 1, General was 6,105 for
  Delhi and 2,285 for Outside Delhi.
- **Sub-categories are separate pools.** `sub_category` NULL is the plain
  pool. FEMALE ('GL', female-only supernumerary seats at DTU and NSUT) closes
  later than the plain pool (DTU CSE 2025 R1 Delhi General: 7,159 vs 6,105).
  PWD, DEFENCE (with `defence_priority`), KM and SINGLE-GIRL are small pools.
  IGDTUW is a women's university, so all its seats are female-only.
- **Pooled cut-offs** (`pooled`): DTU prints one Kashmiri Migrant cut-off a
  round, and in 2024 (PwD, Defence) and 2025 Rounds 1-3 (Defence) one cut-off
  per category across all branches. `programme` is then the branch the last
  candidate took.
- **IIIT-Delhi admits on its own rank** (`iiitd_rank`: JEE Main percentile
  plus up to 2 bonus points), in two lists (`iiitd_list` 'Without Bonus' /
  'With Bonus'). Its `closing_rank` is the JEE CRL of the candidate at the
  cut-off, printed "for reference": it can jump between rounds while
  `iiitd_rank` rises steadily. 2025 Rounds 3-4 print only `iiitd_rank`.
- **B.Arch is JEE Main Paper 2** (`rank_basis`); never compare with B.Tech.
- **Labels change across years.** IIIT-Delhi 2026 codes categories its own
  way ('OPNOHS' = Open, no sub-category, Home State); DSEU writes campus codes
  with a letter O in 2024 ('CS-NO3'); DTU 2024 heads columns 'General', 'EWS'
  under a region heading and prints PwD/Defence only pooled. All are mapped to
  the same canonical columns; the printed form stays in `*_raw`.

## How the parse works

`scripts/parse_pdf.py` reads each table by word position inside the drawn
cell boxes (pdfplumber), not by pdfplumber's text order: IIIT-Delhi's narrow
2026 cells wrap a rank onto a second line ('12825' over '4' = 128254), and some
grids have merged or offset cells. Column headers (category codes, or
programme codes) give x-bands, row labels give y-bands.

Checks built in (`build_clean.py`): unique grain; known rounds, institutes and
quotas; every category code and programme mapped (an unknown one fails the
build); every unparsed cell text fails the build; ranks within 1-1.6M (Paper 2
under 100k, IIIT-Delhi rank under 30k and below the JEE rank); every listed PDF
yields rows. opening <= closing holds trivially (no opening ranks). Beyond
the build: every number of 3+ digits in each PDF's text was matched to a row
(the only unmatched ones are explained: NSUT 2024's duplicate Defence block,
the IIIT-Delhi copy errors below, a stray number outside IGDTUW 2026's table).

Corrections, all in `parse_note` (7 rows): DSEU 2024 R2 EC-E01 GNCWD printed
'-117363' (read 117363); IIIT-Delhi 2025 R5 repeats the JEE rank in the
IIIT-Delhi rank column in six cells (IIIT-Delhi rank dropped). One more fix
without a note: DTU 2025 R1 Outside Delhi SC, Production & Industrial
Engineering is drawn across two cells ('10120' over '0'); it is read as 101200.
