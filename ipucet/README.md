# ipucet — GGSIPU B.Tech counselling cut-offs

Guru Gobind Singh Indraprastha University (GGSIPU, Delhi) admits to B.Tech
(CET code 131) on the **JEE Main CRL rank**, at its own university schools —
**USICT** (Dwarka), **USAR** (East Delhi campus), **USCT** (Dwarka) and
**USBAS** (Dwarka) — and at its affiliated colleges (MAIT, MSIT, BVCOE, BPIT,
GTBIT, ADGIPS, HMRITM, VIPS-TC, …, some in Greater Noida, Sonipat, Faridabad).
After each online round it publishes a "Cut Off Report": the min and max rank
allotted per institute × programme × category code. This pipeline turns those
PDFs into `external_data_sources.ipucet_fact_cutoffs` (see
`schemas/ipucet_fact_cutoffs.yaml`).

```
python3 scripts/fetch_reports.py      # each PDF in sources.REPORTS -> raw/
python3 -I scripts/build_clean.py     # parse + label (fetches raw from GCS if missing; ~4 min)
python3 scripts/upload_to_gcs.py      # PDFs + clean parquet -> gs://avantifellows-external-data/ipucet/
python3 scripts/load_bq.py            # WRITE_TRUNCATE into BigQuery
```

Source pages: https://ipu.admissions.nic.in/cut-off-2026-27/,
https://ipu.admissions.nic.in/create-cut-off-2025-2026/ (2024's reports
are found with the portal's search). New round = one `Report` line in
`scripts/sources.py`.

## Coverage

| Year | Parsed | Not parsed (page scans) | Rows | Institutes |
|---|---|---|---|---|
| 2024 | Rounds 1, 2 | Round 3 | 1,258 | 18 |
| 2025 | Round 1 | Rounds 2, 3 (and the "amended cut-off / capping" notice) | 802 | 21 |
| 2026 | Rounds 1, 2, 3 | — | 2,334 | 21 |

The scans are archived in GCS `raw/` but not read: they are rotated photos of
a dense grid of 6-7 digit ranks, and a transcription of them couldn't be
checked to the standard of the text reports. Later spot / offline rounds
publish vacancies, not cut-offs.

## What to know before querying

- **GGSIPU's own schools**: `is_ggsipu_school` / `institute_type =
  'GGSIPU university school'` (USICT, USAR, USCT, USBAS). Most of their
  programmes are B.Tech-M.Tech dual degrees (`dual_degree`).
- **Quota by region**: `quota` 'Delhi' (HS, the Delhi-region seats),
  'Outside Delhi' (OS), 'All India' (Jain / Sikh minority and
  Kashmiri-migrant buckets) — the reports' own abbreviation tables. Who
  counts as Delhi region is set by GGSIPU's admission brochure.
  `category_code` is GGSIPU's own (OPNOHS = Delhi general …), split into
  `parent_category` / `sub_category`.
- **Defence buckets** print a priority after the rank ('266683(P-VI)');
  kept verbatim in `opening_note` / `closing_note`. Seats there go by
  priority first, so opening can exceed closing.
- **Shifts are separate seats**: `shift` 'Shift I' / 'Shift II'.
- Rounds are each round's own allotments: loosest closing rank =
  `MAX(closing_rank)` over a year's rounds.
- VIPS's B.Tech is listed as "Vivekananda Institute of Professional Studies"
  in 2024 and as "… - Technical Campus" (VIPS-TC) from 2025, same address.

Checks built in: contiguous serial numbers (wide reports), every cell matches
"Min Rank - X Max Rank - Y", every category code and institute known (an
unknown name fails), no rank in GGSIPU's CUET range (≥ 1,600,001), opening ≤
closing outside defence buckets, rank notes only on defence buckets, unique
grain.
