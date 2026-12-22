# nirf

NIRF (National Institutional Ranking Framework) data ingestion → BigQuery.

Rankings, admissions/placements, and student-strength data for ~7,500
institutes across 9 disciplines, 2016–2025 — plus a **first-party pipeline**
(Aug–Sep 2026) that fetches NIRF's own ranking pages and per-institute
"Data Submitted by Institution" (DCS) PDFs for **Engineering, Medical,
University, College, Law and Management**, 2019–2025 editions. For those six lists the
rankings rows and the `nirf_fact_dcs_*` tables come straight from
nirfindia.org; every other category still carries the Dataful vintage.

**⚠️ Read [Data provenance](#data-provenance) before using the Dataful-derived
tables for analysis.** What that half ingests is not raw NIRF data, and it has
known coverage limits that are not visible in the tables themselves.

## Pipeline at a glance

```
Dataful vintage                          First-party (Engg, Med, Univ, College, Law)
nirf/raw/*.parquet                       nirfindia.org ranking pages + DCS PDFs
(local; gitignored)                             │ scripts/fetch_dcs.py   → raw/dcs/
(local; gitignored)                             │ scripts/fetch_website_dcs.py → raw/dcs/website/ (institutes' own copies)
       │                                        │ scripts/parse_dcs.py   → extracted/*.csv
       └──────────────┬─────────────────────────┘
                      │ scripts/build_clean.py   ← dedup, splice official
                      ▼                            rankings, supersede flags
nirf/clean/*.parquet          (local; gitignored)
       │ scripts/upload_to_gcs.py    (+ --dcs-raw, --extracted for the haul)
       ▼
gs://avantifellows-external-data/nirf/{raw,raw/dcs,extracted,clean}/
       │ scripts/load_bq.py
       ▼
avantifellows.external_data_sources.nirf_*    (asia-south1, 9 tables)
```

The single source of truth for filenames, GCS URIs, BQ destinations, table
grains, and column renames is [`scripts/sources.py`](scripts/sources.py).
`build_clean.py` is the only place data is transformed — `clean/`, the GCS
objects and the BQ tables are byte-identical.

## Tables produced

| Table | Rows | Grain | Built from |
|---|---:|---|---|
| `nirf_fact_rankings`  | 10,781  | (institute, year, category); band rows key on (name, city) | Dataful for most categories; **first-party pages for Engineering, Medical, University, College, Law, Management** (adds `rank_raw`, `rank_band`, `record_source`) |
| `nirf_fact_master`    | 90,707  | (institute, year, category, type, academic_year, metric) | `raw/nirf_master.parquet`, deduped |
| `nirf_fact_strength`  | 186,012 | (institute, year, category, programme, metric) | `raw/nirf_strength.parquet`, deduped |
| `nirf_fact_aggregate` | 31,717  | (institute, year, category, academic_year, type) | **derived** — pivot of clean master + ranked rankings rows |
| `nirf_fact_dcs_placements`  | 31,674 | (edition, discipline, institute, program level, graduating AY) | DCS PDFs; `superseded` marks older-edition restatements |
| `nirf_fact_dcs_intake`      | 32,628 | (edition, discipline, institute, program level, AY) | DCS PDFs (sanctioned intake), `superseded` flag |
| `nirf_fact_dcs_strength`    | 10,035 | (edition, discipline, institute, program level) | DCS PDFs (actual strength + demographics) |
| `nirf_fact_dcs_institution` | 4,268  | (edition, discipline, institute) | DCS PDFs (PhD pursuing, faculty count) |
| `nirf_dim_participants`     | 38,089 | (year, discipline, name, city) | "ALL participants" pages (Engineering, Medical, College, Law, Management) — names only, NIRF publishes no ids for them |

Every table's grain is unique — `build_clean.py` enforces it and fails if not.
Schemas: [`schemas/*.yaml`](schemas/).

## Data provenance

**These are not raw NIRF files.** Three layers sit between NIRF and BigQuery:

```
NIRF publishes  ①  per-institute scorecard PDFs   ②  ranking lists (HTML: score, rank, 5 parameter scores)
                              │
Dataful.in      scrapes both into CSVs  ── a Factly Media & Research commercial product
                              │
dashboards      build_data.py transforms them into the parquets in raw/
                              │
                    nirf_*.parquet  →  this pipeline
```

`build_data.py` was **deleted** from the dashboards repo in Feb 2026 (commit
`819e7b2`) along with the source CSVs. It is recoverable with
`git show 819e7b2^:pages/nirf_dashboard/build_data.py`. It did more than
reformat, and its choices are baked into our tables:

- **`institute_name` is synthetic** — the *longest* name per `institute_id`
  across three files, not the name NIRF published. Our data says
  "Kalasalingam Academy of Research and **Higher** Education"; NIRF says
  "Kalasalingam Academy of Research and Education".
- **`nirf_rank` is recomputed by us**, not NIRF's published rank —
  `groupby([year, category])['overall_score'].rank(method='min')`. Spot-checks
  agree with NIRF (Kalasalingam 2025 → 33, Amrita → 23), but **165 rank values
  are shared by ≥2 institutes** under `method='min'` and NIRF may break ties
  differently.
- **NIRF's five parameter scores are discarded** (TLR, RPC, GO, OI,
  PERCEPTION). `build_data.py` keeps only `score_category == 'Overall Score'`.
