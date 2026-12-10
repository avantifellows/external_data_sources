# cat — IIM shortlisting minimums on CAT percentiles

Every IIM publishes the **minimum CAT percentiles** — sectional (VARC, DILR, QA)
and/or overall, by category — a candidate needs to be considered for its PI
shortlist. The smaller IIMs publish one joint table through CAP (Common Admission
Process) and, from 2026, JAP (Joint Admission Process). This pipeline turns those
tables into `external_data_sources.cat_fact_cutoffs` (see
`schemas/cat_fact_cutoffs.yaml`): 758 rows, admission cycles 2023-25 to 2027-29.

**These are eligibility minimums, not cut-offs of admitted students.** Clearing
them gets a candidate into the pool; the PI call then goes by a composite score
(CAT plus academics, work experience, diversity) and the actual bar is higher.

```
python3 scripts/check_verification.py   # compare transcription with the independent second pass; set verified
python3 scripts/build_clean.py          # validate + write clean/cat_fact_cutoffs.{parquet,csv}
python3 scripts/upload_to_gcs.py        # raw archive + extracted CSVs + clean -> gs://avantifellows-external-data/cat/
python3 scripts/load_bq.py              # WRITE_TRUNCATE into BigQuery, prints per-cycle counts
```

Python: the shared venv `/Users/surya/.venvs/eds` (3.12) or `pip install -r requirements.txt`;
`pdftotext` (poppler) for the verification text check. `raw/` holds the archived
documents (gitignored; `gs://avantifellows-external-data/cat/raw/`).

## How the data was made

1. **Source archive.** Policy PDFs / pages from each IIM's own site, iimcat.ac.in,
   and the CAP/JAP portals, or Wayback captures of those official URLs (the IIMs
   delete old files). IIM Jammu's CAP and SAP notices are Google Drive files linked
   from its official policy page (`source_kind = 'official_offdomain'`). Nothing
   from coaching sites or aggregators. The collector's `MANIFEST.csv` (sha256,
   URL, what each file really holds), `GAPS.md` and search logs are staged with the
   raw files. `scripts/sources.py` registers every file a row cites, with its
   official URL, the Wayback snapshot and the sha256 (the build checks it).
2. **Hand transcription** into `data/cutoffs_transcribed.csv`, one row per printed
   table row × category it covers, with file, page and table caption.
3. **Independent second pass.** A second reader got only the row keys (file, page,
   table, printed label, which fields to fill) and re-read every number from
   `pdftotext -layout` or the saved HTML → `data/verification_second_pass.csv`.
   `scripts/check_verification.py` compares the two (729 printed rows, 2,872
   numbers: 0 unexplained mismatches; 8 reviewed differences, the IIM Raipur
   header case below), runs an automatic line-match against the page text (681 of
   729 rows matched a source line; the rest are footnote / PwD-column / multi-line
   rows), and writes `verified` + `verification_note`. The build refuses
   unverified rows.

## Coverage

own = the IIM's own table; CAP / JAP / SAP = its copy of a joint or supplementary
table; – = no own row (see below).

| Institute | 2027-29 | 2026-28 | 2025-27 | 2024-26 | 2023-25 |
|---|---|---|---|---|---|
| Ahmedabad, Calcutta, Lucknow, Kozhikode, Indore, Amritsar | own | own | own | own | own |
| Bangalore | – ¹ | own | own | own | own |
| Shillong, Rohtak, Visakhapatnam | – ² | own | own | own | own |
| Mumbai | – ² | own | own | own | – ³ |
| Nagpur | – ² | own | CAP | CAP | own |
| Udaipur | – ² | own | CAP | CAP | CAP |
| Sambalpur | – ² | own | own | CAP | CAP |
| Raipur | – ² | – (JAP) | own | CAP | CAP |
| Ranchi | – ² | JAP | CAP | CAP | – (CAP) ⁴ |
| Tiruchirappalli | – ² | JAP | CAP | CAP | CAP |
| Kashipur | – ² | – (JAP) ⁵ | – (CAP) ⁵ | – (CAP) ⁵ | CAP |
| Bodh Gaya, Jammu | – ² | CAP | CAP + SAP | CAP + SAP | CAP + SAP |
| Sirmaur | – ² | CAP + SAP | CAP + SAP | – (CAP) ⁶ | CAP |
| **CAP joint table** | – | CAP 2026 | CAP 2025 | CAP 2024 | CAP 2023 |
| **JAP joint table** | – | JAP 2026 | – | – | – |

Rows per cycle: 2027-29 52, 2026-28 184, 2025-27 188, 2024-26 172, 2023-25 162.

"– (CAP)" means the IIM has no usable own table, but it was a member of that
cycle's joint process — use the joint rows (`institute_code = 'cap'/'jap'`).

1. IIM Bangalore's 2027-29 file still prints the 2026-28 table (its first file
   each year carries last year's). Re-check for the revised file around Feb 2027.
2. 2027-29 (CAT 2026) policies not published yet as of 2026-12-10; expected ~Jan 2027.
3. 2023-25 was NITIE's last PGDIM cycle; it published no percentile cut-offs.
4. IIM Ranchi's 2023-25 criteria PDF is gone (redirects to the homepage; Wayback
   holds only HTML). Its CAP 2023 participation is archived.
