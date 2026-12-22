# bceceb — Bihar (BCECEB) counselling cut-offs

The Bihar Combined Entrance Competitive Examination Board publishes, after
each counselling round, a PDF of opening and closing ranks per institute ×
course × seat type × category. This pipeline turns those PDFs into
`external_data_sources.bceceb_fact_cutoffs` (see
`schemas/bceceb_fact_cutoffs.yaml`).

```
python3 scripts/fetch_pdfs.py       # sources.PDFS + prospectuses -> raw/ (1 req/s)
python3 scripts/build_clean.py      # parse + check -> clean/bceceb_fact_cutoffs.parquet (~5 min)
python3 scripts/upload_to_gcs.py    # raw PDFs + parquet -> gs://avantifellows-external-data/bceceb/
python3 scripts/load_bq.py          # WRITE_TRUNCATE into BigQuery
```

New round or year: add a `Pdf(...)` line to `scripts/sources.py`, fetch, build.
A revised file replaces the original (`loaded=False` on the original).

## What is in (23,680 rows)

| counselling | what it fills | merit list (`rank_basis`) | files |
|---|---|---|---|
| `UGEAC` | B.Tech at 41 government engineering colleges (incl. SGIDT Dairy / Food Tech, CIPET Bihta, the women's institute at Darbhanga) | `UGEAC state merit rank` — JEE (Main) results re-ranked among UGEAC applicants. **Not a JEE rank.** | 2024 R1, R1+R2 (revised); 2025 R1, R1+R2; 2026 R1, R1+R2 |
| `BCECE-PCM` | the B.Tech seats UGEAC leaves empty, from BCECE's own exam ("BCECE[ENGINEERING]"); 42 institutes | `BCECE PCM group rank` | 2025 R1, R1+R2; 2026 R1, R2, mop-up (revised) |
| `BCECE-JOINT` | B.Sc. Nursing (9 colleges), B.Pharm, physiotherapy / OT, B.Optom, BMLT, radiology, B.Sc. Poultry, biotech, and half the B.Sc. Agriculture / Horticulture / Forestry seats; 22 institutes | `BCECE PCB group rank` or `BCECE joint PCM/PCB merit rank`, by course (below) | 2026 R1, R1+R2, mop-up |
| `BCECE-AGRI` | the other half of the agriculture / horticulture / forestry seats, Agricultural Engineering, biotech; 9 BAU colleges | `BCECE Agriculture group rank` | 2025 R1; 2026 R1, R1+R2, mop-up |

Not published, or not found on the site (searched by name and with a
`site:` search, Dec 2026): UGEAC B.Arch (counselled separately, no OR-CR
PDF), UGEAC mop-up rounds 2024-25, BCECE-PCM / Joint / Agriculture 2024,
BCECE-Joint 2025, BCECE-Agriculture 2025 round 2 and mop-up.

Medical (UGMAC: MBBS / BDS / B.V.Sc.) is not here — it is loaded with the
NEET sources.

**Skipped: DCECE paramedical** (PM: ANM, GNM, D.Pharm, lab / X-ray / OT
technician; PMM: matric-level dresser). The PDFs are the same layout and
parse cleanly (2024-2026 found), but the PM lists name ~800 private nursing
schools with addresses, spelled differently every year — they would need a
manual institute pass before they are usable — and PMM is a Class-10-level
certificate, outside the Futures audience.

## What to know before querying

**Two scales in every file — never compare across them.** Each PDF row
prints its ranks in one of two column pairs:

- `rank_list = 'common'` — the "UR OPENING / CLOSING RANK" columns: the
  position on the whole merit list. Used for UR and E-UR rows.
- `rank_list = 'category'` — the "CAT OPENING / CLOSING RANK" columns: the
  position among that category's candidates only (SC rank 36, BC rank 578
  …). Used for every other category, including DQ and SMQ (their own lists).

A student's rank card carries both. A predictor asks for the common rank
for UR seats and the category rank for category seats, each named
("Bihar UGEAC rank", "UGEAC category rank").

**Then the merit list** (`rank_basis`): UGEAC, BCECE PCM, BCECE PCB, BCECE
joint PCM/PCB, BCECE Agriculture — five different lists. Within BCECE-Joint
the course decides the list (BCECE-2026 prospectus §4.3.2; seat matrix
`BC_JT26_SM`): Agri Sc., Horticulture, Forestry, B.Pharm on the joint list;
nursing, physiotherapy / OT, optometry, BMLT, radiology, biotech, poultry
on the PCB list.

**Rounds.** `Round 1`; `Rounds 1+2 (combined)` = opening is the lowest and
closing the highest rank over both rounds (the build checks every round-1
cell is inside it); `Round 2` = round 2 alone (only BCECE-PCM 2026 — its
file is titled "combined" but drops 770 round-1 cells, so it is not);
`Mop-up round`. Loosest closing = the combined file, or MAX over rounds.