- **`nirf_fact_aggregate` is our own construct**, not a NIRF artifact.

## Known limitations

Verified against NIRF's own scorecard PDFs in Aug 2026. **Values are accurate
where present** — 384/384 sampled `strength` cells matched the official
scorecards exactly, and geographic splits reconcile. The problems are coverage
and identity, not correctness.

| # | Limitation | Impact |
|---|---|---|
| 1 | **PG outcomes cover only 3 academic years** (2021-22 → 2023-24, 742 institutes). UG covers ten (2014-15 → 2023-24). Dataful did not extract PG into `master` until its 2025 refresh. | PG trend analysis is impossible. Any time series **pooling UG and PG is biased** — PG "appears" in 2021-22 as an extraction artifact, not a real change. NIRF publishes ~9 academic years of PG per institute; we hold 3. |
| 2 | **`institute_id` is NOT stable across years**, though `nirf_fact_rankings.yaml` used to claim it was. 2016 `NIRF-*`, 2017 `IR17-*`, 2018 `IR-1..7-*`, 2019+ `IR-*`. **492 of 1,178 institutes carry more than one id** (IIM Ahmedabad has four). | Joining on `institute_id` across years silently drops 2016–2018 or splits one institute into several. Resolve on normalised `institute_name` for longitudinal work. |
| 3 | **Completeness vs the source PDFs is unverified.** At least one confirmed loss: IR-O-U-0589's 2020 scorecard publishes 15 placement rows across five programmes; `master` holds one. Union across vintages recovers much of it (NIRF republishes each academic year in three consecutive editions), so the true loss rate is unknown. | Treat placement coverage per institute-vintage as partial. Don't assume a missing programme means the institute didn't offer it. |
| 4 | **93 institutes never appear in `master`** in any year, plus scattered single-year misses (e.g. Jadavpur University 2022, which has data in every other year). | `master` is not a complete cover of ranked institutes. Left-join from `rankings`, don't inner-join. |
| 5 | **Upstream is a dead end.** Dataful is a paid product and the exact dataset slug `build_data.py` used now returns "Record not found". | We cannot re-pull a corrected extract. Fixing anything upstream is not an option; fix it in `build_clean.py`. |

Duplicate rows — which inflated every measure in `nirf_fact_aggregate` — **are
fixed** by `build_clean.py`; see below.

### The escape hatch — BUILT for Engineering, Medical, University, College, Law, Management

`fetch_dcs.py` + `parse_dcs.py` implement the first-party pipeline for
Engineering + Medical (Aug 2026), then University (Aug 2026) and College
(Sep 2026, for DU and other degree colleges), then Law (Sep 2026, so the
NLU cards get placements), then Management (Dec 2026, for IIMs and
B-schools). Each list is one entry in
`DISCIPLINES`. What the build established:

