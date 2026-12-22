# csabneut — CSAB-NEUT opening and closing ranks

CSAB-NEUT (Central Seat Allocation Board for North Eastern States and Union
Territories) fills the Government of India's reserved engineering and
architecture seats for residents of the 8 North-Eastern states (Arunachal
Pradesh, Assam, Manipur, Meghalaya, Mizoram, Nagaland, Sikkim, Tripura) and
5 UTs (Andaman & Nicobar, Dadra & Nagar Haveli, Daman & Diu, Lakshadweep,
Ladakh). The seats are in state government and aided colleges across India
(Jadavpur, PSG Coimbatore, Walchand Sangli, CET Trivandrum, BMS Bangalore …)
plus NERIST Itanagar — separate from the NIT / IIIT / GFTI seats CSAB fills.
Each seat is reserved for one home state or UT. Allotment is on the JEE Main
CRL. This pipeline turns NIC's yearly OR-CR report into
`external_data_sources.csabneut_fact_cutoffs` (see
`schemas/csabneut_fact_cutoffs.yaml`).

```
python3 scripts/fetch_reports.py       # each report in sources.REPORTS -> raw/csabneut_engg_arch_<year>.html
python3 -I scripts/build_clean.py      # parse + label (fetches raw from GCS if missing)
python3 scripts/upload_to_gcs.py       # raw HTML + clean parquet -> gs://avantifellows-external-data/csabneut/
python3 scripts/load_bq.py             # WRITE_TRUNCATE into BigQuery
```

A report only opens when followed from https://csab.nic.in/csab-neut/
(session cookie + Referer); `fetch_reports.py` does that. A new year = one
`Report` line in `scripts/sources.py`.

## Coverage

| Year | Rounds | Rows | Institutes |
|---|---|---|---|
| 2024 | Round 1 (the only round in the report) | 439 | 145 |
| 2025 | Rounds 1-2 | 755 | 124 |
| 2026 | — no OR-CR report published (checked 23 Dec 2026: only allotment notices and an admitted-candidates list without ranks) | | |

## What to know before querying

- **`home_state` is the key fact**: the state / UT whose residents the seat
  is reserved for. A student only competes for their own home state's rows.
  'North East (any NE state, NERIST pool)' is NERIST's pool for permanent
  residence certificate holders of any NE state.
- **Categories are each state's own** (`category_raw`, as printed): e.g.
  Arunachal 'Category-1' (open, 20%) / 'Category-2' (APST, 80%), Mizoram
  'ST - Permanent Resident of Mizoram', Meghalaya 'ST (Khasi & Jaintia)' /
  'ST (Garo)'. The rules are in the brochure, §12 (one section per state).
- **Three rank scales** in `rank_basis`: JEE Main Paper 1 CRL (B.E./B.Tech),
  JEE Main Paper 2 CRL (B.Arch), and — 2024 only — **Andaman & Nicobar,
  Dadra & Nagar Haveli and Daman & Diu, whose 2024 rows hold each UT's own
  merit-list position (1-119), not a JEE rank**. The 2025 report prints
  JEE CRL ranks for all states. Filter `rank_basis` before comparing.
- **Ranks ≥ 1,000,000 in 2025 are rounded**: NIC printed them in scientific
  notation with 6 significant digits ('1.35094e+006'); 93 rows carry
  `opening_rank_approx` / `closing_rank_approx` = TRUE, true rank within ±5.
- Institute names are as printed and change spelling between years.
- Pharmacy (allotted on Class XII %; NIC prints positions 1-20, 15 + 24 rows)
  is not loaded.

Checks built in: header and Sr.No 1..N per report, every rank parses,
opening ≤ closing, known rounds / home states / seat genders, unique grain,
UT merit positions below 1,000 and no JEE Paper 1 rank below 1,000.
