# coap — IIT / IISc M.Tech admission GATE cut-offs

COAP (Common Offer Acceptance Portal) is only where M.Tech candidates accept offers.
**There is no central cut-off dataset**: each IIT and IISc publishes its own document, in
its own layout, if it publishes one at all. This pipeline transcribes those documents into
`avantifellows.external_data_sources.coap_fact_cutoffs` (16,877 rows, 18 institutes;
see `schemas/coap_fact_cutoffs.yaml`). Quality over coverage: every value is checked
against its source page, and what was left out is listed below.

```
python3 scripts/verify.py          # every CSV value must be printed on its page (also run by build)
python3 scripts/build_clean.py     # sha256 + verify + label + grain -> clean/coap_fact_cutoffs.parquet
python3 scripts/upload_to_gcs.py   # raw + transcribed + clean -> gs://avantifellows-external-data/coap/
python3 scripts/load_bq.py         # WRITE_TRUNCATE, then row-count + grain re-check in BigQuery
```
`raw/` is fetched from GCS when missing. Needs `pdftotext` (poppler); deps in `requirements.txt`.

## How it was built
Each raw document was transcribed once into `transcribed/<raw stem>.csv` (contract in
`transcribed/README.md`), by pdfplumber word coordinates where columns have blank cells, or
by eye from rendered pages for small or irregular tables. `scripts/verify.py` then re-extracts
every page independently (`pdftotext -layout`; tag-stripped HTML; XLSM cell values) and fails
unless every `min_score` / `max_score` is printed on that page, as many times as it is used.

**Verification counts (last run):** 22,648 values in 16,878 transcribed rows, on 133 pages of 42
documents, **all found on their page**. 383 printed score-like numbers (100–1000) were not used:
258 are IISc 2023 department-total rows (each equals the min/max of its paper rows — checked),
111 are digits of IIT Guwahati programme codes (M0101 …), the rest are single items (dropped typos
below, an IIT Dharwad opening score with no closing score, IISc unique-offer counts, a phone
number). Per-document counts: `verification_counts.csv`. IIT Madras rows were also checked
row-by-row against the pdftotext line (351/351 table rows).

## Coverage (rows by institute and admission year)

| institute | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | what the document gives |
|---|---|---|---|---|---|---|---|---|
| IISc Bangalore | | 982 | 202 | 1,623 | 1,775 | 2,116 | 2,074 | shortlist cut-off per programme × GATE paper × category (2021, 2023-26) + operated low/high GATE score of offers (2021-26; per COAP round 2025-26) |
| IIT Bombay | 182 | | | | | | | last admitted, per specialisation (Wayback copy) |
| IIT Kharagpur | | 386 | 412 | 399 | 429 | 436 | | JMP cut-off per programme code × Major/Minor × category (Wayback copies; names from each year's JMP brochure) |
| IIT Madras | | | | | 377 | 411 | 442 | cut-off per programme code × qualifying discipline × GATE paper × category, Non-PwD/PwD (names from the 2026 brochure; incl. M.A. on GATE XH) |
| IIT Hyderabad | | | | | | 1,074 | | rounds 1-10 low/high incl. PwD columns |
| IIT Jodhpur | | | | | | 677 | | rounds 1-10 low/high |
| IIT Dharwad | | | 5 | 13 | 257 | 479 | 499 | admission cut-off; round-wise opening/closing from 2024; 2023 also the application minimum |
| IIT Goa | | | | | | 151 | 154 | rounds 1-10 min/max |
| IIT Mandi | | | | | | | 251 | rounds 1-10 opening/closing + minimum cut-off (stage application) |
| IIT Roorkee | | | | | | 314 | | **normalised GATE marks** (/100) of last offered, main vs other GATE disciplines |
| IIT (BHU) Varanasi | | | | | | 132 | | cut-off per programme × GATE paper × category, Non-PwD/PwD |
| IIT Guwahati | | | | | | 121 | | lowest GATE score per programme × category |
| IIT Kanpur | | | | | 40 | 80 | 80 | one department each: Sustainable Energy Engg (2024), Chemical Engg (2025-26), round-wise |
| IIT Bhubaneswar | | | | | | | 77 | last admitted after COAP + spot round |
| IIT Palakkad | | | | | | | 64 | cut-off per programme × GATE paper × category |
| IIT Bhilai | | | | | | 60 | | cut-off per discipline × category |
| IIT Gandhinagar | | | | | | 56 | | GATE cut-off (admission is on a composite score — in `note`) |
| IIT Jammu | | | | | | 47 | | last offered (merit = 70% GATE + 30% academics — in `note`) |

Stages: offer 10,330 · shortlist 6,252 (IISc only) · final_admit 259 · application 36.
`source_kind = 'official_via_archive'` for IIT Kharagpur and IIT Bombay (official host unreachable
on 2026-12-10; Wayback raw capture of the official URL, owner-approved; both URLs kept).

## Left out, and why
| institute / year | reason |
|---|---|
| **IIT Delhi 2025** | Held back. The workbook (`GATE Score.xlsm`, owncloud share from the COAP 2025 list) prints no year or title; IIT Delhi's own brochures use this layout for *shortlisting* cut-offs while many cells look like last-offer scores; several rows are misaligned. The stage cannot be stated honestly. Transcribed anyway (232 rows, codes named from IIT Delhi's Courses of Study 2025-26) in `transcribed/held_back/` — loadable if IIT Delhi confirms what the numbers are. |
| IIT Patna 2025 | Article page is JavaScript-rendered; the saved HTML holds no table. |
| IIT Bhubaneswar 2025 | Only named selected / wait-listed lists (personal data) — not downloaded. |
| IIT Kanpur (other depts) | The COAP 2025 "IIT Kanpur" link is a PG orientation notice; only two department pages publish cut-offs. |
| IIT (ISM) Dhanbad 2025, IIT Mandi 2025 | Official links return 404. |
| IIT Ropar, IIT Tirupati 2025 | Sites are now single-page apps; old PDF URLs return an HTML shell. |
| IIT Indore | Linked page is a registration page, not cut-offs. |
| IIT Bombay 2021-2026 | www.iitb.ac.in reset the connection; Wayback holds only the 2020-21 file. |
| IISc 2014-2020, IIT KGP 2017-2020 | Listed / archived but outside the 2021-2026 scope (IIT Bombay 2020 kept as its only year). |
| COAP 2026 portal | coap2026.iitr.ac.in timed out, so its institute link list is missing. |
| Non-GATE rows | CEED (M.Des), CAT (IISc M.Mgt), CGPA cut-offs for the IISc / IIT Jodhpur "CFTI" direct route. |

