# CLAUDE.md — mhtcet/

Guidance for Claude Code when working inside the `mhtcet/` source folder.
See the [top-level CLAUDE.md](../CLAUDE.md) for cross-source conventions.

## What this folder is

An ingestion pipeline for Maharashtra CAP state-quota admission cutoffs across
four streams, end to end: `fetch.py` downloads the State CET Cell's official
CAP PDFs, `parse_cap_pdfs.py` (engineering / pharmacy / B.Design cutoff lists)
and `parse_arch_pdfs.py` (architecture allotment lists) turn them into one raw
CSV per stream, and `build_clean.py` → `upload_to_gcs.py` → `load_bq.py` take
it to BigQuery. `mh_cap.py` holds what both parsers share — the ONE copy of
the reservation-code decoder. The parsers came from the archived
`avantifellows/futures-v2` repo (December 2026); nothing reads from there any
more.

Run `scripts/test_parsers.py` after any parser change (no PDFs needed), then
re-parse and diff the raw CSVs against the previous run: every changed row
should trace to the change you made.

## Neutral-fact principle

This table carries what the CET Cell publishes plus derived classification:

| Stays in `mhtcet/` (neutral fact) | Stays in downstream enrichment |
|---|---|
| college_code, college_name, branch_code, branch_name | canonical college_id, NIRF rank |
| category_raw, quota, opening/closing_rank | salary_tier, cutoff trends |
| opening/closing_score + score_basis (printed with each rank) | rank → score models, predictions |
| num_rank_observations, last_round_with_max | cross-year comparisons |
| year, round, state, cet_name, stream, rank_basis | |
| college_type (derived from the PDF's Status field) | |
| category / gender / sub_pool (decoded from category_raw) | |

`college_type` is derived from the Status line the CET Cell prints for each
institute, not from an external list. `category`, `gender` and `sub_pool` are
decoded from `category_raw` using the legend printed on every cutoff page —
`category_raw` is always retained so the decoding is auditable and reversible.

## Reservation taxonomy — the load-bearing bit

Codes read as `[G|L] + vertical + [H|O|S]`, per the PDF legend:
`G = General, L = Ladies, H = Home University, O = Other than Home University,
S = State Level, AI = All India Seat`.

Three rules that have each already caused a real bug:

1. **`G` is gender-NEUTRAL, not male.** Female reservation in Maharashtra is
   horizontal — `L*` seats are additional access for women, not their only
   access. `gender` may only be `'All'` or `'Girls'`; `build_clean.py` fails the
   build if `'Boys'` ever appears, because that means the decoder regressed.
   There is one decoder (`mh_cap.normalise_category`) used by both parsers;
   futures-v2 kept two copies and a fix once landed in only one.
2. **PWD / DEF / TFWS / ORPHAN / minority are horizontal flags**, recorded in
   `sub_pool` over a decoded base `category`. Never fold them into the base
   category: a `PWDROBC` seat is an OBC seat with a disability flag. Any
   base-category aggregate must filter `sub_pool = ''`.
3. **`quota` is a domicile pair**, not a category — `Home → Other` etc. The same
   bucket closes at very different ranks across pools. The All India pools
   ('All India', 'Minority → All India', 'Maharashtra State → All India') are
   filled off the All India merit list (`rank_basis` 'CET Cell All India Merit
   No.', parse_ai_pdfs.py for engineering / pharmacy / B.Design; the
   architecture allotment lists for architecture) — the only seats an
   out-of-state candidate can take. That list is tiered by exam (JEE / NEET
   before MHT-CET), so its `score_basis` is per row; parse_ai_pdfs.py checks
   the tiers and fails if they overlap or a score rises against merit.
4. **Architecture allotment lists carry candidate names.** `parse_arch_pdfs.py`
   must account for every candidate row (it fails on a row it cannot parse or
   a section heading it does not know) and keeps only seat, merit number and
   score. Seat types must match `SEAT_CODE_PATTERN` (mh_cap.py), and
   build_clean.py re-checks every `category_raw`: a loose pattern once read a
   wrapped row's surname as the seat type. Never loosen either check, and
   never print unparsed rows unmasked.

## Scores — what the bracket means

Every cutoff cell prints a merit number with a figure in brackets below it.
The page legend says what it is, and it differs by stream (`score_basis`):
engineering "Merit Percentile", pharmacy "Merit Score" (same percentile
scale), B.Design "MAH-B.Design CET / UCEED Score"; architecture's allotment
rows carry a merit score out of 200. Never compare scores across streams.

- The parser pairs each figure with the merit number above it by left edge,
  one-for-one per line, and fails otherwise. Don't loosen that to "nearest".
- The CET Cell's own figures are not a perfect function of the merit number
  (8136 prints as 97.66 and 97.82 in CAP I). `check_scores_follow_ranks`
  therefore tolerates small gaps and only catches the large, widespread ones a
  misread column produces. TFWS and minority (MI*) seats are filled off
  separate lists and are not checked.
- TFWS cells that print `(0.0000000)` are kept as null, not zero.

## Choice codes carry letters

`branch_code` is the CET Cell choice code: 10 digits, sometimes with letters
for a separate list of the same course — F female-only, U un-aided, K Konkan,
L regional language (`0301682370U`). The letters are part of the code. The
futures-v2 regex matched digits only and silently merged those lists into the
previous course.

## Grain

`(stream, college_code, branch_code, quota, category_raw, college_type, year)`

`college_type` is in the grain as a guard: one college code can run two
funding pools (03016 Bombay College of Pharmacy: Government-Aided `0301682310`
and Un-Aided `0301682370U`). Now that lettered choice codes are kept, no course
has more than one type, but dropping the column would hide it if that ever
regressed.

`category_raw` is in the grain rather than `category`, because `category` is a
lossy 5-bucket rollup and is deliberately non-unique.

## Scope

All college types ship. Government scope is a **query**
(`college_type IN ('Govt','Govt-Aided','State-Univ-Dept')`), not a pipeline
decision — same choice as `kcet/`. Do not add a govt-only filter here; the
predictor and other consumers need private colleges too.

## Refresh

`build_clean.py` hard-asserts per-stream row counts and two named anchors
(VJTI CSE opening 103 / closing 119, closing percentile 99.9456266; college
03016 retaining both funding pools). These are designed to fail on a refresh. When they do:

1. Confirm the change is real — CET Cell republished, or a parser fix.
2. Update the expected values **in the same commit** as the cause.
3. Never relax an assertion to make a build pass.

Rank ceiling context for sanity checks: MHT-CET 2025 engineering had ~4.5 lakh
candidates, so a few hundred thousand is an ordinary tail rank; past ~6 lakh is
not credible.