5. IIM Kashipur's 2024-26, 2025-27 and 2026-28 PDFs print the *previous* cycle's
   table. Not transcribed; Kashipur was in CAP 2024, CAP 2025 and JAP 2026.
6. IIM Sirmaur's 2024-26 policy (and its Jun-2024 re-upload) prints the CAP 2023
   table (70/92) although CAP 2024 was 73/94; its SAP 2024 file comes from the
   same family. Neither transcribed; use CAP 2024.

### Joint-process membership (from the joint documents)

| Process | Coordinator | Members |
|---|---|---|
| CAP 2023 (2023-25) | IIM Udaipur | Bodh Gaya, Jammu, Kashipur, Raipur, Ranchi, Sambalpur, Sirmaur, Tiruchirappalli, Udaipur |
| CAP 2024 (2024-26) | IIM Kashipur | the CAP 2023 nine + Nagpur |
| CAP 2025 (2025-27) | IIM Bodh Gaya | Bodh Gaya, Jammu, Kashipur, Nagpur, Ranchi, Sirmaur, Tiruchirappalli, Udaipur (Raipur, Sambalpur left) |
| CAP 2026 (2026-28) | IIM Jammu | Bodh Gaya, Jammu, Sirmaur |
| JAP 2026 (2026-28) | IIM Raipur | Kashipur, Raipur, Ranchi, Tiruchirappalli |
| JAP 2027 (2027-29) | IIM Tiruchirappalli | portal live, no criteria yet |

JAP 2026 has two tables: a STEP-1 registration minimum (with Class 10/12 and
graduation floors; `stage = 'first_screen'`) and the PI cut-offs published later
(`stage = 'pi_shortlist'`, GEN 75 sectional / 95.25 overall). The coordinator's
own copies were not archived; the step-1 table is in the JAP policy enclosed in
IIM Ranchi's criteria PDF (pp.4-8) and the PI table is the one IIM Trichy and
IIM Ranchi publish.

## Traps handled (read before changing the CSV)

- **Wrong-cycle tables.** IIM Bangalore's first file each year, IIM Kashipur's
  2024-26..2026-28 PDFs, IIM Sirmaur's 2024-26 policy and IIM Jammu's policy page
  all print an older table. Bangalore uses the revised file (2025-27 comes from
  the *initial 2026-28* file, whose annexure is the 2025-27 table); Jammu uses its
  CAP/SAP shortlist notices; Kashipur and Sirmaur 2024-26 are left to the joint rows.
- **Shapes.** Rohtak and Sambalpur 2026-28: overall only. Shillong: sectional
  only, no overall, no NC-OBC row. Kozhikode and Ahmedabad (2026-28 on): one
  sectional floor for all three sections (copied into all three columns), and
  Kozhikode prints Class 10/12 floors in the same table. Ahmedabad 2026-28 on
  has PwD *columns* (→ `pwd = TRUE` rows per caste); Rohtak and Raipur 2025-27
  have caste-wise PwD rows; elsewhere one 'PwD' row.
- **Pools.** CAP 2026 and IIM Jammu's SAP tables are gender-wise; Bodh Gaya and
  Sirmaur have supernumerary-girls tables (`sub_pool`); Sambalpur lowers General
  for women and for candidates with ≥ 1 year's work experience; IIMA gives
  General transgender candidates the NC-OBC cut-offs.
- **Column order.** Indore, Ranchi 2024-26, Kashipur, Sambalpur 2025-27 print QA
  first; Trichy 2023-25 prints overall first — mapped by header.
- **Ambiguous headers (flagged in `notes`):** IIM Raipur 2023-25 / 2024-26 head
  the columns QA, DILR, VRC but their ST/DAP values only equal the CAP table they
  follow when read VARC-first — transcribed in CAP order. IIM Amritsar names the
  columns QA, DILR, VARC but sub-labels them Section-1/2/3 (CAT's Section-1 is
  VARC) — mapped by the named headers; if the numbers are right, VARC and QA swap.
- **Printed as published, though odd:** Sambalpur and Sirmaur 2023-25 print ST/DAP
  DILR 25 where the CAP 2023 notice says 32; Nagpur 2023-25 NC-OBC sectional (65)
  above EWS (60); Lucknow MBA-SM SC overall 60 vs 65 for the other programmes.

## Not transcribed (yet)

- Secondary programmes printed in separate tables or files: IIMA PGP-FABM, IIM
  Mumbai MBA-OSCM (same table as MBA), Bodh Gaya MBA (DBM) / (HHM) 2026-28,
  Jammu MBA (HA&HM) shares Jammu's table (programme_raw says so). Lucknow's
  MBA-ABM and MBA-SM are in (same table as the MBA).
- IIMA's Class 10/12 and bachelor's screens (C2/C3) are stream- and group-wise
  tables; summarised in `other_criteria`, not as numbers.
- 2022-24 bonus files (Ahmedabad, Bangalore, Calcutta, Kozhikode) in the archive.