Dropped printed values (impossible on the stated scale): IISc 2023 shortlist CDS/MT/PH `3600`;
IISc 2023 shortlist CDS/CH/WQ `10` (`DROP` in build_clean.py); IISc 2022 Robotics/ME/GN low `68`
(row dropped; GEN cannot be below the qualifying score); IIT Hyderabad 20 `0/0` pairs. IISc 2023
department-total rows were skipped as duplicates.

Programme names left as codes: IIT KGP MI1/MI2 2022-2024 (the brochures contradict themselves),
SM1 2021; IIT Madras CA1Y/CA1N 2024 (not in the 2026 brochure).

## Gotchas
- **Never mix stages.** IISc `shortlist` values are round-number thresholds to be called for a
  test/interview; `offer` values are scores of people actually offered seats.
- **min vs max.** `min_gate_score` is the low / closing / last value; `max_gate_score` the
  high / opening (round-wise documents only). 7 rows print min > max (IIT Goa 2025 R1 ME,
  IIT Dharwad, IIT Mandi R4) — kept as printed, with a note.
- **IIT Roorkee is normalised GATE marks (/100)**, everything else GATE score (/1000).
- **Sub-pools:** IIT KGP `applicant_pool` Major/Minor (main vs secondary GATE papers, separate
  seats); IIT Madras by qualifying-degree discipline; IIT Roorkee main / other GATE disciplines;
  IIT Dharwad ME / Non-ME category. Filter on them before taking a MIN.
- **Categories:** `category_raw` varies by institute (GN, UR, OPEN, OBC(NCL)-PWD, DAP SC …);
  use `category` + `pwd`. IISc `KM` and `WQ` columns are not defined in any IISc document.
  IIT Kanpur ChE prints a combined `GN/OBC` column. `ANY` = a PwD column without a parent category.
- **Composite admissions:** IIT Gandhinagar, IIT Jammu and IIT Bhilai (some programmes) rank on
  GATE plus academics; their GATE cut-off is not the whole story (see `note`).
- `year` is the admission year; IIT Bombay's only file is 2020-21 → 2020.

## PII
No candidate-level data is stored. IIT Bhubaneswar's named 2025 lists were not downloaded.
Open data (`open_data/publish.py`) carries only the 42 documents that were transcribed (zipped)
and the clean table; index pages, brochures and the IIT Bhubaneswar list page stay private.