- **Rankings**: `Rankings/<year>/<Category>Ranking.html` parsed for Engineering
  2017–2025 (2016: see below) and Medical 2018–2025, plus the rank-band pages (101–150/151–200
  from 2020, 201–300 from 2024; Medical 51–100). Scores agree with Dataful on
  1,645/1,645 joined rows; the only rank diffs are 2018's official `21A`/`26A`
  insertions, which Dataful silently renumbered (we keep NIRF's notation in
  `rank_raw`).
- **DCS PDFs**: the CDN pattern `nirfpdfcdn/<year>/pdf/<disc>/<IR-id>.pdf`
  serves 2019–2025 and hosts PDFs for MORE institutes than any page links —
  rank-band and formerly-ranked institutes have live-but-unlinked PDFs (PEC,
  NIT Uttarakhand, NIT Sikkim 404 on every page yet serve 2025 PDFs). Discovery
  is probe-by-candidate-id: 4-byte range GETs (the CDN 404s on HEAD).
  1,385 Engineering + 320 Medical + 714 University + 700 College + 205 Law
  + 626 Management PDFs, all
  parsed with zero warnings.
- **The CDN rate-limits**: hammer it and every URL starts 404ing for a few
  minutes — indistinguishable from "not on CDN". `fetch_dcs.py` probes a
  known-good canary URL before each year's sweep and sleeps until it passes.
- **Editions overlap**: each PDF restates the 3 trailing academic years and
  NIRF revises figures between editions. All rows are kept;
  `superseded = edition_year < max(edition reporting that key)` — filter
  `NOT superseded` for the canonical series. Stitching editions yields e.g. a
  9-year unbroken placement series for PEC (2015-16 → 2023-24).
- **College list** (ids `IR-C-C-<AISHE code>`, e.g. Miranda House
  `IR-C-C-6355` = AISHE C-6355): pages 2017–2025, bands 101–150/151–200 from
  2017 and 201–300 from 2024. PDFs exist only for the ranked top 100 of each
  edition — an AISHE-code sweep over band and participant colleges found
  none, so band colleges have ranks but no DCS rows. Placements are mostly
  `UG-3Y` (BA/BSc/BCom).
