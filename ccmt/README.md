# ccmt — CCMT M.Tech / M.Arch / M.Plan GATE-score cutoffs

CCMT (Centralized Counselling for M.Tech/M.Arch/M.Plan) allots PG seats at the
NITs, IIITs, IIEST Shibpur and other centrally funded institutes on GATE score.
After every round it publishes the **maximum and minimum GATE score** allotted
per institute x programme x eligibility group x category. This pipeline turns
2021-2026 into `external_data_sources.ccmt_fact_cutoffs` (see
`schemas/ccmt_fact_cutoffs.yaml`). 57,752 rows, 90 institutes.

```
python3 scripts/build_clean.py      # parse + label (fetches raw from GCS if missing; checks every sha256)
python3 scripts/upload_to_gcs.py    # raw + clean parquet -> gs://avantifellows-external-data/ccmt/
python3 scripts/load_bq.py          # WRITE_TRUNCATE into BigQuery
```

Venv: `/Users/surya/.venvs/eds` or `pip install -r requirements.txt`.

## Sources

All official, fetched 2026-12-10, listed with URL and sha256 in
`scripts/sources.py` (index page: https://ccmt.admissions.nic.in/or-cr/).

- **2021-2026 OR-CR JSON** from NIC's API
  (`…/cmsservice.asmx/getConfiguredORCRInfo?boardId=10501<YY>21`), the data behind
  the "Maximum and Minimum GATE Score of CCMT <year>" pages.
- **2021 Special Rounds 1, 2 and 3-cum-NSR**: the 2021 API stops at Round 3, so
  these come from CCMT's three text PDFs ("Opening and Closing GATE Score of
  Fresh/Upgraded candidates").
- **2026 seat matrix** (HTML): only used for institute codes (`Name-(201999)`).
- Archived but not read: the brochures 2021-2026 (GATE validity, group rules),
  the 2026 schedule, the index pages, and the 2026 HTML OR-CR report. That
  report holds the same 10,574 rows as the 2026 JSON; this was checked once,
  and every row matched.

Personal data: none. Every row is an aggregate per seat cell.

## Rows

| Year | R1 | R2 | R3 | SR1 | SR2 | NSR* | Total |
|---|---|---|---|---|---|---|---|
| 2021 | 2,886 | 2,577 | 2,468 | 1,567 | 627 | 384 | 10,509 |
| 2022 | 2,777 | 2,379 | 2,279 | 1,363 | 660 | 306 | 9,764 |
| 2023 | 2,406 | 1,861 | 1,753 | 1,006 | 341 | 291 | 7,658 |
| 2024 | 2,945 | 2,060 | 1,206 | 1,571 | 721 | 729 | 9,232 |
| 2025 | 3,083 | 2,154 | 1,318 | 1,701 | 891 | 868 | 10,015 |
| 2026 | 3,177 | 2,196 | 1,275 | 1,884 | 943 | 1,099 | 10,574 |

\* 2021: "Special Round 3 cum National Spot Round". 2021 SR1-3 come from the PDFs.

## What to know before querying

1. **Scores, not ranks.** The source fields are named `OpeningRank` /
   `ClosingRank`, but their captions are "Max GATE Score" / "Min GATE Score".
   They hold GATE scores on the 0-1000 scale (observed 75-904). Higher is
   better. `min_gate_score` is the closing score.
2. **One cell mixes three GATE years.** CCMT accepts the GATE score of the
   counselling year and the two years before it (every brochure, e.g. 2026:
   "valid GATE score of the year 2024 / 2025 / 2026"). A 2026 closing score of
   700 can belong to a candidate who sat GATE 2024. GATE scores are normalised
   within each paper and year, not across years, so treat cross-year comparisons
   as approximate.
3. **Rounds are not alike.**
   - Rounds 1-3 behave like snapshots: closing scores usually fall from round
     to round.
   - Special Rounds and the National Spot Round count **only candidates given a
     new seat or upgraded in category or group**. This is CCMT's own remark in
     the 2023-2026 files and on the 2021 PDFs. A special-round row can
     therefore close *higher* than the round before it (Round 3 → SR1: 13% of
     cells; SR2 → NSR: 17%), and a missing
     row does not mean the seat closed.
   - **The year's final closing score is `MIN(min_gate_score)` across all
     rounds** for the cell, not the last round's value.
4. **Groups are eligibility groups**, not seat pools you can add up. Each one is
   a set of GATE papers or qualifying degrees allowed into the programme, as
   listed in the brochure's "Seat and Eligibility Matrix". Compare scores only
   within one `group_no`. The label is 'G1' in some rounds and 'Group 1' in
   others (`group_raw`). Group 6 appears only in 2023, at NIT Trichy Energy
   Engineering.
5. **Categories:** OPEN, EWS, OBC-NCL, SC, ST, plus `pwd`. 2021 prints 'OBC' /
   'OBC-PwD' and 2022+ prints 'OBC-NCL', and both map to OBC-NCL. PwD rows are
   rare, about 50-130 a year. There is no gender or female-supernumerary
   dimension.
6. **Institutes:**
   - The source has no codes. `institute_code` comes from the 2026 seat matrix
     and the 2021 PDFs, and it is NULL only for UIET Panjab University, which
     appears in 2023 only.
   - `institute_name` is the latest spelling for the code, so renamed
     institutes read the same in every year: NIFFT → NIAMT Ranchi, IIIT
     Srirangam → IIIT Tiruchirappalli, 'NIT, Andhra Pradesh' → 'NIT Andhra
     Pradesh'. Shri Mata Vaishno Devi University's 2021-23 name has no code of
     its own and is aliased to the 2026 name.
   - `institute_type` is derived from the name, and the build checks it against
     the code series: 31 NITs, IIEST, 16 IIITs in 2026. IIIT Bhubaneswar and
     IIIT Naya Raipur are state IIITs and code as 'other', as in JoSAA.
7. **Programmes have no code** and are spelled per institute and year:
   `program_name` is whitespace-collapsed only (563 distinct names). Use
   LIKE / REGEXP for families such as "computer".
8. Coverage widens: 57-61 institutes in 2021-2024, 78 in 2025, 84 in 2026.
   NIT Andhra Pradesh has no rows in 2023 or 2024; the source has none either.

## Parse quirks (handled in `scripts/build_clean.py`)

- JSON-in-JSON envelope `{"d": "<json string>"}`, which is decoded twice. The
  build also asserts the column captions, so a renamed field fails loudly.
- **2025 Special Round 2 is published twice**: 891 byte-identical rows are
  dropped, and the build prints the count. Anything that still shares the
  grain after that fails the build.
- Institute names carry embedded `\r\n` (NITTTR Bhopal, Ghani Khan Choudhury,
  CU Karnataka) and stray spaces ('IIIT , Kalyani'). These are cleaned in
  `institute_name`, and `institute_name_raw` keeps the printed text.
- 2021 PDFs:
  - One MAX/MIN column pair per category, and `0 0` means no allotment, so
    that cell is skipped.
  - The parsed row count must equal the number of code-led text lines in each
    PDF (544 / 302 / 267).
  - Special Round 2 clips long names inside the cell. Names are resolved
    through the printed institute code and programme id to the longest
    spelling across the three PDFs. The build fails if a name is still a strict
    prefix of a longer JSON name at that institute.
  - Every resolved name matches a name in the JSON.
