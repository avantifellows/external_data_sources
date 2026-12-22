# neet

Everything NEET-UG in one place: the parsers, the matrix pipeline, and the loaders behind
the two BigQuery tables.

| table | rows | grain | answers |
|---|---|---|---|
| `neet_dim_marks_matrix_2026` | 370 | state × category | *what is the bar?* |
| `neet_fact_cutoffs` | 16,681 | college × category × seat pool × admission year (2025, 2026) | *which colleges could I get?* |

## Layout — two parser families, one source

```
scrape/           OUR parsers — 9 scripts over official counselling PDFs
                  → per-college closing ranks → NEETUG.json → neet_fact_cutoffs
state_medical/    THEIR parsers (June handoff) — ~30 state_XX.py over state documents
mcc/              THEIR AIQ parsers — the national-quota side of the same handoff
matrix/           the 2026 minimum-marks matrix: 28 state builders + 7 parsers + docs
scripts/          build parquet → upload GCS → load BQ (the canonical loaders)
schemas/          column-level YAML for both tables
```

Two families deliberately coexist: they parse **different documents for the same states**,
and the matrix chose per state whichever survived audit — the choice is recorded per state
in `matrix/docs/NEET_2026_MATRIX_DECISIONS.md`. The cross-check caught real bugs (Punjab,
Maharashtra). The families' own standalone tables (`state_medical_fact_closing_ranks`,
`mcc_fact_closing_ranks`) are **not loaded** — they would duplicate `neet_fact_cutoffs`.

## Data — GCS only, never git

```
gs://avantifellows-external-data/neet/
  raw/         official PDFs, the ZMCH page-image register, NMC/DCI rosters, anchors
  extracted/   every parser family's output CSVs
  clean/       the two parquets that load to BQ
```

`scripts/sources.py` is the single source of truth for paths and targets. The `.gitignore`
enforces the data boundary across every subfolder.

## State tracks rebuilt from the boards' round files (Dec 2026)

Bihar, Madhya Pradesh, Jharkhand and Delhi (GGSIPU quota) come from each board's own
round-by-round files for **2025 and 2026** (`exam_year`), replacing the single-round
extracts in `NEETUG.json` for Bihar and MP. Rajasthan and Haryana add **2026** next to
their 2025 rows. Parsers: `scrape/scripts/10_bihar`, `11_delhi_ipu`, `12_mp`,
`13_jharkhand` and `matrix/parsers/parse_{rajasthan,haryana,uttarakhand}_2026.py` +
`closing_2026_rj_hr_uk.py` (each docstring records URLs, rounds used and checks);
mapping onto the table: `scripts/fact_state_rounds.py`. These rows are not in the
college predictor's `NEETUG.json`.

**Closing rank = the highest rank admitted over the REGULAR rounds.** Every board checked
except Rajasthan publishes each round's *fresh* allotments only (Bihar R3 has no row for
buckets that filled in R1–R2; MP allots 5,163 seats in R1, 3,109 in R2, 2,207 in mop-up).
So the last round alone drops most buckets, and the max over rounds is the last admitted
rank. Rajasthan's 2026 lists are cumulative (every seat-holder after the round), so its
closing is R3, the final regular round. Stray
and special-stray vacancy rounds are left out — they fill leftovers far down the list.
`round` names the rounds maxed over, e.g. `R1+R2+R3 (max)`; the per-round numbers stay in
`extracted/<state>_<year>_by_round.csv`.

**Categories are kept as published** — Bihar's Female seat type (`seat_gender`), BC and
EBC apart, RCG / DQ / WQ / minority / NRI pools; MP's caste/horizontal triples (GS =
government-school student, SN = Sainik, FF = freedom-fighter dependant, PH = PwD);
GGSIPU's 6-letter codes (caste + sub-category + Delhi / outside-Delhi region).

**Jharkhand is NOT on the NEET AIR scale.** JCECEB publishes only its own State Merit
List rank (CML), so those rows carry `rank_space = 'JCECEB state merit rank (CML)'`. Not
converted (owner rule). Filter on `rank_space` before comparing ranks across tracks.

Where a derivation replaces a published summary it is checked against one every run:
JH 2026 and MP 2026 Round 1 come from allotment lists, and the same reduction applied to
the 2025 lists reproduces the boards' own 2025 cut-off files.

Rajasthan, Haryana and Uttarakhand 2026 PDFs (allotments, merit lists, seat matrices) are
saved under `gs://avantifellows-external-data/neet/raw/<state>/2026/` because these boards
wipe them each cycle. **Uttarakhand 2026 is parsed but not loaded**: HNBUMU posted no 2026
seat matrix to check completeness against, the broadsheet has no course column, and
R2/R3 print one All-India-Open pool under two labels. Allotment lists carry candidate names: they stay in the private raw bucket and
never reach `extracted/`, `clean/`, BigQuery or git.

## Method and provenance

`matrix/docs/NEET_2026_HOW_WE_BUILT_IT.md` — the methodology, readable top to bottom.
`matrix/docs/NEET_2026_MATRIX_DECISIONS.md` — the full per-state decision log.
The staff-facing report lives in data-assistant: `analysis/neet-cutoffs/`.
