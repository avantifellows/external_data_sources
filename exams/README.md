# exams — entrance-exam participation by gender

**Why.** Avanti's case for girls rests on where women drop out of the path to
engineering and medicine: how many sit each entrance exam, how many qualify,
and how that compares across exams (JEE, NEET, CUET, state CETs). Grant
proposals and papers (first: the women's-pathways note for the Echidna Giving
proposal) kept quoting one-off figures read from a press release each time.
This table puts every such figure in one place, one row per printed number,
traceable to the page it came from, so a share like "women were 34.6% of JEE
(Main) 2026 candidates" is a query, not a PDF hunt. It is built to grow: a
state CET or a recruitment exam is a new release row and a new CSV.

**What.** One BigQuery table,
`avantifellows.external_data_sources.exams_fact_participation`, one row per
(release × table × exam year × session × paper × stage × gender × category ×
mode). Stages: registered → appeared → qualified. Code and transcriptions are
in git; the release files are in GCS; nothing about any individual student.

```
official release (PDF) ── archive_releases.py ──▶ gs://avantifellows-research-sources/exam-releases/<exam>/<year>[_<tag>].pdf
                                                   + exam-releases/MANIFEST.csv (source URL, date, sha256)
sources/figures/<exam>.csv (each printed number, with its page)
        │ build_clean.py — re-reads every archived file, checks each number is on its page
        │                   and that parts sum to the printed totals
        ▼
clean/exams_fact_participation.parquet ── upload_to_gcs.py ──▶ gs://avantifellows-external-data/exams/clean/
                                        ── load_bq.py ───────▶ avantifellows.external_data_sources.exams_fact_participation
```

**Sources.** Every number is read from the official release itself — NTA and
CBSE press releases (JEE (Main), NEET (UG), CUET (UG)), the IITs' Joint
Implementation Committee report (JEE (Advanced) / IIT-JEE), and State CET
Cell Maharashtra result notices (MHT-CET, MH-Nursing CET). Never from news,
coaching sites or search snippets (a coaching-site copy of the JEE (Main)
2025 release swaps the Male/Female labels; this table uses the nta.ac.in
original). `sources/releases.csv` lists each release with its official URL
where known; older releases came from Avanti's research library, whose
original URLs were not recorded (left blank rather than guessed). All are
public documents.

## Coverage — is each stage printed by gender?

`sources/coverage.csv` answers this for every release × year × stage
(`by_gender`, `pct_only`, `total_only`, `not_published`, `not_applicable`),
and `build_clean.py` checks it against the transcriptions. In short:

| Exam | Years | Registered | Appeared | Qualified by gender |
|---|---|---|---|---|
| JEE (Advanced) / IIT-JEE | 2011–2014, 2016–2025 | all | all but 2012, 2013 | **every year** (in a rank list) |
| JEE (Main) | 2017–2026 | all but 2019 | all | **2017 only** (eligible for Advanced); 2023–26 print eligible counts by category, not gender |
| NEET (UG) | 2019–2026 | 2019–2025 | 2021–2025 | **2021–2025**; 2026 gives only percentages |
| CUET (UG) | 2025–2026 | both | 2026 | not applicable (no pass mark) |
| MHT-CET (PCM, PCB; two attempts) | 2026 | yes | yes | **not published** (attendance only; 2025 notices have no gender at all) |
| MH-Nursing CET | 2026 | yes | yes | **not published** |

**By category.** JEE (Advanced): registered / appeared / qualified by
category every year with figures (2011–2014, 2016–2025), with the
category × PwD split from 2016, qualifiers broken down by relaxation tier and
preparatory list (`merit_list`), and rank-list sizes (CRL, category, PwD,
preparatory lists) where printed. Gender × category only in 2012. No report
prints gender within rank bands (top 100 / 500 / 1000 tables are by zone or
institute). JEE (Main): gender × category for registered / appeared
2019–2026, eligible-for-Advanced counts by category list 2017 and 2023–2026.
NEET (UG): registered / appeared / qualified by category 2021–2025. CUET:
registered / appeared by category 2026. Zone-, state-, board- and
institute-wise tables in the JIC reports are not transcribed yet; their
inventory (table + page per year) is in `sources/jee_advanced_table_inventory.md`.

JEE (Main) 2018 Paper 1 (B.E./B.Tech.) has no gender split in any release on
file (only Paper 2, B.Arch.). JEE (Advanced) 2015's file is a JoSAA
compilation with gender only for admitted candidates. JEE (Main) 2020, 2021
and 2024 print gender for one session only.

## Inconsistencies in the releases (kept as printed, named in `note`)

- **JEE (Main) 2026**, Session 2 appeared: General total 3,67,885 is 1 more
  than Male + Female (3,67,884); the Total row then sums to 10,34,331 against
  the printed 10,34,330. Flagged `sum_exempt`.
- **JEE (Main) 2024**, PwD: Male 849 / Female 2,930 registered. Every other
  year has ~3× more male PwD candidates; the labels are probably swapped.
- **NEET (UG) 2021** (in the 2022 release): registrations by gender are
  710,988 / 903,774 / 15 in the highlights and 710,979 / 903,782 / 16 in the
  gender table (both sum to 16,14,777); appeared is 15,44,273 in one table and
  15,44,275 in another. The gender table is preferred.
- **JEE (Advanced) 2018**: registered 131,841 / 33,811 / 4 (summary) vs
  131,211 / 33,611 / 0 "eligible registered" (zone table). Summary preferred.
- **JEE (Advanced) 2013**: the table headed "appeared" carries registered
  counts (its zone totals equal the Registered column), so it is loaded as
  registered and 2013 has no appeared-by-gender figure.
- **JEE (Advanced) category tables**: 2020 summary PwD Yes/No labels look
  swapped (GEN "No" = 735 registered); 2021 summary GEN-EWS and OBC-NCL row
  labels look swapped; 2023 relaxation-table total prints OBC-NCL 9,029
  (row sums to 43,770 vs 43,769; elsewhere 9,028; `sum_exempt`); 2021 and
  2022 rank-list text disagrees with the results table (PwD and preparatory
  lists); 2016 GEN / OBC-NCL qualified differ by 1 between two tables;
  2011 PD qualified 102 (Table A2, PD-only column) vs 146 (Table A3);
  2012 Table A2 leaves PD out of GE/OBC/SC (Table A10 preferred).
- **JEE (Advanced) 2016**: registered printed 155,797* with a footnote that
  the total was "considered as 155,948". **2021**: summary text says 34,525
  women registered, tables 34,520. **2014**: text implies 119,500 appeared,
  table prints 119,580. **2011**: female qualified 10.93% in text, 10.94% in
  table.

## Run

```bash
pip install -r requirements.txt          # plus poppler + tesseract on the PATH
python3 scripts/archive_releases.py      # once per new release (writes the bucket + sources/manifest.csv)
python3 scripts/build_clean.py           # downloads the archives, checks, writes clean/
python3 scripts/upload_to_gcs.py
python3 scripts/load_bq.py
```

Next exams worth adding, each needing an official release with a gender
table: CUET (UG) 2022–2025 and NEET (UG) 2023 releases themselves (NTA sites
block automated download — open in a browser), state CETs (KCET, WBJEE,
AP/TS EAPCET, KEAM), and recruitment exams (SSC, state PSCs).
