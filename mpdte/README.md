# mpdte — DTE Madhya Pradesh B.Tech opening / closing ranks

The Directorate of Technical Education, Madhya Pradesh fills B.E./B.Tech
seats at the state's government, aided, university and private engineering
colleges by online counselling on the JEE Main common merit (CRL) rank; a
later round fills leftover seats on Class 12 marks. DTE publishes opening
and closing ranks per round as text PDFs ("Cut-Off List" on
dte.mponline.gov.in). This pipeline turns 2024-2026 into
`external_data_sources.mpdte_fact_cutoffs` (see
`schemas/mpdte_fact_cutoffs.yaml`).

```
python3 scripts/fetch_pdfs.py       # 15 PDFs (3 years x 5 rounds) -> raw/
python3 scripts/build_clean.py      # parse + label -> clean/mpdte_fact_cutoffs.parquet (fetches raw from GCS if missing)
python3 scripts/upload_to_gcs.py    # PDFs + clean parquet -> gs://avantifellows-external-data/mpdte/
python3 scripts/load_bq.py          # WRITE_TRUNCATE into BigQuery
```

New year: add it to `YEARS` in `scripts/sources.py` and run all four.

## The five files a year

| code | round | ranks |
|---|---|---|
| RF | First Round | JEE Main CRL |
| FU | First Round Upgrade | JEE Main CRL |
| SR | Second Round | JEE Main CRL |
| TR | Qualifying Round — leftover seats filled on qualifying-exam (Class 12) marks | DTE's qualifying-exam merit rank |
| SL | Internal Branch Change — admitted students moving to another branch of their own institute | JEE Main CRL (entrance rows) / position on the sliding list (qualifying rows) |

## What to know before querying

- **`rank_basis` first.** Only 'JEE Main CRL rank' rows are on the JEE
  scale. TR's ranks are DTE's own list on Class 12 marks (2026 prints the
  percentage next to it). SL is not an admission round for new students.
  For a JEE-rank predictor use RF / FU / SR.
- **Quota comes from the domicile column** (rule book §7.1).
  Government, aided and university institutes keep 5% 'All India' seats
  (always UR/X/OP) and the rest for MP domicile; SGSITS's All-India seats
  go through JoSAA/CSAB and are not in these files. Private institutes have
  a 'General pool': its UR seats are open to every state, its OBC / SC / ST
  / EWS seats are MP's. JKM / JKR / NTPC seats print domicile N.
- **Categories** (rule book §2.20-2.23): `category_raw` = category / class /
  seat — UR, OBC, SC, ST; class X nil, S sainik, FF freedom fighter, D
  divyangjan (H in 2024), NCC, TS technical stream; seat OP open, F
  female. EWS, FW/OP (tuition-fee waiver), JKM, JKR and NTPC have no split.
  "In UR category, other category candidates are also allotted" (footnote).
- **2025's SR, TR and SL** also print the allotted candidates' own category
  (`eligible_category_raw`, M / F for male / female), so a seat category can
  have several rows there.
- **Branch codes** are DTE's ('CSEIML'); `branch` is the name from DTE's
  own branch list (`codemaps/branch_codes.csv`, from the portal's intake
  page). Four codes from 2024-25 (BEIL at SGSITS, CMPS at Baderia, EAPE
  and LG at Prestige Indore; 76 rows) are not on that list and keep
  `branch` NULL. AGRITECH, EEIOT, ITIOT and MMP are named from the rule
  book's branch-eligibility list.
- **Grain extras.** SL 2024-25 splits a cell by `remarks` (CHANGE / NO
  CHANGE). Three RF/FU rows are a national player's seat, ranked "MERIT
  AFTER 10% WEIGHTAGE" (`note`; rank printed with a decimal in 2024).
- **Institute names** are as printed, without the '(year)' suffix
  (`established_year`). Two were renamed: Vikram University's school ->
  Samrat Vikramaditya Vishwavidyalaya (2026); UIT Jhabua (RGPV) ->
  Dr. A.P.J. Abdul Kalam UIT, Jhabua (2025).
- B.Arch is a separate DTE course with its own files; it is not here.

Checks built in: each title names its year and round (and the JEE basis
for RF/FU/SR); header columns all recognised and identical on every page;
S.No 1..N with no gap; ranks numeric, opening ≤ closing, in range for
their basis; scores opening ≥ closing; FW seat ⇔ FW/OP; blank domicile ⇔
private institute; every category and branch code known; one institute
type per institute and year; unique grain.