- **Management list** (ids `IR-M-…`; Dec 2026): pages 2017–2025 (2016 stays Dataful, see below); rank
  bands 51–75 + 76–100 (2017–18), 76–100 (2019–21), 101–125 (2022–25;
  NIRF's 2022 page says "102-125" and we keep it verbatim). Band pages carry their band in the page
  text ("Rank-band: 76-100"), so `BANDS["Management"] = "from_page"` reads it
  there instead of from the URL suffix.
- **NIRF serves its 2017 lists at the 2016 URLs** (Engineering, University,
  Management: main, band and ALL pages). The band/ALL pages say "India
  Rankings 2017"; the main pages name no edition but carry 2017's
  `IR17-…` ids. `parse_pages` skips a page that names another edition or
  whose `IR<yy>-` ids belong to another year, and `build_clean.py` replaces
  Dataful only for the (category, year) pairs the first-party pages cover —
  so **2016 rankings for those three categories are Dataful's** (the real
  2016 lists: Management #1 is IIM Bangalore, not 2017's IIM Ahmedabad).
  Until 2026-12-10 BQ carried 2017 copies as 2016: 100 Engineering + 100
  University ranked rows (since Aug 2026), their 2016 band rows, and a 2016
  Engineering participants list (1,007 names). 1,050 ranking rows replace 776 Dataful
  rows; 626 PDFs from 126 institutes give 1,944 placement rows (PG-2Y MBA/PGDM
  1,878, PG-Integrated 66 — e.g. IIM Ahmedabad PG-2Y median ₹31 lakh).
- **Re-parsing PDFs loses website rows if the website copies are not all
  local.** `parse_dcs.py pdfs` rebuilds `extracted/*.csv` from whatever PDFs
  are on disk; GCS `dcs_website_pdfs.zip` holds more than a fresh checkout's
  `raw/website_pdfs`. Download and unzip it first, and never run
  `upload_to_gcs.py --dcs-raw` with a partial local set — it overwrites the
  zip.
- **Tables split across a page break** lost their continuation until
  2026-09-24: the rows on the next page carry no header, and the parser
  dropped them as an unknown table. `parse_dcs.py` now joins them to the
  table before; the re-parse recovered 3,221 placement rows (509
  institutes, every edition — e.g. IIT Bombay's whole UG 5-year series)
  and changed no existing row.
- **Source typos are dropped by name, never silently.** NIRF's 2018 College
  page lists Hindu College three times: Delhi (correct), Guntur, Andhra
  Pradesh (a different college, correct) and Delhi, Andhra Pradesh (a typo).
  `KNOWN_SOURCE_TYPOS` in `build_clean.py` drops exactly that row and prints
  it; any other grain conflict still fails the build.
- **Unranked participants: only from their own websites.** The ~1,585-name
  "ALL" page carries no ids and no PDF links, and their CDN URLs 404 for every
  edition. But NIRF makes each participant publish its submission on its own
  website, and that copy is the identical DCS PDF (its id is the AISHE code:
  Ujjain Engineering College = `IR-E-C-36192` = AISHE C-36192).
  `scripts/fetch_website_dcs.py` finds them (crawl from the AISHE website per
  state, or by hand), checks page 1 is a DCS page, and records each in the
  committed manifest [`institute_website_pdfs.csv`](institute_website_pdfs.csv)
  (URL, id, discipline, edition, how found, fetch date, sha256). They parse
  with everything else; rows carry `pdf_source = 'institute_website'` and
  their `source_url`.
  - **Gap-filling only**: an institute in NIRF's latest CDN edition of a
    discipline keeps its NIRF series — its website copy is never used, even a
    newer edition (2026 copies for a few ranked institutes would leave the rest
    on 2025). An institute NIRF hosted only in older editions — ranked once,
    banded since, like GMR (2022) or HBTU (2020) — gets its website copies for
    the editions NIRF doesn't have.
  - **Edition**: page 1 says "NIRF'2025" from 2022 on; older layouts don't, so
    the edition is the latest graduating year's end + 1 (`edition_inferred` in
    the manifest). A 2026 website copy can predate NIRF's own publication.
  - **Not taken**: scanned PDFs without a text layer (MITS Gwalior 2026),
    sites that serve HTML to every script or only a JavaScript shell
    (ACCET Karaikudi) — those need a person —
    and the 2019 layout with bracketed years (UIT-RGPV; grads to 2017-18).
  - **Adding a state is incremental**: `parse_dcs.py website` parses only the
    website PDFs and splices them into extracted/ (NIRF's rows untouched);
    a full `parse_dcs.py pdfs` gives the same result in ~30 minutes.
  - Coverage so far (Oct 2026): Madhya Pradesh, Maharashtra, Karnataka,
    Gujarat and Tamil Nadu crawled; plus the NIRF Extractor prototype's (Feb-Mar 2026, ~790 sites)
    website URLs re-fetched and checked (`found_by = prototype`) — it had kept
    only figures, not PDFs; plus the NIRF 2025 Engineering 151-300 band colleges
    of Andhra Pradesh, Uttar Pradesh, Uttarakhand, Madhya Pradesh, Odisha and
    Chhattisgarh, found by search (`found_by = search`); plus (Dec 2026) the
    government and government-aided Engineering participants of NIRF 2025
    below its published 300 in Bihar, Madhya Pradesh, Jharkhand, Rajasthan,
    Haryana, Uttarakhand, Chhattisgarh, Delhi and Punjab (43 PDFs, 2024-2026
    editions, 29 institutes). 318 PDFs.
  - **State government colleges not taken** (Dec 2026): Bhagalpur CE, Gaya
    CE, RRSD CE Begusarai, BP Mandal CE Madhepura, LN Mithila University,
    Kurukshetra University (UIET) and Rajasthan Technical University sit
    behind a Cloudflare bot check that blocks every script, and no archived
    copy exists — a person has to download them (KUK's are at
    kuk.ac.in/wp-content/uploads/2025/02/NIRF-2025-UIET-Kurukshetra-University.pdf
    and …/2026/04/Engineering-nirf-26-submitted-data.pdf). Posted nothing:
    Katihar EC, Dumka, Ramgarh and Chaibasa ECs (Jharkhand PPP), SBSSU
    Gurdaspur, CSVTU, Punjabi University (Engineering), Agriculture University
    Jodhpur (Agriculture only). Jabalpur EC posts only up to 2023 (and that
    link is dead); GEC Jhalawar only its 2025 Overall; BPSMV only an
    all-categories PDF whose page 1 is an index; MITS Gwalior's 2026 copy is
    scanned (its 2024 copy is the latest taken).
  - **A Wayback Machine copy is taken when the institute's own URL is gone**
    (SGSITS rebuilt its site in 2026 and dropped its NIRF files; HAU moved its
    files): the manifest URL is the `web.archive.org/web/<ts>id_/…` raw copy,
    page 1 is checked like any other, and the note names the original URL.
  - **A website PDF can hold two submissions back to back** (GEC Bilaspur:
    Engineering then Innovation; KBP CoE Satara: Engineering then Overall).
    `parse_dcs.py` stops at the first page whose "Data Capturing System:"
    names another discipline; before Dec 2026 the second form's strength rows
    were summed into the first (KBP's 2025 PG-2Y strength was doubled).
  - **Band colleges not taken** (2025 band, those six states): Aditya
    University, QIS Ongole, SVCE Tirupati (no 2025 submission posted), IES
    Bhopal (site gone); Galgotias CET and IIIT Naya Raipur (scanned, no text
    layer); Godavari IET (its PDF host has no public DNS). HBTU and SV
    University post 2025 only inside an all-categories PDF whose page 1 is
    OVERALL — their 2026 copies carry 2023-24 intake instead. SVCET Chittoor
    and RNTU file under a new IR-id in 2026; only their 2025 copies are taken,
    so the two ids don't both hold the same graduating years.
  - **AISHE's "www.x" can be wrong**: five Tamil Nadu GCEs (Salem, Bargur,
    Dharmapuri, Thanjavur, Bodinayakanur) answer only on https://x, and
    http://www.x redirects to a dead http://x//. `crawl` falls back to
    https:// with and without www.
  - **Edition set by hand**: UCE Nagercoil's "2024" copy is the portal's
    "All Report" print, whose intake table runs a year past its graduates
    (2022-23 vs 2021-22), so the inferred edition came out one high; the
    manifest row says 2023 with a note. Check an inferred edition against its
    latest graduating year (NIRF's own editions end two years before).
  - **An institute's IR-id can change between editions**: L.D. College of
    Engineering files as IR-E-C-151 (2024, 2025) and IR-E-C-212 (2026). Two
    ids would count its shared graduating years twice (the 2026 edition could
    not supersede the 2025 restatements), so `build_clean.py`
    `KNOWN_ID_ALIASES` maps the stray id to the one matching the AISHE code
    (C-212). extracted/ keeps each PDF's own id.
  - **A figure whose digits contradict its own words**: MJP Rohilkhand
    University's 2026 copy prints the UG-4Y 2024-25 median as
    "100685(Ten Lakh Six Thousand Eighty five)". `KNOWN_AMOUNT_MISPRINTS` in
    `build_clean.py` takes the words (10,06,085); extracted/ keeps the
    digits. A scan of every website copy's medians against their words found
    no other order-of-magnitude case in a current row (most mismatches are
    spellings like "lack" or "laks" with the right digits).
  - **Dropped by hand**: a copy that files one programme level twice with
    different numbers (KSSEM 2026: three "PG 2 years" tables — M.Tech, MBA,
    MCA) fails the grain check; it is left out rather than guessed.

## What `build_clean.py` fixes

The upstream repeats rows 2–3× for some institutes, and the old aggregate
pivoted `master` with `aggfunc='sum'` — so duplicated rows were **added**,
doubling counts and, nonsensically, median salary.

| Table | Before | After | Removed |
|---|---:|---:|---|
| `nirf_fact_master` | 97,166 | 90,707 | 6,459 (5,049 byte-identical + 1,410 differing only on `city`) |
| `nirf_fact_strength` | 198,660 | 186,012 | 12,648 (9,624 byte-identical + 3,000 `city`-only), plus 24 grain keys summed |
| `nirf_fact_aggregate` | 31,718 | 31,718 | row count unchanged; **1,790 rows had inflated measures** |

`percentage_placed` and `admission_rate` changed on **zero** rows — they are
ratios of two equally-inflated numbers, so the factor always cancelled. Only
counts and `median_salary` were ever wrong.

**Deduplication policy**, applied per table by `build_clean.py`:

- **Byte-identical rows** → collapsed. Not present in NIRF's scorecards, so
  they are purely an ingestion artifact.
- **Same grain, same value, differing on a descriptive column** (`city` has two
  spellings for some institutes) → collapsed, first kept.
- **Same grain, conflicting value** → depends on the table:
  - `nirf_fact_strength` → **summed**, and every collapsed key is printed on
    each run. NIRF's `programme` is a *duration bucket*, not a programme name,
    so an institute with two different 2-year PG programmes legitimately files
    two rows under `PG [2 Year Program(s)]` — Punjabi University's 2020
    scorecard does exactly that (`Total students` 3,307 **and** 73). Every
    strength metric is an additive count (198,660/198,660 rows are
    `value in Absolute Number`), so summing yields the bucket total and drops
    nobody. Today: 48 rows / 24 grain keys, all `IR-O-U-0383`, 2020.
    ⚠️ A blind `DISTINCT` or `MAX()` here would silently delete a real
    73-student programme.
  - `nirf_fact_master` → **hard error**. Master mixes units (14,711 rows are
    `value in Rupees`) and a summed median is meaningless. There are no such
    conflicts today; if one appears it needs a human decision.

## First-time setup (one-time)

```bash
# GCS bucket (asia-south1 to colocate with the BQ dataset)
gcloud storage buckets create gs://avantifellows-external-data --location=asia-south1

# BQ dataset
bq --location=asia-south1 mk --dataset avantifellows:external_data_sources

# Python env
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Auth (if you haven't already)
gcloud auth application-default login
```

## Running

1. **Put the raw parquets in `raw/`.** They are gitignored; the authoritative
   copies live in GCS under `nirf/raw/`:

   ```bash
   gcloud storage cp 'gs://avantifellows-external-data/nirf/raw/nirf_rankings.parquet' raw/
   gcloud storage cp 'gs://avantifellows-external-data/nirf/raw/nirf_master.parquet'   raw/
   gcloud storage cp 'gs://avantifellows-external-data/nirf/raw/nirf_strength.parquet' raw/
   ```

   `nirf/raw/nirf_aggregate.parquet` also exists in GCS but is **not** an input —
   `build_clean.py` rebuilds `nirf_fact_aggregate` from the clean master. It's
   kept only as the historical record of what BQ held before the duplication was
   fixed.

2. **Build the clean parquets:**

   ```bash
   .venv/bin/python scripts/build_clean.py              # all four
   .venv/bin/python scripts/build_clean.py --dry-run    # build in-mem, write nothing
   ```

   Read the output. It reports how many rows were deduplicated and prints every
   conflicting key it summed.

3. **Upload to GCS, then load to BQ:**

   ```bash
   .venv/bin/python scripts/upload_to_gcs.py
   .venv/bin/python scripts/load_bq.py
   ```

All three scripts accept `--table <bq_name>` for a single table and `--dry-run`
to preview without side effects.

## Refreshing when NIRF publishes new data

`WRITE_TRUNCATE` makes the BQ load atomic per-table; partial failures don't
leave half-loaded tables, and the old data is recoverable for 7 days via BQ
time travel.

For **Engineering, Medical, University, College and Law** there is a supported refresh: when NIRF
2026 lands, extend `page_years`/`cdn_years` in `fetch_dcs.py`, then

```bash
.venv/bin/python scripts/fetch_dcs.py          # pages + probe + download 2026
.venv/bin/python scripts/parse_dcs.py          # → extracted/*.csv
.venv/bin/python scripts/build_clean.py
.venv/bin/python scripts/upload_to_gcs.py && .venv/bin/python scripts/upload_to_gcs.py --dcs-raw && .venv/bin/python scripts/upload_to_gcs.py --extracted
.venv/bin/python scripts/load_bq.py
```

For every OTHER category the Dataful dead end still applies: `build_data.py`
and the Dataful CSVs are both gone (see [Data provenance](#data-provenance)),
so there is no path to refresh those rows — extending `fetch_dcs.py` to more
categories is the realistic option (the page and CDN patterns are identical;
add an entry to `DISCIPLINES`).