**Categories** (UGEAC-2026 prospectus §4, seat matrix Schedule-I; BCECE-2026
prospectus §5): UR 40%, SC 16%, ST 1%, EBC 18%, BC 12%, RCG 3% (reserved
category girls), EWS 10%; DQ = disabled quota (5%, inside the total), SMQ =
service men's quota (wards of Bihar-resident serving / ex-servicemen; one
seat per branch at the government colleges). `E-` prefix (E-UR, E-SC …) =
the 5% **supernumerary tuition-fee-waiver seats** for economically
backward students (family income under ₹8 lakh a year), split by category —
`tfw = TRUE`, `category` without the prefix. `seat_type = 'Female'` = the
one-third horizontal reservation for women in every course and category;
`NULL` where the file has no seat-type column (BCECE-Agriculture).

**Other-state students (domicile).** Read from the prospectuses' Hindi text
(pages rendered and read, Dec 2026):

- UGEAC-2026 prospectus §5.5 "आवासीय अर्हता" (residential eligibility): only
  residents of India may be admitted through UGEAC counselling, and only if
  (I) their parents are permanent residents of Bihar, or (II) registered
  refugees in Bihar, or (III) from another state but employees of the Bihar
  government, or (IV) pre-reorganisation Bihar government employees whose
  cadre is not yet divided between Bihar and Jharkhand, or (V) Government
  of India / central PSU employees posted in Bihar, or (VI) UN employees
  posted in Bihar. **There is no other-state quota.**
- §4.2-4.3: category reservation is for permanent residents of Bihar only;
  applicants who are not natives of Bihar are not eligible for the reserved
  seats. §4.2(ii) (Bihar Engineering University Act 2021, §8): the
  one-third women's seats are for women resident in Bihar only; unfilled
  ones go to men of the same category.
- One exception: §5.6.2 — SGIDT Patna's self-financed B.Tech (Dairy
  Technology) seats give priority to Bihar domicile, and vacant ones may go
  to eligible candidates of other states (`DAIRY TECH SELF FINANCE`).
- BCECE-2026 prospectus: the same six-part residence rule for engineering /
  pharmacy (§13.5 ख) and for the medical-stream degrees incl. nursing
  (§14.4 ग). For agriculture (§15.2), 20% of the seats in BAU colleges are
  filled through the all-India ICAR exam (not in these files); the rest
  follow Bihar's reservation rules.

**Print quirks, kept as printed and flagged:**

- UGEAC 2025 round 1 prints all 66 RCG rows and one EWS row (Supaul ECE)
  in the UR columns: common-list ranks (BCE Bhagalpur CSE RCG 298-362; the
  combined file prints RCG category ranks 37-68 for the same cell). They
  carry `rank_list = 'common'`.
- UGEAC 2026 round 1 prints four cells twice with different ranks (GEC
  Jamui CSE Data Science Female BC and EWS, GEC Madhubani CSE IoT Female
  EWS, SIT Sitamarhi Civil Female BC): both rows kept, `printed_twice =
  TRUE`. Take the MAX closing if one number is needed.
- UGEAC 2024 round 1 cuts one long course name short; `course` restores it
  (`course_raw` is as printed).
- Long course names overflow their cell and are drawn over the next cells
  (UGEAC 2026 R2, 2024 R1), so plain PDF text extraction scrambles them;
  `parse_pdf.py` reads the PDF's text runs in drawing order instead.

## Checks

Built in (the build stops on any): one table per page with the expected
header; every piece of text on a page inside a table cell or the title /
page number; page numbers 1..n; the title names the counselling, year and
round; seat type and category in the known sets; exactly one rank pair per
row, whole numbers, opening ≤ closing, the common pair only on UR / E-UR
rows (bar the known RCG quirk); unique cell key (bar the known duplicates);
every institute in `codemaps/institutes.csv`; every Joint course mapped to
a merit list; every combined file covers round 1.

Done once (Dec 2026): every one of the 23,680 rows was looked up in an
independent `pdftotext -layout` extraction of its page (seat type,
category, opening and closing rank on one line): 23,587 found; the other 93
are the overflowing course names of UGEAC 2026 R2, where that text is
scrambled — 83 found on a looser match, and the last 10 (GEC Gopalganj's
long IoT / Cyber Security course) checked against the rendered page.

## Institutes

`codemaps/institutes.csv` maps each printed name to a display name,
district and AISHE code (each checked against `aishe_dim_colleges`, name
and district). 61 of the 65 printed names have one; no AISHE code found for
College of Agricultural Engineering Ara, College of Agricultural
Biotechnology Sabour, College of Forestry Munger, B.Sc. Nursing College GMCH
Purnea.
