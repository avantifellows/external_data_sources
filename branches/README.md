# branches/

The branch taxonomy (the curated branch sheet) and the mapping that resolves
every branch/programme string in our 33 cutoff sources to it. This is the
join that lets "CSE" mean one thing across JoSAA, KCET, WBJEE, OJEE,
MHT-CET, the EAPCETs, GUJCET, TNEA, KEAM, CLAT, NEET, JAC Chandigarh, AIIMS B.Sc. Nursing, ICAR-UG, UPTAC, HBTU, GGSIPU (Delhi), CSAB-NEUT, DU, BHU, Allahabad, CUSB, JNU and Jamia (CUET), BITSAT, the fees sheet and, since Dec 2026, the PG / IIM tables (CCMT, COAP, IPM, CAT), MP DTE B.Tech and Bihar's BCECEB —
and the staging form of AFDB's `branch` dimension.

## Tables

- **`external_data_sources.branch_dim`** (629 rows) — the taxonomy
  verbatim: 108 parent branches (`is_parent`, `primary_branch_id` NULL)
  plus alias rows carrying raw spellings seen in sources. `vertical`
  groups parents (Engineering / Medical / …).
- **`external_data_sources.exam_branch_mapping`** (3,611 rows) — one row
  per (exam, raw branch string): the string as printed, its cleaned form,
  and the PARENT `branch_id` it resolves to, with row/college counts as
  weight. 100% coverage — the build asserts it. `mapped_via` says whether
  the taxonomy's alias rows, a parent's own name, the same string in another
  exam, or a curated mapping (Sep 2026; Dec 2026 for the PG/IIM tables)
  decided it.

Join fact tables through their raw string → `exam_branch_mapping.branch_raw`
(per exam) → `branch_id` → `branch_dim`. Never GROUP BY the raw strings
across exams.

## Source & refresh

The taxonomy comes live from the "Branch" tab of the curated "branch" Google Sheet; the one-off curated mapping of 564 strings is the committed snapshot `evidence/branches_to_map_filled.csv` (the tab has left the sheet). Originally everything derived from the "branch" Google Sheet
(`1PAMMolYuj5ThYVoRiJeMv_ByqwTk-cf_NDFN8kiIrL0`, tabs addressed by title —
gids rotate). `scripts/build_and_load.py` snapshots the sheet to `raw/`,
rebuilds both tables, uploads to GCS and WRITE_TRUNCATEs BigQuery. The
per-exam string inventory it consumes
(`evidence/branches_from_cutoff_tables.csv`) is pulled from the distinct
branch columns of each `*_fact_cutoffs` table — see the branch-mapping
notes in `evidence/branches_to_map_notes.md` for the column-per-table list.

**PG / IIM sources (Dec 2026).** `scripts/refresh_inventory.py` refreshes
the CCMT, COAP, IPM and CAT rows of the inventory straight from BigQuery
(other exams' rows are left as they are) and classifies each string:
taxonomy alias, parent by name, same string as another exam, or curated.
The curated ones — 866 M.Tech / M.Arch / M.Plan / IIM programme names,
all on existing parents — are `evidence/branches_pg_curated_2026_12.csv`,
keyed by (exam, branch_raw), with a `doubt` note on the ~90 judgment
calls. A new programme string in those tables makes the script stop until
it has a row there. Then run `build_and_load.py`.

**MP DTE (Dec 2026).** The same script refreshes `MP-DTE` from
`mpdte_fact_cutoffs.branch` (the name from DTE's own branch-code list; join
on that column, not `branch_code`): 61 strings — 30 taxonomy aliases, 17 the
same string as another exam, 14 curated in the same CSV (Hindi-medium CSE /
Civil onto CSIT / CIVILENG, IT specialisations onto CSIT, Electronics and
Telecommunication onto ELEC, Fire Technology & Safety onto SAFETYENG,
Petrochemical Technology onto CHEMENG). Four retired DTE codes with no name
(76 rows) have no string and no mapping.

**GGSIPU (Dec 2026).** Its 47 programme strings are in the inventory via
`refresh_inventory.py` (SOURCES has the GGSIPU fact table). The 34 with no alias,
parent-name or same-string match got a row in
`evidence/branches_pg_curated_2026_12.csv` (status "curated mapping (Dec
2026)"), with any doubt in `doubt`.

**CSAB-NEUT (Dec 2026).** Its 43 programme strings are in the inventory via
`refresh_inventory.py` (SOURCES has the CSAB-NEUT fact table). The 17 with no alias,
parent-name or same-string match got a row in
`evidence/branches_pg_curated_2026_12.csv` (status "curated mapping (Dec
2026)"), with any doubt in `doubt`.

**BCECEB (Dec 2026)** is refreshed the same way (`course` of
`bceceb_fact_cutoffs`: UGEAC / BCECE B.Tech, nursing, pharmacy,
paramedical, agriculture): 57 strings, 13 matched by the taxonomy or
another exam, 44 mapped by hand in `branches_pg_curated_2026_12.csv`
(occupational therapy and optometry -> PARAMED, poultry -> VET, leather ->
OTHER as for TNEA / WBJEE / HBTU, Civil with Computer Application -> CSIT
as for KCET / KEAM / MHT-CET / MP-DTE; each judgment call has a `doubt`).

**UG re-points (Dec 2026).** Some UG strings sat on a provisional parent
because the taxonomy had no branch for them until Oct 2026.
`evidence/branches_ug_curated_2026_12.csv` moves 33 of them, each with the
official page that lists the programme (`source_url`) and the parent it
had before: 24 Geography courses (DU B.A. (Hons.), BHU Geography majors,
CUSB integrated) to GEOGRAPHY, 5 Statistics courses to STATISTICS, DU's
B.Sc (Hons.) Anthropology to ANTHRO, and OJEE's Biju Patnaik Film & TV
Institute streams (Cinematography, Film Editing, Sound Recording and
Design) to FILM. `build_and_load.py` applies it over the inventory's
decision (mapped_via "curated mapping (Dec 2026)") and stops if a row names
a string the inventory no longer has or a branch that is not a parent.

Known history: the sheet's CIVILENG020 was assigned twice; fixed in-sheet
(Structural Engineering → CIVILENG025, 2026-09-02). A later edit of the sheet brought the old id back;
`build_and_load.py` re-applies that one fix (KNOWN_SHEET_FIXES) and prints it.
